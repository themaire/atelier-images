import { test } from 'node:test';
import assert from 'node:assert/strict';
import { VIDE, conseils, editer, relire, remplir, valeur, valeurs } from './phrase.ts';

const base = () => remplir(remplir(remplir(VIDE, 'sujet', 'a fox'), 'style', 'film still'), 'cadre', 'Close-up');

test('les champs se rangent dans l’ordre', () => {
  assert.equal(base().phrase, 'Close-up, a fox, film still');
  assert.equal(remplir(base(), 'decor', 'in snow').phrase, 'Close-up, a fox, in snow, film still');
});
test('modifier la phrase met le champ à jour', () => {
  const t = editer(base(), 'Close-up, a red fox, film still');
  assert.deepEqual(valeurs(t), { cadre: 'Close-up', sujet: 'a red fox', style: 'film still' });
});
test('un ajout libre ne change aucun champ', () => {
  const t = editer(base(), 'Close-up, a fox, at night, film still');
  assert.equal(valeur(t, 'sujet'), 'a fox');
  assert.equal(valeur(t, 'style'), 'film still');
  assert.equal(remplir(t, 'style', 'photo').phrase, 'Close-up, a fox, at night, photo');
});
test('vider un champ retire sa virgule', () => {
  assert.equal(remplir(base(), 'sujet', '').phrase, 'Close-up, film still');
  assert.equal(remplir(base(), 'style', '').phrase, 'Close-up, a fox');
});
test('effacer une partie de la phrase vide les champs touchés', () => {
  assert.deepEqual(valeurs(editer(base(), 'Close-up, film still')), { cadre: 'Close-up', style: 'film still' });
  assert.deepEqual(valeurs(editer(base(), '')), {});
});
test('un mot répété ne trompe pas les champs', () => {
  const t = remplir(remplir(VIDE, 'cadre', 'foxglove'), 'sujet', 'fox');
  assert.equal(remplir(t, 'sujet', 'cat').phrase, 'foxglove, cat');
  assert.equal(relire('foxglove, fox', { cadre: 'foxglove', sujet: 'fox' }).plages.sujet![0], 10);
});
test('frappe lettre par lettre', () => {
  let t = base();
  for (const c of ' in rain') t = editer(t, t.phrase + c);
  assert.equal(valeur(t, 'style'), 'film still in rain');
});
test('conseils', () => {
  assert.equal(conseils('un renard dans la neige', 'zimage').length, 2);
  assert.equal(conseils('A wide shot of a red fox walking in the deep snow at dawn', 'zimage').length, 0);
});
