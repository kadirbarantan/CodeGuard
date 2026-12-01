const { plakaDuzelt, plakaGecerliMi } = require('../src/plaka');

describe('plakaGecerliMi', () => {
  test('boşluklu plaka geçerli', () => {
    expect(plakaGecerliMi('34 ABC 123')).toBe(true);
  });

  test('il kodu 81 geçerli', () => {
    expect(plakaGecerliMi('81 DZ 123')).toBe(true);
  });

  ['00 A 1234', '82 A 1234', '34 ABCD 1'].forEach((plaka) => {
    test(`geçersiz: ${plaka}`, () => {
      expect(plakaGecerliMi(plaka)).toBe(false);
    });
  });

  test('metin olmayan değerde false', () => {
    expect(plakaGecerliMi(undefined)).toBe(false);
  });
});

describe('plakaDuzelt', () => {
  test('küçük harf büyür', () => {
    expect(plakaDuzelt('34 abc 1')).toBe('34ABC1');
  });

  test('metin olmayan değerde TypeError', () => {
    expect(() => plakaDuzelt(34)).toThrow(TypeError);
  });
});
