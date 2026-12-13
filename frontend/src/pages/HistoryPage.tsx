import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Camera, CloudSunRain, FileText, History } from "lucide-react";
import { apiClient, resolveApiUrl } from "../api/client";
import { LeafImage } from "../components/LeafImage";
import { DiseaseStatusBadge, RiskLevelBadge } from "../components/StatusBadge";
import type { DiseasePrediction, RiskPrediction } from "../types/api";

export function HistoryPage() {
  const [tab, setTab] = useState<"disease" | "risk">("disease");
  const [filterStatus, setFilterStatus] = useState<string>("ALL");
  const [diseaseItems, setDiseaseItems] = useState<DiseasePrediction[]>([]);
  const [riskItems, setRiskItems] = useState<RiskPrediction[]>([]);
  const [loading, setLoading] = useState(true);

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

  const filteredDisease =
    filterStatus === "ALL"
      ? diseaseItems
      : diseaseItems.filter((item) => item.prediction_status === filterStatus);

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-oat-200 bg-white p-6 shadow-card">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-oat-100 px-3 py-1 text-xs font-extrabold text-soil-800">
          <History className="h-3.5 w-3.5 text-crop-700" /> PAST FARM CHECKS
        </span>
        <h1 className="mt-2 text-2xl font-extrabold text-soil-900 sm:text-3xl">
          Your Saved Checks
        </h1>
        <p className="mt-1 text-sm font-medium text-soil-700">
          Review past leaf photos, print simple reports, or see earlier weather risk levels.
        </p>
      </div>

      {/* Big Friendly Tabs */}
      <div className="grid grid-cols-2 gap-3">
        <button
          type="button"
          onClick={() => setTab("disease")}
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
          onClick={() => setTab("risk")}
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
                <span className="text-xs font-bold text-soil-700">
                  {new Date(r.created_at).toLocaleDateString()}
                </span>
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
