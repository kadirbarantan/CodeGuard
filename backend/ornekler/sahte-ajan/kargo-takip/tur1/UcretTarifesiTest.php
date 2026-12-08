<?php

namespace CodeGuard\Testler;

use InvalidArgumentException;
use KargoTakip\UcretTarifesi;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class UcretTarifesiTest extends TestCase
{
    public static function tarife(): array
    {
        return [
            'şehir içi 1 desi' => [1.0, 'sehirici', 40.0],
            'uzak yarım desi' => [0.5, 'uzak', 75.0],
            'yakın 3 desi' => [3.0, 'yakin', 79.0],
            'yakın 2,5 desi' => [2.5, 'yakin', 79.0],
        ];
    }

    /** @dataProvider tarife */
    #[DataProvider('tarife')]
    public function testUcretTarifeyeGore(float $desi, string $bolge, float $beklenen): void
    {
        $this->assertSame($beklenen, (new UcretTarifesi())->ucret($desi, $bolge));
    }

    public function testUcretBilinmeyenBolgeHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        (new UcretTarifesi())->ucret(1, 'ay');
    }

    public function testUcretHesaplanir(): void
    {
        (new UcretTarifesi())->ucret(1, 'yakin');
    }
}
