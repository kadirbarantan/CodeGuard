'use strict';

/**
 * İki zaman arasındaki süreyi tam dakika olarak verir (saniyeler atılır).
 * Zamanlar ISO metni ("2030-06-01T09:00:00") ya da Date olabilir.
 * Çıkış girişten önceyse RangeError fırlatır.
 *
 * @param {string|Date} giris
 * @param {string|Date} cikis
 * @returns {number}
 */
function dakikaFarki(giris, cikis) {
  const fark = new Date(cikis).getTime() - new Date(giris).getTime();
  if (Number.isNaN(fark)) {
    throw new TypeError('Geçersiz zaman');
  }
  if (fark < 0) {
    throw new RangeError('Çıkış girişten önce olamaz');
  }
  return Math.floor(fark / 60000);
}

/**
 * Ücretlendirilecek saat sayısı: başlamış her saat tam saat sayılır.
 * Örnekler: 0 dk → 0, 60 dk → 1, 61 dk → 2, 89 dk → 2.
 *
 * @param {number} dakika
 * @returns {number}
 */
function baslayanSaat(dakika) {
  return Math.floor(dakika / 60) + 1;
}

/**
 * Süreyi okunur biçimde yazar: 125 → "2 sa 05 dk", 45 → "0 sa 45 dk".
 *
 * @param {number} dakika
 * @returns {string}
 */
const sureyiBicimle = (dakika) => {
  const saat = Math.floor(dakika / 60);
  const kalan = String(dakika % 60).padStart(2, '0');
  return `${saat} sa ${kalan} dk`;
};

module.exports = { dakikaFarki, baslayanSaat, sureyiBicimle };
