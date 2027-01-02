import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, effect, inject, signal, untracked, viewChild } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { Api, Place, SearchResult, Summary } from '../../core/api';
import { I18n } from '../../core/i18n';
import { LEVELS, LEVEL_COLORS } from '../../core/levels';
import { MapData, readMap } from '../../core/map-data';
import { FloodMap, Focus } from '../../components/flood-map/flood-map';
import { PlacePanel } from './place-panel/place-panel';
import { PostDialog } from '../../components/post-dialog/post-dialog';
import { SearchBox } from '../../components/search-box/search-box';
import { YearBars } from '../../components/year-bars/year-bars';

/** The URL holds the place, so every answer can be shared: ?area=67 or ?at=-6.21,106.86 */
@Component({
  selector: 'app-home',
  imports: [FloodMap, PlacePanel, PostDialog, SearchBox, YearBars],
  templateUrl: './home.html',
  styleUrl: './home.css',
})
export class Home {
  protected readonly i18n = inject(I18n);
  private readonly api = inject(Api);
  private readonly router = inject(Router);
  private readonly query = toSignal(inject(ActivatedRoute).queryParamMap, { requireSync: true });
  private readonly dialog = viewChild.required(PostDialog);

  protected readonly examples = ['Kampung Melayu', 'Kota Semarang', 'Kota Bekasi'];
  protected readonly levels = LEVELS;
  protected readonly colors = LEVEL_COLORS;

  protected readonly map = signal<MapData | null>(null);
  protected readonly summary = signal<Summary | null>(null);
  protected readonly mapFailed = signal(false);
  protected readonly year = signal<number | null>(null);
  protected readonly place = signal<Place | null>(null);
  protected readonly label = signal<string | null>(null);
  protected readonly state = signal<'idle' | 'loading' | 'outside' | 'failed'>('idle');
  private readonly point = signal<[number, number] | null>(null);

  protected readonly focus = computed<Focus | null>(() => {
    const place = this.place();
    return place ? { areaId: place.area.id, point: this.point() } : null;
  });

  protected readonly evidence = computed(() => this.place()?.nearby.evidence ?? []);

  protected readonly total = computed(
    () => this.summary()?.years.reduce((sum, y) => sum + y.events, 0) ?? 0,
  );

  protected readonly postPlace = computed(() => {
    const place = this.place();
    if (!place) {
      return null;
    }
    const [lat, lon] = this.point() ?? [place.area.lat, place.area.lon];
    return { name: this.label() ?? place.area.name, lat, lon };
  });

  private labels = new Map<string, string>();
  private request = 0;

  constructor() {
    void this.loadMap();

    effect(() => {
      const area = this.query().get('area');
      const at = this.query().get('at');
      untracked(() => void this.open(area, at));
    });
  }

  protected async loadMap(): Promise<void> {
    this.mapFailed.set(false);
    try {
      const [map, summary] = await Promise.all([this.api.map(), this.api.summary()]);
      this.map.set(readMap(map));
      this.summary.set(summary);
    } catch {
      this.mapFailed.set(true);
    }
  }

  protected pick(result: SearchResult): void {
    if (result.areaId !== null) {
      this.pickArea(result.areaId);
    } else {
      this.pickPoint([result.lat, result.lon], result.name);
    }
  }

  protected pickArea(id: number): void {
    void this.router.navigate([], { queryParams: { area: id } });
  }

  protected pickPoint([lat, lon]: [number, number], name?: string): void {
    const at = `${lat.toFixed(5)},${lon.toFixed(5)}`;
    if (name) {
      this.labels.set(at, name);
    }
    void this.router.navigate([], { queryParams: { at } });
  }

  protected example(name: string): void {
    const area = this.map()?.areas.find((a) => a.name === name);
    if (area) {
      this.pickArea(area.id);
    }
  }

  protected reset(): void {
    void this.router.navigate([]).then(() => document.getElementById('place')?.focus());
  }

  protected retry(): void {
    void this.open(this.query().get('area'), this.query().get('at'));
  }

  protected sendPost(): void {
    this.dialog().open();
  }

  private async open(area: string | null, at: string | null): Promise<void> {
    const mine = ++this.request;
    const point = at?.split(',').map(Number) as [number, number] | undefined;
    if (!area && !point) {
      this.place.set(null);
      this.point.set(null);
      this.label.set(null);
      this.state.set('idle');
      return;
    }
    this.state.set('loading');
    try {
      const place = point
        ? await this.api.place(point[0], point[1])
        : await this.api.area(Number(area));

      if (mine !== this.request) {
        return;
      }
      this.point.set(point ?? null);
      this.label.set(at ? (this.labels.get(at) ?? null) : null);
      this.place.set(place);
      this.state.set('idle');
      setTimeout(() => document.getElementById('place-title')?.focus({ preventScroll: true }));
    } catch (e) {
      if (mine !== this.request) {
        return;
      }
      this.place.set(null);
      this.point.set(null);
      const status = e instanceof HttpErrorResponse ? e.status : 0;
      this.state.set(status === 404 || status === 400 ? 'outside' : 'failed');
    }
  }
}
