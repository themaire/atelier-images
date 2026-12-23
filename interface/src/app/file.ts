import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Atelier, Travail, duree } from './atelier';

@Component({
  selector: 'app-file',
  imports: [RouterLink],
  template: `
    <header class="tete"><h1>File</h1><p>{{ resume() }}</p>
      <button type="button" [attr.aria-pressed]="a.notifier()" (click)="a.basculerNotifications()">Me prévenir à la fin</button></header>
    <ul class="travaux">
      @for (t of a.file().actifs; track t.id) {
        <li>
          <div class="etat"><strong>{{ statut(t) }}</strong><small>{{ temps(t) }}</small></div>
          <div class="quoi"><p>{{ t.phrase }}</p><small>{{ a.recette(t.recette)?.nom }} · {{ t.largeur }} × {{ t.hauteur }} · graine {{ t.graine }} · {{ a.nomMachine(t.prise_par ?? t.machine_id) }}</small>
            @if (t.statut === 'calcul' && t.estimation_s) { <progress [value]="part(t)" max="1" aria-label="Avancement estimé"></progress> }
            @if (t.statut === 'attente' && !a.disponible(t.recette)) { <small class="alerte">Aucune machine connue n’a ce modèle.</small> }
          </div>
          <div class="actions">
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
  part(t: Travail) { return Math.min(0.96, (t.ecoule ?? 0) / t.estimation_s!); }
  async agir(t: Travail, action: string) { await this.a.tenter(() => this.a.api(`travaux/${t.id}/${action}`, 'POST')); this.a.suivre(); }
}
