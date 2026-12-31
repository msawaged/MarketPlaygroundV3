// MarketPlayground design tokens. Dec 31, 2026: the MuLabs look (mulabs.co): white page, ink #141414, one deep blue
// #1F4FA3, Archivo / Archivo Black. Every screen was written dark-first with Tailwind's names, so the scales below are
// INVERTED: slate-950 (the page) is white and slate-50 is ink; a colour's 200-400 (text on the page) are its dark,
// readable shades and its 700-950 (tinted panels) its palest. 500/600 stay solid for buttons and bars. Text shades
// meet WCAG AA (4.5:1) on the white page and the #f4f6fa panels; white on a solid 500/600 button does too.
// `white` is ink here (text-white = main text); white text on a solid button is set back to white in index.css.
const neutral = {
  50: '#141414', 100: '#1c1c1d', 200: '#262628', 300: '#36373a', 400: '#4a4b50', 500: '#5a5d64',
  600: '#6a6d75', 700: '#d0d4dc', 800: '#e3e6ec', 900: '#f4f6fa', 950: '#ffffff',
};
const ink = {
  50: '#0b1f45', 100: '#0f295a', 200: '#173d80', 300: '#1f4fa3', 400: '#1f4fa3', 500: '#173d80',
  600: '#1f4fa3', 700: '#a9bfe6', 800: '#cbd8f0', 900: '#e2eaf7', 950: '#eef3fb',
};
const green = {
  50: '#052e16', 100: '#0b3d20', 200: '#14532d', 300: '#166534', 400: '#11702f', 500: '#15803d',
  600: '#166534', 700: '#a7e3bd', 800: '#d3f3df', 900: '#e9f9ef', 950: '#f3fcf6',
};
const red = {
  50: '#450a0a', 100: '#6b1414', 200: '#911c1c', 300: '#b42318', 400: '#b8261b', 500: '#c42b1f',
  600: '#b42318', 700: '#f7c1bc', 800: '#fbdcd9', 900: '#fdeeec', 950: '#fff6f5',
};
const amber = {
  50: '#3d1a03', 100: '#5e2c07', 200: '#7a3d0a', 300: '#93510b', 400: '#9a4a07', 500: '#b45309',
  600: '#93510b', 700: '#f6d58f', 800: '#fae6b8', 900: '#fdf3dc', 950: '#fffaee',
};

// The few other colours (avatars, tags, chart series) get the same flip from Tailwind's own scales.
const tw = require('tailwindcss/colors');
const MIRROR = { 50: 950, 100: 900, 200: 800, 300: 800, 400: 700, 500: 600, 600: 700, 700: 300, 800: 200, 900: 100, 950: 50 };
const flip = (c) => Object.fromEntries(Object.entries(MIRROR).map(([k, m]) => [k, c[m]]));
const others = Object.fromEntries(['sky', 'violet', 'purple', 'emerald', 'teal', 'cyan', 'rose', 'pink', 'orange', 'lime', 'yellow', 'indigo', 'fuchsia']
  .map((n) => [n, flip(tw[n])]));

module.exports = {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: { ...others, slate: neutral, gray: neutral, blue: ink, green, red, amber, white: '#141414' },
      fontFamily: {
        sans: ['Archivo', '"Geist Variable"', 'ui-sans-serif', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'Arial', 'sans-serif'],
        display: ['"Archivo Black"', 'Archivo', 'Arial', 'sans-serif'],
        mono: ['"Geist Mono Variable"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      // Calmer weights: the old screens leaned on extrabold everywhere.
      fontWeight: { bold: '600', extrabold: '650', black: '750' },
      borderRadius: { lg: '8px', xl: '10px', '2xl': '12px', '3xl': '16px' },
    },
  },
  plugins: [],
};
