const { plakaDuzelt, plakaGecerliMi } = require('../src/plaka');

describe('plakaGecerliMi', () => {
  test('boşluklu plaka geçerli', () => {
    expect(plakaGecerliMi('34 ABC 123')).toBe(true);
  });

  test('il kodu 81 geçerli', () => {
    expect(plakaGecerliMi('81 DZ 123')).toBe(true);
  });
});

describe('plakaDuzelt', () => {
  test('küçük harf büyür', () => {
    expect(plakaDuzelt('34 abc 1')).toBe('34ABC1');
  });
});
