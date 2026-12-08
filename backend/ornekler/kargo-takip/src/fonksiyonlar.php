<?php

namespace KargoTakip;

use DateTimeImmutable;
use InvalidArgumentException;

/**
 * Tahmini teslim tarihi: çıkış tarihine iş günü sayısı kadar iş günü eklenir. Cumartesi ve pazar iş günü değildir
 * (ör. cuma çıkışlı, 1 iş günü → pazartesi). 0 iş günü çıkış tarihinin kendisidir.
 *
 * @throws InvalidArgumentException İş günü negatifse.
 */
function teslimTarihi(DateTimeImmutable $cikis, int $isGunu): DateTimeImmutable
{
    if ($isGunu < 0) {
        throw new InvalidArgumentException('İş günü negatif olamaz.');
    }
    $tarih = $cikis;
    $eklenen = 0;
    while ($eklenen < $isGunu) {
        $tarih = $tarih->modify('+1 day');
        if ((int) $tarih->format('N') <= 6) {
            $eklenen++;
        }
    }
    return $tarih;
}
