"""Desinstala en silencio y comprueba que no quede nada. uso: probar_desinstalar.py CARPETA_INSTALADA VIDEO"""
import glob, os, shutil, subprocess, sys, tempfile, time, winreg
raiz, video = sys.argv[1:3]; K = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\AvatarEnVivo"; LNK = os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs\Avatar en vivo.lnk"); R = []
def ok(n, c, x=""): R.append(bool(c)); print("OK " if c else "MAL", n, x, flush=True)
def reg():
    try: return winreg.QueryValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, K), "InstallLocation")[0]
    except FileNotFoundError: return None
des = [os.path.join(raiz, "Desinstalar.exe"), "/desinstalar", "/silencioso"]; tmp = lambda: glob.glob(os.path.join(tempfile.gettempdir(), "AvatarEnVivo-*.exe"))
print("antes:", os.path.exists(raiz), reg() == raiz, os.path.exists(LNK)); reg_mio = reg() == raiz; menu = "menu=si" in open(os.path.join(raiz, "instalacion.txt"), encoding="utf8").read()
p = subprocess.Popen([os.path.join(raiz, "python", "python.exe"), os.path.join(raiz, "servicio", "servicio.py"), "--video", video, "--sin-ventana", "--sin-virtual", "--segundos", "8"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(4)
ok("con el programa abierto no desinstala", subprocess.run(des).returncode == 1 and os.path.exists(os.path.join(raiz, "modelos", "dibujo.trt"))); ok("el servicio cierra solo", p.wait(20) == 0); ok("guardo sus datos en su carpeta", os.path.exists(os.path.join(raiz, "datos", "config.json")))
mio = os.path.join(raiz, "archivo mio.txt"); open(mio, "w").write("x"); afuera = tempfile.mkdtemp(prefix="afuera "); intacto = os.path.join(afuera, "no me borres.txt"); open(intacto, "w").write("x")
for e in (os.path.join(raiz, "datos", "enlace"), os.path.join(raiz, "descargas")): subprocess.run(["cmd", "/c", "mklink", "/J", e, afuera], capture_output=True, check=True)      # enlaces que salen de la carpeta
ok("desinstala", subprocess.run(des).returncode == 0)
t = time.time()
while (os.path.exists(os.path.join(raiz, "instalacion.txt")) or tmp()) and time.time() - t < 60: time.sleep(.5)
ok("no sigue enlaces hacia afuera", os.path.exists(intacto)); shutil.rmtree(afuera); ok("no borra lo que no es suyo", os.listdir(raiz) == ["archivo mio.txt"], f"{os.listdir(raiz)} en {time.time() - t:.0f} s"); os.remove(mio); os.rmdir(raiz)
ok("sin entrada en la lista de programas", not reg_mio or reg() is None); ok("sin acceso en el menu", not menu or not os.path.exists(LNK)); ok("sin restos en la carpeta temporal", not tmp() and not os.path.exists(os.path.join(tempfile.gettempdir(), "AvatarEnVivo-desinstalar.txt"))); print(f"RESULTADO {sum(R)}/{len(R)}")
