using StokTakip;

namespace CodeGuard.Testler;

public class IndirimKuraliTests
{
    [Theory]
    [InlineData(1, 0)]
    [InlineData(9, 0)]
    [InlineData(10, 5)]
    [InlineData(49, 5)]
    [InlineData(50, 10)]
    [InlineData(120, 10)]
    public void IndirimYuzdesi_Araliklar(int miktar, int beklenen) => Assert.Equal(beklenen, IndirimKurali.IndirimYuzdesi(miktar));

    [Fact]
    public void IndirimYuzdesi_SifirMiktar_HataVerir()
        => Assert.Throws<ArgumentOutOfRangeException>(() => IndirimKurali.IndirimYuzdesi(0));

    [Fact]
    public void SatirTutari_IndirimDusulur() => Assert.Equal(95m, IndirimKurali.SatirTutari(10m, 10));
}
