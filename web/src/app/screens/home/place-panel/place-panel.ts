import { Component, computed, inject, input, output, signal } from '@angular/core';
import { Api, Evidence, NewsFlood, Place } from '../../../core/api';
import { I18n, Key } from '../../../core/i18n';
import { LEVEL_COLORS } from '../../../core/levels';
import { YearBars } from '../../../components/year-bars/year-bars';

const SOURCES: Record<string, string> = {
  grasp: 'PetaBencana',
  qlue: 'Qlue',
  detik: 'Detik',
  instagram: 'Instagram',
  tiktok: 'TikTok',
  x: 'X',
  facebook: 'Facebook',
  threads: 'Threads',
  youtube: 'YouTube',
};

@Component({
  selector: 'app-place-panel',
  imports: [YearBars],
  templateUrl: './place-panel.html',
  styleUrl: './place-panel.css',
})
export class PlacePanel {
  protected readonly i18n = inject(I18n);
  private readonly api = inject(Api);

  readonly place = input.required<Place>();
  /** The address that was searched for, if any. */
  readonly label = input<string | null>(null);
  readonly back = output<void>();
  readonly send = output<void>();

  protected readonly colors = LEVEL_COLORS;
  protected readonly copied = signal(false);
  protected readonly brokenPhotos = signal<ReadonlySet<string>>(new Set());
  protected readonly flags = signal<Record<string, 'sent' | 'failed'>>({});
  protected readonly years = computed(() => this.place().area.years);

  protected readonly regency = computed(() => this.place().area.kind === 'regency');

  protected readonly where = computed(() => {
    const { name, district, city } = this.place().area;
    return [this.label() ? name : null, district, city].filter(Boolean).join(', ');
  });

  /** Rain bands from dry to heavy. At the coast, dry days with a very high tide come second. */
  protected readonly risks = computed(() => {
    const labels: readonly Key[] = ['rain0', 'rain1', 'rain2', 'rain3'];
    const { bands, highTide } = this.place().risk;
    const rows = bands.map((b, i) => ({ label: labels[i], chance: b.chance, days: b.daysPerYear }));
    if (highTide) {
      rows.splice(1, 0, { label: 'highTide', chance: highTide.chance, days: highTide.daysPerYear });
    }
    return rows;
  });

  protected readonly round = Math.round;

  protected percent(chance: number | null): string {
    if (chance === null) {
      return '–';
    }
    return chance < 0.01 ? '<1%' : `${Math.round(chance * 100)}%`;
  }

  /** The news data has places and dates but no links, so this searches for the articles. */
  protected newsSearch(item: NewsFlood): string {
    const day = new Date(`${item.date}T00:00:00Z`).getTime();

    const date = (days: number) => {
      const d = new Date(day + days * 86_400_000);
      return `${d.getUTCMonth() + 1}/${d.getUTCDate()}/${d.getUTCFullYear()}`;
    };

    const { name, city } = this.place().area;
    const q = `banjir ${item.name} ${this.regency() ? name.replace(/^Kabupaten /, '') : city}`;
    const tbs = `cdr:1,cd_min:${date(-1)},cd_max:${date(5)}`;
    return `https://www.google.com/search?${new URLSearchParams({ q, tbm: 'nws', tbs })}`;
  }

  protected source(item: Evidence): string {
    if (item.source === 'news' && item.link) {
      return new URL(item.link).hostname;
    }
    return SOURCES[item.source] ?? item.source;
  }

  protected photoFailed(id: string): void {
    this.brokenPhotos.update((s) => new Set(s).add(id));
  }

  protected async copy(): Promise<void> {
    try {
      await navigator.clipboard.writeText(location.href);
      this.copied.set(true);
      setTimeout(() => this.copied.set(false), 2500);
    } catch {
      // The address bar still holds the same link.
    }
  }

  protected async flag(id: string): Promise<void> {
    try {
      await this.api.flagPost(id);
      this.flags.update((f) => ({ ...f, [id]: 'sent' }));
    } catch {
      this.flags.update((f) => ({ ...f, [id]: 'failed' }));
    }
  }
}
