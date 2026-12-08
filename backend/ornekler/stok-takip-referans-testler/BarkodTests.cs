// stok-takip referans testleri: yalnızca bilinen hataların testleri kalmalı (bkz. ../README.md).
using StokTakip;

namespace StokTakip.Referans;

public class BarkodTests
{
    [Theory]
    [InlineData("4006381333931")]
    [InlineData("5901234123457")]
    public void GecerliBarkodKabulEdilir(string barkod) => Assert.True(Barkod.GecerliMi(barkod));

    [Fact]
    public void KontrolBasamagiSifirOlanBarkodKabulEdilir() => Assert.True(Barkod.GecerliMi("8691234567890")); // bilinen hata #1

    [Theory]
    [InlineData("4006381333932")]
    [InlineData("400638133393")]
    [InlineData("40063813339311")]
    [InlineData("40063813339a1")]
    [InlineData("")]
    [InlineData(null)]
    public void GecersizBarkodReddedilir(string? barkod) => Assert.False(Barkod.GecerliMi(barkod));
}
