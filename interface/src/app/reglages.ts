import { Component, effect, inject, linkedSignal, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Atelier, Machine, Ollama, Reglages, Service, Traduction } from './atelier';

type Fiche = Omit<Machine, 'id' | 'prise' | 'a_rendre' | 'choisie' | 'ordre' | 'etat'> & { id?: number };

@Component({
  selector: 'app-reglages',
  imports: [FormsModule],
  template: `
    <div class="reglages">
      <h1>Réglages</h1>
      <h2>Machines</h2>
      <p class="aide">L’Atelier est toujours sur une carte. Tes travaux en attente suivent celle que tu choisis.</p>
      @for (m of a.machines(); track m.id) {
        <section class="machine" [class.choisie]="m.choisie">
          <header><i class="temoin" [class.allume]="m.etat.en_ligne"></i><h3>{{ m.nom }}</h3><span>{{ etat(m) }}</span></header>
          @if (m.etat.en_ligne) {
            <p>{{ m.etat.carte }} · ComfyUI {{ m.etat.version }}</p>
            <p>{{ calculs(m) }}</p>
            <div class="memoire"><meter min="0" [max]="m.etat.memoire" [value]="m.etat.memoire! - m.etat.memoire_libre!" aria-label="Mémoire de la carte utilisée"></meter>
              <small>{{ go(m.etat.memoire! - m.etat.memoire_libre!) }} utilisés sur {{ go(m.etat.memoire!) }}</small></div>
          }
          <ul class="modeles">
            @for (r of a.recettes(); track r.cle) { <li [class.non]="!m.etat.recettes?.includes(r.cle)"><strong>{{ r.nom }}</strong> {{ m.etat.recettes?.includes(r.cle) ? 'présent' : m.etat.recettes ? 'absent' : 'pas encore vérifié' }}</li> }
          </ul>
          @if (m.a_rendre) { <p>La carte sera rendue dès que tous les calculs seront finis, ceux des autres programmes compris.</p> }
          @else if (m.etat.en_ligne && m.type === 'direct' && !m.prise) { <p class="aide">ComfyUI a été lancé hors de l’Atelier : ferme sa fenêtre pour rendre la carte.</p> }
          @if (m.etat.erreur_action) { <p class="alerte" role="alert">{{ m.etat.erreur_action }}</p> }
          <div class="actions">
            @if (m.choisie) { <strong class="ici">Tu es sur cette carte</strong> }
            @else if (m.active) { <button type="button" (click)="a.choisir(m.id)">Utiliser cette carte</button> }
            @if (m.a_rendre) { <button type="button" (click)="ordonner(m, 'garder')" [disabled]="!!m.ordre">Finalement, la garder</button> }
            @else if (m.etat.en_ligne) {
              @if (m.type === 'ssh' || m.prise) { <button type="button" (click)="ordonner(m, 'arreter')" [disabled]="!!m.ordre">{{ m.etat.nous || m.etat.autres ? 'Rendre la carte après ces calculs' : 'Rendre la carte' }}</button> }
            } @else { <button type="button" class="principal" (click)="ordonner(m, 'demarrer')" [disabled]="!!m.ordre || !m.active">Prendre la carte</button> }
            <button type="button" (click)="ordonner(m, 'tester')" [disabled]="!!m.ordre">Tester</button>
            <button type="button" (click)="modifier(m)">Modifier</button>
          </div>
        </section>
      } @empty { <p>Aucune machine. Ajoute celle où ComfyUI est installé.</p> }
      @if (!fiche()) { <button type="button" (click)="nouvelle()">Ajouter une machine</button> }

      @if (fiche(); as f) {
        <form class="fiche" (ngSubmit)="enregistrer(f)">
          <h3>{{ f.id ? 'Modifier ' + f.nom : 'Nouvelle machine' }}</h3>
          <label for="nom">Nom</label><input id="nom" name="nom" [(ngModel)]="f.nom" required maxlength="120">
          <label for="type">Accès</label>
          <select id="type" name="type" [(ngModel)]="f.type"><option value="direct">Direct (cet ordinateur ou un conteneur)</option><option value="ssh">À distance, par SSH</option></select>
          @if (f.type === 'direct') {
            <label for="url">Adresse de ComfyUI</label><input id="url" name="url" [(ngModel)]="f.url" placeholder="http://127.0.0.1:8188">
          } @else {
            <div class="grille2">
              <div><label for="hote">Hôte SSH</label><input id="hote" name="hote" [(ngModel)]="f.ssh_hote"></div>
              <div><label for="util">Utilisateur</label><input id="util" name="util" [(ngModel)]="f.ssh_utilisateur" placeholder="selon la config SSH"></div>
              <div><label for="port">Port SSH</label><input id="port" name="port" type="number" [(ngModel)]="f.ssh_port" placeholder="22"></div>
              <div><label for="pd">Port de ComfyUI</label><input id="pd" name="pd" type="number" [(ngModel)]="f.port_distant"></div>
            </div>
            <label for="cd">Commande pour prendre la carte</label><input id="cd" name="cd" [(ngModel)]="f.cmd_demarrer">
            <label for="ca">Commande pour la rendre</label><input id="ca" name="ca" [(ngModel)]="f.cmd_arreter">
          }
          <label class="case"><input type="checkbox" name="active" [(ngModel)]="f.active"> Utiliser cette machine</label>
          <label class="case"><input type="checkbox" name="rendre" [(ngModel)]="f.rendre_auto"> Rendre la carte 3 minutes après la fin de la file, si l’Atelier l’a prise</label>
          <div class="actions">
            <button class="principal">Enregistrer</button><button type="button" (click)="fiche.set(null)">Fermer</button>
            @if (f.id) { <button type="button" class="danger" (click)="oter(f.id)">{{ sur() ? 'Confirmer le retrait' : 'Retirer' }}</button> }
          </div>
        </form>
      }

      @if (r(); as r) {
        <h2>Préférences</h2>
        <form class="fiche" (ngSubmit)="garder(r)">
          <div class="grille2">
            <div><label for="recette">Modèle au démarrage</label><select id="recette" name="recette" [(ngModel)]="r.recette">@for (x of a.modeles(false); track x.cle) { <option [value]="x.cle">{{ x.nom }}</option> }</select></div>
            <div><label for="format">Format au démarrage</label><select id="format" name="format" [(ngModel)]="r.format"><option value="vertical">Vertical</option><option value="carre">Carré</option><option value="paysage">Paysage</option></select></div>
            <div><label for="nd">Début de la nuit</label><input id="nd" name="nd" type="time" [(ngModel)]="r.nuit_debut" required></div>
            <div><label for="nf">Fin de la nuit</label><input id="nf" name="nf" type="time" [(ngModel)]="r.nuit_fin" required></div>
          </div>
          <div class="actions"><button class="principal">Enregistrer</button></div>
        </form>
      }
      @if (a.traduction(); as t) {
        <h2 id="traduction">Traduction</h2>
        <form class="fiche" (ngSubmit)="garderTraduction()">
          <p class="aide">Les boutons de Créer envoient ta phrase au service choisi. Tes images ne sont jamais envoyées.</p>
          <label for="service">Traducteur</label>
          <select id="service" name="service" [ngModel]="service()" (ngModelChange)="service.set($event)">
            <option value="claude">Claude, adapté aux modèles d’image (conseillé)</option>
            <option value="ollama">Ollama, sur ta propre machine, sans clé</option>
            <option value="google">Google Traduction, mot à mot</option>
          </select>
          @if (service() === 'ollama') {
            @let o = ollama();
            <label for="ourl">Adresse d’Ollama</label>
            <div class="champ-bouton"><input id="ourl" name="ourl" [(ngModel)]="o.url" maxlength="300" placeholder="http://127.0.0.1:11434"><button type="button" (click)="chercherModeles()" [disabled]="cherche()">{{ cherche() ? 'Recherche…' : 'Voir les modèles' }}</button></div>
            <label for="omod">Modèle</label>
            <select id="omod" name="omod" [(ngModel)]="o.modele" [disabled]="!choix().length">
              @for (m of choix(); track m) { <option [value]="m">{{ m }}</option> } @empty { <option value="">Clique d’abord sur « Voir les modèles »</option> }
            </select>
            <label class="case"><input type="checkbox" name="osans" [(ngModel)]="o.sans_carte"> Laisser la carte graphique aux images</label>
            <small>Coché, le modèle travaille sur le processeur : c’est plus lent, mais tes images ne sont pas gênées. Sans effet sur une machine sans carte graphique. Un modèle déjà chargé est utilisé tel quel. Ta phrase ne part pas sur Internet si Ollama est chez toi.</small>
          } @else {
            <label for="cle">Clé d’accès {{ t.noms[service()] }}</label>
            <input id="cle" name="cle" type="password" autocomplete="off" [(ngModel)]="cle" maxlength="500" [placeholder]="t.cles[service()] ? 'Clé enregistrée. Écris ici pour la remplacer.' : 'Colle ta clé ici'">
            <small>{{ service() === 'claude' ? 'À créer sur platform.claude.com. L’usage est facturé à la demande.' : 'À créer dans Google Cloud, avec l’API Cloud Translation activée.' }} Elle est gardée sur la machine de l’Atelier et n’est plus jamais affichée.</small>
          }
          <div class="actions"><button class="principal">Enregistrer</button>
            @if (t.cles[service()]) { <button type="button" class="danger" (click)="garderTraduction('')">Effacer la clé</button> }</div>
        </form>
      }
      <h2 id="agent">Accès pour un agent</h2>
      <div class="fiche">
        <p class="aide">Une clé pour qu’un agent, comme Hermes, demande des images à ta place. Il ne voit que celles qu’il a demandées, et ne peut rien supprimer ni régler.</p>
        @if (cleAgent(); as c) {
          <label for="cagent">Clé à donner à ton agent</label>
          <input id="cagent" readonly [value]="c" (focus)="$any($event.target).select()">
          <small>Copie-la maintenant : elle ne sera plus jamais affichée.</small>
        } @else if (agent()) { <p>Une clé est active depuis le {{ jour(agent()!) }}.</p> }
        <div class="actions">
          <button type="button" (click)="creerCle()">{{ !agent() ? 'Créer une clé' : surCle() ? 'Confirmer : l’ancienne ne marchera plus' : 'Remplacer la clé' }}</button>
          @if (agent()) { <button type="button" class="danger" (click)="oterCle()">Supprimer la clé</button> }
        </div>
      </div>
      <p><button type="button" (click)="sortir()">Se déconnecter</button></p>
    </div>
  `,
})
export class PageReglages {
  a = inject(Atelier);
  fiche = signal<Fiche | null>(null);
  sur = signal(false);
  r = linkedSignal<Reglages | null>(() => { const r = this.a.reglages(); return r && { ...r }; });

  service = linkedSignal<Service>(() => this.a.traduction()?.service ?? 'claude');
  cle = '';
  ollama = linkedSignal<Ollama>(() => ({ ...(this.a.traduction()?.ollama ?? { url: '', modele: '', sans_carte: true }) }));
  choix = linkedSignal<string[]>(() => { const m = this.a.traduction()?.ollama.modele; return m ? [m] : []; });
  cherche = signal(false);

  agent = signal<string | null>(null);
  cleAgent = signal('');
  surCle = signal(false);
  constructor() { this.a.api<{ depuis: string | null }>('cle-agent').then(x => this.agent.set(x.depuis), () => {}); }
  jour(d: string) { return new Date(d + 'T12:00').toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }); }
  async creerCle() {
    if (this.agent() && !this.surCle()) { this.surCle.set(true); return; }
    this.surCle.set(false);
    const x = await this.a.tenter(() => this.a.api<{ cle: string; depuis: string }>('cle-agent', 'POST'), 'Clé créée');
    if (x) { this.cleAgent.set(x.cle); this.agent.set(x.depuis); }
  }
  async oterCle() {
    if (await this.a.tenter(() => this.a.api('cle-agent', 'DELETE'), 'Clé supprimée')) { this.cleAgent.set(''); this.agent.set(null); this.surCle.set(false); }
  }

  go(o: number) { return (o / 2 ** 30).toFixed(1).replace('.', ',') + ' Go'; }
  etat(m: Machine) {
    if (m.ordre) return { demarrer: 'Mise en route…', arreter: 'Arrêt en cours…', garder: 'Un instant…', tester: 'Test en cours…' }[m.ordre] ?? '';
    return !m.active ? 'Désactivée' : m.etat.en_ligne ? { 'libre': 'Libre', 'calcule pour toi': 'Calcule pour toi', 'prise ailleurs': 'Prise par un autre programme' }[this.a.usage(m)] ?? '' : m.etat.message || 'Pas encore vue';
  }
  calculs(m: Machine) {
    const n = m.etat.nous ?? 0, x = m.etat.autres ?? 0;
    return n || x ? `Calculs de l’Atelier : ${n}. Calculs d’autres programmes : ${x}.` : 'Aucun calcul en cours.';
  }
  nouvelle() { this.sur.set(false); this.fiche.set({ nom: '', type: 'direct', url: 'http://127.0.0.1:8188', ssh_hote: '', ssh_utilisateur: '', ssh_port: null, port_distant: 8188, cmd_demarrer: '', cmd_arreter: '', active: true, rendre_auto: true }); }
  modifier(m: Machine) {
    const { prise, a_rendre, choisie, ordre, etat, ...f } = m;
    this.sur.set(false); this.fiche.set({ ...f, active: !!m.active, rendre_auto: !!m.rendre_auto });
  }
  async enregistrer(f: Fiche) {
    const { id, ...x } = f;
    if (await this.a.tenter(() => this.a.api('machines' + (id ? '/' + id : ''), id ? 'PUT' : 'POST', x), 'Machine enregistrée')) { this.fiche.set(null); this.a.suivre(); }
  }
  async oter(id: number) {
    if (!this.sur()) { this.sur.set(true); return; }
    if (await this.a.tenter(() => this.a.api('machines/' + id, 'DELETE'), 'Machine retirée')) { this.fiche.set(null); this.a.suivre(); }
  }
  ordonner(m: Machine, action: string) { return this.a.ordonner(m.id, action); }
  async garder(r: Reglages) { const x = await this.a.tenter(() => this.a.api<Reglages>('reglages', 'PUT', r), 'Préférences enregistrées'); if (x) this.a.reglages.set(x); }
  /** Une adresse déjà enregistrée : le menu se remplit sans clic. */
  remplir = effect(() => { if (this.service() === 'ollama' && this.a.traduction()?.ollama.url) untracked(() => this.chercherModeles()); });
  async chercherModeles() {
    this.cherche.set(true);
    const l = await this.a.tenter(() => this.a.api<string[]>('traduction/modeles', 'POST', { url: this.ollama().url }));
    this.cherche.set(false);
    if (!l) return;
    if (!l.length) this.a.dire('Ollama répond, mais n’a aucun modèle');
    this.choix.set(l);
    if (!l.includes(this.ollama().modele)) this.ollama.update(o => ({ ...o, modele: l[0] ?? '' }));
  }
  async garderTraduction(cle = this.cle.trim() || undefined) {
    const cles = cle === undefined ? {} : { [this.service()]: cle };
    const t = await this.a.tenter(() => this.a.api<Traduction>('traduction', 'PUT', { service: this.service(), cles, ...(this.service() === 'ollama' ? { ollama: this.ollama() } : {}) }), cle === '' ? 'Clé effacée' : 'Traduction enregistrée');
    if (t) { this.cle = ''; this.a.traduction.set(t); }
  }
  async sortir() { await this.a.tenter(() => this.a.api('deconnexion', 'POST')); this.a.connecte.set(false); }
}
