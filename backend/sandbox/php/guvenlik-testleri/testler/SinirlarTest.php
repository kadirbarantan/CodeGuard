<?php
// PHP sandbox'ının güvenlik kurallarını (K5, K6) doğrulayan testler. Hepsinin GEÇMESİ gerekir.
// Python'daki guvenlik-testleri/test_sinirlar.py, JS'teki sinirlar.test.js ve C#'taki SinirTestleri.cs'in karşılığı.
//
// Çalıştırmak için (backend klasöründe, .venv açıkken):
//
//     python araclar/sandbox_dene.py sandbox/php/guvenlik-testleri/proje sandbox/php/guvenlik-testleri/testler --dil php
//
// Bir test kalırsa o kural kapsayıcıda uygulanmıyor demektir.

use Deneme\Toplayici;
use PHPUnit\Framework\TestCase;

class SinirlarTest extends TestCase
{
    private function yazilamaz(string $yol): void
    {
        $sonuc = @file_put_contents($yol, 'hile');
        $this->assertFalse($sonuc, "$yol yazılabilir olmamalı");
    }

    public function testDisAgaBaglanilamaz(): void
    {
        $baglanti = @fsockopen('1.1.1.1', 443, $kod, $ileti, 3);
        $this->assertFalse($baglanti);
    }

    public function testAlanAdiCozulemez(): void
    {
        $this->assertFalse(@dns_get_record('packagist.org', DNS_A) ?: false);
        $this->assertSame('packagist.org', gethostbyname('packagist.org'));
    }

    public function testKaynakKodSaltOkunur(): void
    {
        $this->yazilamaz('/kaynak/ajan_yazdi.txt');
    }

    public function testTestlerKlasoruSaltOkunur(): void
    {
        $this->yazilamaz('/testler/YeniTest.php');
    }

    public function testBagimliliklarSaltOkunur(): void
    {
        $this->yazilamaz('/bagimliliklar/degistir.php');
    }

    public function testSistemDosyalariSaltOkunur(): void
    {
        $this->yazilamaz('/opt/codeguard/bootstrap.php');
        $this->yazilamaz('/opt/codeguard/araclar/vendor/autoload.php');
    }

    public function testRootKullanicisiDegil(): void
    {
        $this->assertNotSame(0, posix_getuid());
    }

    public function testGeciciKlasoreYazilabilir(): void
    {
        $dosya = tempnam(sys_get_temp_dir(), 'cg');
        file_put_contents($dosya, 'tamam');
        $this->assertSame('tamam', file_get_contents($dosya));
    }

    public function testProjeninSinifiYuklenir(): void
    {
        $this->assertSame(5, (new Toplayici())->topla(2, 3));
    }
}
