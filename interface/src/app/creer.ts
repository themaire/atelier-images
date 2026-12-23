import { Component, computed, effect, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Atelier, Format, Phrase, duree } from './atelier';
import { Brouillon } from './brouillon';
import { CarteEteinte } from './carte-eteinte';
import { Champ, Champs, Texte, VIDE, conseils, editer, relire, remplir, valeur, valeurs } from './phrase';

type Action = 'enrichir' | 'anglais' | 'francais';

@Component({
  selector: 'app-creer',
  imports: [FormsModule, RouterLink, CarteEteinte],
  template: `
    <div class="creer">
      <form class="etabli" (ngSubmit)="lancer()">
        <h1>Créer</h1>
        @if (b.parent(); as p) {
          <div class="reprise">
            <img [src]="p.src.vignette" alt="">
            <p>Tu repars de l’image {{ p.id }}. Garde la graine et change un mot pour voir son effet.
              <button type="button" class="lien" (click)="detacher()">Repartir de zéro</button></p>
          </div>
        }

        <div class="rangee ligne-phrase">
          <label for="phrase">Ta phrase</label>
          @if (a.traduction(); as t) {
            @if (t.pret) {
              <span class="boutons">
                @for (x of actions; track x.cle) {
                  @if (x.cle !== 'enrichir' || t.service !== 'google') { <button type="button" (click)="traduire(x.cle)" [disabled]="!!traduit() || !b.texte().phrase.trim()" [title]="x.aide + ' Ta phrase est envoyée à ' + t.noms[t.service] + '.'">{{ traduit() === x.cle ? 'En cours…' : x.nom }}</button> }
                }
              </span>
            }
            @else { <a class="bouton" routerLink="/reglages" fragment="traduction">Activer la traduction</a> }
          }
        </div>
        <textarea id="phrase" name="phrase" rows="5" lang="en" [readonly]="!!traduit()" [ngModel]="b.texte().phrase" (ngModelChange)="b.texte.set(editer(b.texte(), $event))"
          (keydown.control.enter)="lancer()" placeholder="A lighthouse on a cliff at dusk, waves below, warm light in the window, wide shot"></textarea>
        @if (origine(); as o) { <p class="conseil">{{ o.action === 'enrichir' ? 'Enrichi' : 'Traduit' }} par {{ o.service }}. @if (o.action === 'enrichir') { Relis les ajouts : ils sont aussi dans la phrase guidée. } @if (o.action === 'francais') { Avant de créer, remets ta phrase en anglais. } <button type="button" class="lien" (click)="b.texte.set(o.texte); origine.set(null)">{{ o.action === 'francais' ? 'Revenir à la version d’avant' : 'Revenir à ma phrase' }}</button></p> }
        @for (c of avis(); track c) { <p class="conseil">{{ c }}</p> }

        <details [open]="guide()" (toggle)="guide.set($any($event.target).open)">
          <summary>Phrase guidée</summary>
          <p class="aide">Chaque champ est un morceau de ta phrase. Modifie l’un, l’autre suit.</p>
          <div class="champs">
            @for (c of champs; track c.cle) {
              <label [for]="c.cle">{{ c.nom }}</label>
              <input [id]="c.cle" [name]="c.cle" [ngModel]="valeur(b.texte(), c.cle)" (ngModelChange)="b.texte.set(remplir(b.texte(), c.cle, $event))" [placeholder]="c.exemple" autocomplete="off">
            }
          </div>
        </details>

        <details>
          <summary>Ma bibliothèque</summary>
          @for (p of a.phrases(); track p.id) {
            <div class="modele">
              <button type="button" class="lien" (click)="utiliser(p)" [title]="p.texte">{{ p.nom }}</button>
              <small>{{ nomChamp(p.champ) }}</small>
              <button type="button" class="discret" (click)="oublier(p)" [attr.aria-label]="'Supprimer ' + p.nom">Supprimer</button>
            </div>
          } @empty { <p class="aide">Garde ici tes styles, tes lumières ou tes phrases entières pour les réutiliser.</p> }
          <div class="rangee">
            <select name="modeleChamp" [(ngModel)]="modeleChamp" aria-label="Partie à garder">
              <option value="phrase">Phrase entière</option>
              @for (c of champs; track c.cle) { <option [value]="c.cle">{{ c.nom }}</option> }
            </select>
            <input name="modeleNom" [(ngModel)]="modeleNom" placeholder="Nom" aria-label="Nom du modèle" maxlength="120">
            <button type="button" (click)="garder()" [disabled]="!modeleNom.trim() || !aGarder()">Garder</button>
          </div>
        </details>

        <fieldset>
          <legend>Format</legend>
          <div class="choix">
            @for (f of formats; track f.cle) {
              <button type="button" [attr.aria-pressed]="!b.taille() && b.format() === f.cle" (click)="b.taille.set(null); b.format.set(f.cle)">
                <i class="cadre" [style.aspect-ratio]="f.ratio"></i>{{ f.nom }}</button>
            }
          </div>
          <label class="case"><input type="checkbox" name="essai" [ngModel]="b.essai()" (ngModelChange)="b.essai.set($event); b.taille.set(null)"> Essai rapide, en plus petit</label>
        </fieldset>

        <div class="grille2">
          <div><label for="nombre">Nombre d’images</label>
            <input id="nombre" name="nombre" type="number" min="1" max="24" [ngModel]="b.nombre()" (ngModelChange)="b.nombre.set($event)"></div>
          <div><label for="graine">Graine</label>
            <input id="graine" name="graine" type="number" min="0" [ngModel]="b.graine()" (ngModelChange)="b.graine.set($event)" placeholder="au hasard"></div>
          <div><label for="recette">Modèle</label>
            <select id="recette" name="recette" [ngModel]="b.recette()" (ngModelChange)="b.voulue.set($event); b.taille.set(null)">
              @for (r of a.recettes(); track r.cle) { <option [value]="r.cle" [disabled]="!!a.carte()?.etat?.recettes && !a.possede(a.carte()?.id, r.cle)">{{ r.nom }}</option> }
            </select></div>
          <div><label for="carte">Carte</label>
            <select id="carte" name="carte" [ngModel]="a.carte()?.id" (ngModelChange)="a.choisir($event)">
              @for (m of a.machines(); track m.id) { <option [ngValue]="m.id" [disabled]="!m.active">{{ m.nom }} ({{ a.usage(m) }})</option> }
            </select></div>
          <div><label for="projet">Projet</label>
            <select id="projet" name="projet" [ngModel]="b.projet()" (ngModelChange)="b.projet.set($event)">
              <option [ngValue]="null">Aucun</option>
              @for (p of a.projets(); track p.id) { <option [ngValue]="p.id">{{ p.nom }}</option> }
            </select></div>
        </div>
        @if (b.recette() !== b.voulue()) { <p class="conseil">{{ a.carte()?.nom }} n’a pas {{ a.recette(b.voulue())?.nom }} : {{ a.recette(b.recette())?.nom }} le remplace. Pour l’autre, change de carte.</p> }
        @if (b.recette() === 'sdxl') {
          <label for="contre">Ce que tu ne veux pas</label>
          <input id="contre" name="contre" [ngModel]="b.contre()" (ngModelChange)="b.contre.set($event)" placeholder="blurry, text, watermark">
        }
        <label class="case"><input type="checkbox" name="nuit" [ngModel]="b.nuit()" (ngModelChange)="b.nuit.set($event)"> Attendre la nuit
          @if (a.reglages(); as r) { <small>({{ r.nuit_debut }} à {{ r.nuit_fin }})</small> }</label>

        <div class="lancer">
          <button class="principal" [disabled]="!valide() || occupe() || !!traduit()">{{ b.nombre() > 1 ? 'Créer ' + b.nombre() + ' images' : 'Créer l’image' }}</button>
          <p>{{ info() }}</p>
        </div>
      </form>

      <section class="resultats" aria-label="Dernières images">
        <app-carte-eteinte />
        <div class="mur">
          @for (t of a.file().actifs; track t.id) {
            <div class="tuile attente" [style.aspect-ratio]="t.largeur + '/' + t.hauteur" [style.--part]="part(t.ecoule, t.estimation_s)">
              <strong>{{ t.statut === 'calcul' ? 'En cours' : t.statut === 'envoye' ? 'Bientôt' : t.nuit ? 'Cette nuit' : 'En attente' }}</strong>
              <span>{{ t.phrase }}</span>
            </div>
          }
          @for (i of a.images(); track i.id) {
            <a class="tuile" [routerLink]="['/image', i.id]" [style.aspect-ratio]="i.largeur + '/' + i.hauteur"><img [src]="i.src.vignette" [alt]="i.phrase" loading="lazy"></a>
          }
        </div>
        @if (!a.images().length && !a.file().actifs.length) {
          <div class="vide"><h2>Le mur est encore blanc</h2><p>Écris une phrase, puis lance ta première image. Elle s’accrochera ici.</p></div>
        }
      </section>
    </div>
  `,
})
export class Creer {
  a = inject(Atelier);
  b = inject(Brouillon);
  editer = editer; remplir = remplir; valeur = valeur;
  guide = signal(false);
  occupe = signal(false);
  actions: { cle: Action; nom: string; aide: string }[] = [
    { cle: 'enrichir', nom: 'Enrichir', aide: 'Traduit en anglais et complète ce que tu n’as pas dit : cadre, décor, lumière, style.' },
    { cle: 'anglais', nom: 'En anglais', aide: 'Traduit en anglais, sans rien ajouter.' },
    { cle: 'francais', nom: 'En français', aide: 'Traduit en français, pour relire ou retoucher.' },
  ];
  traduit = signal<'' | Action>('');
  origine = signal<{ texte: Texte; service: string; action: Action } | null>(null);
  modeleNom = '';
  modeleChamp = 'style';
  champs: { cle: Champ; nom: string; exemple: string }[] = [
    { cle: 'cadre', nom: 'Cadre', exemple: 'Wide shot, low angle' },
    { cle: 'sujet', nom: 'Sujet', exemple: 'an old lighthouse' },
    { cle: 'action', nom: 'Action', exemple: 'standing against the wind' },
    { cle: 'decor', nom: 'Décor', exemple: 'on a cliff above the sea' },
    { cle: 'lumiere', nom: 'Lumière', exemple: 'warm light at dusk' },
    { cle: 'style', nom: 'Style', exemple: 'photorealistic, 35mm lens' },
  ];
  formats: { cle: Format; nom: string; ratio: string }[] = [{ cle: 'vertical', nom: 'Vertical', ratio: '9/16' }, { cle: 'carre', nom: 'Carré', ratio: '1' }, { cle: 'paysage', nom: 'Paysage', ratio: '16/9' }];
  avis = computed(() => conseils(this.b.texte().phrase, this.b.recette()));
  valide = computed(() => !!this.b.texte().phrase.trim() && this.b.nombre() >= 1 && this.b.nombre() <= 24);
  info = computed(() => {
    const [l, h] = this.b.dimensions();
    const v = this.a.file().durees[this.b.recette()];
    const temps = v ? ` · environ ${duree(v * l * h / 1e6 * (this.b.nombre() || 1))} de calcul` : '';
    const c = this.a.carte(), n = c?.etat.autres ?? 0;
    const absent = !c?.etat.en_ligne ? (c?.type === 'ssh' ? ' · la carte est hors ligne, il faudra la prendre' : ' · la carte est à l’arrêt, le départ sera plus long')
      : !c.etat.recettes?.includes(this.b.recette()) ? ` · ${c.nom} n’a pas ce modèle`
      : n ? ` · après ${n} ${n > 1 ? 'calculs' : 'calcul'} d’un autre programme` : '';
    return `${l} × ${h}${temps}${absent}`;
  });

  constructor() { effect(() => { this.a.reglages(); this.b.preparer(); }); }

  part(ecoule: number | null, estimation: number | null) { return ecoule && estimation ? Math.min(0.96, ecoule / estimation) : 0; }
  nomChamp(c: string) { return this.champs.find(x => x.cle === c)?.nom ?? 'Phrase entière'; }
  detacher() { this.origine.set(null); this.b.parent.set(null); this.b.graine.set(null); this.b.taille.set(null); this.b.texte.set(VIDE); }
  aGarder() { return this.modeleChamp === 'phrase' ? this.b.texte().phrase.trim() : valeur(this.b.texte(), this.modeleChamp as Champ).trim(); }

  utiliser(p: Phrase) {
    if (p.champ === 'phrase') this.b.texte.set({ phrase: p.texte, plages: {} });
    else { this.b.texte.set(remplir(this.b.texte(), p.champ as Champ, p.texte)); this.guide.set(true); }
  }
  async garder() {
    const p = await this.a.tenter(() => this.a.api<Phrase>('phrases', 'POST', { nom: this.modeleNom, champ: this.modeleChamp, texte: this.aGarder() }), 'Gardé dans ta bibliothèque');
    if (p) { this.a.phrases.update(l => [...l, p]); this.modeleNom = ''; }
  }
  async oublier(p: Phrase) {
    if (await this.a.tenter(() => this.a.api('phrases/' + p.id, 'DELETE'))) this.a.phrases.update(l => l.filter(x => x.id !== p.id));
  }
  async traduire(action: Action) {
    const texte = this.b.texte();
    if (this.traduit() || !texte.phrase.trim()) return;
    this.traduit.set(action);
    const r = await this.a.tenter(() => this.a.api<{ phrase: string; champs: Champs; service: string }>('traduire', 'POST', { phrase: texte.phrase, champs: valeurs(texte), recette: this.b.recette(), action }));
    this.traduit.set('');
    if (!r || this.b.texte() !== texte) return;      // un champ guidé a changé entre-temps : on garde sa version
    this.b.texte.set(relire(r.phrase, r.champs));
    this.origine.set({ texte, service: r.service, action });
  }
  async lancer() {
    if (!this.valide() || this.occupe() || this.traduit()) return;
    this.occupe.set(true);
    const b = this.b, [largeur, hauteur] = b.dimensions();
    await this.a.tenter(() => this.a.api('travaux', 'POST', {
      phrase: b.texte().phrase, champs: valeurs(b.texte()), contre: b.recette() === 'sdxl' ? b.contre() : '', recette: b.recette(), largeur, hauteur,
      graine: b.graine(), nombre: b.nombre(), projet_id: b.projet(), parent_id: b.parent()?.id ?? null, nuit: b.nuit(),
    }));
    this.occupe.set(false);
    this.a.suivre();
  }
}
