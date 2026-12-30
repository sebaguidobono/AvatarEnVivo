"""Fuente de video: webcam elegida por nombre, o un video de ejemplo. Guarda en memoria solo el ultimo cuadro."""
import threading, time
import cv2
from dispositivos import camaras

class SinCamara(Exception): pass
class Fuente(threading.Thread):
    """Si la camara falla o esta ocupada, vuelve a intentar sola cada 3 segundos."""
    def __init__(s, nombre, n, resolucion, video=None):
        super().__init__(daemon=True); s.nombre, s.orden, s.res, s.video = nombre, n, tuple(int(v) for v in resolucion.split("x")), video
        s.cv = threading.Condition(); s.f = None; s.t = 0.; s.n = 0; s.fin = threading.Event(); s.ok = False; s.motivo = ""
    def _abrir(s):
        if s.video: c = cv2.VideoCapture(s.video)
        else:
            i = [k for k, n in enumerate(camaras()) if n == s.nombre]
            if not i: raise SinCamara("falta")
            c = cv2.VideoCapture(i[min(s.orden, len(i) - 1)], cv2.CAP_DSHOW)
            for k, v in ((cv2.CAP_PROP_FRAME_WIDTH, s.res[0]), (cv2.CAP_PROP_FRAME_HEIGHT, s.res[1]), (cv2.CAP_PROP_FPS, 30), (cv2.CAP_PROP_BUFFERSIZE, 1)): c.set(k, v)
        if not c.read()[0]: c.release(); raise SinCamara("ocupada")
        return c
    def run(s):
        while not s.fin.is_set():
            c = None
            try:
                c = s._abrir(); s.ok = True; s.motivo = ""; fallos = 0; prox = time.perf_counter()
                while not s.fin.is_set() and fallos < 60:
                    ok, f = c.read()
                    if not ok:
                        if s.video: c.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        else: time.sleep(.02)
                        fallos += 1; continue
                    fallos = 0
                    if s.video: prox += 1 / 30; time.sleep(max(0, prox - time.perf_counter()))
                    with s.cv: s.f, s.t, s.n = f, time.perf_counter(), s.n + 1; s.cv.notify()
                if fallos: raise SinCamara("ocupada")
            except SinCamara as e: s.motivo = str(e)
            finally:
                s.ok = False
                if c: c.release()
            s.fin.wait(3)
    def nuevo(s, visto, espera=.1):
        with s.cv: s.cv.wait_for(lambda: s.n != visto, timeout=espera); return s.f, s.t, s.n
    def cerrar(s):
        s.fin.set()
        if s.is_alive(): s.join(4)
