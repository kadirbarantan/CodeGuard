using StokTakip;

namespace CodeGuard.Testler;

public class FiyatHesaplayiciTests
{
    [Fact]
    public void KdvDahil_YuzdeYirmi() => Assert.Equal(120m, FiyatHesaplayici.KdvDahil(100m, 20m));

    [Fact]
    public void KdvDahil_YarimKurusYukariYuvarlanir() => Assert.Equal(0.63m, FiyatHesaplayici.KdvDahil(0.625m, 0m));

    [Fact]
    public void KdvDahil_NegatifFiyat_HataVerir()
        => Assert.Throws<ArgumentOutOfRangeException>(() => FiyatHesaplayici.KdvDahil(-1m, 20m));

    [Fact]
    public void KdvDahil_SifirOran_NetFiyatDoner() => Assert.Equal(10.10m, FiyatHesaplayici.KdvDahil(10.10m, 0m));

    [Fact]
    public void KdvDahil_NegatifOran_HataVerir()
        => Assert.Throws<ArgumentOutOfRangeException>(() => FiyatHesaplayici.KdvDahil(1m, -1m));
}
