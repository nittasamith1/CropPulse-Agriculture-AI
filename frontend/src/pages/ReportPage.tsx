import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, Printer } from "lucide-react";
import { apiClient, resolveApiUrl } from "../api/client";
import { CropPulseMark } from "../components/CropPulseLogo";
import { LeafImage } from "../components/LeafImage";
import { SpeakButton } from "../components/SpeakButton";
import { DiseaseStatusBadge } from "../components/StatusBadge";
import type { DiagnosisReport, DiseasePrediction } from "../types/api";

export function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<DiagnosisReport | null>(null);
  const [fullPred, setFullPred] = useState<DiseasePrediction | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!id) return;
    Promise.all([apiClient.getDiagnosisReport(id), apiClient.getDiseasePrediction(id)])
      .then(([rep, pred]) => {
        setReport(rep);
        setFullPred(pred);
      })
      .catch(() => setError("Could not find this report."))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return (
      <div className="rounded-3xl border border-oat-200 bg-white p-8 text-center font-bold text-soil-700">
        Loading diagnosis report...
      </div>
    );
  }

  if (error || !report) {
    return (
      <div className="rounded-3xl border border-red-200 bg-red-50 p-6 text-center">
        <p className="font-bold text-red-800">{error || "Report unavailable"}</p>
        <Link to="/history" className="mt-3 inline-block text-sm font-extrabold text-crop-700 underline">
          Back to Past Checks
        </Link>
      </div>
    );
  }

  const speakSummary = `${report.report_title}. Status is ${report.prediction_status || report.severity}. Certainty is ${report.confidence_percent} percent. Recommended steps: ${report.treatments.join(". ")}`;

  return (
    <div className="space-y-5">
      <div className="no-print flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 rounded-xl border border-oat-200 bg-white px-4 py-2 text-sm font-bold text-soil-800 hover:border-crop-600"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Back to History</span>
        </Link>

        <div className="flex flex-wrap gap-2">
          <SpeakButton text={speakSummary} label="Hear Report" />
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 rounded-full bg-crop-700 px-4 py-2 text-sm font-extrabold text-white hover:bg-crop-800"
          >
            <Printer className="h-4 w-4" />
            <span>Print / Save PDF</span>
          </button>
        </div>
      </div>

      <article className="print-clean space-y-6 rounded-3xl border border-oat-200 bg-white p-6 shadow-card sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-oat-200 pb-5">
          <div>
            <div className="inline-flex items-center gap-2 text-xs font-extrabold uppercase text-crop-700">
              <CropPulseMark size="xs" />
              <span>CropPulse Simple Farm Report</span>
            </div>
            <h1 className="mt-1.5 text-2xl font-extrabold text-soil-900">{report.disease_name}</h1>
            <p className="mt-1 text-sm font-semibold text-soil-700">
              Crop: {report.crop_type || "Detected Leaf"} · Date:{" "}
              {new Date(report.created_at).toLocaleString()} · Certainty:{" "}
              {report.confidence_percent}%
            </p>
          </div>
          <DiseaseStatusBadge status={report.prediction_status || "UNCERTAIN"} />
        </div>

        {(report.uncertainty_reason || report.crop_warning || report.quality_warning) && (
          <div className="rounded-2xl border-2 border-harvest-400 bg-harvest-50 p-4 text-sm font-semibold text-soil-900">
            <div className="flex items-start gap-2.5">
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-harvest-600" />
              <p>{report.uncertainty_reason || report.quality_warning || report.crop_warning}</p>
            </div>
          </div>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl border border-oat-200 bg-oat-50 p-3">
            <p className="mb-2 text-xs font-extrabold uppercase text-soil-700">Leaf Photo</p>
            <LeafImage
              src={resolveApiUrl(report.image_url)}
              alt={report.disease_name}
              className="h-56 w-full rounded-xl bg-white object-contain"
            />
          </div>

          {fullPred?.explanation_available && fullPred?.explanation_data_uri && (
            <div className="rounded-2xl border border-oat-200 bg-oat-50 p-3">
              <p className="mb-2 text-xs font-extrabold uppercase text-soil-700">
                Where the App Looked (Grad-CAM)
              </p>
              <img
                src={fullPred.explanation_data_uri}
                alt="Grad-CAM highlight"
                className="h-56 w-full rounded-xl bg-white object-contain"
              />
            </div>
          )}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-2xl border border-crop-200 bg-crop-50/50 p-4">
            <h2 className="text-base font-extrabold text-crop-800">Safe Care Steps</h2>
            <ul className="mt-2 space-y-2 text-sm font-medium text-soil-900">
              {report.treatments.map((t, idx) => (
                <li key={idx}>• {t}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-oat-200 bg-oat-50 p-4">
            <h2 className="text-base font-extrabold text-soil-900">Prevention Checklist</h2>
            <ul className="mt-2 space-y-2 text-sm font-medium text-soil-800">
              {report.prevention_tips.map((p, idx) => (
                <li key={idx}>• {p}</li>
              ))}
            </ul>
          </div>
        </div>
      </article>
    </div>
  );
}
