'use strict';

/**
 * Plakayı tek biçime getirir: boşluklar silinir, harfler büyür ("34 abc 123" → "34ABC123").
 *
 * @param {string} plaka
 * @returns {string}
 * @throws {TypeError} Plaka metin değilse.
 */
function plakaDuzelt(plaka) {
  if (typeof plaka !== 'string') {
    throw new TypeError('Plaka metin olmalı');
  }
  return plaka.replace(/\s+/g, '').toUpperCase();
}

/**
 * Türk plakası mı? İl kodu 01–81 arasıdır, ardından 1–3 harf ve 2–4 rakam gelir ("34 ABC 123", "06 A 1234").
 * Boşluklar ve küçük harf fark etmez. Metin olmayan değerlerde hata fırlatmaz, false döner.
 *
 * @param {string} plaka
 * @returns {boolean}
 */
function plakaGecerliMi(plaka) {
  if (typeof plaka !== 'string') {
    return false;
  }
  const eslesme = /^(\d{2})([A-Z]{1,3})(\d{2,4})$/.exec(plakaDuzelt(plaka));
  if (!eslesme) {
    return false;
  }
  const il = Number(eslesme[1]);
  return il >= 1 && il < 81;
}

module.exports = { plakaDuzelt, plakaGecerliMi };
