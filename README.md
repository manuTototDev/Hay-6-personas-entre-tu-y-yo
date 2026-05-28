# Hay 6 personas entre tú y yo

**Manuel Mendoza — 2026**

Versión web de la instalación de arte electrónico que transforma la teoría de los seis grados de separación en un dispositivo de morphing facial generativo. Dos visitantes, seis seres intermedios.

---

## Cómo correr

Necesitas dos terminales abiertas.

### Terminal 1 — Frontend (Node.js)

```bash
# Copia tu API key (opcional, solo si usas Gemini)
cp .env.example .env
# Edita .env y pon tu GEMINI_API_KEY

npm install
npm run dev
# → http://localhost:3000
```

### Terminal 2 — Servidor de morphing (Python)

```bash
cd morpher
pip install -r requirements.txt
python -m uvicorn main:app --port 8000
# → http://localhost:8000
```

El servidor descarga automáticamente el modelo de MediaPipe (~30MB) en el primer uso.

### Imagen semilla

Coloca una imagen llamada `ultimo.png` en la raíz del proyecto. Esta imagen representa al "último visitante" para el primer usuario.

---

## Stack

- **Frontend**: HTML + CSS + JavaScript (vanilla)
- **Servidor frontend**: Node.js (inyecta API key desde `.env`)
- **Morphing**: Python / FastAPI + MediaPipe FaceMesh + Delaunay triangulation
- **Cámara**: WebRTC
- **Persistencia**: localStorage (migrable a base de datos)

---

## Algoritmo de morphing

1. MediaPipe detecta **478 landmarks** faciales en cada imagen
2. **Triangulación de Delaunay** sobre los puntos intermedios entre cara A y cara B
3. Por cada triángulo: **warp afín** desde A y B hacia la posición intermedia + blend de píxeles
4. Se generan 6 imágenes con α = 15%, 30%, 45%, 60%, 75%, 90%
5. Fallback a alpha blend si no se detecta cara

---

*«No estamos tan lejos, solo nos hacen falta seis rostros para tocarnos.»*
