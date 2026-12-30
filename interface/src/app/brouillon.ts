import { Injectable, computed, inject, signal } from '@angular/core';
import { Atelier, Format, Image } from './atelier';
import { Champs, Texte, VIDE, relire } from './phrase';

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
  /** La façon d'écrire attendue par le modèle, pour la traduction. */
  readonly ecriture = computed(() => this.recette() === 'qwen21' && !this.exemples().length ? 'zimage' : this.recette());
  readonly format = signal<Format>('vertical');
  readonly essai = signal(false);
  readonly taille = signal<[number, number] | null>(null);   // taille exacte d'une image reprise
  readonly nombre = signal(1);
  readonly graine = signal<number | null>(null);
  readonly projet = signal<number | null>(null);
  readonly parent = signal<Image | null>(null);
  readonly nuit = signal(false);
  /** Ce qui a remplacé la phrase, pour pouvoir revenir en arrière. */
  readonly origine = signal<{ texte: Texte; service: string; action: 'enrichir' | 'anglais' | 'francais' | 'decrire' } | null>(null);
  readonly decrite = signal<number | null>(null);            // l'image en cours de description
  readonly saitDecrire = computed(() => { const o = this.a.traduction()?.ollama; return !!o?.url && !!o.modele; });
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
    if (i.exemples?.length) this.guide.set(i.recette); else this.voulue.set(i.recette);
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

  /** Remplace la phrase par la description d'une image. Rend vrai si c'est fait. */
  async decrire(i: Image): Promise<boolean> {
    if (this.decrite() !== null) return false;
    const texte = this.texte();
    this.decrite.set(i.id);
    const r = await this.a.tenter(() => this.a.api<{ phrase: string; champs: Champs; service: string }>(`images/${i.id}/decrire`, 'POST', { recette: this.voulue() === 'sdxl' ? 'sdxl' : 'zimage' }));
    this.decrite.set(null);
    if (!r) return false;
    if (this.texte() !== texte) { this.a.dire('Ta phrase a changé entre-temps : elle est gardée, sans la description.', true); return false; }
    this.texte.set(relire(r.phrase, r.champs));
    this.origine.set({ texte, service: r.service, action: 'decrire' });
    return true;
  }

  dimensions(): [number, number] {
    const r = this.a.recette(this.recette());
    // Une taille reprise d'une image ne vaut que pour son modèle.
    return (this.recette() === this.demandee() ? this.taille() : null) ?? (r ? (this.essai() ? r.essai : r.formats)[this.format()] : [1088, 1920]);
  }
}
