"""Motor del avatar: recorte estable del DM, limites suaves sobre el angulo final del personaje
y pegado sobre el retrato original (cuello, hombros y fondo quietos)."""
import cv2, numpy as np
from modelos import Modelos, apertura_boca, apertura_ojos, centro_y_lado, inversa, puntos_en, recorte, rotacion

LAB = [6, 12, 14, 17, 19, 20]; OJO = [11, 13, 15, 16, 18]
RESTO = [i for i in range(21) if i not in LAB + OJO]
LADO = 720
# Grados que como maximo se le suman a un retrato, y angulo final que nunca se pasa (medidos en la 1.a prueba).
LIM = dict(pitch=(-13, 11), yaw=(-13, 13), roll=(-10, 10)); FINAL = dict(pitch=22, yaw=26, roll=14)
UMBRAL = .65
CARA_MIN = .5          # confianza de MediaPipe
ESC_RETRATO = 2.3      # tamano del recorte del retrato respecto de los 203 puntos
# Apertura de cada ojo relativa a la cara neutra: abierto ~1, mirar abajo o entrecerrar .3-.6, cerrado 0-.2 (medido en 11 videos).
OJO_CIERRA, OJO_TOTAL, OJO_SUELTA, GUINO = .38, .20, .30, .40
LIM_LAB, LIM_OJO, LIM_RESTO, LIM_ESC, LIM_T = .15, .03, .02, .04, .02

def suave(x, lo, hi):
    """Deja pasar igual hasta el 60 % del recorrido y despues frena de a poco, sin pasar nunca de lo/hi. x=0 queda en 0."""
    L = hi if x >= 0 else -lo
    if L <= 0: return 0.0
    u = abs(x) / L; k = .6
    if u > k: u = k + (1 - k) * np.tanh((u - k) / (1 - k))
    return float(np.sign(x) * u * L)

def suave_vec(d, L):
    n = np.linalg.norm(d, axis=-1, keepdims=True); k = .6; u = n / L
    v = np.where(u > k, k + (1 - k) * np.tanh((u - k) / (1 - k)), u)
    return d * (v * L / np.maximum(n, 1e-8))

EJES = ("pitch", "yaw", "roll")

def limites_base(ang):
    """Lo que se puede sumar segun cuanto viene girado el retrato: nunca pasa FINAL y siempre deja algo de movimiento."""
    return {k: [-min(-LIM[k][0], max(4., FINAL[k] + a)), min(LIM[k][1], max(4., FINAL[k] - a))] for k, a in zip(EJES, ang)}

def parpados(img, L):
    """Retrato con los ojos cerrados: baja la piel de arriba del ojo hasta el parpado inferior; las pestanas quedan abajo."""
    h, w = img.shape[:2]; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); my = yy.copy(); peso = np.zeros((h, w), np.float32)
    for q in (L[:24], L[24:48]):
        a, b = q[0], q[12]; x0, x1 = sorted((a[0], b[0])); s1, s2 = q[1:12], q[13:24]; sup, inf = (s1, s2) if s1[:, 1].mean() < s2[:, 1].mean() else (s2, s1)
        def curva(c): c = np.vstack([a, c, b]); c = c[np.argsort(c[:, 0])]; return np.interp(xx[0], c[:, 0], c[:, 1]).astype(np.float32)
        yu, yl = curva(sup), curva(inf); ab = max(float((yl - yu).max()), 3.); an = x1 - x0
        t0 = yu - .55 * ab; t1 = np.maximum(yl, yu) + .12 * ab; u = (yy - t0) / np.maximum(t1 - t0, 1); den = (u >= 0) & (u <= 1) & (xx >= x0 - .04 * an) & (xx <= x1 + .04 * an)
        my = np.where(den, t0 + u * (yu + .06 * ab - t0), my)
        peso = np.maximum(peso, np.where(den, np.clip(np.minimum(xx - x0 + .04 * an, x1 + .04 * an - xx) / (.08 * an), 0, 1), 0))
    r = cv2.remap(img, xx, my.astype(np.float32), cv2.INTER_CUBIC); peso = cv2.GaussianBlur(peso, (0, 0), 1)[..., None]
    return (img + (r.astype(np.float32) - img) * peso).clip(0, 255).astype(np.uint8)

class Parpadeo:
    """Pasa la apertura de los ojos del DM a cierre 0-1 por ojo. Cierra al instante (no pierde parpadeos) y abre en dos cuadros (no tiembla)."""
    def __init__(s): s.c = np.zeros(2); s.fijo = [False, False]
    def paso(s, r):
        r = np.asarray(r, float)
        if abs(r[0] - r[1]) < GUINO: r = np.full(2, r.mean())   # sin diferencia clara es un parpadeo, no un guino
        for i in (0, 1):
            s.fijo[i] = r[i] < (OJO_SUELTA if s.fijo[i] else OJO_TOTAL)
            u = 1. if s.fijo[i] else float(np.clip((OJO_CIERRA - r[i]) / (OJO_CIERRA - OJO_TOTAL), 0, 1))
            s.c[i] = max(u, s.c[i] - .5)
        return s.c.copy()

class Personaje:
    def poner_limites(P, sumar):
        P.sumar = {k: [round(float(v), 1) for v in sumar[k]] for k in EJES}
        P.lim = {k: (a + P.sumar[k][0], a + P.sumar[k][1]) for k, a in zip(EJES, P.ang)}  # como angulo final

class Motor:
    def __init__(s, modelos):
        s.m = Modelos(modelos); s.lmk = None; s.caja = None; s.neutro = None; s.muestras = None; s.parpadeo = Parpadeo()
        yy, xx = np.mgrid[0:512, 0:512].astype(np.float32); s.xx, s.yy = xx, yy

    def _fuente(s, img):
        """Busca la cara del retrato; si llena la imagen reintenta con margen. Devuelve la imagen usada y sus 203 puntos."""
        e = 1280 / max(img.shape[:2])
        if e < 1: img = cv2.resize(img, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
        for margen in (0, .3, .6):
            m = int(margen * max(img.shape[:2])); q = cv2.copyMakeBorder(img, m, m, m, m, cv2.BORDER_CONSTANT, value=(18, 16, 20)) if m else img
            L = s.m.ubicar(q, CARA_MIN)
            if L is not None: return q, L
        L = s.m.ubicar(img, CARA_MIN, a_fondo=True)
        return (img, L) if L is not None else (None, None)

    def cargar(s, img_rgb, nombre="", lim=None):
        """Prepara un retrato (RGB uint8). Devuelve None si no hay cara. lim: grados sumables ya calculados."""
        img, L = s._fuente(img_rgb)
        if L is None: return None
        P = Personaje(); P.nombre = nombre; o2c, _ = recorte(L, 512, ESC_RETRATO, -.125); M = inversa(o2c)
        c256 = cv2.resize(cv2.warpAffine(img, o2c, (512, 512), flags=cv2.INTER_LINEAR), (256, 256), interpolation=cv2.INTER_AREA)
        P.x = s.m.movimiento(c256); P.kp = P.x["kp"]; P.f = s.m.rasgos(c256); P.ang = tuple(P.x[k] for k in EJES)
        P.xs = (P.x["scale"] * (P.kp @ rotacion(*P.ang) + P.x["exp"])); P.xs[..., :2] += P.x["t"][:2]; P.xs = P.xs.astype(np.float32)
        b = apertura_boca(L); P.dlab = s.m.cerrar_boca(P.xs, [b, .05]) if b >= .1 else None      # parte de la boca cerrada
        P.sumar = lim or limites_base(P.ang); P.poner_limites(P.sumar)
        # ventana fija y derecha del retrato original, del tamano del recorte y siempre dentro de la imagen
        h, w = img.shape[:2]; c = M[:2, :2] @ [256, 256] + M[:2, 2]; lado = min(512 * np.hypot(M[0, 0], M[1, 0]), h, w)
        x0 = np.clip(c[0] - lado / 2, 0, w - lado); y0 = np.clip(c[1] - lado / 2, 0, h - lado); e = LADO / lado
        V = np.array([[e, 0, -x0 * e], [0, e, -y0 * e], [0, 0, 1]])
        P.vista = cv2.warpAffine(img, V[:2], (LADO, LADO), flags=cv2.INTER_AREA if e < 1 else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        P.c2v = (V @ M)[:2]
        # mascara: cabeza completa, y abajo del menton se apaga hacia el cuello original
        L = puntos_en(L, o2c)
        P.menton = float(L[:, 1].max()); P.frente = float(L[:, 1].min()); alto = P.menton - P.frente
        P.lmk_crop = L
        ab = np.clip((P.menton + .42 * alto - s.yy) / (.30 * alto), 0, 1)
        bor = np.clip(np.minimum.reduce([s.xx, 511 - s.xx, s.yy, 511 - s.yy]) / 40, 0, 1)
        k = ab * bor; k = k * k * (3 - 2 * k)
        P.masc = cv2.warpAffine(k.astype(np.float32), P.c2v, (LADO, LADO))[..., None]
        s.preparar_ojos(P, img, M)
        P.fondo = cv2.resize(cv2.GaussianBlur(cv2.resize(P.vista, (48, 27)), (0, 0), 3), (1280, 720)) // 2
        return P

    # ---------- personaje ----------
    def preparar_ojos(s, P, img, M):
        """Movimiento que cierra cada ojo. Si el modelo no logra cerrarlos (ojos hundidos o muy pintados), suma una version con los parpados bajos."""
        L = P.lmk_crop.astype(np.float32); r = apertura_ojos(L)
        d = s.m.cerrar_ojos(P.xs, [*r, 0.]) / P.x["scale"]
        izq = (P.xs[0, :, 0] < np.median(P.xs[0, :, 0]))[None, :, None]; P.cerrar = (d * izq, d * ~izq); P.f_cerr = None
        q = apertura_ojos(s.m.puntos(s.dibujar(P, dexp=d), L)); P.cierre = float(q.mean())
        # hasta donde puede entrecerrar por imitacion sin parecer cerrado: la mitad de su apertura (cada retrato responde distinto)
        g = .15
        for v in (.25, .35, .45):
            if apertura_ojos(s.m.puntos(s.dibujar(P, dexp=d * v), L)).mean() < .5 * r.mean(): break
            g = v
        P.lim_ojo = min(LIM_OJO, g * float(np.linalg.norm(d[0], axis=1).max()))
        if P.cierre > .10:
            c = cv2.warpAffine(img, inversa(M)[:2], (512, 512), flags=cv2.INTER_AREA)
            P.f_cerr = s.m.rasgos(cv2.resize(parpados(c, L), (256, 256), interpolation=cv2.INTER_AREA)).astype(P.f.dtype)
            x = (L[:24, 0].mean() + L[24:48, 0].mean()) / 1024 * P.f.shape[-1]; P.lado = np.clip((np.arange(P.f.shape[-1]) - x) / 4 + .5, 0, 1).astype(P.f.dtype)

    def dibujar(s, P, dang=(0, 0, 0), dexp=None, esc=1.0, dt=(0, 0), libre=False, ojos=(0, 0)):
        """dang: giro pedido (pitch, yaw, roll) sumado al que ya trae el retrato. ojos: cierre 0-1 del izquierdo y el derecho de la imagen."""
        if not libre:  # varios giros a la vez se reparten el margen
            u = np.sqrt(sum((d / max(abs((P.lim[k][1] if d >= 0 else P.lim[k][0]) - a0), 1e-3)) ** 2 for a0, d, k in zip(P.ang, dang, ("pitch", "yaw", "roll"))))
            f = suave(u, 0, 1.15) / u if u > 1e-6 else 1.0; dang = [d * f for d in dang]
        fin = []
        for a0, d, k in zip(P.ang, dang, ("pitch", "yaw", "roll")):
            lo, hi = P.lim[k]
            # el limite es del angulo final; el recorrido disponible para cada lado depende de como ya esta girado el retrato
            fin.append(a0 + (d if libre else suave(d, min(lo - a0, 0), max(hi - a0, 0))))
        s.final = fin
        R = rotacion(*fin)
        e = P.x["exp"] + (0 if dexp is None else dexp); f = P.f
        if max(ojos) > 0:
            e = e + P.cerrar[0] * ojos[0] + P.cerrar[1] * ojos[1]
            if P.f_cerr is not None: f = P.f_cerr if min(ojos) >= 1 else P.f + (P.f_cerr - P.f) * (ojos[0] * (1 - P.lado) + ojos[1] * P.lado).astype(P.f.dtype)
        t = P.x["t"] + np.array([dt[0], dt[1], 0]); t[2] = 0
        x = (P.x["scale"] * esc) * (P.kp @ R + e) + t
        x = s.m.coser(P.xs, x.astype(np.float32))
        if P.dlab is not None: x = x + P.dlab
        return s.m.dibujar(f, P.xs, x.astype(np.float32))

    def detalle(s, crop):
        """Nitidez de cada ojo y de la boca, ubicados sobre la imagen generada."""
        L = s.m.puntos(crop, s._lm); g = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY).astype(np.float32)
        G = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)); r = []
        for q in (L[0:24], L[24:48], L[48:108]):
            (x0, y0), (x1, y1) = q.min(0), q.max(0); m = .35 * max(x1 - x0, y1 - y0)
            z = G[int(max(0, y0 - m)):int(max(1, y1 + m)), int(max(0, x0 - m)):int(max(1, x1 + m))]; r.append(float(z.mean()) if z.size else 0.)
        return np.array(r), L

    def afinar_limites(s, P):
        """Generador: gira el retrato por codigo y baja el limite donde se borra un ojo o la boca. Cede el control tras cada imagen."""
        M = np.linalg.inv(np.vstack([P.c2v, [0, 0, 1]]))
        s._lm = P.lmk_crop.astype(np.float32); base, s._lm = s.detalle(s.dibujar(P)); s._lm = s._lm.copy(); yield
        nuevo = {k: list(v) for k, v in P.sumar.items()}; P.informe = {}
        for e, k in enumerate(EJES):
            for lado in (0, 1):
                L = nuevo[k][lado]; bien = 0.
                for fr in (.4, .7, 1.):
                    d = [0, 0, 0]; d[e] = L * fr; q, _ = s.detalle(s.dibujar(P, d, libre=True)); m = float((q / np.maximum(base, 1e-3)).min())
                    P.informe[f"{k}{L*fr:+.0f}"] = round(m, 2); yield
                    if m < UMBRAL: break
                    bien = L * fr
                nuevo[k][lado] = bien if bien else L * .25
        P.poner_limites(nuevo)

    def pegar(s, P, crop):
        a = cv2.warpAffine(crop, P.c2v, (LADO, LADO), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return (P.vista + (a.astype(np.float32) - P.vista) * P.masc).astype(np.uint8)

    # ---------- DM ----------
    def olvidar(s): s.lmk = None
    def hay_cara(s, bgr): return bool(s.m.cara.cajas(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))

    def seguir(s, bgr):
        """Devuelve (angulos, exp, escala, t, apertura de ojos) del DM, o None si no hay cara."""
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        if s.lmk is None:
            s.lmk = s.m.ubicar(rgb)
            if s.lmk is None: return None
            s.caja = None
        s.lmk = L = s.m.puntos(rgb, s.lmk).copy()
        # recorte segun ojos y nariz: no cambia cuando se abre la boca (el original usa los labios)
        ojos = (L[0:24].mean(0) + L[24:48].mean(0)) / 2
        c, lado = centro_y_lado(L, 2.2, -.1); c = c - ojos
        if s.caja is None: s.caja = [ojos, lado, c]
        else:
            o, l, d = s.caja; v = np.linalg.norm(ojos - o) / l
            k = min(1., .25 + 12 * v)             # quieto: filtra el temblor; en movimiento: sigue sin atrasarse
            s.caja = [o + (ojos - o) * k, l + (lado - l) * (.02 if s.neutro is not None else .3), d + (c - d) * (.02 if s.neutro is not None else .3)]
        o, l, d = s.caja; x0, y0 = o + d - l / 2; e = 256 / l
        img = cv2.warpAffine(rgb, np.float32([[e, 0, -x0 * e], [0, e, -y0 * e]]), (256, 256), flags=cv2.INTER_AREA)
        v = s.m.movimiento(img)
        return np.array([v[k] for k in EJES]), v["exp"], v["scale"], v["t"], apertura_ojos(L)

    def calibrar(s): s.muestras = []; s.neutro = None; s.caja = None
    @property
    def calibrando(s): return s.neutro is None

    def animar(s, P, mov, cabeza=1.0, boca=1.0, n_cal=12):
        """cabeza y boca: intensidad (1.0 = igual al gesto). Mientras calibra promedia n_cal cuadros y deja quieto al personaje."""
        if s.neutro is None:
            s.muestras = (s.muestras or []) + [mov]
            if len(s.muestras) < n_cal: return s.dibujar(P)
            u = s.muestras[2:]  # los primeros sirven para asentar el recorte
            s.neutro = tuple(np.median([m[i] for m in u], axis=0) for i in range(5)); s.muestras = None; s.parpadeo = Parpadeo()
        a0, e0, s0, t0, o0 = s.neutro; a, ex, sc, t, o = mov; d = ex - e0; ojos = s.parpadeo.paso(o / np.maximum(o0, .15))
        d[:, LAB] = suave_vec(d[:, LAB] * boca, LIM_LAB); d[:, OJO] = suave_vec(d[:, OJO], np.where(d[:, OJO, 1:2] > 0, P.lim_ojo, LIM_OJO)) * (1 - ojos.max())
        d[:, RESTO] = suave_vec(d[:, RESTO] * boca, LIM_RESTO)
        return s.dibujar(P, (a - a0) * cabeza, d, 1 + suave((sc / s0 - 1) * cabeza, -LIM_ESC, LIM_ESC), [suave(v * cabeza, -LIM_T, LIM_T) for v in (t - t0)[:2]], ojos=ojos)
