import { Component, computed, inject, output, signal } from '@angular/core';
import { Api, SearchResult } from '../core/api';
import { I18n } from '../core/i18n';

/**
 * Kelurahan names appear while you type. Addresses are looked up only when you
 * press Enter, because OpenStreetMap does not allow search-as-you-type.
 */
@Component({
  selector: 'app-search-box',
  template: `
    <form role="search" (submit)="submit($event)">
      <label for="place">{{ i18n.t('searchLabel') }}</label>
      <div class="field">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="9" cy="9" r="5.5" /><path d="m13.2 13.200 4 4" /></svg>
        <input
          id="place" type="text" autocomplete="off" spellcheck="false" enterkeyhint="search" maxlength="160"
          role="combobox" aria-autocomplete="list" aria-controls="places"
          [attr.aria-expanded]="open()" [attr.aria-activedescendant]="active() >= 0 ? 'place-' + active() : null"
          [placeholder]="i18n.t('searchHint')" [value]="text()"
          (input)="type($any($event.target).value)" (keydown)="key($event)" (blur)="closeSoon()" (focus)="reopen()" />
        <button class="button primary" type="submit">{{ i18n.t('searchButton') }}</button>
      </div>
      <ul id="places" role="listbox" [attr.aria-label]="i18n.t('searchLabel')" [hidden]="!open()">
        @for (item of results(); track $index) {
          <li role="option" [id]="'place-' + $index" [attr.aria-selected]="active() === $index"
              (pointerdown)="$event.preventDefault()" (click)="pick(item)">
            <b>{{ item.name }}</b><span>{{ item.detail }}</span>
          </li>
        }
        @if (canSearchAddress()) {
          <li role="option" class="more" [id]="'place-' + results().length" [attr.aria-selected]="active() === results().length"
              (pointerdown)="$event.preventDefault()" (click)="findAddress()">{{ i18n.t('searchAddress', { q: text().trim() }) }}</li>
        }
      </ul>
      <p class="status" role="status">{{ message() }}</p>
    </form>
  `,
  styles: `
    form { position: relative; }
    label { display: block; margin-bottom: 8px; font-size: .875rem; font-weight: 600; }
    .field { display: flex; align-items: center; gap: 10px; padding: 6px 6px 6px 16px; border: 1.5px solid var(--line-strong);
      border-radius: 16px; background: #fff; box-shadow: 0 14px 34px #1a19161f; }
    .field:focus-within { border-color: var(--ink); outline: 3px solid var(--accent); outline-offset: 2px; }
    svg { flex: none; width: 20px; height: 20px; fill: none; stroke: var(--muted); stroke-width: 2; stroke-linecap: round; }
    input { flex: 1; min-width: 0; min-height: 46px; border: 0; outline: 0; background: none; color: var(--ink); font-size: 1rem; }
    input::placeholder { color: #6f6d68; opacity: 1; }
    ul { position: absolute; z-index: 5; inset-inline: 0; top: calc(100% - var(--status, 0px)); margin: 6px 0 0; padding: 6px; list-style: none;
      border: 1px solid var(--line); border-radius: 16px; background: #fff; box-shadow: 0 24px 50px #1a191633; max-height: 330px; overflow: auto; }
    form:has(.status:not(:empty)) ul { top: 92px; }
    li { display: grid; gap: 1px; padding: 9px 12px; border-radius: 10px; cursor: pointer; }
    li b { font-weight: 600; }
    li span { color: var(--muted); font-size: .875rem; line-height: 1.4; }
    li:hover, li[aria-selected='true'] { background: #f3f2ef; }
    .more { color: var(--accent); font-weight: 600; font-size: .9375rem; }
    .status { margin: 10px 0 0; font-size: .9375rem; }
    .status:empty { display: none; }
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
  protected readonly state = signal<'idle' | 'searching' | 'none' | 'down' | 'failed'>('idle');
  private readonly addressDone = signal(false);

  protected readonly canSearchAddress = computed(() => this.text().trim().length >= 3 && !this.addressDone());
  protected readonly open = computed(() => this.showing() && (this.results().length > 0 || this.canSearchAddress()));
  protected readonly message = computed(() => {
    switch (this.state()) {
      case 'searching': return this.i18n.t('searching');
      case 'none': return this.i18n.t('noMatch');
      case 'down': return this.i18n.t('addressDown');
      case 'failed': return this.i18n.t('loadFailed');
      default: return '';
    }
  });

  private request = 0;
  private timer?: ReturnType<typeof setTimeout>;

  protected type(value: string): void {
    this.text.set(value);
    this.active.set(-1);
    this.addressDone.set(false);
    this.state.set('idle');
    this.showing.set(true);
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
      this.showing.set(true);
      const step = event.key === 'ArrowDown' ? 1 : -1;
      this.active.update((i) => (i < 0 && step < 0 ? count - 1 : (i + step + count) % count));
    }
  }

  protected submit(event: Event): void {
    event.preventDefault();
    const chosen = this.results()[this.active()];
    if (chosen) return this.pick(chosen);
    // An exact kelurahan name needs no address search.
    const name = this.text().trim().toLowerCase();
    const exact = this.results().find((r) => r.areaId !== null && r.name.toLowerCase() === name);
    if (exact) return this.pick(exact);
    if (name.length >= 2) void this.findAddress();
  }

  protected async findAddress(): Promise<void> {
    clearTimeout(this.timer);
    this.state.set('searching');
    const found = await this.load(true);
    if (!found) return;
    this.addressDone.set(true);
    this.active.set(-1);
    this.showing.set(true);
    this.state.set(found.addressSearchFailed ? 'down' : found.results.length ? 'idle' : 'none');
    if (found.results.length === 1 && !found.addressSearchFailed) this.pick(found.results[0]);
  }

  protected pick(item: SearchResult): void {
    this.text.set(item.name);
    this.showing.set(false);
    this.state.set('idle');
    this.picked.emit(item);
  }

  protected reopen(): void {
    this.showing.set(true);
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
