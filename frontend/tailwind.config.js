import { dirname, join } from "path";
import { fileURLToPath } from "url";

const __dirname = dirname(fileURLToPath(import.meta.url));

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    join(__dirname, "index.html"),
    join(__dirname, "src/**/*.{js,ts,jsx,tsx}"),
  ],
  theme: {
    extend: {
      colors: {
        oat: {
          50: "#FBF9F5",
          100: "#F4EFE6",
          200: "#E6E0D4",
          300: "#D2C9B8",
        },
        soil: {
          700: "#4A5248",
          800: "#2F3A2D",
          900: "#1B2419",
        },
        crop: {
          50: "#EEF8EF",
          100: "#D5EED8",
          200: "#AEDFB4",
          500: "#2E7D32",
          600: "#226526",
          700: "#1B5E20",
          800: "#134317",
        },
        harvest: {
          50: "#FFFBEB",
          100: "#FEF3C7",
          200: "#FDE68A",
          500: "#D97706",
          600: "#B45309",
        },
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        card: "0 4px 20px -2px rgba(27, 36, 25, 0.06)",
        soft: "0 8px 30px -4px rgba(27, 94, 32, 0.12)",
      },
    },
  },
  plugins: [],
};
