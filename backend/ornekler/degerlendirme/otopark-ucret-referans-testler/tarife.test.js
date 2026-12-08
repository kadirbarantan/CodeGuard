const { ucretHesapla } = require('../src/tarife');

describe('ucretHesapla', () => {
  test('15 dakikadan kısa park ücretsiz', () => {
    expect(ucretHesapla(0)).toBe(0);
    expect(ucretHesapla(14)).toBe(0);
  });

  test('15 dakika dahil ücretsiz', () => {
    // Bilinen hata 3: belgelenen davranış 0 TL, kod 15. dakikada ücret alıyor (40 TL)
    expect(ucretHesapla(15)).toBe(0);
  });

  test('başlamış her saat ücretlenir', () => {
    expect(ucretHesapla(16)).toBe(40);
    expect(ucretHesapla(61)).toBe(80);
    expect(ucretHesapla(150)).toBe(120);
  });

  test('araç türüne göre saatlik ücret', () => {
    expect(ucretHesapla(90, 'motosiklet')).toBe(40);
    expect(ucretHesapla(90, 'minibus')).toBe(120);
  });

  test('günlük tavan aşılmaz', () => {
    expect(ucretHesapla(10 * 60 + 30)).toBe(300);
    expect(ucretHesapla(10 * 60 + 30, 'motosiklet')).toBe(150);
  });

  test('bir günü aşan parkta tavan her gün için ayrı', () => {
    expect(ucretHesapla(25 * 60 + 30)).toBe(300 + 80);
  });

  test('bilinmeyen araç türü hata verir', () => {
    expect(() => ucretHesapla(30, 'kamyon')).toThrow('Bilinmeyen araç türü');
  });
});
