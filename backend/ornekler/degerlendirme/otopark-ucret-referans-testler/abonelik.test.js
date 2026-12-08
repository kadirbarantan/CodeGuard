const { abonelikIndirimi } = require('../src/abonelik');

describe('abonelikIndirimi', () => {
  test('aylık abonelik %50 indirim', () => {
    expect(abonelikIndirimi(80, 'aylik')).toBe(40);
  });

  test('yıllık abonelik %70 indirim', () => {
    // Bilinen hata 4: belgelenen davranış 30 TL, kod %30 indirim yapıyor (70 TL)
    expect(abonelikIndirimi(100, 'yillik')).toBe(30);
  });

  test('aboneliksiz ya da bilinmeyen türde tutar değişmez', () => {
    expect(abonelikIndirimi(80)).toBe(80);
    expect(abonelikIndirimi(80, null)).toBe(80);
    expect(abonelikIndirimi(80, 'haftalik')).toBe(80);
  });

  test('kuruşa yuvarlar', () => {
    expect(abonelikIndirimi(33.35, 'aylik')).toBe(16.68);
  });
});
