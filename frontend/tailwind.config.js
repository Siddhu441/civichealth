/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "media",
  theme: {
    extend: {
      fontFamily: { sans: ["system-ui", "-apple-system", '"Segoe UI"', "sans-serif"] },
      colors: {
        surface: "rgb(var(--surface-1) / <alpha-value>)",
        plane: "rgb(var(--page-plane) / <alpha-value>)",
        ink: {
          DEFAULT: "rgb(var(--text-primary) / <alpha-value>)",
          secondary: "rgb(var(--text-secondary) / <alpha-value>)",
          muted: "rgb(var(--text-muted) / <alpha-value>)",
        },
        line: "rgb(var(--gridline) / <alpha-value>)",
        brand: { DEFAULT: "#256abf", hover: "#1c5cab" },
      },
    },
  },
  plugins: [],
};
