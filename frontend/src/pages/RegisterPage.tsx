import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Lock, Mail, MapPin, User } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../api/client";
import { CropPulseMark } from "../components/CropPulseLogo";

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [stateName, setStateName] = useState("");
  const [district, setDistrict] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register({
        name: name.trim(),
        email: email.trim(),
        password,
        state: stateName.trim() || undefined,
        district: district.trim() || undefined,
      });
      navigate("/");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not create account. Password must be at least 8 characters with letters & numbers."
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-oat-50 via-crop-50/50 to-harvest-50 px-4 py-10">
      <div className="w-full max-w-md rounded-3xl border border-oat-200 bg-white p-7 shadow-card sm:p-9">
        <div className="flex flex-col items-center text-center">
          <CropPulseMark size="lg" />
          <h1 className="mt-4 text-2xl font-extrabold text-soil-900">Create Farmer Account</h1>
          <p className="mt-1.5 text-sm font-medium text-soil-700">
            Save all your leaf checkups & farm advice in one simple place.
          </p>
        </div>

        {error && (
          <div className="mt-5 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-800">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="mb-1 block text-sm font-bold text-soil-800">Your Name</label>
            <div className="relative">
              <User className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-soil-700/60" />
              <input
                type="text"
                required
                minLength={2}
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Ramesh Kumar"
                className="w-full rounded-2xl border border-oat-200 bg-oat-50 py-3 pl-11 pr-4 text-base font-medium outline-none focus:border-crop-600 focus:bg-white"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-bold text-soil-800">Email Address</label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-soil-700/60" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="farmer@example.com"
                className="w-full rounded-2xl border border-oat-200 bg-oat-50 py-3 pl-11 pr-4 text-base font-medium outline-none focus:border-crop-600 focus:bg-white"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-bold text-soil-800">
              Password (8+ chars, letters & a number)
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-soil-700/60" />
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Create a password"
                className="w-full rounded-2xl border border-oat-200 bg-oat-50 py-3 pl-11 pr-4 text-base font-medium outline-none focus:border-crop-600 focus:bg-white"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-bold text-soil-700">State (Optional)</label>
              <div className="relative">
                <MapPin className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-soil-700/50" />
                <input
                  type="text"
                  value={stateName}
                  onChange={(e) => setStateName(e.target.value)}
                  placeholder="Andhra Pradesh"
                  className="w-full rounded-2xl border border-oat-200 bg-oat-50 py-2.5 pl-9 pr-3 text-sm outline-none focus:border-crop-600 focus:bg-white"
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-soil-700">
                District (Optional)
              </label>
              <input
                type="text"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                placeholder="Guntur"
                className="w-full rounded-2xl border border-oat-200 bg-oat-50 py-2.5 px-3 text-sm outline-none focus:border-crop-600 focus:bg-white"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-crop-700 px-5 py-3.5 text-base font-extrabold text-white shadow-soft transition hover:bg-crop-800 disabled:opacity-60"
          >
            <span>{busy ? "Creating Account..." : "Create Account"}</span>
            <ArrowRight className="h-5 w-5" />
          </button>
        </form>

        <p className="mt-6 text-center text-sm font-medium text-soil-700">
          Already have an account?{" "}
          <Link to="/login" className="font-extrabold text-crop-700 underline underline-offset-4">
            Sign In
          </Link>
        </p>
      </div>
    </div>
  );
}
