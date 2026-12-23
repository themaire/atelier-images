import { Component, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Atelier, Projet } from './atelier';

@Component({
  selector: 'app-projets',
  imports: [FormsModule, RouterLink],
  template: `
    <header class="tete"><h1>Projets</h1>
      <form class="rangee" (ngSubmit)="creer()">
        <input name="nom" [(ngModel)]="nom" placeholder="Nom du projet" aria-label="Nom du nouveau projet" maxlength="120">
        <button class="principal" [disabled]="!nom.trim()">Créer le projet</button>
      </form>
    </header>
    <div class="projets">
      @for (p of a.projets(); track p.id) {
        <a [routerLink]="['/projet', p.id]">
          <div class="apercu">@for (i of p.apercu; track i) { <img [src]="'/api/images/' + i + '/vignette'" alt="" loading="lazy"> }</div>
          <strong>{{ p.nom }}</strong><small>{{ p.images }} {{ p.images > 1 ? 'images' : 'image' }}</small>
        </a>
      }
    </div>
    @if (!a.projets().length) { <div class="vide"><h2>Pas encore de projet</h2><p>Un projet réunit tes images d’exemple et celles que tu crées. Donne-lui un nom pour commencer.</p></div> }
  `,
})
export class Projets {
  a = inject(Atelier);
  private routeur = inject(Router);
  nom = '';
  constructor() { this.a.rafraichirProjets(); }
  async creer() {
    const p = await this.a.tenter(() => this.a.api<Projet>('projets', 'POST', { nom: this.nom }));
    if (p) { await this.a.rafraichirProjets(); this.routeur.navigate(['/projet', p.id]); }
  }
}
