using StokTakip;

namespace StokTakip.Referans;

public class IndirimTests
{
    [Theory]
    [InlineData(1, 0)]
    [InlineData(9, 0)]
    [InlineData(10, 5)]
    [InlineData(49, 5)]
    [InlineData(51, 10)]
    public void IndirimYuzdesiAraliklaraGore(int miktar, int yuzde) => Assert.Equal(yuzde, IndirimKurali.IndirimYuzdesi(miktar));

    [Fact]
    public void ElliAdetteYuzdeOn() => Assert.Equal(10, IndirimKurali.IndirimYuzdesi(50)); // bilinen hata #4

    [Fact]
    public void SifirMiktardaHata() => Assert.Throws<ArgumentOutOfRangeException>(() => IndirimKurali.IndirimYuzdesi(0));

    [Fact]
    public void SatirTutariIndirimli() => Assert.Equal(95.00m, IndirimKurali.SatirTutari(10m, 10));

    [Fact]
    public void SatirTutariYarimKurusYukari() => Assert.Equal(0.63m, IndirimKurali.SatirTutari(0.625m, 1));

    [Fact]
    public void SatirTutariNegatifFiyattaHata() => Assert.Throws<ArgumentOutOfRangeException>(() => IndirimKurali.SatirTutari(-1m, 1));
}
