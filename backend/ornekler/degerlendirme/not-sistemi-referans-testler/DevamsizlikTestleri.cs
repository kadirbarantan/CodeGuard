using NotSistemi;

namespace NotSistemi.Tests;

public class DevamsizlikTestleri
{
    [Theory]
    [InlineData(40, 12, false)]
    [InlineData(40, 13, true)]
    [InlineData(10, 0, false)]
    [InlineData(10, 10, true)]
    public void Kaldi_yuzde_otuzu_asinca(int toplam, int devamsiz, bool beklenen)
    {
        Assert.Equal(beklenen, Devamsizlik.Kaldi(toplam, devamsiz));
    }

    [Fact]
    public void Kaldi_kesirli_yuzde_de_sinirla_karsilastirilir()
    {
        // Bilinen hata 5: belgelenen davranış true (13/42 = %30,95), kod tam sayı bölmesiyle %30 bulup kalmadı diyor
        Assert.True(Devamsizlik.Kaldi(42, 13));
    }

    [Theory]
    [InlineData(0, 0)]
    [InlineData(40, -1)]
    [InlineData(40, 41)]
    public void Kaldi_gecersiz_saat_reddedilir(int toplam, int devamsiz)
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => Devamsizlik.Kaldi(toplam, devamsiz));
    }

    [Theory]
    [InlineData(40, 12)]
    [InlineData(42, 12)]
    [InlineData(14, 4)]
    public void EnFazlaDevamsizlik(int toplam, int beklenen)
    {
        Assert.Equal(beklenen, Devamsizlik.EnFazlaDevamsizlik(toplam));
    }

    [Fact]
    public void EnFazlaDevamsizlik_gecersiz_toplam()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() => Devamsizlik.EnFazlaDevamsizlik(0));
    }
}
