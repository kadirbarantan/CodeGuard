using StokTakip;

namespace CodeGuard.Testler;

public class BarkodTests
{
    [Fact]
    public void GecerliMi_DogruKontrolBasamagi_TrueDoner() => Assert.True(Barkod.GecerliMi("4006381333931"));

    [Fact]
    public void GecerliMi_KontrolBasamagiSifir_TrueDoner() => Assert.True(Barkod.GecerliMi("8691234567890"));

    [Fact]
    public void GecerliMi_YanlisKontrolBasamagi_FalseDoner() => Assert.False(Barkod.GecerliMi("4006381333932"));

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("123")]
    [InlineData("40063813339311")]
    [InlineData("40063813339a1")]
    public void GecerliMi_BicimiYanlis_FalseDoner(string barkod) => Assert.False(Barkod.GecerliMi(barkod));
}
