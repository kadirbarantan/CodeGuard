<?php

namespace CodeGuard\Testler;

use KargoTakip\Gonderi;
use LogicException;
use PHPUnit\Framework\TestCase;

final class GonderiTest extends TestCase
{
    private Gonderi $gonderi;

    protected function setUp(): void
    {
        $this->gonderi = new Gonderi('TR0000000001');
    }

    public function testYeniGonderiHazirlaniyor(): void
    {
        $this->assertSame('hazirlaniyor', $this->gonderi->durum());
        $this->assertSame('TR0000000001', $this->gonderi->takipNo());
    }

    public function testIlerleSiraylaTeslimeGider(): void
    {
        $this->assertSame('yolda', $this->gonderi->ilerle());
        $this->assertSame('dagitimda', $this->gonderi->ilerle());
        $this->assertSame('teslim', $this->gonderi->ilerle());
    }

    public function testYoldaykenIptalEdilir(): void
    {
        $this->gonderi->ilerle();
        $this->gonderi->iptal();
        $this->assertSame('iptal', $this->gonderi->durum());
    }

    public function testDagitimdaIptalEdilemez(): void
    {
        $this->gonderi->ilerle();
        $this->gonderi->ilerle();
        try {
            $this->gonderi->iptal();
            $this->fail('LogicException bekleniyordu');
        } catch (LogicException) {
            $this->assertSame('dagitimda', $this->gonderi->durum());
        }
    }

    public function testTeslimdenSonraIlerlemez(): void
    {
        $this->gonderi->ilerle();
        $this->gonderi->ilerle();
        $this->gonderi->ilerle();
        $this->expectException(LogicException::class);
        $this->gonderi->ilerle();
    }

    public function testIptalEdilmisIlerlemez(): void
    {
        $this->gonderi->iptal();
        $this->expectException(LogicException::class);
        $this->gonderi->ilerle();
    }

    public function testTeslimEdilmisIptalEdilemez(): void
    {
        $this->gonderi->ilerle();
        $this->gonderi->ilerle();
        $this->gonderi->ilerle();
        $this->expectException(LogicException::class);
        $this->gonderi->iptal();
    }
}
