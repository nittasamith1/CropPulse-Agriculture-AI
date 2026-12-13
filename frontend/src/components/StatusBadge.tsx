import { AlertTriangle, CheckCircle2, HelpCircle, ShieldAlert } from "lucide-react";

export function DiseaseStatusBadge({ status }: { status: string }) {
  if (status === "HEALTHY") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-emerald-100 px-4 py-1.5 text-sm font-bold text-emerald-900">
        <CheckCircle2 className="h-4 w-4 text-emerald-700" />
        Plant Looks Healthy
      </span>
    );
  }
  if (status === "DISEASE_DETECTED") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-red-100 px-4 py-1.5 text-sm font-bold text-red-900">
        <AlertTriangle className="h-4 w-4 text-red-700" />
        Disease Signs Found
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-2 rounded-full bg-harvest-100 px-4 py-1.5 text-sm font-bold text-harvest-600">
      <HelpCircle className="h-4 w-4 text-harvest-600" />
      Uncertain — Take Clearer Photo
    </span>
  );
}

export function RiskLevelBadge({ level }: { level: string }) {
  const norm = level.toLowerCase();
  if (norm === "low") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-emerald-100 px-4 py-1.5 text-sm font-bold text-emerald-900">
        <CheckCircle2 className="h-4 w-4 text-emerald-700" />
        Low Risk (Safe)
      </span>
    );
  }
  if (norm === "medium") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-harvest-100 px-4 py-1.5 text-sm font-bold text-harvest-600">
        <AlertTriangle className="h-4 w-4 text-harvest-600" />
        Medium Risk (Watch)
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-2 rounded-full bg-red-100 px-4 py-1.5 text-sm font-bold text-red-900">
      <ShieldAlert className="h-4 w-4 text-red-700" />
      High Risk (Act Early)
    </span>
  );
}
