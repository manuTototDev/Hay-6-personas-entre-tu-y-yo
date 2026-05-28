// ============================================================
// server.js — Servidor local para desarrollo
// Lee la API key del .env y la inyecta en el HTML
// Ejecutar: node server.js
// ============================================================

const http = require('http');
const fs   = require('fs');
const path = require('path');
require('dotenv').config();

const PORT    = 3000;
const API_KEY = process.env.GEMINI_API_KEY || '';
const DIR     = __dirname;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css':  'text/css',
  '.js':   'application/javascript',
  '.jpg':  'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png':  'image/png',
  '.ico':  'image/x-icon',
};

http.createServer((req, res) => {
  let url = req.url === '/' ? '/index.html' : req.url;
  // Strip query string
  url = url.split('?')[0];

  const filePath = path.join(DIR, url);
  const ext      = path.extname(filePath).toLowerCase();

  if (!fs.existsSync(filePath)) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  let content = fs.readFileSync(filePath);

  // Inject API key into config.js
  if (url === '/config.js') {
    let js = content.toString('utf-8');
    js = js.replace(
      "typeof __GEMINI_API_KEY__ !== 'undefined' ? __GEMINI_API_KEY__ : ''",
      JSON.stringify(API_KEY)
    );
    content = Buffer.from(js, 'utf-8');
  }

  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
  res.end(content);

}).listen(PORT, () => {
  console.log(`\n  ◆ HAY 6 PERSONAS ENTRE TÚ Y YO`);
  console.log(`  ◆ Servidor corriendo en http://localhost:${PORT}\n`);
  if (!API_KEY) {
    console.warn('  ⚠  GEMINI_API_KEY no encontrada en .env');
    console.warn('  ⚠  Edita el archivo .env y reinicia el servidor.\n');
  } else {
    console.log('  ✓  API key cargada correctamente\n');
  }
});
