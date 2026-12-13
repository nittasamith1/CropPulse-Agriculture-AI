import React, { useEffect, useRef, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Camera,
  ChevronDown,
  CloudSunRain,
  History,
  Home,
  LogOut,
  MapPin,
  MessageCircleHeart,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { CropPulseBrand } from "./CropPulseLogo";

const NAV_ITEMS = [
  { to: "/", label: "Home", icon: Home },
  { to: "/detect", label: "Leaf Scan", icon: Camera },
  { to: "/risk", label: "Weather Risk", icon: CloudSunRain },
  { to: "/assistant", label: "Farm Helper", icon: MessageCircleHeart },
  { to: "/history", label: "Past Checks", icon: History },
];

function getInitials(name?: string): string {
  if (!name) return "F";
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const handleLogout = async () => {
    setMenuOpen(false);
    await logout();
    navigate("/login");
  };

  const firstName = user?.name?.split(" ")[0] || "Farmer";
  const initials = getInitials(user?.name);
  const locationLabel = [user?.district, user?.state].filter(Boolean).join(", ");

  return (
    <div className="min-h-screen bg-oat-50 pb-24 md:pb-12">
      {/* Frosted Elevated Navigation Header */}
      <header className="sticky top-0 z-30 border-b border-oat-200/80 bg-white/90 backdrop-blur-xl shadow-[0_1px_16px_rgba(27,36,25,0.04)]">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          {/* Brand Emblem */}
          <NavLink to="/" className="group shrink-0">
            <CropPulseBrand size="md" />
          </NavLink>

          {/* Desktop Segmented Navigation Dock */}
          <nav
            aria-label="Primary Navigation"
            className="hidden items-center gap-1 rounded-full border border-oat-200/90 bg-oat-100/75 p-1 shadow-[inset_0_1px_2px_rgba(27,36,25,0.04)] md:flex"
          >
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `group flex items-center gap-2 rounded-full px-4 py-2 text-[13px] font-bold tracking-tight transition-all duration-200 ${
                    isActive
                      ? "bg-gradient-to-r from-crop-700 to-crop-600 text-white shadow-[0_4px_12px_-2px_rgba(27,94,32,0.38)]"
                      : "text-soil-800/80 hover:bg-white hover:text-crop-800 hover:shadow-sm"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={`h-4 w-4 transition-colors ${
                        isActive
                          ? "text-harvest-200"
                          : "text-crop-700/70 group-hover:text-crop-700"
                      }`}
                    />
                    <span>{label}</span>
                  </>
                )}
              </NavLink>
            ))}
          </nav>

          {/* User Account Trigger & Dropdown */}
          <div className="relative shrink-0" ref={menuRef}>
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-expanded={menuOpen}
              aria-haspopup="menu"
              className={`group flex items-center gap-2.5 rounded-full border bg-white py-1.5 pl-1.5 pr-3.5 shadow-sm transition-all duration-200 hover:border-crop-200 hover:shadow-md ${
                menuOpen
                  ? "border-crop-500 ring-2 ring-crop-100"
                  : "border-oat-200/90"
              }`}
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-crop-700 via-crop-600 to-crop-500 text-xs font-extrabold tracking-wide text-harvest-100 ring-2 ring-harvest-100 shadow-sm">
                {initials}
              </span>
              <div className="hidden text-left sm:block">
                <span className="block text-sm font-bold leading-tight text-soil-900">
                  {firstName}
                </span>
                <span className="mt-0.5 flex items-center gap-1 text-[11px] font-semibold capitalize leading-none text-crop-700">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  <span>{user?.role || "Farmer"}</span>
                </span>
              </div>
              <ChevronDown
                className={`h-4 w-4 text-soil-700/70 transition-transform duration-200 group-hover:text-crop-700 ${
                  menuOpen ? "rotate-180 text-crop-700" : ""
                }`}
              />
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 mt-2.5 w-72 origin-top-right overflow-hidden rounded-3xl border border-oat-200 bg-white shadow-[0_20px_44px_-10px_rgba(27,36,25,0.18)]"
              >
                <div className="flex items-center gap-3 border-b border-oat-200/80 bg-gradient-to-br from-oat-50 via-white to-crop-50/60 p-4">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-crop-700 via-crop-600 to-crop-500 text-sm font-extrabold text-harvest-100 ring-2 ring-harvest-100 shadow-sm">
                    {initials}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-extrabold text-soil-900">
                      {user?.name || "Farmer Account"}
                    </p>
                    <p className="truncate text-xs font-medium text-soil-700">{user?.email}</p>
                  </div>
                </div>

                <div className="space-y-3 p-4">
                  <div className="space-y-2 rounded-2xl border border-oat-200/70 bg-oat-50/80 px-3.5 py-2.5 text-xs">
                    <div className="flex items-center justify-between font-semibold text-soil-800">
                      <span className="inline-flex items-center gap-1.5">
                        <ShieldCheck className="h-3.5 w-3.5 text-crop-700" />
                        Account Role
                      </span>
                      <span className="rounded-full bg-crop-100 px-2.5 py-0.5 font-extrabold capitalize text-crop-800">
                        {user?.role || "Farmer"}
                      </span>
                    </div>
                    {locationLabel && (
                      <div className="flex items-center justify-between font-semibold text-soil-700">
                        <span className="inline-flex items-center gap-1.5">
                          <MapPin className="h-3.5 w-3.5 text-harvest-600" />
                          Region
                        </span>
                        <span className="truncate font-bold text-soil-900">{locationLabel}</span>
                      </div>
                    )}
                  </div>

                  <button
                    type="button"
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2.5 rounded-2xl border border-red-100 bg-red-50/50 px-3.5 py-2.5 text-left text-sm font-bold text-red-700 transition hover:border-red-200 hover:bg-red-50"
                  >
                    <LogOut className="h-4 w-4" />
                    <span>Sign Out</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">{children}</main>

      {/* Thumb-Friendly Bottom Bar for Mobile Farmers */}
      <nav className="no-print fixed bottom-0 left-0 right-0 z-30 border-t border-oat-200 bg-white/95 backdrop-blur-md shadow-[0_-4px_20px_rgba(27,36,25,0.06)] md:hidden">
        <div className="grid grid-cols-5">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center py-2.5 text-[11px] font-bold transition ${
                  isActive ? "text-crop-700" : "text-soil-700"
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={`mb-1 rounded-full px-3 py-1 transition ${
                      isActive ? "bg-crop-100 text-crop-800" : ""
                    }`}
                  >
                    <Icon className="h-5 w-5" />
                  </span>
                  <span className="truncate">{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </div>
      </nav>
    </div>
  );
}
