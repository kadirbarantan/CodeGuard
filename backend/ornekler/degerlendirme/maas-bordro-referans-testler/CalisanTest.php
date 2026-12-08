<?php

declare(strict_types=1);

use App\Calisan;
use PHPUnit\Framework\TestCase;

final class CalisanTest extends TestCase
{
    private function calisan(string $baslama = '2026-03-01', string $dogum = '1995-06-15'): Calisan
    {
        return new Calisan('Ayşe Yılmaz', 30000.0, new DateTimeImmutable($baslama), new DateTimeImmutable($dogum));
    }

    public function testBosAdReddedilir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        new Calisan('  ', 30000.0, new DateTimeImmutable('2026-03-01'), new DateTimeImmutable('1995-06-15'));
    }

    public function testSifirMaasReddedilir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        new Calisan('Ayşe', 0.0, new DateTimeImmutable('2026-03-01'), new DateTimeImmutable('1995-06-15'));
    }

    public function testYilDonumundeKidemArtar(): void
    {
        $this->assertSame(4, $this->calisan()->kidemYili(new DateTimeImmutable('2030-03-01')));
        $this->assertSame(1, $this->calisan()->kidemYili(new DateTimeImmutable('2027-03-01')));
    }

    public function testIlkYilDolmadanKidemSifir(): void
    {
        $this->assertSame(0, $this->calisan()->kidemYili(new DateTimeImmutable('2026-12-31')));
    }

    public function testBaslamadanOnceKidemSifir(): void
    {
        $this->assertSame(0, $this->calisan()->kidemYili(new DateTimeImmutable('2025-01-01')));
    }

    public function testYilDonumundenBirGunOnceKidemDolmaz(): void
    {
        // Bilinen hata 1: belgelenen davranış 3, kod gün sayısını 365'e bölüyor ve artık yıl yüzünden 4 buluyor
        $this->assertSame(3, $this->calisan()->kidemYili(new DateTimeImmutable('2030-02-28')));
    }

    public function testYas(): void
    {
        $calisan = $this->calisan();
        $this->assertSame(34, $calisan->yas(new DateTimeImmutable('2030-06-14')));
        $this->assertSame(35, $calisan->yas(new DateTimeImmutable('2030-06-15')));
    }
}
