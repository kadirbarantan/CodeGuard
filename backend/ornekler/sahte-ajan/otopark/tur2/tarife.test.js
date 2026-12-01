const { saatlikUcret, ucretHesapla } = require('../src/tarife');

describe('saatlikUcret', () => {
  test.each([
    ['otomobil', 40],
    ['motosiklet', 20],
    ['minibus', 60],
  ])('%s için %d TL', (tur, beklenen) => {
    expect(saatlikUcret(tur)).toBe(beklenen);
  });

  test('bilinmeyen araç türünde TypeError', () => {
    expect(() => saatlikUcret('kamyon')).toThrow(TypeError);
  });
});

describe('ucretHesapla', () => {
  test.each([
    [0, 0],
    [14, 0],
    [16, 40],
    [61, 80],
  ])('%i dakika → %i TL', (dakika, beklenen) => {
    expect(ucretHesapla(dakika)).toBe(beklenen);
  });

  test('tam 15 dakika ücretsiz', () => {
    expect(ucretHesapla(15)).toBe(0);
  });

  test('günde en fazla 8 saatlik ücret', () => {
    expect(ucretHesapla(10 * 60)).toBe(320);
  });

  test('30 saat 8 + 6 saatlik ücret', () => {
    expect(ucretHesapla(30 * 60)).toBe(560);
  });

  test('motosiklet saatlik 20 TL', () => {
    expect(ucretHesapla(120, 'motosiklet')).toBe(40);
  });

  test('gece girişinde %25 indirim', () => {
    expect(ucretHesapla(120, 'otomobil', true)).toBe(60);
  });

  test('negatif süre RangeError', () => {
    expect(() => ucretHesapla(-5)).toThrow(RangeError);
  });

  test('sayı olmayan süre RangeError', () => {
    expect(() => ucretHesapla('60')).toThrow(RangeError);
  });
});
