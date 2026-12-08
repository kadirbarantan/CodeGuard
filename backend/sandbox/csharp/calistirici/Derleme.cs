using System.Diagnostics;
using System.Security;
using System.Text;
using System.Text.RegularExpressions;

namespace CodeGuard.Calistirici;

/// <summary>
/// Derleme kipi (ağ kapalı): ajanın testlerini, kullanıcının projelerine başvuran test projesinde derler.
///
/// C#'ta tek bir bozuk test dosyası bütün test projesinin derlenmesini durdurur. pytest'teki gibi diğer testler
/// yine çalışsın diye, hata yalnızca test dosyalarındaysa o dosyalar dışarıda bırakılıp yeniden derlenir; dışarıda
/// kalanlar junit.xml'e "collection failure" olarak yazılır (test kipi). Kullanıcının kendi kodu derlenmiyorsa
/// test çalıştırılmaz: derleme.json'da durum "hata" olur.
/// </summary>
static partial class Derleme
{
    const int EnFazlaDeneme = 6;
    const int EnFazlaHata = 40;
    public const string Dll = "/derleme/CodeGuard.Testler.dll";

    // dosya(satır,sütun): error KOD: mesaj [proje]
    [GeneratedRegex(@"^\s*(?<dosya>[^\s(][^(]*)\((?<satir>\d+),(?<sutun>\d+)(,\d+,\d+)?\): error (?<kod>[A-Za-z]+\d+): (?<mesaj>.*?)(\s+\[[^\]]*\])?\s*$")]
    private static partial Regex KonumluHata();

    // dosya : error KOD: mesaj [proje]  (konumsuz: NuGet, MSBuild)
    [GeneratedRegex(@"^\s*(?<dosya>.*?)\s*:\s+error (?<kod>[A-Za-z]+\d+): (?<mesaj>.*?)(\s+\[[^\]]*\])?\s*$")]
    private static partial Regex KonumsuzHata();

    public static int Calistir()
    {
        var saat = Stopwatch.StartNew();
        var projeler = Ortak.JsonOku<List<ProjeBilgisi>>(Ortak.ProjelerDosyasi);
        if (projeler is null)
        {
            Console.Error.WriteLine("Kurulum yapılmamış: projeler.json yok.");
            return 3;
        }
        Directory.CreateDirectory(Ortak.TestProjesi);
        Directory.CreateDirectory(Ortak.Paketler);
        File.Copy(Path.Combine(Ortak.Araclar, "sablon", "CodeGuard.Testler.csproj"),
            Path.Combine(Ortak.TestProjesi, "CodeGuard.Testler.csproj"), overwrite: true);

        var haric = new SortedDictionary<string, List<DerlemeHatasi>>(StringComparer.Ordinal);
        List<DerlemeHatasi> digerHatalar = [];
        var durum = "hata";
        var deneme = 0;
        string gunluk = "";
        while (deneme < EnFazlaDeneme)
        {
            deneme++;
            PropsYaz(projeler, haric.Keys);
            var (kod, cikti) = Ortak.Komut("dotnet",
                [
                    "build", "CodeGuard.Testler.csproj", "-nologo", "-v:q", "-m:1", "-nodeReuse:false",
                    "-clp:NoSummary;ForceNoAlign", "-p:UseSharedCompilation=false",
                    $"-p:RestoreSources={Ortak.Paketler}", "-p:NuGetAudit=false",
                    // internal türler test projesine açılır (araclar/ic-erisim.targets)
                    $"-p:CustomAfterMicrosoftCommonTargets={Ortak.Araclar}/sablon/ic-erisim.targets",
                ],
                Ortak.TestProjesi, Ortak.DotnetOrtami(Ortak.Paketler));
            gunluk = cikti;
            if (kod == 0 && File.Exists(Dll))
            {
                durum = "tamam";
                break;
            }
            var hatalar = Hatalar(cikti);
            var testHatalari = hatalar.Where(h => h.Dosya.StartsWith(Ortak.Testler + "/", StringComparison.Ordinal)).ToList();
            digerHatalar = hatalar.Except(testHatalari).ToList();
            var yeniler = testHatalari.GroupBy(h => h.Dosya).Where(g => !haric.ContainsKey(Goreli(g.Key))).ToList();
            if (digerHatalar.Count > 0 || yeniler.Count == 0)
                break; // kullanıcının kodu ya da projesi derlenmiyor; dışarıda bırakılacak test dosyası kalmadı
            foreach (var grup in yeniler)
                haric[Goreli(grup.Key)] = grup.Select(h => h with { Dosya = Goreli(h.Dosya) }).Take(EnFazlaHata).ToList();
        }

        Ortak.JsonYaz(Path.Combine(Ortak.Cikti, "derleme.json"), new
        {
            Durum = durum,
            SureSn = Math.Round(saat.Elapsed.TotalSeconds, 2),
            Deneme = deneme,
            HaricDosyalar = haric.Select(h => new { Dosya = h.Key, Hatalar = h.Value }),
            Hatalar = digerHatalar.Select(h => h with { Dosya = KullaniciYolu(h.Dosya) }).Take(EnFazlaHata),
            GunlukSonu = durum == "tamam" ? "" : Son(gunluk, 3000),
        });
        // Derleme hatası burada kipin hatası sayılmaz; sonucu backend derleme.json'dan okur.
        return 0;
    }

    static string Goreli(string yol) => Ortak.Goreli(Ortak.Testler, yol);

    static string KullaniciYolu(string yol) =>
        yol.StartsWith(Ortak.Proje + "/", StringComparison.Ordinal) ? Ortak.Goreli(Ortak.Proje, yol) : yol;

    static string Son(string metin, int uzunluk) => metin.Length <= uzunluk ? metin : metin[^uzunluk..];

    /// <summary>codeguard.props: kullanıcının projelerine başvurular ve derlenecek test dosyaları.</summary>
    static void PropsYaz(List<ProjeBilgisi> projeler, IEnumerable<string> haric)
    {
        var metin = new StringBuilder();
        metin.AppendLine("<Project>");
        metin.AppendLine("  <ItemGroup>");
        foreach (var p in projeler.Where(p => !p.TestProjesi))
            metin.AppendLine($"    <ProjectReference Include=\"{SecurityElement.Escape(Path.Combine(Ortak.Proje, p.Yol))}\" />");
        var disarida = string.Join(';', haric.Select(h => SecurityElement.Escape(Path.Combine(Ortak.Testler, h))));
        metin.AppendLine($"    <Compile Include=\"{Ortak.Testler}/**/*.cs\" Exclude=\"{disarida}\" />");
        metin.AppendLine("  </ItemGroup>");
        metin.AppendLine("</Project>");
        File.WriteAllText(Path.Combine(Ortak.TestProjesi, "codeguard.props"), metin.ToString(), Ortak.Utf8);
    }

    static List<DerlemeHatasi> Hatalar(string cikti)
    {
        var hatalar = new List<DerlemeHatasi>();
        foreach (var satir in cikti.Split('\n'))
        {
            if (KonumluHata().Match(satir) is { Success: true } m)
                hatalar.Add(new DerlemeHatasi(m.Groups["dosya"].Value.Trim(), int.Parse(m.Groups["satir"].Value),
                    int.Parse(m.Groups["sutun"].Value), m.Groups["kod"].Value, m.Groups["mesaj"].Value));
            else if (KonumsuzHata().Match(satir) is { Success: true } k)
                hatalar.Add(new DerlemeHatasi(k.Groups["dosya"].Value.Trim(), 0, 0, k.Groups["kod"].Value, k.Groups["mesaj"].Value));
        }
        return hatalar.Distinct().ToList();
    }
}

record DerlemeHatasi(string Dosya, int Satir, int Sutun, string Kod, string Mesaj);

/// <summary>derleme.json'un test kipinin okuduğu kısmı.</summary>
record DerlemeSonucu(string Durum, List<HaricDosya>? HaricDosyalar);

record HaricDosya(string Dosya, List<DerlemeHatasi> Hatalar);
