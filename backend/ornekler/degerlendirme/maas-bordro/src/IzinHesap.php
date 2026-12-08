<?php

declare(strict_types=1);

namespace App;

use InvalidArgumentException;

/**
 * Yıllık ücretli izin hesabı.
 */
final class IzinHesap
{
    /**
     * Yıllık izin günü sayısı.
     *
     * Kıdeme göre:
     * - 1 yıldan az: 0 gün (izin hakkı yok);
     * - 1 ile 5 yıl arası (5 dahil): 14 gün;
     * - 5 yıldan fazla, 15 yıldan az: 20 gün;
     * - 15 yıl ve fazlası: 26 gün.
     *
     * 18 yaş ve altındaki ya da 50 yaş ve üstündeki çalışana, izin hakkı varsa,
     * en az 20 gün verilir (17 yaşında, 2 yıllık çalışan 20 gün alır).
     *
     * @throws InvalidArgumentException Kıdem ya da yaş negatifse.
     */
    public static function yillikIzinGunu(int $kidemYili, int $yas): int
    {
        if ($kidemYili < 0 || $yas < 0) {
            throw new InvalidArgumentException('Kıdem ve yaş negatif olamaz');
        }
        if ($kidemYili < 1) {
            return 0;
        }
        if ($kidemYili <= 5) {
            $gun = 14;
        } elseif ($kidemYili < 15) {
            $gun = 20;
        } else {
            $gun = 26;
        }
        if ($yas >= 50) {
            $gun = max($gun, 20);
        }
        return $gun;
    }
}
