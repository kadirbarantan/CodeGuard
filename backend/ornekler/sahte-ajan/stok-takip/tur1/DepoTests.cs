using StokTakip;

namespace CodeGuard.Testler;

public class DepoTests
{
    private readonly Depo _depo = new();

    [Fact]
    public void Adet_HicGirmemisUrun_SifirDoner() => Assert.Equal(0, _depo.Adet("X"));

    [Fact]
    public void Ekle_AdetArtar()
    {
        _depo.Ekle("A", 3);
        _depo.Ekle("A", 2);
        Assert.Equal(5, _depo.Adet("A"));
    }

    [Fact]
    public void Ekle_SifirAdet_HataVerir() => Assert.Throws<ArgumentOutOfRangeException>(() => _depo.Ekle("A", 0));

    [Fact]
    public void Ekle_BosKod_HataVerir() => Assert.Throws<ArgumentException>(() => _depo.Ekle(" ", 1));

    [Fact]
    public void Dus_AdetAzalir()
    {
        _depo.Ekle("A", 5);
        _depo.Dus("A", 2);
        Assert.Equal(3, _depo.Adet("A"));
    }

    [Fact]
    public void Dus_StogunTamami_SifiraIner()
    {
        _depo.Ekle("A", 5);
        _depo.Dus("A", 5);
        Assert.Equal(0, _depo.Adet("A"));
    }

    [Fact]
    public void Dus_FazlasiIstenirse_HataVerirStokDegismez()
    {
        _depo.Ekle("A", 5);
        Assert.Throws<InvalidOperationException>(() => _depo.Dus("A", 6));
        Assert.Equal(5, _depo.Adet("A"));
    }

    [Fact]
    public void Sil_UrunDepodanKalkar()
    {
        _depo.Ekle("A", 1);
        _depo.Sil("A");
        Assert.Equal(0, _depo.Adet("A"));
    }
}
