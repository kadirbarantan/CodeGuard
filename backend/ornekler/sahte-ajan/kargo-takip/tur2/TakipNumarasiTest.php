<?php

namespace CodeGuard\Testler;

use InvalidArgumentException;
use KargoTakip\TakipNumarasi;
use PHPUnit\Framework\TestCase;

final class TakipNumarasiTest extends TestCase
{
    public function testGecerliMiDogruBicim(): void
    {
        $this->assertTrue(TakipNumarasi::gecerliMi('TR0000000042'));
        $this->assertTrue(TakipNumarasi::gecerliMi(' TR0000000042  '));
    }

    public function testGecerliMiKucukHarfOnekiKabulEder(): void
    {
        $this->assertTrue(TakipNumarasi::gecerliMi('tr0000000042'));
    }

    public function testGecerliMiYanlisBicimler(): void
    {
        foreach (['', 'TR123', 'US0000000042', 'TR00000000AB'] as $numara) {
            $this->assertFalse(TakipNumarasi::gecerliMi($numara), $numara);
        }
    }

    public function testOlusturSifirlaTamamlar(): void
    {
        $this->assertSame('TR0000000042', TakipNumarasi::olustur(42));
    }

    public function testOlusturSifirdaHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        TakipNumarasi::olustur(0);
    }
}
