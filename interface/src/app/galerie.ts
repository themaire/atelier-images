import { Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Atelier, Image } from './atelier';
import { Icone } from './icone';

@Component({
  selector: 'app-galerie',
  imports: [FormsModule, RouterLink, Icone],
  template: `
    <header class="tete">
      <h1>{{ corbeille() ? 'Corbeille' : 'Galerie' }}</h1>
      <input type="search" [ngModel]="q()" (ngModelChange)="chercher($event)" placeholder="Un mot, une étiquette, une graine" aria-label="Chercher dans la galerie">
      <select [ngModel]="projet()" (ngModelChange)="projet.set($event)" aria-label="Projet">
        <option [ngValue]="null">Tous les projets</option>
        @for (p of a.projets(); track p.id) { <option [ngValue]="p.id">{{ p.nom }} ({{ p.images }})</option> }
      </select>
      <button type="button" [attr.aria-pressed]="favori()" (click)="favori.set(!favori())">Favoris</button>
      <button type="button" [attr.aria-pressed]="corbeille()" (click)="corbeille.set(!corbeille())">Corbeille</button>
      <a class="bouton" [href]="'/api/export' + (projet() === null ? '' : '?projet_id=' + projet())" download>Exporter {{ projet() === null ? 'tout' : 'le projet' }}</a>
    </header>
    <div class="mur large">
      @for (i of images(); track i.id) {
        <a class="tuile" [routerLink]="['/image', i.id]" [style.aspect-ratio]="i.largeur + '/' + i.hauteur" (click)="a.parcours.set({ images: images(), suite: criteres().toString() })">
          <img [src]="i.src.vignette" [alt]="i.phrase" loading="lazy">
          @if (i.favori) { <app-icone class="coeur" nom="favori" [plein]="true" /> }
        </a>
      }
    </div>
    @if (reste()) { <p class="centre"><button type="button" (click)="charger(true)">Voir la suite</button></p> }
    @if (pret() && !images().length) {
      <div class="vide"><h2>{{ corbeille() ? 'La corbeille est vide' : 'Aucune image ici' }}</h2>
        @if (!corbeille()) { <p>{{ filtre() ? 'Essaie un autre mot ou enlève un filtre.' : 'Tes images arriveront ici dès le premier calcul.' }}</p> }</div>
    }
  `,
})
export class Galerie {
  a = inject(Atelier);
  q = signal(''); projet = signal<number | null>(null); favori = signal(false); corbeille = signal(false);
  images = signal<Image[]>([]); reste = signal(false); pret = signal(false);
  filtre = computed(() => !!this.q() || this.projet() !== null || this.favori());
  private minuterie?: ReturnType<typeof setTimeout>;
  private tour = 0;

  constructor() {
    effect(() => { this.q(); this.projet(); this.favori(); this.corbeille(); this.a.images(); untracked(() => this.charger()); });
  }
  chercher(v: string) { clearTimeout(this.minuterie); this.minuterie = setTimeout(() => this.q.set(v), 250); }

  criteres() {
    const p = new URLSearchParams({ q: this.q(), favori: String(this.favori()), corbeille: String(this.corbeille()) });
    if (this.projet() !== null) p.set('projet_id', String(this.projet()));
    return p;
  }
  async charger(suite = false) {
    const tour = ++this.tour, l = this.images();
    const limite = suite ? 60 : Math.min(200, Math.max(60, l.length));
    const p = this.criteres();
    p.set('limite', String(limite));
    if (suite && l.length) p.set('avant', String(l[l.length - 1].id));
    const r = await this.a.tenter(() => this.a.api<Image[]>('images?' + p));
    if (!r || tour !== this.tour) return;       // une recherche plus récente est partie
    this.images.set(suite ? [...l, ...r] : r);
    this.reste.set(r.length === limite); this.pret.set(true);
  }
}
