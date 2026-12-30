import { Cliente, ErrorAvatar } from "./cliente.mjs";
import { PanelAvatar } from "./panel.mjs";
import { actualizarControl, alternarUltimo, anotarUltimo, recordarUso } from "./ultimo.mjs";

export const ID = "avatar-en-vivo";
export const cliente = new Cliente();
const T = (k, d) => d ? game.i18n.format(`AVATARVIVO.${k}`, d) : game.i18n.localize(`AVATARVIVO.${k}`);
const opcion = k => game.settings.get(ID, k);
let cargando = "";        // ref del token cuya imagen se está preparando
let turno = 0;            // el último clic gana

export const habilitado = () => game.user.isGM && opcion("activo");
/** Los tokens vinculados comparten personaje; los sueltos se distinguen uno a uno. */
export const refDe = doc => doc.actorLink && doc.actorId ? `Actor.${doc.actorId}` : doc.uuid;

/* ---------------------------------------- ajustes ---------------------------------------- */

Hooks.once("init", () => {
  const reg = (k, d) => game.settings.register(ID, k, { scope: "client", name: `AVATARVIVO.Ajuste.${k}.Nombre`, hint: `AVATARVIVO.Ajuste.${k}.Ayuda`, ...d });
  reg("activo", { config: true, type: Boolean, default: false, onChange: () => { conectar(true); ui.controls?.render({ reset: true }); } });
  reg("puerto", { config: true, type: new foundry.data.fields.NumberField({ required: true, nullable: false, integer: true, min: 1024, max: 65535, initial: 47800 }), onChange: () => conectar() });
  reg("clave", { config: false, type: String, default: "", onChange: () => conectar() });
  reg("ultimo", { config: false, type: Object, default: {} });
  game.settings.registerMenu(ID, "panel", {
    name: "AVATARVIVO.Panel.Titulo", label: "AVATARVIVO.Panel.Abrir", hint: "AVATARVIVO.Panel.Ayuda",
    icon: "fa-solid fa-masks-theater", type: PanelAvatar, restricted: true
  });
});

Hooks.once("ready", () => {
  if (!game.user.isGM) return;
  let antes = cliente.situacion;
  cliente.addEventListener("cambio", () => {
    anotarUltimo();
    pintar();
    const s = cliente.situacion;
    if (antes === "conectado" && s === "sin-servicio") ui.notifications.warn(T("Aviso.corte"));
    if (s === "clave" && antes !== s) ui.notifications.error(T("Error.clave"));
    antes = s;
  });
  game.modules.get(ID).api = { cliente, alternar, alternarUltimo, elegirImagen, abrirPanel: () => new PanelAvatar().render({ force: true }) };
  conectar();
});

/**
 * Conecta si está habilitado. Al cargar la página no dispara el cartel de permiso de Chrome:
 * si todavía no se dio, espera a que el DM haga clic en algo del módulo.
 */
export async function conectar(porClic = false) {
  if (!habilitado()) return cliente.detener();
  if (!porClic && (await Cliente.permiso()) === "prompt") return cliente.detener();
  cliente.iniciar({ puerto: opcion("puerto"), clave: opcion("clave") });
}

/* ---------------------------------------- botón del token ---------------------------------------- */

Hooks.on("renderTokenHUD", (hud, element) => {
  if (!habilitado()) return;
  const col = element.querySelector(".col.right");
  const doc = hud.document;
  if (!col || !doc || col.querySelector(".avatar-vivo")) return;
  const b = document.createElement("button");
  b.type = "button";
  b.className = "control-icon avatar-vivo";
  b.dataset.ref = refDe(doc);
  b.dataset.tooltip = "";
  b.innerHTML = '<i class="fa-solid fa-masks-theater" inert></i>';
  b.addEventListener("click", ev => { ev.preventDefault(); ev.stopPropagation(); alternar(doc); });
  b.addEventListener("contextmenu", ev => { ev.preventDefault(); ev.stopPropagation(); new PanelAvatar({ doc }).render({ force: true }); });
  col.append(b);
  pintar();
});

function pintar() {
  for (const b of document.querySelectorAll("#token-hud .avatar-vivo")) {
    const e = cliente.estado, ref = b.dataset.ref;
    const carga = cargando === ref || e?.preparando === ref, activo = e?.modo === "avatar" && e.ref === ref;
    b.classList.toggle("active", activo);
    b.classList.toggle("cargando", carga);
    b.classList.toggle("sin-servicio", !cliente.conectado);
    b.setAttribute("aria-pressed", String(activo));
    b.setAttribute("aria-label", T(carga ? "Boton.cargando" : !cliente.conectado ? `Situacion.${cliente.situacion}` : activo ? "Boton.volver" : "Boton.usar"));
    b.querySelector("i").className = carga ? "fa-solid fa-spinner fa-spin" : "fa-solid fa-masks-theater";
  }
  actualizarControl();
  PanelAvatar.refrescar();
}

/** Se está preparando alguna imagen, y cuál. */
export const enCarga = () => cargando || cliente.estado?.preparando || "";

export function cancelar() { turno++; cargando = ""; if (cliente.conectado) cliente.cancelar(); pintar(); }

/** Intenta dejar la conexión lista. Devuelve la situación final. */
export async function asegurarConexion() {
  if (!cliente.conectado && !["permiso", "clave"].includes(cliente.situacion)) {
    if (["apagado", "sin-respuesta"].includes(cliente.situacion)) await conectar(true); else cliente.reintentar();
    await esperarConexion();
  }
  return cliente.situacion;
}

export async function alternar(doc) {
  const ref = refDe(doc);
  if (["permiso", "clave"].includes(await asegurarConexion())) return void new PanelAvatar({ doc }).render({ force: true });
  if (!cliente.conectado) return void ui.notifications.warn(T(`Situacion.${cliente.situacion}`));
  const e = cliente.estado;
  if (cargando === ref) return cancelar();
  if (e?.modo === "avatar" && e.ref === ref && !cargando) { cliente.normal(); return; }
  return usar(doc);
}

/** Espera el resultado del intento. Mientras Chrome muestra su cartel sigue en "conectando", por eso ahí da más tiempo. */
function esperarConexion() {
  return new Promise(ok => {
    const fin = () => { clearTimeout(t); cliente.removeEventListener("cambio", ver); ok(); };
    const ver = () => { if (cliente.situacion !== "conectando") fin(); };
    const t = setTimeout(fin, cliente.situacion === "conectando" ? 20000 : 4000);
    cliente.addEventListener("cambio", ver);
    if (cliente.conectado || ["permiso", "clave"].includes(cliente.situacion)) fin();
  });
}

/* ---------------------------------------- imágenes ---------------------------------------- */

/** Imagen elegida a mano, retrato del actor e imagen del token, en ese orden. */
export function candidatas(doc) {
  const a = doc.actor;
  return [...new Set([a?.getFlag(ID, "imagen"), a?.img, doc.texture?.src].filter(s => s && !/\.(webm|mp4|m4v|ogv|svg)(\?|$)/i.test(s)))];
}

/** Trae la imagen y la pasa a WebP sin perder tamaño útil. Las de otros sitios pueden negarse a compartirla. */
async function bajar(src) {
  const url = /^(https?:|data:|blob:)/i.test(src) ? src : foundry.utils.getRoute(src);
  let r;
  try { r = await fetch(url, { signal: AbortSignal.timeout(15000) }); } catch { throw new ErrorAvatar("descarga"); }
  if (!r.ok) throw new ErrorAvatar("descarga");
  const blob = await r.blob();
  if (/^image\/(png|jpeg|webp)$/.test(blob.type) && blob.size < 12e6) return blob.arrayBuffer();
  let bmp;
  try { bmp = await createImageBitmap(blob); } catch { throw new ErrorAvatar("imagen_formato"); }
  const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  const c = new OffscreenCanvas(Math.max(1, Math.round(bmp.width * k)), Math.max(1, Math.round(bmp.height * k)));
  c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
  bmp.close();
  return (await c.convertToBlob({ type: "image/png" })).arrayBuffer();
}

export const intensidad = doc => ({ cabeza: 0.6, boca: 1, ...doc?.actor?.getFlag(ID, "intensidad") });

/** previo: imágenes e intensidad guardadas, para un token que ya no existe. */
export async function usar(doc, previo = null) {
  const ref = refDe(doc), nombre = doc.name || doc.actor?.name || "?", mio = ++turno, fuentes = previo?.fuentes ?? candidatas(doc), valores = previo?.intensidad ?? intensidad(doc);
  cargando = ref; pintar();
  let ultimo = "sin_imagen", descarga = false;
  try {
    for (const src of fuentes) {
      try {
        const bytes = await bajar(src);
        if (mio !== turno) return;
        await cliente.activar(bytes, { ref, nombre, ...valores });
        recordarUso(doc, fuentes, valores);
        if (mio !== turno) return;
        if (src !== fuentes[0]) ui.notifications.info(T("Aviso.otraImagen", { nombre }));
        return;
      } catch (e) {
        if (mio !== turno) return;
        ultimo = e.codigo ?? "interno";
        if (!e.codigo) console.error(`${ID} |`, e);
        if (ultimo === "descarga") descarga = true;
        if (["desconectado", "reemplazado", "demora"].includes(ultimo)) break;
      }
    }
    if (ultimo === "reemplazado") return;
    if (ultimo === "sin_cara" && descarga) ultimo = "sin_cara_descarga";
    const clave = `AVATARVIVO.Error.${ultimo}`;
    ui.notifications.warn(game.i18n.format(game.i18n.has(clave) ? clave : "AVATARVIVO.Error.interno", { nombre }));
  } finally { if (mio === turno) { cargando = ""; pintar(); } }
}

/** Elegir otra imagen para este personaje; queda guardada en el actor. */
export function elegirImagen(doc) {
  if (!doc.actor) return;
  return new foundry.applications.apps.FilePicker.implementation({
    type: "image", current: doc.actor.getFlag(ID, "imagen") ?? doc.actor.img,
    callback: async ruta => { await doc.actor.setFlag(ID, "imagen", ruta); PanelAvatar.refrescar(true); if (cliente.conectado) usar(doc); }
  }).browse();
}
