<?php

declare(strict_types=1);

namespace App;

use DateTimeImmutable;
use InvalidArgumentException;

/**
 * Bir çalışan: adı, aylık brüt maaşı, işe başlama ve doğum tarihi.
 */
final class Calisan
{
    /**
     * @throws InvalidArgumentException Ad boşsa ya da brüt maaş 0 veya negatifse.
     */
    public function __construct(
        public readonly string $ad,
        public readonly float $brutMaas,
        public readonly DateTimeImmutable $baslamaTarihi,
        public readonly DateTimeImmutable $dogumTarihi,
    ) {
        if (trim($ad) === '') {
            throw new InvalidArgumentException('Ad boş olamaz');
        }
        if ($brutMaas <= 0) {
            throw new InvalidArgumentException('Brüt maaş pozitif olmalı');
        }
    }

    /**
     * Tamamlanan kıdem yılı: işe başlama tarihinden bugüne kadar dolan tam yıl sayısı.
     *
     * Yıl dönümü gelmeden yıl dolmuş sayılmaz: 2026-03-01'de başlayan çalışan
     * 2030-02-28'de 3 yıllık, 2030-03-01'de 4 yıllıktır. Bugün başlama tarihinden önceyse 0.
     */
    public function kidemYili(DateTimeImmutable $bugun): int
    {
        if ($bugun < $this->baslamaTarihi) {
            return 0;
        }
        $gun = (int) $this->baslamaTarihi->diff($bugun)->days;
        return intdiv($gun, 365);
    }

    /**
     * Bugünkü yaşı: doğum gününden bu yana dolan tam yıl sayısı.
     */
    public function yas(DateTimeImmutable $bugun): int
    {
        return $this->dogumTarihi->diff($bugun)->y;
    }
}
