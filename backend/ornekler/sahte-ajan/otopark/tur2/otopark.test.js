const { Otopark } = require('../src/otopark');

const SABAH = new Date(2026, 11, 1, 9, 0);

describe('Otopark', () => {
  let otopark;

  beforeEach(() => {
    otopark = new Otopark(2);
  });

  test('geçersiz kapasite RangeError', () => {
    expect(() => new Otopark(0)).toThrow(RangeError);
  });

  describe('aracGir', () => {
    test('araç alınır', () => {
      expect(otopark.aracGir('34 ABC 123', SABAH)).toBe(true);
    });

    test('dolu otoparka araç alınmaz', () => {
      otopark.aracGir('34 ABC 123', SABAH);
      otopark.aracGir('06 A 1234', SABAH);
      expect(otopark.aracGir('35 XY 45', SABAH)).toBe(false);
    });

    test('geçersiz plakada TypeError', () => {
      expect(() => otopark.aracGir('ABC', SABAH)).toThrow(TypeError);
    });

    test('aynı plaka ikinci kez alınmaz', () => {
      otopark.aracGir('34 ABC 123', SABAH);
      expect(() => otopark.aracGir('34abc123', SABAH)).toThrow('zaten içeride');
    });
  });

  describe('aracCik', () => {
    test('ücret süreye göre hesaplanır', () => {
      otopark.aracGir('34ABC123', SABAH);
      expect(otopark.aracCik('34ABC123', new Date(2026, 11, 1, 11, 30))).toBe(120);
    });

    test('küçük harfli plakayla çıkış', () => {
      otopark.aracGir('34 abc 123', SABAH);
      expect(otopark.aracCik('34 abc 123', new Date(2026, 11, 1, 10, 0))).toBe(40);
    });

    test('gece girişinde gece tarifesi', () => {
      otopark.aracGir('34ABC123', new Date(2026, 11, 1, 23, 0));
      expect(otopark.aracCik('34ABC123', new Date(2026, 11, 2, 1, 0))).toBe(60);
    });

    test('içeride olmayan araç için hata', () => {
      expect(() => otopark.aracCik('34ABC123', SABAH)).toThrow('Araç bulunamadı');
    });
  });

  describe('sayımlar', () => {
    test('boş yer ve türe göre sayı', () => {
      otopark.aracGir('34ABC123', SABAH, 'motosiklet');
      expect(otopark.bosYer()).toBe(1);
      expect(otopark.turSayisi('motosiklet')).toBe(1);
      expect(otopark.turSayisi()).toBe(1);
    });

    test('içerdekiler alfabetik sırada', () => {
      otopark.aracGir('34 ABC 123', SABAH);
      otopark.aracGir('06 A 1234', SABAH);
      expect(otopark.icerdekiler()).toEqual(['06A1234', '34ABC123']);
    });
  });
});
