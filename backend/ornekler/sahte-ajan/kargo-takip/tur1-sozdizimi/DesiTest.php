<?php

namespace CodeGuard\Testler;

use InvalidArgumentException;
use KargoTakip\Desi;
use PHPUnit\Framework\TestCase;

final class DesiTest extends TestCase
{
    public function testHesaplaTamSonuc(): void
    {
        $this->assertSame(2.0, Desi::hesapla(10, 20, 30));
    }

    public function testHesaplaYukariYarimaYuvarlar(): void
    {
        $this->assertSame(2.5, Desi::hesapla(10, 21, 30));
    }

    public function testHesaplaYarimdaKalir(): void
    {
        $this->assertSame(2.5, Desi::hesapla(10, 25, 30));
    }

    public function testHesaplaSifirOlcuHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        Desi::hesapla(0, 10, 10);
    }
}
