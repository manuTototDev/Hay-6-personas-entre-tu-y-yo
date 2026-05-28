# ============================================================
# morph.py — Algoritmo de morphing facial
# Hay 6 personas entre tú y yo — Manuel Mendoza 2026
#
# Pipeline:
#   1. MediaPipe FaceMesh → 468 landmarks por cara
#   2. Triangulación de Delaunay sobre puntos intermedios
#   3. Warp afín triángulo a triángulo + blend de píxeles
#   4. Fallback: alpha blend simple si no detecta cara
# ============================================================

import base64
import io
import cv2
import numpy as np
from scipy.spatial import Delaunay
from PIL import Image

# ── Image I/O ────────────────────────────────────────────────

def decode_image(b64_string: str) -> np.ndarray:
    """Base64 → numpy RGB array"""
    if ',' in b64_string:
        b64_string = b64_string.split(',')[1]
    data = base64.b64decode(b64_string)
    img = Image.open(io.BytesIO(data)).convert('RGB')
    return np.array(img)

def encode_image(rgb_array: np.ndarray, quality: int = 88) -> str:
    """numpy RGB array → base64 JPEG data URL"""
    img = Image.fromarray(rgb_array.astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, format='JPEG', quality=quality)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return f'data:image/jpeg;base64,{b64}'

# ── Landmark detection ────────────────────────────────────────

def _build_face_landmarker():
    """
    Construye el detector de landmarks con la API de MediaPipe Tasks (0.10+).
    Guarda el modelo en ~/mediapipe_models/ para evitar rutas con caracteres especiales.
    """
    import urllib.request, os
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision

    # Ruta ASCII-safe (evita el bug con 'ú' en la ruta del proyecto)
    models_dir = os.path.join(os.path.expanduser('~'), 'mediapipe_models')
    os.makedirs(models_dir, exist_ok=True)
    model_path = os.path.join(models_dir, 'face_landmarker.task')

    if not os.path.exists(model_path):
        print('[morph] Descargando modelo face_landmarker.task (~30MB)...')
        url = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'
        urllib.request.urlretrieve(url, model_path)
        print(f'[morph] Modelo guardado en: {model_path}')

    base_opts = mp_python.BaseOptions(model_asset_path=model_path)
    opts = mp_vision.FaceLandmarkerOptions(
        base_options=base_opts,
        num_faces=1,
        min_face_detection_confidence=0.4,
        min_face_presence_confidence=0.4,
        min_tracking_confidence=0.4,
    )
    return mp_vision.FaceLandmarker.create_from_options(opts)


# Instancia global (se crea una sola vez)
_landmarker = None

def get_landmarks(bgr_img: np.ndarray):
    """
    Detecta landmarks faciales con MediaPipe Tasks 0.10+.
    Retorna lista de tuplas (x, y) en píxeles, o None si no detecta cara.
    """
    global _landmarker
    try:
        import mediapipe as mp

        if _landmarker is None:
            _landmarker = _build_face_landmarker()

        h, w = bgr_img.shape[:2]
        rgb = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        result = _landmarker.detect(mp_image)

        if not result.face_landmarks:
            print('[morph] no se detectó cara en la imagen')
            return None

        lms = result.face_landmarks[0]
        pts = [(int(lm.x * w), int(lm.y * h)) for lm in lms]
        print(f'[morph] detectados {len(pts)} landmarks')
        return pts

    except Exception as e:
        print(f'[morph] landmark error: {e}')
        import traceback; traceback.print_exc()
        return None



# ── Triangle warping ──────────────────────────────────────────

def _affine_warp(src: np.ndarray, src_tri, dst_tri, out_size):
    """Warp afín de src_tri → dst_tri dentro de un bounding box."""
    mat = cv2.getAffineTransform(np.float32(src_tri), np.float32(dst_tri))
    return cv2.warpAffine(
        src, mat, out_size,
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )

def _morph_triangle(img1f, img2f, out, t1, t2, t_mid, alpha):
    """Morphea un triángulo y lo escribe en `out`."""
    r1  = cv2.boundingRect(np.float32([t1]))
    r2  = cv2.boundingRect(np.float32([t2]))
    r   = cv2.boundingRect(np.float32([t_mid]))

    # Triángulos relativos al bounding box
    def rel(tri, rect):
        return [(tri[i][0] - rect[0], tri[i][1] - rect[1]) for i in range(3)]

    t1r, t2r, tr = rel(t1, r1), rel(t2, r2), rel(t_mid, r)

    # Máscara del triángulo destino
    mask = np.zeros((r[3], r[2], 3), dtype=np.float32)
    cv2.fillConvexPoly(mask, np.int32(tr), (1, 1, 1), 16, 0)

    # Recortar + warpear
    p1 = img1f[r1[1]:r1[1]+r1[3], r1[0]:r1[0]+r1[2]]
    p2 = img2f[r2[1]:r2[1]+r2[3], r2[0]:r2[0]+r2[2]]
    size = (r[2], r[3])
    w1 = _affine_warp(p1, t1r, tr, size)
    w2 = _affine_warp(p2, t2r, tr, size)

    blended = (1 - alpha) * w1 + alpha * w2

    roi = out[r[1]:r[1]+r[3], r[0]:r[0]+r[2]]
    out[r[1]:r[1]+r[3], r[0]:r[0]+r[2]] = roi * (1 - mask) + blended * mask

# ── Image prep ───────────────────────────────────────────────

def center_crop_square(img: np.ndarray) -> np.ndarray:
    """Recorta la imagen al cuadrado central más grande, sin estirar."""
    h, w = img.shape[:2]
    side = min(h, w)
    y0 = (h - side) // 2
    x0 = (w - side) // 2
    return img[y0:y0+side, x0:x0+side]


TARGET = (640, 640)   # resolución de trabajo
ALPHAS = [0.15, 0.30, 0.45, 0.60, 0.75, 0.90]  # 6 seres intermedios

# Puntos de esquina para asegurar cobertura total de la imagen
_CORNERS = [
    (0, 0), (TARGET[0]-1, 0), (0, TARGET[1]-1), (TARGET[0]-1, TARGET[1]-1),
    (TARGET[0]//2, 0), (0, TARGET[1]//2),
    (TARGET[0]-1, TARGET[1]//2), (TARGET[0]//2, TARGET[1]-1),
    (TARGET[0]//4, 0), (3*TARGET[0]//4, 0),
    (0, TARGET[1]//4), (0, 3*TARGET[1]//4),
    (TARGET[0]-1, TARGET[1]//4), (TARGET[0]-1, 3*TARGET[1]//4),
    (TARGET[0]//4, TARGET[1]-1), (3*TARGET[0]//4, TARGET[1]-1),
]

def generate_morphs(bgr_a: np.ndarray, bgr_b: np.ndarray,
                    pts_a: list, pts_b: list) -> list[np.ndarray]:
    """
    Genera 6 imágenes de morphing entre bgr_a → bgr_b
    usando sus landmarks pts_a / pts_b.
    Devuelve lista de 6 arrays BGR.
    """
    h_a, w_a = bgr_a.shape[:2]
    h_b, w_b = bgr_b.shape[:2]

    # Crop cuadrado central antes de redimensionar (evita distorsión)
    a_crop = center_crop_square(bgr_a)
    b_crop = center_crop_square(bgr_b)
    a = cv2.resize(a_crop, TARGET)
    b = cv2.resize(b_crop, TARGET)

    # Escalar landmarks (relativo al crop, no a la imagen original)
    cw_a, ch_a = a_crop.shape[1], a_crop.shape[0]
    cw_b, ch_b = b_crop.shape[1], b_crop.shape[0]

    def scale_pts(pts, orig_w, orig_h, crop_w, crop_h):
        # 1. Offset del crop (x0, y0)
        x0 = (orig_w - crop_w) // 2
        y0 = (orig_h - crop_h) // 2
        # 2. Escala crop → TARGET
        sx = TARGET[0] / crop_w
        sy = TARGET[1] / crop_h
        return [(int((p[0] - x0) * sx), int((p[1] - y0) * sy)) for p in pts]

    pa = scale_pts(pts_a, w_a, h_a, cw_a, ch_a) + _CORNERS
    pb = scale_pts(pts_b, w_b, h_b, cw_b, ch_b) + _CORNERS

    a_f = a.astype(np.float32)
    b_f = b.astype(np.float32)

    results = []
    for alpha in ALPHAS:
        # Puntos intermedios
        pm = [(int((1-alpha)*pa[i][0] + alpha*pb[i][0]),
               int((1-alpha)*pa[i][1] + alpha*pb[i][1]))
              for i in range(len(pa))]

        # Delaunay sobre puntos intermedios
        pm_arr = np.array(pm)
        tri = Delaunay(pm_arr)

        out = np.zeros((*TARGET[::-1], 3), dtype=np.float32)
        for simplex in tri.simplices:
            t_a   = [pa[i]  for i in simplex]
            t_b   = [pb[i]  for i in simplex]
            t_mid = [pm[i]  for i in simplex]
            _morph_triangle(a_f, b_f, out, t_a, t_b, t_mid, alpha)

        results.append(np.clip(out, 0, 255).astype(np.uint8))

    return results

def generate_morphs_fallback(rgb_a: np.ndarray, rgb_b: np.ndarray) -> list[np.ndarray]:
    """
    Fallback: alpha blend simple entre dos imágenes.
    Se usa cuando MediaPipe no detecta cara (luz mala, cara tapada, etc).
    """
    a = cv2.resize(center_crop_square(rgb_a), TARGET)
    b = cv2.resize(center_crop_square(rgb_b), TARGET)
    a_f = a.astype(np.float32)
    b_f = b.astype(np.float32)

    results = []
    for alpha in ALPHAS:
        blended = ((1 - alpha) * a_f + alpha * b_f).astype(np.uint8)
        bgr = cv2.cvtColor(blended, cv2.COLOR_RGB2BGR)
        results.append(bgr)

    return results
