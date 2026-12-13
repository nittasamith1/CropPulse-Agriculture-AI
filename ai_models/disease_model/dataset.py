"""
CropPulse – PyTorch Dataset & DataLoader
Handles PlantVillage/PlantDoc folder structures with leak-free stratified splits
and strictly separates training augmentations from clean validation/test transforms.
"""

import io
import os
import random
from typing import Tuple, Optional, List, Dict, Any
import numpy as np
from PIL import Image, ImageFilter
import torch
from torch.utils.data import DataLoader, Dataset, Subset
from torchvision.datasets import ImageFolder
import torchvision.transforms as T
from sklearn.model_selection import StratifiedShuffleSplit

from ai_models.disease_model.config import TrainingConfig
from ai_models.disease_model.dataset_quality import (
    create_grouped_splits,
    scan_and_clean_dataset,
)


class CleanRecordDataset(Dataset):
    """Map-style Dataset reading pre-audited, deduplicated leaf image records."""

    def __init__(self, records: List[Dict[str, Any]], transform: Optional[T.Compose] = None):
        self.records = records
        self.transform = transform

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, idx: int):
        rec = self.records[idx]
        with Image.open(rec["path"]) as img:
            rgb = img.convert("RGB")
        if self.transform is not None:
            rgb = self.transform(rgb)
        return rgb, int(rec["label_idx"])


class RandomLowQualityDegradation:
    """
    Simulate realistic mobile field capture artifacts during training
    (low-res crops, mild focus softness, and JPEG compression) so the
    classifier generalizes accurately to low-quality farmer photos.
    """

    def __init__(self, p: float = 0.35):
        self.p = p

    def __call__(self, img: Image.Image) -> Image.Image:
        if random.random() >= self.p:
            return img

        out = img.convert("RGB")
        # 1. Occasional low-resolution downscale -> upscale
        if random.random() < 0.6:
            low_side = random.randint(84, 160)
            w, h = out.size
            out = out.resize((low_side, low_side), Image.Resampling.BILINEAR).resize(
                (max(w, 224), max(h, 224)), Image.Resampling.BILINEAR
            )

        # 2. Mild focus blur
        if random.random() < 0.5:
            out = out.filter(ImageFilter.GaussianBlur(radius=random.uniform(0.5, 1.4)))

        # 3. Mobile JPEG compression artifacts
        if random.random() < 0.7:
            buf = io.BytesIO()
            out.save(buf, format="JPEG", quality=random.randint(35, 78))
            buf.seek(0)
            out = Image.open(buf).convert("RGB")

        return out


def get_transforms(img_size: int = 224) -> Tuple[T.Compose, T.Compose]:
    """Return train (augmented + low-quality robust) and validation/test (clean) transforms."""
    mean = [0.485, 0.456, 0.406]
    std = [0.229, 0.224, 0.225]

    train_tf = T.Compose([
        RandomLowQualityDegradation(p=0.35),
        T.RandomResizedCrop(img_size, scale=(0.75, 1.0)),
        T.RandomHorizontalFlip(),
        T.RandomVerticalFlip(),
        T.RandomRotation(15),
        T.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.25),
        T.ToTensor(),
        T.Normalize(mean=mean, std=std),
    ])

    val_tf = T.Compose([
        T.Resize((img_size, img_size)),
        T.ToTensor(),
        T.Normalize(mean=mean, std=std),
    ])

    return train_tf, val_tf


def create_dataloaders(
    config: TrainingConfig,
) -> Tuple[DataLoader, DataLoader, Optional[DataLoader], List[str]]:
    """
    Create train, val, and test DataLoaders.
    Supports pre-split directories (train/val/test) or a single ImageFolder directory
    using stratified 70/15/15 splitting with separate train vs val/test transforms.
    """
    if not os.path.exists(config.data_dir):
        raise FileNotFoundError(f"Dataset directory not found: {config.data_dir}")

    train_tf, val_tf = get_transforms(config.img_size)
    pin_mem = torch.cuda.is_available()

    train_sub = os.path.join(config.data_dir, "train")
    val_sub = os.path.join(config.data_dir, "val")
    test_sub = os.path.join(config.data_dir, "test")

    if os.path.isdir(train_sub) and (os.path.isdir(val_sub) or os.path.isdir(test_sub)):
        train_data = ImageFolder(root=train_sub, transform=train_tf)
        val_root = val_sub if os.path.isdir(val_sub) else test_sub
        val_data = ImageFolder(root=val_root, transform=val_tf)
        test_data = ImageFolder(root=test_sub, transform=val_tf) if os.path.isdir(test_sub) else None
        classes = train_data.classes
    elif config.use_grouped_quality_pipeline:
        # Run full quality audit (removes exact SHA-256 duplicates + corrupted images, groups dHash near-duplicates)
        scan = scan_and_clean_dataset(
            config.data_dir,
            audit_output_path=os.path.join(config.output_dir, "dataset_quality_audit.json"),
        )
        records = scan["records"]
        classes = scan["classes"]
        train_idx, val_idx, test_idx = create_grouped_splits(records, seed=config.seed)

        train_data = CleanRecordDataset([records[i] for i in train_idx], transform=train_tf)
        val_data = CleanRecordDataset([records[i] for i in val_idx], transform=val_tf)
        test_data = CleanRecordDataset([records[i] for i in test_idx], transform=val_tf)
    else:
        # Build two independent ImageFolder instances so val/test NEVER receive random augmentations
        train_full = ImageFolder(root=config.data_dir, transform=train_tf)
        eval_full = ImageFolder(root=config.data_dir, transform=val_tf)
        classes = train_full.classes
        targets = np.array(train_full.targets)
        indices = np.arange(len(targets))

        sss1 = StratifiedShuffleSplit(n_splits=1, test_size=0.30, random_state=config.seed)
        train_idx, temp_idx = next(sss1.split(indices, targets))

        temp_targets = targets[temp_idx]
        sss2 = StratifiedShuffleSplit(n_splits=1, test_size=0.50, random_state=config.seed)
        val_rel_idx, test_rel_idx = next(sss2.split(temp_idx, temp_targets))

        val_idx = temp_idx[val_rel_idx]
        test_idx = temp_idx[test_rel_idx]

        train_data = Subset(train_full, train_idx.tolist())
        val_data = Subset(eval_full, val_idx.tolist())
        test_data = Subset(eval_full, test_idx.tolist())

    train_loader = DataLoader(
        train_data,
        batch_size=config.batch_size,
        shuffle=True,
        num_workers=config.num_workers,
        pin_memory=pin_mem,
    )
    val_loader = DataLoader(
        val_data,
        batch_size=config.batch_size,
        shuffle=False,
        num_workers=config.num_workers,
        pin_memory=pin_mem,
    )
    test_loader = (
        DataLoader(
            test_data,
            batch_size=config.batch_size,
            shuffle=False,
            num_workers=config.num_workers,
            pin_memory=pin_mem,
        )
        if test_data is not None
        else None
    )

    return train_loader, val_loader, test_loader, classes
