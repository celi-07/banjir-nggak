import { HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, inject, input, signal, viewChild } from '@angular/core';
import { Api } from '../core/api';
import { I18n, Key } from '../core/i18n';

const REASONS: readonly Key[] = [
  'UNSUPPORTED_LINK',
  'INVALID_DATE',
  'OUTSIDE_INDONESIA',
  'ALREADY_SENT',
  'TOO_MANY_REQUESTS',
  'POSTS_CLOSED',
];

@Component({
  selector: 'app-post-dialog',
  template: `
    <dialog #dialog aria-labelledby="post-title" (click)="closeOutside($event)">
      <form (submit)="send($event)" novalidate>
        <h2 id="post-title">{{ i18n.t('formTitle') }}</h2>
        @if (done()) {
          <p role="status">{{ i18n.t('formDone') }}</p>
          <div class="actions">
            <button type="button" class="button primary" (click)="dialog.close()">
              {{ i18n.t('close') }}
            </button>
          </div>
        } @else if (place(); as p) {
          <p class="lead">{{ i18n.t('formLead') }}</p>
          <p class="place">
            <span>{{ i18n.t('formPlace') }}</span><b>{{ p.name }}</b>
          </p>
          <label for="post-url">{{ i18n.t('formUrl') }}</label>
          <input
            id="post-url"
            type="url"
            inputmode="url"
            autocomplete="off"
            placeholder="https://"
            aria-describedby="post-hint post-error"
            [attr.aria-invalid]="error() === 'UNSUPPORTED_LINK'"
            [value]="url()"
            (input)="url.set($any($event.target).value)"
          />
          <small id="post-hint">{{ i18n.t('formUrlHint') }}</small>
          <label for="post-date">{{ i18n.t('formDate') }}</label>
          <input
            id="post-date"
            type="date"
            min="2007-01-01"
            [max]="today"
            aria-describedby="post-error"
            [attr.aria-invalid]="error() === 'INVALID_DATE'"
            [value]="date()"
            (input)="date.set($any($event.target).value)"
          />
          <p id="post-error" class="error" role="alert">{{ error() ? i18n.t(error()!) : '' }}</p>
          <div class="actions">
            <button type="button" class="button quiet" (click)="dialog.close()">
              {{ i18n.t('cancel') }}
            </button>
            <button type="submit" class="button primary" [disabled]="busy()">
              {{ i18n.t(busy() ? 'formSending' : 'formSend') }}
            </button>
          </div>
        } @else {
          <p>{{ i18n.t('formNoPlace') }}</p>
          <div class="actions">
            <button type="button" class="button primary" (click)="dialog.close()">
              {{ i18n.t('close') }}
            </button>
          </div>
        }
      </form>
    </dialog>
  `,
  styles: `
    dialog {
      width: min(460px, calc(100% - 32px));
      padding: 0;
      border: 0;
      border-radius: 24px;
      background: #fffdfa;
      color: var(--ink);
      box-shadow: 0 40px 90px #1a191666;
    }
    dialog::backdrop {
      background: #1a191680;
    }
    form {
      padding: 28px;
    }
    h2 {
      margin: 0 0 6px;
      font-size: 1.5rem;
      letter-spacing: -0.03em;
    }
    p {
      margin: 0;
    }
    .lead {
      color: var(--muted);
    }
    .place {
      display: grid;
      margin-top: 16px;
      padding: 12px 14px;
      border-radius: 12px;
      background: #f3f2ef;
      line-height: 1.4;
    }
    .place span {
      font-size: 0.8125rem;
      color: var(--muted);
    }
    label {
      display: block;
      margin: 16px 0 6px;
      font-size: 0.9375rem;
      font-weight: 600;
    }
    input {
      width: 100%;
      min-height: 46px;
      padding: 8px 12px;
      border: 1.5px solid #a9a69e;
      border-radius: 12px;
      background: #fff;
      color: var(--ink);
    }
    input[aria-invalid='true'] {
      border-color: var(--accent);
    }
    small {
      display: block;
      margin-top: 5px;
      font-size: 0.8125rem;
      line-height: 1.4;
      color: var(--muted);
    }
    .error {
      margin-top: 12px;
      font-size: 0.9375rem;
      font-weight: 600;
      color: var(--accent-hover);
    }
    .error:empty {
      display: none;
    }
    .actions {
      display: flex;
      justify-content: flex-end;
      gap: 10px;
      margin-top: 22px;
    }
  `,
})
export class PostDialog {
  protected readonly i18n = inject(I18n);
  private readonly api = inject(Api);
  private readonly dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  readonly place = input<{ name: string; lat: number; lon: number } | null>(null);

  protected readonly url = signal('');
  protected readonly date = signal('');
  protected readonly busy = signal(false);
  protected readonly done = signal(false);
  protected readonly error = signal<Key | null>(null);
  protected readonly today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Jakarta' });

  open(): void {
    this.done.set(false);
    this.error.set(null);
    this.dialog().nativeElement.showModal();
  }

  /** Must not return a value: Angular cancels the click when a handler returns false. */
  protected closeOutside(event: Event): void {
    const dialog = this.dialog().nativeElement;
    if (event.target === dialog) dialog.close();
  }

  protected async send(event: Event): Promise<void> {
    event.preventDefault();
    const place = this.place();
    if (!place || this.busy() || this.done()) return;
    if (!this.url().trim()) return this.error.set('UNSUPPORTED_LINK');
    if (!this.date()) return this.error.set('INVALID_DATE');
    this.busy.set(true);
    this.error.set(null);
    try {
      await this.api.sendPost({
        url: this.url().trim(),
        date: this.date(),
        lat: place.lat,
        lon: place.lon,
      });
      this.done.set(true);
      this.url.set('');
      this.date.set('');
    } catch (e) {
      const reason = e instanceof HttpErrorResponse ? (e.error?.detail as Key) : null;
      this.error.set(reason && REASONS.includes(reason) ? reason : 'sendFailed');
    } finally {
      this.busy.set(false);
    }
  }
}
