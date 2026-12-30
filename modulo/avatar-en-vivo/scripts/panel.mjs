import { ID, alternar, cliente, conectar, elegirImagen, intensidad, refDe, candidatas } from "./main.mjs";
import { Cliente } from "./cliente.mjs";
const { ApplicationV2, HandlebarsApplicationMixin } = foundry.applications.api;
const T = k => game.i18n.localize(`AVATARVIVO.${k}`);

/** Conexión con el servicio y controles del personaje (clic derecho en el botón del token, o desde los ajustes). */
export class PanelAvatar extends HandlebarsApplicationMixin(ApplicationV2) {
  static DEFAULT_OPTIONS = {
    id: "avatar-vivo-panel", classes: ["avatar-vivo-panel", "standard-form"], position: { width: 420 },
    window: { title: "AVATARVIVO.Panel.Titulo", icon: "fa-solid fa-masks-theater" },
    actions: {
      vincular: PanelAvatar.#vincular, reintentar: () => conectar(true), calibrar: () => cliente.conectado && cliente.calibrar(),
      normal: () => cliente.conectado && cliente.normal(), usar() { return alternar(this.doc); }, imagen() { return elegirImagen(this.doc); }, original: PanelAvatar.#original
    }
  };
  static PARTS = { cuerpo: { template: `modules/avatar-en-vivo/templates/panel.hbs` } };
  static #abierto = null;
  #vinculando = false; #fallo = ""; #cierre = false; #cerrado = false; #reloj = null; #firma = "";

  constructor(opciones = {}) { const { doc, vigilar, ...o } = opciones; super(o); this.doc = doc ?? null; if (vigilar) this.#vigilar(); }

  /** Abre el panel sin pasar por un token: espera al servicio y avanza solo al paso de vincular. */
  static async abrirVigilando(doc) {
    if (PanelAvatar.#abierto?.rendered) await PanelAvatar.#abierto.close({ animate: false });
    return new PanelAvatar({ doc, vigilar: true }).render({ force: true });
  }

  /** Sin clave el cliente no se conecta solo, así que acá se mira si el servicio ya está abierto. */
  async #vigilar() {
    while (!this.#cierre) {
      if (["permiso", "clave"].includes(cliente.situacion) && !this.#vinculando) {
        const cerrado = !(await Cliente.responde(game.settings.get(ID, "puerto"))), permiso = cerrado ? await Cliente.permiso() : "";
        if (this.#cierre) return;
        const fallo = !cerrado ? "" : { denied: "Situacion.bloqueado", prompt: "Situacion.sin-respuesta" }[permiso] ?? "Situacion.sin-servicio";
        if (!this.#vinculando && (cerrado !== this.#cerrado || (cerrado && fallo !== this.#fallo))) { this.#cerrado = cerrado; this.#fallo = fallo; if (this.rendered) this.render(); }
        if (permiso === "prompt") return;
      }
      await new Promise(ok => setTimeout(ok, 2000));
    }
  }

  static refrescar(entero = false) { const p = PanelAvatar.#abierto; if (p?.rendered) p.#actualizar(entero); }

  async _prepareContext() {
    const e = cliente.estado, d = this.doc, conectado = cliente.conectado, activo = e?.modo === "avatar";
    // Sin token: los controles van al personaje que está en el aire.
    const v = d ? intensidad(d) : { cabeza: e?.cabeza ?? 0.6, boca: e?.boca ?? 1 };
    return {
      habilitado: game.settings.get(ID, "activo"), conectado, activo, esteActivo: !!d && activo && e.ref === refDe(d),
      situacion: T(this.#fallo && !conectado ? this.#fallo : `Situacion.${cliente.situacion}`), vincular: (["permiso", "clave"].includes(cliente.situacion) && !this.#cerrado) || this.#vinculando, vinculando: this.#vinculando,
      nombre: d?.name ?? e?.nombre ?? "", token: !!d, conActor: !!d?.actor, imagen: d && candidatas(d)[0], elegida: !!d?.actor?.getFlag(ID, "imagen"),
      controles: !!d?.actor || activo, cabeza: v.cabeza, boca: v.boca, linea: this.#linea()
    };
  }

  #linea() {
    const e = cliente.estado;
    if (!cliente.conectado || !e) return "";
    if (!e.camara) return T(e.motivo === "elegir" ? "Estado.elegirCamara" : "Estado.sinCamara");
    if (!e.virtual) return T("Estado.sinVirtual");
    if (e.modo !== "avatar") return T("Estado.normal");
    return `${e.nombre} · ${e.fps} FPS${e.sin_cara ? ` · ${T("Estado.sinCara")}` : e.calibrando ? ` · ${T("Estado.calibrando")}` : ""}`;
  }

  #actualizar(entero) {
    const e = cliente.estado, f = [cliente.situacion, e?.modo, e?.ref, this.#vinculando].join("|");
    if (entero || f !== this.#firma) { this.#firma = f; return void this.render(); }
    const l = this.element.querySelector(".estado-linea"); if (l) l.textContent = this.#linea();
  }

  _onRender(contexto, opciones) {
    super._onRender(contexto, opciones); PanelAvatar.#abierto = this;
    for (const r of this.element.querySelectorAll("range-picker")) {
      r.addEventListener("input", () => this.#mover(false)); r.addEventListener("change", () => this.#mover(true));
    }
  }
  _onClose(o) { super._onClose(o); this.#cierre = true; if (PanelAvatar.#abierto === this) PanelAvatar.#abierto = null; }

  #mover(guardar) {
    const leer = n => Number(this.element.querySelector(`range-picker[name=${n}]`).value), v = { cabeza: leer("cabeza"), boca: leer("boca") }, e = cliente.estado;
    if (cliente.conectado && e?.modo === "avatar" && (!this.doc || e.ref === refDe(this.doc))) cliente.ajustes(v.cabeza, v.boca);
    if (!guardar || !this.doc?.actor) return;
    clearTimeout(this.#reloj); const actor = this.doc.actor;
    this.#reloj = setTimeout(() => actor.setFlag(ID, "intensidad", v), 400);
  }

  static async #vincular() {
    if (this.#vinculando) return;
    this.#vinculando = true; this.#fallo = ""; this.render();
    try {
      const clave = await Cliente.emparejar(game.settings.get(ID, "puerto"), () => ui.notifications.info(T("Aviso.aprobar")));
      this.#vinculando = false; ui.notifications.info(T("Aviso.vinculado"));
      if (clave === game.settings.get(ID, "clave")) await conectar(true); else await game.settings.set(ID, "clave", clave);
    } catch (e) { this.#vinculando = false; this.#fallo = ["demora", "rechazado"].includes(e.codigo) ? "Error.sinAprobar" : e.codigo === "sin-servicio" ? "Error.vincularCerrado" : `Situacion.${e.codigo}`; ui.notifications.warn(T(this.#fallo)); }
    this.render();
  }

  static async #original() { await this.doc.actor.unsetFlag(ID, "imagen"); this.render(); }
}
