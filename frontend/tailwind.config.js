/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        severity: {
          info: "#3b82f6",
          warning: "#f59e0b",
          critical: "#ef4444",
        },
      },
    },
  },
  plugins: [],
};
