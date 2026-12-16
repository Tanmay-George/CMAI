/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        void: '#030b18',
        panel: '#07162a',
        cyanx: '#22d3ee',
        mintx: '#10f0a0',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        display: ['"Space Grotesk"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        hud: '0 0 0 1px rgba(34,211,238,0.22), 0 0 28px rgba(6,182,212,0.12), inset 0 1px 0 rgba(103,232,249,0.15)',
        'hud-strong': '0 0 0 1px rgba(34,211,238,0.45), 0 0 36px rgba(34,211,238,0.22)',
      },
    },
  },
  plugins: [],
}
