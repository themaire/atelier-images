import { Injectable, inject, signal } from '@angular/core';
import { Atelier, Format, Image } from './atelier';
import { Texte, VIDE, relire } from './phrase';

/** La création en cours. Elle survit aux changements de page. */
@Injectable({ providedIn: 'root' })
export class Brouillon {
  private a = inject(Atelier);
  readonly texte = signal<Texte>(VIDE);
  readonly contre = signal('');
  readonly recette = signal('zimage');
  readonly format = signal<Format>('vertical');
  readonly essai = signal(false);
  readonly taille = signal<[number, number] | null>(null);   // taille exacte d'une image reprise
  readonly nombre = signal(1);
  readonly graine = signal<number | null>(null);
  readonly machine = signal<number | null>(null);
  readonly projet = signal<number | null>(null);
  readonly parent = signal<Image | null>(null);
  readonly nuit = signal(false);
  private pret = false;

  preparer() {
    const r = this.a.reglages();
    if (this.pret || !r) return;
    this.pret = true;
    this.recette.set(r.recette); this.format.set(r.format);
  }

  reprendre(i: Image) {
    this.pret = true;
    this.texte.set(relire(i.phrase, i.champs));
    this.contre.set(i.contre); this.recette.set(i.recette); this.taille.set([i.largeur, i.hauteur]);
    this.graine.set(i.graine); this.nombre.set(1); this.projet.set(i.projet_id); this.parent.set(i); this.nuit.set(false);
  }

  dimensions(): [number, number] {
    const r = this.a.recette(this.recette());
    return this.taille() ?? (r ? (this.essai() ? r.essai : r.formats)[this.format()] : [1088, 1920]);
  }
}
