<?php

namespace KargoTakip;

use InvalidArgumentException;

/** Hacimsel ağırlık (desi) hesabı. */
final class Desi
{
    /**
     * Hacimsel desi: en × boy × yükseklik / 3000 (ölçüler santimetre). Sonuç yukarı doğru en yakın 0,5'e yuvarlanır
     * (ör. 2,1 → 2,5; 2,5 → 2,5; 2,6 → 3).
     *
     * @throws InvalidArgumentException Ölçülerden biri 0 ya da negatifse.
     */
    public static function hesapla(float $en, float $boy, float $yukseklik): float
    {
        if ($en <= 0 || $boy <= 0 || $yukseklik <= 0) {
            throw new InvalidArgumentException('Ölçüler pozitif olmalı.');
        }
        $ham = $en * $boy * $yukseklik / 3000;
        return round($ham * 2) / 2;
    }
}
