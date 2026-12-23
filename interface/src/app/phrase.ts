/** Phrase libre et champs guidés restent liés : chaque champ est une portion de la phrase. */
export const CHAMPS = ['cadre', 'sujet', 'action', 'decor', 'lumiere', 'style'] as const;
export type Champ = (typeof CHAMPS)[number];
export type Champs = Partial<Record<Champ, string>>;
export interface Texte { phrase: string; plages: Partial<Record<Champ, [number, number]>>; }

export const VIDE: Texte = { phrase: '', plages: {} };

export function valeur(t: Texte, c: Champ): string {
  const p = t.plages[c];
  return p ? t.phrase.slice(p[0], p[1]) : '';
}

export function valeurs(t: Texte): Champs {
  const r: Champs = {};
  for (const c of CHAMPS) if (valeur(t, c).trim()) r[c] = valeur(t, c).trim();
  return r;
}

/** L'utilisateur a modifié la phrase : les champs suivent. */
export function editer(t: Texte, phrase: string): Texte {
  const avant = t.phrase;
  let a = 0;
  while (a < avant.length && a < phrase.length && avant[a] === phrase[a]) a++;
  let fin = avant.length, nfin = phrase.length;
  while (fin > a && nfin > a && avant[fin - 1] === phrase[nfin - 1]) { fin--; nfin--; }
  const delta = nfin - fin;
  const separe = /^\s*[,.;:]/.test(phrase.slice(a, nfin));
  const plages: Texte['plages'] = {};
  for (const c of CHAMPS) {
    const p = t.plages[c];
    if (!p) continue;
    const [s, e] = p;
    let n: [number, number] | null;
    if (fin <= s) n = [s + delta, e + delta];
    else if (a > e || (a === e && (separe || fin > e))) n = [s, e];
    else if (a >= s && fin <= e) n = [s, e + delta];
    else if (s < a) n = [s, a];
    else if (e > fin) n = [nfin, e + delta];
    else n = null;
    if (n && n[1] > n[0]) plages[c] = n;
  }
  return { phrase, plages };
}

/** L'utilisateur a modifié un champ : la phrase suit. */
export function remplir(t: Texte, c: Champ, v: string): Texte {
  const p = t.plages[c];
  if (p) {
    let [s, e] = p;
    if (!v) {
      if (t.phrase.startsWith(', ', e)) e += 2;
      else if (t.phrase.slice(0, s).endsWith(', ')) s -= 2;
    }
    const r = decaler(t, c, s, e, v.length);
    r.phrase = t.phrase.slice(0, s) + v + t.phrase.slice(e);
    if (v) r.plages[c] = [s, s + v.length];
    return r;
  }
  if (!v) return t;
  const rang = CHAMPS.indexOf(c);
  const precedent = CHAMPS.slice(0, rang).reverse().find(x => t.plages[x]);
  const suivant = CHAMPS.slice(rang + 1).find(x => t.plages[x]);
  let ou = t.phrase.length, debut = t.phrase.trim() ? ', ' : '', apres = '';
  if (precedent) ou = t.plages[precedent]![1];
  else if (suivant) { ou = t.plages[suivant]![0]; debut = ''; apres = ', '; }
  const r = decaler(t, c, ou, ou, debut.length + v.length + apres.length);
  r.phrase = t.phrase.slice(0, ou) + debut + v + apres + t.phrase.slice(ou);
  r.plages[c] = [ou + debut.length, ou + debut.length + v.length];
  return r;
}

function decaler(t: Texte, sauf: Champ, s: number, e: number, longueur: number): Texte {
  const plages: Texte['plages'] = {};
  for (const x of CHAMPS) {
    const p = t.plages[x];
    if (!p || x === sauf) continue;
    const d = p[0] >= e ? longueur - (e - s) : 0;
    plages[x] = [p[0] + d, p[1] + d];
  }
  return { phrase: t.phrase, plages };
}

/** Retrouve les champs d'une recette enregistrée. */
export function relire(phrase: string, champs: Champs): Texte {
  const plages: Texte['plages'] = {};
  const pris: [number, number][] = [];
  for (const c of [...CHAMPS].sort((x, y) => (champs[y]?.length ?? 0) - (champs[x]?.length ?? 0))) {
    const v = champs[c];
    if (!v) continue;
    let i = phrase.indexOf(v);
    while (i >= 0 && pris.some(([s, e]) => i < e && i + v.length > s)) i = phrase.indexOf(v, i + 1);
    if (i >= 0) { plages[c] = [i, i + v.length]; pris.push([i, i + v.length]); }
  }
  return { phrase, plages };
}

/** Conseils tirés de l'expérience : ils informent, ils ne bloquent rien. */
export function conseils(phrase: string, recette: string, guide = false): string[] {
  const r: string[] = [];
  const mots = phrase.trim().split(/\s+/).filter(Boolean);
  if (!mots.length) return r;
  if (/\b(le|la|les|un|une|des|dans|avec|sur|est|du)\b/i.test(phrase) && !/\b(the|with|and|in|of)\b/i.test(phrase))
    r.push('Les modèles comprennent mieux l’anglais.');
  if (guide) return r;
  if (mots.length < 8) r.push('Phrase courte : la machine décidera du décor, de la lumière et du cadre.');
  if (/\b(no|not|without|never)\b/i.test(phrase)) r.push('Dis ce que tu veux voir : nommer ce que tu refuses le fait souvent apparaître.');
  if (recette === 'sdxl' && mots.length > 55) r.push('SDXL retient mal les longues phrases. Des mots-clés suffisent.');
  return r;
}
