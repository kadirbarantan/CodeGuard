# kargo-takip

Küçük bir kargo kütüphanesi (PHP 8.2+, Composer, PSR-4). Arayüzü ve dış paketi yok; davranışlar PHPDoc (`/** */`)
belgelerinde.

- `Desi`: hacimsel desi hesabı.
- `UcretTarifesi`: bölgeye ve desiye göre ücret.
- `TakipNumarasi`: takip numarası doğrulama ve üretme.
- `Gonderi`: gönderinin durumu (hazırlanıyor → yolda → dağıtımda → teslim) ve iptal.
- `fonksiyonlar.php`: `teslimTarihi()` (iş günü hesabı; sınıf değil, düz fonksiyon).
