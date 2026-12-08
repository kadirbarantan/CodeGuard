<?php

declare(strict_types=1);

namespace App;

use InvalidArgumentException;

/**
 * Aylık bordro hesabı. Oranlar ve dilimler örnektir.
 */
final class Bordro
{
    public const SGK_ORANI = 0.14;
    public const ISSIZLIK_ORANI = 0.01;
    public const DAMGA_ORANI = 0.00759;

    /** Gelir vergisi dilimleri: [dilimin üst sınırı (TL), oran]. Son dilimin üst sınırı yoktur. */
    public const VERGI_DILIMLERI = [
        [20000.0, 0.15],
        [50000.0, 0.20],
        [INF, 0.27],
    ];

    /**
     * Aylık gelir vergisi, dilimli (artan oranlı) hesaplanır ve kuruşa yuvarlanır.
     *
     * Matrahın her dilime düşen kısmı o dilimin oranıyla vergilendirilir:
     * 0–20.000 TL %15, 20.000–50.000 TL %20, 50.000 TL üstü %27.
     * Örnek: 30.000 TL matrah için 20.000 × 0,15 + 10.000 × 0,20 = 5.000 TL.
     *
     * @throws InvalidArgumentException Matrah negatifse.
     */
    public function gelirVergisi(float $matrah): float
    {
        if ($matrah < 0) {
            throw new InvalidArgumentException('Matrah negatif olamaz');
        }
        foreach (self::VERGI_DILIMLERI as [$ust, $oran]) {
            if ($matrah <= $ust) {
                return round($matrah * $oran, 2);
            }
        }
        return 0.0;
    }

    /**
     * Brüt maaştan net maaşı hesaplar. Bütün tutarlar kuruşa yuvarlanır.
     *
     * - SGK primi: brütün %14'ü; işsizlik sigortası: brütün %1'i.
     * - Gelir vergisi matrahı: brüt − SGK − işsizlik; vergi {@see gelirVergisi} ile.
     * - Damga vergisi: brüt maaşın binde 7,59'u (matrahın değil).
     * - Net: brüt − SGK − işsizlik − gelir vergisi − damga vergisi.
     *
     * Örnek: 20.000 TL brüt → SGK 2.800, işsizlik 200, gelir vergisi 2.550, damga 151,80, net 14.298,20.
     *
     * @return array{sgk: float, issizlik: float, gelirVergisi: float, damga: float, net: float}
     * @throws InvalidArgumentException Brüt maaş 0 ya da negatifse.
     */
    public function netMaas(float $brut): array
    {
        if ($brut <= 0) {
            throw new InvalidArgumentException('Brüt maaş pozitif olmalı');
        }
        $sgk = round($brut * self::SGK_ORANI, 2);
        $issizlik = round($brut * self::ISSIZLIK_ORANI, 2);
        $matrah = $brut - $sgk - $issizlik;
        $gelirVergisi = $this->gelirVergisi($matrah);
        $damga = round($matrah * self::DAMGA_ORANI, 2);
        $net = round($brut - $sgk - $issizlik - $gelirVergisi - $damga, 2);

        return [
            'sgk' => $sgk,
            'issizlik' => $issizlik,
            'gelirVergisi' => $gelirVergisi,
            'damga' => $damga,
            'net' => $net,
        ];
    }
}
