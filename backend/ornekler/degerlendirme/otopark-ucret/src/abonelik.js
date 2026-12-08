'use strict';

/** Abonelik türlerine göre indirim oranları. */
const INDIRIM_ORANLARI = {
  aylik: 0.5,
  yillik: 0.7,
};

/**
 * Abonelik indirimi uygulanmış tutarı verir, kuruşa yuvarlanmış.
 *
 * - "aylik" abonelik %50, "yillik" abonelik %70 indirim alır
 *   (yıllık abone 100 TL'lik park için 30 TL öder).
 * - Abonelik türü yoksa (undefined, null) ya da bilinmiyorsa tutar değişmez.
 *
 * @param {number} tutar
 * @param {string|null} [abonelikTuru]
 * @returns {number}
 */
const abonelikIndirimi = (tutar, abonelikTuru) => {
  const oran = INDIRIM_ORANLARI[abonelikTuru];
  if (oran === undefined) {
    return tutar;
  }
  if (abonelikTuru === 'yillik') {
    return Math.round(tutar * oran * 100) / 100;
  }
  return Math.round(tutar * (1 - oran) * 100) / 100;
};

module.exports = { INDIRIM_ORANLARI, abonelikIndirimi };
