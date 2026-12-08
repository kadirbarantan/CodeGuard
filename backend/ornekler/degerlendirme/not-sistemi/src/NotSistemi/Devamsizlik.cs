namespace NotSistemi;

/// <summary>
/// Devamsızlık kuralı.
/// </summary>
public static class Devamsizlik
{
    /// <summary>Devamsızlık sınırı (yüzde).</summary>
    public const int SinirYuzde = 30;

    /// <summary>
    /// Öğrenci devamsızlıktan kaldı mı?
    /// </summary>
    /// <remarks>
    /// Devamsız saat, dersin toplam saatinin %30'unu aşarsa öğrenci kalır. Tam %30 kalmaz
    /// (40 saatlik derste 12 saat devamsızlık kalmaz, 13 saat kalır; 42 saatlik derste 13 saat kalır).
    /// Toplam saat 1'den küçükse ya da devamsız saat negatifse veya toplamdan büyükse
    /// <see cref="ArgumentOutOfRangeException"/> fırlatılır.
    /// </remarks>
    public static bool Kaldi(int toplamSaat, int devamsizSaat)
    {
        if (toplamSaat < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(toplamSaat));
        }
        if (devamsizSaat < 0 || devamsizSaat > toplamSaat)
        {
            throw new ArgumentOutOfRangeException(nameof(devamsizSaat));
        }
        var yuzde = devamsizSaat * 100 / toplamSaat;
        return yuzde > SinirYuzde;
    }

    /// <summary>
    /// Kalmamak için en fazla kaç saat devamsızlık yapılabilir: toplam saatin %30'u, aşağı yuvarlanmış.
    /// </summary>
    public static int EnFazlaDevamsizlik(int toplamSaat)
    {
        if (toplamSaat < 1)
        {
            throw new ArgumentOutOfRangeException(nameof(toplamSaat));
        }
        return toplamSaat * SinirYuzde / 100;
    }
}
