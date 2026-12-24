import { Component, ElementRef, computed, inject, output, signal, viewChild } from '@angular/core';
import { Api, SearchResult } from '../core/api';
import { I18n } from '../core/i18n';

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
  template: `
    <form role="search" (submit)="submit($event)">
      <label for="place">{{ i18n.t('searchLabel') }}</label>
      <div class="box" #field>
        <div class="field">
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <circle cx="9" cy="9" r="5.5" />
            <path d="m13.2 13.200 4 4" />
          </svg>
          <input
            id="place"
            type="text"
            autocomplete="off"
            spellcheck="false"
            enterkeyhint="search"
            maxlength="160"
            role="combobox"
            aria-autocomplete="list"
            aria-controls="places"
            [attr.aria-expanded]="open()"
            [attr.aria-activedescendant]="active() >= 0 ? 'place-' + active() : null"
            [placeholder]="i18n.t('searchHint')"
            [value]="text()"
            (input)="type($any($event.target).value)"
            (keydown)="key($event)"
            (blur)="closeSoon()"
            (focus)="reopen()"
          />
          <button class="button primary" type="submit">{{ i18n.t('searchButton') }}</button>
        </div>
        <div class="list" [class.above]="above()" [hidden]="!open()">
          @if (state() === 'similar') {
            <p class="note">{{ i18n.t('onlySimilar') }}</p>
          }
          <ul
            id="places"
            role="listbox"
            [attr.aria-label]="i18n.t('searchLabel')"
            [style.max-height.px]="height()"
          >
            @for (item of results(); track $index) {
              <li
                role="option"
                [id]="'place-' + $index"
                [attr.aria-selected]="active() === $index"
                (pointerdown)="$event.preventDefault()"
                (click)="pick(item)"
              >
                <b>{{ item.name }}</b><span>{{ item.detail }}</span>
              </li>
            }
            @if (canSearchAddress()) {
              <li
                role="option"
                class="more"
                [id]="'place-' + results().length"
                [attr.aria-selected]="active() === results().length"
                (pointerdown)="$event.preventDefault()"
                (click)="findAddress()"
              >
                {{ i18n.t('searchAddress', { q: text().trim() }) }}
              </li>
            }
          </ul>
        </div>
      </div>
      <p class="status" role="status">{{ message() }}</p>
      <p class="sr" role="status">{{ state() === 'similar' ? i18n.t('onlySimilar') : '' }}</p>
    </form>
  `,
  styles: `
    label {
      display: block;
      margin-bottom: 8px;
      font-size: 0.875rem;
      font-weight: 600;
    }
    .field {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 6px 6px 6px 16px;
      border: 1.5px solid var(--line-strong);
      border-radius: 16px;
      background: #fff;
      box-shadow: 0 14px 34px #1a19161f;
    }
    .field:focus-within {
      border-color: var(--ink);
      outline: 3px solid var(--accent);
      outline-offset: 2px;
    }
    svg {
      flex: none;
      width: 20px;
      height: 20px;
      fill: none;
      stroke: var(--muted);
      stroke-width: 2;
      stroke-linecap: round;
    }
    input {
      flex: 1;
      min-width: 0;
      min-height: 46px;
      border: 0;
      outline: 0;
      background: none;
      color: var(--ink);
      font-size: 1rem;
    }
    input::placeholder {
      color: #6f6d68;
      opacity: 1;
    }
    .box {
      position: relative;
    }
    .list {
      position: absolute;
      z-index: 5;
      inset-inline: 0;
      top: calc(100% + 8px);
      overflow: hidden;
      border-radius: 18px;
      background: #fff;
      box-shadow: 0 24px 50px #1a191640;
    }
    .list.above {
      top: auto;
      bottom: calc(100% + 8px);
    }
    .note {
      margin: 0;
      padding: 14px 18px 4px;
      color: var(--muted);
      font-size: 0.9375rem;
    }
    .sr {
      position: absolute;
      width: 1px;
      height: 1px;
      margin: 0;
      overflow: hidden;
      clip-path: inset(50%);
    }
    ul {
      margin: 0;
      padding: 6px;
      list-style: none;
      overflow-y: auto;
      overscroll-behavior: contain;
      scrollbar-width: thin;
      scrollbar-color: #cfccc4 transparent;
    }
    li {
      display: grid;
      gap: 1px;
      padding: 9px 12px;
      border-radius: 12px;
      cursor: pointer;
    }
    li b {
      font-weight: 600;
    }
    li span {
      color: var(--muted);
      font-size: 0.875rem;
      line-height: 1.4;
    }
    li:hover,
    li[aria-selected='true'] {
      background: #f3f2ef;
    }
    .more {
      color: var(--accent);
      font-weight: 600;
      font-size: 0.9375rem;
    }
    .status {
      margin: 10px 0 0;
      font-size: 0.9375rem;
    }
    .status:empty {
      display: none;
    }
  `,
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
    if (chosen) return this.pick(chosen);
    // An exact name needs no address search.
    const exact = this.exact();
    if (exact) return this.pick(exact);
    if (this.text().trim().length >= 2) void this.findAddress();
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
    if (!found) return;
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
    if (only) this.pick(only);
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
    if (!this.showing()) return;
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
      if (mine !== this.request) return null;
      this.results.set(found.results);
      return found;
    } catch {
      if (mine === this.request) this.state.set('failed');
      return null;
    }
  }
}
