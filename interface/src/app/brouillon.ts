import { Injectable, computed, inject, signal } from '@angular/core';
import { Atelier, Format, Image } from './atelier';
import { Texte, VIDE, relire } from './phrase';

/** La création en cours. Elle survit aux changements de page. */
@Injectable({ providedIn: 'root' })
export class Brouillon {
  private a = inject(Atelier);
  readonly texte = signal<Texte>(VIDE);
  readonly contre = signal('');
  readonly voulue = signal('zimage');                        // le modèle demandé
  /** Le modèle utilisé : celui demandé, ou à défaut un modèle présent sur la carte choisie. */
  readonly recette = computed(() => {
    const r = this.a.carte()?.etat.recettes;
    return !r?.length || r.includes(this.voulue()) ? this.voulue() : r[0];
  });
  readonly format = signal<Format>('vertical');
  readonly essai = signal(false);
  readonly taille = signal<[number, number] | null>(null);   // taille exacte d'une image reprise
  readonly nombre = signal(1);
  readonly graine = signal<number | null>(null);
  readonly projet = signal<number | null>(null);
  readonly parent = signal<Image | null>(null);
  readonly nuit = signal(false);
  private pret = false;

  preparer() {
    const r = this.a.reglages();
    if (this.pret || !r) return;
    this.pret = true;
    this.voulue.set(r.recette); this.format.set(r.format);
  }

  reprendre(i: Image) {
    this.pret = true;
    this.texte.set(relire(i.phrase, i.champs));
    this.contre.set(i.contre); this.voulue.set(i.recette); this.taille.set([i.largeur, i.hauteur]);
    this.graine.set(i.graine); this.nombre.set(1); this.projet.set(i.projet_id); this.parent.set(i); this.nuit.set(false);
  }

  dimensions(): [number, number] {
    const r = this.a.recette(this.recette());
    // Une taille reprise d'une image ne vaut que pour son modèle.
    return (this.recette() === this.voulue() ? this.taille() : null) ?? (r ? (this.essai() ? r.essai : r.formats)[this.format()] : [1088, 1920]);
  }
}
