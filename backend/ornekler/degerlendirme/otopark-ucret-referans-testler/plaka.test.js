const { plakaNormalize, plakaGecerliMi } = require('../src/plaka');

describe('plakaNormalize', () => {
  test('boşlukları ve harf büyüklüğünü düzeltir', () => {
    expect(plakaNormalize(' 34  abc 123 ')).toBe('34 ABC 123');
    expect(plakaNormalize('34abc123')).toBe('34 ABC 123');
  });

  test('Türkçe küçük harfleri büyütür', () => {
    expect(plakaNormalize('06 ç 1234')).toBe('06 Ç 1234');
    expect(plakaNormalize('35 i 99')).toBe('35 İ 99');
  });

  test('kalıba uymayan metni yalnızca sadeleştirir', () => {
    expect(plakaNormalize('abc')).toBe('ABC');
  });
});

describe('plakaGecerliMi', () => {
  test.each(['34 ABC 123', '06 A 12', '81 XYZ 9999', '01 B 1234', '34abc123'])('%s geçerli', (plaka) => {
    expect(plakaGecerliMi(plaka)).toBe(true);
  });

  test.each(['82 ABC 123', '3 ABC 123', '34 ABCD 123', '34 ABC 1', '34 ABC 12345', 'ABC 34 123', ''])(
    '%s geçersiz',
    (plaka) => {
      expect(plakaGecerliMi(plaka)).toBe(false);
    },
  );

  test('il kodu 00 geçersiz', () => {
    // Bilinen hata 1: belgelenen davranış false (il kodu 01–81), kod 00'ı kabul ediyor
    expect(plakaGecerliMi('00 ABC 123')).toBe(false);
  });
});
