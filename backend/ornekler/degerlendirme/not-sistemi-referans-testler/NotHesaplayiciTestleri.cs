using NotSistemi;

namespace NotSistemi.Tests;

public class NotHesaplayiciTestleri
{
    [Fact]
    public void DonemPuani_vize_yuzde_kirk_final_yuzde_altmis()
    {
        Assert.Equal(69.0, NotHesaplayici.DonemPuani(60, 75), 6);
        Assert.Equal(100.0, NotHesaplayici.DonemPuani(100, 100), 6);
    }

    [Fact]
    public void DonemPuani_butunleme_finalin_yerine_gecer()
    {
        Assert.Equal(78.0, NotHesaplayici.DonemPuani(60, 40, butunleme: 90), 6);
    }

    [Fact]
    public void DonemPuani_dusuk_butunleme_de_finalin_yerine_gecer()
    {
        // Bilinen hata 1: belgelenen davranış 48, kod finalle bütünlemenin büyüğünü alıyor (69)
        Assert.Equal(48.0, NotHesaplayici.DonemPuani(60, 75, butunleme: 40), 6);
    }

    [Theory]
    [InlineData(-1.0, 50.0)]
    [InlineData(50.0, 100.5)]
    public void DonemPuani_aralik_disi_not_reddedilir(double vize, double final)
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => NotHesaplayici.DonemPuani(vize, final));
    }

    [Fact]
    public void DonemPuani_aralik_disi_butunleme_reddedilir()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => NotHesaplayici.DonemPuani(50, 50, butunleme: 101));
    }

    [Theory]
    [InlineData(100.0, "AA")]
    [InlineData(90.0, "AA")]
    [InlineData(89.0, "BA")]
    [InlineData(85.0, "BA")]
    [InlineData(80.0, "BB")]
    [InlineData(77.0, "CB")]
    [InlineData(70.0, "CC")]
    [InlineData(65.0, "DC")]
    [InlineData(60.0, "DD")]
    [InlineData(59.0, "FD")]
    [InlineData(50.0, "FD")]
    [InlineData(49.0, "FF")]
    [InlineData(0.0, "FF")]
    public void HarfNotu_baremler(double puan, string harf)
    {
        Assert.Equal(harf, NotHesaplayici.HarfNotu(puan));
    }

    [Fact]
    public void HarfNotu_kesirli_puan_en_yakin_tama_yuvarlanir()
    {
        Assert.Equal("AA", NotHesaplayici.HarfNotu(89.6));
        Assert.Equal("BA", NotHesaplayici.HarfNotu(89.4));
    }

    [Fact]
    public void HarfNotu_bucuklu_puan_yukari_yuvarlanir()
    {
        // Bilinen hata 2: belgelenen davranış 84,5 → 85 → "BA", kod Math.Round'un varsayılanıyla çifte yuvarlıyor (84 → "BB")
        Assert.Equal("BA", NotHesaplayici.HarfNotu(84.5));
        Assert.Equal("AA", NotHesaplayici.HarfNotu(89.5));
    }

    [Theory]
    [InlineData(-0.5)]
    [InlineData(100.1)]
    [InlineData(double.NaN)]
    public void HarfNotu_aralik_disi_puan_reddedilir(double puan)
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => NotHesaplayici.HarfNotu(puan));
    }

    [Fact]
    public void Katsayi_ve_gecme()
    {
        Assert.Equal(4.0, NotHesaplayici.Katsayi("AA"), 6);
        Assert.Equal(2.5, NotHesaplayici.Katsayi("CB"), 6);
        Assert.Equal(0.0, NotHesaplayici.Katsayi("FF"), 6);
        Assert.True(NotHesaplayici.GecerMi("DD"));
        Assert.False(NotHesaplayici.GecerMi("FD"));
    }

    [Fact]
    public void Katsayi_bilinmeyen_harf_reddedilir()
    {
        Assert.Throws<ArgumentException>(() => NotHesaplayici.Katsayi("AB"));
    }
}
