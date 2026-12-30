"""Ventana real, permiso por sitio y camara virtual de OBS leida de vuelta. No abre ninguna webcam: usa un video.
uso: python.exe probar_ventana.py CARPETA_INSTALADA VIDEO RETRATO CARPETA_CAPTURAS"""
import asyncio, ctypes, hashlib, json, os, subprocess, sys, tempfile, time
from ctypes import wintypes as W
from websockets.legacy.client import connect; import websockets, cv2, numpy as np
from PIL import ImageGrab
APP, VIDEO, RETR, CAP = sys.argv[1:5]; sys.path.insert(0, os.path.join(APP, "servicio")); import dispositivos as D
TMP = tempfile.mkdtemp(prefix="ventana ñandú "); PUERTO = 47812; U = ctypes.windll.user32; U.FindWindowW.restype = W.HWND; U.FindWindowW.argtypes = [W.LPCWSTR, W.LPCWSTR]; U.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]; U.GetWindow.restype = W.HWND; U.GetWindow.argtypes = [W.HWND, W.UINT]
TIT = "Avatar en vivo - Live Avatar"; R = []
def ok(n, c, x=""): R.append(bool(c)); print("OK " if c else "MAL", n, x, flush=True)
def cfg(): return json.load(open(os.path.join(TMP, "config.json"), encoding="utf8"))
def tecla(c): h = U.FindWindowW(None, TIT); h = U.GetWindow(h, 5) or h; U.PostMessageW(h, 0x100, ord(c.upper()), 0); U.PostMessageW(h, 0x101, ord(c.upper()), 0)
class RECT(ctypes.Structure): _fields_ = [(k, ctypes.c_long) for k in "abcd"]
class BIH(ctypes.Structure): _fields_ = [("s", W.DWORD), ("w", W.LONG), ("h", W.LONG), ("p", W.WORD), ("b", W.WORD), ("c", W.DWORD), ("i", W.DWORD), ("x", W.LONG), ("y", W.LONG), ("u", W.DWORD), ("v", W.DWORD)]
def foto(n):
    """Solo la ventana del servicio (PrintWindow), no la pantalla."""
    g = ctypes.windll.gdi32; U.GetDC.restype = U.GetWindowDC.restype = g.CreateCompatibleDC.restype = g.CreateCompatibleBitmap.restype = g.SelectObject.restype = ctypes.c_void_p
    h = U.FindWindowW(None, TIT); r = RECT(); U.GetClientRect(h, ctypes.byref(r)); w, a = r.c, r.d; dc = U.GetDC(h); V = ctypes.c_void_p
    m = g.CreateCompatibleDC(V(dc)); b = g.CreateCompatibleBitmap(V(dc), w, a); g.SelectObject(V(m), V(b)); U.PrintWindow(h, V(m), 3); i = BIH(40, w, -a, 1, 32, 0, 0, 0, 0, 0, 0); buf = np.zeros((a, w, 4), np.uint8)
    g.GetDIBits(V(m), V(b), 0, a, buf.ctypes.data_as(V), ctypes.byref(i), 0); g.DeleteObject(V(b)); g.DeleteDC(V(m)); U.ReleaseDC(h, V(dc)); cv2.imencode(".png", buf[..., :3])[1].tofile(os.path.join(CAP, n + ".png"))
async def pedir(o): ws = await connect(f"ws://127.0.0.1:{PUERTO}", origin=o); await ws.send(json.dumps(dict(t="emparejar"))); await ws.recv(); return ws
async def fin(ws, s=3):
    try: return json.loads(await asyncio.wait_for(ws.recv(), s))
    except websockets.ConnectionClosed as e: return e.code
    except asyncio.TimeoutError: return None
def lanzar(*x): return subprocess.Popen([os.path.join(APP, "python", "python.exe"), os.path.join(APP, "servicio", "servicio.py"), "--datos", TMP, *x], stdout=open(os.path.join(TMP, "s.txt"), "a"), stderr=subprocess.STDOUT)
async def lista():
    for _ in range(100):
        if U.FindWindowW(None, TIT): await asyncio.sleep(2.5); return
        await asyncio.sleep(.2)
async def main():
    ocup = D._k.OpenFileMappingW(4, False, D.CamaraVirtual.NOMBRE); assert not ocup, "la camara virtual esta en uso: no pruebo"
    json.dump(dict(puerto=PUERTO, idioma="es"), open(os.path.join(TMP, "config.json"), "w"))
    p = lanzar(); await lista(); foto("1_elegir_es"); tecla("L"); await asyncio.sleep(.6); foto("1_elegir_en"); ok("idioma guardado", cfg()["idioma"] == "en"); tecla("L"); await asyncio.sleep(.5)
    tecla("E"); await asyncio.sleep(.5); ok("sin elegir camara no se abre ninguna", cfg()["camara"] == ""); tecla("Q")
    ok("Q cierra", p.wait(15) is not None, p.returncode)
    p = lanzar("--video", VIDEO); await lista(); foto("2_normal")
    c = cfg(); ok("primer arranque: ningun sitio aprobado y clave nueva", c["origenes"] == [] and len(c["clave"]) >= 24)
    malo, bueno = "https://sitio-raro.example", "https://mi-foundry.example:30000"
    tecla("P"); a = await pedir(malo); tecla("P"); await asyncio.sleep(.5); ok("P apretada antes de verlo no aprueba", cfg()["origenes"] == []); await asyncio.sleep(.6); foto("3_permiso_es")
    b = await pedir(bueno); await asyncio.sleep(.3); tecla("N"); tecla("N"); ok("N rechaza solo el que se ve", await fin(a) == 4403 and cfg()["origenes"] == []); await asyncio.sleep(1.3); foto("3b_permiso"); tecla("P"); m = await fin(b)
    ok("P entrega la clave al sitio que se ve", isinstance(m, dict) and m["clave"] == c["clave"]); ok("queda guardado solo ese sitio", cfg()["origenes"] == [bueno], cfg()["origenes"])
    w = await connect(f"ws://127.0.0.1:{PUERTO}", origin=malo); await w.send(json.dumps(dict(t="hola", protocolo=1, clave=c["clave"]))); ok("el rechazado no entra ni con la clave", await fin(w) == 4401)
    w = await connect(f"ws://127.0.0.1:{PUERTO}", origin=bueno); await w.send(json.dumps(dict(t="hola", protocolo=1, clave=c["clave"]))); ok("el aprobado entra", (await fin(w))["t"] == "hola")
    d = open(RETR, "rb").read(); await w.send(json.dumps(dict(t="activar", id="1", hash=hashlib.sha256(d).hexdigest(), ref="r", nombre="Personaje de prueba", cabeza=.6, boca=1.))); t0 = time.time(); m = {}
    while time.time() - t0 < 20 and m.get("t") != "activado":
        m = json.loads(await asyncio.wait_for(w.recv(), 20))
        if m["t"] == "falta": await w.send(d)
    i = [k for k, n in enumerate(D.camaras()) if n == "OBS Virtual Camera"][0]; await asyncio.sleep(3); v = cv2.VideoCapture(i, cv2.CAP_DSHOW); v.set(3, 1280); v.set(4, 720); q = None; n = 0; t0 = time.time()
    while time.time() - t0 < 4: g, f = v.read(); n += g; q = f if g else q
    v.release(); foto("4_avatar"); cv2.imencode(".jpg", q)[1].tofile(os.path.join(CAP, "4_leido_de_obs.jpg")); ok("se lee por la camara virtual", q is not None and q.shape == (720, 1280, 3) and q.std() > 20, f"{q.shape} {n} cuadros en 4 s")
    x = D._k.OpenFileMappingW(4, False, D.CamaraVirtual.NOMBRE); 
    try: D.CamaraVirtual(1280, 720); ok("salida ocupada", False)
    except D.SalidaOcupada: ok("si otro usa la camara virtual, avisa", True)
    D._k.CloseHandle(x); tecla("Q"); ok("cierra", p.wait(15) == 0, p.returncode); o = D._k.OpenFileMappingW(4, False, D.CamaraVirtual.NOMBRE); ok("al cerrar libera la camara virtual", not o)
    t = np.zeros((720, 1280, 3), np.uint8); t[:, :426] = (200, 30, 30); t[:, 426:853] = (30, 180, 30); t[:, 853:] = (30, 30, 200); s = D.CamaraVirtual(1280, 720); v = None
    for k in range(60):
        s.enviar(t); time.sleep(.03)
        if k == 10: v = cv2.VideoCapture(i, cv2.CAP_DSHOW); v.set(3, 1280); v.set(4, 720)
        if v: g, f = v.read()
    v.release(); s.cerrar(); e = [abs(cv2.resize(f, (1280, 720))[360, x][::-1].astype(int) - t[360, x]).max() for x in (200, 640, 1060)]; ok("colores exactos en la camara virtual", isinstance(e, list) and max(e) < 12, e)
    print(open(os.path.join(TMP, "s.txt")).read()[-500:]); print(f"RESULTADO {sum(R)}/{len(R)}")
asyncio.run(main())
