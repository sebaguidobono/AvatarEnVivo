"""Lo llama el instalador: adapta los modelos y los optimiza para la placa de esta PC. Se puede cortar y seguir: no repite lo hecho.
uso: python.exe preparar.py CARPETA_ONNX CARPETA_MODELOS, o preparar.py --probar CARPETA_MODELOS"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def decir(*x): print("@@", *x, flush=True)
def main(origen, destino):
    import adaptar_modelos, placa, modelos
    os.makedirs(destino, exist_ok=True); o = lambda n: os.path.join(origen, n); d = lambda n: os.path.join(destino, n)
    def dibujo(): adaptar_modelos.adaptar(o("warping_spade-fix.onnx"), o("dibujo.onnx")); placa.convertir(o("dibujo.onnx"), d("dibujo.trt"), True)
    def redes(): modelos.extraer_redes(origen, d("tmp.npz")); os.replace(d("tmp.npz"), d("redes.npz"))
    # nombre, archivo final, peso en segundos medido en una RTX 3060, trabajo
    P = [("redes", "redes.npz", 1, redes), ("rasgos", "appearance_feature_extractor.trt", 14, lambda: placa.convertir(o("appearance_feature_extractor.onnx"), d("appearance_feature_extractor.trt"), True)),
         ("movimiento", "motion_extractor.trt", 28, lambda: placa.convertir(o("motion_extractor.onnx"), d("motion_extractor.trt"), False)),
         ("puntos", "landmark.trt", 80, lambda: placa.convertir(o("landmark.onnx"), d("landmark.trt"), True)), ("dibujo", "dibujo.trt", 165, dibujo)]
    modelos.BuscaCara()      # si esto falla, que se sepa antes de la parte larga
    tot = sum(p[2] for p in P); hecho = 0
    for i, (n, f, s, g) in enumerate(P):
        decir("paso", i + 1, len(P), hecho * 1000 // tot, s * 1000 // tot, s); t = time.time()
        if not os.path.exists(d(f)): g(); decir("listo", n, round(time.time() - t, 1))
        hecho += s
    probar(destino)
def probar(destino):
    decir("probar"); import numpy as np
    from motor import Motor
    M = Motor(destino); M.hay_cara(np.zeros((480, 640, 3), np.uint8)); decir("ok")
if __name__ == "__main__":
    try: probar(sys.argv[2]) if sys.argv[1] == "--probar" else main(*sys.argv[1:3])
    except Exception as e:
        import traceback; traceback.print_exc(); decir("error", type(e).__name__, str(e).replace("\n", " ")[:300]); sys.exit(1)
