import { Injectable, computed, inject, signal } from '@angular/core';
import { Atelier, Format, Image } from './atelier';
import { Texte, VIDE, relire } from './phrase';

/** La création en cours. Elle survit aux changements de page. */
@Injectable({ providedIn: 'root' })
export class Brouillon {
  private a = inject(Atelier);
  readonly texte = signal<Texte>(VIDE);
  readonly contre = signal('');
  readonly exemples = signal<Image[]>([]);                   // images à suivre, trois au plus
  readonly voulue = signal('zimage');                        // le modèle demandé
  readonly guide = signal('klein');                          // celui demandé quand il y a des images d'exemple
  readonly demandee = computed(() => this.exemples().length ? this.guide() : this.voulue());
  /** Le modèle utilisé : celui demandé, ou à défaut un modèle présent sur la carte choisie. */
  readonly recette = computed(() => {
    const r = this.a.carte()?.etat.recettes, d = this.demandee();
    return !r?.length || r.includes(d) ? d : this.a.modeles(!!this.exemples().length).find(x => r.includes(x.cle))?.cle ?? d;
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
    const s = (i.sources ?? []).filter(x => !!x);
    this.exemples.set(s);
    if (this.a.recette(i.recette)?.exemples) this.guide.set(i.recette); else this.voulue.set(i.recette);
    if (s.length < (i.exemples?.length ?? 0)) this.a.dire('Une image d’exemple a été supprimée : vérifie les numéros dans ta phrase.', true);
    this.contre.set(i.contre); this.taille.set([i.largeur, i.hauteur]);
    this.graine.set(i.graine); this.nombre.set(1); this.projet.set(i.projet_id); this.parent.set(i); this.nuit.set(false);
  }

  /** Ajoute une image d'exemple, ou la retire si elle y est déjà. */
  basculer(i: Image) {
    const l = this.exemples();
    if (l.some(x => x.id === i.id)) this.exemples.set(l.filter(x => x.id !== i.id));
    else if (l.length >= 3) { this.a.dire('Trois images d’exemple au maximum. Retires-en une d’abord.', true); return; }
    else this.exemples.set([...l, i]);
    this.taille.set(null);
  }

  dimensions(): [number, number] {
    const r = this.a.recette(this.recette());
    // Une taille reprise d'une image ne vaut que pour son modèle.
    return (this.recette() === this.demandee() ? this.taille() : null) ?? (r ? (this.essai() ? r.essai : r.formats)[this.format()] : [1088, 1920]);
  }
}
