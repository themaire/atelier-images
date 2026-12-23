import { Component, computed, effect, inject, input, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Atelier, Image } from './atelier';
import { Brouillon } from './brouillon';

@Component({
  selector: 'app-projet',
  imports: [FormsModule, RouterLink],
  template: `
    @if (projet(); as p) {
      <header class="tete">
        <h1>{{ p.nom }}</h1>
        <button type="button" class="principal" (click)="creer(p.id)">Créer dans ce projet</button>
        <a class="bouton" [href]="'/api/export?projet_id=' + p.id" download>Exporter</a>
        <button type="button" (click)="reglages.set(!reglages())" [attr.aria-expanded]="reglages()">Modifier</button>
      </header>
      @if (reglages()) {
        <form class="fiche etroite" (ngSubmit)="renommer(p.id)">
          <label for="nom">Nom du projet</label><input id="nom" name="nom" [(ngModel)]="nom" maxlength="120" required>
          <div class="actions"><button class="principal" [disabled]="!nom.trim()">Renommer</button>
            <button type="button" class="danger" (click)="supprimer(p.id)">{{ sur() ? 'Confirmer : les images restent en galerie' : 'Supprimer le projet' }}</button></div>
        </form>
      }

      <h2>Mes images d’exemple</h2>
      <label class="depot" [class.survol]="survol()" (dragover)="$event.preventDefault(); survol.set(true)" (dragleave)="survol.set(false)" (drop)="deposer($event, p.id)">
        <input type="file" accept="image/jpeg,image/png,image/webp" multiple (change)="choisir($event, p.id)" [disabled]="!!envoi()">
        @if (envoi(); as e) { <strong>Envoi de l’image {{ e.fait }} sur {{ e.total }}</strong> }
        @else { <strong>Dépose tes images ici, ou clique pour les choisir</strong><small>JPEG, PNG ou WebP, 40 Mo au maximum par image. Elles restent dans l’Atelier.</small> }
      </label>
      @for (e of erreurs(); track $index) { <p class="alerte" role="alert">{{ e }}</p> }
      <div class="mur large">
        @for (i of exemples(); track i.id) { <a class="tuile" [routerLink]="['/image', i.id]" [style.aspect-ratio]="i.largeur + '/' + i.hauteur"><img [src]="'/api/images/' + i.id + '/vignette'" [alt]="i.phrase" loading="lazy"></a> }
      </div>

      <h2>Créées ici</h2>
      <div class="mur large">
        @for (i of creees(); track i.id) { <a class="tuile" [routerLink]="['/image', i.id]" [style.aspect-ratio]="i.largeur + '/' + i.hauteur"><img [src]="'/api/images/' + i.id + '/vignette'" [alt]="i.phrase" loading="lazy"></a> }
      </div>
      @if (!creees().length) { <p class="aide">Rien pour l’instant. « Créer dans ce projet » range l’image ici dès qu’elle est prête.</p> }
      @if (creees().length === 200 || exemples().length === 200) { <p class="aide">Les 200 plus récentes sont affichées. La galerie montre la suite.</p> }
    } @else if (a.reglages()) { <div class="vide"><h2>Ce projet n’existe plus</h2><p><a routerLink="/projets">Voir les projets</a></p></div> }
  `,
})
export class PageProjet {
  id = input.required<string>();
  a = inject(Atelier);
  private b = inject(Brouillon);
  private routeur = inject(Router);
  projet = computed(() => this.a.projets().find(p => String(p.id) === this.id()));
  exemples = signal<Image[]>([]); creees = signal<Image[]>([]);
  envoi = signal<{ fait: number; total: number } | null>(null);
  erreurs = signal<string[]>([]);
  survol = signal(false); reglages = signal(false); sur = signal(false);
  nom = '';

  constructor() {
    effect(() => { this.a.images(); const p = this.projet(); untracked(() => { if (p) { if (!this.reglages()) this.nom = p.nom; this.charger(); } }); });
  }
  async charger() {
    const l = (o: string) => this.a.api<Image[]>(`images?limite=200&projet_id=${this.id()}&origine=${o}`);
    const r = await this.a.tenter(() => Promise.all([l('import'), l('calcul')]));
    if (r) { this.exemples.set(r[0]); this.creees.set(r[1]); }
  }
  choisir(e: Event, id: number) { const c = e.target as HTMLInputElement; const f = [...(c.files ?? [])]; c.value = ''; this.envoyer(f, id); }
  deposer(e: DragEvent, id: number) { e.preventDefault(); this.survol.set(false); this.envoyer([...(e.dataTransfer?.files ?? [])], id); }

  async envoyer(fichiers: globalThis.File[], id: number) {
    if (this.envoi() || !fichiers.length) return;
    this.erreurs.set([]);
    for (const [k, f] of fichiers.entries()) {
      this.envoi.set({ fait: k + 1, total: fichiers.length });
      try { await this.a.importer(id, f); }
      catch (e) { this.erreurs.update(l => [...l, `${f.name} : ${(e as Error).message}`]); }
    }
    this.envoi.set(null);
    await this.a.rafraichirProjets(); this.a.rafraichirImages();
  }
  creer(id: number) { this.b.preparer(); this.b.projet.set(id); this.routeur.navigateByUrl('/'); }
  async renommer(id: number) {
    if (await this.a.tenter(() => this.a.api('projets/' + id, 'PATCH', { nom: this.nom }), 'Projet renommé')) { this.reglages.set(false); this.a.rafraichirProjets(); }
  }
  async supprimer(id: number) {
    if (!this.sur()) { this.sur.set(true); return; }
    if (await this.a.tenter(() => this.a.api('projets/' + id, 'DELETE'), 'Projet supprimé')) {
      if (this.b.projet() === id) this.b.projet.set(null);
      await this.a.rafraichirProjets(); this.routeur.navigateByUrl('/projets');
    }
  }
}
