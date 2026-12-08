'use strict';

/** Araç türlerine göre saatlik ücret (TL). */
const SAATLIK_UCRET = {
  otomobil: 40,
  motosiklet: 20,
  minibus: 60,
};
const UCRETSIZ_DAKIKA = 15;
const GUNLUK_TAVAN_SAAT = 8;
const GECE_INDIRIMI = 0.25;

/**
 * Araç türünün saatlik ücreti.
 *
 * @param {string} aracTuru otomobil, motosiklet ya da minibus
 * @returns {number} saatlik ücret (TL)
 * @throws {TypeError} Bilinmeyen araç türünde.
 */
function saatlikUcret(aracTuru) {
  if (!Object.hasOwn(SAATLIK_UCRET, aracTuru)) {
    throw new TypeError(`Bilinmeyen araç türü: ${aracTuru}`);
  }
  return SAATLIK_UCRET[aracTuru];
}

/**
 * Park süresine göre ücret.
 *
 * - İlk 15 dakika (15 dakika dahil) ücretsizdir.
 * - Sonrasında her başlamış saat için saatlik ücret alınır: 61 dakika 2 saat sayılır.
 * - Bir günde (24 saatte) en fazla 8 saatlik ücret alınır; 24 saati aşan sürelerde her gün ayrı hesaplanır
 *   (30 saat = 8 + 6 saatlik ücret).
 * - Gece girişlerinde (gece = true) saatlik ücret %25 indirimlidir.
 *
 * @param {number} dakika park süresi
 * @param {string} [aracTuru='otomobil'] otomobil, motosiklet ya da minibus
 * @param {boolean} [gece=false] araç gece mi girdi
 * @returns {number} ücret (TL)
 * @throws {RangeError} Süre sayı değilse ya da negatifse.
 * @throws {TypeError} Bilinmeyen araç türünde.
 */
function ucretHesapla(dakika, aracTuru = 'otomobil', gece = false) {
  if (typeof dakika !== 'number' || Number.isNaN(dakika) || dakika < 0) {
    throw new RangeError('Süre sıfır ya da pozitif bir sayı olmalı');
  }
  if (dakika < UCRETSIZ_DAKIKA) {
    return 0;
  }
  const saatlik = saatlikUcret(aracTuru) * (gece ? 1 - GECE_INDIRIMI : 1);
  const gun = Math.floor(dakika / (24 * 60));
  const kalanSaat = Math.ceil((dakika % (24 * 60)) / 60);
  const saat = gun * GUNLUK_TAVAN_SAAT + Math.min(kalanSaat, GUNLUK_TAVAN_SAAT);
  return saat * saatlik;
}

module.exports = { SAATLIK_UCRET, saatlikUcret, ucretHesapla };
