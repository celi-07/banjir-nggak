import { Component, computed, inject, input } from '@angular/core';
import { YearCount } from '../core/api';
import { I18n } from '../core/i18n';

/** Bars by year with the number on each, plus the same data as a table. */
@Component({
  selector: 'app-year-bars',
  template: `
    <div class="bars" aria-hidden="true" [style.height.px]="height()">
      @for (y of years(); track y.year) {
        <div class="bar">
          <div class="plot">
            <span class="value">{{ i18n.number(y.events) }}</span>
            <i [style.height]="'calc((100% - 20px) * ' + (max() ? y.events / max() : 0) + ')'"></i>
          </div>
          <span class="year">{{ y.year }}</span>
        </div>
      }
    </div>
    <details>
      <summary>{{ i18n.t('asTable') }}</summary>
      <table>
        <thead>
          <tr>
            <th scope="col">{{ i18n.t('year') }}</th>
            <th scope="col">{{ i18n.t('events') }}</th>
          </tr>
        </thead>
        <tbody>
          @for (y of years(); track y.year) {
            <tr>
              <th scope="row">{{ y.year }}</th>
              <td>{{ i18n.number(y.events) }}</td>
            </tr>
          }
        </tbody>
      </table>
    </details>
  `,
  styles: `
    .bars {
      display: grid;
      grid-auto-flow: column;
      grid-auto-columns: minmax(0, 1fr);
      gap: 6px;
    }
    .bar {
      display: flex;
      flex-direction: column;
      min-height: 0;
    }
    .plot {
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: flex-end;
      min-height: 0;
    }
    i {
      display: block;
      flex: none;
      border-radius: 4px 4px 0 0;
      background: #257de0;
    }
    .value {
      flex: none;
      height: 20px;
      font-size: 0.8125rem;
      font-weight: 600;
      line-height: 1.2;
      text-align: center;
      color: var(--ink);
      font-variant-numeric: tabular-nums;
    }
    .year {
      flex: none;
      padding-top: 5px;
      border-top: 1px solid var(--line-strong);
      font-size: 0.75rem;
      line-height: 1.3;
      text-align: center;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }
    details {
      margin-top: 8px;
      font-size: 0.875rem;
    }
    summary {
      display: inline-block;
      min-height: 32px;
      padding: 5px 0;
      color: var(--muted);
      text-decoration: underline;
      text-underline-offset: 3px;
      cursor: pointer;
    }
    table {
      border-collapse: collapse;
      min-width: 200px;
    }
    th,
    td {
      padding: 4px 18px 4px 0;
      border-bottom: 1px solid var(--line);
      text-align: left;
      font-weight: 500;
    }
    td {
      text-align: right;
      font-variant-numeric: tabular-nums;
    }
  `,
})
export class YearBars {
  protected readonly i18n = inject(I18n);
  readonly years = input.required<YearCount[]>();
  readonly height = input(130);
  protected readonly max = computed(() => Math.max(0, ...this.years().map((y) => y.events)));
}
