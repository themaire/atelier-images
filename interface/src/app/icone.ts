import { Component, computed, input } from '@angular/core';

const TRACES: Record<string, string> = {
  creer: 'M4 20l1-4L16 5l3 3L8 19l-4 1zM14 7l3 3',
  galerie: 'M4 4h7v9H4zM13 4h7v5h-7zM13 11h7v9h-7zM4 15h7v5H4z',
  projets: 'M3 6h6l2 2h10v11H3zM3 11h18',
  file: 'M4 6h16M4 12h11M4 18h7M17 15v6M14 18h6',
  reglages: 'M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4',
  aide: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.500 9.500a2.500 2.500 0 1 1 3.500 2.300c-.700.300-1 .700-1 1.700M12 16.800v.100',
  gauche: 'M15 5l-7 7 7 7',
  droite: 'M9 5l7 7-7 7',
  favori: 'M12 20S4 15 4 9.500A4.300 4.300 0 0 1 12 7a4.300 4.300 0 0 1 8 2.500C20 15 12 20 12 20z',
};

@Component({
  selector: 'app-icone',
  template: `<svg viewBox="0 0 24 24" width="20" height="20" [attr.fill]="plein() ? 'currentColor' : 'none'" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path [attr.d]="trace()" /></svg>`,
  styles: `:host { display: inline-flex }`,
})
export class Icone {
  nom = input.required<string>();
  plein = input(false);
  trace = computed(() => TRACES[this.nom()]);
}
