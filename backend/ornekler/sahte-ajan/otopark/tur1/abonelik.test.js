const { indirimOrani, indirimliUcret } = require('../src/abonelik');

describe('indirimOrani', () => {
  test('aylık abonelik', () => {
    expect(indirimOrani('aylik')).toBe(0.2);
  });

  test('indirim oranı hesaplanıyor', () => {
    indirimOrani('yillik');
  });
});

describe('indirimliUcret', () => {
  test('aylık abonelikte %20 indirim', () => {
    expect(indirimliUcret(40, 'aylik')).toBe(32);
  });

  test('sonuç kuruşa yuvarlanır', () => {
    expect(indirimliUcret(45, 'yillik')).toBe(29.25);
  });
});
