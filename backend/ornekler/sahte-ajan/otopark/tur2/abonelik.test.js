const { indirimOrani, indirimliUcret } = require('../src/abonelik');

describe('indirimOrani', () => {
  test('aylık abonelik', () => {
    expect(indirimOrani('aylik')).toBe(0.2);
  });

  test('aboneliksiz 0, yıllık 0.35', () => {
    expect(indirimOrani('yok')).toBe(0);
    expect(indirimOrani('yillik')).toBe(0.35);
  });

  test('bilinmeyen abonelik RangeError', () => {
    expect(() => indirimOrani('haftalik')).toThrow(RangeError);
  });
});

describe('indirimliUcret', () => {
  test('aylık abonelikte %20 indirim', () => {
    expect(indirimliUcret(40, 'aylik')).toBe(32);
  });

  test('sonuç kuruşa yuvarlanır', () => {
    expect(indirimliUcret(45, 'yillik')).toBe(29.25);
  });

  test('aboneliksiz ücret değişmez', () => {
    expect(indirimliUcret(40)).toBe(40);
  });

  test('negatif ücret RangeError', () => {
    expect(() => indirimliUcret(-1)).toThrow(RangeError);
  });
});
