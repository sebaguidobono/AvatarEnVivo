/** Conexión con el servicio local. No depende de Foundry, así se puede probar suelto. */
const PROTOCOLO = 1;

export class ErrorAvatar extends Error {
  constructor(codigo) { super(codigo); this.codigo = codigo; }
}

export class Cliente extends EventTarget {
  #ws = null; #clave = ""; #puerto = 0; #activo = false; #reloj = null; #espera = 1000; #n = 0; #pendientes = new Map();
  /** apagado | conectando | conectado | sin-servicio | sin-respuesta | clave | permiso | bloqueado | version */
  situacion = "apagado";
  estado = null;

  get conectado() { return this.situacion === "conectado"; }

  /** Permiso de Chrome para hablar con esta PC: granted | prompt | denied | desconocido (otros navegadores). */
  static async permiso() {
    // Si Foundry mismo se abrió desde esta PC no hace falta permiso, diga lo que diga la consulta.
    if (/^(localhost|127(\.\d+){3}|\[::1\])$/.test(location.hostname)) return "granted";
    for (const name of ["loopback-network", "local-network-access"]) {
      try { return (await navigator.permissions.query({ name })).state; } catch { /* este navegador no lo conoce */ }
    }
    return "desconocido";
  }

  iniciar({ puerto, clave }) {
    this.detener(); this.#puerto = puerto; this.#clave = clave; this.#activo = true; this.#espera = 1000; this.#abrir();
  }

  detener() {
    this.#activo = false; clearTimeout(this.#reloj); this.#soltar(); this.estado = null; this.#poner("apagado");
  }

  /** Reintenta ya mismo. */
  reintentar() {
    if (!this.#activo || this.conectado) return;
    clearTimeout(this.#reloj); this.#espera = 1000; this.#soltar(); this.#abrir();
  }

  #soltar() {
    const ws = this.#ws; this.#ws = null; ws?.close();
    for (const p of this.#pendientes.values()) p.mal(new ErrorAvatar("desconectado"));
    this.#pendientes.clear();
  }

  #poner(s) {
    if (s === this.situacion) return;
    this.situacion = s; this.dispatchEvent(new Event("cambio"));
  }

  #abrir() {
    if (!this.#clave) return this.#poner("permiso");
    if (this.situacion === "apagado") this.#poner("conectando");
    const ws = this.#ws = new WebSocket(`ws://127.0.0.1:${this.#puerto}`);
    ws.onopen = () => ws.send(JSON.stringify({ t: "hola", protocolo: PROTOCOLO, clave: this.#clave }));
    ws.onmessage = e => { if (ws === this.#ws) this.#recibir(JSON.parse(e.data)); };
    ws.onclose = async e => {
      if (ws !== this.#ws) return;
      this.#soltar(); this.estado = null;
      if (e.code === 4401) return this.#poner("clave");
      if (e.code === 4402) return this.#poner("version");
      const permiso = await Cliente.permiso();
      if (!this.#activo || this.#ws) return;
      // Cerró el cartel de Chrome sin responder: no insistir solo, espera otro clic.
      if (permiso === "prompt") { this.#activo = false; return this.#poner("sin-respuesta"); }
      this.#poner(permiso === "denied" ? "bloqueado" : "sin-servicio");
      clearTimeout(this.#reloj);
      this.#reloj = setTimeout(() => this.#abrir(), this.#espera);
      this.#espera = Math.min(this.#espera * 1.6, 10000);
    };
  }

  #recibir(m) {
    if (m.t === "hola") { this.#espera = 1000; return this.#poner("conectado"); }
    if (m.t === "estado") { this.estado = m; return this.dispatchEvent(new Event("cambio")); }
    const p = this.#pendientes.get(m.id);
    if (!p) return;
    if (m.t === "falta") { this.#ws.send(p.bytes); return; }
    this.#pendientes.delete(m.id);
    if (m.t === "activado") p.bien(m); else p.mal(new ErrorAvatar(m.codigo));
  }

  #enviar(m) {
    if (!this.conectado) throw new ErrorAvatar("desconectado");
    this.#ws.send(JSON.stringify(m));
  }

  /** Envía la huella de la imagen; los bytes solo viajan si el servicio no la conoce. */
  async activar(bytes, { ref, nombre, cabeza, boca }) {
    const h = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    const hash = Array.from(h, b => b.toString(16).padStart(2, "0")).join("");
    const id = String(++this.#n);
    return new Promise((bien, mal) => {
      try { this.#enviar({ t: "activar", id, hash, ref, nombre, cabeza, boca }); } catch (e) { return mal(e); }
      const fin = setTimeout(() => { if (this.#pendientes.delete(id)) mal(new ErrorAvatar("demora")); }, 30000);
      this.#pendientes.set(id, { bytes, bien: v => { clearTimeout(fin); bien(v); }, mal: e => { clearTimeout(fin); mal(e); } });
    });
  }
  /** Deja de preparar la imagen pedida; el video sigue como estaba. */
  cancelar() { this.#enviar({ t: "cancelar" }); }
  normal() { this.#enviar({ t: "normal" }); }
  calibrar() { this.#enviar({ t: "calibrar" }); }
  ajustes(cabeza, boca) { this.#enviar({ t: "ajustes", cabeza, boca }); }

  /** ¿Hay un servicio abierto en ese puerto? No necesita la clave. */
  static responde(puerto) {
    return new Promise(ok => {
      const ws = new WebSocket(`ws://127.0.0.1:${puerto}`);
      ws.onopen = () => { ok(true); ws.close(); };
      ws.onerror = () => ok(false);
    });
  }

  /** Pide la clave; el DM la aprueba con la tecla P en la ventana del servicio. */
  static emparejar(puerto, alEsperar) {
    return new Promise((bien, mal) => {
      const ws = new WebSocket(`ws://127.0.0.1:${puerto}`); let hecho = false;
      ws.onopen = () => ws.send(JSON.stringify({ t: "emparejar" }));
      ws.onmessage = e => {
        const m = JSON.parse(e.data);
        if (m.t === "esperando") alEsperar?.();
        if (m.t === "clave") { hecho = true; bien(m.clave); ws.close(); }
      };
      ws.onclose = async e => { if (!hecho) mal(new ErrorAvatar(e.code === 4400 ? "demora" : e.code === 4403 ? "rechazado" : { denied: "bloqueado", prompt: "sin-respuesta" }[await Cliente.permiso()] ?? "sin-servicio")); };
    });
  }
}
