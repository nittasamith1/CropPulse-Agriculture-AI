import React, { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  Eye,
  FileText,
  Leaf,
  MessageCircleHeart,
  Sparkles,
  Upload,
  XCircle,
} from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { CropPicker, SUPPORTED_CROPS } from "../components/CropPicker";
import { SpeakButton } from "../components/SpeakButton";
import { DiseaseStatusBadge } from "../components/StatusBadge";
import type { DiseasePrediction } from "../types/api";

export function DetectPage() {
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [selectedCrop, setSelectedCrop] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string>("");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<DiseasePrediction | null>(null);

  const handleFileChange = (picked?: File | null) => {
    if (!picked) return;
    setFile(picked);
    setResult(null);
    setError("");
    const reader = new FileReader();
    reader.onload = () => setPreviewUrl(String(reader.result || ""));
    reader.readAsDataURL(picked);
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Please take or choose a leaf photo first.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await apiClient.detectDisease(file, selectedCrop || undefined, notes || undefined);
      setResult(res);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not check this photo. Please try a clear JPG or PNG leaf picture."
      );
    } finally {
      setBusy(false);
    }
  };

  const spokenSummary = result
    ? result.prediction_status === "UNCERTAIN"
      ? `${result.disease_name}. ${result.uncertainty_reason || "Please take a closer, bright photo of one leaf."}`
      : `${result.is_healthy ? "Good news! Your plant looks healthy." : `Possible problem found: ${result.disease_name}.`} ${result.treatments?.[0] || ""}`
    : "";

  const selectedCropInfo = SUPPORTED_CROPS.find(
    (c) => c.value.toLowerCase() === selectedCrop.toLowerCase()
  );
  const selectedGuideOnly = Boolean(selectedCropInfo && selectedCropInfo.ready === false);

  const matchStrengthLabel = (conf: number, status: string) => {
    if (status === "UNCERTAIN") return "Not Clear Enough";
    if (conf >= 0.85) return "Strong Match";
    if (conf >= 0.65) return "Good Match";
    return "Low Match";
  };

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-crop-200 bg-white p-6 shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-crop-100 px-3 py-1 text-xs font-extrabold text-crop-800">
              <Camera className="h-3.5 w-3.5" /> STEP-BY-STEP LEAF CHECK
            </span>
            <h1 className="mt-2 text-2xl font-extrabold text-soil-900 sm:text-3xl">
              Check Your Plant Leaf
            </h1>
            <p className="mt-1 text-sm font-medium text-soil-700">
              Follow the 2 simple steps below. Clear daylight photos give the best answers.
            </p>
          </div>
          <SpeakButton
            text="Step 1: Tap your crop picture. Step 2: Take a close-up, bright photo of one leaf. Then tap Check Leaf Now."
            label="Voice Guide"
          />
        </div>
      </div>

      <form onSubmit={handleAnalyze} className="space-y-6">
        {/* Step 1: Visual Crop Picker */}
        <section className="rounded-3xl border border-oat-200 bg-white p-5 shadow-card sm:p-6">
          <div className="mb-4 flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-crop-700 text-base font-extrabold text-white">
              1
            </span>
            <div>
              <h2 className="text-lg font-extrabold text-soil-900">Tap Your Crop</h2>
              <p className="text-xs font-medium text-soil-700">
                Or leave on "Auto Detect" if you are not sure
              </p>
            </div>
          </div>
          <CropPicker selected={selectedCrop} onSelect={setSelectedCrop} allowAuto />
          {selectedGuideOnly && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-harvest-200 bg-harvest-50 px-4 py-3 text-xs font-semibold text-soil-900">
              <span>
                <strong>{selectedCropInfo?.label} photo scan is coming soon.</strong> You can get{" "}
                {selectedCropInfo?.label} leaf care help right now in Farm Helper!
              </span>
              <button
                type="button"
                onClick={() =>
                  navigate("/assistant", {
                    state: {
                      initialQuestion: `My ${selectedCropInfo?.value} leaves have spots or curling. What should I check?`,
                    },
                  })
                }
                className="inline-flex items-center gap-1.5 rounded-xl bg-crop-700 px-3 py-1.5 text-xs font-extrabold text-white hover:bg-crop-800"
              >
                <MessageCircleHeart className="h-3.5 w-3.5" />
                <span>Ask Farm Helper</span>
              </button>
            </div>
          )}
        </section>

        {/* Step 2: Photo Upload + Visual Photo Quality Guide */}
        <section className="rounded-3xl border border-oat-200 bg-white p-5 shadow-card sm:p-6">
          <div className="mb-4 flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-crop-700 text-base font-extrabold text-white">
              2
            </span>
            <div>
              <h2 className="text-lg font-extrabold text-soil-900">Take or Upload Leaf Photo</h2>
              <p className="text-xs font-medium text-soil-700">
                Hold phone steady in bright daylight so leaf spots look sharp
              </p>
            </div>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            {/* Drop / Camera Box */}
            <div>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                capture="environment"
                className="hidden"
                onChange={(e) => handleFileChange(e.target.files?.[0])}
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="flex min-h-[230px] w-full flex-col items-center justify-center rounded-3xl border-2 border-dashed border-crop-500/50 bg-crop-50/40 p-5 text-center transition hover:border-crop-700 hover:bg-crop-50"
              >
                {previewUrl ? (
                  <img
                    src={previewUrl}
                    alt="Selected leaf preview"
                    className="max-h-52 rounded-2xl border border-oat-200 object-contain shadow-sm"
                  />
                ) : (
                  <>
                    <div className="flex h-16 w-16 items-center justify-center rounded-2xl bg-crop-700 text-white shadow-soft">
                      <Upload className="h-8 w-8" />
                    </div>
                    <p className="mt-3 text-base font-extrabold text-crop-800">
                      Tap Here to Pick or Take Photo
                    </p>
                    <p className="mt-1 text-xs font-medium text-soil-700">
                      Supports JPG, PNG, or WEBP leaf pictures
                    </p>
                  </>
                )}
              </button>
            </div>

            {/* Visual Photo Checklist (Good vs Bad) */}
            <div className="flex flex-col justify-between rounded-2xl border border-oat-200 bg-oat-50 p-4">
              <div>
                <p className="text-sm font-extrabold text-soil-900">Photo Tip Guide</p>
                <div className="mt-3 space-y-2.5 text-sm font-medium">
                  <div className="flex items-start gap-2.5 text-emerald-900">
                    <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" />
                    <span>
                      <strong>Close & Clear:</strong> Fill most of the screen with 1 leaf in bright
                      daylight.
                    </span>
                  </div>
                  <div className="flex items-start gap-2.5 text-red-900">
                    <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-700" />
                    <span>
                      <strong>Low-Quality Enhancement Ready:</strong> Dim, low-res, or mildly soft
                      mobile photos are auto-enhanced before scanning; avoid extreme motion smear.
                    </span>
                  </div>
                  <div className="flex items-start gap-2.5 text-amber-900">
                    <Leaf className="mt-0.5 h-5 w-5 shrink-0 text-harvest-600" />
                    <span>
                      <strong>Ready Crops:</strong> Photo scan works best on <strong>Maize</strong>{" "}
                      and <strong>Tomato</strong>. Use <strong>Farm Helper</strong> for Paddy and
                      Chilli questions.
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-4">
                <label className="mb-1 block text-xs font-bold text-soil-700">
                  Short Note (Optional)
                </label>
                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g., Bottom leaves turning yellow"
                  className="w-full rounded-xl border border-oat-200 bg-white px-3 py-2 text-sm outline-none focus:border-crop-600"
                />
              </div>
            </div>
          </div>

          {error && (
            <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-bold text-red-800">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={busy || !file}
            className="mt-5 flex w-full items-center justify-center gap-2 rounded-2xl bg-crop-700 px-6 py-4 text-lg font-extrabold text-white shadow-soft transition hover:bg-crop-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Sparkles className="h-5 w-5" />
            <span>{busy ? "Checking Your Leaf..." : "Check Leaf Now"}</span>
          </button>
        </section>
      </form>

      {/* Step 3: Clean, Simple Visual Result */}
      {result && (
        <section className="space-y-5 rounded-3xl border-2 border-crop-200 bg-white p-5 shadow-card sm:p-7">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <DiseaseStatusBadge status={result.prediction_status} />
              <h2 className="mt-3 text-2xl font-extrabold text-soil-900">{result.disease_name}</h2>
              <p className="mt-1 text-sm font-semibold text-soil-700">
                Crop: <span className="text-soil-900">{result.crop_type || "Detected Leaf"}</span>{" "}
                · {matchStrengthLabel(result.confidence, result.prediction_status)} (
                <strong>{Math.round(result.confidence * 100)}%</strong>)
              </p>
            </div>
            <SpeakButton text={spokenSummary} label="Listen to Result" />
          </div>

          {result.prediction_status !== "UNCERTAIN" && (
            <div className="rounded-2xl bg-oat-50 p-4">
              <div className="mb-1.5 flex justify-between text-xs font-bold text-soil-800">
                <span>Match Clarity ({matchStrengthLabel(result.confidence, result.prediction_status)})</span>
                <span>{Math.round(result.confidence * 100)}%</span>
              </div>
              <div className="h-3.5 w-full overflow-hidden rounded-full bg-oat-200">
                <div
                  className={`h-full rounded-full transition-all ${
                    result.prediction_status === "HEALTHY" ? "bg-emerald-600" : "bg-red-600"
                  }`}
                  style={{ width: `${Math.min(100, Math.max(8, Math.round(result.confidence * 100)))}%` }}
                />
              </div>
            </div>
          )}

          {result.image_quality?.enhancement_note && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs font-bold text-sky-900">
              <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-sky-700" />
              <span>{result.image_quality.enhancement_note}</span>
            </div>
          )}

          {/* Single Plain Guidance Notice when Uncertain */}
          {(result.prediction_status === "UNCERTAIN" ||
            result.quality_warning ||
            result.crop_warning) && (
            <div className="rounded-2xl border-2 border-harvest-500/50 bg-harvest-50 p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="mt-0.5 h-6 w-6 shrink-0 text-harvest-600" />
                <div className="space-y-1 text-sm font-semibold text-soil-900">
                  <p className="font-extrabold text-harvest-600">What Happened</p>
                  <p>
                    {result.uncertainty_reason ||
                      result.quality_warning ||
                      result.crop_warning}
                  </p>
                </div>
              </div>
            </div>
          )}

          {/* Photo & Spot Highlight (only show Grad-CAM panel when confirmed disease map exists) */}
          {previewUrl && (
            <div
              className={`grid gap-4 ${
                result.explanation_available && result.explanation_data_uri
                  ? "sm:grid-cols-2"
                  : ""
              }`}
            >
              <div className="rounded-2xl border border-oat-200 bg-oat-50 p-3">
                <p className="mb-2 text-xs font-extrabold uppercase text-soil-700">
                  Your Leaf Photo
                </p>
                <img
                  src={previewUrl}
                  alt="Uploaded leaf"
                  className="h-52 w-full rounded-xl bg-white object-contain"
                />
              </div>

              {result.explanation_available && result.explanation_data_uri && (
                <div className="rounded-2xl border border-oat-200 bg-oat-50 p-3">
                  <p className="mb-2 inline-flex items-center gap-1.5 text-xs font-extrabold uppercase text-soil-700">
                    <Eye className="h-4 w-4 text-crop-700" /> Where the App Looked
                  </p>
                  <img
                    src={result.explanation_data_uri}
                    alt="Leaf focus map"
                    className="h-52 w-full rounded-xl bg-white object-contain"
                  />
                  <p className="mt-2 text-xs font-semibold text-soil-700">
                    🔴 Red/yellow patches show the spots checked most closely.
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Simple Action Steps */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-crop-200 bg-crop-50/60 p-4">
              <h3 className="text-base font-extrabold text-crop-800">What To Do Now</h3>
              <ul className="mt-2.5 space-y-2 text-sm font-medium text-soil-900">
                {result.treatments.slice(0, 3).map((step, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-0.5 font-extrabold text-crop-700">•</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-oat-200 bg-oat-50 p-4">
              <h3 className="text-base font-extrabold text-soil-900">Keep Crops Safe</h3>
              <ul className="mt-2.5 space-y-2 text-sm font-medium text-soil-800">
                {result.prevention_tips.slice(0, 3).map((tip, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-0.5 font-extrabold text-harvest-600">•</span>
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Follow-up Buttons */}
          <div className="flex flex-wrap gap-3 pt-1">
            <button
              type="button"
              onClick={() =>
                navigate("/assistant", {
                  state: {
                    diagnosisContext: result,
                    initialQuestion:
                      result.prediction_status === "UNCERTAIN"
                        ? "Why was my leaf scan uncertain and how should I take a better photo?"
                        : `Explain ${result.disease_name} on my ${result.crop_type || "crop"} in simple words and what safe steps I should take.`,
                  },
                })
              }
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-2xl bg-sky-700 px-5 py-3.5 text-sm font-extrabold text-white shadow-sm transition hover:bg-sky-800 sm:flex-none"
            >
              <MessageCircleHeart className="h-5 w-5" />
              <span>Ask Farm Helper About This Leaf</span>
            </button>

            <Link
              to={`/report/${result.prediction_id}`}
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-2xl border-2 border-oat-300 bg-white px-5 py-3.5 text-sm font-extrabold text-soil-900 transition hover:border-crop-600 sm:flex-none"
            >
              <FileText className="h-5 w-5" />
              <span>Open Printable Report</span>
            </Link>
          </div>
        </section>
      )}
    </div>
  );
}
