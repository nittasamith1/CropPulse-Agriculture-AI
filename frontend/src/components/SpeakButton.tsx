import { useEffect, useState } from "react";
import { Volume2, Square } from "lucide-react";

interface SpeakButtonProps {
  text: string;
  label?: string;
  className?: string;
}

export function SpeakButton({ text, label = "Listen", className = "" }: SpeakButtonProps) {
  const [speaking, setSpeaking] = useState(false);
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;

  useEffect(() => {
    return () => {
      if (supported) {
        window.speechSynthesis.cancel();
      }
    };
  }, [supported]);

  if (!supported || !text.trim()) return null;

  const toggleSpeak = () => {
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const cleanSpeech = text.replace(/[#*_`>]+/g, " ").replace(/\s+/g, " ").trim();
    const utterance = new SpeechSynthesisUtterance(cleanSpeech);
    utterance.rate = 0.92;
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  return (
    <button
      type="button"
      onClick={toggleSpeak}
      className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-sm font-semibold transition ${
        speaking
          ? "border-harvest-500 bg-harvest-100 text-harvest-600"
          : "border-crop-200 bg-crop-50 text-crop-800 hover:bg-crop-100"
      } ${className}`}
      aria-label={speaking ? "Stop reading aloud" : label}
    >
      {speaking ? <Square className="h-4 w-4 fill-current" /> : <Volume2 className="h-4 w-4" />}
      <span>{speaking ? "Stop Voice" : label}</span>
    </button>
  );
}
