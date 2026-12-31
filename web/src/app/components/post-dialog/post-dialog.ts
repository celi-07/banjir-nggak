import { HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, inject, input, signal, viewChild } from '@angular/core';
import { Api } from '../../core/api';
import { I18n, Key } from '../../core/i18n';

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
  templateUrl: './post-dialog.html',
  styleUrl: './post-dialog.css',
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
    if (event.target === dialog) {
      dialog.close();
    }
  }

  protected async send(event: Event): Promise<void> {
    event.preventDefault();
    const place = this.place();
    if (!place || this.busy() || this.done()) {
      return;
    }
    if (!this.url().trim()) {
      return this.error.set('UNSUPPORTED_LINK');
    }
    if (!this.date()) {
      return this.error.set('INVALID_DATE');
    }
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
