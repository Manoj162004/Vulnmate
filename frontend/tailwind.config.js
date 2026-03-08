/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        'vm-base': '#0d1117',
        'vm-surface': '#161b22',
        'vm-elevated': '#1c2128',
        'vm-blue': '#388bfd',
        'vm-green': '#3fb950',
        'vm-red': '#f85149',
        'vm-orange': '#d29922',
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'Fira Code', 'monospace'],
      }
    }
  },
  plugins: [],
}
