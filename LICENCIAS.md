# Licencias de Avatar en vivo

Lectura hecha el 30/12/2026 sobre los textos oficiales. No es una opinión legal.

## Lo que usa

| Componente | Para qué | Licencia | ¿Viene en el instalador? | Origen |
|---|---|---|---|---|
| Código de este proyecto | Programa, instalador y módulo | MIT, © 2026 Seba Guidobono | Sí | Este proyecto |
| LivePortrait | Base de la animación | MIT, © 2024 Kuaishou | Partes adaptadas del código | github.com/KwaiVGI/LivePortrait |
| FasterLivePortrait | Versión rápida y modelos ONNX | MIT, © 2025 warmshao | Partes adaptadas del código; los modelos se bajan | github.com/warmshao/FasterLivePortrait y huggingface.co/warmshao/FasterLivePortrait (ficha: `license: mit`) |
| MediaPipe 0.10.21 | Encontrar la cara | Apache 2.0 | No, se baja | pypi.org |
| TensorRT 10.13.3.9 | Usar la placa | Propia de NVIDIA | No, se baja después de aceptar la licencia | pypi.nvidia.com y pypi.org |
| CUDA Runtime 12.9.79 | Usar la placa | Propia de NVIDIA | No, se baja después de aceptar la licencia | pypi.nvidia.com |
| Python 3.12.10 | Base del programa | PSF | No, se baja | python.org |
| numpy, protobuf, websockets | Apoyo | BSD | No, se bajan | pypi.org |
| OpenCV, absl, flatbuffers, onnx | Apoyo | Apache 2.0 | No, se bajan | pypi.org |
| attrs, Pillow 13 | Apoyo | MIT, MIT-CMU | No, se bajan | pypi.org |
| OBS Studio | Cámara virtual | GPL 2 | No. Es un programa aparte, solo se enlaza | obsproject.com |

Cada descarga tiene versión fija y se compara con su huella SHA-256. La lista está en `instalador/componentes.txt`.

## Lo que quedó afuera, y por qué

| Componente | Motivo |
|---|---|
| Modelos de InsightFace | "for non-commercial research purposes only". Lo reemplaza MediaPipe |
| X-Pose y modelos de animales | No hacen falta |
| JoyVASA (animar con audio) | No hace falta |
| pyvirtualcam | GPL 2. Se reemplazó por código propio |
| ffmpeg (compilación completa) | GPL. No hace falta |
| PyTorch, ONNX Runtime, cuDNN | No hacen falta |

## Puntos a tener en cuenta

- **NVIDIA:** el suplemento de TensorRT (12.1) solo permite distribuir "the libnvinfer and libnvinfer_plugin libraries", y como parte de otro programa. La librería que prepara los modelos no está en esa lista. Por eso cada persona baja TensorRT de NVIDIA y acepta la licencia.
- **Modelos de LivePortrait:** el LÉEME de FasterLivePortrait aclara que los modelos "are subject to their respective licenses". Los dos repositorios de modelos declaran MIT, pero ninguno detalla con qué datos se entrenaron.
- **OpenCV** trae adentro una copia de FFmpeg con licencia LGPL 2.1. Se baja sin modificar.
- **Imágenes:** ni el instalador ni el módulo incluyen retratos o material de libros.
