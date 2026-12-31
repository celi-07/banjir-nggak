import { Component, computed, inject, input } from '@angular/core';
import { YearCount } from '../../core/api';
import { I18n } from '../../core/i18n';

/** Bars by year with the number on each, plus the same data as a table. */
@Component({
  selector: 'app-year-bars',
  templateUrl: './year-bars.html',
  styleUrl: './year-bars.css',
})
export class YearBars {
  protected readonly i18n = inject(I18n);
  readonly years = input.required<YearCount[]>();
  readonly height = input(130);
  protected readonly max = computed(() => Math.max(0, ...this.years().map((y) => y.events)));
}
