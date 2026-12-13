import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Camera,
  CheckCircle2,
  ChevronRight,
  CloudSunRain,
  FileText,
  History,
  MessageCircleHeart,
  ShieldAlert,
} from "lucide-react";
import { apiClient, resolveApiUrl } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { CropPulseMark } from "../components/CropPulseLogo";
import { LeafImage } from "../components/LeafImage";
import { DiseaseStatusBadge } from "../components/StatusBadge";
import { SpeakButton } from "../components/SpeakButton";
import type { DashboardSummary } from "../types/api";

export function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient
      .getDashboard()
      .then(setSummary)
      .catch(() => setSummary(null))
      .finally(() => setLoading(false));
  }, []);

  const firstName = user?.name?.split(" ")[0] || "Farmer";

  return (
    <div className="space-y-7">
      {/* Executive Sunlit Agricultural Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-crop-800/10 bg-gradient-to-br from-crop-800 via-crop-700 to-crop-500 p-6 text-white shadow-soft sm:p-8">
        <div className="pointer-events-none absolute -right-12 -top-12 h-52 w-52 rounded-full bg-harvest-200/15 blur-2xl" />
        <div className="relative flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <span className="inline-flex items-center gap-2 rounded-full border border-white/20 bg-white/10 py-1 pl-1.5 pr-3 text-xs font-extrabold uppercase tracking-wider text-harvest-100 backdrop-blur-sm">
              <CropPulseMark size="xs" className="border border-white/25" />
              <span>CropPulse AI Advisory</span>
            </span>
            <h1 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Welcome back, {firstName}
            </h1>
            <p className="mt-2 max-w-2xl text-sm font-medium leading-relaxed text-crop-50 sm:text-base">
              Pick one action below to scan a crop leaf, inspect weather fungus risk, or talk with
              our Farm Helper in simple words.
            </p>
          </div>
          <SpeakButton
            text={`Hello ${firstName}. Welcome to CropPulse. Tap Check Leaf Photo to scan a plant leaf, Weather Risk to check heat and rain danger, or Farm Helper to ask a question.`}
            label="Hear Guide"
            className="self-start border-white/30 bg-white/15 text-white backdrop-blur-sm hover:bg-white/25"
          />
        </div>
      </section>

      {/* Big Visual Action Tiles (Simple Icon + 3-4 Word Labels) */}
      <section className="grid gap-4 sm:grid-cols-3">
        <Link
          to="/detect"
          className="group flex flex-col justify-between rounded-3xl border-2 border-crop-200 bg-white p-6 shadow-card transition hover:-translate-y-0.5 hover:border-crop-600"
        >
          <div>
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-crop-100 text-crop-700">
              <Camera className="h-8 w-8" />
            </div>
            <h2 className="mt-4 text-xl font-extrabold text-soil-900">Check Leaf Photo</h2>
            <p className="mt-1.5 text-sm font-medium text-soil-700">
              Take or upload a photo of a spotted leaf to find what is wrong.
            </p>
          </div>
          <div className="mt-5 inline-flex items-center gap-1.5 text-sm font-extrabold text-crop-700 group-hover:gap-2.5 transition-all">
            <span>Start Leaf Check</span>
            <ChevronRight className="h-4 w-4" />
          </div>
        </Link>

        <Link
          to="/risk"
          className="group flex flex-col justify-between rounded-3xl border-2 border-harvest-200 bg-white p-6 shadow-card transition hover:-translate-y-0.5 hover:border-harvest-500"
        >
          <div>
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-harvest-100 text-harvest-600">
              <CloudSunRain className="h-8 w-8" />
            </div>
            <h2 className="mt-4 text-xl font-extrabold text-soil-900">Weather Risk Check</h2>
            <p className="mt-1.5 text-sm font-medium text-soil-700">
              See if heat, dampness, and rain today can bring crop fungus.
            </p>
          </div>
          <div className="mt-5 inline-flex items-center gap-1.5 text-sm font-extrabold text-harvest-600 group-hover:gap-2.5 transition-all">
            <span>Check Weather Risk</span>
            <ChevronRight className="h-4 w-4" />
          </div>
        </Link>

        <Link
          to="/assistant"
          className="group flex flex-col justify-between rounded-3xl border-2 border-sky-200 bg-white p-6 shadow-card transition hover:-translate-y-0.5 hover:border-sky-600"
        >
          <div>
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-sky-100 text-sky-700">
              <MessageCircleHeart className="h-8 w-8" />
            </div>
            <h2 className="mt-4 text-xl font-extrabold text-soil-900">Ask Farm Helper</h2>
            <p className="mt-1.5 text-sm font-medium text-soil-700">
              Ask about watering, yellow leaves, or safe crop care in plain words.
            </p>
          </div>
          <div className="mt-5 inline-flex items-center gap-1.5 text-sm font-extrabold text-sky-700 group-hover:gap-2.5 transition-all">
            <span>Chat Now</span>
            <ChevronRight className="h-4 w-4" />
          </div>
        </Link>
      </section>

      {/* Simple Farm Health Snapshot */}
      <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-2xl border border-oat-200 bg-white p-4 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-soil-700">
            <Camera className="h-4 w-4 text-crop-700" />
            <span>Total Leaf Scans</span>
          </div>
          <p className="mt-2 text-3xl font-extrabold text-soil-900">
            {loading ? "—" : summary?.total_disease_predictions ?? 0}
          </p>
        </div>

        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-emerald-800">
            <CheckCircle2 className="h-4 w-4 text-emerald-700" />
            <span>Healthy Leaves</span>
          </div>
          <p className="mt-2 text-3xl font-extrabold text-emerald-900">
            {loading ? "—" : summary?.healthy_count ?? 0}
          </p>
        </div>

        <div className="rounded-2xl border border-red-200 bg-red-50/70 p-4 shadow-sm">
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-red-800">
            <ShieldAlert className="h-4 w-4 text-red-700" />
            <span>Need Attention</span>
          </div>
          <p className="mt-2 text-3xl font-extrabold text-red-900">
            {loading ? "—" : summary?.diseased_count ?? 0}
          </p>
        </div>

        <Link
          to="/history"
          className="flex flex-col justify-between rounded-2xl border border-oat-200 bg-oat-100/80 p-4 shadow-sm transition hover:bg-oat-100"
        >
          <div className="flex items-center gap-2 text-xs font-bold uppercase text-soil-800">
            <History className="h-4 w-4 text-crop-700" />
            <span>Past Records</span>
          </div>
          <div className="mt-2 inline-flex items-center gap-1 text-sm font-extrabold text-crop-700">
            <span>View All</span>
            <ChevronRight className="h-4 w-4" />
          </div>
        </Link>
      </section>

      {/* Recent Diagnoses */}
      <section className="rounded-3xl border border-oat-200 bg-white p-5 shadow-card sm:p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-extrabold text-soil-900">Recent Leaf Checks</h2>
          <Link to="/history" className="text-sm font-bold text-crop-700 hover:underline">
            See All History →
          </Link>
        </div>

        {loading ? (
          <p className="mt-4 text-sm font-medium text-soil-700">Loading your past checks...</p>
        ) : !summary?.recent_disease_predictions?.length ? (
          <div className="mt-4 rounded-2xl border border-dashed border-oat-300 bg-oat-50 p-6 text-center">
            <p className="text-base font-bold text-soil-800">No leaf photos checked yet</p>
            <p className="mt-1 text-sm text-soil-700">
              Tap "Check Leaf Photo" above to inspect your first plant leaf.
            </p>
          </div>
        ) : (
          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            {summary.recent_disease_predictions.slice(0, 4).map((item) => (
              <div
                key={item.prediction_id}
                className="flex items-center gap-4 rounded-2xl border border-oat-200 bg-oat-50/50 p-3.5"
              >
                <LeafImage
                  src={resolveApiUrl(item.image_url)}
                  alt={item.disease_name}
                  className="h-16 w-16 shrink-0 rounded-xl border border-oat-200 object-cover"
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-extrabold text-soil-900">
                    {item.disease_name}
                  </p>
                  <div className="mt-1">
                    <DiseaseStatusBadge status={item.prediction_status} />
                  </div>
                </div>
                <Link
                  to={`/report/${item.prediction_id}`}
                  className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-oat-200 bg-white px-3 py-2 text-xs font-bold text-soil-800 hover:border-crop-600 hover:text-crop-700"
                >
                  <FileText className="h-4 w-4" />
                  <span>Report</span>
                </Link>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
