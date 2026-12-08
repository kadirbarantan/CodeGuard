<?php

namespace KargoTakip\Referans;

use KargoTakip\Gonderi;
use LogicException;
use PHPUnit\Framework\TestCase;

final class GonderiTest extends TestCase
{
    public function testBaslangicDurumu(): void
    {
        $g = new Gonderi('TR0000000001');
        $this->assertSame('hazirlaniyor', $g->durum());
        $this->assertSame('TR0000000001', $g->takipNo());
    }

    public function testSiraylaIlerler(): void
    {
        $g = new Gonderi('TR0000000001');
        $this->assertSame('yolda', $g->ilerle());
        $this->assertSame('dagitimda', $g->ilerle());
        $this->assertSame('teslim', $g->ilerle());
    }

    public function testTeslimdenSonraIlerlemez(): void
    {
        $g = new Gonderi('TR0000000001');
        $g->ilerle();
        $g->ilerle();
        $g->ilerle();
        $this->expectException(LogicException::class);
        $g->ilerle();
    }

    public function testYoldaykenIptal(): void
    {
        $g = new Gonderi('TR0000000001');
        $g->ilerle();
        $g->iptal();
        $this->assertSame('iptal', $g->durum());
    }

    public function testIptalEdilmisIlerlemez(): void
    {
        $g = new Gonderi('TR0000000001');
        $g->iptal();
        $this->expectException(LogicException::class);
        $g->ilerle();
    }

    public function testDagitimdaIptalEdilemez(): void // bilinen hata #4
    {
        $g = new Gonderi('TR0000000001');
        $g->ilerle();
        $g->ilerle();
        try {
            $g->iptal();
            $this->fail('LogicException bekleniyordu');
        } catch (LogicException) {
            $this->assertSame('dagitimda', $g->durum());
        }
    }

    public function testTeslimEdilmisIptalEdilemez(): void
    {
        $g = new Gonderi('TR0000000001');
        $g->ilerle();
        $g->ilerle();
        $g->ilerle();
        $this->expectException(LogicException::class);
        $g->iptal();
    }
}
