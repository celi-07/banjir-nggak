import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { Api, PendingPost, PostStatus } from '../core/api';

/** For the site owner only, so it is in English and not linked from the site. */
@Component({
  selector: 'app-review',
  template: `
    <main>
      <h1>Review posts</h1>
      @if (!posts()) {
        <form (submit)="load($event)">
          <label for="token">Admin token</label>
          <input
            id="token"
            type="password"
            autocomplete="off"
            [value]="token()"
            (input)="token.set($any($event.target).value)"
          />
          <button class="button primary" type="submit">Open</button>
        </form>
      } @else {
        <div class="tabs" role="group" aria-label="Status">
          @for (s of statuses; track s) {
            <button
              type="button"
              class="button quiet"
              [attr.aria-pressed]="status() === s"
              (click)="show(s)"
            >
              {{ s.toLowerCase() }}
            </button>
          }
        </div>
        @for (post of posts(); track post.id) {
          <article>
            <h2>{{ post.area }}, {{ post.date }}</h2>
            <p>
              {{ post.platform }} · recorded floods in {{ post.date.slice(0, 4) }}:
              {{ post.floodsThatYear ?? 'not published' }}
              @if (post.flags) {
                · <b>{{ post.flags }} problem reports</b>
              }
            </p>
            <p>
              <a [href]="post.url" target="_blank" rel="noopener noreferrer">{{
                post.url
              }}</a><br />
              <a [href]="'/?at=' + post.lat + ',' + post.lon" target="_blank">See the place</a>
            </p>
            @if (status() !== 'APPROVED' || post.flags) {
              <button type="button" class="button primary" (click)="decide(post, 'APPROVED')">
                Approve
              </button>
            }
            @if (status() !== 'REJECTED') {
              <button type="button" class="button quiet" (click)="decide(post, 'REJECTED')">
                Reject
              </button>
            }
          </article>
        } @empty {
          <p>Nothing here.</p>
        }
      }
      <p role="alert">{{ error() }}</p>
    </main>
  `,
  styles: `
    main {
      width: min(720px, calc(100% - 32px));
      margin: 48px auto;
    }
    h1 {
      letter-spacing: -0.04em;
    }
    form {
      display: grid;
      gap: 8px;
      max-width: 360px;
    }
    input {
      min-height: 46px;
      padding: 8px 12px;
      border: 1.5px solid #a9a69e;
      border-radius: 12px;
    }
    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 16px;
    }
    .tabs [aria-pressed='true'] {
      border-color: var(--ink);
      border-width: 2px;
    }
    article {
      margin-bottom: 12px;
      padding: 20px;
      border-radius: 18px;
      background: #fffdfa;
      overflow-wrap: anywhere;
    }
    h2 {
      margin: 0;
      font-size: 1.125rem;
    }
    article p {
      margin: 6px 0 12px;
    }
    article .button {
      margin-right: 8px;
    }
  `,
})
export class Review {
  private readonly api = inject(Api);
  protected readonly statuses: PostStatus[] = ['PENDING', 'APPROVED', 'REJECTED'];
  /** Kept only in this page's memory. */
  protected readonly token = signal('');
  protected readonly status = signal<PostStatus>('PENDING');
  protected readonly posts = signal<PendingPost[] | null>(null);
  protected readonly error = signal('');

  protected load(event: Event): void {
    event.preventDefault();
    void this.show('PENDING');
  }

  protected async show(status: PostStatus): Promise<void> {
    await this.run(async () => {
      this.posts.set(await this.api.posts(this.token(), status));
      this.status.set(status);
    });
  }

  protected async decide(post: PendingPost, status: PostStatus): Promise<void> {
    await this.run(async () => {
      await this.api.decide(this.token(), post.id, status);
      this.posts.update((list) => list?.filter((p) => p.id !== post.id) ?? null);
    });
  }

  private async run(action: () => Promise<void>): Promise<void> {
    this.error.set('');
    try {
      await action();
    } catch (e) {
      this.error.set(
        e instanceof HttpErrorResponse && e.status === 401
          ? 'That token is not correct.'
          : 'That did not work. Try again.',
      );
    }
  }
}
