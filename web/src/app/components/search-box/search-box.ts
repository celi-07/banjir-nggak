import { Component, ElementRef, computed, inject, output, signal, viewChild } from '@angular/core';
import { Api, SearchResult } from '../../core/api';
import { I18n } from '../../core/i18n';

/** The list of places is never taller than this, in pixels. */
const TALLEST = 340;

/**
 * Kelurahan, cities, housing estates and landmarks appear while you type.
 * Addresses are looked up only when you press Enter, because OpenStreetMap
 * does not allow search-as-you-type.
 */
@Component({
  selector: 'app-search-box',
  host: { '(window:resize)': 'fit()' },
  templateUrl: './search-box.html',
  styleUrl: './search-box.css',
})
export class SearchBox {
  protected readonly i18n = inject(I18n);
  private readonly api = inject(Api);
  readonly picked = output<SearchResult>();

  protected readonly text = signal('');
  protected readonly results = signal<SearchResult[]>([]);
  protected readonly showing = signal(false);
  protected readonly active = signal(-1);

  protected readonly state = signal<'idle' | 'searching' | 'none' | 'similar' | 'down' | 'failed'>(
    'idle',
  );

  private readonly addressDone = signal(false);

  protected readonly canSearchAddress = computed(
    () => this.text().trim().length >= 3 && !this.addressDone(),
  );

  protected readonly open = computed(
    () => this.showing() && (this.results().length > 0 || this.canSearchAddress()),
  );

  protected readonly message = computed(() => {
    switch (this.state()) {
      case 'searching':
        return this.i18n.t('searching');
      case 'none':
        return this.i18n.t('noMatch');
      case 'down':
        return this.i18n.t('addressDown');
      case 'failed':
        return this.i18n.t('loadFailed');
      default:
        return '';
    }
  });

  protected readonly above = signal(false);
  protected readonly height = signal(TALLEST);
  private readonly field = viewChild.required<ElementRef<HTMLElement>>('field');

  private request = 0;
  private timer?: ReturnType<typeof setTimeout>;

  protected type(value: string): void {
    this.text.set(value);
    this.active.set(-1);
    this.addressDone.set(false);
    this.state.set('idle');
    this.show();
    clearTimeout(this.timer);
    this.request++;
    if (value.trim().length < 2) {
      this.results.set([]);
      return;
    }
    this.timer = setTimeout(() => void this.load(false), 180);
  }

  protected key(event: KeyboardEvent): void {
    const count = this.results().length + (this.canSearchAddress() ? 1 : 0);
    if (event.key === 'Escape') {
      this.showing.set(false);
    } else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && count) {
      event.preventDefault();
      this.show();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      this.active.update((i) => (i < 0 && step < 0 ? count - 1 : (i + step + count) % count));
      document.getElementById('place-' + this.active())?.scrollIntoView({ block: 'nearest' });
    }
  }

  protected submit(event: Event): void {
    event.preventDefault();
    const chosen = this.results()[this.active()];
    if (chosen) {
      return this.pick(chosen);
    }
    // An exact name needs no address search.
    const exact = this.exact();
    if (exact) {
      return this.pick(exact);
    }
    if (this.text().trim().length >= 2) {
      void this.findAddress();
    }
  }

  /** An area with this name, or the only other place with it. */
  private exact(): SearchResult | undefined {
    const name = this.text().trim().replace(/\s+/g, ' ').toLowerCase();
    const same = this.results().filter((r) => r.name.toLowerCase() === name);
    return same.find((r) => r.areaId !== null) ?? (same.length === 1 ? same[0] : undefined);
  }

  protected async findAddress(): Promise<void> {
    clearTimeout(this.timer);
    this.state.set('searching');
    const found = await this.load(true);
    if (!found) {
      return;
    }
    this.addressDone.set(true);
    this.active.set(-1);
    this.show();
    this.state.set(
      found.addressSearchFailed
        ? 'down'
        : found.onlySimilar
          ? 'similar'
          : found.results.length
            ? 'idle'
            : 'none',
    );

    const only =
      found.results.length === 1 && !found.addressSearchFailed && !found.onlySimilar
        ? found.results[0]
        : this.exact();

    if (only) {
      this.pick(only);
    }
  }

  protected pick(item: SearchResult): void {
    this.text.set(item.name);
    this.showing.set(false);
    this.state.set('idle');
    this.picked.emit(item);
  }

  protected reopen(): void {
    this.show();
  }

  private show(): void {
    this.showing.set(true);
    this.fit();
  }

  /** Keeps the whole list on screen. It opens upwards when there is more room above the field. */
  protected fit(): void {
    if (!this.showing()) {
      return;
    }
    const box = this.field().nativeElement.getBoundingClientRect();
    const header = document.querySelector('.site-header')?.getBoundingClientRect().bottom ?? 0;
    const below = window.innerHeight - box.bottom - 24;
    const over = box.top - header - 24;
    const up = below < 220 && over > below;
    this.above.set(up);
    this.height.set(Math.max(120, Math.min(TALLEST, up ? over : below)));
  }

  protected closeSoon(): void {
    this.showing.set(false);
  }

  private async load(full: boolean) {
    const mine = ++this.request;
    try {
      const found = await this.api.search(this.text().trim(), full);
      if (mine !== this.request) {
        return null;
      }
      this.results.set(found.results);
      return found;
    } catch {
      if (mine === this.request) {
        this.state.set('failed');
      }
      return null;
    }
  }
}
