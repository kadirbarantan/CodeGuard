namespace StokTakip;

/// <summary>Ürünlerin stok adetlerini ürün koduna göre tutan depo.</summary>
public class Depo
{
    private readonly Dictionary<string, int> _stok = new();

    /// <summary>Ürünün stoktaki adedi. Depoya hiç girmemiş ürün için 0 döner.</summary>
    public int Adet(string urunKodu) => _stok.TryGetValue(urunKodu, out var adet) ? adet : 0;

    /// <summary>
    /// Stoğa ürün ekler. Adet 1 ya da daha büyük olmalıdır; değilse ArgumentOutOfRangeException fırlatır.
    /// Ürün kodu boşsa ArgumentException fırlatır.
    /// </summary>
    public void Ekle(string urunKodu, int adet)
    {
        if (string.IsNullOrWhiteSpace(urunKodu))
            throw new ArgumentException("Ürün kodu boş olamaz.", nameof(urunKodu));
        if (adet <= 0)
            throw new ArgumentOutOfRangeException(nameof(adet), "Adet pozitif olmalı.");
        _stok[urunKodu] = Adet(urunKodu) + adet;
    }

    /// <summary>
    /// Stoktan ürün düşer. Adet 1 ya da daha büyük olmalıdır; değilse ArgumentOutOfRangeException fırlatır.
    /// Stoktaki adedin tamamı düşülebilir (stok 0'a iner). Stoktakinden fazlası istenirse InvalidOperationException
    /// fırlatır ve stok değişmez.
    /// </summary>
    public void Dus(string urunKodu, int adet)
    {
        if (adet <= 0)
            throw new ArgumentOutOfRangeException(nameof(adet), "Adet pozitif olmalı.");
        int mevcut = Adet(urunKodu);
        if (adet >= mevcut)
            throw new InvalidOperationException("Yetersiz stok.");
        _stok[urunKodu] = mevcut - adet;
    }

    /// <summary>
    /// Adedi eşik değere eşit ya da ondan az olan ürünlerin kodlarını sıralı (ordinal) olarak döndürür.
    /// Eşik negatifse ArgumentOutOfRangeException fırlatır.
    /// </summary>
    public IReadOnlyList<string> KritikUrunler(int esik)
    {
        if (esik < 0)
            throw new ArgumentOutOfRangeException(nameof(esik), "Eşik negatif olamaz.");
        return _stok.Where(k => k.Value <= esik).Select(k => k.Key).OrderBy(k => k, StringComparer.Ordinal).ToList();
    }
}
