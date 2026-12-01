const { Otopark } = require('../src/otopark');

const SABAH = new Date(2026, 11, 1, 9, 0);

describe('Otopark', () => {
  let otopark;

  beforeEach(() => {
    otopark = new Otopark(2);
  });

  describe('constructor', () => {
    test.each([0, -1, 1.5, '2'])('geçersiz kapasite (%p) RangeError', (kapasite) => {
      expect(() => new Otopark(kapasite)).toThrow(RangeError);
    });
  });

  describe('aracGir', () => {
    test('araç alınır, plaka tek biçime getirilir', () => {
      expect(otopark.aracGir('34 abc 123', SABAH)).toBe(true);
      expect(otopark.icerdekiler()).toEqual(['34ABC123']);
    });

    test('geçersiz plakada TypeError', () => {
      expect(() => otopark.aracGir('ABC', SABAH)).toThrow(TypeError);
    });

    test('aynı plaka ikinci kez alınmaz', () => {
      otopark.aracGir('34 ABC 123', SABAH);
      expect(() => otopark.aracGir('34abc123', SABAH)).toThrow('zaten içeride');
    });

    test('dolu otoparka araç alınmaz', () => {
      // Bilinen hata 4: belge "araç sayısı kapasiteye eşitse false" diyor, kod bir araç fazla alıyor
      otopark.aracGir('34 ABC 123', SABAH);
      otopark.aracGir('06 A 1234', SABAH);
      expect(otopark.aracGir('35 XY 45', SABAH)).toBe(false);
    });
  });

  describe('aracCik', () => {
    test('ücret süreye göre hesaplanır ve araç çıkar', () => {
      otopark.aracGir('34ABC123', SABAH);
      expect(otopark.aracCik('34ABC123', new Date(2026, 11, 1, 11, 30))).toBe(120);
      expect(otopark.bosYer()).toBe(2);
    });

    test('çıkışta plaka girişteki gibi düzeltilir', () => {
      // Bilinen hata 5: belge "plaka girişteki gibi tek biçime getirilir" diyor, kod düzeltmeden arıyor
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
    test('boş yer ve araç türü sayısı', () => {
      otopark.aracGir('34ABC123', SABAH, 'motosiklet');
      expect(otopark.bosYer()).toBe(1);
      expect(otopark.turSayisi('motosiklet')).toBe(1);
      expect(otopark.turSayisi('otomobil')).toBe(0);
    });

    test('içerdekiler alfabetik sırada', () => {
      otopark.aracGir('34 ABC 123', SABAH);
      otopark.aracGir('06 A 1234', SABAH);
      expect(otopark.icerdekiler()).toEqual(['06A1234', '34ABC123']);
    });
  });
});
