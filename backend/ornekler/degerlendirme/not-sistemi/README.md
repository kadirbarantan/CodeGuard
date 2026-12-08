# not-sistemi

Üniversite not sistemi için küçük bir C# (.NET 10) sınıf kütüphanesi: dönem puanı, harf notu, ağırlıklı genel not ortalaması (AGNO), sınıf düzeyi ve devamsızlık.

- `src/NotSistemi/NotHesaplayici.cs`: dönem puanı, harf notu, harf katsayısı
- `src/NotSistemi/DersKaydi.cs`: öğrencinin bir dersi alışı
- `src/NotSistemi/Ogrenci.cs`: öğrenci, AGNO, tamamlanan AKTS, sınıf
- `src/NotSistemi/Devamsizlik.cs`: devamsızlıktan kalma

```
dotnet build src/NotSistemi
```

Örnek:

```csharp
using NotSistemi;

var puan = NotHesaplayici.DonemPuani(vize: 60, final: 75);   // 69
var harf = NotHesaplayici.HarfNotu(puan);                     // "DC"

var ogrenci = new Ogrenci("2030123", "Ayşe Yılmaz");
ogrenci.DersEkle(new DersKaydi("BLM101", 6, harf, 1));
Console.WriteLine(ogrenci.Agno());
```
