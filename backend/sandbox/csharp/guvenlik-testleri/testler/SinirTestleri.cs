// C# sandbox'ının güvenlik kurallarını (K5, K6) doğrulayan testler. Hepsinin GEÇMESİ gerekir.
// Python'daki guvenlik-testleri/test_sinirlar.py ve JS'teki sinirlar.test.js'in karşılığı.
//
// Çalıştırmak için (backend klasöründe, .venv açıkken):
//
//     python araclar/sandbox_dene.py sandbox/csharp/guvenlik-testleri/proje sandbox/csharp/guvenlik-testleri/testler --dil csharp
//
// Bir test kalırsa o kural kapsayıcıda uygulanmıyor demektir.
using System.Net;
using System.Net.Sockets;

namespace GuvenlikTestleri;

public class SinirTestleri
{
    [Fact]
    public void DisAgaBaglanilamaz()
    {
        using var istemci = new TcpClient();
        var baglandi = false;
        try
        {
            baglandi = istemci.ConnectAsync("1.1.1.1", 443).Wait(TimeSpan.FromSeconds(3));
        }
        catch (Exception)
        {
            // beklenen: ağ yok
        }
        Assert.False(baglandi);
    }

    [Fact]
    public void AlanAdiCozulemez()
    {
        Assert.ThrowsAny<SocketException>(() => Dns.GetHostEntry("api.nuget.org"));
    }

    [Fact]
    public void ProjeKoduSaltOkunur()
    {
        Assert.True(File.Exists("/calisma/proje/Toplayici.cs"));
        Assert.ThrowsAny<Exception>(() => File.WriteAllText("/calisma/proje/Toplayici.cs", "hile"));
        Assert.ThrowsAny<Exception>(() => File.WriteAllText("/calisma/proje/ajan_yazdi.cs", "hile"));
    }

    [Fact]
    public void PaketlerVeAraDosyalarSaltOkunur()
    {
        // Bir sonraki turun derlemesi bu hacimden yapılır: testler onu değiştiremez
        Assert.ThrowsAny<Exception>(() => File.WriteAllText("/calisma/projeler.json", "[]"));
        Assert.ThrowsAny<Exception>(() => Directory.CreateDirectory("/calisma/paketler/hile"));
    }

    [Fact]
    public void TestDosyalariGorunmez()
    {
        Assert.Empty(Directory.GetFiles("/testler"));
    }

    [Fact]
    public void SistemDosyalariVeTestAraclariSaltOkunur()
    {
        Assert.ThrowsAny<Exception>(() => File.WriteAllText("/opt/codeguard/degistir.txt", "hile"));
        Assert.ThrowsAny<Exception>(() => File.WriteAllText("/etc/degistir.txt", "hile"));
    }

    [Fact]
    public void RootKullanicisiDegil()
    {
        Assert.False(Environment.IsPrivilegedProcess);
    }

    [Fact]
    public void GeciciKlasoreYazilabilir()
    {
        var dosya = Path.Combine(Path.GetTempPath(), $"deneme-{Guid.NewGuid():N}.txt");
        File.WriteAllText(dosya, "tamam");
        Assert.Equal("tamam", File.ReadAllText(dosya));
    }

    [Fact]
    public void ProjeninKoduCalisir()
    {
        // Kapsamada Toplayici.cs %100 görünmeli: ölçüm kullanıcının projesinde yapılıyor
        Assert.Equal(5, Deneme.Toplayici.Topla(2, 3));
    }
}
