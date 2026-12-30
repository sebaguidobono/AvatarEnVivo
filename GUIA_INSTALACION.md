# Avatar en vivo: guía de instalación

Tu cámara, con la cara de tus personajes, mientras dirigís en Foundry VTT. El avatar copia tus gestos, tus ojos y tu boca.

Son dos partes:

- **El programa Avatar en vivo**, que se instala en la PC del DM y transforma el video.
- **El módulo de Foundry**, que agrega los botones para elegir el personaje.

Los jugadores no instalan nada: te ven con el personaje en el video de siempre.

## Qué necesitás

| | |
|---|---|
| Windows | 10 u 11 de 64 bits |
| Placa de video | NVIDIA GTX 16 o cualquier RTX, con 4 GB de memoria o más. Las GTX 10 y anteriores no sirven |
| Driver de NVIDIA | 537 o más nuevo |
| Memoria RAM | 16 GB sugeridos. Con menos, el instalador avisa pero deja seguir |
| Espacio en disco | 6 GB para instalar; después quedan ocupados unos 1,3 GB |
| Internet | Descarga unos 2,3 GB, una sola vez |
| Webcam | La que uses siempre |
| OBS Studio | Gratis, desde [obsproject.com](https://obsproject.com/download). Se usa solo su cámara virtual |
| Foundry VTT | Versión 14 |
| Navegador | Chrome o Edge en la PC del DM |

**Lo probado de verdad:** una RTX 3060 de 12 GB con Windows 11 y Foundry 14.371. Ahí el avatar va a unos 12 cuadros por segundo. Es la única placa medida. Una menos potente puede ir más lento y verse entrecortada. No sirve con placas AMD o Intel, ni en Mac o Linux.

## 1. Instalar OBS Studio

Bajalo de [obsproject.com](https://obsproject.com/download) e instalalo. No hace falta configurarlo ni dejarlo abierto. Si ya lo tenés, seguí con el paso 2.

## 2. Instalar el programa

1. Bajá **AvatarEnVivo-Instalador.exe** de la [página de versiones](https://github.com/sebaguidobono/AvatarEnVivo/releases/latest) y abrilo.
2. Windows puede mostrar un cartel azul que dice "Windows protegió su PC". Aparece porque el programa no tiene una firma digital paga. Si lo bajaste de esa página, tocá **Más información** y después **Ejecutar de todas formas**. Si te llegó por otro lado, no lo abras.
3. El instalador revisa tu PC. Si algo queda en rojo, tiene al lado un enlace a la página oficial para resolverlo. Después tocá **Revisar de nuevo**.
4. Leé y aceptá las licencias de NVIDIA, y tocá **Instalar**.

En la PC de prueba tardó unos 9 minutos: 4 de descarga y 5 preparando el avatar para la placa. Con internet más lento, la descarga tarda más. Durante la preparación la placa trabaja a pleno, así que cerrá los juegos.

Si se corta internet o cancelás, abrí de nuevo el instalador y elegí la misma carpeta: sigue desde donde quedó.

Conviene dejar la carpeta sugerida: ahí solo puede escribir tu usuario de Windows. En una carpeta compartida, otra persona que use la PC podría cambiar los archivos del programa.

No hace falta ser administrador, y no cambia nada fuera de su carpeta, salvo los accesos directos y su línea en la lista de programas de Windows.

## 3. Instalar el módulo en Foundry

El módulo va en el **servidor** de Foundry, que puede ser otra PC.

**Con la dirección del módulo:** en el menú de Foundry entrá a **Módulos → Instalar módulo** (*Add-on Modules → Install Module*), pegá la dirección en **URL del manifiesto** (*Manifest URL*) y tocá **Instalar** (*Install*). La dirección es:

```
https://github.com/sebaguidobono/AvatarEnVivo/releases/latest/download/module.json
```

Funciona solo si el proyecto es público y tiene una versión publicada. Si da error, instalalo a mano.

**A mano:**

1. En la carpeta de datos de Foundry, abrí `Data/modules`.
2. Creá una carpeta que se llame exactamente `avatar-en-vivo`.
3. Bajá **avatar-en-vivo.zip** de la [página de versiones](https://github.com/sebaguidobono/AvatarEnVivo/releases/latest) y descomprimilo ahí adentro. El archivo `module.json` tiene que quedar directamente en esa carpeta.
4. Reiniciá Foundry.

Después entrá a tu mundo como DM, abrí **Administrar módulos** (*Manage Modules*) y activá **Avatar en vivo**.

## 4. Abrirlo y vincularlo

Esto se hace una sola vez.

1. Abrí **Avatar en vivo** desde el escritorio o el menú Inicio.
2. Apretá el número de tu cámara. Con **E** cambiás la resolución; 1280x720 alcanza.
3. En Foundry, en **Configurar ajustes** (*Configure Settings*) **→ Avatar en vivo**, activá **Usar el avatar en este navegador** y guardá.
4. Tocá el botón de las máscaras en el menú de la izquierda. Si el navegador pregunta si el sitio puede acceder a dispositivos o aplicaciones de esta PC, elegí **Permitir**.
5. Tocá **Vincular con el servicio**.
6. La ventana del programa muestra la dirección que pide permiso. **Fijate que sea la de tu Foundry** y apretá **P**. Si no la reconocés, apretá **N**.

## 5. Elegir la cámara en LiveKit

En los ajustes de audio y video de Foundry, elegí **OBS Virtual Camera** como cámara. Vale para LiveKit AVClient y para el video propio de Foundry.

Desde ahora, abrí primero **Avatar en vivo** y después Foundry. Si el programa está cerrado, esa cámara no muestra tu video.

## Uso

- **Convertirte en un personaje:** clic en su token y después en el botón de las máscaras. La primera vez tarda unos 3 segundos; después, menos de uno.
- **Volver a tu cámara:** el mismo botón, o el de la izquierda.
- **Prender y apagar el último personaje** sin buscar su token: botón de las máscaras del menú de la izquierda.
- **Elegir otra imagen o regular los gestos:** clic derecho en el botón del token.

En la ventana del programa: **R** recalibra (mirá de frente, con la boca cerrada), **0** vuelve a la cámara normal, **C** cambia de cámara, **L** cambia el idioma y **Q** cierra.

**Qué imágenes andan mejor:** retratos de frente, con los dos ojos y la boca a la vista. No reconoce animales, máscaras, armaduras cerradas ni algunas caras muy monstruosas. En ese caso avisa y deja el video como estaba.

## Problemas comunes

| Qué pasa | Qué hacer |
|---|---|
| "No encuentro la cámara" | Conectala, o apretá **C** y elegí otra |
| "La cámara no entrega imagen" | Otro programa la está usando. Suele ser Foundry: elegí ahí **OBS Virtual Camera** |
| "La cámara virtual de OBS está en uso" | En OBS, tocá **Detener cámara virtual** |
| "Falta la cámara virtual de OBS" | Instalá OBS Studio y volvé a abrir el programa |
| "El avatar ya está abierto" | Buscá su ventana en la barra de tareas |
| Foundry dice que el programa no está abierto | Abrí Avatar en vivo en la **misma PC** donde usás el navegador |
| El navegador tiene bloqueado el acceso | Tocá el ícono a la izquierda de la dirección y permití el acceso a aplicaciones del dispositivo |
| "No encontré una cara en sus imágenes" | Clic derecho en el botón del token → **Elegir otra imagen** |
| La cara queda torcida o con la boca rara | Mirá de frente, con la boca cerrada, y apretá **R** |
| Se ve lento | Cerrá juegos y programas que usen la placa |
| Cambiaste de placa de video | Abrí de nuevo el instalador y elegí **Reparar o actualizar** |

Si no abre, el detalle queda en `datos\registro.txt`, dentro de la carpeta del programa. Si falla la instalación, en `registro-instalacion.txt`.

## Desinstalar

En Windows, **Configuración → Aplicaciones → Avatar en vivo → Desinstalar**. Borra el programa y todos sus datos. No toca OBS ni el módulo, que se quita desde el menú de Foundry.

## Privacidad

- El video se procesa **en tu PC**. El programa no lo graba ni lo manda a internet; a los jugadores les llega por LiveKit, como cualquier cámara.
- Internet se usa solo al instalar.
- El programa guarda en su carpeta la cámara elegida, las direcciones de Foundry que aprobaste y una copia de los retratos usados.
- Solo pueden usarlo los sitios que aprobaste con **P**, y solo desde tu misma PC.

## Uso responsable

Está pensado para personajes de ficción. No lo uses para hacerte pasar por una persona real, ni con fotos de alguien que no te dio permiso. Contales a tus jugadores que es un avatar.

## Licencias

- LivePortrait y FasterLivePortrait, que mueven la cara: MIT.
- MediaPipe, que encuentra la cara: Apache 2.0.
- TensorRT y CUDA: licencias propias de NVIDIA. No vienen en el instalador; se bajan de NVIDIA después de que las aceptás.
- OBS Studio es un programa aparte y no viene incluido.

Los textos completos están en la carpeta `licencias` del programa.
