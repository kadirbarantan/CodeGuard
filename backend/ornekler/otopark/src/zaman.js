'use strict';

/**
 * İki an arasındaki süre (dakika). Başlamış dakika tam sayılır: 61 saniye 2 dakikadır.
 *
 * @param {Date|string} giris giriş anı (Date ya da tarih metni)
 * @param {Date|string} cikis çıkış anı
 * @returns {number} dakika
 * @throws {TypeError} Tarihlerden biri okunamazsa.
 * @throws {RangeError} Çıkış girişten önceyse.
 */
function dakikaFarki(giris, cikis) {
  const bas = new Date(giris);
  const son = new Date(cikis);
  if (Number.isNaN(bas.getTime()) || Number.isNaN(son.getTime())) {
    throw new TypeError('Tarih okunamadı');
  }
  const fark = son.getTime() - bas.getTime();
  if (fark < 0) {
    throw new RangeError('Çıkış girişten önce olamaz');
  }
  return Math.ceil(fark / 60000);
}

/**
 * Gece tarifesi saati mi? 22.00 (dahil) ile 07.00 (hariç) arası gecedir; saat yerel saattir.
 *
 * @param {Date} an
 * @returns {boolean}
 */
function geceMi(an) {
  const saat = an.getHours();
  return saat >= 22 || saat < 7;
}

module.exports = { dakikaFarki, geceMi };
