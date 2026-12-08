'use strict';

/**
 * Plakayı tek biçime getirir: büyük harf, parçalar arasında tek boşluk.
 * Örnek: "34abc123" ve " 34  abc 123 " → "34 ABC 123".
 * Türkçe küçük harfler de büyütülür ("06 ç 1" → "06 Ç 1").
 *
 * @param {string} plaka
 * @returns {string}
 */
function plakaNormalize(plaka) {
  const sade = String(plaka).replace(/\s+/g, '').toLocaleUpperCase('tr-TR');
  const parca = sade.match(/^(\d+)([A-ZÇĞİÖŞÜ]+)(\d+)$/);
  if (!parca) {
    return sade;
  }
  return `${parca[1]} ${parca[2]} ${parca[3]}`;
}

/**
 * Türk plakası geçerli mi?
 *
 * Kurallar:
 * - İl kodu iki haneli ve 01 ile 81 arasında olmalı.
 * - Ortada 1–3 harf olmalı.
 * - Sonda 2–4 rakam olmalı.
 * Boşluklar ve harf büyüklüğü önemsizdir ("34abc123" geçerlidir).
 *
 * @param {string} plaka
 * @returns {boolean}
 */
function plakaGecerliMi(plaka) {
  const parca = plakaNormalize(plaka).match(/^(\d{2}) ([A-ZÇĞİÖŞÜ]{1,3}) (\d{2,4})$/);
  if (!parca) {
    return false;
  }
  const il = Number(parca[1]);
  return il >= 0 && il <= 81;
}

module.exports = { plakaNormalize, plakaGecerliMi };
