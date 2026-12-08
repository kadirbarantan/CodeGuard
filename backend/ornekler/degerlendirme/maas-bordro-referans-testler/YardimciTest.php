<?php

declare(strict_types=1);

use PHPUnit\Framework\TestCase;

final class YardimciTest extends TestCase
{
    public function testFazlaMesaiUcreti(): void
    {
        $this->assertSame(900.0, fazlaMesaiUcreti(200.0, 3.0));
        $this->assertSame(0.0, fazlaMesaiUcreti(200.0, 0.0));
        $this->assertSame(281.25, fazlaMesaiUcreti(125.0, 1.5));
    }

    public function testNegatifSaatlikUcretReddedilir(): void
    {
        $this->expectException(InvalidArgumentException::class);
        fazlaMesaiUcreti(-1.0, 2.0);
    }

    public function testNegatifSaatReddedilir(): void
    {
        // Bilinen hata 5: belgelenen davranış InvalidArgumentException, kod saati denetlemiyor ve -600 döndürüyor
        $this->expectException(InvalidArgumentException::class);
        fazlaMesaiUcreti(200.0, -2.0);
    }

    public function testParaBicimle(): void
    {
        $this->assertSame('1.234,50 TL', paraBicimle(1234.5));
        $this->assertSame('-50,00 TL', paraBicimle(-50.0));
    }
}
