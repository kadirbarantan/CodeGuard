'use strict';

const { abonelikIndirimi } = require('./abonelik');
const { plakaGecerliMi, plakaNormalize } = require('./plaka');
const { dakikaFarki } = require('./sure');
const { ucretHesapla } = require('./tarife');

/**
 * Bir otopark: içerideki araçları tutar, çıkışta ücreti hesaplar.
 * Plakalar her yerde plakaNormalize ile tek biçime getirilerek karşılaştırılır.
 */
class Otopark {
  /**
   * @param {number} kapasite Araç sayısı sınırı (1 ya da daha fazla). Değilse RangeError.
   */
  constructor(kapasite) {
    if (!Number.isInteger(kapasite) || kapasite < 1) {
      throw new RangeError('Kapasite en az 1 olmalı');
    }
    this.kapasite = kapasite;
    /** @type {Map<string, {giris: string|Date, aracTuru: string, abonelik: string|null}>} */
    this.icerdekiler = new Map();
  }

  /**
   * Aracı içeri alır.
   *
   * - Plaka geçersizse Error fırlatır.
   * - Otopark doluysa Error fırlatır.
   * - Aynı araç zaten içerideyse Error fırlatır; plakanın yazılışı önemsizdir
   *   ("34 ABC 123" içerideyken "34abc123" de içeride sayılır).
   *
   * @param {string} plaka
   * @param {string|Date} zaman
   * @param {{aracTuru?: string, abonelik?: string|null}} [secenekler]
   */
  girisYap(plaka, zaman, { aracTuru = 'otomobil', abonelik = null } = {}) {
    if (!plakaGecerliMi(plaka)) {
      throw new Error(`Geçersiz plaka: ${plaka}`);
    }
    if (this.bosYer() === 0) {
      throw new Error('Otopark dolu');
    }
    if (this.icerdekiler.has(plaka)) {
      throw new Error('Araç zaten içeride');
    }
    this.icerdekiler.set(plakaNormalize(plaka), { giris: zaman, aracTuru, abonelik });
  }

  /**
   * Aracı çıkarır ve ödenecek tutarı döndürür: { plaka, dakika, ucret }.
   * Araç içeride değilse Error fırlatır. Ücret tarifeden hesaplanır, varsa abonelik indirimi uygulanır.
   *
   * @param {string} plaka
   * @param {string|Date} zaman
   * @returns {{plaka: string, dakika: number, ucret: number}}
   */
  cikisYap(plaka, zaman) {
    const anahtar = plakaNormalize(plaka);
    const kayit = this.icerdekiler.get(anahtar);
    if (!kayit) {
      throw new Error('Araç içeride değil');
    }
    const dakika = dakikaFarki(kayit.giris, zaman);
    const ucret = abonelikIndirimi(ucretHesapla(dakika, kayit.aracTuru), kayit.abonelik);
    this.icerdekiler.delete(anahtar);
    return { plaka: anahtar, dakika, ucret };
  }

  /** İçerideki araç sayısı. */
  doluYer() {
    return this.icerdekiler.size;
  }

  /** Kalan boş yer sayısı. */
  bosYer() {
    return this.kapasite - this.doluYer();
  }
}

module.exports = { Otopark };
