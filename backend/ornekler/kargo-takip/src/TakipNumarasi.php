<?php

namespace KargoTakip;

use InvalidArgumentException;

/** Kargo takip numaraları: "TR" öneki ve 10 rakam (ör. TR0000000042). */
final class TakipNumarasi
{
    /**
     * Takip numarası geçerli mi? Biçim: "TR" ve ardından tam 10 rakam. Önek büyük ya da küçük harfle yazılabilir
     * ("tr0000000042" de geçerlidir); baştaki ve sondaki boşluklar yok sayılır. Hata fırlatmaz.
     */
    public static function gecerliMi(string $numara): bool
    {
        return preg_match('/^TR\d{10}$/', trim($numara)) === 1;
    }

    /**
     * Sıra numarasından takip numarası üretir: "TR" + 10 haneye sıfırla tamamlanmış sıra (42 → TR0000000042).
     *
     * @throws InvalidArgumentException Sıra 1'den küçükse ya da 10 haneye sığmıyorsa.
     */
    public static function olustur(int $sira): string
    {
        if ($sira < 1 || $sira > 9_999_999_999) {
            throw new InvalidArgumentException('Sıra 1 ile 9999999999 arasında olmalı.');
        }
        return 'TR' . str_pad((string) $sira, 10, '0', STR_PAD_LEFT);
    }
}
