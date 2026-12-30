"""Servidor WebSocket local: solo 127.0.0.1, con clave y con una lista de Foundry aprobados a mano en la ventana del servicio.
Un sitio que no esta en la lista solo puede pedir permiso. No toca la placa: deja pedidos en una cola."""
import asyncio, hashlib, hmac, io, json, os, queue, re, secrets, threading, time
import numpy as np, websockets
from websockets.legacy.server import serve
from PIL import Image

PROTOCOLO = 1; MAX_BYTES = 15 * 2**20; MAX_SALUDO = 4096; MAX_SIN_CLAVE = 24; MAX_LADO = 8192; MAX_PIXELES = 40_000_000; LADO_UTIL = 1600
FORMATOS = {"PNG", "JPEG", "WEBP"}
BASE = {"puerto": 47800, "camara": "", "camara_n": 0, "resolucion": "1280x720", "idioma": "", "clave": "", "origenes": []}
ORIGEN = re.compile(r"https?://[a-z0-9.\-]{1,253}(:\d{1,5})?|https?://\[[0-9a-f:]{2,45}\](:\d{1,5})?")

def guardar_config(ruta, c):
    with open(ruta + ".tmp", "w", encoding="utf8") as f: json.dump(c, f, indent=1, ensure_ascii=False)
    os.replace(ruta + ".tmp", ruta)

def leer_config(ruta):
    try:
        with open(ruta, encoding="utf8") as f: c = json.load(f)
        c = {k: c[k] if isinstance(c.get(k), type(v)) else v for k, v in BASE.items()}
    except (FileNotFoundError, ValueError, AttributeError): c = dict(BASE)
    c["origenes"] = [o for o in c["origenes"] if isinstance(o, str) and ORIGEN.fullmatch(o)]
    if not 1024 <= c["puerto"] <= 65535: c["puerto"] = BASE["puerto"]
    if len(c["clave"]) < 16: c["clave"] = secrets.token_urlsafe(24)
    guardar_config(ruta, c); return c

class ErrorImagen(Exception): pass

def abrir_imagen(datos):
    """Valida tipo real (no el declarado), tamano y medidas; devuelve RGB sin transparencia."""
    if len(datos) > MAX_BYTES: raise ErrorImagen("grande")
    try:
        im = Image.open(io.BytesIO(datos), formats=sorted(FORMATOS))
        if max(im.size) > MAX_LADO or im.size[0] * im.size[1] > MAX_PIXELES: raise ErrorImagen("grande")
        if min(im.size) < 64: raise ErrorImagen("chica")
        im.seek(0); im = im.convert("RGBA")
    except ErrorImagen: raise
    except Exception: raise ErrorImagen("formato")
    if max(im.size) > LADO_UTIL: im.thumbnail((LADO_UTIL, LADO_UTIL), Image.LANCZOS)
    return np.array(Image.alpha_composite(Image.new("RGBA", im.size, (18, 16, 20, 255)), im).convert("RGB"))

class Servidor(threading.Thread):
    def __init__(s, cfg, guardar=lambda: None):
        super().__init__(daemon=True); s.cfg = cfg; s.guardar = guardar; s.pedidos = queue.Queue(); s.clientes = set(); s.esperan = {}; s.sin_clave = 0
        s.estado = {"t": "estado", "modo": "camara"}; s.conocidos = lambda h: False
        s.listo = threading.Event(); s.fallo = None; s.loop = None

    # ---- llamadas desde el hilo principal ----
    def publicar(s, est):
        s.estado = est; s._en_loop(s._difundir(est))
    def responder(s, ws, msg): s._en_loop(s._mandar(ws, msg))
    def pedido(s):
        """Origen del pedido de permiso mas viejo, o None. Se muestra y se responde de a uno."""
        return next(iter(list(s.esperan.values())), None)
    def aprobar(s, origen):
        """El DM aprobo este origen en la ventana: queda en la lista y recibe la clave. Los demas pedidos siguen esperando."""
        if origen not in s.cfg["origenes"]: s.cfg["origenes"].append(origen); s.guardar()
        s._en_loop(s._aprobar(origen))
    def rechazar(s, origen): s._en_loop(s._rechazar(origen))
    def cerrar(s):
        if s.loop: s.loop.call_soon_threadsafe(s.fin.set)
        s.join(3)
    def _en_loop(s, co):
        if s.loop and s.loop.is_running(): asyncio.run_coroutine_threadsafe(co, s.loop)
        else: co.close()

    # ---- hilo de red ----
    def run(s):
        try: asyncio.run(s._servir())
        except OSError as e: s.fallo = e; s.listo.set()

    async def _servir(s):
        s.loop = asyncio.get_running_loop(); s.fin = asyncio.Event()
        async with serve(s._cliente, "127.0.0.1", s.cfg["puerto"], max_size=MAX_SALUDO, max_queue=4,
                                    ping_interval=20, ping_timeout=20, process_request=s._revisar_host, server_header=None):
            s.listo.set(); await s.fin.wait()

    async def _revisar_host(s, ruta, cab):
        if cab.get("Host", "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"): return 403, [], b"host\n"
        if not ORIGEN.fullmatch(cab.get("Origin", "")) or len(cab.get_all("Origin")) != 1: return 403, [], b"origen\n"

    async def _mandar(s, ws, msg):
        try: await ws.send(json.dumps(msg, ensure_ascii=False))
        except websockets.ConnectionClosed: pass
    async def _difundir(s, msg):
        for ws in list(s.clientes): await s._mandar(ws, msg)
    async def _aprobar(s, origen):
        for ws in [w for w, o in s.esperan.items() if o == origen]:
            await s._mandar(ws, {"t": "clave", "clave": s.cfg["clave"]}); s.esperan.pop(ws, None)
    async def _rechazar(s, origen):
        for ws in [w for w, o in s.esperan.items() if o == origen]: s.esperan.pop(ws, None); await ws.close(4403, "rechazado")

    async def _cliente(s, ws):
        try:
            # hasta presentar la clave, un sitio solo puede mandar mensajes cortos, y no mas de MAX_SIN_CLAVE a la vez
            if s.sin_clave >= MAX_SIN_CLAVE: return await ws.close(1013, "lleno")
            s.sin_clave += 1
            try:
                if not await s._saludo(ws): return
            finally: s.sin_clave -= 1
            ws.max_size = MAX_BYTES + 1024
            s.clientes.add(ws); await s._mandar(ws, {"t": "hola", "protocolo": PROTOCOLO}); await s._mandar(ws, s.estado)
            falta = None     # activacion que espera los bytes de su imagen
            async for m in ws:
                if isinstance(m, bytes):
                    if falta is None: await s._mandar(ws, {"t": "error", "codigo": "protocolo"}); continue
                    p, falta = falta, None
                    if not hmac.compare_digest(hashlib.sha256(m).hexdigest(), p["hash"]):
                        await s._mandar(ws, {"t": "error", "id": p["id"], "codigo": "hash"}); continue
                    try: p["img"] = await s.loop.run_in_executor(None, abrir_imagen, m)
                    except ErrorImagen as e: await s._mandar(ws, {"t": "error", "id": p["id"], "codigo": "imagen_" + str(e)}); continue
                    s.pedidos.put((ws, p)); continue
                if s.pedidos.qsize() > 50: await asyncio.sleep(.2)      # no deja acumular pedidos sin limite
                p = s._validar(m)
                if p is None: await s._mandar(ws, {"t": "error", "codigo": "protocolo"}); continue
                if p["t"] == "activar" and not s.conocidos(p["hash"]):
                    falta = p; await s._mandar(ws, {"t": "falta", "id": p["id"], "hash": p["hash"]}); continue
                if p["t"] != "activar": falta = None if p["t"] in ("normal", "cancelar") else falta
                s.pedidos.put((ws, p))
        except websockets.ConnectionClosed: pass
        finally: s.clientes.discard(ws); s.esperan.pop(ws, None)

    async def _saludo(s, ws):
        """Primero la clave. Sin clave puede pedir permiso, que se aprueba con una tecla en esta PC."""
        limite = 10
        while True:
            try: m = json.loads(await asyncio.wait_for(ws.recv(), limite))
            except (asyncio.TimeoutError, ValueError, RecursionError): await ws.close(4400, "saludo"); return False
            if not isinstance(m, dict): await ws.close(4400, "saludo"); return False
            if m.get("t") == "hola":
                if m.get("protocolo") != PROTOCOLO: await ws.close(4402, "version"); return False
                if ws.request_headers["Origin"] in s.cfg["origenes"] and hmac.compare_digest(str(m.get("clave", "")).encode(), s.cfg["clave"].encode()): s.esperan.pop(ws, None); return True
                await asyncio.sleep(.5); await ws.close(4401, "clave"); return False
            if m.get("t") != "emparejar" or len(s.esperan) >= 3 or ws in s.esperan: await ws.close(4400, "saludo"); return False
            s.esperan[ws] = ws.request_headers["Origin"]; limite = 120; await s._mandar(ws, {"t": "esperando"})

    @staticmethod
    def _validar(m):
        try: p = json.loads(m)
        except (ValueError, RecursionError): return None
        if not isinstance(p, dict): return None
        num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1.5
        t = p.get("t")
        if t in ("normal", "calibrar", "cancelar"): return {"t": t}
        if not (num(p.get("cabeza", .6)) and num(p.get("boca", 1.))): return None
        q = {"t": t, "cabeza": float(p.get("cabeza", .6)), "boca": float(p.get("boca", 1.))}
        if t == "ajustes": return q
        h = p.get("hash")
        if t == "activar" and isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h):
            return {**q, "id": str(p.get("id", ""))[:64], "hash": h, "ref": str(p.get("ref", ""))[:200], "nombre": str(p.get("nombre", ""))[:80]}
        return None
