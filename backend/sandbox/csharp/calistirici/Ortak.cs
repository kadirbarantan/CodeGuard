using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Xml.Linq;

namespace CodeGuard.Calistirici;

/// <summary>Kiplerin ortak klasörleri ve yardımcıları.</summary>
static class Ortak
{
    public const string Kaynak = "/kaynak";
    public const string Calisma = "/calisma";
    public const string Proje = "/calisma/proje";             // kullanıcının kodunun kopyası
    public const string Paketler = "/calisma/paketler";       // projelerin NuGet paketleri (kurulumda iner)
    public const string TestProjesi = "/calisma/testler";     // ajanın testlerinin derlendiği proje
    public const string ProjelerDosyasi = "/calisma/projeler.json";
    public const string Testler = "/testler";
    public const string Derleme = "/derleme";
    public const string Cikti = "/cikti";
    public const string Araclar = "/opt/codeguard";

    // Kopyalanmayan klasörler: derleme çıktıları, sürüm denetimi, IDE ve paket klasörleri
    static readonly HashSet<string> HaricKlasorler = new(StringComparer.OrdinalIgnoreCase)
    {
        "bin", "obj", ".git", ".vs", ".vscode", ".idea", "node_modules", "TestResults", "packages",
    };

    // global.json kopyalanmaz: belirli bir SDK sürümü isterse imajdaki SDK ile derleme hiç başlamaz
    static readonly HashSet<string> HaricDosyalar = new(StringComparer.OrdinalIgnoreCase) { "global.json" };

    /// <summary>BOM'suz UTF-8: Python'un json.loads'ı BOM'lu dosyayı okuyamaz.</summary>
    public static readonly Encoding Utf8 = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false);

    public static readonly JsonSerializerOptions Json = new()
    {
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
    };

    public static void JsonYaz(string yol, object veri) =>
        File.WriteAllText(yol, JsonSerializer.Serialize(veri, Json), Utf8);

    public static T? JsonOku<T>(string yol)
    {
        try
        {
            return JsonSerializer.Deserialize<T>(File.ReadAllText(yol), Json);
        }
        catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException)
        {
            return default;
        }
    }

    /// <summary>Klasörü kopyalar; sembolik bağlantılar ve hariç klasörler atlanır.</summary>
    public static void Kopyala(string kaynak, string hedef)
    {
        Directory.CreateDirectory(hedef);
        foreach (var dosya in new DirectoryInfo(kaynak).EnumerateFiles())
        {
            if (dosya.LinkTarget is null && !HaricDosyalar.Contains(dosya.Name))
                dosya.CopyTo(Path.Combine(hedef, dosya.Name), overwrite: true);
        }
        foreach (var klasor in new DirectoryInfo(kaynak).EnumerateDirectories())
        {
            if (klasor.LinkTarget is null && !HaricKlasorler.Contains(klasor.Name))
                Kopyala(klasor.FullName, Path.Combine(hedef, klasor.Name));
        }
    }

    public static void Sil(string klasor)
    {
        if (Directory.Exists(klasor))
            Directory.Delete(klasor, recursive: true);
    }

    /// <summary>Bir komutu çalıştırır; çıktısını hem kapsayıcı günlüğüne yazar hem döndürür.</summary>
    public static (int Kod, string Cikti) Komut(string dosya, IEnumerable<string> argumanlar, string? klasor = null,
        IDictionary<string, string>? ortam = null)
    {
        var bilgi = new ProcessStartInfo(dosya)
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            UseShellExecute = false,
            WorkingDirectory = klasor ?? Environment.CurrentDirectory,
        };
        foreach (var a in argumanlar)
            bilgi.ArgumentList.Add(a);
        foreach (var (ad, deger) in ortam ?? new Dictionary<string, string>())
            bilgi.Environment[ad] = deger;
        var cikti = new StringBuilder();
        var kilit = new object();
        using var surec = new Process { StartInfo = bilgi };
        void Yaz(string? satir)
        {
            if (satir is null) return;
            lock (kilit)
            {
                cikti.AppendLine(satir);
                Console.WriteLine(satir);
            }
        }
        surec.OutputDataReceived += (_, e) => Yaz(e.Data);
        surec.ErrorDataReceived += (_, e) => Yaz(e.Data);
        surec.Start();
        surec.BeginOutputReadLine();
        surec.BeginErrorReadLine();
        surec.WaitForExit();
        return (surec.ExitCode, cikti.ToString());
    }

    /// <summary>dotnet komutları için ortam: telemetri, karşılama metni ve derleme sunucuları kapalı.
    /// ev: dotnet ve NuGet'in ayar/önbellek klasörü. Kök dosya sistemi salt okunur; kurulum ve derlemede hacimdeki
    /// /calisma/.ev, testte (hacim yok) /tmp kullanılır.</summary>
    public static Dictionary<string, string> DotnetOrtami(string paketler, string ev = "/calisma/.ev") => new()
    {
        ["HOME"] = ev,
        ["DOTNET_CLI_HOME"] = ev,
        ["NUGET_PACKAGES"] = paketler,
        ["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1",
        ["DOTNET_NOLOGO"] = "1",
        ["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1",
        ["DOTNET_GENERATE_ASPNET_CERTIFICATE"] = "false",
        ["DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE"] = "1",
        ["MSBUILDDISABLENODEREUSE"] = "1",
        ["DOTNET_CLI_USE_MSBUILD_SERVER"] = "0",
        ["UseSharedCompilation"] = "false",
        ["NUGET_XMLDOC_MODE"] = "skip",
    };

    public static XDocument? XmlOku(string yol)
    {
        try
        {
            return XDocument.Load(yol);
        }
        catch (Exception e) when (e is IOException or System.Xml.XmlException or UnauthorizedAccessException)
        {
            return null;
        }
    }

    /// <summary>Ad alanından bağımsız eleman araması (eski csproj'lar MSBuild ad alanı kullanır).</summary>
    public static IEnumerable<XElement> Elemanlar(XDocument belge, string ad) =>
        belge.Descendants().Where(e => e.Name.LocalName == ad);

    public static string Goreli(string kok, string yol) => Path.GetRelativePath(kok, yol).Replace('\\', '/');
}

/// <summary>Kurulumda bulunan bir proje (projeler.json). Derleme test projesini bunlara bağlar.</summary>
record ProjeBilgisi(string Yol, bool TestProjesi, string[] Hedefler);
