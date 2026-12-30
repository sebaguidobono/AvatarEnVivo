using System; using System.Collections.Generic; using System.Diagnostics; using System.Drawing; using System.IO; using System.Linq; using System.Net; using System.Reflection; using System.Threading; using System.Windows.Forms;
[assembly: AssemblyTitle("Avatar en vivo - instalador")] [assembly: AssemblyProduct("Avatar en vivo")] [assembly: AssemblyVersion("1.2.0.0")] [assembly: AssemblyFileVersion("1.2.0.0")]

class Ventana : Form {
    readonly Color ROJO = Color.FromArgb(190, 40, 40), VERDE = Color.FromArgb(30, 125, 60), NARANJA = Color.FromArgb(170, 100, 0); readonly float e;
    Label titulo, bajada, pc, lcarp, explica, estado; TableLayoutPanel req; TextBox carpeta; Button elegir, instalar, cancelar, revisar; CheckBox acepto, escritorio; LinkLabel lic, idioma; ProgressBar barra; Instalacion trabajo; bool listo, medias;
    int P(int v) { return (int)(v * e); }
    T1 Pon<T1>(T1 c, int x, int y, int w, int h) where T1 : Control { c.SetBounds(P(x), P(y), P(w), P(h)); Controls.Add(c); return c; }
    public Ventana(string c) {
        using (var g = CreateGraphics()) e = g.DpiX / 96f; AutoScaleMode = AutoScaleMode.None; Font = new Font("Segoe UI", 9.5f); FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false; StartPosition = FormStartPosition.CenterScreen; ClientSize = new Size(P(620), P(600)); BackColor = Color.White; Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        titulo = Pon(new Label { Font = new Font("Segoe UI Semibold", 16f) }, 20, 14, 480, 34); idioma = Pon(new LinkLabel { TextAlign = ContentAlignment.TopRight }, 500, 22, 100, 22); bajada = Pon(new Label { ForeColor = Color.DimGray }, 22, 48, 570, 22);
        pc = Pon(new Label { Font = new Font("Segoe UI Semibold", 10.5f) }, 20, 82, 200, 24); revisar = Pon(new Button { FlatStyle = FlatStyle.System }, 460, 78, 140, 28); req = Pon(new TableLayoutPanel { ColumnCount = 3 }, 20, 110, 580, 210);
        req.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, P(24))); req.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100)); req.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, P(140)));
        lcarp = Pon(new Label(), 20, 334, 70, 22); carpeta = Pon(new TextBox { Text = c }, 92, 331, 400, 26); elegir = Pon(new Button { FlatStyle = FlatStyle.System }, 500, 329, 100, 28); explica = Pon(new Label { ForeColor = Color.DimGray }, 20, 368, 580, 58);
        acepto = Pon(new CheckBox(), 22, 430, 440, 24); lic = Pon(new LinkLabel { TextAlign = ContentAlignment.TopRight }, 470, 432, 130, 22); escritorio = Pon(new CheckBox { Checked = true }, 22, 456, 440, 24);
        estado = Pon(new Label(), 20, 488, 580, 42); barra = Pon(new ProgressBar { Maximum = 1000 }, 20, 532, 580, 12); instalar = Pon(new Button { FlatStyle = FlatStyle.System, Font = new Font("Segoe UI Semibold", 10f) }, 390, 556, 210, 34); cancelar = Pon(new Button { FlatStyle = FlatStyle.System }, 280, 556, 100, 34);
        idioma.LinkClicked += (s, a) => { T.En = !T.En; Textos(); Requisitos(); }; revisar.Click += (s, a) => Requisitos(); elegir.Click += (s, a) => { using (var d = new FolderBrowserDialog()) if (d.ShowDialog(this) == DialogResult.OK) { carpeta.Text = d.SelectedPath; Requisitos(); } };
        carpeta.Leave += (s, a) => Requisitos(); acepto.CheckedChanged += (s, a) => Botones(); lic.LinkClicked += (s, a) => Licencias(); instalar.Click += (s, a) => { if (listo) { Abrir(); Close(); } else Instalar(); };
        cancelar.Click += (s, a) => { if (trabajo != null) { trabajo.Cancelar = true; cancelar.Enabled = false; } else Close(); }; FormClosing += (s, a) => { if (trabajo != null) { trabajo.Cancelar = true; a.Cancel = true; cerrar = true; } }; Textos(); Shown += (s, a) => Requisitos();
    }
    bool cerrar, cumple; string raiz;
    void Textos() { Text = titulo.Text = T.F("titulo"); bajada.Text = T.F("bajada"); idioma.Text = T.En ? "Español" : "English"; pc.Text = T.F("pc"); revisar.Text = T.F("revisar"); lcarp.Text = T.F("carpeta"); elegir.Text = T.F("elegir"); explica.Text = T.F("explica"); acepto.Text = T.F("acepto"); lic.Text = T.F("verlic"); escritorio.Text = T.F("escritorio"); Botones(); }
    void Botones() { bool t = trabajo != null, ya = false; try { ya = File.Exists(Path.Combine(carpeta.Text, Instalacion.Marca)); } catch (Exception) { } instalar.Text = T.F(listo ? "abrir" : medias ? "seguir" : ya ? "reparar" : "instalar"); cancelar.Text = T.F(t ? "cancelar" : "cerrar"); instalar.Enabled = listo || (!t && cumple && acepto.Checked); foreach (Control c in new Control[] { carpeta, elegir, acepto, escritorio, revisar, idioma }) c.Enabled = !t && !listo; cancelar.Enabled = true; }
    void Requisitos() {
        if (trabajo != null) return; List<Requisito> l; string mal = ""; try { raiz = Instalacion.Ajustar(carpeta.Text); } catch (Falla f) { raiz = null; mal = f.Message; }
        l = Instalacion.Requisitos(raiz ?? Instalacion.CarpetaInicial); req.SuspendLayout(); req.Controls.Clear(); req.RowStyles.Clear(); req.RowCount = l.Count + 1; int i = 0;
        foreach (var r in l) {
            req.RowStyles.Add(new RowStyle(SizeType.Absolute, P(23))); req.Controls.Add(new Label { Text = r.Ok ? "✓" : r.Obligatorio ? "✕" : "!", ForeColor = r.Ok ? VERDE : r.Obligatorio ? ROJO : NARANJA, Font = new Font("Segoe UI Semibold", 11f), Dock = DockStyle.Fill, Margin = Padding.Empty }, 0, i);
            req.Controls.Add(new Label { Text = r.Texto, ForeColor = r.Ok ? Color.Black : r.Obligatorio ? ROJO : NARANJA, Dock = DockStyle.Fill, Margin = new Padding(0, 1, 0, 0), AutoEllipsis = true }, 1, i);
            if (!r.Ok && r.Enlace != null) { string u = r.Enlace; var k = new LinkLabel { Text = T.F("enlace"), Dock = DockStyle.Fill, TextAlign = ContentAlignment.TopRight }; k.LinkClicked += (s, a) => Process.Start(u); req.Controls.Add(k, 2, i); } i++;
        }
        req.RowStyles.Add(new RowStyle(SizeType.Percent, 100)); req.ResumeLayout(); cumple = raiz != null && l.All(r => r.Ok || !r.Obligatorio); Estado(mal != "" ? mal : cumple ? "" : T.F("s_falta"), !cumple); Botones();
    }
    void Estado(string s, bool mal) { estado.Text = s; estado.ForeColor = mal ? ROJO : Color.Black; }
    void Licencias() {
        using (var f = new Form { Text = T.F("verlic"), ClientSize = new Size(P(760), P(560)), StartPosition = FormStartPosition.CenterParent, Font = Font }) {
            var A = Assembly.GetExecutingAssembly(); var n = A.GetManifestResourceNames().Where(x => x.StartsWith("licencias/")).OrderBy(x => !x.Contains("NVIDIA")).ToList(); var t = new TextBox { Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical, Dock = DockStyle.Fill, BackColor = Color.White }; var c = new ListBox { Dock = DockStyle.Left, Width = P(220) };
            n.ForEach(x => c.Items.Add(x.Substring(10))); c.SelectedIndexChanged += (s, a) => { using (var r = new StreamReader(A.GetManifestResourceStream(n[c.SelectedIndex]))) t.Text = r.ReadToEnd().Replace("\r", "").Replace("\n", "\r\n"); }; f.Controls.Add(t); f.Controls.Add(c); if (n.Count > 0) c.SelectedIndex = 0; f.ShowDialog(this);
        }
    }
    void Instalar() {
        Requisitos(); if (!cumple) return; carpeta.Text = raiz; var t = trabajo = new Instalacion { Raiz = raiz }; bool esc = escritorio.Checked; Botones();
        t.Avance = (p, s) => { if (IsHandleCreated) BeginInvoke((Action)(() => { if (trabajo != t) return; if (p >= 0) barra.Value = Math.Min(1000, (int)(p * 1000)); Estado(s, false); })); };
        new Thread(() => { string m = null; bool can = false; try { t.Instalar(true, esc); } catch (Cancelado) { can = true; m = T.F("s_cancelado"); } catch (Falla f) { m = f.Message; } catch (Exception x) { m = T.F("e_otro", x.Message); }
            BeginInvoke((Action)(() => { trabajo = null; listo = m == null; medias = m != null; if (listo) barra.Value = 1000; Estado(m ?? T.F("s_listo"), m != null && !can); Botones(); if (cerrar) Close(); })); }) { IsBackground = true }.Start();
    }
    void Abrir() { Process.Start(new ProcessStartInfo(Path.Combine(raiz, "python", "pythonw.exe"), "\"" + Path.Combine(raiz, "servicio", "servicio.py") + "\"") { WorkingDirectory = raiz, UseShellExecute = false }); }
}

static class Programa {
    [System.Runtime.InteropServices.DllImport("kernel32.dll"), System.Runtime.InteropServices.DefaultDllImportSearchPaths(System.Runtime.InteropServices.DllImportSearchPath.System32)] static extern bool AttachConsole(int p);
    static string Valor(string[] a, string k) { int i = Array.FindIndex(a, x => x.Equals(k, StringComparison.OrdinalIgnoreCase)); return i >= 0 && i + 1 < a.Length ? a[i + 1] : null; }
    [STAThread] static int Main(string[] a) {
        Func<string, bool> tiene = k => a.Any(x => x.Equals(k, StringComparison.OrdinalIgnoreCase)); bool sil = tiene("/silencioso"); if (tiene("/en")) T.En = true; if (tiene("/es")) T.En = false;
        ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072;      // TLS 1.2
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false); string carpeta = Valor(a, "/carpeta");
        if (tiene("/desinstalar")) return Desinstalar(a, sil);
        if (!sil) { Application.Run(new Ventana(carpeta ?? Previa() ?? Instalacion.CarpetaInicial)); return 0; }
        AttachConsole(-1); var o = new StreamWriter(Console.OpenStandardOutput(), new System.Text.UTF8Encoding(false)) { AutoFlush = true };
        try {
            if (!tiene("/acepto-licencias")) throw new Falla("e_licencia"); string r = Instalacion.Ajustar(carpeta ?? Instalacion.CarpetaInicial); var l = Instalacion.Requisitos(r); foreach (var q in l) o.WriteLine((q.Ok ? "[ok] " : q.Obligatorio ? "[FALTA] " : "[aviso] ") + q.Texto);
            if (l.Any(q => !q.Ok && q.Obligatorio)) return 2; if (tiene("/solo-requisitos")) return 0;
            string ant = ""; var t = new Instalacion { Raiz = r }; var reloj = Stopwatch.StartNew(); long dicho = -9999; t.Avance = (p, s) => { if (s != ant && (reloj.ElapsedMilliseconds - dicho > 3000 || p >= 1)) { ant = s; dicho = reloj.ElapsedMilliseconds; o.WriteLine((p < 0 ? "    " : (p * 100).ToString("0").PadLeft(3) + "%") + "  " + s); } };
            t.Instalar(!tiene("/sin-accesos"), tiene("/escritorio")); return 0;
        } catch (Falla f) { o.WriteLine("ERROR: " + f.Message); return 1; } catch (Exception x) { o.WriteLine("ERROR: " + x); return 1; }
    }
    static string Previa() { try { using (var k = Microsoft.Win32.Registry.CurrentUser.OpenSubKey(Instalacion.ClaveReg)) { var r = k == null ? null : k.GetValue("InstallLocation") as string; return r != null && File.Exists(Path.Combine(r, Instalacion.Marca)) ? r : null; } } catch (Exception) { return null; } }
    // Un programa no puede borrarse a si mismo: se copia a la carpeta temporal y sigue desde ahi.
    static int Desinstalar(string[] a, bool sil) {
        string de = Valor(a, "/de"), yo = Application.ExecutablePath;
        try {
            if (de == null) {
                string r = Path.GetDirectoryName(yo); if (!File.Exists(Path.Combine(r, Instalacion.Marca))) throw new Falla("e_noesta", r); if (Instalacion.EnUso(r)) throw new Falla("e_abierto");
                if (!sil && MessageBox.Show(T.F("d_pregunta", r), T.F("titulo"), MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return 1;
                string tmp = Path.Combine(Path.GetTempPath(), "AvatarEnVivo-" + Guid.NewGuid().ToString("N").Substring(0, 8) + ".exe"); File.Copy(yo, tmp); Process.Start(new ProcessStartInfo(tmp, "/desinstalar /de \"" + r + "\"" + (sil ? " /silencioso" : "") + (T.En ? " /en" : " /es")) { UseShellExecute = false, WorkingDirectory = Path.GetTempPath() }); return 0;
            }
            Thread.Sleep(800); bool todo = Instalacion.Desinstalar(de); if (!sil) MessageBox.Show(T.F(todo ? "d_listo" : "d_queda", de), T.F("titulo"), MessageBoxButtons.OK, MessageBoxIcon.Information); return 0;
        } catch (Exception x) { if (!sil) MessageBox.Show(x is Falla ? x.Message : T.F("e_otro", x.Message), T.F("titulo"), MessageBoxButtons.OK, MessageBoxIcon.Warning); return 1; }
        finally { if (de != null) Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "cmd.exe"), "/c \"\"" + Path.Combine(Environment.SystemDirectory, "ping.exe") + "\" -n 3 127.0.0.1 >nul & del /q \"" + yo + "\"\"") { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Path.GetTempPath() }); }
    }
}
