/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#E6EDF7",
        muted: "#93A4BD",
        line: "#1E2A3F",
        canvas: "#0A1020",
        surface: "#111A2D",
        "surface-alt": "#16213A",
        "surface-hover": "#1B2842",
        brand: {
          50: "#16233D",
          100: "#1C2E4F",
          200: "#2A4570",
          500: "#60A5FA",
          600: "#3B82F6",
          700: "#2563EB",
          900: "#0F172A",
        },
      },
      boxShadow: {
        card: "0 1px 0 rgba(255, 255, 255, 0.04) inset, 0 8px 24px -12px rgba(0, 0, 0, 0.7)",
      },
      fontFamily: {
        sans: [
          "Inter",
          "Segoe UI",
          "system-ui",
          "-apple-system",
          "Arial",
          "sans-serif",
        ],
        mono: ["Consolas", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
