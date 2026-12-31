import { Routes } from '@angular/router';
import { Home } from './screens/home/home';

export const routes: Routes = [
  { path: '', component: Home },
  { path: 'review', loadComponent: () => import('./screens/review/review').then((m) => m.Review) },
  { path: '**', redirectTo: '' },
];
