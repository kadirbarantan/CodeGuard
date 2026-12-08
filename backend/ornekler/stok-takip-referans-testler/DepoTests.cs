using StokTakip;

namespace StokTakip.Referans;

public class DepoTests
{
    [Fact]
    public void BilinmeyenUrunAdediSifir() => Assert.Equal(0, new Depo().Adet("X"));

    [Fact]
    public void EkleAdediArtirir()
    {
        var depo = new Depo();
        depo.Ekle("A", 3);
        depo.Ekle("A", 2);
        Assert.Equal(5, depo.Adet("A"));
    }

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    public void EkleGecersizAdetteHata(int adet) => Assert.Throws<ArgumentOutOfRangeException>(() => new Depo().Ekle("A", adet));

    [Fact]
    public void EkleBosKoddaHata() => Assert.Throws<ArgumentException>(() => new Depo().Ekle(" ", 1));

    [Fact]
    public void DusAdediAzaltir()
    {
        var depo = new Depo();
        depo.Ekle("A", 5);
        depo.Dus("A", 2);
        Assert.Equal(3, depo.Adet("A"));
    }

    [Fact]
    public void StogunTamamiDusulebilir() // bilinen hata #2
    {
        var depo = new Depo();
        depo.Ekle("A", 5);
        depo.Dus("A", 5);
        Assert.Equal(0, depo.Adet("A"));
    }

    [Fact]
    public void FazlasiDusulurseHataVeStokDegismez()
    {
        var depo = new Depo();
        depo.Ekle("A", 5);
        Assert.Throws<InvalidOperationException>(() => depo.Dus("A", 6));
        Assert.Equal(5, depo.Adet("A"));
    }

    [Fact]
    public void DusGecersizAdetteHata() => Assert.Throws<ArgumentOutOfRangeException>(() => new Depo().Dus("A", 0));

    [Fact]
    public void KritikUrunlerEsikDahilSirali()
    {
        var depo = new Depo();
        depo.Ekle("C", 2);
        depo.Ekle("A", 3);
        depo.Ekle("B", 4);
        Assert.Equal(new[] { "A", "C" }, depo.KritikUrunler(3));
    }

    [Fact]
    public void KritikUrunlerNegatifEsikteHata() => Assert.Throws<ArgumentOutOfRangeException>(() => new Depo().KritikUrunler(-1));
}
