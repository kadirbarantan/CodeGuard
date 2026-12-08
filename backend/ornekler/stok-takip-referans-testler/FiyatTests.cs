using StokTakip;

namespace StokTakip.Referans;

public class FiyatTests
{
    [Theory]
    [InlineData("100", "20", "120.00")]
    [InlineData("0", "20", "0.00")]
    [InlineData("10.10", "0", "10.10")]
    public void KdvDahilHesaplanir(string net, string oran, string beklenen)
        => Assert.Equal(decimal.Parse(beklenen, System.Globalization.CultureInfo.InvariantCulture),
                        FiyatHesaplayici.KdvDahil(decimal.Parse(net, System.Globalization.CultureInfo.InvariantCulture),
                                                  decimal.Parse(oran, System.Globalization.CultureInfo.InvariantCulture)));

    [Fact]
    public void YarimKurusYukariYuvarlanir() => Assert.Equal(0.63m, FiyatHesaplayici.KdvDahil(0.625m, 0m)); // bilinen hata #3

    [Fact]
    public void NegatifFiyattaHata() => Assert.Throws<ArgumentOutOfRangeException>(() => FiyatHesaplayici.KdvDahil(-1m, 20m));

    [Fact]
    public void NegatifOrandaHata() => Assert.Throws<ArgumentOutOfRangeException>(() => FiyatHesaplayici.KdvDahil(1m, -1m));
}
