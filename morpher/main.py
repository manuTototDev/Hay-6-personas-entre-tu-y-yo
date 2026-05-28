# ============================================================
# main.py — Servidor FastAPI de morphing facial
# Hay 6 personas entre tú y yo — Manuel Mendoza 2026
#
# Arranca con:   uvicorn main:app --port 8000 --reload
# Health check:  http://localhost:8000/health
# ============================================================

import sys
import time
import cv2
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from morph import (
    decode_image, encode_image,
    get_landmarks,
    generate_morphs,
    generate_morphs_fallback,
)

# ── App ───────────────────────────────────────────────────────
app = FastAPI(title='Hay 6 personas — Morpher', version='1.0.0')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_methods=['POST', 'GET'],
    allow_headers=['*'],
)

# ── Schemas ───────────────────────────────────────────────────
class MorphRequest(BaseModel):
    imageA: str   # base64 del visitante actual (capturado por cámara)
    imageB: str   # base64 del último visitante (localStorage / ultimo.png)

class MorphResponse(BaseModel):
    images: list[str]   # 6 base64 JPEG data URLs
    method: str         # 'landmarks' o 'fallback'
    elapsed_ms: int

# ── Endpoints ─────────────────────────────────────────────────
@app.get('/health')
def health():
    return {
        'status': 'ok',
        'python': sys.version,
        'opencv': cv2.__version__,
    }

@app.post('/morph', response_model=MorphResponse)
async def morph_endpoint(req: MorphRequest):
    t0 = time.time()

    try:
        # Decodificar imágenes
        rgb_a = decode_image(req.imageA)
        rgb_b = decode_image(req.imageB)

        bgr_a = cv2.cvtColor(rgb_a, cv2.COLOR_RGB2BGR)
        bgr_b = cv2.cvtColor(rgb_b, cv2.COLOR_RGB2BGR)

        # Detectar landmarks
        pts_a = get_landmarks(bgr_a)
        pts_b = get_landmarks(bgr_b)

        # Elegir pipeline
        if pts_a is not None and pts_b is not None:
            print(f'[morpher] landmarks detectados: A={len(pts_a)}, B={len(pts_b)}')
            bgr_morphs = generate_morphs(bgr_a, bgr_b, pts_a, pts_b)
            method = 'landmarks'
        else:
            detected = 'A' if pts_a else ('B' if pts_b else 'ninguna')
            print(f'[morpher] fallback (no se detectó cara en: {detected})')
            bgr_morphs = generate_morphs_fallback(rgb_a, rgb_b)
            method = 'fallback'

        # Convertir BGR → RGB → base64
        encoded = []
        for bgr in bgr_morphs:
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            encoded.append(encode_image(rgb))

        elapsed = int((time.time() - t0) * 1000)
        print(f'[morpher] {method} | {elapsed}ms | {len(encoded)} imágenes')

        return MorphResponse(images=encoded, method=method, elapsed_ms=elapsed)

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
