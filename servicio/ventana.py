"""Ventana del servicio: vista previa, avisos y eleccion de camara. Textos en español e ingles."""
import ctypes, os
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
TITULO = "Avatar en vivo - Live Avatar"; AN, AL, PIE = 720, 405, 150
RES = ["1280x720", "1920x1080", "640x480"]
TX = {
 "es": dict(normal="CÁMARA NORMAL", sin_cara="NO VEO TU CARA", calibrando="CALIBRANDO: mirá de frente, con la boca cerrada", preparando="preparando...", conectado="Foundry: conectado", esperando="Foundry: esperando",
   teclas="R recalibrar    0 cámara normal    C elegir cámara    L English    Q salir", abriendo="Abriendo la cámara...", cam_falta="No encuentro la cámara «{0}». Conectala, o apretá C para elegir otra.", cam_ocupada="La cámara no entrega imagen. Puede estar en uso en otro programa.",
   salida="La cámara virtual de OBS está en uso. Cerrá OBS o apagá su cámara virtual; reintento solo.", sin_obs="Falta la cámara virtual de OBS. Instalá OBS Studio desde obsproject.com y volvé a abrir este programa.",
   pide="Este sitio pide usar tu avatar:", permitir="P  permitir          N  rechazar", cuidado="Aprobá solo si es la dirección de TU Foundry.",
   elegir="Elegí tu cámara", ninguna="No encontré ninguna cámara. Conectala y apretá A para buscar de nuevo.", resolucion="Resolución: {0}   (E para cambiar)", ayuda_cam="Apretá el número de tu cámara.    A buscar de nuevo    L English    Q salir", volver="    C volver"),
 "en": dict(normal="NORMAL CAMERA", sin_cara="I CAN'T SEE YOUR FACE", calibrando="CALIBRATING: look straight ahead, mouth closed", preparando="preparing...", conectado="Foundry: connected", esperando="Foundry: waiting",
   teclas="R recalibrate    0 normal camera    C choose camera    L Español    Q quit", abriendo="Opening the camera...", cam_falta="Can't find the camera \"{0}\". Plug it in, or press C to choose another.", cam_ocupada="The camera gives no picture. Another program may be using it.",
   salida="The OBS virtual camera is in use. Close OBS or stop its virtual camera; I'll retry by myself.", sin_obs="The OBS virtual camera is missing. Install OBS Studio from obsproject.com and open this program again.",
   pide="This site asks to use your avatar:", permitir="P  allow          N  reject", cuidado="Allow it only if it is the address of YOUR Foundry.",
   elegir="Choose your camera", ninguna="I found no camera. Plug one in and press A to search again.", resolucion="Resolution: {0}   (E to change)", ayuda_cam="Press the number of your camera.    A search again    L Español    Q quit", volver="    C back")}
def idioma_windows(): return "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 10 else "en"
_f = {}
def letra(n, neg=False):
    if (n, neg) not in _f:
        try: _f[n, neg] = ImageFont.truetype(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segoeuib.ttf" if neg else "segoeui.ttf"), n)
        except OSError: _f[n, neg] = ImageFont.load_default(n)
    return _f[n, neg]
BLANCO, GRIS, AMAR, FONDO = (240, 240, 240), (170, 170, 180), (255, 214, 90), (24, 22, 28)
class Ventana:
    def __init__(s): cv2.namedWindow(TITULO, cv2.WINDOW_AUTOSIZE); s.clave = None; s.img = None
    def cerrada(s): return cv2.getWindowProperty(TITULO, cv2.WND_PROP_VISIBLE) < 1
    def _panel(s, clave, alto, dibujo):
        if clave != s.clave:
            im = Image.new("RGB", (AN, alto), FONDO); dibujo(ImageDraw.Draw(im)); s.img = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR); s.clave = clave
        return s.img
    def tecla(s, img):
        cv2.imshow(TITULO, img); c = cv2.waitKey(1) & 0xFF; return "" if c == 255 else "ESC" if c == 27 else chr(c).upper()
    def _linea(s, d, x, y, t, f, col, ancho=AN - 28):
        while f.getlength(t) > ancho and len(t) > 4: t = t[:-2].rstrip("…") + "…"
        d.text((x, y), t, font=f, fill=col)
    def _origen(s, d, x, y, o):
        """La direccion se muestra entera: achica la letra y usa dos renglones. Si aun asi no entra, muestra el final, que es donde esta el dominio real."""
        for n in (23, 19, 16, 13):
            f = letra(n, True)
            if f.getlength(o) <= AN - 28: d.text((x, y), o, font=f, fill=AMAR); return
        k = next((k for k in range(len(o), 0, -1) if f.getlength(o[:k]) <= AN - 28)); r = o[k:]
        if f.getlength(r) > AN - 28:
            while f.getlength("(...)" + r) > AN - 28: r = r[1:]
            r = "(...)" + r
        d.text((x, y), o[:k], font=f, fill=AMAR); d.text((x, y + 18), r, font=f, fill=AMAR)
    def video(s, t, rgb, titulo, conectado, avisos, pide):
        def dib(d):
            if pide:
                s._linea(d, 14, 8, t["pide"], letra(17), BLANCO); s._origen(d, 14, 32, pide); s._linea(d, 14, 72, t["cuidado"], letra(16), GRIS); s._linea(d, 14, 104, t["permitir"], letra(21, True), BLANCO); return
            s._linea(d, 14, 8, titulo, letra(20, True), BLANCO); s._linea(d, 14, 38, t["conectado" if conectado else "esperando"], letra(16), GRIS)
            for i, a in enumerate(avisos[:2]): s._linea(d, 14, 64 + 24 * i, a, letra(15), AMAR)
            s._linea(d, 14, 120, t["teclas"], letra(15), GRIS)
        v = np.zeros((AL, AN, 3), np.uint8) if rgb is None else cv2.cvtColor(cv2.resize(rgb, (AN, AL), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2BGR)
        return s.tecla(np.vstack([v, s._panel(("v", id(t), titulo, conectado, tuple(avisos), pide), PIE, dib)]))
    def elegir(s, t, lista, res, volver):
        def dib(d):
            s._linea(d, 24, 18, t["elegir"], letra(28, True), BLANCO)
            if not lista: s._linea(d, 24, 80, t["ninguna"], letra(17), AMAR)
            for i, n in enumerate(lista[:9]): s._linea(d, 24, 76 + 38 * i, f"{i + 1}    {n}", letra(21), BLANCO)
            s._linea(d, 24, AL + PIE - 74, t["resolucion"].format(res), letra(17), GRIS); s._linea(d, 24, AL + PIE - 40, t["ayuda_cam"] + (t["volver"] if volver else ""), letra(16), GRIS)
        return s.tecla(s._panel(("e", id(t), tuple(lista), res, volver), AL + PIE, dib))
