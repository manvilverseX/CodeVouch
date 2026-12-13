import type { Config } from 'tailwindcss';

/**
 * Engineering-console tokens. Colour carries meaning across every view:
 * phosphor = COBOL / legacy and confirmed evidence, cobalt = generated Java,
 * sodium = divergence or a known limit, signal = failure.
 */
const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        void: '#060709',
        well: '#0a0c0f',
        panel: '#101317',
        raised: '#1a1e24',
        bone: '#ece6d8',
        sand: '#bdb9ae',
        ash: '#969ba3',
        phosphor: '#8cffa8',
        cobalt: '#93a7ff',
        sodium: '#ff9d4d',
        signal: '#ff6b7d',
        'ok-bg': '#0d2116',
        'ok-hover': '#153323',
        'warn-bg': '#2a1a0b',
        'err-bg': '#2c0f15',
        'err-hover': '#401620',
      },
      borderRadius: {
        sm: '2px',
        DEFAULT: '2px',
        md: '2px',
        lg: '3px',
        xl: '3px',
        '2xl': '4px',
      },
      fontFamily: {
        // Loaded from npm packages in layout.tsx; the rest are installed fallbacks.
        sans: ['"Archivo Variable"', 'system-ui', 'sans-serif'],
        serif: ['"Instrument Serif"', 'Georgia', 'serif'],
        display: [
          '"Big Shoulders Display"',
          'Bahnschrift',
          'DIN Condensed',
          'Roboto Condensed',
          'Arial Narrow',
          'system-ui',
          'sans-serif',
        ],
        mono: ['"IBM Plex Mono"', 'Cascadia Mono', 'SF Mono', 'Menlo', 'Consolas', 'Liberation Mono', 'monospace'],
      },
    },
  },
  plugins: [],
};

export default config;
