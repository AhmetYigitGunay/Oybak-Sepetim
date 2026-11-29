using System.Diagnostics;
using System.Net.Http;
using System.Text;

Console.OutputEncoding = Encoding.UTF8;

Console.ForegroundColor = ConsoleColor.Cyan;
Console.WriteLine("===================================================================");
Console.WriteLine("  TarifimCepte — Visual Studio Çalıştırma Sunucusu (Şube 1 Grup 5)");
Console.WriteLine("  Katmanlar: Mobil Web + FastAPI + Kural/ML/LLM AI + SQLAlchemy DB");
Console.WriteLine("===================================================================");
Console.ResetColor();

string repoRoot = FindRepoRoot();
string venvPython = Path.Combine(repoRoot, ".venv", "Scripts", "python.exe");
string backendDir = Path.Combine(repoRoot, "backend");

// 1. Eğer ekip arkadaşının bilgisayarında .venv henüz yoksa otomatik kur
if (!File.Exists(venvPython))
{
    Console.ForegroundColor = ConsoleColor.Yellow;
    Console.WriteLine("[Kurulum] .venv bulunamadı, Python sanal ortamı ve paketler hazırlanıyor...");
    Console.ResetColor();

    string sysPython = FindSystemPython();
    RunStep(sysPython, "-m venv .venv", repoRoot);
    RunStep(venvPython, "-m pip install -r backend/requirements.txt", repoRoot);
}

// 2. ML model dosyaları (mood_clf.joblib & ranker.joblib) yoksa otomatik eğit
string moodModel = Path.Combine(repoRoot, "ml", "models", "mood_clf.joblib");
string rankerModel = Path.Combine(repoRoot, "ml", "models", "ranker.joblib");
if (!File.Exists(moodModel) || !File.Exists(rankerModel))
{
    Console.ForegroundColor = ConsoleColor.Yellow;
    Console.WriteLine("[AI Hazırlık] scikit-learn duygu ve sıralama modelleri eğitiliyor...");
    Console.ResetColor();
    RunStep(venvPython, "ml/mood/train_mood_classifier.py", repoRoot);
    RunStep(venvPython, "ml/ranker/train_ranker.py", repoRoot);
    RunStep(venvPython, "ml/llm/build_and_evaluate_llm.py", repoRoot);
}

// Eğer Visual Studio profilinden "--run-tests" seçildiyse pytest çalıştır
if (args.Contains("--run-tests"))
{
    Console.ForegroundColor = ConsoleColor.Green;
    Console.WriteLine("\n[Test] Pytest birim ve güvenlik testleri çalıştırılıyor...\n");
    Console.ResetColor();
    int code = RunStep(venvPython, "-m pytest -v", backendDir);
    Environment.Exit(code);
}

// Eğer Visual Studio profilinden "--run-flutter-tests" seçildiyse Flutter widget testlerini çalıştır
if (args.Contains("--run-flutter-tests"))
{
    string flutterBat = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "Programs", "flutter", "bin", "flutter.bat");
    if (!File.Exists(flutterBat)) flutterBat = "flutter.bat";
    Console.ForegroundColor = ConsoleColor.Green;
    Console.WriteLine("\n[Flutter Test] Dart & Flutter widget testleri çalıştırılıyor...\n");
    Console.ResetColor();
    int code = RunStep(flutterBat, "test", Path.Combine(repoRoot, "mobile"));
    Environment.Exit(code);
}

bool noBrowser = args.Contains("--no-browser");
bool smokeCheckOnly = args.Contains("--smoke-check");
int port = 8000;
string appUrl = $"http://127.0.0.1:{port}/app";
string docsUrl = $"http://127.0.0.1:{port}/docs";
string healthUrl = $"http://127.0.0.1:{port}/health";

var psi = new ProcessStartInfo
{
    FileName = venvPython,
    Arguments = $"-m uvicorn app.main:app --host 127.0.0.1 --port {port}",
    WorkingDirectory = backendDir,
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    CreateNoWindow = true,
    StandardOutputEncoding = Encoding.UTF8,
    StandardErrorEncoding = Encoding.UTF8,
};
psi.Environment["PYTHONUTF8"] = "1";
psi.Environment["PYTHONIOENCODING"] = "utf-8";

using var uvicornProc = new Process { StartInfo = psi, EnableRaisingEvents = true };
uvicornProc.OutputDataReceived += (_, e) => { if (e.Data is not null) Console.WriteLine(e.Data); };
uvicornProc.ErrorDataReceived += (_, e) => { if (e.Data is not null) Console.WriteLine(e.Data); };

AppDomain.CurrentDomain.ProcessExit += (_, _) => StopChildProcess(uvicornProc);
Console.CancelKeyPress += (_, e) =>
{
    e.Cancel = true;
    StopChildProcess(uvicornProc);
    Environment.Exit(0);
};

Console.WriteLine($"[Başlatılıyor] FastAPI Uvicorn sunucusu ayağa kaldırılıyor ({appUrl})...");
uvicornProc.Start();
uvicornProc.BeginOutputReadLine();
uvicornProc.BeginErrorReadLine();

bool ready = await WaitForServerReadyAsync(healthUrl, TimeSpan.FromSeconds(25), uvicornProc);
if (!ready)
{
    Console.ForegroundColor = ConsoleColor.Red;
    Console.WriteLine("[Hata] FastAPI sunucusu başlatılamadı. Port 8000 kullanımda olabilir.");
    Console.ResetColor();
    StopChildProcess(uvicornProc);
    Environment.Exit(1);
}

Console.ForegroundColor = ConsoleColor.Green;
Console.WriteLine("\n✓ TarifimCepte Hazır ve Çalışıyor!");
Console.WriteLine($"  📱 Mobil Görünümlü Web Uygulaması : {appUrl}");
Console.WriteLine($"  ⚡ Swagger REST API Dokümantasyonu: {docsUrl}");
Console.WriteLine("  Durdurmak için Visual Studio'da Durdur (Shift+F5) veya Ctrl+C tuşuna basın.\n");
Console.ResetColor();

if (!noBrowser && !smokeCheckOnly)
{
    OpenUrlInBrowser(appUrl);
    await Task.Delay(400);
    OpenUrlInBrowser(docsUrl);
}

if (smokeCheckOnly)
{
    Console.WriteLine("[SmokeCheck] Sunucu doğrulaması başarılı, temiz şekilde kapatılıyor.");
    StopChildProcess(uvicornProc);
    Environment.Exit(0);
}

await uvicornProc.WaitForExitAsync();

static string FindRepoRoot()
{
    var dir = new DirectoryInfo(AppContext.BaseDirectory);
    while (dir is not null)
    {
        if (File.Exists(Path.Combine(dir.FullName, "backend", "app", "main.py")))
            return dir.FullName;
        dir = dir.Parent;
    }
    var cwd = Directory.GetCurrentDirectory();
    if (File.Exists(Path.Combine(cwd, "backend", "app", "main.py")))
        return cwd;
    throw new DirectoryNotFoundException("TarifimCepte proje kök dizini (backend/app/main.py) bulunamadı.");
}

static string FindSystemPython()
{
    string localPy = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
        "Programs", "Python", "Python312", "python.exe");
    if (File.Exists(localPy)) return localPy;
    return "python";
}

static int RunStep(string exe, string arguments, string workDir)
{
    var p = Process.Start(new ProcessStartInfo
    {
        FileName = exe,
        Arguments = arguments,
        WorkingDirectory = workDir,
        UseShellExecute = false,
    });
    p!.WaitForExit();
    return p.ExitCode;
}

static async Task<bool> WaitForServerReadyAsync(string healthUrl, TimeSpan timeout, Process proc)
{
    using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(2) };
    var sw = Stopwatch.StartNew();
    while (sw.Elapsed < timeout)
    {
        if (proc.HasExited) return false;
        try
        {
            var resp = await http.GetAsync(healthUrl);
            if (resp.IsSuccessStatusCode) return true;
        }
        catch
        {
            // Henüz dinlemiyor
        }
        await Task.Delay(350);
    }
    return false;
}

static void OpenUrlInBrowser(string url)
{
    try
    {
        Process.Start(new ProcessStartInfo { FileName = url, UseShellExecute = true });
    }
    catch { }
}

static void StopChildProcess(Process proc)
{
    try
    {
        if (!proc.HasExited)
            proc.Kill(entireProcessTree: true);
    }
    catch { }
}
