const { dakikaFarki, baslayanSaat, sureyiBicimle } = require('../src/sure');

describe('dakikaFarki', () => {
  test('tam dakika verir, saniyeleri atar', () => {
    expect(dakikaFarki('2030-06-01T09:00:00', '2030-06-01T10:30:59')).toBe(90);
  });

  test('Date nesnesi de kabul eder', () => {
    expect(dakikaFarki(new Date('2030-06-01T09:00:00'), new Date('2030-06-02T09:00:00'))).toBe(1440);
  });

  test('çıkış girişten önceyse RangeError', () => {
    expect(() => dakikaFarki('2030-06-01T10:00:00', '2030-06-01T09:59:00')).toThrow(RangeError);
  });

  test('geçersiz zamanda TypeError', () => {
    expect(() => dakikaFarki('dün', '2030-06-01T09:00:00')).toThrow(TypeError);
  });
});

describe('baslayanSaat', () => {
  test.each([
    [1, 1],
    [61, 2],
    [89, 2],
    [150, 3],
  ])('%i dk → %i saat', (dakika, saat) => {
    expect(baslayanSaat(dakika)).toBe(saat);
  });

  test('tam saat ve sıfır fazladan saat saymaz', () => {
    // Bilinen hata 2: belgelenen davranış 0 → 0 ve 60 → 1, kod her zaman bir saat ekliyor (1 ve 2)
    expect(baslayanSaat(0)).toBe(0);
    expect(baslayanSaat(60)).toBe(1);
  });
});

describe('sureyiBicimle', () => {
  test('saat ve iki haneli dakika', () => {
    expect(sureyiBicimle(125)).toBe('2 sa 05 dk');
    expect(sureyiBicimle(45)).toBe('0 sa 45 dk');
  });
});
