"""Arma dist/avatar-en-vivo.zip y dist/module.json. Los dos se suben a la version de GitHub, junto con el instalador."""
import json, os, zipfile
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); M = os.path.join(B, "modulo", "avatar-en-vivo"); D = os.path.join(B, "dist"); os.makedirs(D, exist_ok=True)
t = open(os.path.join(M, "module.json"), encoding="utf8").read(); m = json.loads(t); assert m["download"] == f"{m['url']}/releases/download/v{m['version']}/avatar-en-vivo.zip", "la version y la direccion de descarga no coinciden"
open(os.path.join(D, "module.json"), "w", encoding="utf8", newline="\n").write(t); f = os.path.join(D, "avatar-en-vivo.zip")
L = [(os.path.join(r, x), os.path.relpath(os.path.join(r, x), M).replace(os.sep, "/")) for r, _, fs in os.walk(M) for x in fs] + [(os.path.join(B, "LICENSE"), "LICENSE")]
with zipfile.ZipFile(f, "w") as z:
    for c, n in sorted(L, key=lambda x: x[1]):
        i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; i.external_attr = 0o644 << 16; z.writestr(i, open(c, "rb").read())
print(os.path.basename(f), os.path.getsize(f) >> 10, "KB", m["version"])
