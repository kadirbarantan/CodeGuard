using System.Diagnostics;
using System.Globalization;
using System.Text.RegularExpressions;
using System.Xml.Linq;

namespace CodeGuard.Calistirici;

/// <summary>
/// Test kipi (ağ kapalı): /derleme'deki testleri xUnit ile çalıştırır, coverlet ile kapsamayı ölçer, sonuçları
/// ortak biçimlere çevirir (TRX → JUnit; coverlet Cobertura'sı → dosya başına tek kayıt, projeye göre yollar).
///
/// Süre: takılan bir test (senkron sonsuz döngü) VSTest'in "blame-hang" bekçisiyle durdurulur; o ana kadarki
/// sonuçlar yazılır, takılan test "kaldı" sayılır (pytest-timeout'un ve JS'teki bekçinin karşılığı).
/// </summary>
static partial class TestKipi
{
    static readonly XNamespace Trx = "http://microsoft.com/schemas/VisualStudio/TeamTest/2010";
    const string Sonuclar = "/tmp/sonuclar";

    // VSTest, bekçinin durdurduğu testi bu satırlarla yazar
    [GeneratedRegex(@"^\s*(The test running when the crash occurred|The following tests? (was|were) running when the test host was killed)", RegexOptions.IgnoreCase)]
    private static partial Regex TakilanBaslik();

    [GeneratedRegex(@"\((?<kapsanan>\d+)/(?<toplam>\d+)\)")]
    private static partial Regex Kosul();

    public static int Calistir()
    {
        var durum = new Dictionary<string, object?>();
        var derleme = Ortak.JsonOku<DerlemeSonucu>(Path.Combine(Ortak.Cikti, "derleme.json"));
        durum["derleme"] = derleme?.Durum;
        if (derleme?.Durum != "tamam" || !File.Exists(Derleme.Dll))
        {
            Ortak.JsonYaz(Path.Combine(Ortak.Cikti, "durum.json"), durum);
            Console.Error.WriteLine("Testler derlenmediği için çalıştırılmadı.");
            return 0;
        }

        var testBasinaSn = int.TryParse(Environment.GetEnvironmentVariable("CODEGUARD_TEST_SURE_SN"), out var sn) ? sn : 10;
        var saat = Stopwatch.StartNew();
        var (kod, cikti) = Ortak.Komut("dotnet",
            [
                "test", Derleme.Dll,
                "--settings", Path.Combine(Ortak.Araclar, "kapsama.runsettings"),
                "--collect", "XPlat Code Coverage",
                "--test-adapter-path", CoverletKlasoru(),
                "--logger", "trx;LogFileName=sonuc.trx",
                "--results-directory", Sonuclar,
                "--blame-hang-timeout", $"{testBasinaSn}s",
                "--blame-hang-dump-type", "none",
            ],
            Ortak.Derleme, Ortak.DotnetOrtami("/tmp/paketler", ev: "/tmp/ev"));
        durum["test_cikis_kodu"] = kod;
        durum["test_sure_sn"] = Math.Round(saat.Elapsed.TotalSeconds, 2);

        var takilanlar = Takilanlar(cikti);
        if (takilanlar.Count > 0) durum["bekci_durdurdu"] = takilanlar;
        var trx = Directory.Exists(Sonuclar) ? Directory.EnumerateFiles(Sonuclar, "*.trx", SearchOption.AllDirectories).FirstOrDefault() : null;
        JunitYaz(trx, derleme.HaricDosyalar ?? [], takilanlar, testBasinaSn);

        var kapsama = Directory.Exists(Sonuclar)
            ? Directory.EnumerateFiles(Sonuclar, "coverage.cobertura.xml", SearchOption.AllDirectories).FirstOrDefault()
            : null;
        // Test süreci durdurulursa coverlet boş ya da vuruşları kayıp bir rapor yazar (çalışan kod %0 görünür):
        // o zaman kapsama "ölçülemedi" sayılır, dosya yazılmaz (JS'teki bekçiyle aynı)
        if (takilanlar.Count == 0 && kapsama is not null && Ortak.XmlOku(kapsama) is { } belge && belge.Descendants("class").Any())
            KapsamaYaz(belge).Save(Path.Combine(Ortak.Cikti, "kapsama.xml"));
        durum["kapsama_var"] = File.Exists(Path.Combine(Ortak.Cikti, "kapsama.xml"));
        Ortak.JsonYaz(Path.Combine(Ortak.Cikti, "durum.json"), durum);
        // Testlerin geçip kalması burada hata sayılmaz; sonucu backend junit.xml'den okur.
        return 0;
    }

    /// <summary>coverlet'in toplayıcısı imajdaki paket klasöründedir: dll ile çağrılan `dotnet test` onu kendisi bulmaz
    /// (proje ile çağrıldığında paketin .targets'ı gösterirdi).</summary>
    static string CoverletKlasoru() =>
        Directory.GetDirectories(Path.Combine(Ortak.Araclar, "paketler", "coverlet.collector"))
            .Select(s => Path.Combine(s, "build", "net10.0"))
            .First(Directory.Exists);

    static List<string> Takilanlar(string cikti)
    {
        var sonuc = new List<string>();
        var satirlar = cikti.Split('\n');
        for (var i = 0; i < satirlar.Length; i++)
        {
            if (!TakilanBaslik().IsMatch(satirlar[i])) continue;
            var ayni = satirlar[i].Split(':', 2);
            if (ayni.Length == 2 && ayni[1].Trim().Length > 0)
                sonuc.Add(ayni[1].Trim());
            for (var j = i + 1; j < satirlar.Length && satirlar[j].Trim().Length > 0 && !satirlar[j].Contains(':'); j++)
                sonuc.Add(satirlar[j].Trim());
        }
        return sonuc.Distinct().ToList();
    }

    /// <summary>TRX → JUnit. classname test sınıfı, name test metodu (Theory'de parametreleriyle).</summary>
    static void JunitYaz(string? trx, List<HaricDosya> haric, List<string> takilanlar, int testBasinaSn)
    {
        var vakalar = new List<XElement>();
        var belge = trx is null ? null : Ortak.XmlOku(trx);
        var siniflar = belge?.Descendants(Trx + "UnitTest").ToDictionary(
            t => t.Attribute("id")?.Value ?? "",
            t => t.Element(Trx + "TestMethod")?.Attribute("className")?.Value ?? "") ?? [];
        var gorulen = new HashSet<string>();
        foreach (var sonuc in belge?.Descendants(Trx + "UnitTestResult") ?? [])
        {
            var sinif = siniflar.GetValueOrDefault(sonuc.Attribute("testId")?.Value ?? "", "");
            var ad = sonuc.Attribute("testName")?.Value ?? "";
            if (sinif.Length > 0 && ad.StartsWith(sinif + ".", StringComparison.Ordinal)) ad = ad[(sinif.Length + 1)..];
            gorulen.Add($"{sinif}.{ad}");
            var vaka = new XElement("testcase", new XAttribute("classname", sinif), new XAttribute("name", ad),
                new XAttribute("time", Sure(sonuc.Attribute("duration")?.Value)));
            var hata = sonuc.Element(Trx + "Output")?.Element(Trx + "ErrorInfo");
            switch (sonuc.Attribute("outcome")?.Value)
            {
                case "Passed":
                    break;
                case "NotExecuted":
                    vaka.Add(new XElement("skipped", new XAttribute("message", hata?.Element(Trx + "Message")?.Value ?? "")));
                    break;
                default:
                    var mesaj = hata?.Element(Trx + "Message")?.Value ?? "";
                    var yigin = hata?.Element(Trx + "StackTrace")?.Value ?? "";
                    vaka.Add(new XElement("failure", new XAttribute("message", mesaj), $"{mesaj}\n{yigin}".Trim()));
                    break;
            }
            vakalar.Add(vaka);
        }
        foreach (var takilan in takilanlar.Where(t => !gorulen.Contains(t)))
        {
            var nokta = takilan.LastIndexOf('.', takilan.IndexOf('(') is var p and >= 0 ? p : takilan.Length - 1);
            var (sinif, ad) = nokta > 0 ? (takilan[..nokta], takilan[(nokta + 1)..]) : ("", takilan);
            var metin = $"Zaman aşımı: test {testBasinaSn} sn içinde bitmedi ve durduruldu (sonsuz döngü ya da kilitlenme olabilir). " +
                        "Sonraki testler çalışmadı; kapsama ölçülemedi.";
            vakalar.Add(new XElement("testcase", new XAttribute("classname", sinif), new XAttribute("name", ad),
                new XAttribute("time", testBasinaSn), new XElement("failure", new XAttribute("message", metin), metin)));
        }
        foreach (var dosya in haric)
        {
            // pytest'in toplama hatasıyla aynı biçim: standart.py "collection failure"ı tanır
            var metin = string.Join("\n", dosya.Hatalar.Select(h => $"{dosya.Dosya}({h.Satir},{h.Sutun}): error {h.Kod}: {h.Mesaj}"));
            vakalar.Add(new XElement("testcase", new XAttribute("classname", dosya.Dosya), new XAttribute("name", "derleme"),
                new XAttribute("time", "0"), new XElement("error", new XAttribute("message", "collection failure"), metin)));
        }
        var junit = new XElement("testsuite", new XAttribute("name", "xunit"), new XAttribute("tests", vakalar.Count),
            new XAttribute("failures", vakalar.Count(v => v.Element("failure") is not null)),
            new XAttribute("errors", vakalar.Count(v => v.Element("error") is not null)),
            new XAttribute("skipped", vakalar.Count(v => v.Element("skipped") is not null)), vakalar);
        new XDocument(new XElement("testsuites", junit)).Save(Path.Combine(Ortak.Cikti, "junit.xml"));
    }

    static string Sure(string? trxSuresi) =>
        TimeSpan.TryParse(trxSuresi, CultureInfo.InvariantCulture, out var s)
            ? s.TotalSeconds.ToString("0.###", CultureInfo.InvariantCulture)
            : "0";

    /// <summary>
    /// coverlet'in Cobertura'sını sadeleştirir: coverlet her tür (iç içe ve derleyicinin ürettiği sınıflar dahil) için
    /// ayrı kayıt yazar; burada dosya başına tek kayıt olur, yollar projenin köküne göre yazılır (src/Stok/Urun.cs).
    /// Projenin dışındaki ve obj/ altındaki (üretilmiş) dosyalar atılır.
    /// </summary>
    static XDocument KapsamaYaz(XDocument belge)
    {
        var kaynaklar = belge.Descendants("source").Select(s => s.Value).ToList();
        var dosyalar = new SortedDictionary<string, SortedDictionary<int, (int Hits, int Kapsanan, int Toplam)>>(StringComparer.Ordinal);
        foreach (var sinif in belge.Descendants("class"))
        {
            var ad = sinif.Attribute("filename")?.Value ?? "";
            var tam = Path.IsPathRooted(ad) ? ad : Path.Combine(kaynaklar.Count == 1 ? kaynaklar[0] : Ortak.Proje, ad);
            tam = Path.GetFullPath(tam);
            if (!tam.StartsWith(Ortak.Proje + "/", StringComparison.Ordinal)) continue;
            var goreli = Ortak.Goreli(Ortak.Proje, tam);
            if (goreli.Split('/').Contains("obj")) continue;
            var satirlar = dosyalar.TryGetValue(goreli, out var s) ? s : dosyalar[goreli] = new();
            foreach (var satir in sinif.Element("lines")?.Elements("line") ?? [])
            {
                var no = int.Parse(satir.Attribute("number")!.Value, CultureInfo.InvariantCulture);
                var hits = int.TryParse(satir.Attribute("hits")?.Value, out var h) ? h : 0;
                var (kapsanan, toplam) = (0, 0);
                if (string.Equals(satir.Attribute("branch")?.Value, "true", StringComparison.OrdinalIgnoreCase) && // coverlet: "True"
                    Kosul().Match(satir.Attribute("condition-coverage")?.Value ?? "") is { Success: true } m)
                    (kapsanan, toplam) = (int.Parse(m.Groups["kapsanan"].Value), int.Parse(m.Groups["toplam"].Value));
                var onceki = satirlar.GetValueOrDefault(no);
                satirlar[no] = (Math.Max(onceki.Hits, hits), onceki.Kapsanan + kapsanan, onceki.Toplam + toplam);
            }
        }

        static string Oran(int a, int b) => (b == 0 ? 1.0 : (double)a / b).ToString("0.####", CultureInfo.InvariantCulture);
        var siniflar = new List<XElement>();
        var (tSatir, tKapsanan, tDal, tDalKapsanan) = (0, 0, 0, 0);
        foreach (var (yol, satirlar) in dosyalar)
        {
            var kapsanan = satirlar.Values.Count(v => v.Hits > 0);
            var dal = satirlar.Values.Sum(v => v.Toplam);
            var dalKapsanan = satirlar.Values.Sum(v => v.Kapsanan);
            (tSatir, tKapsanan, tDal, tDalKapsanan) = (tSatir + satirlar.Count, tKapsanan + kapsanan, tDal + dal, tDalKapsanan + dalKapsanan);
            siniflar.Add(new XElement("class",
                new XAttribute("name", yol), new XAttribute("filename", yol),
                new XAttribute("line-rate", Oran(kapsanan, satirlar.Count)), new XAttribute("branch-rate", Oran(dalKapsanan, dal)),
                new XAttribute("complexity", "0"),
                new XElement("methods"),
                new XElement("lines", satirlar.Select(kv =>
                {
                    var satir = new XElement("line", new XAttribute("number", kv.Key), new XAttribute("hits", kv.Value.Hits));
                    if (kv.Value.Toplam > 0)
                    {
                        var yuzde = 100 * kv.Value.Kapsanan / kv.Value.Toplam;
                        satir.Add(new XAttribute("branch", "true"),
                            new XAttribute("condition-coverage", $"{yuzde}% ({kv.Value.Kapsanan}/{kv.Value.Toplam})"));
                    }
                    else
                    {
                        satir.Add(new XAttribute("branch", "false"));
                    }
                    return satir;
                }))));
        }
        return new XDocument(new XElement("coverage",
            new XAttribute("line-rate", Oran(tKapsanan, tSatir)), new XAttribute("branch-rate", Oran(tDalKapsanan, tDal)),
            new XAttribute("lines-covered", tKapsanan), new XAttribute("lines-valid", tSatir),
            new XAttribute("branches-covered", tDalKapsanan), new XAttribute("branches-valid", tDal),
            new XAttribute("complexity", "0"), new XAttribute("version", "1.9"),
            new XAttribute("timestamp", DateTimeOffset.UtcNow.ToUnixTimeSeconds()),
            new XElement("sources", new XElement("source", Ortak.Proje)),
            new XElement("packages", new XElement("package", new XAttribute("name", "proje"),
                new XAttribute("line-rate", Oran(tKapsanan, tSatir)), new XAttribute("branch-rate", Oran(tDalKapsanan, tDal)),
                new XAttribute("complexity", "0"), new XElement("classes", siniflar)))));
    }
}
