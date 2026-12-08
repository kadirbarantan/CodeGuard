# maas-bordro

Maaş bordrosu, kıdem, yıllık izin ve fazla mesai hesapları yapan küçük bir PHP (8.2+) kütüphanesi. Vergi oranları ve dilimler örnektir, gerçek mevzuatı yansıtmaz.

- `src/Calisan.php`: çalışan, kıdem ve yaş
- `src/Bordro.php`: kesintiler, gelir vergisi ve net maaş
- `src/IzinHesap.php`: yıllık izin günü
- `src/yardimci.php`: fazla mesai ücreti, para biçimi

```
composer install
```

Örnek:

```php
use App\Bordro;
use App\Calisan;

$calisan = new Calisan('Ayşe Yılmaz', 30000.0, new DateTimeImmutable('2024-03-01'), new DateTimeImmutable('1995-06-15'));
print_r((new Bordro())->netMaas($calisan->brutMaas));
echo paraBicimle(1234.5); // 1.234,50 TL
```
