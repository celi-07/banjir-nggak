import { Kind, Level } from './api';

/** One blue, light to dark. Checked for contrast and colour blindness on the cream surface. */
export const LEVEL_COLORS: Record<Level, string> = {
  NONE: '#f4f0e7',
  LOW: '#84b9f3',
  MEDIUM: '#257de0',
  HIGH: '#0e3d7e',
};

export const LEVELS: Level[] = ['NONE', 'LOW', 'MEDIUM', 'HIGH'];

/** Floods in one year that make it LOW, MEDIUM or HIGH. The level for all years together comes with the data. */
export const YEAR_STEPS: Record<Kind, number[]> = { kelurahan: [1, 3, 6], regency: [1, 5, 20] };

export function levelOf(events: number, steps: number[]): Level {
  return LEVELS[steps.filter((s) => events >= s).length];
}
