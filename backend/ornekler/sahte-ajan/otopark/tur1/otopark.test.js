const { Otopark } = require('../src/otoparklar');

describe('Otopark', () => {
  let otopark;

  beforeEach(() => {
    otopark = new Otopark(2);
  });

  test('araç alınır', () => {
    expect(otopark.aracGir('34 ABC 123', new Date(2026, 11, 1, 9, 0))).toBe(true);
  });
});
