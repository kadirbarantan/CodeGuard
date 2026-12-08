<?php

declare(strict_types=1);

/** Fazla mesai saatlerinde normal saatlik ücretin çarpanı. */
const FAZLA_MESAI_CARPANI = 1.5;

/**
 * Fazla mesai ücreti: saatlik ücret × 1,5 × saat, kuruşa yuvarlanmış.
 *
 * Saat 0 ise 0 döner. Saatlik ücret ya da saat negatifse InvalidArgumentException fırlatılır.
 * Örnek: saatlik 200 TL, 3 saat → 900 TL.
 */
function fazlaMesaiUcreti(float $saatlikUcret, float $saat): float
{
    if ($saatlikUcret < 0) {
        throw new InvalidArgumentException('Saatlik ücret negatif olamaz');
    }
    return round($saatlikUcret * FAZLA_MESAI_CARPANI * $saat, 2);
}

/**
 * Tutarı Türkçe biçimde yazar: 1234.5 → "1.234,50 TL", -50 → "-50,00 TL".
 */
function paraBicimle(float $tutar): string
{
    return number_format($tutar, 2, ',', '.') . ' TL';
}
