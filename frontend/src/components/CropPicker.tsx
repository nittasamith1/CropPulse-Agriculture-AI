export interface CropOption {
  value: string;
  label: string;
  emoji: string;
  note?: string;
}

export const SUPPORTED_CROPS: CropOption[] = [
  { value: "Paddy", label: "Paddy (Rice)", emoji: "🌾", note: "ICAR dataset target" },
  { value: "Maize", label: "Maize (Corn)", emoji: "🌽", note: "Active baseline" },
  { value: "Tomato", label: "Tomato", emoji: "🍅", note: "Active baseline" },
  { value: "Chilli", label: "Chilli", emoji: "🌶️", note: "Field dataset target" },
];

interface CropPickerProps {
  selected: string;
  onSelect: (crop: string) => void;
  allowAuto?: boolean;
}

export function CropPicker({ selected, onSelect, allowAuto = true }: CropPickerProps) {
  return (
    <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-5">
      {allowAuto && (
        <button
          type="button"
          onClick={() => onSelect("")}
          className={`flex flex-col items-center justify-center rounded-2xl border-2 px-3 py-3.5 text-center transition ${
            selected === ""
              ? "border-crop-700 bg-crop-50 text-crop-800 shadow-sm"
              : "border-oat-200 bg-white text-soil-700 hover:border-crop-200"
          }`}
        >
          <span className="text-2xl leading-none">🔍</span>
          <span className="mt-1.5 text-xs font-extrabold leading-tight">Auto Detect</span>
          <span className="mt-0.5 text-[10px] font-semibold text-soil-700">Trained weights</span>
        </button>
      )}
      {SUPPORTED_CROPS.map((crop) => {
        const active = selected.toLowerCase() === crop.value.toLowerCase();
        return (
          <button
            key={crop.value}
            type="button"
            onClick={() => onSelect(crop.value)}
            className={`flex flex-col items-center justify-center rounded-2xl border-2 px-3 py-3.5 text-center transition ${
              active
                ? "border-crop-700 bg-crop-50 text-crop-800 shadow-sm"
                : "border-oat-200 bg-white text-soil-700 hover:border-crop-200"
            }`}
          >
            <span className="text-2xl leading-none">{crop.emoji}</span>
            <span className="mt-1.5 text-xs font-extrabold leading-tight">{crop.label}</span>
            {crop.note && (
              <span className="mt-0.5 text-[10px] font-semibold text-soil-700">{crop.note}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}
