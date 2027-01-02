import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { Api, PendingPost, PostStatus } from '../../core/api';

/** For the site owner only, so it is in English and not linked from the site. */
@Component({
  selector: 'app-review',
  templateUrl: './review.html',
  styleUrl: './review.css',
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
