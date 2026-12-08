'use strict';

/**
 * Abonelik türünün indirim oranı.
 *
 * @param {string} abonelik 'yok', 'aylik' ya da 'yillik'
 * @returns {number} oran: yok 0, aylık 0.2, yıllık 0.35
 * @throws {RangeError} Bilinmeyen abonelik türünde.
 */
function indirimOrani(abonelik) {
  switch (abonelik) {
    case 'yok':
      return 0;
    case 'aylik':
      return 0.2;
    case 'yillik':
      return 0.35;
    default:
      throw new RangeError(`Bilinmeyen abonelik türü: ${abonelik}`);
  }
}

/**
 * Abonelik indirimi uygulanmış ücret. Sonuç kuruşa (iki ondalık basamağa) yuvarlanır:
 * 45 TL yıllık abonelikte 29,25 TL olur.
 *
 * @param {number} ucret indirimsiz ücret (TL)
 * @param {string} [abonelik='yok'] 'yok', 'aylik' ya da 'yillik'
 * @returns {number} indirimli ücret (TL)
 * @throws {RangeError} Ücret negatifse ya da abonelik bilinmiyorsa.
 */
function indirimliUcret(ucret, abonelik = 'yok') {
  if (ucret < 0) {
    throw new RangeError('Ücret negatif olamaz');
  }
  const oran = indirimOrani(abonelik);
  return Math.round(ucret * (1 - oran));
}

module.exports = { indirimOrani, indirimliUcret };
