// Trabajo del instalador, sin ventana: requisitos, descargas, preparacion y desinstalacion.
using System; using System.Collections.Generic; using System.Diagnostics; using System.IO; using System.IO.Compression; using System.Linq; using System.Net; using System.Reflection;
using System.Runtime.InteropServices; using System.Security.Cryptography; using System.Text; using System.Threading; using Microsoft.Win32;

class Falla : Exception { public string Clave; public object[] Datos; public Falla(string c, params object[] d) : base(T.F(c, d)) { Clave = c; Datos = d; } }
class Cancelado : Exception { }
class Requisito { public string Texto; public bool Ok, Obligatorio; public string Enlace; }
class Componente { public string Tipo, Archivo, Url, Sha; public long Bytes; }

static class Placa {
    [DllImport("nvcuda.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int cuInit(uint f);
    [DllImport("nvcuda.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int cuDriverGetVersion(out int v);
    [DllImport("nvcuda.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int cuDeviceGet(out int d, int i);
    [DllImport("nvcuda.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int cuDeviceGetName(byte[] n, int l, int d);
    [DllImport("nvcuda.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int cuDeviceTotalMem_v2(out UIntPtr m, int d);
    [DllImport("nvcuda.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern int cuDeviceGetAttribute(out int v, int a, int d);
    public static string Nombre = ""; public static int Cuda, Capacidad; public static long Memoria;
    public static bool Leer() {
#if PRUEBA
        string s = Environment.GetEnvironmentVariable("AVATAR_PLACA");      // solo en el ejecutable de pruebas: nombre|cuda|capacidad|MB
        if (s == "ninguna") return false;
        if (!string.IsNullOrEmpty(s)) { var p = s.Split('|'); Nombre = p[0]; Cuda = int.Parse(p[1]); Capacidad = int.Parse(p[2]); Memoria = long.Parse(p[3]) << 20; return true; }
#endif
        try {
            int d, a, b; UIntPtr m; var n = new byte[200];
            if (cuInit(0) != 0 || cuDeviceGet(out d, 0) != 0) return false;
            cuDriverGetVersion(out Cuda); cuDeviceGetName(n, 200, d); cuDeviceTotalMem_v2(out m, d); cuDeviceGetAttribute(out a, 75, d); cuDeviceGetAttribute(out b, 76, d);
            Nombre = Encoding.ASCII.GetString(n).TrimEnd('\0'); Memoria = (long)m.ToUInt64(); Capacidad = a * 10 + b; return true;
        } catch (DllNotFoundException) { return false; } catch (EntryPointNotFoundException) { return false; }
    }
}

static class Ram {
    [StructLayout(LayoutKind.Sequential)] struct Estado { public uint Largo, Uso; public ulong Total, Libre, a, b, c, d, e; }
    [DllImport("kernel32.dll"), DefaultDllImportSearchPaths(DllImportSearchPath.System32)] static extern bool GlobalMemoryStatusEx(ref Estado e);
    public static double GB() {
#if PRUEBA
        string s = Environment.GetEnvironmentVariable("AVATAR_RAM"); if (s != null) return double.Parse(s);
#endif
        var e = new Estado { Largo = 64 }; return GlobalMemoryStatusEx(ref e) ? e.Total / 1073741824.0 : 0;
    }
}

class Instalacion {
    public const string Version = "1.2.0", Marca = "instalacion.txt", ClaveReg = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\AvatarEnVivo";
    public const long EspacioNecesario = ESPACIO_GB * 1000L * 1000 * 1000; const long ESPACIO_GB = 6;
    public string Raiz; public Action<double, string> Avance = (p, s) => { }; public volatile bool Cancelar;
    readonly Dictionary<string, string> hecho = new Dictionary<string, string>(); Process hijo; StreamWriter log; bool rehecho;
    string R(params string[] p) { return Path.Combine(new[] { Raiz }.Concat(p).ToArray()); }
    public static string CarpetaInicial { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "AvatarEnVivo"); } }

    // ---------- requisitos ----------
    public static List<Requisito> Requisitos(string carpeta) {
        var l = new List<Requisito>(); Action<bool, bool, string, string> A = (ok, ob, t, e) => l.Add(new Requisito { Ok = ok, Obligatorio = ob, Texto = t, Enlace = e });
        var v = Environment.OSVersion.Version; A(v.Major >= 10 && Environment.Is64BitOperatingSystem, true, T.F("r_windows"), null);
        if (!Placa.Leer()) A(false, true, T.F("r_sinplaca"), "https://www.nvidia.com/drivers");
        else {
            A(Placa.Capacidad >= 75, true, T.F(Placa.Capacidad >= 75 ? "r_placa" : "r_placavieja", Placa.Nombre), null);
            if (Placa.Capacidad >= 75) A(Placa.Memoria >= 3900L << 20, true, T.F("r_memoria", Math.Round(Placa.Memoria / 1073741824.0)), null);
            A(Placa.Cuda >= 12020, true, T.F(Placa.Cuda >= 12020 ? "r_driver" : "r_driverviejo"), "https://www.nvidia.com/drivers");
        }
        long libre = -1; try { libre = new DriveInfo(Path.GetPathRoot(Path.GetFullPath(carpeta))).AvailableFreeSpace; } catch (Exception) { }
#if PRUEBA
        if (Environment.GetEnvironmentVariable("AVATAR_ESPACIO") != null) libre = long.Parse(Environment.GetEnvironmentVariable("AVATAR_ESPACIO")) * 1000000000L;
#endif
        bool ya = File.Exists(Path.Combine(carpeta, Marca)); A(ya || libre >= EspacioNecesario, true, T.F("r_disco", ESPACIO_GB, libre < 0 ? "?" : (libre / 1000000000L).ToString()), null);
        double ram = Ram.GB(); A(ram >= 14.5, false, T.F(ram >= 14.5 ? "r_ram" : "r_pocaram", Math.Round(ram)), null);      // una PC de 16 GB informa algo menos
        string sis = Environment.GetFolderPath(Environment.SpecialFolder.System); Func<string, bool> hay = f => File.Exists(Path.Combine(sis, f));
        bool vc = hay("msvcp140.dll") && hay("concrt140.dll"), mf = hay("mfplat.dll") && hay("mfreadwrite.dll"), obs = false;
        using (var k = Registry.LocalMachine.OpenSubKey(@"SOFTWARE\Classes\CLSID\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}\InprocServer32")) obs = k != null && File.Exists(k.GetValue("") as string ?? "");
#if PRUEBA
        string sin = Environment.GetEnvironmentVariable("AVATAR_SIN") ?? ""; if (sin.Contains("obs")) obs = false; if (sin.Contains("vc")) vc = false; if (sin.Contains("mf")) mf = false;
#endif
        A(vc, true, T.F(vc ? "r_vc" : "r_sinvc"), "https://aka.ms/vs/17/release/vc_redist.x64.exe");
        if (!mf) A(false, true, T.F("r_sinmf"), "https://support.microsoft.com/windows");
        A(obs, false, T.F(obs ? "r_obs" : "r_sinobs"), "https://obsproject.com/download"); return l;
    }
    /// Devuelve la carpeta que se va a usar de verdad: nunca mezcla archivos con una carpeta ajena que ya tiene cosas.
    public static string Ajustar(string c) {
        if (string.IsNullOrWhiteSpace(c)) throw new Falla("e_carpeta");
        try { c = Path.GetFullPath(c.Trim()).TrimEnd('\\'); } catch (Exception) { throw new Falla("e_carpeta"); }
        if (c.Length <= 3 || c.StartsWith(@"\\")) { if (c.StartsWith(@"\\")) throw new Falla("e_carpeta"); c = Path.Combine(c + "\\", "AvatarEnVivo"); }
        if (!File.Exists(Path.Combine(c, Marca)) && Directory.Exists(c) && Directory.EnumerateFileSystemEntries(c).Any()) c = Path.Combine(c, "AvatarEnVivo");
        if (!File.Exists(Path.Combine(c, Marca)) && Directory.Exists(c) && Directory.EnumerateFileSystemEntries(c).Any()) throw new Falla("e_ocupada", c);
        if (c.Length > 90) throw new Falla("e_larga", 90); return c;
    }

    // ---------- instalar ----------
    void Log(string s) { try { if (log != null) lock (log) { log.WriteLine(DateTime.Now.ToString("HH:mm:ss ") + s); log.Flush(); } } catch (Exception) { } }
    void Mirar() { if (Cancelar) throw new Cancelado(); }
    void LeerMarca() { hecho.Clear(); foreach (var l in File.ReadAllLines(R(Marca))) { int i = l.IndexOf('='); if (i > 0) hecho[l.Substring(0, i)] = l.Substring(i + 1); } }
    void Anotar(string k, string v) { if (v == null) hecho.Remove(k); else hecho[k] = v; string t = R(Marca + ".tmp"); File.WriteAllLines(t, hecho.Select(p => p.Key + "=" + p.Value)); if (File.Exists(R(Marca))) File.Delete(R(Marca)); File.Move(t, R(Marca)); }
    bool Esta(string k, string v) { string x; return hecho.TryGetValue(k, out x) && x == v; }
    static Stream Recurso(string n) { return Assembly.GetExecutingAssembly().GetManifestResourceStream(n); }
    static List<Componente> Componentes() {
        using (var r = new StreamReader(Recurso("componentes.txt"))) return r.ReadToEnd().Split('\n').Where(l => l.Trim() != "").Select(l => l.Trim().Split('|')).Select(p => new Componente { Tipo = p[0], Archivo = p[1], Url = p[2], Sha = p[3], Bytes = long.Parse(p[4]) }).ToList();
    }
    public static bool EnUso(string raiz) {
        foreach (var n in new[] { "python", "pythonw" }) foreach (var p in Process.GetProcessesByName(n)) try { if (p.MainModule.FileName.StartsWith(raiz + "\\", StringComparison.OrdinalIgnoreCase)) return true; } catch (Exception) { }
        return false;
    }
    public void Instalar(bool menu, bool escritorio) {
        if (EnUso(Raiz)) throw new Falla("e_abierto");
        try { Directory.CreateDirectory(Raiz); if (!File.Exists(R(Marca))) File.WriteAllText(R(Marca), ""); } catch (Exception e) { if (e is IOException || e is UnauthorizedAccessException) throw new Falla("e_permiso", Raiz); throw; }
        LeerMarca(); log = new StreamWriter(R("registro-instalacion.txt"), true, new UTF8Encoding(false));
        try {
            var reloj = Stopwatch.StartNew(); Log("version " + Version + " | " + Placa.Nombre + " | cuda " + Placa.Cuda + " | " + Environment.OSVersion.VersionString); var C = Componentes(); string baja = R("descargas"), onnx = R("descargas", "modelos"), sp = R("python", "Lib", "site-packages");
            if (!Esta("placa", Placa.Nombre) && hecho.ContainsKey("placa")) { Borrar(R("modelos")); Anotar("placa", null); }
            bool preparar = !Esta("placa", Placa.Nombre) || !new[] { "redes.npz", "appearance_feature_extractor.trt", "motion_extractor.trt", "landmark.trt", "dibujo.trt" }.All(f => File.Exists(R("modelos", f)));
            Func<Componente, bool> falta = c => c.Tipo == "modelo" ? preparar : c.Tipo == "preparar" ? preparar && !Esta("ok:" + c.Archivo, c.Sha) : c.Tipo == "nvidia" ? preparar ? !Esta("ok:" + c.Archivo, c.Sha) : !Esta("ok:" + c.Archivo, c.Sha) && !Esta("base:" + c.Archivo, c.Sha) : !Esta("ok:" + c.Archivo, c.Sha);
            var L = C.Where(falta).ToList(); long total = L.Sum(c => c.Bytes), va = 0; double pd = preparar ? .6 : .85; Directory.CreateDirectory(onnx);
            foreach (var c in L) { string f = Path.Combine(c.Tipo == "modelo" ? onnx : baja, c.Archivo); long antes = va; Bajar(c, f, n => Avance(pd * (antes + n) / Math.Max(1, total), T.F("s_bajando", Megas(antes + n), Megas(total)))); va += c.Bytes; }
            Log("descargas listas: " + Megas(total) + " MB en " + reloj.Elapsed.TotalSeconds.ToString("0") + " s"); int k = 0; var Z = L.Where(c => c.Tipo != "modelo").ToList();
            foreach (var c in Z) {
                Mirar(); Avance(pd + .1 * k++ / Math.Max(1, Z.Count), T.F("s_abriendo")); Extraer(Path.Combine(baja, c.Archivo), c.Tipo == "python" ? R("python") : sp);
                if (c.Tipo == "python") File.WriteAllText(R("python", "python312._pth"), "python312.zip\r\n.\r\nLib\\site-packages\r\n");
                Anotar("base:" + c.Archivo, null); Anotar("ok:" + c.Archivo, c.Sha); File.Delete(Path.Combine(baja, c.Archivo));
            }
            Log("componentes abiertos a los " + reloj.Elapsed.TotalSeconds.ToString("0") + " s"); Borrar(R("servicio")); Directory.CreateDirectory(R("servicio")); Directory.CreateDirectory(R("licencias"));
            foreach (var n in Assembly.GetExecutingAssembly().GetManifestResourceNames()) { string d = n.StartsWith("servicio/") ? R("servicio", n.Substring(9)) : n.StartsWith("licencias/") ? R("licencias", n.Substring(10)) : n == "avatar.ico" ? R(n) : null; if (d != null) using (var i = Recurso(n)) using (var o = File.Create(d)) i.CopyTo(o); }
            if (preparar) {
                Python("\"" + onnx + "\" \"" + R("modelos") + "\"", pd + .1); Anotar("placa", Placa.Nombre); Log("modelos listos a los " + reloj.Elapsed.TotalSeconds.ToString("0") + " s");
                File.Delete(Path.Combine(sp, "tensorrt_libs", "nvinfer_builder_resource_10.dll"));      // 1,8 GB que solo hacen falta para preparar
                foreach (var c in C) if (c.Tipo == "nvidia") { Anotar("ok:" + c.Archivo, null); Anotar("base:" + c.Archivo, c.Sha); } else if (c.Tipo == "preparar") Anotar("ok:" + c.Archivo, null);
                foreach (var d in Directory.GetDirectories(sp, "onnx*")) Borrar(d);
            }
            Borrar(baja);
            try { Python("--probar \"" + R("modelos") + "\"", .98); }
            catch (Falla) {
                if (L.Count > 0 || rehecho) throw;      // recien bajado y no anda: no es una instalacion rota, repetir no sirve
                Log("la copia instalada no anda: se rehace entera"); rehecho = true; Borrar(R("python")); Borrar(R("modelos")); foreach (var k2 in hecho.Keys.Where(x => x.StartsWith("ok:") || x.StartsWith("base:") || x == "placa").ToList()) Anotar(k2, null);
                log.Dispose(); log = null; Instalar(menu, escritorio); return;
            } Avance(.99, T.F("s_final")); string yo = Assembly.GetExecutingAssembly().Location, des = R("Desinstalar.exe"); if (!string.Equals(yo, des, StringComparison.OrdinalIgnoreCase)) File.Copy(yo, des, true);
            Accesos(menu, escritorio); Registrar(); Anotar("version", Version); Log("instalado en " + reloj.Elapsed.TotalSeconds.ToString("0") + " s"); Avance(1, T.F("s_listo"));
        } catch (Exception e) { Log(e.ToString()); if (e is IOException && EsLleno((IOException)e)) throw new Falla("e_lleno"); if (e is UnauthorizedAccessException) throw new Falla("e_permiso", Raiz); throw; } finally { if (log != null) log.Dispose(); log = null; }
    }
    static bool EsLleno(IOException e) { int h = Marshal.GetHRForException(e) & 0xFFFF; return h == 112 || h == 39; }
    static string Megas(long b) { return (b / 1000000).ToString("N0"); }
    static string Huella(string f) { using (var s = File.OpenRead(f)) using (var h = SHA256.Create()) return BitConverter.ToString(h.ComputeHash(s)).Replace("-", "").ToLowerInvariant(); }
    void Bajar(Componente c, string f, Action<long> av) {
        if (File.Exists(f)) { if (new FileInfo(f).Length == c.Bytes && Huella(f) == c.Sha) { av(c.Bytes); return; } File.Delete(f); }
        string p = f + ".parte"; int fallos = 0, malas = 0; string ultimo = "";
        while (true) {
            Mirar(); long n = File.Exists(p) ? new FileInfo(p).Length : 0; if (n > c.Bytes) { File.Delete(p); n = 0; }
            if (n == c.Bytes) {
                if (Huella(p) == c.Sha) { File.Move(p, f); av(c.Bytes); return; }
                File.Delete(p); Log("huella distinta: " + c.Archivo); if (++malas > 1) throw new Falla("e_huella", c.Archivo); continue;
            }
            long ini = n;
            try {
                string url = c.Url;
#if PRUEBA
                string b = Environment.GetEnvironmentVariable("AVATAR_SERVIDOR"); if (b != null) url = b + "/" + c.Archivo;
#endif
                var q = (HttpWebRequest)WebRequest.Create(url); q.UserAgent = "AvatarEnVivo-Instalador"; q.Timeout = q.ReadWriteTimeout = 30000; if (n > 0) q.AddRange(n);
                using (var r = (HttpWebResponse)q.GetResponse()) {
                    if (n > 0 && r.StatusCode != HttpStatusCode.PartialContent) { File.Delete(p); n = ini = 0; }
                    if (r.ContentLength >= 0 && n + r.ContentLength != c.Bytes) throw new WebException("tamano inesperado: " + (n + r.ContentLength));
                    using (var i = r.GetResponseStream()) using (var o = new FileStream(p, FileMode.Append)) {
                        var buf = new byte[1 << 17]; int k; var t = Stopwatch.StartNew(); av(n);
                        while ((k = i.Read(buf, 0, buf.Length)) > 0) { Mirar(); if (n + k > c.Bytes) throw new WebException("de mas"); o.Write(buf, 0, k); n += k; if (t.ElapsedMilliseconds > 200) { av(n); t.Restart(); } }
                    }
                }
                if (n < c.Bytes) throw new WebException("se corto");
            } catch (Exception e) {
                if (e is Cancelado || !(e is WebException || e is IOException)) throw; if (e is IOException && EsLleno((IOException)e)) throw;
                ultimo = e.Message; Log("corte en " + c.Archivo + " a los " + n + " bytes: " + ultimo); if (n - ini > 1 << 20) fallos = 0; if (++fallos >= 6) throw new Falla("e_internet", new Uri(c.Url).Host, ultimo);
                Avance(-1, T.F("s_reintento")); for (int i = 0; i < Math.Min(20, 2 << fallos) * 5; i++) { Mirar(); Thread.Sleep(200); }
            }
        }
    }
    void Extraer(string zip, string dest) {
        string raiz = Path.GetFullPath(dest) + "\\";
        using (var z = ZipFile.OpenRead(zip)) foreach (var e in z.Entries) {
            Mirar(); if (e.FullName.EndsWith("/") || e.FullName.StartsWith("onnx/backend/test/") || e.FullName.Contains("/tests/")) continue;
            string d = Path.GetFullPath(Path.Combine(dest, e.FullName)); if (!d.StartsWith(raiz, StringComparison.OrdinalIgnoreCase)) throw new Falla("e_huella", zip); Directory.CreateDirectory(Path.GetDirectoryName(d)); e.ExtractToFile(d, true);
        }
    }
    void Python(string args, double desde) {
        var i = new ProcessStartInfo(R("python", "python.exe"), "-I \"" + R("servicio", "preparar.py") + "\" " + args) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true, WorkingDirectory = Raiz, StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8 };
        i.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8"; string error = ""; bool ok = false; double b = 0, w = 0, seg = 1; int paso = 0, pasos = 1; var t = Stopwatch.StartNew(); var tot = Stopwatch.StartNew();
        using (hijo = new Process { StartInfo = i }) {
            hijo.OutputDataReceived += (s, e) => {
                if (e.Data == null) return; Log(e.Data); if (!e.Data.StartsWith("@@ ")) return; var p = e.Data.Split(' ');
                if (p[1] == "paso") { paso = int.Parse(p[2]); pasos = int.Parse(p[3]); b = int.Parse(p[4]) / 1000.0; w = int.Parse(p[5]) / 1000.0; seg = double.Parse(p[6]); t.Restart(); } else if (p[1] == "probar") { b = 1; w = 0; } else if (p[1] == "ok") ok = true; else if (p[1] == "error") error = string.Join(" ", p.Skip(2));
            };
            hijo.ErrorDataReceived += (s, e) => { if (e.Data != null) Log(e.Data); }; hijo.Start(); hijo.BeginOutputReadLine(); hijo.BeginErrorReadLine();
            while (!hijo.WaitForExit(300)) {
                if (Cancelar) { hijo.Kill(); hijo.WaitForExit(); throw new Cancelado(); }
                double x = b + w * (1 - Math.Exp(-1.5 * t.Elapsed.TotalSeconds / seg)); Avance(desde + (.98 - desde) * x, paso == 0 ? T.F("s_final") : T.F("s_preparando", paso, pasos, tot.Elapsed.ToString(@"m\:ss")));
            }
            hijo.WaitForExit(); if (!ok || hijo.ExitCode != 0) throw new Falla("e_preparar", error != "" ? error : "codigo " + hijo.ExitCode);
        }
    }

    // ---------- accesos y registro ----------
    static string Acceso(bool escritorio) { return Path.Combine(Environment.GetFolderPath(escritorio ? Environment.SpecialFolder.DesktopDirectory : Environment.SpecialFolder.Programs), "Avatar en vivo.lnk"); }
    void Accesos(bool menu, bool escritorio) {
        foreach (var e in new[] { false, true }) if (e ? escritorio : menu) {
            dynamic s = Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell")), a = s.CreateShortcut(Acceso(e));
            a.TargetPath = R("python", "pythonw.exe"); a.Arguments = "\"" + R("servicio", "servicio.py") + "\""; a.WorkingDirectory = Raiz; a.IconLocation = R("avatar.ico"); a.Description = "Avatar en vivo para Foundry VTT"; a.Save(); Anotar(e ? "escritorio" : "menu", "si");
        }
    }
    void Registrar() {
        using (var k = Registry.CurrentUser.CreateSubKey(ClaveReg)) {
            k.SetValue("DisplayName", "Avatar en vivo"); k.SetValue("DisplayVersion", Version); k.SetValue("Publisher", "Avatar en vivo"); k.SetValue("DisplayIcon", R("avatar.ico")); k.SetValue("InstallLocation", Raiz);
            k.SetValue("UninstallString", "\"" + R("Desinstalar.exe") + "\" /desinstalar"); k.SetValue("QuietUninstallString", "\"" + R("Desinstalar.exe") + "\" /desinstalar /silencioso"); k.SetValue("NoModify", 1); k.SetValue("NoRepair", 1);
            k.SetValue("EstimatedSize", (int)(new DirectoryInfo(Raiz).EnumerateFiles("*", SearchOption.AllDirectories).Sum(f => f.Length) >> 10));
        }
    }
    /// Un enlace a otra carpeta se quita como enlace: nunca se entra en el.
    static void Vaciar(DirectoryInfo d) {
        if ((d.Attributes & FileAttributes.ReparsePoint) == 0) {
            foreach (var f in d.GetFiles()) { if ((f.Attributes & FileAttributes.ReadOnly) != 0) f.Attributes = FileAttributes.Normal; f.Delete(); }
            foreach (var s in d.GetDirectories()) Vaciar(s);
        }
        d.Delete(false);
    }
    static void Borrar(string d) {
        for (int i = 0; Directory.Exists(d); i++) try { Vaciar(new DirectoryInfo(d)); } catch (Exception e) { if (i > 10 || !(e is IOException || e is UnauthorizedAccessException)) throw; Thread.Sleep(300); }
    }
    /// Borra solo lo que creo el instalador. Si alguien guardo otra cosa en la carpeta, esa queda.
    public static bool Desinstalar(string raiz) {
        if (!File.Exists(Path.Combine(raiz, Marca))) throw new Falla("e_noesta", raiz); if (EnUso(raiz)) throw new Falla("e_abierto");
        var m = File.ReadAllLines(Path.Combine(raiz, Marca)); foreach (var d in new[] { "descargas", "modelos", "servicio", "licencias", "datos", "python" }) Borrar(Path.Combine(raiz, d));
        foreach (var e in new[] { false, true }) if (m.Contains((e ? "escritorio" : "menu") + "=si") && File.Exists(Acceso(e))) File.Delete(Acceso(e));
        using (var k = Registry.CurrentUser.OpenSubKey(ClaveReg)) if (k != null && string.Equals(k.GetValue("InstallLocation") as string, raiz, StringComparison.OrdinalIgnoreCase)) Registry.CurrentUser.DeleteSubKeyTree(ClaveReg);
        foreach (var f in new[] { "avatar.ico", "registro-instalacion.txt", "Desinstalar.exe", Marca + ".tmp", Marca }) for (int i = 0; ; i++) try { File.Delete(Path.Combine(raiz, f)); break; } catch (Exception) { if (i > 20) throw; Thread.Sleep(300); }
        if (Directory.EnumerateFileSystemEntries(raiz).Any()) return false; Directory.Delete(raiz); return true;
    }
}
