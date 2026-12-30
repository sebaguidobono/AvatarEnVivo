"""Ataques al servicio desde un sitio cualquiera, y conexiones que abre hacia afuera. Sin webcam.
uso: python.exe probar_seguridad.py CARPETA_INSTALADA VIDEO CAPTURA.png"""
import asyncio, io, json, os, shutil, subprocess, sys, tempfile, time
import websockets, numpy as np, cv2; from websockets.legacy.client import connect; from PIL import Image
APP, VIDEO, CAP = sys.argv[1:4]; sys.path.insert(0, os.path.join(APP, "servicio")); T = tempfile.mkdtemp(prefix="seguridad "); U = "ws://127.0.0.1:47814"; O = "http://localhost:30000"; C = "x" * 32; R = []; MALO = "https://sitio-malo.example"
def ok(n, c, x=""): R.append(bool(c)); print("OK " if c else "MAL", n, x, flush=True)
json.dump(dict(puerto=47814, clave=C, origenes=[O]), open(os.path.join(T, "config.json"), "w"))
async def fin(ws):
    try:
        while True: await asyncio.wait_for(ws.recv(), 6)
    except websockets.ConnectionClosed as e: return e.code
    except asyncio.TimeoutError: return "abierta"
async def main():
    p = subprocess.Popen([os.path.join(APP, "python", "python.exe"), os.path.join(APP, "servicio", "servicio.py"), "--datos", T, "--video", VIDEO, "--sin-ventana", "--sin-virtual", "--segundos", "45"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); await asyncio.sleep(5)
    w = await connect(U, origin=MALO)
    try: await w.send("a" * 5_000_000)
    except websockets.ConnectionClosed: pass
    ok("mensaje de 5 MB sin clave: corta", await fin(w) == 1009)
    w = await connect(U, origin=MALO); await w.send("[" * 4000); ok("JSON muy anidado sin clave", await fin(w) == 4400)
    W = [await connect(U, origin=MALO) for _ in range(40)]; await asyncio.sleep(.5); ok("40 conexiones sin clave: deja 24", sum(w.open for w in W) == 24, sum(w.open for w in W)); [await w.close() for w in W]
    w = await connect(U, origin=O, max_size=2**24); await w.send(json.dumps(dict(t="hola", protocolo=1, clave=C))); ok("despues de eso, tu Foundry entra igual", json.loads(await w.recv())["t"] == "hola")
    for n, h in (("ruta en vez de huella", "../../../Windows/win.ini"), ("huella con mayusculas", "A" * 64), ("huella con barra", "a" * 60 + "/../")):
        await w.send(json.dumps(dict(t="activar", id="1", hash=h, ref="r", nombre="n"))); m = {}
        while m.get("t") not in ("error", "falta"): m = json.loads(await w.recv())
        ok(n + ": rechazada", m.get("codigo") == "protocolo")
    b = io.BytesIO(); Image.new("RGB", (8000, 8000)).save(b, "PNG"); import hashlib; d = b.getvalue(); await w.send(json.dumps(dict(t="activar", id="1", hash=hashlib.sha256(d).hexdigest(), ref="r", nombre="n"))); m = {}
    while m.get("t") != "error":
        m = json.loads(await w.recv())
        if m["t"] == "falta": await w.send(d)
    ok("imagen que se infla a 64 megapixeles", m["codigo"] == "imagen_grande", f"{len(d) >> 10} KB")
    s = subprocess.run(["netstat", "-ano"], capture_output=True).stdout.decode("cp850").split("\n"); mias = [l.split() for l in s if l.strip().endswith(" " + str(p.pid))]
    ok("escucha solo en 127.0.0.1 y no se conecta afuera", mias and all(l[1].startswith("127.0.0.1:") for l in mias), sorted({l[1] + ">" + l[2] for l in mias if len(l) == 5 and l[3] != "ESTABLISHED"} | {l[2] for l in mias if len(l) == 4}))
    ok("termina bien", p.wait(60) == 0)
    import ventana as v; V = v.Ventana(); f = np.zeros((720, 1280, 3), np.uint8); ims = []
    for o in ("https://mi-foundry.example:30000", "https://mi-foundry.example.con-un-nombre-largo-para-probar.hosting.example", "https://" + "mi-foundry.example." * 11 + "sitio-malo.example"):
        V.video(v.TX["es"], f, "", False, [], o); ims.append(V.img)
    cv2.imencode(".png", np.vstack(ims))[1].tofile(CAP); print(f"RESULTADO {sum(R)}/{len(R)}")
asyncio.run(main()); shutil.rmtree(T, ignore_errors=True)
