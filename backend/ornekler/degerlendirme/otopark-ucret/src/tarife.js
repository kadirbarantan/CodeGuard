'use strict';

const { baslayanSaat } = require('./sure');

/** Araç türüne göre saatlik ücret ve günlük tavan (TL). */
const TARIFELER = {
  otomobil: { saatlik: 40, gunlukTavan: 300 },
  motosiklet: { saatlik: 20, gunlukTavan: 150 },
  minibus: { saatlik: 60, gunlukTavan: 450 },
};

/** Bu süreye kadar (bu süre dahil) park ücretsizdir. */
const UCRETSIZ_DAKIKA = 15;

/**
 * Park ücretini hesaplar.
 *
 * - İlk 15 dakika ücretsizdir; 15 dakika dahil (15 dk kalan araç 0 TL öder).
 * - 15 dakikayı geçen park, en baştan itibaren başlamış her saat için saatlik ücretle ödenir
 *   (otomobil 16 dk → 40 TL, 61 dk → 80 TL).
 * - Ücret, başlamış her gün (1440 dk) için günlük tavanı geçemez:
 *   otomobil 10 saat → 300 TL, 25 saat → 300 + 40 = 340 TL.
 * - Bilinmeyen araç türünde Error fırlatır.
 *
 * @param {number} dakika
 * @param {string} [aracTuru='otomobil']
 * @returns {number}
 */
function ucretHesapla(dakika, aracTuru = 'otomobil') {
  const tarife = TARIFELER[aracTuru];
  if (!tarife) {
    throw new Error(`Bilinmeyen araç türü: ${aracTuru}`);
  }
  if (dakika < UCRETSIZ_DAKIKA) {
    return 0;
  }
  const tamGun = Math.floor(dakika / 1440);
  const kalanDakika = dakika % 1440;
  const kalanUcret = Math.min(baslayanSaat(kalanDakika) * tarife.saatlik, tarife.gunlukTavan);
  return tamGun * tarife.gunlukTavan + kalanUcret;
}

module.exports = { TARIFELER, UCRETSIZ_DAKIKA, ucretHesapla };
