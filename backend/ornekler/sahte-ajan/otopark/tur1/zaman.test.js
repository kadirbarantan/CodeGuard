const { dakikaFarki, geceMi } = require('../src/zaman');

describe('dakikaFarki', () => {
  test('tam dakikalar', () => {
    expect(dakikaFarki(new Date(2026, 11, 1, 9, 0), new Date(2026, 11, 1, 10, 30))).toBe(90);
  });

  test('çıkış girişten önceyse RangeError', () => {
    expect(() => dakikaFarki(new Date(2026, 11, 1, 10, 0), new Date(2026, 11, 1, 9, 0))).toThrow(RangeError);
  });
});

describe('geceMi', () => {
  test('23.00 gece', () => {
    expect(geceMi(new Date(2026, 11, 1, 23, 0))).toBe(true);
  });

  test('12.00 gündüz', () => {
    expect(geceMi(new Date(2026, 11, 1, 12, 0))).toBe(false);
  });
});
