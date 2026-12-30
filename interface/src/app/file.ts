import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Atelier, Travail, duree } from './atelier';
import { CarteEteinte } from './carte-eteinte';

@Component({
  selector: 'app-file',
  imports: [RouterLink, CarteEteinte],
  template: `
    <header class="tete"><h1>File</h1><p>{{ resume() }}</p>
      <button type="button" [attr.aria-pressed]="a.notifier()" (click)="a.basculerNotifications()">Me prévenir à la fin</button></header>
    <app-carte-eteinte />
    @if (a.carte(); as c) { @if (c.etat.en_ligne && c.etat.autres) { <p class="aide">{{ c.nom }} : {{ c.etat.autres }} {{ c.etat.autres > 1 ? 'calculs' : 'calcul' }} d’un autre programme. L’Atelier n’y touche pas et ne les compte pas ici.</p> } }
    <ul class="travaux">
      @for (t of a.file().actifs; track t.id) {
        <li>
          <div class="etat"><strong>{{ statut(t) }}</strong><small>{{ temps(t) }}</small></div>
          <div class="quoi"><p>{{ t.phrase }}</p><small>{{ a.recette(t.recette)?.nom }}{{ t.duree ? ', clip de ' + t.duree + ' s' : '' }} · {{ t.largeur }} × {{ t.hauteur }} · graine {{ t.graine }} · {{ a.nomMachine(t.carte ?? null) }}</small>
            @if (t.statut === 'calcul' && t.estimation_s) { <progress [value]="part(t)" max="1" aria-label="Avancement estimé"></progress> }
            @if (t.statut === 'envoye' && devant(t); as n) { <small>Attend la fin de {{ n }} {{ n > 1 ? 'calculs' : 'calcul' }} d’un autre programme.</small> }
            @if (t.statut === 'attente' && !a.possede(t.carte, t.recette)) { <small class="alerte">{{ a.nomMachine(t.carte ?? null) }} n’a pas {{ a.recette(t.recette)?.nom }} : ce travail ne partira pas. Change de carte, ou de modèle.</small> }
          </div>
          <div class="actions">
            @if (t.statut === 'attente' && autre(t); as r) { <button type="button" class="principal" (click)="agir(t, 'adapter')">Passer en {{ r }}</button> }
            @if (t.statut === 'attente') { <button type="button" (click)="agir(t, 'devant')">Passer devant</button> }
            <button type="button" (click)="agir(t, 'annuler')" [disabled]="t.annuler">{{ t.annuler ? 'Annulation…' : 'Annuler' }}</button>
          </div>
        </li>
      }
    </ul>
    @if (!a.file().actifs.length) { <div class="vide"><h2>Rien en attente</h2><p><a routerLink="/">Lancer une image</a></p></div> }
    @if (a.file().recents.length) {
      <h2>Terminés récemment</h2>
      <ul class="travaux passes">
        @for (t of a.file().recents; track t.id) {
          <li>
            <div class="etat"><strong>{{ fini[t.statut] }}</strong></div>
            <div class="quoi"><p>{{ t.phrase }}</p>@if (t.erreur) { <small class="alerte">{{ t.erreur }}</small> }</div>
            <div class="actions">
              @if (t.statut === 'fini') { <a class="bouton" [routerLink]="['/image', t.image_id]">Voir</a> } @else { <button type="button" (click)="agir(t, 'relancer')">Relancer</button> }
            </div>
          </li>
        }
      </ul>
    }
  `,
})
export class File {
  a = inject(Atelier);
  fini: Record<string, string> = { fini: 'Terminé', rate: 'Raté', annule: 'Annulé' };
  resume = computed(() => {
    const l = this.a.file().actifs;
    if (!l.length) return '';
    const s = l.reduce((x, t) => x + Math.max(0, (t.estimation_s ?? 0) - (t.ecoule ?? 0)), 0);
    return `${l.length} ${l.length > 1 ? 'travaux' : 'travail'}` + (s ? `, environ ${duree(s)} de calcul` : '');
  });
  statut(t: Travail) { return t.statut === 'calcul' ? 'En cours' : t.statut === 'envoye' ? 'Prochain' : t.nuit ? 'Cette nuit' : 'En attente'; }
  temps(t: Travail) { return t.statut === 'calcul' ? `${duree(t.ecoule ?? 0)} sur ${duree(t.estimation_s)}` : t.estimation_s ? duree(t.estimation_s) : ''; }
  /** Le modèle de remplacement, si celui du travail manque sur sa carte. */
  autre(t: Travail) {
    const r = this.a.machines().find(m => m.id === t.carte)?.etat.recettes;
    // Un travail qui suit des images d'exemple ne peut pas passer à un modèle qui les ignore.
    return r?.length && !r.includes(t.recette) && !t.exemples.length ? this.a.modeles(false).find(x => r.includes(x.cle))?.nom : undefined;
  }
  devant(t: Travail) { return this.a.machines().find(m => m.id === t.carte)?.etat.autres_devant ?? 0; }
  part(t: Travail) { return Math.min(0.96, (t.ecoule ?? 0) / t.estimation_s!); }
  async agir(t: Travail, action: string) { await this.a.tenter(() => this.a.api(`travaux/${t.id}/${action}`, 'POST')); this.a.suivre(); }
}
