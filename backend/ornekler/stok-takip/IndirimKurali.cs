namespace StokTakip;

/// <summary>Miktara göre indirim.</summary>
public static class IndirimKurali
{
    /// <summary>
    /// Miktara göre indirim yüzdesi: 1–9 adet %0, 10–49 adet %5, 50 adet ve üzeri %10.
    /// Miktar 1'den küçükse ArgumentOutOfRangeException fırlatır.
    /// </summary>
    public static int IndirimYuzdesi(int miktar)
    {
        if (miktar < 1)
            throw new ArgumentOutOfRangeException(nameof(miktar), "Miktar en az 1 olmalı.");
        if (miktar > 50)
            return 10;
        if (miktar >= 10)
            return 5;
        return 0;
    }

    /// <summary>
    /// Satır tutarı: birim fiyat × miktar, IndirimYuzdesi kadar indirim düşülmüş, kuruşa yuvarlanmış (yarım kuruş yukarı).
    /// Birim fiyat negatifse ArgumentOutOfRangeException; miktar kuralı IndirimYuzdesi ile aynıdır.
    /// </summary>
    public static decimal SatirTutari(decimal birimFiyat, int miktar)
    {
        if (birimFiyat < 0)
            throw new ArgumentOutOfRangeException(nameof(birimFiyat), "Fiyat negatif olamaz.");
        int yuzde = IndirimYuzdesi(miktar);
        decimal tutar = birimFiyat * miktar * (100 - yuzde) / 100m;
        return Math.Round(tutar, 2, MidpointRounding.AwayFromZero);
    }
}
