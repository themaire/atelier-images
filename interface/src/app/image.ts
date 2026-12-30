import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Atelier, Image, duree } from './atelier';
import { Brouillon } from './brouillon';
import { Icone } from './icone';

@Component({
  selector: 'app-image',
  host: { '(document:keydown)': 'touche($event)', '(window:resize)': 'zoom.set(null)' },
  imports: [FormsModule, RouterLink, Icone],
  template: `
    @if (i(); as i) {
      <div class="vue">
        <div class="visionneuse">
        <button type="button" class="icone" (click)="aller(-1)" [disabled]="!precedente()" title="Image précédente (flèche gauche)" aria-label="Image précédente"><app-icone nom="gauche" /></button>
        @if (i.duree) {
          <div class="grande"><video [src]="i.src.fichier" [poster]="i.src.vignette" [width]="i.largeur" [height]="i.hauteur" controls autoplay loop playsinline [muted]="true" [attr.aria-label]="i.phrase"></video></div>
        } @else {
        <div class="grande" #vue [class.zoom]="zoom()" [style.height.px]="zoom()?.cadre" role="button" tabindex="0" [attr.aria-pressed]="!!zoom()"
          [attr.aria-label]="zoom() ? 'Revenir à la taille de la vue' : 'Agrandir l’image'"
          (pointerdown)="depart = [$event.clientX, $event.clientY]" (pointermove)="deplacer($event, vue)" (click)="zoomer($event, vue, photo, i)" (keydown.enter)="zoomer($event, vue, photo, i)">
          <img #photo [src]="i.src.fichier" [alt]="i.phrase" [width]="i.largeur" [height]="i.hauteur" draggable="false"
            [style.width.px]="zoom()?.l" [style.height.px]="zoom()?.h" [style.transform]="zoom() ? 'translate(' + place().x + 'px,' + place().y + 'px)' : null">
        </div>
        }
        <button type="button" class="icone" (click)="aller(1)" [disabled]="!suivante()" title="Image suivante (flèche droite)" aria-label="Image suivante"><app-icone nom="droite" /></button>
        </div>
        <aside>
          <div class="rangee">
            <h1>{{ i.duree ? 'Clip' : 'Image' }} {{ i.id }}</h1>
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
              @if (i.duree) { <button type="button" class="principal" (click)="cousines(i, 1)" title="Le même mouvement, avec une autre graine">Autre prise</button> }
              @else {
              @if (i.origine === 'calcul') {
                <button type="button" class="principal" (click)="repartir(i)">Repartir de là</button>
                <button type="button" (click)="cousines(i)">4 cousines</button>
              }
              <button type="button" [attr.aria-pressed]="anime()" (click)="anime.set(!anime())" title="Faire un clip de quelques secondes à partir de cette image">Animer</button>
              <button type="button" (click)="prendre(i)" title="La prochaine création suivra cette image et ta phrase">Prendre en exemple</button>
              @if (b.saitDecrire()) { <button type="button" (click)="decrire(i)" [disabled]="b.decrite() !== null" title="Ton Ollama regarde l’image et en tire une phrase, à retrouver dans Créer">{{ b.decrite() === i.id ? 'Description en cours…' : 'Décrire' }}</button> }
              }
              <a class="bouton" [href]="i.src.fichier + '&telecharger=true'">Télécharger</a>
              <button type="button" (click)="changer({ corbeille: true })">Mettre à la corbeille</button>
            </div>
            @if (anime() && !i.duree) {
              <form class="fiche" (ngSubmit)="animer(i)">
                <label for="mouvement">Qu’est-ce qui bouge ?</label>
                <textarea id="mouvement" name="mouvement" [ngModel]="mouvement()" (ngModelChange)="mouvement.set($event)" maxlength="2000" rows="3" placeholder="Steam slowly rises from the teapot. Static camera."></textarea>
                <p class="aide">Un seul geste, son rythme, et ce que fait la caméra. Le plus sûr : flammes, fumée, eau, vent, lumière.</p>
                <div class="actions">
                  @for (g of gestes; track g.nom) { <button type="button" class="lien" (click)="mouvement.set(g.texte)">{{ g.nom }}</button> }
                </div>
                @if (a.traduction()?.pret) { <button type="button" (click)="traduire()" [disabled]="traduit() || !mouvement().trim()">{{ traduit() ? 'Traduction en cours…' : 'Traduire en anglais' }}</button> }
                <div class="grille2">
                  <div><label for="duree">Durée</label><select id="duree" name="duree" [ngModel]="secondes()" (ngModelChange)="secondes.set($event)"><option [ngValue]="3">3 secondes</option><option [ngValue]="5">5 secondes</option></select></div>
                  <div><label for="prises">Prises</label><select id="prises" name="prises" [ngModel]="prises()" (ngModelChange)="prises.set($event)"><option [ngValue]="1">1</option><option [ngValue]="2">2</option><option [ngValue]="3">3</option></select></div>
                </div>
                <label class="case"><input type="checkbox" name="nuit" [ngModel]="nuit()" (ngModelChange)="nuit.set($event)"> Attendre la nuit</label>
                @if (sansWan(); as nom) { <p class="alerte">{{ nom }} n’a pas le modèle Wan 2.2. Choisis une autre carte dans Réglages.</p> }
                @else { <p class="aide">{{ attente() }} Pendant ce temps, la carte ne sert à rien d’autre.</p> }
                <button type="submit" class="principal" [disabled]="!mouvement().trim() || occupe() || traduit() || !!sansWan()">Lancer {{ prises() > 1 ? 'les ' + prises() + ' clips' : 'le clip' }}</button>
              </form>
            }
          }
          <dl>
            @if (i.origine === 'calcul') {
            <dt>Graine</dt><dd>{{ i.graine }}</dd>
            <dt>Modèle</dt><dd>{{ a.recette(i.recette)?.nom ?? i.recette }}</dd>
            <dt>Réglages</dt><dd>{{ reglages() }}</dd>
            @if (i.contre) { <dt>Refusé</dt><dd>{{ i.contre }}</dd> }
            } @else { <dt>Origine</dt><dd>Image importée par toi</dd> }
            @if (i.auteur) { <dt>Auteur</dt><dd>Hermes</dd> }
            @if (i.duree) { <dt>Durée</dt><dd>{{ i.duree }} secondes, 24 images par seconde</dd> }
            <dt>Taille</dt><dd>{{ i.largeur }} × {{ i.hauteur }}</dd>
            @if (i.origine === 'calcul') { <dt>Calcul</dt><dd>{{ duree(i.calcul_s) }}@if (i.machine) {, {{ i.machine }}}</dd> }
            <dt>{{ i.origine === 'calcul' ? 'Créée' : 'Ajoutée' }}</dt><dd>{{ date(i.cree_le) }}</dd>
          </dl>
          @if (i.sources?.length) {
            <h2>{{ i.duree ? 'Image de départ' : 'Images d’exemple suivies' }}</h2>
            <div class="vignettes">
              @for (s of i.sources; track $index) {
                <figure>@if (s) { <a [routerLink]="['/image', s.id]"><img [src]="s.src.vignette" [alt]="s.phrase"></a> } @else { <span class="manque">Supprimée</span> }@if (!i.duree) { <figcaption>Image {{ $index + 1 }}</figcaption> }</figure>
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
  b = inject(Brouillon);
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
    effect(() => { for (const x of [this.suivante(), this.precedente()]) if (x) new globalThis.Image().src = x.duree ? x.src.vignette : x.src.fichier; });
  }

  aller(sens: -1 | 1) {
    const x = sens < 0 ? this.precedente() : this.suivante();
    // Une seule étape dans l'historique : « Précédent » ramène à la galerie.
    if (x) this.routeur.navigate(['/image', x.id], { replaceUrl: true });
  }
  /** Agrandissement en cours : taille de l'image et hauteur du cadre, en pixels. */
  zoom = signal<{ l: number; h: number; cadre: number } | null>(null);
  place = signal({ x: 0, y: 0 });
  depart = [0, 0];
  zoomer(e: Event, vue: HTMLElement, photo: HTMLElement, i: Image) {
    const p = e instanceof MouseEvent ? [e.clientX, e.clientY] : null;
    // Au doigt, faire glisser l'image ne doit pas la refermer.
    if (p && Math.hypot(p[0] - this.depart[0], p[1] - this.depart[1]) > 10) return;
    if (this.zoom()) { this.zoom.set(null); return; }
    if (p && e.target !== photo) return;
    const r = photo.getBoundingClientRect(), v = vue.getBoundingClientRect();
    if (!r.width) return;
    const f = Math.max(2, i.largeur / r.width);       // taille réelle, ou le double si l'image est petite
    this.zoom.set({ l: r.width * f, h: r.height * f, cadre: v.height });
    this.viser(v, p?.[0] ?? v.left + v.width / 2, p?.[1] ?? v.top + v.height / 2);
  }
  deplacer(e: PointerEvent, vue: HTMLElement) { if (this.zoom()) this.viser(vue.getBoundingClientRect(), e.clientX, e.clientY); }
  /** Le curseur au bord du cadre montre le bord de l'image. Une petite marge évite de devoir viser le dernier pixel. */
  private viser(v: DOMRect, x: number, y: number) {
    const z = this.zoom()!;
    const axe = (part: number, cadre: number, image: number) => (cadre - image) * (image > cadre ? Math.min(1, Math.max(0, (part - 0.08) / 0.84)) : 0.5);
    this.place.set({ x: axe((x - v.left) / v.width, v.width, z.l), y: axe((y - v.top) / v.height, v.height, z.h) });
  }

  touche(e: KeyboardEvent) {
    if (e.key === 'Escape') this.zoom.set(null);
    const sens = e.key === 'ArrowLeft' ? -1 : e.key === 'ArrowRight' ? 1 : 0;
    if (!sens || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || (e.target as HTMLElement).closest?.('input, select, textarea, video')) return;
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
      this.sur.set(false); this.anime.set(false); this.absente.set(false); this.zoom.set(null);
    }
    try { const x = await this.a.api<Image>('images/' + encodeURIComponent(id)); if (this.id() === id) { this.i.set(x); this.entourer(x); } }
    catch { if (this.id() === id && !this.i()?.ascendants) { this.i.set(null); this.absente.set(true); } }
  }
  date(d: string) { return new Date(d.replace(' ', 'T') + 'Z').toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' }); }
  lien(x: Image) { return ({ cousine: 'Cousine', graine: 'Même graine', reprise: 'Reprise', animation: 'Clip' } as Record<string, string>)[x.lien ?? ''] ?? 'Origine'; }

  async changer(v: Record<string, unknown>) {
    const x = await this.a.tenter(() => this.a.api<Image>('images/' + this.i()!.id, 'PATCH', v));
    if (!x) return;
    this.i.update(i => i?.id === x.id ? { ...i, ...x } : i);
    this.a.parcours.update(p => ({ ...p, images: p.images.map(y => y.id === x.id ? x : y) }));
    if ('corbeille' in v) this.a.dire(v['corbeille'] ? 'Mise à la corbeille' : 'Image restaurée');
    this.a.rafraichirImages(); this.a.rafraichirProjets();
  }
  async decrire(i: Image) {
    // L'utilisateur a pu changer de page pendant l'attente : on ne l'y ramène pas de force.
    const ici = this.routeur.url;
    if (!await this.b.decrire(i)) return;
    if (this.routeur.url === ici) this.routeur.navigateByUrl('/'); else this.a.dire('La description est prête dans Créer');
  }
  prendre(i: Image) {
    if (!this.b.exemples().some(x => x.id === i.id)) this.b.basculer(i);
    this.routeur.navigateByUrl('/');
  }
  repartir(i: Image) { this.b.reprendre(i); this.routeur.navigateByUrl('/'); }
  async cousines(i: Image, nombre = 4) {
    await this.a.tenter(() => this.a.api(`images/${i.id}/cousines`, 'POST', { nombre }), i.duree ? 'Une autre prise est dans la file' : '4 cousines ajoutées à la file');
    this.a.suivre();
  }

  // -------------------------------------------------- animer
  readonly gestes = [
    { nom: 'Caméra qui avance', texte: 'The camera moves forward very slowly. Everything else stays still.' },
    { nom: 'Vent léger', texte: 'A light wind moves the leaves and the fabric. Static camera.' },
    { nom: 'Flammes', texte: 'The flames flicker gently and their light trembles on the walls. Static camera.' },
    { nom: 'Eau', texte: 'The water ripples slowly and its reflections shimmer. Static camera.' },
    { nom: 'Respiration', texte: 'The person breathes calmly and blinks once, without moving the head. Static camera.' },
  ];
  anime = signal(false);
  mouvement = signal('');
  secondes = signal<3 | 5>(3);
  prises = signal(1);
  nuit = signal(false);
  occupe = signal(false);
  traduit = signal(false);
  /** Le nom de la carte choisie, si elle ne sait pas animer. */
  sansWan = computed(() => { const c = this.a.carte(); return c?.etat.recettes && !c.etat.recettes.includes('wan') ? c.nom : ''; });
  attente = computed(() => {
    const v = this.a.file().durees['wan'];       // secondes par million de pixels et par seconde de clip
    return v ? `Compte environ ${duree(v * 0.9 * this.secondes() * this.prises())}.` : 'Compte plusieurs minutes par clip.';
  });
  async traduire() {
    const phrase = this.mouvement();
    this.traduit.set(true);
    const r = await this.a.tenter(() => this.a.api<{ phrase: string }>('traduire', 'POST', { phrase, recette: 'wan', action: 'anglais' }));
    this.traduit.set(false);
    if (r && this.mouvement() === phrase) this.mouvement.set(r.phrase);
  }
  async animer(i: Image) {
    if (!this.mouvement().trim() || this.occupe()) return;
    this.occupe.set(true);
    const n = this.prises();
    const r = await this.a.tenter(() => this.a.api(`images/${i.id}/animer`, 'POST', { mouvement: this.mouvement(), duree: this.secondes(), nombre: n, nuit: this.nuit() }), n > 1 ? `${n} clips ajoutés à la file` : 'Clip ajouté à la file');
    this.occupe.set(false);
    if (r) this.anime.set(false);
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
