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
    [15, 0],
    [16, 40],
    [61, 80],
  ])('%i dakika → %i TL', (dakika, beklenen) => {
    expect(ucretHesapla(dakika)).toBe(beklenen);
  });

  test('günde en fazla 8 saatlik ücret', () => {
    expect(ucretHesapla(10 * 60)).toBe(320);
  });

  test('negatif süre RangeError', () => {
    expect(() => ucretHesapla(-5)).toThrow(RangeError);
  });
});
