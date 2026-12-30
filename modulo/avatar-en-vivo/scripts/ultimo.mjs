import { ID, asegurarConexion, cancelar, cliente, enCarga, habilitado, refDe, usar } from "./main.mjs";
import { PanelAvatar } from "./panel.mjs";
const T = (k, d) => d ? game.i18n.format(`AVATARVIVO.${k}`, d) : game.i18n.localize(`AVATARVIVO.${k}`);
const NOMBRE = "avatarEnVivo";

/** Botón de encendido en los controles de la izquierda: el último personaje, aunque su token no esté en la escena. */

/** Último personaje usado en este navegador y en este mundo, o null. */
function ultimo() {
  const u = game.settings.get(ID, "ultimo");
  return u?.ref && u.mundo === game.world.id ? u : null;
}

export function recordarUso(doc, fuentes, intensidad) {
  return game.settings.set(ID, "ultimo", {
    mundo: game.world.id, ref: refDe(doc), nombre: doc.name || doc.actor?.name || "?", actorId: doc.actorId ?? null, fuentes, intensidad
  });
}

/** Al volver a la cámara guarda la intensidad con la que se estaba usando. */
let antes = null;
export function anotarUltimo() {
  const e = cliente.estado, u = ultimo();
  if (antes?.modo === "avatar" && e?.modo !== "avatar" && u?.ref === antes.ref) {
    const { cabeza, boca } = antes;
    if (cabeza !== u.intensidad?.cabeza || boca !== u.intensidad?.boca) game.settings.set(ID, "ultimo", { ...u, intensidad: { cabeza, boca } });
  }
  antes = e;
}

/**
 * Documento del último personaje: el token si todavía existe (en cualquier escena); si no, su actor.
 * previo lleva la imagen y la intensidad guardadas cuando el token suelto se borró.
 */
function resolver(u) {
  if (!u) return null;
  let token = null;
  if (!u.ref.startsWith("Actor.")) try { token = fromUuidSync(u.ref, { strict: false }); } catch { /* la escena ya no existe */ }
  if (token?.actor) return { doc: token };
  const actor = game.actors.get(u.actorId);
  if (!actor) return null;
  const vinculado = u.ref.startsWith("Actor.");
  return {
    doc: { actor, actorId: actor.id, actorLink: vinculado, uuid: u.ref, name: vinculado ? actor.prototypeToken?.name || actor.name : u.nombre, texture: { src: actor.prototypeToken?.texture?.src } },
    previo: vinculado ? null : { fuentes: u.fuentes, intensidad: u.intensidad }
  };
}

export async function alternarUltimo() {
  const u = ultimo(), r = resolver(u);
  try {
    if (cliente.situacion === "sin-servicio") { cliente.reintentar(); return void await PanelAvatar.abrirVigilando(r?.doc); }
    if (await asegurarConexion() !== "conectado") return void await PanelAvatar.abrirVigilando(r?.doc);
    if (enCarga()) return cancelar();
    if (cliente.estado?.modo === "avatar") return void cliente.normal();
    if (!u) return void ui.notifications.warn(T("Error.ninguno"));
    if (!r) return void ui.notifications.warn(T("Error.actor_borrado", { nombre: u.nombre }));
    await usar(r.doc, r.previo);
  } finally { actualizarControl(); }
}

/* ---------------------------------------- control ---------------------------------------- */

function aspecto() {
  const e = cliente.estado, u = ultimo(), carga = !!enCarga(), activo = e?.modo === "avatar";
  const title = carga ? T("Control.cargando")
    : activo ? T("Control.volver", { nombre: e.nombre }) : u ? T("Control.mostrar", { nombre: u.nombre }) : T("Control.ninguno");
  return { active: activo, title, carga };
}

Hooks.on("getSceneControlButtons", controles => {
  if (!controles.tokens || !habilitado()) return;
  const { active, title } = aspecto();
  controles.tokens.tools[NOMBRE] = {
    name: NOMBRE, order: Object.keys(controles.tokens.tools).length + 1, title, active, icon: "fa-solid fa-masks-theater",
    toggle: true, interaction: true, control: true, onChange: () => alternarUltimo()
  };
});

/** El estado sale siempre del servicio: Foundry marca el botón al hacer clic y acá se corrige. */
export function actualizarControl() {
  const h = ui.controls?.controls?.tokens?.tools?.[NOMBRE];
  if (!h) return;
  const { active, title, carga } = aspecto();
  h.active = active; h.title = title;
  const b = ui.controls.element?.querySelector(`button.tool[data-tool="${NOMBRE}"]`);
  if (!b) return;
  b.setAttribute("aria-pressed", String(active));
  b.setAttribute("aria-label", title);
  b.classList.toggle("avatar-vivo-cargando", carga);
}
