"""Servicio local del modulo "Avatar en vivo" de Foundry.
Sin personaje: pasa la webcam tal cual, sin trabajo de la placa. Con personaje: manda el avatar. Todo sale por la camara virtual de OBS.
No graba video ni lo manda a internet."""
import argparse, collections, json, os, sys, time
AQUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, AQUI); RAIZ = os.path.dirname(AQUI)
p = argparse.ArgumentParser()
p.add_argument("--video"); p.add_argument("--sin-ventana", action="store_true"); p.add_argument("--sin-virtual", action="store_true")
p.add_argument("--datos", default=os.path.join(RAIZ, "datos")); p.add_argument("--modelos", default=os.path.join(RAIZ, "modelos")); p.add_argument("--segundos", type=float, default=0); p.add_argument("--numeros")
a = p.parse_args()
if sys.stdout is None or not a.sin_ventana:      # sin consola: lo que pase queda en datos/registro.txt (solo mensajes, nunca video)
    os.makedirs(a.datos, exist_ok=True); sys.stdout = sys.stderr = open(os.path.join(a.datos, "registro.txt"), "w", encoding="utf8", buffering=1)
def aviso(es, en):
    """Error que impide seguir."""
    print(es)
    if not a.sin_ventana:
        import ctypes; ctypes.windll.user32.MessageBoxW(None, es if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 10 else en, "Avatar en vivo - Live Avatar", 0x10030)
import cv2, numpy as np
from servidor import Servidor, leer_config, guardar_config
from camara import Fuente
from dispositivos import CamaraVirtual, SalidaOcupada, camaras, es_virtual, hay_obs
from ventana import RES, TX, Ventana, idioma_windows
W, H, LADO = 1280, 720, 720

def leer_img(ruta): return cv2.cvtColor(cv2.imdecode(np.fromfile(ruta, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB)     # sirve con acentos en la ruta
def guardar_img(ruta, rgb): cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))[1].tofile(ruta)

class Retratos:
    """Memoria de retratos por hash: en RAM los ultimos 24, y en disco la imagen y sus limites (o que no tiene cara)."""
    def __init__(s, motor, dir):
        s.m, s.dir = motor, dir; s.ram = collections.OrderedDict(); os.makedirs(dir, exist_ok=True)
        viejos = sorted((f for f in os.scandir(dir) if f.name.endswith(".json")), key=lambda f: f.stat().st_mtime)[:-300]      # en disco quedan los ultimos 300
        for f in viejos:
            for ext in (".png", ".json"):
                try: os.remove(os.path.join(dir, f.name[:-5] + ext))
                except OSError: pass
    def _r(s, h, ext): return os.path.join(s.dir, h + ext)
    def conocido(s, h): return h in s.ram or os.path.exists(s._r(h, ".json"))
    def obtener(s, h, nombre, img=None):
        """Generador: cede el control entre pasos para no frenar el video. Devuelve el personaje, o None si no hay cara."""
        if h in s.ram: s.ram.move_to_end(h); return s.ram[h]
        d = None
        if img is None:
            with open(s._r(h, ".json"), encoding="utf8") as f: d = json.load(f)
            if not d["cara"]: return None
            img = leer_img(s._r(h, ".png"))
        P = s.m.cargar(img, nombre, d and d["sumar"]); yield
        if d is None:
            if P is not None:
                yield from s.m.afinar_limites(P); guardar_img(s._r(h, ".png"), img)
            tmp = s._r(h, ".tmp")
            with open(tmp, "w", encoding="utf8") as f: json.dump(dict(cara=P is not None, sumar=P and P.sumar, angulo=P and [round(x, 1) for x in P.ang]), f)
            os.replace(tmp, s._r(h, ".json"))
        if P is not None:
            s.ram[h] = P
            while len(s.ram) > 24: s.ram.popitem(last=False)
        return P

def main():
    os.makedirs(a.datos, exist_ok=True); ruta = os.path.join(a.datos, "config.json"); cfg = leer_config(ruta); guardar = lambda: guardar_config(ruta, cfg); srv = Servidor(cfg, guardar); R = Retratos(None, os.path.join(a.datos, "retratos")); srv.conocidos = R.conocido
    srv.start(); srv.listo.wait(5)
    if srv.fallo: aviso(f"El avatar ya está abierto, o el puerto {cfg['puerto']} lo usa otro programa.", f"The avatar is already open, or port {cfg['puerto']} is used by another program."); sys.exit(3)
    print("Cargando modelos..."); from motor import Motor
    M = R.m = Motor(a.modelos)
    print(f"Escuchando a Foundry en 127.0.0.1:{cfg['puerto']}")
    def abrir():
        f = Fuente(cfg["camara"], cfg["camara_n"], cfg["resolucion"], a.video)
        if a.video or cfg["camara"]: f.start()
        return f
    t = TX[cfg["idioma"] if cfg["idioma"] in TX else idioma_windows()]; fuente = abrir(); eligiendo = not (a.video or cfg["camara"] or a.sin_ventana); lista = []; mostrado = None; desde = 0
    if eligiendo: lista = [c for c in camaras() if not es_virtual(c)]
    vcam = None; prox_v = 0; mal_v = ""
    act = None; aj = dict(cabeza=.6, boca=1.); tarea = None; visto = 0; n = 0; fps = 0.; ant = time.perf_counter(); ini = ant; prox_e = 0; ult = None; sin_cara = False
    nums = collections.defaultdict(lambda: ([], [], [])); preps = []; prim = True; negro = np.zeros((H, W, 3), np.uint8)
    V = None if a.sin_ventana else Ventana()
    def estado():
        return dict(t="estado", modo="avatar" if act else "camara", ref=act["ref"] if act else "", nombre=act["nombre"] if act else "", preparando=tarea["p"]["ref"] if tarea else "",
                    cabeza=aj["cabeza"], boca=aj["boca"], camara=fuente.ok, motivo=fuente.motivo or ("" if fuente.ok else "elegir" if not cfg["camara"] else ""), virtual=vcam is not None, calibrando=bool(act and M.calibrando), sin_cara=bool(act and sin_cara), fps=round(fps, 1))
    def normal():
        nonlocal act, tarea
        act = tarea = None
    try:
        while True:
            # ---- pedidos de Foundry ----
            while not srv.pedidos.empty():
                ws, q = srv.pedidos.get()
                if q["t"] == "normal": normal()
                elif q["t"] == "cancelar": tarea = None
                elif q["t"] == "calibrar": M.calibrar(); M.olvidar()
                elif q["t"] == "ajustes": aj = dict(cabeza=q["cabeza"], boca=q["boca"])
                elif q["t"] == "activar":
                    if tarea: srv.responder(tarea["ws"], {"t": "error", "id": tarea["p"]["id"], "codigo": "reemplazado"})
                    tarea = dict(ws=ws, p=q, g=R.obtener(q["hash"], q["nombre"], q.pop("img", None)), t=time.perf_counter(), pasos=0)
                prox_e = 0
            # ---- preparar un retrato, de a un paso por cuadro ----
            if tarea:
                q = tarea["p"]
                try: next(tarea["g"]); tarea["pasos"] += 1
                except StopIteration as fin:
                    ms = (time.perf_counter() - tarea["t"]) * 1000; preps.append((q["nombre"], tarea["pasos"], round(ms)))
                    if fin.value is None: srv.responder(tarea["ws"], {"t": "error", "id": q["id"], "codigo": "sin_cara"})
                    else:
                        if act is None: M.olvidar()
                        act = dict(P=fin.value, ref=q["ref"], nombre=q["nombre"]); aj = dict(cabeza=q["cabeza"], boca=q["boca"])
                        if prim: M.calibrar(); prim = False
                        srv.responder(tarea["ws"], {"t": "activado", "id": q["id"], "ms": round(ms), "giros": act["P"].sumar})
                    tarea = None; prox_e = 0
                except Exception as e:
                    print("ERROR al preparar", q["nombre"], repr(e)); srv.responder(tarea["ws"], {"t": "error", "id": q["id"], "codigo": "interno"}); tarea = None; prox_e = 0
            # ---- video ----
            ahora = time.perf_counter()
            if vcam is None and not a.sin_virtual and ahora > prox_v:
                try: vcam = CamaraVirtual(W, H) if hay_obs() else None; mal_v = "" if vcam else "sin_obs"
                except SalidaOcupada: mal_v = "salida"
                prox_v = ahora + 5; prox_e = 0
            f, tf, k = fuente.nuevo(visto)
            if k != visto:
                visto = k; n += 1; t0 = time.perf_counter()
                if act:
                    P = act["P"]
                    if n % 30 == 0 and not M.hay_cara(f): M.olvidar()
                    try: mov = M.seguir(f)
                    except (cv2.error, ValueError, IndexError): mov = None; M.olvidar()
                    sin_cara = mov is None
                    vista = P.vista if sin_cara else M.pegar(P, M.animar(P, mov, aj["cabeza"], aj["boca"]))
                    ult = P.fondo.copy(); x = (W - LADO) // 2; ult[:, x:x + LADO] = vista
                else:
                    h, w = f.shape[:2]; e = min(W / w, H / h); g = f if e == 1 else cv2.resize(f, (round(w * e), round(h * e)), interpolation=cv2.INTER_AREA if e < 1 else cv2.INTER_LINEAR)
                    ult = negro.copy(); y, x = (H - g.shape[0]) // 2, (W - g.shape[1]) // 2; ult[y:y + g.shape[0], x:x + g.shape[1]] = cv2.cvtColor(g, cv2.COLOR_BGR2RGB)
                if vcam: vcam.enviar(ult)
                fin = time.perf_counter(); fps = .9 * fps + .1 / max(fin - ant, 1e-6)
                if a.numeros and n > 15:
                    q = nums[act["nombre"] if act else ("preparando" if tarea else "camara")]; q[0].append(fin - ant); q[1].append(fin - t0); q[2].append(fin - tf)
                ant = fin
            elif not fuente.ok:
                fps = 0.
                if vcam: vcam.enviar(negro)
            if ahora > prox_e: srv.publicar(estado()); prox_e = ahora + (.5 if act and M.calibrando else 2)
            # ---- ventana ----
            if V:
                pide = srv.pedido()
                if pide != mostrado: mostrado, desde = pide, ahora
                if eligiendo and not pide: c = V.elegir(t, lista, cfg["resolucion"], bool(cfg["camara"]))
                else:
                    av = []
                    if not fuente.ok: av.append(t["cam_" + fuente.motivo].format(cfg["camara"]) if fuente.motivo else t["abriendo"])
                    if mal_v: av.append(t[mal_v])
                    est = t["normal"] if not act else act["nombre"] + "   " + (t["sin_cara"] if sin_cara else t["calibrando"] if M.calibrando else "")
                    c = V.video(t, ult if fuente.ok else None, est + ("   " + t["preparando"] if tarea else "") + f"   {fps:.0f} FPS", bool(srv.clientes), av, pide)
                if c in ("Q", "ESC") or V.cerrada(): break
                if c == "L": cfg["idioma"] = "en" if t is TX["es"] else "es"; t = TX[cfg["idioma"]]; guardar()
                elif pide:      # se responde solo lo que se ve, y nunca por una tecla apretada antes de que apareciera
                    if c == "P" and ahora - desde > .8: srv.aprobar(pide)
                    if c == "N" and ahora - desde > .8: srv.rechazar(pide)
                elif eligiendo:
                    if c == "A": lista = [x for x in camaras() if not es_virtual(x)]
                    elif c == "E": cfg["resolucion"] = RES[(RES.index(cfg["resolucion"]) + 1) % len(RES)] if cfg["resolucion"] in RES else RES[0]
                    elif c == "C" and cfg["camara"]: eligiendo = False; fuente = abrir(); visto = 0
                    elif c.isdigit() and 0 < int(c) <= len(lista):
                        i = int(c) - 1; cfg["camara"], cfg["camara_n"] = lista[i], lista[:i].count(lista[i]); guardar(); eligiendo = False; fuente = abrir(); visto = 0; M.olvidar(); M.calibrar()
                elif c == "R": M.calibrar(); M.olvidar()
                elif c == "0": normal(); prox_e = 0
                elif c == "C" and not a.video: fuente.cerrar(); eligiendo = True; ult = None; lista = [x for x in camaras() if not es_virtual(x)]
            if a.segundos and time.perf_counter() - ini > a.segundos: break
    except KeyboardInterrupt: pass
    finally:
        fuente.cerrar(); srv.cerrar()
        if vcam: vcam.cerrar()
        cv2.destroyAllWindows()
        if a.numeros:
            e = lambda x: [round(float(np.median(x)) * 1000, 1), round(float(np.percentile(x, 95)) * 1000, 1)]
            json.dump(dict(preparaciones=preps, video={k: dict(cuadros=len(q[0]), fps=round(1 / float(np.mean(q[0])), 1), proceso_ms=e(q[1]), retraso_ms=e(q[2])) for k, q in nums.items() if len(q[0]) > 5}), open(a.numeros, "w", encoding="utf8"), indent=1, ensure_ascii=False)
        print("Camara y placa liberadas.")
try: main()
except Exception as e:
    import traceback; traceback.print_exc()
    aviso(f"El avatar no pudo abrirse:\n{e}\n\nSi cambiaste de placa de video, abrí de nuevo el instalador y elegí Reparar. El detalle está en datos\\registro.txt.", f"The avatar could not start:\n{e}\n\nIf you changed your graphics card, run the installer again and choose Repair. Details are in datos\\registro.txt."); sys.exit(1)
