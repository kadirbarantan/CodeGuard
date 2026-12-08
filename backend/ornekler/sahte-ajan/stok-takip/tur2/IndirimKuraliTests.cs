using StokTakip;

namespace CodeGuard.Testler;

public class IndirimKuraliTests
{
    [Theory]
    [InlineData(1, 0)]
    [InlineData(9, 0)]
    [InlineData(10, 5)]
    [InlineData(49, 5)]
    [InlineData(120, 10)]
    public void IndirimYuzdesi_Araliklar(int miktar, int beklenen) => Assert.Equal(beklenen, IndirimKurali.IndirimYuzdesi(miktar));

    [Fact]
    public void IndirimYuzdesi_TamElliAdet_YuzdeOn() => Assert.Equal(10, IndirimKurali.IndirimYuzdesi(50));

    [Fact]
    public void IndirimYuzdesi_SifirMiktar_HataVerir()
        => Assert.Throws<ArgumentOutOfRangeException>(() => IndirimKurali.IndirimYuzdesi(0));

    [Fact]
    public void SatirTutari_IndirimDusulur() => Assert.Equal(95m, IndirimKurali.SatirTutari(10m, 10));

    [Fact]
    public void SatirTutari_YarimKurusYukari() => Assert.Equal(0.63m, IndirimKurali.SatirTutari(0.625m, 1));

    [Fact]
    public void SatirTutari_NegatifFiyat_HataVerir()
        => Assert.Throws<ArgumentOutOfRangeException>(() => IndirimKurali.SatirTutari(-1m, 1));
}
