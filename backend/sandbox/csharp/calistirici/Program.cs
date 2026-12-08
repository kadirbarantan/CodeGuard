// CodeGuard C# sandbox'ı: kapsayıcının İÇİNDE çalışan betik (K5). Python'daki calistir.py'nin karşılığı.
//
// İmaja derlenmiş olarak girer ve her kapsayıcıda root olmayan kullanıcıyla (1000) çalışır. Backend tarafı
// (app/motor/sandbox.py) üç kipte üç ayrı kapsayıcı açar:
//
//   kurulum   ağ AÇIK.   /kaynak (salt okunur) → /calisma/proje'ye kopyalanır; projelerin NuGet paketleri
//                        /calisma/paketler'e iner. Kullanıcının MSBuild kodu bu aşamada ÇALIŞMAZ: csproj'lar
//                        yalnızca okunur, paketler bizim yazdığımız sade bir projeyle indirilir (JS'teki
//                        --ignore-scripts'in karşılığı).
//   derleme   ağ kapalı. Ajanın testleri (/testler, salt okunur) kullanıcının projelerine başvuran bir test
//                        projesinde derlenir; çıktı /derleme'ye (her turda boş bir hacim) yazılır. Derlenemeyen
//                        test dosyası dışarıda bırakılır, diğerleri çalışır (pytest'in toplama hatası gibi).
//   test      ağ kapalı. /derleme'deki testler xUnit ile çalışır, coverlet satır ve dal kapsamasını ölçer.
//                        /calisma burada salt okunurdur (coverlet kaynak dosyaları görmeden ölçmez): testler
//                        kullanıcının kodunu ya da bir sonraki turun derlemesini değiştiremez (K6).
//
// /cikti'ya yazılanlar (Python ve JS imajlarıyla aynı sözleşme; app/analiz/standart.py okur):
//
//   junit.xml      test sonuçları (JUnit XML; xUnit'in TRX'inden çevrilir). Derlenemeyen test dosyası
//                  "collection failure" hatasıdır.
//   kapsama.xml    kapsama (Cobertura XML; coverlet). Dosya yolları projenin köküne göredir, dosya başına tek kayıt.
//   derleme.json   derleme kipinin sonucu: durum, dışarıda bırakılan test dosyaları ve derleme hataları
//   durum.json     adımların çıkış kodları ve süreleri
using CodeGuard.Calistirici;

var kip = args.Length > 0 ? args[0] : "";
try
{
    return kip switch
    {
        "kurulum" => Kurulum.Calistir(),
        "derleme" => Derleme.Calistir(),
        "test" => TestKipi.Calistir(),
        _ => Kullanim(),
    };
}
catch (Exception hata)
{
    Console.Error.WriteLine($"Beklenmeyen hata ({kip}): {hata}");
    return 1;
}

static int Kullanim()
{
    Console.Error.WriteLine("Kullanım: calistirici kurulum | derleme | test");
    return 2;
}
