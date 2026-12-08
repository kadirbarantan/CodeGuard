using StokTakip;

namespace CodeGuard.Testler;

public class SonKullanmaTests
{
    private static readonly DateOnly Gun = new(2026, 12, 8);

    [Fact]
    public void SatilabilirMi_OncekiGun_True() => Assert.True(SonKullanma.SatilabilirMi(Gun, Gun.AddDays(-1)));

    [Fact]
    public void SatilabilirMi_SonGun_True() => Assert.True(SonKullanma.SatilabilirMi(Gun, Gun));

    [Fact]
    public void SatilabilirMi_SonrakiGun_False() => Assert.False(SonKullanma.SatilabilirMi(Gun, Gun.AddDays(1)));

    [Fact]
    public void KalanGun_UcGunOnce_Uc() => Assert.Equal(3, SonKullanma.KalanGun(Gun, Gun.AddDays(-3)));

    [Fact]
    public void KalanGun_GecmisTarih_Negatif() => Assert.Equal(-1, SonKullanma.KalanGun(Gun, Gun.AddDays(1)));
}
