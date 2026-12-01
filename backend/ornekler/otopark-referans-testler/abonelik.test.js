const { indirimOrani, indirimliUcret } = require('../src/abonelik');

describe('indirimOrani', () => {
  test.each([
    ['yok', 0],
    ['aylik', 0.2],
    ['yillik', 0.35],
  ])('%s → %d', (abonelik, oran) => {
    expect(indirimOrani(abonelik)).toBe(oran);
  });

  test('bilinmeyen abonelik RangeError', () => {
    expect(() => indirimOrani('haftalik')).toThrow(RangeError);
  });
});

describe('indirimliUcret', () => {
  test('aboneliksiz ücret değişmez', () => {
    expect(indirimliUcret(40)).toBe(40);
  });

  test('aylık abonelikte %20 indirim', () => {
    expect(indirimliUcret(40, 'aylik')).toBe(32);
  });

  test('sonuç kuruşa yuvarlanır', () => {
    // Bilinen hata 2: belge "45 TL yıllık abonelikte 29,25 TL" diyor, kod tam liraya yuvarlıyor (29)
    expect(indirimliUcret(45, 'yillik')).toBe(29.25);
  });

  test('negatif ücret RangeError', () => {
    expect(() => indirimliUcret(-1, 'aylik')).toThrow(RangeError);
  });
});
