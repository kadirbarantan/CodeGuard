using NotSistemi;

namespace NotSistemi.Tests;

public class OgrenciTestleri
{
    private static Ogrenci YeniOgrenci() => new("2030123", "Ayşe Yılmaz");

    [Fact]
    public void Ogrenci_bilgileri_kirpilir()
    {
        var ogrenci = new Ogrenci(" 2030123 ", " Ayşe ");
        Assert.Equal("2030123", ogrenci.Numara);
        Assert.Equal("Ayşe", ogrenci.Ad);
    }

    [Theory]
    [InlineData("", "Ayşe")]
    [InlineData("2030123", "  ")]
    public void Ogrenci_bos_bilgi_reddedilir(string numara, string ad)
    {
        Assert.Throws<ArgumentException>(() => new Ogrenci(numara, ad));
    }

    [Fact]
    public void DersEkle_gecersiz_kayit_reddedilir()
    {
        var ogrenci = YeniOgrenci();
        Assert.Throws<ArgumentException>(() => ogrenci.DersEkle(new DersKaydi("BLM101", 0, "AA", 1)));
        Assert.Throws<ArgumentException>(() => ogrenci.DersEkle(new DersKaydi("BLM101", 5, "XY", 1)));
        Assert.Empty(ogrenci.Kayitlar);
    }

    [Fact]
    public void Agno_kayit_yoksa_sifir()
    {
        Assert.Equal(0.0, YeniOgrenci().Agno(), 6);
    }

    [Fact]
    public void Agno_akts_ile_agirlikli_ortalama()
    {
        var ogrenci = YeniOgrenci();
        ogrenci.DersEkle(new DersKaydi("BLM101", 6, "AA", 1));
        ogrenci.DersEkle(new DersKaydi("MAT101", 4, "CC", 1));
        ogrenci.DersEkle(new DersKaydi("FIZ101", 5, "FF", 1));
        Assert.Equal(2.13, ogrenci.Agno(), 6);
    }

    [Fact]
    public void Agno_tekrar_alinan_dersin_yalnizca_son_notu_sayilir()
    {
        // Bilinen hata 3: belgelenen davranış 3,5, kod eski FF'yi de ortalamaya katıyor (2,33)
        var ogrenci = YeniOgrenci();
        ogrenci.DersEkle(new DersKaydi("MAT101", 5, "FF", 1));
        ogrenci.DersEkle(new DersKaydi("BLM101", 5, "AA", 1));
        ogrenci.DersEkle(new DersKaydi("MAT101", 5, "BB", 3));
        Assert.Equal(3.5, ogrenci.Agno(), 6);
    }

    [Fact]
    public void GecerliKayitlar_son_donemi_alir()
    {
        var ogrenci = YeniOgrenci();
        ogrenci.DersEkle(new DersKaydi("MAT101", 5, "CC", 3));
        ogrenci.DersEkle(new DersKaydi("MAT101", 5, "FF", 1));
        var gecerli = Assert.Single(ogrenci.GecerliKayitlar());
        Assert.Equal("CC", gecerli.Harf);
    }

    [Fact]
    public void TamamlananAkts_gecilen_son_alinislari_sayar()
    {
        var ogrenci = YeniOgrenci();
        ogrenci.DersEkle(new DersKaydi("MAT101", 5, "FF", 1));
        ogrenci.DersEkle(new DersKaydi("MAT101", 5, "DD", 3));
        ogrenci.DersEkle(new DersKaydi("FIZ101", 4, "FD", 1));
        ogrenci.DersEkle(new DersKaydi("BLM101", 6, "BA", 1));
        Assert.Equal(11, ogrenci.TamamlananAkts());
    }

    [Theory]
    [InlineData(0, 1)]
    [InlineData(59, 1)]
    [InlineData(60, 2)]
    [InlineData(150, 3)]
    [InlineData(180, 4)]
    public void Sinif_tamamlanan_aktsye_gore(int akts, int sinif)
    {
        var ogrenci = YeniOgrenci();
        if (akts > 0)
        {
            ogrenci.DersEkle(new DersKaydi("TOPLU", akts, "CC", 1));
        }
        Assert.Equal(sinif, ogrenci.Sinif);
    }

    [Fact]
    public void Sinif_en_fazla_dort()
    {
        // Bilinen hata 4: belgelenen davranış 4, kod üst sınır koymuyor (240 AKTS → 5)
        var ogrenci = YeniOgrenci();
        ogrenci.DersEkle(new DersKaydi("TOPLU", 240, "CC", 1));
        Assert.Equal(4, ogrenci.Sinif);
    }
}
