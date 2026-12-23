import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', title: 'Créer · L’Atelier', loadComponent: () => import('./creer').then(m => m.Creer) },
  { path: 'projets', title: 'Projets · L’Atelier', loadComponent: () => import('./projets').then(m => m.Projets) },
  { path: 'projet/:id', title: 'Projet · L’Atelier', loadComponent: () => import('./projet').then(m => m.PageProjet) },
  { path: 'galerie', title: 'Galerie · L’Atelier', loadComponent: () => import('./galerie').then(m => m.Galerie) },
  { path: 'image/:id', title: 'Image · L’Atelier', loadComponent: () => import('./image').then(m => m.VueImage) },
  { path: 'file', title: 'File · L’Atelier', loadComponent: () => import('./file').then(m => m.File) },
  { path: 'reglages', title: 'Réglages · L’Atelier', loadComponent: () => import('./reglages').then(m => m.PageReglages) },
  { path: 'aide', title: 'Aide · L’Atelier', loadComponent: () => import('./aide').then(m => m.Aide) },
  { path: '**', redirectTo: '' },
];
