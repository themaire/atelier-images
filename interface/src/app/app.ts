import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Atelier } from './atelier';
import { Icone } from './icone';

@Component({
  selector: 'app-root',
  imports: [FormsModule, RouterOutlet, RouterLink, RouterLinkActive, Icone],
  template: `
    @if (a.connecte() === false) {
      <main class="entree">
        <form (ngSubmit)="entrer()">
          <h1>L’Atelier</h1>
          <label for="mdp">Mot de passe</label>
          <input id="mdp" name="mdp" type="password" autocomplete="current-password" [(ngModel)]="motDePasse" autofocus required>
          @if (erreur()) { <p class="erreur" role="alert">{{ erreur() }}</p> }
          <button class="principal" [disabled]="occupe() || !motDePasse">Entrer</button>
        </form>
      </main>
    } @else if (a.connecte()) {
      <nav class="barre" aria-label="Navigation principale">
        <a class="marque" routerLink="/">L’Atelier</a>
        <a routerLink="/" routerLinkActive="ici" [routerLinkActiveOptions]="{ exact: true }"><app-icone nom="creer" />Créer</a>
        <a routerLink="/projets" routerLinkActive="ici"><app-icone nom="projets" />Projets</a>
        <a routerLink="/galerie" routerLinkActive="ici"><app-icone nom="galerie" />Galerie</a>
        <a routerLink="/file" routerLinkActive="ici"><app-icone nom="file" />File
          @if (a.file().actifs.length) { <span class="compte">{{ a.file().actifs.length }}</span> }</a>
        <a routerLink="/reglages" routerLinkActive="ici"><app-icone nom="reglages" />Réglages</a>
        <a routerLink="/aide" routerLinkActive="ici"><app-icone nom="aide" />Aide</a>
        <a class="cartes" routerLink="/reglages">
          @if (a.carte(); as m) {
            <small>Tu es sur la carte</small>
            <strong><i class="temoin" [class.allume]="m.etat.en_ligne" [class.ailleurs]="m.etat.en_ligne && m.etat.en_cours !== 'nous' && m.etat.autres"></i>{{ m.nom }}</strong>
            <small>{{ a.usage(m) }}</small>
          } @else { <span>Aucune machine</span> }
        </a>
      </nav>
      <main class="page"><router-outlet /></main>
    } @else { <main class="entree"><p>Ouverture de l’Atelier…</p></main> }

    <div class="annonces" aria-live="polite">
      @if (a.horsLigne()) { <p class="erreur">L’Atelier ne répond pas. Nouvel essai en cours…</p> }
      @else if (a.message(); as m) { <p [class.erreur]="m.erreur">{{ m.texte }}</p> }
    </div>
  `,
})
export class App {
  a = inject(Atelier);
  motDePasse = '';
  erreur = signal('');
  occupe = signal(false);

  constructor() {
    this.a.ouvrir();
    document.addEventListener('visibilitychange', () => { if (!document.hidden) this.a.suivre(); });
  }

  async entrer() {
    this.occupe.set(true); this.erreur.set('');
    try {
      await this.a.api('connexion', 'POST', { mot_de_passe: this.motDePasse });
      this.motDePasse = '';
      this.a.connecte.set(true);
      await this.a.charger();
    } catch (e) { this.erreur.set((e as Error).message); }
    this.occupe.set(false);
  }
}
