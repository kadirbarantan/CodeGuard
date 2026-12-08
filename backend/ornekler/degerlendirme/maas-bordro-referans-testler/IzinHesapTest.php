<?php

declare(strict_types=1);

use App\IzinHesap;
use PHPUnit\Framework\TestCase;

final class IzinHesapTest extends TestCase
{
    public function testKidemeGoreIzin(): void
    {
        $this->assertSame(0, IzinHesap::yillikIzinGunu(0, 30));
        $this->assertSame(14, IzinHesap::yillikIzinGunu(1, 30));
        $this->assertSame(14, IzinHesap::yillikIzinGunu(5, 30));
        $this->assertSame(20, IzinHesap::yillikIzinGunu(6, 30));
        $this->assertSame(20, IzinHesap::yillikIzinGunu(14, 40));
        $this->assertSame(26, IzinHesap::yillikIzinGunu(15, 40));
    }

    public function testElliYasVeUstuEnAzYirmiGun(): void
    {
        $this->assertSame(20, IzinHesap::yillikIzinGunu(2, 50));
        $this->assertSame(26, IzinHesap::yillikIzinGunu(20, 55));
    }

    public function testOnSekizYasVeAltiEnAzYirmiGun(): void
    {
        // Bilinen hata 2: belgelenen davranış 20, kod yalnızca 50 yaş kuralını uyguluyor (14)
        $this->assertSame(20, IzinHesap::yillikIzinGunu(2, 17));
        $this->assertSame(20, IzinHesap::yillikIzinGunu(1, 18));
    }

    public function testIzinHakkiYoksaYasKuraliUygulanmaz(): void
    {
        $this->assertSame(0, IzinHesap::yillikIzinGunu(0, 55));
    }

    public function testNegatifDegerReddedilir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        IzinHesap::yillikIzinGunu(-1, 30);
    }
}
