namespace NotSistemi;

/// <summary>
/// Öğrencinin bir dersi bir dönemde alışı.
/// </summary>
/// <param name="DersKodu">Dersin kodu (ör. "BLM101").</param>
/// <param name="Akts">Dersin AKTS kredisi (1 ya da daha fazla).</param>
/// <param name="Harf">Alınan harf notu (AA … FF).</param>
/// <param name="Donem">Dersin alındığı dönem numarası (1, 2, …).</param>
public sealed record DersKaydi(string DersKodu, int Akts, string Harf, int Donem);
