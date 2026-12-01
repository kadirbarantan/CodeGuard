const { plakaDuzelt, plakaGecerliMi } = require('../src/plaka');

describe('plakaDuzelt', () => {
  test('boşluklar silinir, harfler büyür', () => {
    expect(plakaDuzelt(' 34 abc 123 ')).toBe('34ABC123');
  });

  test('metin olmayan değerde TypeError', () => {
    expect(() => plakaDuzelt(34)).toThrow(TypeError);
  });
});

describe('plakaGecerliMi', () => {
  ['34 ABC 123', '06 A 1234', '01 AB 12', '34abc123'].forEach((plaka) => {
    test(`geçerli: ${plaka}`, () => {
      expect(plakaGecerliMi(plaka)).toBe(true);
    });
  });

  test('en büyük il kodu 81 geçerli', () => {
    // Bilinen hata 3: belge "il kodu 01–81" diyor, kod 81'i (Düzce) geçersiz sayıyor
    expect(plakaGecerliMi('81 DZ 123')).toBe(true);
  });

  test('il kodu 00 ve 82 geçersiz', () => {
    expect(plakaGecerliMi('00 A 1234')).toBe(false);
    expect(plakaGecerliMi('82 A 1234')).toBe(false);
  });

  test('biçime uymayan plaka geçersiz', () => {
    expect(plakaGecerliMi('34 ABCD 1')).toBe(false);
  });

  test('metin olmayan değerde hata fırlatmadan false', () => {
    expect(plakaGecerliMi(null)).toBe(false);
  });
});
