// MarketPlayground design tokens (Dec 2026 facelift). The whole app uses Tailwind's `slate` and `blue` names, so
// retuning them here restyles every screen: slate = warm neutral greys (was cold navy), blue = one ink-blue accent.
const neutral = {
  50: '#f6f5f1', 100: '#ecebe5', 200: '#dcd9d0', 300: '#c2beb3', 400: '#9e9a8f', 500: '#78756c',
  600: '#56534c', 700: '#3b3934', 800: '#282724', 900: '#1b1a18', 950: '#111110',
};
const ink = {
  50: '#eef1ff', 100: '#dfe5ff', 200: '#c4cffe', 300: '#a1b1fc', 400: '#7f92f8', 500: '#5f75f2',
  600: '#4459e6', 700: '#3646c7', 800: '#2e3b9e', 900: '#29357c', 950: '#1a2049',
};

module.exports = {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: { slate: neutral, gray: neutral, blue: ink, white: '#f7f5f0' },
      fontFamily: {
        sans: ['"Geist Variable"', 'ui-sans-serif', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'Arial', 'sans-serif'],
        display: ['"Instrument Serif"', 'ui-serif', 'Georgia', 'serif'],
        mono: ['"Geist Mono Variable"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      // Calmer weights: the old screens leaned on extrabold everywhere.
      fontWeight: { bold: '600', extrabold: '650', black: '750' },
      borderRadius: { lg: '8px', xl: '10px', '2xl': '12px', '3xl': '16px' },
    },
  },
  plugins: [],
};
