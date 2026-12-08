<?php
// Güvenlik testlerinin bağlandığı en küçük proje (sandbox'ın bir PHP projesini yükleyip ölçebildiğini de gösterir).

namespace Deneme;

class Toplayici
{
    public function topla(int $a, int $b): int
    {
        return $a + $b;
    }
}
