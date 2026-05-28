// ============================================================
// HAY 6 PERSONAS ENTRE TÚ Y YO
// config.js — API key loader
// In production: inject GEMINI_API_KEY from your build/server
// For local demo: set it in .env and run via a simple dev server
// ============================================================

// If bundled via a build tool (Vite / Webpack) that reads .env:
// const GEMINI_API_KEY = import.meta.env.VITE_GEMINI_API_KEY;

// For plain HTML/JS served locally, we expose it via a tiny inline script
// injected by the dev server, or you paste it directly here for demo:
window.GEMINI_CONFIG = {
  // Paste your key here for local testing only — never commit to git
  apiKey: typeof __GEMINI_API_KEY__ !== 'undefined' ? __GEMINI_API_KEY__ : '',
  model: 'gemini-2.5-flash-image',
};
