<?php
// kargo-takip referans testleri: yalnızca bilinen hataların testleri kalmalı (bkz. ../README.md).

namespace KargoTakip\Referans;

use InvalidArgumentException;
use KargoTakip\Desi;
use PHPUnit\Framework\TestCase;

final class DesiTest extends TestCase
{
    public function testTamSonuc(): void
    {
        $this->assertSame(2.0, Desi::hesapla(10, 20, 30));
    }

    public function testYarimdaKalir(): void
    {
        $this->assertSame(2.5, Desi::hesapla(10, 25, 30));
    }

    public function testYukariYuvarlanir(): void // bilinen hata #1
    {
        $this->assertSame(2.5, Desi::hesapla(10, 21, 30));
    }

    public function testSifirOlcuHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        Desi::hesapla(0, 10, 10);
    }
}
