import { Component, inject } from '@angular/core';
import { Atelier } from './atelier';

/** Dit pourquoi rien n'avance, et propose de prendre la carte. */
@Component({
  selector: 'app-carte-eteinte',
  template: `
    @if (a.aPrendre(); as c) {
      <div class="bandeau" role="status">
        @if (a.usage(c) === 'se met en route') { <p><strong>{{ c.nom }} se met en route.</strong> Tes images partiront juste après.</p> }
        @else {
          <p><strong>Rien ne se calcule : {{ c.nom }} est hors ligne.</strong> {{ c.etat.erreur_action || c.etat.message }}@if (c.type === 'ssh') {. La prendre décharge Gemma.}</p>
          <button type="button" class="principal" (click)="a.ordonner(c.id, 'demarrer')">Prendre la carte</button>
        }
      </div>
    }
  `,
})
export class CarteEteinte { a = inject(Atelier); }
