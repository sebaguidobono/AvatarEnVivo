"""Fallas simuladas con Instalador-prueba.exe y un servidor local. No usa internet.
uso: probar_fallas.py EXE_PRUEBA CARPETA_CON_COMPONENTES CARPETA_ONNX CARPETA_DE_TRABAJO"""
import http.server, os, shutil, subprocess, sys, threading, time
exe, comp, onnx, tr = [os.path.abspath(x) for x in sys.argv[1:5]]; os.makedirs(tr, exist_ok=True); modo = {"m": "ok"}; pedidos = []; R = []
def ok(n, c, x=""): R.append(bool(c)); print("OK " if c else "MAL", n, "|", x, flush=True)
class S(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(s, *a): pass
    def do_GET(s):
        n = os.path.basename(s.path); f = next((os.path.join(d, n) for d in (comp, onnx) if os.path.exists(os.path.join(d, n))), None); t = os.path.getsize(f); g = s.headers.get("Range"); i = int(g[6:-1]) if g else 0; pedidos.append((n, i)); m = modo["m"]
        if m == "sin_rango": i = 0
        s.send_response(206 if i else 200); s.send_header("Content-Length", str(t - i)); s.send_header("Connection", "close"); s.end_headers(); lim = i + 9_000_000 if m in ("corta", "sin_rango") else t; k = i
        with open(f, "rb") as h:
            h.seek(i)
            while k < min(t, lim):
                b = h.read(min(1 << 18, min(t, lim) - k)); k += len(b)
                if m == "alterado" and "numpy" in n and k > 5_000_000: b = b[:-1] + bytes([b[-1] ^ 1])
                try: s.wfile.write(b)
                except OSError: return
        s.close_connection = True
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), S); threading.Thread(target=srv.serve_forever, daemon=True).start(); URL = f"http://127.0.0.1:{srv.server_port}"
def correr(dest, *args, matar=0, **env):
    p = subprocess.Popen([exe, "/silencioso", "/es", "/acepto-licencias", "/sin-accesos", "/carpeta", dest, *args], env={**os.environ, "AVATAR_SERVIDOR": URL, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if matar: time.sleep(matar); p.kill()
    s = p.communicate(timeout=900)[0].decode("utf8", "replace"); return p.returncode, s
D = lambda n: os.path.join(tr, n)
for n, e, t in (("sin placa NVIDIA", dict(AVATAR_PLACA="ninguna"), "No encuentro una placa"), ("GTX 1060", dict(AVATAR_PLACA="NVIDIA GeForce GTX 1060 6GB|12080|61|6144"), "demasiado vieja"), ("2 GB de video", dict(AVATAR_PLACA="NVIDIA GeForce MX450|12080|75|2048"), "[FALTA] Memoria"),
                ("driver viejo", dict(AVATAR_PLACA="NVIDIA GeForce RTX 3060|11070|86|12288"), "537"), ("poco disco", dict(AVATAR_ESPACIO="3"), "[FALTA] Espacio"), ("sin Visual C++", dict(AVATAR_SIN="vc"), "Falta Visual C++"), ("Windows N", dict(AVATAR_SIN="mf"), "paquete de medios")):
    antes = len(pedidos); c, s = correr(D("req"), **e); ok("requisito: " + n, c == 2 and t in s and len(pedidos) == antes and not os.path.exists(D("req")), f"codigo {c}, sin descargar nada")
c, s = correr(D("req"), "/solo-requisitos", AVATAR_RAM="7"); ok("poca RAM avisa pero deja seguir", c == 0 and "[aviso] Memoria RAM: 7 GB" in s, c)
c, s = correr(D("req"), "/solo-requisitos", AVATAR_SIN="obs"); ok("sin OBS avisa pero deja seguir", c == 0 and "[aviso] Falta OBS" in s, c)
p = subprocess.run([exe, "/silencioso", "/es", "/carpeta", D("req")], capture_output=True); ok("sin aceptar licencias no instala", p.returncode == 1 and not os.path.exists(D("req")), p.stdout.decode("utf8").strip())
c, s = correr(D("x" * 90)); ok("ruta demasiado larga", c == 1 and "muy larga" in s and not os.path.exists(D("x" * 90)))
t = time.time(); c, s = correr(D("sin internet"), AVATAR_SERVIDOR="http://127.0.0.1:9"); ok("sin internet: lo dice y no se cuelga", c == 1 and "Revisá internet" in s, f"{time.time() - t:.0f} s")
modo["m"] = "alterado"; c, s = correr(D("alterado")); ok("archivo alterado: se rechaza", c == 1 and "no coincide" in s and not os.path.exists(os.path.join(D("alterado"), "python")), s.strip().split("\n")[-1])
os.makedirs(D("ajena"), exist_ok=True); open(os.path.join(D("ajena"), "mis notas.txt"), "w").write("hola"); modo["m"] = "ok"
c, s = correr(D("ajena"), matar=4); ok("carpeta con cosas ajenas: usa una subcarpeta", os.path.exists(os.path.join(D("ajena"), "AvatarEnVivo", "instalacion.txt")) and sorted(os.listdir(D("ajena"))) == ["AvatarEnVivo", "mis notas.txt"])
pedidos.clear(); modo["m"] = "corta"; t = time.time(); c, s = correr(D("ajena")); n = sum(1 for _, i in pedidos if i); ok("matado a mitad y con cortes cada 9 MB: sigue desde donde quedo y termina", c == 0 and n > 10, f"codigo {c}, {n} reanudaciones, {time.time() - t:.0f} s"); print(s[-500:] if c else "")
print("carpeta:", os.path.join(D("ajena"), "AvatarEnVivo")); print(f"RESULTADO {sum(R)}/{len(R)}")
