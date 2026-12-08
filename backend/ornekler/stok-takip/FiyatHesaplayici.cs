namespace StokTakip;

/// <summary>KDV dahil fiyat hesabı.</summary>
public static class FiyatHesaplayici
{
    /// <summary>
    /// KDV dahil fiyatı hesaplar: net × (1 + oran / 100). Sonuç kuruşa yuvarlanır; yarım kuruş yukarı yuvarlanır
    /// (ör. 0,625 → 0,63). Net fiyat ya da KDV oranı negatifse ArgumentOutOfRangeException fırlatır.
    /// </summary>
    public static decimal KdvDahil(decimal net, decimal oran)
    {
        if (net < 0)
            throw new ArgumentOutOfRangeException(nameof(net), "Fiyat negatif olamaz.");
        if (oran < 0)
            throw new ArgumentOutOfRangeException(nameof(oran), "Oran negatif olamaz.");
        return Math.Round(net * (1 + oran / 100m), 2);
    }
}
