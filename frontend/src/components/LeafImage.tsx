import { useState } from "react";
import { Sprout } from "lucide-react";

export function LeafImage({
  src,
  alt,
  className = "",
}: {
  src: string;
  alt: string;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <div
        className={`flex flex-col items-center justify-center bg-crop-50 text-crop-700 ${className}`}
        role="img"
        aria-label={alt}
      >
        <Sprout className="h-6 w-6 opacity-75" />
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      onError={() => setFailed(true)}
      className={className}
    />
  );
}
