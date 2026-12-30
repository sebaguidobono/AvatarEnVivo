"""Prueba de protocolo, errores, tiempos y velocidad (sin webcam ni camara virtual).
uso: python.exe probar_servicio.py CARPETA_INSTALADA VIDEO CARPETA_RETRATOS (al menos 6 imagenes con cara)"""
import asyncio, hashlib, io, json, os, shutil, subprocess, sys, tempfile, time
from websockets.legacy.client import connect; import websockets; from websockets.legacy.exceptions import InvalidStatusCode; from PIL import Image
APP, VIDEO, RETR = sys.argv[1:4]; TMP = tempfile.mkdtemp(prefix="prueba ñandú "); PUERTO = 47811; URL = f"ws://127.0.0.1:{PUERTO}"; ORI = "http://localhost:30000"; CL = "clave-de-prueba-larga"
json.dump(dict(puerto=PUERTO, clave=CL, origenes=[ORI], idioma="es"), open(os.path.join(TMP, "config.json"), "w")); R = []
def ok(n, c, x=""): R.append(bool(c)); print("OK " if c else "MAL", n, x, flush=True)
def lanzar(num): return subprocess.Popen([os.path.join(APP, "python", "python.exe"), os.path.join(APP, "servicio", "servicio.py"), "--video", VIDEO, "--sin-ventana", "--sin-virtual", "--datos", TMP, "--numeros", os.path.join(TMP, num), "--segundos", "80"], stdout=open(os.path.join(TMP, "salida.txt"), "a"), stderr=subprocess.STDOUT)
async def abrir(clave=CL, origen=ORI, **k):
    ws = await connect(URL, origin=origen, max_size=2**24, **k)
    if clave is not None: await ws.send(json.dumps(dict(t="hola", protocolo=1, clave=clave)))
    return ws
async def hasta(ws, *t, s=20):
    async with asyncio.timeout(s) if hasattr(asyncio, "timeout") else _nada():
        while True:
            m = json.loads(await asyncio.wait_for(ws.recv(), s))
            if m["t"] in t: return m
class _nada:
    async def __aenter__(s): pass
    async def __aexit__(s, *a): pass
async def cierre(ws):
    try:
        while True: await asyncio.wait_for(ws.recv(), 5)
    except websockets.ConnectionClosed as e: return e.code
async def activar(ws, datos, id="1", nombre="x", h=None, mandar=True):
    h = h or hashlib.sha256(datos).hexdigest(); t = time.perf_counter(); envio = False
    await ws.send(json.dumps(dict(t="activar", id=id, hash=h, ref="ref-" + nombre, nombre=nombre, cabeza=.6, boca=1.)))
    while True:
        m = await hasta(ws, "falta", "activado", "error")
        if m["t"] == "falta":
            envio = True
            if not mandar: return m, 0, envio
            await ws.send(datos); continue
        return m, round((time.perf_counter() - t) * 1000), envio
def gpu():
    return int(subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.split()[0])
async def estado(ws):
    while True:
        m = await hasta(ws, "estado")
        return m
async def main():
    base = [gpu() for _ in range(6) if not time.sleep(.3)]
    try: await abrir(); ok("servicio apagado", False)
    except OSError: ok("servicio apagado: rechaza enseguida", True)
    p = lanzar("n1.json"); t = time.time()
    while True:
        try: ws = await abrir(); break
        except OSError:
            if time.time() - t > 40 or p.poll() is not None: print(open(os.path.join(TMP, "salida.txt")).read()[-1500:]); return
            await asyncio.sleep(.3)
    print("arranque %.1fs" % (time.time() - t)); ok("hola", (await hasta(ws, "hola"))["protocolo"] == 1); ok("arranca en camara normal", (await estado(ws))["modo"] == "camara")
    for o in (None, "null", "file://", "https://a.com/x", "chrome-extension://abc"):
        try: await abrir(origen=o); ok(f"origen {o}", False)
        except InvalidStatusCode as e: ok(f"origen rechazado: {o}", e.status_code == 403)
    try: await abrir(extra_headers={"Host": "malo.com"}); ok("host", False)
    except Exception as e: ok("host ajeno rechazado", True, type(e).__name__)
    for o in ("https://sitio-malo.com", "http://localhost:30001"): ok(f"sitio sin aprobar, aun con la clave: {o}", await cierre(await abrir(origen=o)) == 4401)
    ok("clave mala", await cierre(await abrir("otra")) == 4401); ok("clave vacia", await cierre(await abrir("")) == 4401)
    w = await abrir(None); await w.send(json.dumps(dict(t="activar"))); ok("sin saludo", await cierre(w) == 4400)
    w = await abrir(None); await w.send(json.dumps(dict(t="hola", protocolo=9, clave=CL))); ok("version", await cierre(w) == 4402)
    w = await abrir(None); await w.send(json.dumps(dict(t="emparejar"))); ok("pedir permiso queda esperando", (await hasta(w, "esperando"))["t"] == "esperando"); await w.close()
    await ws.send("basura"); ok("mensaje invalido", (await hasta(ws, "error"))["codigo"] == "protocolo")
    await ws.send(b"123"); ok("bytes sueltos", (await hasta(ws, "error"))["codigo"] == "protocolo")
    await ws.send(json.dumps(dict(t="ajustes", cabeza=9, boca=1))); ok("intensidad fuera de rango", (await hasta(ws, "error"))["codigo"] == "protocolo")
    def png(w, h): b = io.BytesIO(); Image.new("RGB", (w, h), (90, 60, 40)).save(b, "PNG"); return b.getvalue()
    b = io.BytesIO(); Image.new("RGB", (100, 100)).save(b, "BMP")
    for n, d, c in (("svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", "imagen_formato"), ("bmp", b.getvalue(), "imagen_formato"), ("chica", png(20, 20), "imagen_chica"), ("enorme", png(9000, 80), "imagen_grande"), ("cortada", png(500, 500)[:200], "imagen_formato"), ("sin cara", png(400, 400), "sin_cara"), ("sin cara (memoria)", png(400, 400), "sin_cara")):
        m, ms, e = await activar(ws, d); ok("imagen " + n, m.get("codigo") == c, f"{m.get('codigo')} {ms}ms envio={e}")
    m, _, _ = await activar(ws, png(300, 300), h="0" * 64); ok("hash cambiado", m.get("codigo") == "hash")
    w = await abrir(); await w.send(json.dumps(dict(t="activar", id="1", hash="1" * 64))); await hasta(w, "falta")
    try: await w.send(b"0" * (16 * 2**20)); ok("mas de 15 MB", await cierre(w) == 1009)
    except websockets.ConnectionClosed as e: ok("mas de 15 MB", e.code == 1009)
    ok("sigue en camara normal tras los errores", (await estado(ws))["modo"] == "camara")
    g = []
    for _ in range(10): await asyncio.sleep(.3); g.append(gpu())
    print("GPU antes de abrir", base, "| en camara normal", g)
    ps = RETR; L = sorted(os.listdir(ps)); bien = []
    for f in L:
        d = open(os.path.join(ps, f), "rb").read(); m, ms, e = await activar(ws, d, nombre=f)
        print(f"   {f:28} {m['t']:9} {m.get('codigo','')} {ms} ms {m.get('giros','')}", flush=True)
        if m["t"] == "activado": bien.append((f, d))
    ok("al menos 6 retratos", len(bien) >= 6, len(bien))
    ms = []
    for f, d in bien[:6]: m, t, e = await activar(ws, d, nombre=f); ms.append(t); assert not e
    ok("cambio a retrato ya preparado", max(ms) < 700, ms)
    b = io.BytesIO(); Image.open(os.path.join(ps, bien[0][0])).convert("RGB").resize((700, 700)).save(b, "PNG"); d = b.getvalue(); w = await abrir()
    await w.send(json.dumps(dict(t="activar", id="c", hash=hashlib.sha256(d).hexdigest(), ref="no", nombre="cancelado"))); await hasta(w, "falta"); await w.send(d); await asyncio.sleep(.4); await w.send(json.dumps(dict(t="cancelar"))); await asyncio.sleep(3)
    await w.close(); w = await abrir(); e = await estado(w); ok("cancelar deja el avatar anterior", e["modo"] == "avatar" and e["nombre"] == bien[5][0], e["nombre"]); await w.close()
    await ws.send(json.dumps(dict(t="calibrar"))); await asyncio.sleep(.1); await ws.send(json.dumps(dict(t="ajustes", cabeza=.4, boca=.8))); t = time.time(); e = {}
    while e.get("cabeza") != .4 and time.time() - t < 3: e = await estado(ws)
    ok("ajustes", e["cabeza"] == .4 and e["boca"] == .8, e)
    # corte a mitad de una carga y con personaje activo
    w = await abrir(); await activar(w, png(333, 333), mandar=False); w.transport.abort(); await asyncio.sleep(.3)
    ws.transport.abort(); await asyncio.sleep(1); ws = await abrir(); e = await estado(ws); ok("corte: el avatar sigue y se recupera el estado", e["modo"] == "avatar", e["nombre"])
    await activar(ws, bien[0][1], nombre="velocidad"); await asyncio.sleep(9)
    await ws.send(json.dumps(dict(t="normal"))); t = time.time(); m = {}
    while m.get("modo") != "camara" and time.time() - t < 3: m = await hasta(ws, "estado")
    ok("volver a camara normal", m.get("modo") == "camara", f"{(time.time() - t) * 1000:.0f} ms"); await asyncio.sleep(2)
    print("esperando fin..."); c = None
    try: c = await asyncio.wait_for(cierre2(ws), 60)
    except asyncio.TimeoutError: pass
    ok("al cerrar el servicio avisa la desconexion", c is not None, c); p.wait(10)
    print(open(os.path.join(TMP, "n1.json"), encoding="utf8").read()); print(open(os.path.join(TMP, "salida.txt")).read()[-600:])
    # reinicio: la memoria de disco sirve
    p = lanzar("n2.json")
    while True:
        try: ws = await abrir(); break
        except OSError: await asyncio.sleep(.3)
    m, t, e = await activar(ws, bien[1][1]); ok("tras reiniciar no vuelve a pedir la imagen", m["t"] == "activado" and not e, f"{t} ms"); p.terminate()
    print(f"RESULTADO {sum(R)}/{len(R)}")
async def cierre2(ws):
    try:
        while True: await ws.recv()
    except websockets.ConnectionClosed as e: return e.code
asyncio.run(main())
shutil.rmtree(TMP, ignore_errors=True)
