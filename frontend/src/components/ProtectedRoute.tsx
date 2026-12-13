import React from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { CropPulseMark } from "./CropPulseLogo";

export function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-oat-50 text-crop-800">
        <div className="animate-bounce">
          <CropPulseMark size="lg" />
        </div>
        <p className="mt-4 text-base font-bold">Loading CropPulse...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}
