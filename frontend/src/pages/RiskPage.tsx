import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  CloudRain,
  CloudSunRain,
  Droplets,
  Info,
  Loader2,
  LocateFixed,
  MapPin,
  Search,
  Thermometer,
} from "lucide-react";
import { apiClient, ApiError } from "../api/client";
import { SUPPORTED_CROPS } from "../components/CropPicker";
import { SpeakButton } from "../components/SpeakButton";
import { RiskLevelBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { LiveWeatherReading, RiskPrediction } from "../types/api";

const WEATHER_PRESETS = [
  {
    label: "☀️ Hot & Dry Day",
    temperature: 34,
    humidity: 35,
    rainfall: 0,
    month: 5,
  },
  {
    label: "🌦️ Warm & Damp (Blight Risk)",
    temperature: 23,
    humidity: 86,
    rainfall: 8,
    month: 7,
  },
  {
    label: "❄️ Cool & Cloudy",
    temperature: 15,
    humidity: 78,
    rainfall: 3,
    month: 11,
  },
];

const MONTHS = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

function clampSlider(val: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, val));
}

export function RiskPage() {
  const { user } = useAuth();
  const profileLocation = [user?.district, user?.state].filter(Boolean).join(", ");

  const [cropType, setCropType] = useState("Maize");
  const [temperature, setTemperature] = useState(24);
  const [humidity, setHumidity] = useState(76);
  const [rainfall, setRainfall] = useState(2.5);
  const [month, setMonth] = useState(new Date().getMonth() + 1);

  const [locationQuery, setLocationQuery] = useState(profileLocation);
  const [weatherLoading, setWeatherLoading] = useState(false);
  const [weatherError, setWeatherError] = useState("");
  const [liveWeather, setLiveWeather] = useState<LiveWeatherReading | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<RiskPrediction | null>(null);

  const cropTypeRef = useRef(cropType);
  cropTypeRef.current = cropType;
  const autoFetchedRef = useRef(false);

  const runRiskPrediction = useCallback(
    async (
      nextCrop: string,
      nextTemp: number,
      nextHum: number,
      nextRain: number,
      nextMonth: number
    ) => {
      setBusy(true);
      setError("");
      try {
        const res = await apiClient.predictRisk({
          crop_type: nextCrop,
          temperature: nextTemp,
          humidity: nextHum,
          rainfall: nextRain,
          month: nextMonth,
        });
        setResult(res);
      } catch (err) {
        setError(
          err instanceof ApiError ? err.message : "Could not check weather risk right now."
        );
      } finally {
        setBusy(false);
      }
    },
    []
  );

  const applyLiveWeatherAndPredict = useCallback(
    async (weather: LiveWeatherReading) => {
      setLiveWeather(weather);
      setLocationQuery(weather.location_name);
      const t = clampSlider(weather.temperature, 0, 45);
      const h = clampSlider(weather.humidity, 10, 100);
      const r = clampSlider(weather.rainfall, 0, 60);
      const m = clampSlider(weather.month, 1, 12);
      setTemperature(t);
      setHumidity(h);
      setRainfall(r);
      setMonth(m);
      await runRiskPrediction(cropTypeRef.current, t, h, r, m);
    },
    [runRiskPrediction]
  );

  const fetchAutoWeatherFallback = useCallback(
    async (fallbackMsg?: string) => {
      setWeatherLoading(true);
      try {
        const weather = await apiClient.getLiveWeather({ auto: true });
        setWeatherError("");
        await applyLiveWeatherAndPredict(weather);
      } catch (err) {
        setWeatherError(
          fallbackMsg ||
            (err instanceof ApiError
              ? err.message
              : "Could not detect your location automatically. Enter your village, town, or district above.")
        );
      } finally {
        setWeatherLoading(false);
      }
    },
    [applyLiveWeatherAndPredict]
  );

  const fetchByCoords = useCallback(
    async (lat: number, lon: number) => {
      setWeatherLoading(true);
      setWeatherError("");
      try {
        const weather = await apiClient.getLiveWeather({ lat, lon });
        await applyLiveWeatherAndPredict(weather);
      } catch (err) {
        setWeatherError(
          err instanceof ApiError
            ? err.message
            : "Could not load live weather for your GPS location."
        );
      } finally {
        setWeatherLoading(false);
      }
    },
    [applyLiveWeatherAndPredict]
  );

  const fetchByLocationName = useCallback(
    async (query: string) => {
      const cleaned = query.trim();
      if (!cleaned) {
        setWeatherError("Please type a village, town, or district name.");
        return;
      }
      setWeatherLoading(true);
      setWeatherError("");
      try {
        const weather = await apiClient.getLiveWeather({ location: cleaned });
        await applyLiveWeatherAndPredict(weather);
      } catch (err) {
        setWeatherError(
          err instanceof ApiError
            ? err.message
            : "Could not load live weather for that place name."
        );
      } finally {
        setWeatherLoading(false);
      }
    },
    [applyLiveWeatherAndPredict]
  );

  const handleUseGps = useCallback(
    (fallbackToAutoOnError = false) => {
      if (!("geolocation" in navigator)) {
        if (fallbackToAutoOnError) {
          fetchAutoWeatherFallback();
        } else {
          setWeatherError("GPS is not supported on this browser. Please enter your town or district.");
        }
        return;
      }
      setWeatherLoading(true);
      setWeatherError("");
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          fetchByCoords(pos.coords.latitude, pos.coords.longitude);
        },
        (geoErr) => {
          setWeatherLoading(false);
          if (fallbackToAutoOnError) {
            fetchAutoWeatherFallback();
            return;
          }
          if (geoErr.code === geoErr.PERMISSION_DENIED) {
            setWeatherError(
              "Location permission was declined. Enter your village, town, or district name instead."
            );
          } else {
            setWeatherError(
              "Could not detect GPS coordinates right now. Please type your town or district name."
            );
          }
        },
        { enableHighAccuracy: false, timeout: 4500, maximumAge: 300000 }
      );
    },
    [fetchAutoWeatherFallback, fetchByCoords]
  );

  // Automatically fetch live weather on page open (GPS -> saved profile -> IP region fallback)
  useEffect(() => {
    if (autoFetchedRef.current) return;
    autoFetchedRef.current = true;

    let cancelled = false;
    const autoLoad = async () => {
      if ("permissions" in navigator && "geolocation" in navigator) {
        try {
          const perm = await navigator.permissions.query({ name: "geolocation" });
          if (!cancelled && perm.state === "granted") {
            handleUseGps(true);
            return;
          }
        } catch {
          // Permissions API unsupported in some browsers; fall through cleanly
        }
      }

      if (profileLocation) {
        if (!cancelled) {
          setWeatherLoading(true);
          try {
            const weather = await apiClient.getLiveWeather({ location: profileLocation });
            if (!cancelled) await applyLiveWeatherAndPredict(weather);
          } catch {
            if (!cancelled) await fetchAutoWeatherFallback();
          } finally {
            if (!cancelled) setWeatherLoading(false);
          }
        }
        return;
      }

      if (!cancelled && "geolocation" in navigator) {
        handleUseGps(true);
      } else if (!cancelled) {
        await fetchAutoWeatherFallback();
      }
    };

    autoLoad();
    return () => {
      cancelled = true;
    };
  }, [applyLiveWeatherAndPredict, fetchAutoWeatherFallback, handleUseGps, profileLocation]);

  const applyPreset = (p: (typeof WEATHER_PRESETS)[number]) => {
    setLiveWeather(null);
    setTemperature(p.temperature);
    setHumidity(p.humidity);
    setRainfall(p.rainfall);
    setMonth(p.month);
    setResult(null);
  };

  const handlePredict = async (e: React.FormEvent) => {
    e.preventDefault();
    await runRiskPrediction(cropType, temperature, humidity, rainfall, month);
  };

  const spokenText = result
    ? `Weather disease risk for ${result.crop_type} is ${result.risk_level}, with a score of ${result.risk_score} out of 100. ${result.contributing_factors.join(" ")}`
    : "";

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-harvest-200 bg-white p-6 shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-harvest-100 px-3 py-1 text-xs font-extrabold text-harvest-600">
              <CloudSunRain className="h-3.5 w-3.5" /> WEATHER DISEASE RISK
            </span>
            <h1 className="mt-2 text-2xl font-extrabold text-soil-900 sm:text-3xl">
              Check Weather Fungus Risk
            </h1>
            <p className="mt-1 text-sm font-medium text-soil-700">
              Live weather is pulled automatically for your location, or adjust the sliders below to
              test conditions.
            </p>
          </div>
          <SpeakButton
            text="Weather data loads automatically from your location. You can also search your village or tap Use My GPS, then see your crop disease risk score."
            label="Voice Guide"
          />
        </div>
      </div>

      {/* Automatic Live Location Weather Bar */}
      <section className="rounded-3xl border border-crop-200 bg-white p-5 shadow-card sm:p-6">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider text-crop-700">
              <MapPin className="h-3.5 w-3.5" />
              <span>Automatic Live Weather</span>
            </div>
            <p className="mt-0.5 text-sm font-semibold text-soil-800">
              Use GPS or enter your village/district to auto-fill temperature, humidity, and rain.
            </p>
          </div>

          <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
            <div className="relative flex-1 sm:w-64">
              <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-soil-700/60" />
              <input
                type="text"
                value={locationQuery}
                onChange={(e) => setLocationQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    fetchByLocationName(locationQuery);
                  }
                }}
                placeholder="Village, town, or district"
                className="w-full rounded-2xl border border-oat-200 bg-oat-50 py-2.5 pl-10 pr-3 text-sm font-bold text-soil-900 outline-none focus:border-crop-600 focus:bg-white"
              />
            </div>

            <button
              type="button"
              disabled={weatherLoading}
              onClick={() => fetchByLocationName(locationQuery)}
              className="inline-flex items-center justify-center gap-1.5 rounded-2xl bg-crop-700 px-4 py-2.5 text-sm font-extrabold text-white shadow-sm transition hover:bg-crop-800 disabled:opacity-60"
            >
              {weatherLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Search className="h-4 w-4" />
              )}
              <span>Get Weather</span>
            </button>

            <button
              type="button"
              disabled={weatherLoading}
              onClick={() => handleUseGps(false)}
              className="inline-flex items-center justify-center gap-1.5 rounded-2xl border-2 border-crop-200 bg-crop-50 px-4 py-2.5 text-sm font-extrabold text-crop-800 transition hover:bg-crop-100 disabled:opacity-60"
            >
              <LocateFixed className="h-4 w-4" />
              <span>Use My GPS</span>
            </button>
          </div>
        </div>

        {weatherError && (
          <div className="mt-3 rounded-2xl border border-harvest-200 bg-harvest-50 px-4 py-2.5 text-xs font-bold text-soil-900">
            {weatherError}
          </div>
        )}

        {liveWeather && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-crop-200/80 bg-gradient-to-r from-crop-50/90 via-oat-50 to-harvest-50/70 px-4 py-3 text-xs font-bold text-soil-900">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
              <span className="inline-flex items-center gap-1.5 text-crop-800">
                <MapPin className="h-3.5 w-3.5" />
                {liveWeather.location_name}
              </span>
              <span className="rounded-full bg-white px-2.5 py-0.5 text-soil-800 shadow-xs">
                {liveWeather.weather_label}
              </span>
              <span>🌡️ {liveWeather.temperature}°C</span>
              <span>💧 {liveWeather.humidity}%</span>
              <span>🌧️ {liveWeather.rainfall} mm</span>
            </div>
            <span className="text-[11px] font-semibold text-soil-700">
              Live via {liveWeather.source} ({liveWeather.observed_at.replace("T", " ")})
            </span>
          </div>
        )}
      </section>

      {/* Quick Weather Presets */}
      <div className="flex flex-wrap items-center gap-2.5">
        <span className="text-xs font-extrabold uppercase tracking-wider text-soil-700">
          Sample Scenarios:
        </span>
        {WEATHER_PRESETS.map((preset) => (
          <button
            key={preset.label}
            type="button"
            onClick={() => applyPreset(preset)}
            className="rounded-2xl border-2 border-harvest-200 bg-white px-4 py-2 text-sm font-bold text-soil-900 shadow-sm transition hover:border-harvest-500 hover:bg-harvest-50"
          >
            {preset.label}
          </button>
        ))}
      </div>

      <form
        onSubmit={handlePredict}
        className="space-y-5 rounded-3xl border border-oat-200 bg-white p-5 shadow-card sm:p-7"
      >
        <div className="grid gap-5 sm:grid-cols-2">
          {/* Crop selector */}
          <div>
            <label className="mb-1.5 block text-sm font-extrabold text-soil-900">
              Select Crop
            </label>
            <select
              value={cropType}
              onChange={(e) => {
                const nextCrop = e.target.value;
                setCropType(nextCrop);
                if (liveWeather || result) {
                  runRiskPrediction(nextCrop, temperature, humidity, rainfall, month);
                }
              }}
              className="w-full rounded-2xl border border-oat-200 bg-oat-50 px-4 py-3 text-base font-bold text-soil-900 outline-none focus:border-crop-600 focus:bg-white"
            >
              {SUPPORTED_CROPS.map((crop) => (
                <option key={crop.value} value={crop.value}>
                  {crop.emoji} {crop.label}
                </option>
              ))}
            </select>
          </div>

          {/* Month selector */}
          <div>
            <label className="mb-1.5 block text-sm font-extrabold text-soil-900">
              📅 Month: <span className="text-crop-700">{MONTHS[month - 1]}</span>
            </label>
            <div className="grid grid-cols-6 gap-1.5">
              {MONTHS.map((mName, idx) => (
                <button
                  key={mName}
                  type="button"
                  onClick={() => setMonth(idx + 1)}
                  className={`rounded-xl py-2 text-xs font-bold transition ${
                    month === idx + 1
                      ? "bg-crop-700 text-white"
                      : "bg-oat-100 text-soil-800 hover:bg-oat-200"
                  }`}
                >
                  {mName}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Visual Sliders */}
        <div className="grid gap-5 md:grid-cols-3">
          <div className="rounded-2xl border border-oat-200 bg-oat-50 p-4">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-sm font-extrabold text-soil-900">
                <Thermometer className="h-4 w-4 text-harvest-600" /> Air Warmth
              </span>
              <span className="text-lg font-extrabold text-soil-900">{temperature}°C</span>
            </div>
            <input
              type="range"
              min={0}
              max={45}
              step={0.5}
              value={temperature}
              onChange={(e) => setTemperature(Number(e.target.value))}
              className="mt-3 w-full accent-crop-700"
            />
            <div className="mt-1 flex justify-between text-[11px] font-bold text-soil-700">
              <span>❄️ Cool (0°C)</span>
              <span>🔥 Hot (45°C)</span>
            </div>
          </div>

          <div className="rounded-2xl border border-oat-200 bg-oat-50 p-4">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-sm font-extrabold text-soil-900">
                <Droplets className="h-4 w-4 text-sky-700" /> Air Moisture
              </span>
              <span className="text-lg font-extrabold text-soil-900">{humidity}%</span>
            </div>
            <input
              type="range"
              min={10}
              max={100}
              step={1}
              value={humidity}
              onChange={(e) => setHumidity(Number(e.target.value))}
              className="mt-3 w-full accent-crop-700"
            />
            <div className="mt-1 flex justify-between text-[11px] font-bold text-soil-700">
              <span>🏜️ Dry (10%)</span>
              <span>💦 Very Damp (100%)</span>
            </div>
          </div>

          <div className="rounded-2xl border border-oat-200 bg-oat-50 p-4">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-sm font-extrabold text-soil-900">
                <CloudRain className="h-4 w-4 text-sky-700" /> Rain Today
              </span>
              <span className="text-lg font-extrabold text-soil-900">{rainfall} mm</span>
            </div>
            <input
              type="range"
              min={0}
              max={60}
              step={0.5}
              value={rainfall}
              onChange={(e) => setRainfall(Number(e.target.value))}
              className="mt-3 w-full accent-crop-700"
            />
            <div className="mt-1 flex justify-between text-[11px] font-bold text-soil-700">
              <span>☀️ No Rain (0mm)</span>
              <span>🌧️ Heavy (60mm)</span>
            </div>
          </div>
        </div>

        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-bold text-red-800">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={busy}
          className="flex w-full items-center justify-center gap-2 rounded-2xl bg-crop-700 px-6 py-4 text-lg font-extrabold text-white shadow-soft transition hover:bg-crop-800 disabled:opacity-60"
        >
          <CloudSunRain className="h-5 w-5" />
          <span>{busy ? "Checking Weather Risk..." : "Check Risk Now"}</span>
        </button>
      </form>

      {result && (
        <section className="space-y-5 rounded-3xl border-2 border-harvest-200 bg-white p-5 shadow-card sm:p-7">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <RiskLevelBadge level={result.risk_level} />
              <h2 className="mt-3 text-2xl font-extrabold text-soil-900">
                Risk Score: {result.risk_score} / 100
              </h2>
              <p className="mt-1 text-sm font-medium text-soil-700">
                Disease chance: <strong>{Math.round(result.disease_probability * 100)}%</strong> ·
                Safe chance: <strong>{Math.round(result.probabilities.no_disease_probability * 100)}%</strong>
              </p>
            </div>
            <SpeakButton text={spokenText} label="Listen to Risk" />
          </div>

          {/* Traffic Light Meter */}
          <div className="h-5 w-full overflow-hidden rounded-full bg-oat-200">
            <div
              className={`h-full rounded-full transition-all ${
                result.risk_level.toLowerCase() === "low"
                  ? "bg-emerald-600"
                  : result.risk_level.toLowerCase() === "medium"
                  ? "bg-harvest-500"
                  : "bg-red-600"
              }`}
              style={{ width: `${Math.max(6, result.risk_score)}%` }}
            />
          </div>

          {result.crop_scope_warning && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-harvest-200 bg-harvest-50 p-3.5 text-sm font-semibold text-soil-900">
              <Info className="mt-0.5 h-5 w-5 shrink-0 text-harvest-600" />
              <span>{result.crop_scope_warning}</span>
            </div>
          )}

          <div className="rounded-2xl border border-oat-200 bg-oat-50 p-4">
            <h3 className="text-base font-extrabold text-soil-900">Why Is the Risk Like This?</h3>
            <ul className="mt-2.5 space-y-2 text-sm font-medium text-soil-800">
              {result.contributing_factors.map((f, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="mt-0.5 font-extrabold text-crop-700">•</span>
                  <span>{f}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}
    </div>
  );
}
