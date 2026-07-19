/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eefdf3", 100: "#d6f9e3", 200: "#aff1c8", 300: "#79e4a6",
          400: "#3dce7e", 500: "#16b765", 600: "#0c9352", 700: "#0c7444",
          800: "#0e5c39", 900: "#0e4b30",
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
