<?php

namespace KargoTakip;

use InvalidArgumentException;

/** Bölgeye ve desiye göre gönderi ücreti. */
final class UcretTarifesi
{
    /** Bölgelerin taban ücretleri (TL); taban ücret 1 desiye kadar olan gönderiyi kapsar. */
    private const TABAN = ['sehirici' => 40.0, 'yakin' => 55.0, 'uzak' => 75.0];

    /** 1 desiyi aşan her başlamış desi için eklenen ücret (TL). */
    private const DESI_BASINA = 12.0;

    /**
     * Gönderi ücreti: bölgenin taban ücreti; desi 1'i aşıyorsa aşan her başlamış desi için 12 TL eklenir
     * (ör. yakın bölge, 2,5 desi: 55 + 2 × 12 = 79 TL).
     *
     * @param string $bolge "sehirici", "yakin" ya da "uzak"
     * @throws InvalidArgumentException Bölge bilinmiyorsa ya da desi 0 veya negatifse.
     */
    public function ucret(float $desi, string $bolge): float
    {
        if (!isset(self::TABAN[$bolge])) {
            throw new InvalidArgumentException("Bilinmeyen bölge: $bolge");
        }
        if ($desi <= 0) {
            throw new InvalidArgumentException('Desi pozitif olmalı.');
        }
        $ek = $desi > 1 ? floor($desi - 1) * self::DESI_BASINA : 0.0;
        return self::TABAN[$bolge] + $ek;
    }
}
