const { dakikaFarki, geceMi } = require('../src/zaman');

describe('dakikaFarki', () => {
  test('tam dakikalar', () => {
    expect(dakikaFarki(new Date(2026, 11, 1, 9, 0), new Date(2026, 11, 1, 10, 30))).toBe(90);
  });

  test('başlamış dakika tam sayılır', () => {
    expect(dakikaFarki(new Date(2026, 11, 1, 9, 0, 0), new Date(2026, 11, 1, 9, 1, 1))).toBe(2);
  });

  test('tarih metni de okunur', () => {
    expect(dakikaFarki('2026-12-01T09:00:00Z', '2026-12-01T09:45:00Z')).toBe(45);
  });

  test('okunamayan tarih TypeError', () => {
    expect(() => dakikaFarki('dün', new Date())).toThrow(TypeError);
  });

  test('çıkış girişten önceyse RangeError', () => {
    expect(() => dakikaFarki(new Date(2026, 11, 1, 10, 0), new Date(2026, 11, 1, 9, 0))).toThrow(RangeError);
  });
});

describe('geceMi', () => {
  test.each([
    [22, true],
    [23, true],
    [6, true],
    [7, false],
    [12, false],
  ])('saat %i → %s', (saat, beklenen) => {
    expect(geceMi(new Date(2026, 11, 1, saat, 0))).toBe(beklenen);
  });
});
