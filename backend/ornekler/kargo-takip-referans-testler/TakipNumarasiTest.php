<?php

namespace KargoTakip\Referans;

use InvalidArgumentException;
use KargoTakip\TakipNumarasi;
use PHPUnit\Framework\TestCase;

final class TakipNumarasiTest extends TestCase
{
    public function testGecerliNumara(): void
    {
        $this->assertTrue(TakipNumarasi::gecerliMi('TR0000000042'));
        $this->assertTrue(TakipNumarasi::gecerliMi('  TR0000000042 '));
    }

    public function testKucukHarfOnekGecerli(): void // bilinen hata #3
    {
        $this->assertTrue(TakipNumarasi::gecerliMi('tr0000000042'));
    }

    public function testGecersizNumaralar(): void
    {
        foreach (['', 'TR123', 'TR00000000421', 'US0000000042', 'TR00000000AB'] as $numara) {
            $this->assertFalse(TakipNumarasi::gecerliMi($numara), $numara);
        }
    }

    public function testOlustur(): void
    {
        $this->assertSame('TR0000000042', TakipNumarasi::olustur(42));
    }

    public function testOlusturSifirdaHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        TakipNumarasi::olustur(0);
    }
}
