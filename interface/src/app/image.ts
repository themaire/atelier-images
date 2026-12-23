import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Atelier, Image, duree } from './atelier';
import { Brouillon } from './brouillon';
import { Icone } from './icone';

@Component({
  selector: 'app-image',
  host: { '(document:keydown)': 'touche($event)' },
  imports: [FormsModule, RouterLink, Icone],
  template: `
    @if (i(); as i) {
      <div class="vue">
        <div class="visionneuse">
        <button type="button" class="icone" (click)="aller(-1)" [disabled]="!precedente()" title="Image précédente (flèche gauche)" aria-label="Image précédente"><app-icone nom="gauche" /></button>
        <a class="grande" [href]="i.src.fichier" target="_blank" title="Ouvrir en taille réelle">
          <img [src]="i.src.fichier" [alt]="i.phrase" [width]="i.largeur" [height]="i.hauteur">
        </a>
        <button type="button" class="icone" (click)="aller(1)" [disabled]="!suivante()" title="Image suivante (flèche droite)" aria-label="Image suivante"><app-icone nom="droite" /></button>
        </div>
        <aside>
          <div class="rangee">
            <h1>Image {{ i.id }}</h1>
            <button type="button" class="icone" [attr.aria-pressed]="!!i.favori" (click)="changer({ favori: !i.favori })" aria-label="Favori"><app-icone nom="favori" [plein]="!!i.favori" /></button>
          </div>
          <p class="phrase">{{ i.phrase }}</p>
          @if (i.corbeille) {
            <div class="actions">
              <button type="button" class="principal" (click)="changer({ corbeille: false })">Restaurer</button>
              <button type="button" class="danger" (click)="supprimer(i)">{{ sur() ? 'Confirmer la suppression' : 'Supprimer définitivement' }}</button>
            </div>
          } @else {
            <div class="actions">
              @if (i.origine === 'calcul') {
                <button type="button" class="principal" (click)="repartir(i)">Repartir de là</button>
                <button type="button" (click)="cousines(i)">4 cousines</button>
              }
              <button type="button" (click)="prendre(i)" title="La prochaine création suivra cette image et ta phrase">Prendre en exemple</button>
              <a class="bouton" [href]="i.src.fichier + '&telecharger=true'">Télécharger</a>
              <button type="button" (click)="changer({ corbeille: true })">Mettre à la corbeille</button>
            </div>
          }
          <dl>
            @if (i.origine === 'calcul') {
            <dt>Graine</dt><dd>{{ i.graine }}</dd>
            <dt>Modèle</dt><dd>{{ a.recette(i.recette)?.nom ?? i.recette }}</dd>
            <dt>Réglages</dt><dd>{{ reglages() }}</dd>
            @if (i.contre) { <dt>Refusé</dt><dd>{{ i.contre }}</dd> }
            } @else { <dt>Origine</dt><dd>Image importée par toi</dd> }
            <dt>Taille</dt><dd>{{ i.largeur }} × {{ i.hauteur }}</dd>
            @if (i.origine === 'calcul') { <dt>Calcul</dt><dd>{{ duree(i.calcul_s) }}@if (i.machine) {, {{ i.machine }}}</dd> }
            <dt>{{ i.origine === 'calcul' ? 'Créée' : 'Ajoutée' }}</dt><dd>{{ date(i.cree_le) }}</dd>
          </dl>
          @if (i.sources?.length) {
            <h2>Images d’exemple suivies</h2>
            <div class="vignettes">
              @for (s of i.sources; track $index) {
                <figure>@if (s) { <a [routerLink]="['/image', s.id]"><img [src]="s.src.vignette" [alt]="s.phrase"></a> } @else { <span class="manque">Supprimée</span> }<figcaption>Image {{ $index + 1 }}</figcaption></figure>
              }
            </div>
          }
          <label for="projet">Projet</label>
          <select id="projet" [ngModel]="i.projet_id" (ngModelChange)="changer({ projet_id: $event })">
            <option [ngValue]="null">Aucun</option>
            @for (p of a.projets(); track p.id) { <option [ngValue]="p.id">{{ p.nom }}</option> }
          </select>
          <label for="etiquettes">Étiquettes</label>
          <input id="etiquettes" [ngModel]="i.etiquettes" [ngModelOptions]="{ updateOn: 'blur' }" (ngModelChange)="changer({ etiquettes: $event })" placeholder="mer, hiver, affiche" maxlength="500">

          @if (i.ascendants?.length || i.descendants?.length) {
            <h2>Arbre généalogique</h2>
            <ol class="arbre">
              @for (x of i.ascendants; track x.id) { <li><a [routerLink]="['/image', x.id]"><img [src]="x.src.vignette" [alt]="x.phrase"></a><span>{{ lien(x) }}</span></li> }
              <li class="ici"><img [src]="i.src.vignette" alt=""><span>{{ lien(i) }}, cette image</span></li>
              @for (x of i.descendants; track x.id) { <li class="enfant"><a [routerLink]="['/image', x.id]"><img [src]="x.src.vignette" [alt]="x.phrase"></a><span>{{ lien(x) }}</span></li> }
            </ol>
          }
        </aside>
      </div>
    } @else if (absente()) { <div class="vide"><h2>Cette image n’existe plus</h2><p><a routerLink="/galerie">Retour à la galerie</a></p></div> }
  `,
})
export class VueImage {
  id = input.required<string>();
  a = inject(Atelier);
  private b = inject(Brouillon);
  private routeur = inject(Router);
  duree = duree;
  i = signal<Image | null>(null);
  absente = signal(false);
  sur = signal(false);
  reglages = computed(() => { const r = this.i()?.reglages ?? {}; return `${r['etapes']} étapes, cfg ${r['cfg']}, ${r['echantillonneur']}`; });

  private rang = computed(() => this.a.parcours().images.findIndex(x => String(x.id) === this.id()));
  precedente = computed(() => this.rang() > 0 ? this.a.parcours().images[this.rang() - 1] : undefined);
  suivante = computed(() => this.rang() >= 0 ? this.a.parcours().images[this.rang() + 1] : undefined);

  constructor() {
    effect(() => { const id = this.id(); this.a.images(); untracked(() => this.charger(id)); });
    // Les voisines sont chargées d'avance, pour passer de l'une à l'autre sans attendre.
    effect(() => { for (const x of [this.suivante(), this.precedente()]) if (x) new globalThis.Image().src = x.src.fichier; });
  }

  aller(sens: -1 | 1) {
    const x = sens < 0 ? this.precedente() : this.suivante();
    // Une seule étape dans l'historique : « Précédent » ramène à la galerie.
    if (x) this.routeur.navigate(['/image', x.id], { replaceUrl: true });
  }
  touche(e: KeyboardEvent) {
    const sens = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
    if (!sens || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || (e.target as HTMLElement).closest?.('input, select, textarea')) return;
    e.preventDefault();
    this.aller(sens);
  }

  /** Prépare les voisines : la suite de la liste en cours, ou la galerie si on arrive directement sur l'image. */
  private async entourer(i: Image) {
    const p = this.a.parcours(), l = p.images, rang = l.findIndex(x => x.id === i.id);
    if (rang >= 0 && (rang < l.length - 1 || p.suite === null)) return;
    const suite = rang >= 0 ? p.suite! : `corbeille=${!!i.corbeille}`;
    const lire = (q: string) => this.a.api<Image[]>(`images?${suite}&${q}`).catch(() => null);
    let images = rang >= 0 ? null : await lire('limite=200');
    if (images && !images.some(x => x.id === i.id)) images = null;
    if (!images) {
      const apres = await lire(`limite=60&avant=${i.id}`);
      if (!apres) return;
      images = [...(rang >= 0 ? l : [i]), ...apres];
    }
    if (this.a.parcours() === p) this.a.parcours.set({ images, suite: images.at(-1)!.id === i.id ? null : suite });
  }

  async charger(id: string) {
    if (String(this.i()?.id) !== id) {
      this.i.set(this.a.parcours().images.find(x => String(x.id) === id) ?? null);      // affichée tout de suite, complétée ensuite
      this.sur.set(false); this.absente.set(false);
    }
    try { const x = await this.a.api<Image>('images/' + encodeURIComponent(id)); if (this.id() === id) { this.i.set(x); this.entourer(x); } }
    catch { if (this.id() === id && !this.i()?.ascendants) { this.i.set(null); this.absente.set(true); } }
  }
  date(d: string) { return new Date(d.replace(' ', 'T') + 'Z').toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' }); }
  lien(x: Image) { return ({ cousine: 'Cousine', graine: 'Même graine', reprise: 'Reprise' } as Record<string, string>)[x.lien ?? ''] ?? 'Origine'; }

  async changer(v: Record<string, unknown>) {
    const x = await this.a.tenter(() => this.a.api<Image>('images/' + this.i()!.id, 'PATCH', v));
    if (!x) return;
    this.i.update(i => i?.id === x.id ? { ...i, ...x } : i);
    this.a.parcours.update(p => ({ ...p, images: p.images.map(y => y.id === x.id ? x : y) }));
    if ('corbeille' in v) this.a.dire(v['corbeille'] ? 'Mise à la corbeille' : 'Image restaurée');
    this.a.rafraichirImages(); this.a.rafraichirProjets();
  }
  prendre(i: Image) {
    if (!this.b.exemples().some(x => x.id === i.id)) this.b.basculer(i);
    this.routeur.navigateByUrl('/');
  }
  repartir(i: Image) { this.b.reprendre(i); this.routeur.navigateByUrl('/'); }
  async cousines(i: Image) {
    await this.a.tenter(() => this.a.api(`images/${i.id}/cousines`, 'POST', { nombre: 4 }), '4 cousines ajoutées à la file');
    this.a.suivre();
  }
  async supprimer(i: Image) {
    if (!this.sur()) { this.sur.set(true); return; }
    if (await this.a.tenter(() => this.a.api('images/' + i.id, 'DELETE'), 'Image supprimée')) {
      this.a.parcours.update(p => ({ ...p, images: p.images.filter(x => x.id !== i.id) }));
      this.routeur.navigateByUrl('/galerie');
    }
  }
}
