import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        patriot: {
          red: "#E1242E",
          dark: "#B91C1C",
          glow: "rgba(225, 36, 46, 0.45)",
        },
        space: {
          950: "#090D16",
          900: "#0F172A",
          850: "#111827",
        },
        card: {
          glass: "rgba(17, 24, 39, 0.75)",
          border: "rgba(255, 255, 255, 0.12)",
        },
        badge: {
          konglo: "#DC2626",
          backdoor: "#2563EB",
          buy: "#10B981",
          irrelevant: "#64748B",
        },
        slate: {
          100: "#F1F5F9",
          400: "#94A3B8",
        },
      },
      fontFamily: {
        outfit: ["Outfit", "sans-serif"],
        inter: ["Inter", "-apple-system", "sans-serif"],
      },
      boxShadow: {
        "glow-red": "0 0 25px rgba(225, 36, 46, 0.45)",
        "glow-subtle": "0 10px 25px rgba(0, 0, 0, 0.5)",
      },
      backdropBlur: {
        xs: "2px",
      },
    },
  },
  plugins: [],
};

export default config;

