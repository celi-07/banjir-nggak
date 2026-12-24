import { Routes } from '@angular/router';
import { Home } from './home/home';

export const routes: Routes = [
  { path: '', component: Home },
  { path: 'review', loadComponent: () => import('./review/review').then((m) => m.Review) },
  { path: '**', redirectTo: '' },
];
