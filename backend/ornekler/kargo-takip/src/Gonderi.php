<?php

namespace KargoTakip;

use LogicException;

/** Bir gönderinin durumu: hazirlaniyor → yolda → dagitimda → teslim; ayrıca iptal. */
final class Gonderi
{
    private const SIRA = ['hazirlaniyor', 'yolda', 'dagitimda', 'teslim'];

    private string $durum = 'hazirlaniyor';

    public function __construct(private readonly string $takipNo)
    {
    }

    public function takipNo(): string
    {
        return $this->takipNo;
    }

    /** Gönderinin şu anki durumu ("hazirlaniyor", "yolda", "dagitimda", "teslim" ya da "iptal"). */
    public function durum(): string
    {
        return $this->durum;
    }

    /**
     * Gönderiyi bir sonraki duruma geçirir ve yeni durumu döndürür.
     *
     * @throws LogicException Gönderi teslim edildiyse ya da iptal edildiyse.
     */
    public function ilerle(): string
    {
        $sira = array_search($this->durum, self::SIRA, true);
        if ($sira === false || $this->durum === 'teslim') {
            throw new LogicException("Gönderi ilerletilemez: {$this->durum}");
        }
        $this->durum = self::SIRA[$sira + 1];
        return $this->durum;
    }

    /**
     * Gönderiyi iptal eder. Yalnızca hazırlanırken ya da yoldayken iptal edilebilir; dağıtımdaki, teslim edilmiş ya da
     * zaten iptal edilmiş gönderi için LogicException fırlatır ve durum değişmez.
     */
    public function iptal(): void
    {
        if (!in_array($this->durum, ['hazirlaniyor', 'yolda', 'dagitimda'], true)) {
            throw new LogicException("Gönderi iptal edilemez: {$this->durum}");
        }
        $this->durum = 'iptal';
    }
}
