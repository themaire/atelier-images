import { Injectable, computed, signal } from '@angular/core';
import { Champs } from './phrase';

export interface Recette { cle: string; nom: string; resume: string; formats: Formats; essai: Formats; exemples?: number; libre?: boolean; animation?: boolean; }
export type Format = 'vertical' | 'carre' | 'paysage';
type Formats = Record<Format, [number, number]>;
export interface EtatMachine { en_ligne?: boolean; version?: string; carte?: string; memoire?: number; memoire_libre?: number; nous?: number; autres?: number; autres_devant?: number; en_cours?: 'nous' | 'autre' | null; recettes?: string[]; message?: string; action?: string; erreur_action?: string; }
export interface Machine { id: number; nom: string; type: 'direct' | 'ssh'; url: string | null; ssh_hote: string | null; ssh_utilisateur: string | null; ssh_port: number | null; port_distant: number; cmd_demarrer: string | null; cmd_arreter: string | null; active: number | boolean; rendre_auto: number | boolean; prise: number; a_rendre: number; choisie: boolean; ordre: string | null; etat: EtatMachine; }
export interface Travail { id: number; statut: string; phrase: string; recette: string; largeur: number; hauteur: number; graine: number; machine_id: number | null; prise_par: number | null; carte?: number | null; nuit: number; annuler: number; erreur: string | null; ecoule: number | null; estimation_s: number | null; image_id: number | null; parent_id: number | null; exemples: number[]; duree: number; }
export interface Image { id: number; origine: 'calcul' | 'import'; src: { fichier: string; vignette: string }; largeur: number; hauteur: number; phrase: string; champs: Champs; contre: string; recette: string; reglages: Record<string, unknown>; graine: number; machine: string | null; calcul_s: number | null; parent_id: number | null; lien: string | null; projet_id: number | null; favori: number; corbeille: number; etiquettes: string; cree_le: string; exemples: number[]; auteur: string; duree: number; sources?: (Image | null)[]; ascendants?: Image[]; descendants?: Image[]; }
export interface Projet { id: number; nom: string; images: number; total: number; apercu: string[]; }
export interface Phrase { id: number; nom: string; champ: string; texte: string; }
export interface Reglages { nuit_debut: string; nuit_fin: string; recette: string; format: Format; }
export type Service = 'claude' | 'google' | 'ollama';
export interface Ollama { url: string; modele: string; sans_carte: boolean; }
export interface Traduction { service: Service; pret: boolean; cles: Partial<Record<Service, boolean>>; ollama: Ollama; noms: Record<Service, string>; }
interface File { actifs: Travail[]; recents: Travail[]; durees: Record<string, number>; }

@Injectable({ providedIn: 'root' })
export class Atelier {
  readonly connecte = signal<boolean | null>(null);
  readonly machines = signal<Machine[]>([]);
  readonly recettes = signal<Recette[]>([]);
  readonly projets = signal<Projet[]>([]);
  readonly phrases = signal<Phrase[]>([]);
  readonly reglages = signal<Reglages | null>(null);
  readonly traduction = signal<Traduction | null>(null);
  readonly file = signal<File>({ actifs: [], recents: [], durees: {} });
  readonly images = signal<Image[]>([]);          // les dernières, pour la page Créer
  /** Les images entre lesquelles on passe avec les flèches. « suite » est la recherche qui donne les plus anciennes. */
  readonly parcours = signal<{ images: Image[]; suite: string | null }>({ images: [], suite: null });
  readonly message = signal<{ texte: string; erreur: boolean } | null>(null);
  readonly horsLigne = signal(false);
  readonly notifier = signal(localStorage.getItem('notifier') === '1' && globalThis.Notification?.permission === 'granted');
  readonly carte = computed(() => this.machines().find(m => m.choisie));
  private minuterie?: ReturnType<typeof setTimeout>;
  private boucle?: ReturnType<typeof setTimeout>;

  async api<T>(chemin: string, methode = 'GET', corps?: unknown): Promise<T> {
    let r: Response;
    try {
      r = await fetch('/api/' + chemin, { method: methode, headers: corps === undefined ? {} : { 'Content-Type': 'application/json' }, body: corps === undefined ? undefined : JSON.stringify(corps) });
    } catch { this.horsLigne.set(true); throw new Error('L’Atelier ne répond pas'); }
    this.horsLigne.set(r.status >= 500);
    const x = await r.json().catch(() => null);
    if (r.status === 401) this.connecte.set(false);
    if (!r.ok) throw new Error(typeof x?.detail === 'string' ? x.detail : r.status === 422 ? 'Une valeur n’est pas acceptée. Vérifie les champs.' : `Erreur ${r.status}`);
    return x as T;
  }

  /** Lance une action et affiche l'erreur éventuelle. */
  async tenter<T>(f: () => Promise<T>, succes?: string): Promise<T | undefined> {
    try {
      const x = await f();
      if (succes) this.dire(succes);
      return x;
    } catch (e) { this.dire((e as Error).message, true); return undefined; }
  }

  dire(texte: string, erreur = false) {
    clearTimeout(this.minuterie);
    this.message.set({ texte, erreur });
    this.minuterie = setTimeout(() => this.message.set(null), erreur ? 8000 : 3500);
  }

  async ouvrir() {
    try { this.connecte.set((await this.api<{ connecte: boolean }>('session')).connecte); }
    catch { setTimeout(() => this.ouvrir(), 3000); return; }
    if (this.connecte()) await this.charger();
  }

  async charger() {
    await this.tenter(async () => {
      const [r, g, p, f, t] = await Promise.all([this.api<Recette[]>('recettes'), this.api<Reglages>('reglages'), this.api<Projet[]>('projets'), this.api<Phrase[]>('phrases'), this.api<Traduction>('traduction')]);
      this.recettes.set(r); this.reglages.set(g); this.projets.set(p); this.phrases.set(f); this.traduction.set(t);
    });
    await this.rafraichirImages();
    this.suivre();
  }

  async rafraichirImages() { try { this.images.set(await this.api<Image[]>('images?limite=40')); } catch { /* signalé par horsLigne */ } }
  /** Envoie une image de l'utilisateur, dans un projet ou non. */
  async importer(projet: number | null, f: globalThis.File): Promise<Image> {
    const r = await fetch(projet === null ? '/api/images' : `/api/projets/${projet}/images`, { method: 'POST', headers: { 'Content-Type': 'application/octet-stream', 'X-Nom': encodeURIComponent(f.name) }, body: f })
      .catch(() => { throw new Error('envoi interrompu'); });
    if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `erreur ${r.status}`);
    return r.json();
  }

  async rafraichirProjets() { try { this.projets.set(await this.api<Projet[]>('projets')); } catch { /* idem */ } }

  async suivre() {
    clearTimeout(this.boucle);
    if (!this.connecte()) return;
    try {
      const [f, m] = await Promise.all([this.api<File>('file'), this.api<Machine[]>('machines')]);
      const avant = new Set(this.file().actifs.map(t => t.id));
      const finis = f.recents.filter(t => t.statut === 'fini' && avant.has(t.id));
      this.file.set(f); this.machines.set(m);
      if (finis.length) {
        await this.rafraichirImages(); this.rafraichirProjets();
        if (!f.actifs.length && this.notifier() && document.hidden) new Notification('L’Atelier', { body: 'La file est terminée.', icon: 'favicon.svg' });
      }
    } catch { /* on réessaie au tour suivant */ }
    clearTimeout(this.boucle);
    this.boucle = setTimeout(() => this.suivre(), document.hidden ? 10000 : this.file().actifs.length ? 2000 : 5000);
  }

  async basculerNotifications() {
    let oui = !this.notifier();
    if (oui) {
      oui = 'Notification' in window && (await Notification.requestPermission()) === 'granted';
      if (!oui) this.dire('Le navigateur bloque les notifications pour ce site.', true);
    }
    this.notifier.set(oui);
    localStorage.setItem('notifier', oui ? '1' : '0');
  }

  /** Les modèles utilisables avec des images d'exemple, ou sans. Un modèle « libre » fait les deux. L'animation part de la page d'une image. */
  modeles(guides: boolean) { return this.recettes().filter(r => !r.animation && (guides ? !!r.exemples : !r.exemples || r.libre)); }
  recette(cle: string) { return this.recettes().find(r => r.cle === cle); }
  nomMachine(id: number | null) { return this.machines().find(m => m.id === id)?.nom ?? 'machine retirée'; }
  possede(id: number | null | undefined, recette: string) { return !!this.machines().find(m => m.id === id)?.etat.recettes?.includes(recette); }

  /** À qui la carte sert en ce moment. */
  usage(m: Machine): string {
    if (!m.active) return 'désactivée';
    if (m.ordre === 'demarrer' || m.etat.action === 'demarrer') return 'se met en route';
    if (!m.etat.en_ligne) return 'hors ligne';
    if (m.etat.en_cours === 'nous') return 'calcule pour toi';
    return m.etat.en_cours === 'autre' || m.etat.autres ? 'prise ailleurs' : 'libre';
  }
  /** La carte choisie est éteinte alors qu'un travail l'attend : l'utilisateur doit pouvoir la prendre sur place. */
  readonly aPrendre = computed(() => {
    const c = this.carte();
    return c && !c.etat.en_ligne && this.file().actifs.some(t => t.statut === 'attente' && !t.nuit && t.carte === c.id) ? c : undefined;
  });
  async ordonner(id: number, action: string) {
    await this.tenter(() => this.api(`machines/${id}/ordre`, 'POST', { action }));
    await this.suivre();
  }
  async choisir(id: number) {
    await this.tenter(() => this.api(`machines/${id}/choisir`, 'POST'));
    await this.suivre();
  }
}

export function duree(s: number | null | undefined): string {
  if (s == null) return 'durée inconnue';
  if (s < 90) return `${Math.max(1, Math.round(s))} s`;
  const m = Math.round(s / 60);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`;
}
