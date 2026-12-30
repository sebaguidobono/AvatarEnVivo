"""Modelos del avatar y busqueda de la cara con MediaPipe.
Parte del recorte y de la cuenta de puntos viene de LivePortrait y FasterLivePortrait (licencia MIT, ver LICENCIAS)."""
import os, sys, types
import cv2, numpy as np
# MediaPipe importa estas dos librerias aunque aca no se usan (graficos y microfono): se dejan vacias y no se instalan
for n in ("matplotlib", "matplotlib.pyplot", "sounddevice"): sys.modules.setdefault(n, types.ModuleType(n))
sys.modules["matplotlib"].pyplot = sys.modules["matplotlib.pyplot"]
os.environ.setdefault("GLOG_minloglevel", "2")
import mediapipe as mp

def _eje(p):
    """Centro de los ojos y de la boca: de 478 puntos (MediaPipe) o 203 (LivePortrait)."""
    if len(p) == 478: return (p[468] + p[473]) / 2, p[14]
    return (p[[0, 6, 12, 18]].mean(0) + p[[24, 30, 36, 42]].mean(0)) / 2, (p[48] + p[66]) / 2

def recorte(p, dsize, escala, vy):
    """Matriz del recorte derecho y cuadrado alrededor de la cara (original -> recorte), y su tamano en la imagen original."""
    ojos, boca = _eje(p); uy = boca - ojos; l = np.linalg.norm(uy); uy = uy / l if l > 1e-3 else np.array([0., 1.]); ux = np.array([uy[1], -uy[0]])
    c0 = p.mean(0); r = (p - c0) @ np.stack([ux, uy]).T; a, b = r.min(0), r.max(0); lado = (b - a).max() * escala; m = (a + b) / 2
    c = c0 + ux * m[0] + uy * (m[1] + vy * lado); s = dsize / lado; R = np.stack([ux, uy]) * s
    return np.hstack([R, (dsize / 2 - R @ c)[:, None]]).astype(np.float64), float(lado)

def centro_y_lado(p, escala, vy):
    M, lado = recorte(p, 1., escala, vy); return np.linalg.inv(M[:, :2]) @ (.5 - M[:, 2]), lado
def inversa(M): return np.linalg.inv(np.vstack([M[:2], [0, 0, 1]]))
def puntos_en(p, M): return p @ M[:2, :2].T + M[:2, 2]

def _razon(L, a, b, c, d): return np.linalg.norm(L[a] - L[b]) / (np.linalg.norm(L[c] - L[d]) + 1e-6)
def apertura_ojos(L): return np.array([_razon(L, 6, 18, 0, 12), _razon(L, 30, 42, 24, 36)])
def apertura_boca(L): return float(_razon(L, 90, 102, 48, 66))

def rotacion(p, y, r):
    a, b, c = np.radians([p, y, r]); s, k = np.sin, np.cos
    X = np.array([[1, 0, 0], [0, k(a), -s(a)], [0, s(a), k(a)]]); Y = np.array([[k(b), 0, s(b)], [0, 1, 0], [-s(b), 0, k(b)]]); Z = np.array([[k(c), -s(c), 0], [s(c), k(c), 0], [0, 0, 1]])
    return (Z @ Y @ X).T[None]

class BuscaCara:
    """MediaPipe en el procesador: primero ubica las caras y despues marca 478 puntos sobre la mas grande."""
    def __init__(s):
        # MediaPipe no abre sus archivos si la carpeta tiene acentos: se los pide con ruta relativa, desde su propia carpeta
        from mediapipe.python import solution_base as sb; volver = os.getcwd(); sis = sb.os; rel = types.SimpleNamespace(abspath=lambda p: os.sep.join((".", "mediapipe", "python", "solution_base.py")), join=lambda *p: "/".join(p))
        os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(mp.__file__)))); sb.os = types.SimpleNamespace(sep=os.sep, path=rel)
        try:
            S = mp.solutions; s.det = [S.face_detection.FaceDetection(model_selection=k, min_detection_confidence=.3) for k in (1, 0)]
            s.malla = S.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1, refine_landmarks=True, min_detection_confidence=.3)
            for m in (*s.det, s.malla): m.process(np.zeros((64, 64, 3), np.uint8))
        finally: sb.os = sis; os.chdir(volver)
    def cajas(s, rgb):
        h, w = rgb.shape[:2]; r = []
        for d in s.det:
            for c in d.process(rgb).detections or []:
                b = c.location_data.relative_bounding_box; r.append((b.xmin * w, b.ymin * h, b.width * w, b.height * h, c.score[0]))
        return sorted(r, key=lambda b: -b[2] * b[3])
    def por_zonas(s, rgb):
        """Para retratos dificiles: mira la imagen por partes y acepta una cara solo si varias partes coinciden en el lugar."""
        h, w = rgb.shape[:2]; r = []
        for fr in (1, .7, .5, .35):
            l = int(min(h, w) * fr); paso = max(1, int(l * .33))
            for y in range(0, h - l + 1, paso):
                for x in range(0, w - l + 1, paso):
                    r += [(x + b[0] * l / 384, y + b[1] * l / 384, b[2] * l / 384, b[3] * l / 384, b[4]) for b in s.cajas(cv2.resize(rgb[y:y + l, x:x + l], (384, 384), interpolation=cv2.INTER_AREA))]
        r = [b for b in r if b[2] > .12 * min(h, w)]; mejor = []
        for a in r:
            g = [b for b in r if abs(a[0] + a[2] / 2 - b[0] - b[2] / 2) < .4 * a[2] and abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) < .4 * a[3] and .6 < a[2] / b[2] < 1.67]
            if len(g) > len(mejor): mejor = g
        return [tuple(np.mean([b[:4] for b in mejor], 0)) + (max(b[4] for b in mejor),)] if len(mejor) >= 4 and max(b[4] for b in mejor) >= .6 else []
    def puntos(s, rgb, minimo=.5, a_fondo=False):
        """478 puntos de la cara mas grande, o None."""
        for x, y, w, h, n in s.por_zonas(rgb) if a_fondo else s.cajas(rgb):
            if n < minimo: continue
            for m in (.6, .3, 1.):
                lado = max(w, h) * (1 + 2 * m); M = np.array([[1, 0, lado / 2 - x - w / 2], [0, 1, lado / 2 - y - h / 2]], float); e = 384 / lado; M *= e
                q = s.malla.process(cv2.warpAffine(rgb, M, (384, 384), flags=cv2.INTER_AREA if e < 1 else cv2.INTER_LINEAR, borderValue=(20, 16, 18))).multi_face_landmarks
                if q: return puntos_en(np.array([[p.x * 384, p.y * 384] for p in q[0].landmark]), inversa(M))
        return None

class Red:
    """Red chica (capas densas con ReLU): en el procesador tarda menos que llevarla a la placa."""
    def __init__(s, npz, n): s.c = [(npz[f"{n}.{i}.w"].T.copy(), npz[f"{n}.{i}.b"]) for i in range(sum(k.startswith(n + ".") and k.endswith(".w") for k in npz.files))]
    def __call__(s, *x):
        v = np.concatenate([np.ravel(q) for q in x]).astype(np.float32)
        for i, (w, b) in enumerate(s.c):
            v = v @ w + b
            if i < len(s.c) - 1: v = np.maximum(v, 0)
        return v

def _entrada(rgb): return (rgb.astype(np.float32) / 255).transpose(2, 0, 1)[None]
def _grados(v): e = np.exp(v[0].astype(np.float64) - v.max()); return float((e / e.sum() * np.arange(66)).sum() * 3 - 97.5)

class Modelos:
    def __init__(s, dir):
        from placa import Modelo
        M = lambda n: Modelo(os.path.join(dir, n + ".trt")); s.m_puntos, s.m_mov, s.m_rasgos, s.m_dibujo = M("landmark"), M("motion_extractor"), M("appearance_feature_extractor"), M("dibujo")
        z = np.load(os.path.join(dir, "redes.npz")); s.r_coser, s.r_ojos, s.r_boca = Red(z, "stitching"), Red(z, "stitching_eye"), Red(z, "stitching_lip"); s.cara = BuscaCara()
    def puntos(s, rgb, p):
        """203 puntos de LivePortrait a partir de una ubicacion aproximada."""
        M, _ = recorte(p, 224, 1.5, -.1); r = s.m_puntos(input=_entrada(cv2.warpAffine(rgb, M, (224, 224), flags=cv2.INTER_LINEAR)))["856"]
        return puntos_en(r.reshape(-1, 2) * 224, inversa(M)).astype(np.float32)
    def ubicar(s, rgb, minimo=.5, a_fondo=False):
        """Busca la cara de cero: MediaPipe y despues dos pasadas de los 203 puntos para que ya no dependa de MediaPipe."""
        p = s.cara.puntos(rgb, minimo, a_fondo)
        return None if p is None else s.puntos(rgb, s.puntos(rgb, p))
    def movimiento(s, rgb256):
        r = s.m_mov(img=_entrada(rgb256)); return dict(pitch=_grados(r["pitch"]), yaw=_grados(r["yaw"]), roll=_grados(r["roll"]), t=r["t"].reshape(3).astype(np.float32), exp=r["exp"].reshape(1, 21, 3).astype(np.float32), scale=float(r["scale"].reshape(-1)[0]), kp=r["kp"].reshape(1, 21, 3).astype(np.float32))
    def rasgos(s, rgb256): return s.m_rasgos(img=_entrada(rgb256))["output"]
    def dibujar(s, f, xs, x):
        r = s.m_dibujo(feature_3d=f, kp_source=xs, kp_driving=x)["out"][0]
        return cv2.merge([cv2.convertScaleAbs(np.clip(c, 0, 1), alpha=255) for c in r.astype(np.float32)])
    def coser(s, xs, x):
        d = s.r_coser(xs, x); x = x + d[:63].reshape(1, 21, 3); x[..., :2] += d[63:65]; return x
    def cerrar_ojos(s, xs, razon3): return s.r_ojos(xs, razon3)[:63].reshape(1, 21, 3)
    def cerrar_boca(s, xs, razon2): return s.r_boca(xs, razon2)[:63].reshape(1, 21, 3)

def extraer_redes(onnx_dir, destino):
    """Copia los pesos de las tres redes chicas a un archivo de numpy."""
    import onnx; from onnx import numpy_helper; d = {}
    for n in ("stitching", "stitching_eye", "stitching_lip"):
        g = onnx.load(os.path.join(onnx_dir, n + ".onnx")).graph; p = {x.name: numpy_helper.to_array(x) for x in g.initializer}
        for i, x in enumerate(x for x in g.node if x.op_type == "Gemm"): d[f"{n}.{i}.w"], d[f"{n}.{i}.b"] = p[x.input[1]], p[x.input[2]]
    np.savez(destino, **d)
