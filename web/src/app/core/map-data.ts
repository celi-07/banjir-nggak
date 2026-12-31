import { Kind, Level } from './api';
import { LEVELS } from './levels';

/** One kelurahan or regency as stored in map.bin. Rings are [lat, lon], ready for Leaflet. */
export interface MapArea {
  id: number;
  kind: Kind;
  level: Level;
  name: string;
  district: string;
  city: string;
  events: number[];
  rings: [number, number][][];
}

export interface MapData {
  years: number[];
  areas: MapArea[];
}

/** Reads the file written by pack_map() in pipeline/build.py. Little endian. */
export function readMap(buffer: ArrayBuffer): MapData {
  const view = new DataView(buffer);
  const text = new TextDecoder();
  let at = 0;
  const u8 = () => view.getUint8(at++);
  const u16 = () => view.getUint16((at += 2) - 2, true);
  const i32 = () => view.getInt32((at += 4) - 4, true);

  const string = () => {
    const length = u8();
    return text.decode(new Uint8Array(buffer, (at += length) - length, length));
  };

  if (text.decode(new Uint8Array(buffer, 0, 4)) !== 'BNM2') {
    throw new Error('This is not a map file');
  }
  at = 4;
  const count = u16();
  const first = u16();
  const years = Array.from({ length: u8() }, (_, i) => first + i);

  const areas = Array.from({ length: count }, (): MapArea => ({
    id: u16(),
    kind: u8() ? 'regency' : 'kelurahan',
    level: LEVELS[u8()],
    name: string(),
    district: string(),
    city: string(),
    events: years.map(() => u16()),
    rings: Array.from({ length: u8() }, () =>
      Array.from({ length: u16() }, (): [number, number] => {
        const lon = i32() / 1e5;
        return [i32() / 1e5, lon];
      }),
    ),
  }));

  return { years, areas };
}
