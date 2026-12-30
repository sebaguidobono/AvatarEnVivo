"""Camaras de Windows (DirectShow) y salida a la camara virtual de OBS, sin librerias externas."""
import ctypes, time, uuid
from ctypes import wintypes as W
import cv2, numpy as np

# ---------- lista de camaras: listar no las enciende ----------
_ole = ctypes.OleDLL("ole32"); _aut = ctypes.OleDLL("oleaut32")
class _GUID(ctypes.Structure):
    _fields_ = [("d", ctypes.c_byte * 16)]
    def __init__(s, t): super().__init__((ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(t).bytes_le))
class _VARIANT(ctypes.Structure): _fields_ = [("vt", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("p", ctypes.c_void_p), ("q", ctypes.c_void_p)]
def _met(o, i, *t): return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *t)(ctypes.cast(ctypes.cast(o, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[i])
def _soltar(o): ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(ctypes.cast(ctypes.cast(o, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[2])(o)

def camaras():
    """Nombres en el mismo orden en que las numera OpenCV con DirectShow."""
    ini = ctypes.windll.ole32.CoInitializeEx(None, 0); r = []; dev = ctypes.c_void_p(); enum = ctypes.c_void_p()
    try:
        _ole.CoCreateInstance(ctypes.byref(_GUID("62BE5D10-60EB-11d0-BD3B-00A0C911CE86")), None, 1, ctypes.byref(_GUID("29840822-5B84-11D0-BD3B-00A0C911CE86")), ctypes.byref(dev))
        if _met(dev, 3, ctypes.c_void_p, ctypes.c_void_p, W.DWORD)(dev, ctypes.byref(_GUID("860BB310-5D01-11d0-BD3B-00A0C911CE86")), ctypes.byref(enum), 0) == 0 and enum:
            m = ctypes.c_void_p()
            while _met(enum, 3, W.ULONG, ctypes.c_void_p, ctypes.c_void_p)(enum, 1, ctypes.byref(m), None) == 0:
                b = ctypes.c_void_p(); nombre = "?"
                if _met(m, 9, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(m, None, None, ctypes.byref(_GUID("55272A00-42CB-11CE-8135-00AA004BB851")), ctypes.byref(b)) == 0:
                    v = _VARIANT()
                    if _met(b, 3, W.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p)(b, "FriendlyName", ctypes.byref(v), None) == 0 and v.vt == 8: nombre = ctypes.wstring_at(v.p)
                    _aut.VariantClear(ctypes.byref(v)); _soltar(b)
                r.append(nombre); _soltar(m)
            _soltar(enum)
        _soltar(dev)
    except OSError: pass
    finally:
        if ini >= 0: ctypes.windll.ole32.CoUninitialize()
    return r

es_virtual = lambda n: "virtual" in n.lower()
def hay_obs(): return any(n == "OBS Virtual Camera" for n in camaras())

# ---------- camara virtual de OBS ----------
class SalidaOcupada(Exception): pass
_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.CreateFileMappingW.restype = W.HANDLE; _k.CreateFileMappingW.argtypes = [W.HANDLE, ctypes.c_void_p, W.DWORD, W.DWORD, W.DWORD, W.LPCWSTR]
_k.OpenFileMappingW.restype = W.HANDLE; _k.OpenFileMappingW.argtypes = [W.DWORD, W.BOOL, W.LPCWSTR]
_k.MapViewOfFile.restype = ctypes.c_void_p; _k.MapViewOfFile.argtypes = [W.HANDLE, W.DWORD, W.DWORD, W.DWORD, ctypes.c_size_t]
_k.UnmapViewOfFile.argtypes = [ctypes.c_void_p]; _k.CloseHandle.argtypes = [W.HANDLE]

class CamaraVirtual:
    """Escribe los cuadros en la memoria compartida que lee la camara virtual instalada con OBS (3 cuadros NV12 rotativos)."""
    NOMBRE = "OBSVirtualCamVideo"; ZOCALO = 32
    def __init__(s, w, h, fps=30):
        s.w, s.h = w, h; s.n = w * h * 3 // 2; alin = lambda v: (v + 31) & ~31
        otro = _k.OpenFileMappingW(4, False, s.NOMBRE)
        if otro: _k.CloseHandle(otro); raise SalidaOcupada()
        pos = [alin(80)]
        for _ in range(3): pos.append(alin(pos[-1] + s.n + s.ZOCALO))
        s.map = _k.CreateFileMappingW(W.HANDLE(-1), None, 4, 0, pos[3], s.NOMBRE); err = ctypes.get_last_error()
        if s.map and err == 183: _k.CloseHandle(s.map); s.map = None
        if not s.map: raise SalidaOcupada()
        s.p = _k.MapViewOfFile(s.map, 0xF001F, 0, 0, 0); s.b = np.ctypeslib.as_array((ctypes.c_ubyte * pos[3]).from_address(s.p)); s.u = s.b[:80].view(np.uint32)
        s.u[:2] = 0; s.u[3:6] = pos[:3]; s.u[6] = 0; s.u[7:9] = w, h; s.b[40:48].view(np.uint64)[0] = 10_000_000 // fps; s.u[2] = 1; s.i = 0
        s.pos = pos
    def enviar(s, rgb):
        y = cv2.cvtColor(rgb, cv2.COLOR_RGB2YUV_I420).reshape(-1); t = s.w * s.h; s.i += 1; p = s.pos[s.i % 3]
        s.u[0] = s.i; s.b[p:p + 8].view(np.uint64)[0] = time.perf_counter_ns(); d = s.b[p + s.ZOCALO:p + s.ZOCALO + s.n]
        d[:t] = y[:t]; d[t::2] = y[t:t + t // 4]; d[t + 1::2] = y[t + t // 4:]
        s.u[1] = s.i; s.u[2] = 2
    def cerrar(s):
        if s.map: s.u[2] = 3; del s.u, s.b; _k.UnmapViewOfFile(s.p); _k.CloseHandle(s.map); s.map = None
