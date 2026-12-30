"""Reemplaza las dos operaciones GridSample3D del modelo de dibujo (que piden un complemento atado a TensorRT 8/9)
por operaciones comunes de ONNX con el mismo resultado: muestreo trilineal, ceros afuera, align_corners=0."""
import numpy as np, onnx
from onnx import helper as H, numpy_helper as N, TensorProto as T

FORMAS = {"/dense_motion_network/GridSample": (22, 4), "/GridSample": (1, 32)}   # lote y canales; el volumen siempre es 16x64x64

def adaptar(entrada, salida):
    m = onnx.load(entrada); g = m.graph; nodos = []; k = 0
    def cte(nombre, v): g.initializer.append(N.from_array(np.asarray(v), nombre)); return nombre
    for n in g.node:
        if n.op_type != "GridSample3D": nodos.append(n); continue
        B, C = FORMAS[n.name]; D, A, W = 16, 64, 64; vox = D * A * W; p = f"gs{k}_"; k += 1; x, rej = n.input
        def op(tipo, ent, **a):
            s = f"{p}{len(nodos)}"; nodos.append(H.make_node(tipo, ent, [s], name=s, **a)); return s
        f32 = lambda v, t=p: cte(f"{t}c{len(g.initializer)}", np.asarray(v, np.float32))
        i64 = lambda v: cte(f"{p}c{len(g.initializer)}", np.asarray(v, np.int64))
        tam = np.array([W, A, D], np.float32)
        r = op("Reshape", [rej, i64([B, vox, 3])])
        pos = op("Sub", [op("Mul", [op("Add", [r, f32(1)]), f32(tam / 2)]), f32(.5)])     # coordenada en celdas (x, y, z)
        base = op("Floor", [pos]); frac = op("Sub", [pos, base]); inv = op("Sub", [f32(1), frac])
        plano = op("Reshape", [x, i64([B, C, vox])]); suma = None
        ejes = lambda t: [op("Slice", [t, i64([e]), i64([e + 1]), i64([2])]) for e in range(3)]
        F1, F0 = ejes(frac), ejes(inv)
        for z in (0, 1):
            for y in (0, 1):
                for xx in (0, 1):
                    c = op("Add", [base, f32([xx, y, z])]); lim = op("Clip", [c, f32(0), f32(1e4)])
                    lim = op("Min", [lim, f32(tam - 1)])
                    dentro = op("Cast", [op("Equal", [c, lim])], to=T.FLOAT)
                    peso = op("Mul", [op("Mul", [F1[0] if xx else F0[0], F1[1] if y else F0[1]]), F1[2] if z else F0[2]])
                    peso = op("Mul", [peso, op("ReduceMin", [dentro], axes=[2], keepdims=1)])           # B, vox, 1
                    # indice por ejes separados y en enteros: en fp16 un indice de 65535 perderia precision
                    e = [op("Cast", [q], to=T.INT32) for q in ejes(lim)]
                    esc = lambda v: cte(f"{p}c{len(g.initializer)}", np.asarray(v, np.int32))
                    ind = op("Add", [op("Add", [op("Mul", [e[2], esc(A * W)]), op("Mul", [e[1], esc(W)])]), e[0]])
                    ind = op("Expand", [op("Reshape", [ind, i64([B, 1, vox])]), i64([B, C, vox])])
                    v = op("Mul", [op("GatherElements", [plano, ind], axis=2), op("Reshape", [peso, i64([B, 1, vox])])])
                    suma = v if suma is None else op("Add", [suma, v])
        nodos.append(H.make_node("Reshape", [suma, i64([B, C, D, A, W])], list(n.output), name=p + "fin"))
    assert k == 2, "el modelo no es el esperado"
    del g.node[:]; g.node.extend(nodos); onnx.save(m, salida)
if __name__ == "__main__":
    import sys; adaptar(sys.argv[1], sys.argv[2])
