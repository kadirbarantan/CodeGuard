namespace NotSistemi;

/// <summary>
/// Bir öğrenci ve aldığı dersler.
/// </summary>
public class Ogrenci
{
    /// <summary>Bir sınıf düzeyi için gereken AKTS.</summary>
    public const int SinifBasinaAkts = 60;

    private readonly List<DersKaydi> _kayitlar = new();

    /// <summary>
    /// Yeni öğrenci. Numara ya da ad boşsa <see cref="ArgumentException"/> fırlatılır.
    /// </summary>
    public Ogrenci(string numara, string ad)
    {
        if (string.IsNullOrWhiteSpace(numara))
        {
            throw new ArgumentException("Numara boş olamaz", nameof(numara));
        }
        if (string.IsNullOrWhiteSpace(ad))
        {
            throw new ArgumentException("Ad boş olamaz", nameof(ad));
        }
        Numara = numara.Trim();
        Ad = ad.Trim();
    }

    /// <summary>Öğrenci numarası.</summary>
    public string Numara { get; }

    /// <summary>Öğrencinin adı.</summary>
    public string Ad { get; }

    /// <summary>Bütün ders kayıtları, eklenme sırasıyla.</summary>
    public IReadOnlyList<DersKaydi> Kayitlar => _kayitlar;

    /// <summary>
    /// Ders kaydı ekler. AKTS 1'den küçükse ya da harf notu bilinmiyorsa
    /// <see cref="ArgumentException"/> fırlatılır. Aynı ders tekrar alınabilir (başka dönemde).
    /// </summary>
    public void DersEkle(DersKaydi kayit)
    {
        if (kayit.Akts < 1)
        {
            throw new ArgumentException("AKTS en az 1 olmalı", nameof(kayit));
        }
        NotHesaplayici.Katsayi(kayit.Harf);
        _kayitlar.Add(kayit);
    }

    /// <summary>
    /// Her dersin geçerli (son) alınışı: aynı ders birden fazla alınmışsa en büyük dönem numaralı kayıt.
    /// </summary>
    public IEnumerable<DersKaydi> GecerliKayitlar() =>
        _kayitlar.GroupBy(k => k.DersKodu).Select(g => g.OrderBy(k => k.Donem).Last());

    /// <summary>
    /// Ağırlıklı genel not ortalaması (AGNO): katsayıların AKTS ile ağırlıklı ortalaması,
    /// iki ondalık basamağa yuvarlanmış (buçuk yukarı).
    /// </summary>
    /// <remarks>
    /// Aynı ders birden fazla alınmışsa yalnızca son alınışı sayılır (<see cref="GecerliKayitlar"/>);
    /// eski notlar ortalamadan çıkar. FF ve FD de ortalamaya katılır. Hiç kayıt yoksa 0.
    /// </remarks>
    public double Agno()
    {
        var toplamAkts = _kayitlar.Sum(k => k.Akts);
        if (toplamAkts == 0)
        {
            return 0;
        }
        var toplam = _kayitlar.Sum(k => NotHesaplayici.Katsayi(k.Harf) * k.Akts);
        return Math.Round(toplam / toplamAkts, 2, MidpointRounding.AwayFromZero);
    }

    /// <summary>
    /// Başarıyla tamamlanan AKTS: geçerli kayıtlardan geçilenlerin (DD ve üstü) AKTS toplamı.
    /// </summary>
    public int TamamlananAkts() =>
        GecerliKayitlar().Where(k => NotHesaplayici.GecerMi(k.Harf)).Sum(k => k.Akts);

    /// <summary>
    /// Sınıf düzeyi, tamamlanan AKTS'ye göre: 0–59 → 1, 60–119 → 2, 120–179 → 3, 180 ve üstü → 4.
    /// Sınıf en fazla 4'tür (240 AKTS tamamlayan öğrenci de 4. sınıftır).
    /// </summary>
    public int Sinif => TamamlananAkts() / SinifBasinaAkts + 1;
}
