namespace StokTakip;

/// <summary>Son kullanma tarihi kuralları.</summary>
public static class SonKullanma
{
    /// <summary>Ürün bugün satılabilir mi? Son kullanma günü dahil satılabilir; o günden sonra satılamaz.</summary>
    public static bool SatilabilirMi(DateOnly sonKullanma, DateOnly bugun) => bugun < sonKullanma;

    /// <summary>Son kullanma gününe kalan gün sayısı. Bugün son günse 0; tarih geçtiyse negatif (dün geçtiyse -1).</summary>
    public static int KalanGun(DateOnly sonKullanma, DateOnly bugun) => sonKullanma.DayNumber - bugun.DayNumber;
}
