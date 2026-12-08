<?php

namespace CodeGuard\Testler;

use DateTimeImmutable;
use InvalidArgumentException;
use PHPUnit\Framework\TestCase;

use function KargoTakip\teslimTarihi;

final class TeslimTarihiTest extends TestCase
{
    public function testHaftaIciIkiIsGunu(): void
    {
        $this->assertSame('2026-12-10', teslimTarihi(new DateTimeImmutable('2026-12-08'), 2)->format('Y-m-d'));
    }

    public function testCumaArtiBirIsGunuPazartesi(): void
    {
        $this->assertSame('2026-12-14', teslimTarihi(new DateTimeImmutable('2026-12-11'), 1)->format('Y-m-d'));
    }

    public function testSifirIsGunuAyniGun(): void
    {
        $this->assertSame('2026-12-08', teslimTarihi(new DateTimeImmutable('2026-12-08'), 0)->format('Y-m-d'));
    }

    public function testNegatifIsGunuHataVerir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        teslimTarihi(new DateTimeImmutable('2026-12-08'), -1);
    }
}
