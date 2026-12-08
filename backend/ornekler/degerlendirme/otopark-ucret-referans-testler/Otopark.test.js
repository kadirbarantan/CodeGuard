const { Otopark } = require('../src/Otopark');

const GIRIS = '2030-06-01T09:00:00';

describe('Otopark', () => {
  test('kapasite en az 1 olmalı', () => {
    expect(() => new Otopark(0)).toThrow(RangeError);
    expect(() => new Otopark(2.5)).toThrow(RangeError);
  });

  test('giriş boş yeri azaltır', () => {
    const otopark = new Otopark(3);
    otopark.girisYap('34 ABC 123', GIRIS);
    expect(otopark.doluYer()).toBe(1);
    expect(otopark.bosYer()).toBe(2);
  });

  test('geçersiz plaka içeri alınmaz', () => {
    expect(() => new Otopark(3).girisYap('99 ABC 123', GIRIS)).toThrow('Geçersiz plaka');
  });

  test('dolu otoparka giriş yapılamaz', () => {
    const otopark = new Otopark(1);
    otopark.girisYap('34 ABC 123', GIRIS);
    expect(() => otopark.girisYap('06 DEF 456', GIRIS)).toThrow('Otopark dolu');
  });

  test('aynı plaka iki kez giremez', () => {
    const otopark = new Otopark(3);
    otopark.girisYap('34 ABC 123', GIRIS);
    expect(() => otopark.girisYap('34 ABC 123', GIRIS)).toThrow('zaten içeride');
  });

  test('farklı yazılmış aynı plaka da iki kez giremez', () => {
    // Bilinen hata 5: belgelenen davranış Error, kod plakayı normalleştirmeden arıyor ve ikinci girişi kabul ediyor
    const otopark = new Otopark(3);
    otopark.girisYap('34 ABC 123', GIRIS);
    expect(() => otopark.girisYap('34abc123', GIRIS)).toThrow('zaten içeride');
    expect(otopark.doluYer()).toBe(1);
  });

  test('çıkışta ücret hesaplanır ve yer boşalır', () => {
    const otopark = new Otopark(3);
    otopark.girisYap('34 abc 123', GIRIS);
    expect(otopark.cikisYap('34ABC123', '2030-06-01T10:30:00')).toEqual({
      plaka: '34 ABC 123',
      dakika: 90,
      ucret: 80,
    });
    expect(otopark.bosYer()).toBe(3);
  });

  test('araç türü ve abonelik çıkışta uygulanır', () => {
    const otopark = new Otopark(3);
    otopark.girisYap('06 M 1234', GIRIS, { aracTuru: 'motosiklet', abonelik: 'aylik' });
    expect(otopark.cikisYap('06 M 1234', '2030-06-01T11:30:00').ucret).toBe(30);
  });

  test('içeride olmayan araç çıkamaz', () => {
    expect(() => new Otopark(3).cikisYap('34 ABC 123', GIRIS)).toThrow('içeride değil');
  });
});
