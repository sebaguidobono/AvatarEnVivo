"""TensorRT sin PyTorch: memoria de la placa por el driver (nvcuda.dll) y modelos convertidos."""
import ctypes, os, sys
import numpy as np
_dlls = []
def _librerias():
    sp = next(p for p in sys.path if os.path.isdir(os.path.join(p, "tensorrt_libs")))
    for d in ("tensorrt_libs", os.path.join("nvidia", "cuda_runtime", "bin")):
        d = os.path.join(sp, d)
        if os.path.isdir(d): _dlls.append(os.add_dll_directory(d)); os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
_librerias()
import tensorrt_bindings as trt

class ErrorPlaca(Exception): pass
_cu = ctypes.WinDLL("nvcuda.dll")
def _ok(r, que):
    if r: raise ErrorPlaca(f"{que}: error {r} de CUDA")
class Contexto:
    """Un solo contexto y una cola de trabajo, usados siempre desde el hilo principal."""
    _c = None
    def __new__(cls):
        if cls._c: return cls._c
        s = cls._c = super().__new__(cls); dev = ctypes.c_int(); s.ctx = ctypes.c_void_p(); s.cola = ctypes.c_void_p()
        _ok(_cu.cuInit(0), "iniciar"); _ok(_cu.cuDeviceGet(ctypes.byref(dev), 0), "placa")
        _ok(_cu.cuDevicePrimaryCtxRetain(ctypes.byref(s.ctx), dev), "contexto"); _ok(_cu.cuCtxSetCurrent(s.ctx), "contexto")
        _ok(_cu.cuStreamCreate(ctypes.byref(s.cola), 0), "cola"); s.log = trt.Logger(trt.Logger.ERROR); return s
    def reservar(s, n):
        p = ctypes.c_uint64(); _ok(_cu.cuMemAlloc_v2(ctypes.byref(p), ctypes.c_size_t(n)), "memoria de video"); return p.value
    def subir(s, p, a): _ok(_cu.cuMemcpyHtoD_v2(ctypes.c_uint64(p), a.ctypes.data_as(ctypes.c_void_p), ctypes.c_size_t(a.nbytes)), "subir datos")
    def bajar(s, a, p): _ok(_cu.cuMemcpyDtoH_v2(a.ctypes.data_as(ctypes.c_void_p), ctypes.c_uint64(p), ctypes.c_size_t(a.nbytes)), "bajar datos")
    def esperar(s): _ok(_cu.cuStreamSynchronize(s.cola), "esperar")

class Modelo:
    def __init__(s, ruta):
        s.c = Contexto()
        with open(ruta, "rb") as f, trt.Runtime(s.c.log) as r: s.motor = r.deserialize_cuda_engine(f.read())
        if not s.motor: raise ErrorPlaca("modelo convertido para otra placa o driver: " + os.path.basename(ruta))
        s.ejec = s.motor.create_execution_context(); s.ent, s.sal = [], []
        for i in range(s.motor.num_io_tensors):
            n = s.motor.get_tensor_name(i); a = np.zeros(tuple(s.motor.get_tensor_shape(n)), trt.nptype(s.motor.get_tensor_dtype(n)))
            p = s.c.reservar(a.nbytes); s.ejec.set_tensor_address(n, p); (s.ent if s.motor.get_tensor_mode(n) == trt.TensorIOMode.INPUT else s.sal).append((n, a, p))
    def __call__(s, **datos):
        for n, a, p in s.ent:
            d = np.ascontiguousarray(datos[n], a.dtype)
            if d.shape != a.shape: raise ErrorPlaca(f"{n}: medida {d.shape} en vez de {a.shape}")
            s.c.subir(p, d)
        if not s.ejec.execute_async_v3(s.c.cola.value): raise ErrorPlaca("la placa no pudo ejecutar el modelo")
        s.c.esperar(); r = {}
        for n, a, p in s.sal: b = np.empty_like(a); s.c.bajar(b, p); r[n] = b
        return r

def convertir(onnx, destino, fp16=True):
    """Optimiza un modelo para esta placa. Escribe primero en un archivo temporal, para no dejar uno a medias."""
    c = Contexto(); b = trt.Builder(c.log); red = b.create_network(); lec = trt.OnnxParser(red, c.log)
    if not lec.parse(open(onnx, "rb").read()): raise ErrorPlaca("; ".join(str(lec.get_error(i)) for i in range(lec.num_errors)))
    k = b.create_builder_config()
    if fp16: k.set_flag(trt.BuilderFlag.FP16)
    m = b.build_serialized_network(red, k)
    if m is None: raise ErrorPlaca("no se pudo optimizar " + os.path.basename(onnx))
    with open(destino + ".tmp", "wb") as f: f.write(m)
    os.replace(destino + ".tmp", destino)
