# L'Atelier : une interface de création d'images très avancée (et plus)

Dossier de départ, écrit le 23/12/2026. Échanger en français, simplement.

## L'idée de Nicolas
Une application web de **génération d'images super avancée, voire plus** (animation, voix, montage), pour **n'importe quel sujet**.
Elle tire parti de toute l'expérience accumulée dans cinq skills.

**Ce que ce n'est pas :** un outil pour refaire les vidéos « Louis XIV ». Cette série a seulement servi à apprendre. Aucun personnage, style, texte ou format de la série ne doit être imposé dans l'application.

Tout ce qui suit est une **proposition** de Claude, à discuter.

## Le cœur : l'image
**Créer**
- Phrase libre, ou phrase guidée par champs : cadre, sujet, action, décor, lumière, style. Les deux restent synchronisées.
- Bouton « Traduire en anglais » : service en ligne adapté à la génération d'images (demande de Nicolas, 23/12/2026).
- Formats (vertical, carré, paysage), graine, nombre d'images, choix du modèle.
- Bibliothèque de styles et de phrases réutilisables, créés par l'utilisateur.

**Explorer**
- « Cousines » : même phrase, autres graines, en grille.
- « Garder la graine, changer un mot » : voir l'effet d'un seul détail.
- Tableau croisé : par exemple 4 lumières x 4 décors, calculés d'un coup.
- Comparer deux images avec un curseur avant/après.

**Retoucher**
- Consigne en français courant sur une image existante.
- Mélanger jusqu'à trois images (un personnage + un décor + un objet).
- Partir d'une photo personnelle.
- À étudier : retoucher seulement une zone peinte à la souris, agrandir, prolonger les bords.

**Garder un personnage constant** d'une image à l'autre, grâce à des images de référence.

**Retrouver**
- Galerie avec recherche, favoris, projets, étiquettes.
- Page d'aide dans l'application et journal des fonctionnalités (`JOURNAL.md`), tenus à jour à chaque ajout (demande de Nicolas, 23/12/2026).
- Créer des **projets**. Dans chacun, charger ses propres images, par exemple comme modèles d'inspiration (demande de Nicolas, 23/12/2026).
- Arbre généalogique : de quelle image vient celle-ci, avec quelle consigne.
- Chaque image garde sa recette complète (phrase, graine, modèle, réglages) : un clic pour la refaire à l'identique ou repartir de là.

**File d'attente** visible partout : avancement, durée estimée, priorité, annulation, calcul de nuit, notification à la fin.

## Et plus, ensuite
1. **Animer** une image : plan de 5 s, un seul geste par plan.
2. **Faire parler** un portrait avec une voix enregistrée dans le navigateur.
3. **Voix** : nettoyage, effets, transcription locale.
4. **Montage** : images, voix, sous-titres, musique, export selon la destination.

## Première version conseillée
Créer + cousines + galerie avec recettes + file d'attente, utilisable pour de vrai. Puis la retouche, puis l'exploration avancée. Le reste après.

## Ce qui existe déjà, à réutiliser
Dépôt `C:\Users\nelie\Documents\github\claude-skills` (branche `skills-video` tant qu'elle n'est pas fusionnée). **Lire d'abord les SKILL.md** : les leçons apprises y sont.

| Skill | Outil | Rôle |
|---|---|---|
| **images-comfyui** (le principal) | `scripts/comfy.py` | image, retouche, mélange, file, démarrage et arrêt, local ou SSH |
| animer-images | `comfy.py animer` / `parler` | plan muet, portrait qui parle |
| voix-et-son | `nettoyer.py`, `transcrire.py` | son, transcription locale |
| montage-video | `monter.py`, `musique.py` | assemblage, sous-titres, musique |
| realiser-video | `projet.py`, `plans.json` | organisation d'une vidéo |

Modèles en place : Z-Image Turbo (création), Qwen-Image-Edit (retouche), Wan 2.2 (animation et parole), SDXL (secours sur le PC).

## Leçons à inscrire dans l'application
- Sur le serveur, une image verticale (1088x1920) prend environ 17 s, une retouche 40 à 55 s, un clip de 5 s environ 10 min.
- Phrase courte = la machine décide de tout le reste. Le montrer aide à écrire de meilleures phrases.
- Ne jamais écraser ni effacer sans demande : des versions, toujours.
- Mode rapide pour les essais, qualité complète pour les finaux.

## Contraintes techniques
- PC portable Windows, carte de 4 Go ; serveur Linux joint par `ssh ollama`, carte de 16 Go, à travers un VPN.
- ComfyUI n'écoute que sur la machine elle-même, accès par tunnel SSH : **ne pas l'exposer sur le réseau**.
- La carte du serveur est partagée avec Ollama (gemma4:26b). `comfy.py demarrer` libère la carte, `comfy.py arreter` recharge Gemma. Ne supprimer aucun modèle.
- `comfy.py` est une ligne de commande, avec un journal unique (`~/.config/images-comfyui/travaux.json`) : prévu pour un seul utilisateur. L'application aura sans doute besoin de sa propre base.
- Photos et voix personnelles : elles restent sur les machines de Nicolas. Pas de clonage de voix sans accord.

## À décider avec Nicolas
1. Pour qui ? Nicolas seul, ou aussi des collègues ? (Comptes, file partagée, sécurité.)
2. Où tourne l'application : PC ou serveur ?
3. Une IA qui aide à écrire les phrases ? Gemma et ComfyUI ne tiennent pas ensemble sur la carte.
4. Quelle technique ? Simple (Python + page web), ou Angular si l'application doit durer.
5. Le nom : « atelier-video » ne convient plus vraiment. « atelier-images » ?
