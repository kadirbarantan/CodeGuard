const { Otopark } = require('../src/otopark');

const SABAH = new Date(2026, 11, 1, 9, 0);

describe('Otopark', () => {
  let otopark;

  beforeEach(() => {
    otopark = new Otopark(2);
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
  });
});
