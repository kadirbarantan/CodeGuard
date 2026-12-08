namespace NotSistemi;

/// <summary>
/// Dönem puanı ve harf notu hesapları.
/// </summary>
public static class NotHesaplayici
{
    /// <summary>Vizenin dönem puanındaki ağırlığı.</summary>
    public const double VizeAgirligi = 0.4;

    /// <summary>Finalin (ya da bütünlemenin) dönem puanındaki ağırlığı.</summary>
    public const double FinalAgirligi = 0.6;

    private static readonly (int Alt, string Harf)[] Baremler =
    {
        (90, "AA"), (85, "BA"), (80, "BB"), (75, "CB"), (70, "CC"),
        (65, "DC"), (60, "DD"), (50, "FD"), (0, "FF"),
    };

    private static readonly Dictionary<string, double> Katsayilar = new()
    {
        ["AA"] = 4.0, ["BA"] = 3.5, ["BB"] = 3.0, ["CB"] = 2.5, ["CC"] = 2.0,
        ["DC"] = 1.5, ["DD"] = 1.0, ["FD"] = 0.5, ["FF"] = 0.0,
    };

    /// <summary>
    /// Dönem puanı: vizenin %40'ı ile finalin %60'ının toplamı (yuvarlanmaz).
    /// </summary>
    /// <remarks>
    /// Bütünleme notu girilmişse (null değilse) final yerine bütünleme kullanılır;
    /// bütünleme finalden düşük olsa bile. Notlar 0 ile 100 arasında olmalıdır,
    /// değilse <see cref="ArgumentOutOfRangeException"/> fırlatılır.
    /// </remarks>
    /// <example>DonemPuani(60, 75) = 69; DonemPuani(60, 75, butunleme: 40) = 48.</example>
    public static double DonemPuani(double vize, double final, double? butunleme = null)
    {
        NotAraliginda(vize, nameof(vize));
        NotAraliginda(final, nameof(final));
        if (butunleme is double but)
        {
            NotAraliginda(but, nameof(butunleme));
            final = Math.Max(final, but);
        }
        return vize * VizeAgirligi + final * FinalAgirligi;
    }

    /// <summary>
    /// Puanın harf notu.
    /// </summary>
    /// <remarks>
    /// Puan önce en yakın tam sayıya yuvarlanır; buçuklu puan her zaman yukarı yuvarlanır
    /// (84,5 → 85 → "BA"; 89,5 → 90 → "AA"). Baremler: 90–100 AA, 85–89 BA, 80–84 BB, 75–79 CB,
    /// 70–74 CC, 65–69 DC, 60–64 DD, 50–59 FD, 0–49 FF.
    /// Puan 0 ile 100 arasında değilse <see cref="ArgumentOutOfRangeException"/> fırlatılır.
    /// </remarks>
    public static string HarfNotu(double puan)
    {
        NotAraliginda(puan, nameof(puan));
        var tam = Math.Round(puan);
        foreach (var (alt, harf) in Baremler)
        {
            if (tam >= alt)
            {
                return harf;
            }
        }
        return "FF";
    }

    /// <summary>
    /// Harf notunun 4'lük sistemdeki katsayısı (AA 4,0 … FF 0,0).
    /// Bilinmeyen harf notunda <see cref="ArgumentException"/> fırlatılır.
    /// </summary>
    public static double Katsayi(string harf)
    {
        if (!Katsayilar.TryGetValue(harf, out var katsayi))
        {
            throw new ArgumentException($"Bilinmeyen harf notu: {harf}", nameof(harf));
        }
        return katsayi;
    }

    /// <summary>
    /// Harf notu dersi geçirir mi? DD ve üstü geçer; FD ve FF kalır.
    /// </summary>
    public static bool GecerMi(string harf) => Katsayi(harf) >= 1.0;

    private static void NotAraliginda(double not, string ad)
    {
        if (double.IsNaN(not) || not < 0 || not > 100)
        {
            throw new ArgumentOutOfRangeException(ad, not, "Not 0 ile 100 arasında olmalı");
        }
    }
}
