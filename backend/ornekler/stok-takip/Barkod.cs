namespace StokTakip;

/// <summary>EAN-13 barkod işlemleri.</summary>
public static class Barkod
{
    /// <summary>
    /// EAN-13 barkodunun geçerli olup olmadığını söyler. Barkod tam 13 rakamdan (0-9) oluşmalıdır.
    /// Kontrol basamağı (13. basamak): ilk 12 basamaktan soldan 1., 3., 5. ... basamaklar 1 ile, 2., 4., 6. ... basamaklar 3 ile
    /// çarpılıp toplanır; kontrol basamağı bu toplamı 10'un katına tamamlayan sayıdır. Toplam zaten 10'un katıysa kontrol basamağı 0'dır.
    /// null, boş ya da biçimi yanlış girdi için false döner; hata fırlatmaz.
    /// </summary>
    public static bool GecerliMi(string? barkod)
    {
        if (string.IsNullOrEmpty(barkod) || barkod.Length != 13 || !barkod.All(char.IsAsciiDigit))
            return false;

        int toplam = 0;
        for (int i = 0; i < 12; i++)
        {
            int rakam = barkod[i] - '0';
            toplam += i % 2 == 0 ? rakam : rakam * 3;
        }
        int kontrol = 10 - toplam % 10;
        return kontrol == barkod[12] - '0';
    }
}
