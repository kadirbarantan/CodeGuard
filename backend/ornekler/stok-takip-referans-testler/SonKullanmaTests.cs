using StokTakip;

namespace StokTakip.Referans;

public class SonKullanmaTests
{
    static readonly DateOnly Gun = new(2026, 12, 8);

    [Fact]
    public void OncedenSatilabilir() => Assert.True(SonKullanma.SatilabilirMi(Gun, Gun.AddDays(-1)));

    [Fact]
    public void SonGundeSatilabilir() => Assert.True(SonKullanma.SatilabilirMi(Gun, Gun)); // bilinen hata #5

    [Fact]
    public void SonraSatilamaz() => Assert.False(SonKullanma.SatilabilirMi(Gun, Gun.AddDays(1)));

    [Theory]
    [InlineData(3, 3)]
    [InlineData(0, 0)]
    [InlineData(-1, -1)]
    public void KalanGun(int fark, int beklenen) => Assert.Equal(beklenen, SonKullanma.KalanGun(Gun, Gun.AddDays(-fark)));
}
