# Avatar en vivo

Tu cámara, con la cara de tus personajes, mientras dirigís en **Foundry VTT**. Elegís un token, apretás un botón y los jugadores ven a ese personaje copiando tus gestos, tus ojos y tu boca. Todo se procesa en tu PC, gratis y sin suscripciones.

*[English below](#live-avatar)*

> **Versión de prueba.** Hasta ahora se probó en una sola PC. Si algo falla, contalo en [Issues](https://github.com/sebaguidobono/AvatarEnVivo/issues), sin pegar claves ni direcciones privadas.

## Descargar e instalar

De la [página de versiones](https://github.com/sebaguidobono/AvatarEnVivo/releases/latest):

- **AvatarEnVivo-Instalador.exe**: el programa, para la PC del DM.
- **avatar-en-vivo.zip**: el módulo de Foundry.

Después seguí la **[guía de instalación](GUIA_INSTALACION.md)**. Los jugadores no instalan nada.

## Requisitos mínimos

| | |
|---|---|
| Placa de video | NVIDIA GTX 16 o cualquier RTX, con 4 GB. Las GTX 10 y anteriores no sirven, ni las AMD o Intel |
| Driver de NVIDIA | 537 o más nuevo |
| Windows | 10 u 11 de 64 bits |
| Memoria RAM | 16 GB sugeridos |
| Disco | 6 GB libres para instalar; después ocupa unos 1,3 GB |
| Además | Webcam, [OBS Studio](https://obsproject.com/download) y Foundry VTT 14 |

La única placa medida es una **RTX 3060**, que da unos 12 cuadros por segundo. Una menos potente puede verse entrecortada.

## Privacidad y seguridad

- El video no se graba ni sale a internet desde el programa. Los jugadores lo reciben por el video de Foundry, como cualquier cámara.
- El programa solo escucha dentro de tu PC, y cada Foundry se aprueba a mano una vez.
- No manda estadísticas de uso.
- El instalador baja unos 2,3 GB de los sitios oficiales y comprueba cada archivo.
- No tiene firma digital, así que Windows puede mostrar un aviso. En cada versión, `SHA256SUMS.txt` permite comprobar que el archivo es el original.
- **Riesgo conocido:** TensorRT 10.13 tiene avisos de seguridad que se corrigieron en la versión 11 y afectan a quien abre modelos de IA maliciosos. Este programa solo abre los suyos, comprobados al bajarlos. No reemplaces los archivos de su carpeta `modelos`.

Está pensado para personajes de ficción. No lo uses para hacerte pasar por una persona real.

## Para desarrollar

    python instalador/armar.py               instalador (Python con Pillow; usa el compilador de C# de Windows)
    python instalador/empaquetar_modulo.py   módulo

Quedan en `dist/`. En `pruebas/`, cada archivo explica cómo usarlo.

## Licencia

[MIT](LICENSE). Usa LivePortrait, FasterLivePortrait, MediaPipe y TensorRT; el detalle está en [LICENCIAS.md](LICENCIAS.md).

---

# Live Avatar

Your webcam, wearing your characters' faces, while you run **Foundry VTT**. Pick a token, press a button, and players see that character following your expressions, eyes and mouth. Everything runs on your own PC.

> **Test release.** So far it has been tested on one PC only.

**Install:** get both files from the [releases page](https://github.com/sebaguidobono/AvatarEnVivo/releases/latest). Run the installer on the GM's PC, then unzip the module into `Data/modules/avatar-en-vivo` on your Foundry server, or install it with this manifest URL:

    https://github.com/sebaguidobono/AvatarEnVivo/releases/latest/download/module.json

Open Live Avatar, choose your camera, enable the module's setting in your browser and pair it from the masks button. Check that the address shown is your own Foundry, then press P. In Foundry's audio/video settings, choose **OBS Virtual Camera**.

**Minimum requirements:** NVIDIA GTX 16 or any RTX with 4 GB (GTX 10 and older, AMD and Intel cards don't work), driver 537 or newer, 64-bit Windows 10/11, 16 GB RAM suggested, 6 GB of free disk space, OBS Studio, Foundry VTT 14. The only card measured is an RTX 3060, at about 12 frames per second; weaker cards may look choppy.

**Privacy:** video is processed locally and never recorded. The program only listens inside your PC, and each Foundry site must be approved by hand. Meant for fictional characters: don't impersonate real people.
