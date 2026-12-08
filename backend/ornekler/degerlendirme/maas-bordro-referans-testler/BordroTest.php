<?php

declare(strict_types=1);

use App\Bordro;
use PHPUnit\Framework\TestCase;

final class BordroTest extends TestCase
{
    public function testIlkDilimdeGelirVergisi(): void
    {
        $bordro = new Bordro();
        $this->assertSame(0.0, $bordro->gelirVergisi(0.0));
        $this->assertSame(1500.0, $bordro->gelirVergisi(10000.0));
        $this->assertSame(3000.0, $bordro->gelirVergisi(20000.0));
    }

    public function testGelirVergisiDilimliHesaplanir(): void
    {
        // Bilinen hata 3: belgelenen davranış 5.000 ve 11.700, kod matrahın tamamına üst dilimin oranını uyguluyor (6.000 ve 16.200)
        $bordro = new Bordro();
        $this->assertSame(5000.0, $bordro->gelirVergisi(30000.0));
        $this->assertSame(11700.0, $bordro->gelirVergisi(60000.0));
    }

    public function testNegatifMatrahReddedilir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        (new Bordro())->gelirVergisi(-1.0);
    }

    public function testNetMaasKesintileri(): void
    {
        $sonuc = (new Bordro())->netMaas(10000.0);
        $this->assertSame(1400.0, $sonuc['sgk']);
        $this->assertSame(100.0, $sonuc['issizlik']);
        $this->assertSame(1275.0, $sonuc['gelirVergisi']);
    }

    public function testDamgaVergisiBrutUzerindenHesaplanir(): void
    {
        // Bilinen hata 4: belgelenen davranış damga 151,80 ve net 14.298,20; kod damgayı matrahtan alıyor (129,03 ve 14.320,97)
        $sonuc = (new Bordro())->netMaas(20000.0);
        $this->assertSame(151.8, $sonuc['damga']);
        $this->assertSame(14298.2, $sonuc['net']);
    }

    public function testSifirBrutReddedilir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        (new Bordro())->netMaas(0.0);
    }
}
