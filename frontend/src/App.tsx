import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { apiClient } from "./api/client";
import { AuthProvider } from "./context/AuthContext";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DetectPage } from "./pages/DetectPage";
import { RiskPage } from "./pages/RiskPage";
import { AssistantPage } from "./pages/AssistantPage";
import { HistoryPage } from "./pages/HistoryPage";
import { ReportPage } from "./pages/ReportPage";

function Wrapped({ children }: { children: React.ReactNode }) {
  return (
    <ProtectedRoute>
      <Layout>{children}</Layout>
    </ProtectedRoute>
  );
}

export default function App() {
  useEffect(() => {
    void apiClient.wakeUpServer();
  }, []);

  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route
            path="/"
            element={
              <Wrapped>
                <DashboardPage />
              </Wrapped>
            }
          />
          <Route
            path="/detect"
            element={
              <Wrapped>
                <DetectPage />
              </Wrapped>
            }
          />
          <Route
            path="/risk"
            element={
              <Wrapped>
                <RiskPage />
              </Wrapped>
            }
          />
          <Route
            path="/assistant"
            element={
              <Wrapped>
                <AssistantPage />
              </Wrapped>
            }
          />
          <Route
            path="/history"
            element={
              <Wrapped>
                <HistoryPage />
              </Wrapped>
            }
          />
          <Route
            path="/report/:id"
            element={
              <Wrapped>
                <ReportPage />
              </Wrapped>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
