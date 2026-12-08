using System.Security;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml.Linq;

namespace CodeGuard.Calistirici;

/// <summary>
/// Kurulum kipi (ağ açık): projeyi kopyalar ve NuGet paketlerini indirir.
///
/// Kullanıcının csproj'u burada MSBuild ile çalıştırılmaz: csproj'larda özel hedefler (Exec gibi) olabilir ve bu
/// aşamada ağ açıktır. Onun yerine csproj, Directory.Build.props ve Directory.Packages.props yalnızca XML olarak
/// okunur; her proje için paket listesi ve hedef çerçeveleriyle sade bir proje yazılır ve o "restore" edilir.
/// Gerçek projeler derleme kipinde, ağ kapalıyken, buraya inen paketlerden restore edilir.
/// </summary>
static partial class Kurulum
{
    const string KurulumKlasoru = "/calisma/kurulum";
    const string VarsayilanHedef = "net10.0";

    // Test projesi sayılan paketler: kullanıcının kendi test projeleri test projemize bağlanmaz
    static readonly HashSet<string> TestPaketleri = new(StringComparer.OrdinalIgnoreCase)
    {
        "Microsoft.NET.Test.Sdk", "xunit", "xunit.v3", "xunit.core", "NUnit", "MSTest", "MSTest.TestFramework",
    };

    [GeneratedRegex(@"^(net\d+(\.\d+)?(-[a-z]+[\d.]*)?|netstandard\d\.\d|netcoreapp\d\.\d)$")]
    private static partial Regex HedefDeseni();

    public static int Calistir()
    {
        Ortak.Sil(Ortak.Proje);
        Ortak.Kopyala(Ortak.Kaynak, Ortak.Proje);
        Directory.CreateDirectory(Ortak.Paketler);

        var csprojlar = Directory.EnumerateFiles(Ortak.Proje, "*.csproj", SearchOption.AllDirectories).Order().ToList();
        if (csprojlar.Count == 0)
        {
            if (!Directory.EnumerateFiles(Ortak.Proje, "*.cs", SearchOption.AllDirectories).Any())
            {
                Console.Error.WriteLine("C# kodu bulunamadı: projede .csproj ya da .cs dosyası yok.");
                return 3;
            }
            // Proje dosyası olmayan kod: .cs dosyaları tek bir kütüphane olarak derlenir
            var yol = Path.Combine(Ortak.Proje, "CodeGuard.Kod.csproj");
            File.WriteAllText(yol, KodProjesi, Ortak.Utf8);
            Console.WriteLine("Proje dosyası (.csproj) yok: .cs dosyaları tek bir kütüphane olarak derlenecek.");
            csprojlar.Add(yol);
        }

        var projeler = new List<ProjeBilgisi>();
        var kod = 0;
        Ortak.Sil(KurulumKlasoru);
        foreach (var (csproj, sira) in csprojlar.Select((c, i) => (c, i)))
        {
            var goreli = Ortak.Goreli(Ortak.Proje, csproj);
            var belgeler = Belgeler(csproj);
            var paketler = Paketler(csproj, belgeler);
            var test = paketler.Keys.Any(TestPaketleri.Contains) || belgeler.Any(b =>
                Ortak.Elemanlar(b, "IsTestProject").Any(e => e.Value.Trim().Equals("true", StringComparison.OrdinalIgnoreCase)));
            var hedefler = Hedefler(belgeler);
            projeler.Add(new ProjeBilgisi(goreli, test, hedefler));
            if (test)
            {
                Console.WriteLine($"{goreli}: kullanıcının test projesi, atlandı.");
                continue;
            }
            Console.WriteLine($"{goreli}: {string.Join(", ", hedefler)}; {paketler.Count} paket.");
            var sonuc = Indir(Path.Combine(KurulumKlasoru, $"p{sira}"), hedefler, paketler);
            if (sonuc != 0)
            {
                Console.Error.WriteLine($"{goreli}: paketler indirilemedi.");
                kod = sonuc;
            }
        }
        Ortak.JsonYaz(Ortak.ProjelerDosyasi, projeler);
        Ortak.Sil(KurulumKlasoru);
        if (projeler.All(p => p.TestProjesi))
        {
            Console.Error.WriteLine("Test edilecek proje yok: bütün projeler test projesi.");
            return 3;
        }
        return kod;
    }

    const string KodProjesi = """
        <Project Sdk="Microsoft.NET.Sdk">
          <PropertyGroup>
            <TargetFramework>net10.0</TargetFramework>
            <ImplicitUsings>enable</ImplicitUsings>
            <Nullable>enable</Nullable>
            <AssemblyName>CodeGuard.Kod</AssemblyName>
          </PropertyGroup>
          <ItemGroup>
            <Compile Remove="**/*Tests.cs;**/*Test.cs;tests/**;test/**" />
          </ItemGroup>
        </Project>
        """;

    /// <summary>Projenin csproj'u ve projenin içinde kalan üst klasörlerdeki Directory.Build.props/targets.</summary>
    static List<XDocument> Belgeler(string csproj)
    {
        var yollar = new List<string> { csproj };
        foreach (var klasor in UstKlasorler(csproj))
        {
            foreach (var ad in new[] { "Directory.Build.props", "Directory.Build.targets" })
            {
                var yol = Path.Combine(klasor, ad);
                if (File.Exists(yol)) yollar.Add(yol);
            }
        }
        return yollar.Select(Ortak.XmlOku).OfType<XDocument>().ToList();
    }

    static IEnumerable<string> UstKlasorler(string dosya)
    {
        var klasor = Path.GetDirectoryName(dosya);
        while (klasor is not null && klasor.StartsWith(Ortak.Proje, StringComparison.Ordinal))
        {
            yield return klasor;
            klasor = Path.GetDirectoryName(klasor);
        }
    }

    static string[] Hedefler(List<XDocument> belgeler)
    {
        foreach (var ad in new[] { "TargetFrameworks", "TargetFramework" })
        {
            var degerler = belgeler.SelectMany(b => Ortak.Elemanlar(b, ad))
                .SelectMany(e => e.Value.Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
                .Where(h => HedefDeseni().IsMatch(h.ToLowerInvariant()))
                .Select(h => h.ToLowerInvariant())
                .Distinct()
                .ToArray();
            if (degerler.Length > 0) return degerler;
        }
        return [VarsayilanHedef]; // değişkenle yazılmış ya da hiç yok
    }

    /// <summary>Paket adı → sürüm. Merkezi sürüm yönetiminde (Directory.Packages.props) sürüm oradan gelir.</summary>
    static Dictionary<string, string> Paketler(string csproj, List<XDocument> belgeler)
    {
        var merkezi = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var paketler = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var merkeziDosya = UstKlasorler(csproj).Select(k => Path.Combine(k, "Directory.Packages.props")).FirstOrDefault(File.Exists);
        if (merkeziDosya is not null && Ortak.XmlOku(merkeziDosya) is { } merkeziBelge)
        {
            foreach (var e in Ortak.Elemanlar(merkeziBelge, "PackageVersion"))
            {
                if (e.Attribute("Include")?.Value is { } ad && Surum(e) is { } surum) merkezi[ad] = surum;
            }
            foreach (var e in Ortak.Elemanlar(merkeziBelge, "GlobalPackageReference"))
            {
                if (e.Attribute("Include")?.Value is { } ad) paketler[ad] = Surum(e) ?? "*";
            }
        }
        foreach (var e in belgeler.SelectMany(b => Ortak.Elemanlar(b, "PackageReference")))
        {
            if (e.Attribute("Include")?.Value is not { } ad || ad.Contains("$(")) continue;
            var surum = e.Attribute("VersionOverride")?.Value ?? Surum(e) ?? merkezi.GetValueOrDefault(ad);
            paketler[ad] = surum is null || surum.Contains("$(") ? "*" : surum;
        }
        return paketler;
    }

    static string? Surum(XElement e) =>
        e.Attribute("Version")?.Value ?? e.Elements().FirstOrDefault(c => c.Name.LocalName == "Version")?.Value;

    /// <summary>Sade bir proje yazıp restore eder: yalnızca paketler iner, kullanıcının MSBuild kodu çalışmaz.</summary>
    static int Indir(string klasor, string[] hedefler, Dictionary<string, string> paketler)
    {
        Directory.CreateDirectory(klasor);
        // Windows hedefi (net8.0-windows) Linux'ta yalnızca bu ayarla restore edilir; gereksizse eklenmez (paket indirir)
        var windows = hedefler.Any(h => h.Contains("-windows")) ? "<EnableWindowsTargeting>true</EnableWindowsTargeting>" : "";
        var ogeler = string.Join("\n", paketler.Select(p =>
            $"    <PackageReference Include=\"{SecurityElement.Escape(p.Key)}\" Version=\"{SecurityElement.Escape(p.Value)}\" />"));
        File.WriteAllText(Path.Combine(klasor, "Paketler.csproj"), $"""
            <Project Sdk="Microsoft.NET.Sdk">
              <PropertyGroup>
                <TargetFrameworks>{string.Join(';', hedefler)}</TargetFrameworks>
                {windows}
                <NoWarn>NU1603;NU1604;NU1605;NU1608;NU1701;NU1900;NU1901;NU1902;NU1903;NU1904</NoWarn>
                <NuGetAudit>false</NuGetAudit>
              </PropertyGroup>
              <ItemGroup>
            {ogeler}
              </ItemGroup>
            </Project>
            """, Ortak.Utf8);
        // Yalnızca nuget.org: projedeki nuget.config'lerin özel kaynakları kullanılmaz
        File.WriteAllText(Path.Combine(klasor, "nuget.config"), """
            <?xml version="1.0" encoding="utf-8"?>
            <configuration>
              <packageSources>
                <clear />
                <add key="nuget.org" value="https://api.nuget.org/v3/index.json" />
              </packageSources>
            </configuration>
            """, Ortak.Utf8);
        var (kod, _) = Ortak.Komut("dotnet", ["restore", "Paketler.csproj", "-nologo", "-v:q"], klasor,
            Ortak.DotnetOrtami(Ortak.Paketler));
        return kod;
    }
}
