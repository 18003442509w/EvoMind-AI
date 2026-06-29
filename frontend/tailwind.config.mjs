/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/**/*.{astro,html,js,jsx,md,mdx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: "#0d1117",
          card: "#161b22",
          hover: "#1c2129",
        },
        accent: {
          blue: "#58a6ff",
          warm: "#f78166",
          success: "#3fb950",
          warning: "#d29922",
          danger: "#f85149",
        },
        text: {
          primary: "#e6edf3",
          secondary: "#8b949e",
          muted: "#484f58",
        },
        border: {
          DEFAULT: "#30363d",
          subtle: "#21262d",
        },
      },
      fontFamily: {
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
        sans: ["Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
