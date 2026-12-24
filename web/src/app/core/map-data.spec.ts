import { levelOf, YEAR_STEPS } from './levels';
import { readMap } from './map-data';

/** Builds the same bytes as pack_map() in pipeline/build.py. */
function sample(): ArrayBuffer {
  const bytes: number[] = [...new TextEncoder().encode('BNM2')];
  const u16 = (v: number) => bytes.push(v & 255, v >> 8);
  const i32 = (v: number) => bytes.push(v & 255, (v >> 8) & 255, (v >> 16) & 255, (v >> 24) & 255);
  const text = (v: string) => bytes.push(v.length, ...new TextEncoder().encode(v));
  u16(1);
  u16(2018);
  bytes.push(2);
  u16(7);
  bytes.push(0, 3);
  text('Pluit');
  text('Penjaringan');
  text('Jakarta Utara');
  u16(5);
  u16(300);
  bytes.push(1);
  u16(3);
  for (const [lon, lat] of [
    [10679000, -612000],
    [10680000, -612000],
    [10680000, -611000],
  ]) {
    i32(lon);
    i32(lat);
  }
  return new Uint8Array(bytes).buffer;
}

describe('readMap', () => {
  it('reads names, counts and borders', () => {
    const map = readMap(sample());
    expect(map.years).toEqual([2018, 2019]);
    expect(map.areas).toEqual([
      {
        id: 7,
        kind: 'kelurahan',
        level: 'HIGH',
        name: 'Pluit',
        district: 'Penjaringan',
        city: 'Jakarta Utara',
        events: [5, 300],
        rings: [
          [
            [-6.12, 106.79],
            [-6.12, 106.8],
            [-6.11, 106.8],
          ],
        ],
      },
    ]);
  });

  it('refuses other files', () => {
    expect(() =>
      readMap(new TextEncoder().encode('<html></html>').buffer as ArrayBuffer),
    ).toThrow();
  });
});

describe('levels', () => {
  it('judges a kelurahan and a whole regency by different limits', () => {
    expect([0, 1, 3, 6].map((n) => levelOf(n, YEAR_STEPS.kelurahan))).toEqual([
      'NONE',
      'LOW',
      'MEDIUM',
      'HIGH',
    ]);
    expect([0, 1, 6, 20].map((n) => levelOf(n, YEAR_STEPS.regency))).toEqual([
      'NONE',
      'LOW',
      'MEDIUM',
      'HIGH',
    ]);
  });
});
