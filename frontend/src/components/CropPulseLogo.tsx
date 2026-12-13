import { Sprout } from "lucide-react";

type LogoSize = "xs" | "sm" | "md" | "lg";

const BOX_SIZE_CLASSES: Record<LogoSize, string> = {
  xs: "h-6 w-6 rounded-lg",
  sm: "h-9 w-9 rounded-xl",
  md: "h-10 w-10 rounded-2xl",
  lg: "h-16 w-16 rounded-2xl",
};

const ICON_SIZE_CLASSES: Record<LogoSize, string> = {
  xs: "h-3.5 w-3.5",
  sm: "h-5 w-5",
  md: "h-5 w-5",
  lg: "h-9 w-9",
};

export function CropPulseMark({
  size = "md",
  className = "",
}: {
  size?: LogoSize;
  className?: string;
}) {
  return (
    <div
      className={`flex shrink-0 items-center justify-center bg-gradient-to-br from-crop-700 via-crop-600 to-crop-500 text-harvest-100 shadow-soft ${BOX_SIZE_CLASSES[size]} ${className}`}
      aria-hidden="true"
    >
      <Sprout className={ICON_SIZE_CLASSES[size]} />
    </div>
  );
}

export function CropPulseBrand({
  size = "md",
  subtitle = "Crop Health & AI Advisory",
  showSubtitle = true,
}: {
  size?: LogoSize;
  subtitle?: string;
  showSubtitle?: boolean;
}) {
  return (
    <div className="flex items-center gap-3">
      <CropPulseMark size={size} className="transition group-hover:scale-105" />
      <div>
        <span className="block text-lg font-extrabold leading-none tracking-tight text-soil-900">
          CropPulse
        </span>
        {showSubtitle && (
          <span className="mt-0.5 block text-[11px] font-semibold tracking-wide text-crop-700">
            {subtitle}
          </span>
        )}
      </div>
    </div>
  );
}
