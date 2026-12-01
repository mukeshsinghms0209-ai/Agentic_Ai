/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#050814",
          900: "#0A0F24",
          800: "#111834",
          700: "#1B254B",
        },
        electric: {
          400: "#38BDF8",
          500: "#3B82F6",
          600: "#2563EB",
        },
        iris: {
          400: "#A78BFA",
          500: "#8B5CF6",
          600: "#7C3AED",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
