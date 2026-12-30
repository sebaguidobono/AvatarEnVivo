"""Arma dist/AvatarEnVivo-Instalador.exe con el compilador que ya trae Windows. Con "prueba" agrega el ejecutable que permite simular fallas."""
import glob, os, subprocess, sys
from PIL import Image, ImageDraw
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); I = os.path.join(B, "instalador"); D = os.path.join(B, "dist"); os.makedirs(D, exist_ok=True)
def icono(f):
    im = Image.new("RGBA", (512, 512)); d = ImageDraw.Draw(im); d.rounded_rectangle((8, 8, 504, 504), 110, fill=(58, 28, 78)); d.pieslice((96, 20, 416, 440), 0, 180, fill=(245, 236, 220)); d.rectangle((96, 130, 416, 232), fill=(245, 236, 220))
    for x in (178, 334): d.pieslice((x - 44, 190, x + 44, 270), 180, 360, fill=(58, 28, 78))
    d.chord((176, 250, 336, 390), 15, 165, fill=(190, 50, 60)); im.save(f, sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
ico = os.path.join(I, "avatar.ico"); icono(ico)
R = [(os.path.join(I, "componentes.txt"), "componentes.txt"), (ico, "avatar.ico")] + [(f, "servicio/" + os.path.basename(f)) for f in sorted(glob.glob(os.path.join(B, "servicio", "*.py")))] + [(f, "licencias/" + os.path.basename(f)) for f in sorted(glob.glob(os.path.join(B, "licencias", "*.txt")))]
def armar(salida, *extra):
    subprocess.run([r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe", "/nologo", "/target:winexe", "/platform:x64", "/optimize", "/codepage:65001", "/win32icon:" + ico, "/win32manifest:" + os.path.join(I, "manifiesto.xml"), "/r:System.IO.Compression.dll", "/r:System.IO.Compression.FileSystem.dll", "/r:Microsoft.CSharp.dll", "/r:System.Core.dll", "/out:" + salida, *extra, *[f"/resource:{f},{n}" for f, n in R], *glob.glob(os.path.join(I, "*.cs"))], check=True); print(os.path.basename(salida), os.path.getsize(salida) >> 10, "KB")
armar(os.path.join(D, "AvatarEnVivo-Instalador.exe"))
if "prueba" in sys.argv: os.makedirs(os.path.join(B, "investigacion"), exist_ok=True); armar(os.path.join(B, "investigacion", "Instalador-prueba.exe"), "/define:PRUEBA")
