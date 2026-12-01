'use strict';

const { plakaDuzelt, plakaGecerliMi } = require('./plaka');
const { ucretHesapla } = require('./tarife');
const { dakikaFarki, geceMi } = require('./zaman');

/** Belirli kapasitede bir otopark: araç girişi, çıkışı ve ücret. */
class Otopark {
  /**
   * @param {number} kapasite en fazla kaç araç alınabileceği; pozitif tam sayı
   * @throws {RangeError} Kapasite pozitif bir tam sayı değilse.
   */
  constructor(kapasite) {
    if (!Number.isInteger(kapasite) || kapasite <= 0) {
      throw new RangeError('Kapasite pozitif bir tam sayı olmalı');
    }
    this.kapasite = kapasite;
    this.araclar = new Map();
  }

  /**
   * Aracı içeri alır. Plaka tek biçime getirilir ("34 abc 123" → "34ABC123").
   * Otopark doluysa (içerideki araç sayısı kapasiteye eşitse) araç alınmaz ve false döner; alınırsa true döner.
   *
   * @param {string} plaka
   * @param {Date} [zaman=new Date()] giriş anı
   * @param {string} [aracTuru='otomobil'] otomobil, motosiklet ya da minibus
   * @returns {boolean} araç alındı mı
   * @throws {TypeError} Plaka geçersizse.
   * @throws {Error} Aynı plaka zaten içerideyse.
   */
  aracGir(plaka, zaman = new Date(), aracTuru = 'otomobil') {
    if (!plakaGecerliMi(plaka)) {
      throw new TypeError(`Geçersiz plaka: ${plaka}`);
    }
    const duzgun = plakaDuzelt(plaka);
    if (this.araclar.has(duzgun)) {
      throw new Error(`${duzgun} zaten içeride`);
    }
    if (this.araclar.size > this.kapasite) {
      return false;
    }
    this.araclar.set(duzgun, { giris: zaman, aracTuru });
    return true;
  }

  /**
   * Aracı çıkarır ve park ücretini döndürür. Plaka girişteki gibi tek biçime getirilir; araç gece (22.00–07.00)
   * girdiyse gece tarifesi uygulanır.
   *
   * @param {string} plaka
   * @param {Date} [zaman=new Date()] çıkış anı
   * @returns {number} ücret (TL)
   * @throws {Error} Araç içeride değilse ("Araç bulunamadı").
   */
  aracCik(plaka, zaman = new Date()) {
    const kayit = this.araclar.get(plaka);
    if (!kayit) {
      throw new Error('Araç bulunamadı');
    }
    const ucret = ucretHesapla(dakikaFarki(kayit.giris, zaman), kayit.aracTuru, geceMi(kayit.giris));
    this.araclar.delete(plaka);
    return ucret;
  }

  /**
   * Boş yer sayısı.
   *
   * @returns {number}
   */
  bosYer() {
    return this.kapasite - this.araclar.size;
  }

  /**
   * Verilen türdeki araçların sayısı; tür verilmezse içerideki bütün araçlar.
   *
   * @param {string} [aracTuru]
   * @returns {number}
   */
  turSayisi(aracTuru) {
    let sayi = 0;
    for (const kayit of this.araclar.values()) {
      if (aracTuru === undefined || kayit.aracTuru === aracTuru) {
        sayi += 1;
      }
    }
    return sayi;
  }

  /**
   * İçerideki araçların plakaları, alfabetik sırayla.
   *
   * @returns {string[]}
   */
  icerdekiler() {
    return [...this.araclar.keys()].sort();
  }
}

module.exports = { Otopark };
