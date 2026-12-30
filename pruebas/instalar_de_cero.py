"""Instala en silencio con un PATH minimo y mide tiempo, disco y memoria de video. uso: instalar_de_cero.py EXE CARPETA [VAR=valor ...]"""
import os, subprocess, sys, time, threading
exe, dest = os.path.abspath(sys.argv[1]), sys.argv[2]; e = {k: os.environ[k] for k in ("SystemRoot", "SystemDrive", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "HOMEDRIVE", "HOMEPATH", "ProgramData", "windir", "ProgramFiles", "USERNAME", "COMSPEC", "PATHEXT") if k in os.environ}
e["PATH"] = r"C:\Windows\System32;C:\Windows"; e.update(x.split("=", 1) for x in sys.argv[3:]); fin = False; pico = [0, 0]
def peso(d):
    t = 0
    for r, _, f in os.walk(d):
        for x in f:
            try: t += os.path.getsize(os.path.join(r, x))
            except OSError: pass
    return t
vram = lambda: int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout)
def medir():
    while not fin: pico[0] = max(pico[0], peso(dest)); pico[1] = max(pico[1], vram()); time.sleep(1)
b = vram(); h = threading.Thread(target=medir, daemon=True); h.start(); t = time.time()
p = subprocess.Popen([exe, "/silencioso", "/es", "/acepto-licencias", "/carpeta", dest], env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
for l in p.stdout: print(f"{time.time() - t:6.0f}s {l.decode('utf8', 'replace').rstrip()}", flush=True)
r = p.wait(); fin = True; h.join(); print(f"codigo {r} | {time.time() - t:.0f} s | pico de disco {pico[0] / 1e9:.2f} GB | queda {peso(dest) / 1e9:.2f} GB | video {b} -> pico {pico[1]} MB")
