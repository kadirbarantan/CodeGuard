<?php

namespace KargoTakip\Referans;

use InvalidArgumentException;
use KargoTakip\UcretTarifesi;
use PHPUnit\Framework\TestCase;

final class UcretTarifesiTest extends TestCase
{
    public function testBirDesiyeKadarTaban(): void
    {
        $this->assertSame(40.0, (new UcretTarifesi())->ucret(1, 'sehirici'));
        $this->assertSame(75.0, (new UcretTarifesi())->ucret(0.5, 'uzak'));
    }

    public function testTamDesiler(): void
    {
        $this->assertSame(79.0, (new UcretTarifesi())->ucret(3, 'yakin'));
    }

    public function testBaslamisDesiSayilir(): void // bilinen hata #2
    {
        $this->assertSame(79.0, (new UcretTarifesi())->ucret(2.5, 'yakin'));
    }

    public function testBilinmeyenBolgeHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        (new UcretTarifesi())->ucret(1, 'ay');
    }

    public function testSifirDesiHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        (new UcretTarifesi())->ucret(0, 'yakin');
    }
}
