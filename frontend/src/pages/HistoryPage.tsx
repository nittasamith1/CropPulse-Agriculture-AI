import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Camera,
  CheckCircle2,
  CloudSunRain,
  FileText,
  History,
  Trash2,
} from "lucide-react";
import { apiClient, ApiError, resolveApiUrl } from "../api/client";
import { LeafImage } from "../components/LeafImage";
import { DiseaseStatusBadge, RiskLevelBadge } from "../components/StatusBadge";
import type { DiseasePrediction, RiskPrediction } from "../types/api";

export function HistoryPage() {
  const [tab, setTab] = useState<"disease" | "risk">("disease");
  const [filterStatus, setFilterStatus] = useState<string>("ALL");
  const [diseaseItems, setDiseaseItems] = useState<DiseasePrediction[]>([]);
  const [riskItems, setRiskItems] = useState<RiskPrediction[]>([]);
  const [loading, setLoading] = useState(true);

  const [confirmScope, setConfirmScope] = useState<"all" | "disease" | "risk" | null>(null);
  const [clearing, setClearing] = useState(false);
  const [statusMessage, setStatusMessage] = useState("");
  const [errorMessage, setErrorMessage] = useState("");

  useEffect(() => {
    Promise.all([apiClient.getDiseaseHistory(1, 50), apiClient.getRiskHistory(1, 50)])
      .then(([dRes, rRes]) => {
        setDiseaseItems(dRes.disease_predictions || []);
        setRiskItems(rRes.risk_assessments || []);
      })
      .catch(() => {
        setDiseaseItems([]);
        setRiskItems([]);
      })
      .finally(() => setLoading(false));
  }, []);

  const handleClearScope = async (scope: "all" | "disease" | "risk") => {
    setClearing(true);
    setErrorMessage("");
    setStatusMessage("");
    try {
      const res = await apiClient.clearHistory(scope);
      if (scope === "disease" || scope === "all") {
        setDiseaseItems([]);
      }
      if (scope === "risk" || scope === "all") {
        setRiskItems([]);
      }
      setConfirmScope(null);
      const removedTotal =
        res.deleted_disease_count +
        res.deleted_risk_count +
        res.deleted_chat_sessions_count;
      setStatusMessage(
        removedTotal > 0
          ? `Cleared ${removedTotal} saved record${removedTotal === 1 ? "" : "s"} and optimized database storage.`
          : "History is already clean and optimized."
      );
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Could not clear history right now."
      );
    } finally {
      setClearing(false);
    }
  };

  const handleDeleteDiseaseItem = async (predictionId: string) => {
    setErrorMessage("");
    try {
      await apiClient.deleteDiseaseHistoryItem(predictionId);
      setDiseaseItems((prev) => prev.filter((item) => item.prediction_id !== predictionId));
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Could not delete that leaf check."
      );
    }
  };

  const handleDeleteRiskItem = async (assessmentId: string) => {
    setErrorMessage("");
    try {
      await apiClient.deleteRiskHistoryItem(assessmentId);
      setRiskItems((prev) => prev.filter((item) => item.assessment_id !== assessmentId));
    } catch (err) {
      setErrorMessage(
        err instanceof ApiError ? err.message : "Could not delete that weather check."
      );
    }
  };

  const filteredDisease =
    filterStatus === "ALL"
      ? diseaseItems
      : diseaseItems.filter((item) => item.prediction_status === filterStatus);

  const hasAnyRecords = diseaseItems.length > 0 || riskItems.length > 0;

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-oat-200 bg-white p-6 shadow-card">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-oat-100 px-3 py-1 text-xs font-extrabold text-soil-800">
              <History className="h-3.5 w-3.5 text-crop-700" /> PAST FARM CHECKS
            </span>
            <h1 className="mt-2 text-2xl font-extrabold text-soil-900 sm:text-3xl">
              Your Saved Checks
            </h1>
            <p className="mt-1 text-sm font-medium text-soil-700">
              Review past leaf photos, print simple reports, or clear old history cleanly.
            </p>
          </div>

          {hasAnyRecords && (
            <div className="flex flex-wrap gap-2">
              {tab === "disease" && diseaseItems.length > 0 && (
                <button
                  type="button"
                  onClick={() => setConfirmScope("disease")}
                  className="inline-flex items-center gap-1.5 rounded-2xl border border-oat-300 bg-oat-50 px-3.5 py-2 text-xs font-extrabold text-soil-800 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Clear Leaf Checks</span>
                </button>
              )}
              {tab === "risk" && riskItems.length > 0 && (
                <button
                  type="button"
                  onClick={() => setConfirmScope("risk")}
                  className="inline-flex items-center gap-1.5 rounded-2xl border border-oat-300 bg-oat-50 px-3.5 py-2 text-xs font-extrabold text-soil-800 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Clear Weather Checks</span>
                </button>
              )}
              <button
                type="button"
                onClick={() => setConfirmScope("all")}
                className="inline-flex items-center gap-1.5 rounded-2xl border border-red-200 bg-red-50 px-3.5 py-2 text-xs font-extrabold text-red-700 transition hover:bg-red-100"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Clear All History</span>
              </button>
            </div>
          )}
        </div>

        {confirmScope && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-red-200 bg-red-50/80 px-4 py-3 text-sm">
            <div className="flex items-center gap-2 font-bold text-red-900">
              <AlertTriangle className="h-5 w-5 shrink-0 text-red-600" />
              <span>
                {confirmScope === "all"
                  ? "Delete all saved leaf checks, weather checks, and chat history permanently?"
                  : confirmScope === "disease"
                  ? `Delete all ${diseaseItems.length} saved leaf photo checks permanently?`
                  : `Delete all ${riskItems.length} saved weather risk checks permanently?`}
              </span>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={clearing}
                onClick={() => setConfirmScope(null)}
                className="rounded-xl border border-oat-300 bg-white px-3.5 py-1.5 text-xs font-extrabold text-soil-800 hover:bg-oat-100"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={clearing}
                onClick={() => handleClearScope(confirmScope)}
                className="rounded-xl bg-red-700 px-4 py-1.5 text-xs font-extrabold text-white hover:bg-red-800 disabled:opacity-60"
              >
                {clearing ? "Clearing..." : "Yes, Clear Now"}
              </button>
            </div>
          </div>
        )}

        {statusMessage && (
          <div className="mt-4 flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-bold text-emerald-900">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />
            <span>{statusMessage}</span>
          </div>
        )}

        {errorMessage && (
          <div className="mt-4 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-bold text-red-800">
            {errorMessage}
          </div>
        )}
      </div>

      {/* Big Friendly Tabs */}
      <div className="grid grid-cols-2 gap-3">
        <button
          type="button"
          onClick={() => {
            setTab("disease");
            setConfirmScope(null);
          }}
          className={`flex items-center justify-center gap-2 rounded-2xl border-2 px-4 py-3.5 text-sm font-extrabold transition ${
            tab === "disease"
              ? "border-crop-700 bg-crop-700 text-white shadow-soft"
              : "border-oat-200 bg-white text-soil-800 hover:border-crop-200"
          }`}
        >
          <Camera className="h-5 w-5" />
          <span>Leaf Photo Checks ({diseaseItems.length})</span>
        </button>

        <button
          type="button"
          onClick={() => {
            setTab("risk");
            setConfirmScope(null);
          }}
          className={`flex items-center justify-center gap-2 rounded-2xl border-2 px-4 py-3.5 text-sm font-extrabold transition ${
            tab === "risk"
              ? "border-harvest-500 bg-harvest-500 text-white shadow-sm"
              : "border-oat-200 bg-white text-soil-800 hover:border-harvest-200"
          }`}
        >
          <CloudSunRain className="h-5 w-5" />
          <span>Weather Risk Checks ({riskItems.length})</span>
        </button>
      </div>

      {loading ? (
        <div className="rounded-3xl border border-oat-200 bg-white p-8 text-center font-bold text-soil-700">
          Loading saved records...
        </div>
      ) : tab === "disease" ? (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {[
              { id: "ALL", label: "All Photos" },
              { id: "HEALTHY", label: "Healthy" },
              { id: "DISEASE_DETECTED", label: "Disease Found" },
              { id: "UNCERTAIN", label: "Uncertain" },
            ].map((f) => (
              <button
                key={f.id}
                type="button"
                onClick={() => setFilterStatus(f.id)}
                className={`rounded-full px-4 py-1.5 text-xs font-extrabold transition ${
                  filterStatus === f.id
                    ? "bg-crop-700 text-white"
                    : "border border-oat-200 bg-white text-soil-800 hover:bg-oat-100"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>

          {!filteredDisease.length ? (
            <div className="rounded-3xl border border-dashed border-oat-300 bg-white p-8 text-center">
              <p className="text-base font-bold text-soil-800">No leaf checks match this filter</p>
              <Link
                to="/detect"
                className="mt-3 inline-block rounded-2xl bg-crop-700 px-5 py-2.5 text-sm font-extrabold text-white"
              >
                Check a Leaf Photo
              </Link>
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {filteredDisease.map((item) => (
                <div
                  key={item.prediction_id}
                  className="flex flex-col justify-between gap-4 rounded-3xl border border-oat-200 bg-white p-4 shadow-card"
                >
                  <div className="flex items-start gap-4">
                    <LeafImage
                      src={resolveApiUrl(item.image_url)}
                      alt={item.disease_name}
                      className="h-20 w-20 shrink-0 rounded-2xl border border-oat-200 object-cover"
                    />
                    <div className="min-w-0 flex-1">
                      <DiseaseStatusBadge status={item.prediction_status} />
                      <h2 className="mt-2 truncate text-base font-extrabold text-soil-900">
                        {item.disease_name}
                      </h2>
                      <p className="mt-0.5 text-xs font-semibold text-soil-700">
                        {item.crop_type || "Leaf"} · Certainty: {Math.round(item.confidence * 100)}% ·{" "}
                        {new Date(item.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Link
                      to={`/report/${item.prediction_id}`}
                      className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-crop-50 px-3 py-2 text-xs font-extrabold text-crop-800 hover:bg-crop-100"
                    >
                      <FileText className="h-4 w-4" />
                      <span>Open Simple Report</span>
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleDeleteDiseaseItem(item.prediction_id)}
                      title="Delete this leaf check"
                      aria-label="Delete this leaf check"
                      className="inline-flex items-center justify-center rounded-xl border border-oat-200 bg-white px-3 py-2 text-xs font-bold text-soil-700 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : !riskItems.length ? (
        <div className="rounded-3xl border border-dashed border-oat-300 bg-white p-8 text-center">
          <p className="text-base font-bold text-soil-800">No weather risk checks saved yet</p>
          <Link
            to="/risk"
            className="mt-3 inline-block rounded-2xl bg-harvest-500 px-5 py-2.5 text-sm font-extrabold text-white"
          >
            Check Weather Risk
          </Link>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {riskItems.map((r) => (
            <div
              key={r.assessment_id}
              className="space-y-3 rounded-3xl border border-oat-200 bg-white p-5 shadow-card"
            >
              <div className="flex items-center justify-between">
                <RiskLevelBadge level={r.risk_level} />
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-soil-700">
                    {new Date(r.created_at).toLocaleDateString()}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleDeleteRiskItem(r.assessment_id)}
                    title="Delete this weather check"
                    aria-label="Delete this weather check"
                    className="rounded-lg p-1 text-soil-700 transition hover:bg-red-50 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <div className="flex items-baseline justify-between">
                <h2 className="text-lg font-extrabold text-soil-900">{r.crop_type}</h2>
                <span className="text-base font-extrabold text-soil-900">
                  Score: {r.risk_score}/100
                </span>
              </div>
              <p className="text-xs font-semibold text-soil-700">
                🌡️ {r.temperature}°C · 💧 {r.humidity}% · 🌧️ {r.rainfall}mm
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
