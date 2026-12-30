# Journal de L'Atelier

Le plus récent en haut. Chaque entrée dit ce qui change pour l'utilisateur et ce qui reste à vérifier.

## 30/12/2026

### Animer une image
- Bouton « Animer » sur la page d'une image : une phrase dit ce qui bouge, et Wan 2.2 en fait un clip muet de 3 ou 5 secondes, à 24 images par seconde. Gestes tout prêts, traduction en anglais, une à trois prises, attente de la nuit.
- Le clip se range avec les images : galerie, projets, favoris, corbeille, export. Sa durée est affichée sur la miniature. « Autre prise » refait le même mouvement avec une autre graine.
- La vidéo est écrite dans le dossier temporaire de ComfyUI, effacé à son prochain départ.
- Essayé sur le serveur, 3 secondes en 1280 × 704 : 4 min 51. Une chasse au galop, vue de côté, est restée nette et cohérente jusqu'au bout.
- À vérifier : un clip de 5 secondes, un visage, et la traduction du mouvement avec Gemma.

### Un modèle de plus : Qwen-Image 2.1 Turbo
- Il marche avec ou sans images d'exemple, et apparaît donc dans les deux listes de modèles. Sa licence interdit l'usage commercial. Les choix par défaut ne changent pas.
- Même phrase, même graine, un seul essai par sujet, temps avec chargement du modèle quand il a lieu :
  - sans exemple : 32 à 40 s, contre 27 à 31 s pour Z-Image. Texte sur un panneau juste avec les deux ; scène de marché mieux réussie par Z-Image, Qwen 2.1 fait se serrer la main au lieu de vendre des pommes ;
  - une image d'exemple (le lieu, de nuit) : 41 s, contre 15 s pour Flux 2 Klein et 33 s pour Qwen Image Edit. Lieu bien gardé par Qwen 2.1 et Klein ; Qwen Image Edit a ajouté des tabourets et une ombre fausse ;
  - trois images d'exemple : 59 s, contre 33 s et 72 s. Qwen 2.1 garde le mieux ensemble l'objet et le lieu, mais a ignoré la lumière demandée, que les deux autres ont suivie.
- À vérifier : la ressemblance d'une personne, et la phrase plus détaillée que ce modèle semble attendre.

### Un agent peut demander des images
- Dans Réglages, « Accès pour un agent » crée une clé pour Hermes ou un autre agent. Ses demandes passent dans la file, prennent la carte si elle est éteinte, et ses images arrivent dans la galerie, avec le badge de Hermes sur les miniatures et l'étiquette « hermes » pour les retrouver.
- La clé n'ouvre rien d'autre : ni les autres images, ni les suppressions, ni les réglages. Elle n'est montrée qu'une fois et se supprime d'un clic.
- Skill pour Hermes dans `agents/hermes/atelier-images`.
- Essayé depuis la machine de Hermes avec le script du skill : carte prise, image reçue, accès aux autres images refusé.
- À vérifier : une demande en langage courant, dans une conversation avec Hermes.

### Première installation avec Docker
- L'Atelier tourne en conteneurs sur une machine sans carte : page, mot de passe et traduction par Ollama vérifiés. Environ 190 Mo de mémoire.
- Carte à distance vérifiée avec une clé SSH réservée à l'Atelier : carte prise, image Z-Image de 720 × 1280 en 25 s, carte rendue et Gemma rechargé.
- La clé SSH de l'Atelier est limitée par un gardien (`docker/garde-ssh.sh`) : prendre et rendre la carte, lire et charger les modèles d'Ollama, tunnel vers ComfyUI. Tout le reste est refusé.

### Décrire une image
- Bouton « Décrire » sur la page d'une image et sous les images d'exemple : Ollama regarde l'image et écrit la phrase, rangée aussi dans la phrase guidée, avec retour en arrière. Jamais avec Claude ni Google, pour que les images restent sur les machines de l'utilisateur.
- Essayé avec Gemma 26b sur le serveur, sur un lieu, une forêt et un objet : fidèle, en 8 à 26 secondes.

### La galerie garde la recherche
- Recherche, filtres et position dans la page sont gardés quand on ouvre une image puis qu'on revient. « Tout revoir » les enlève.

## 24/12/2026

### Zoomer dans une image
- Un clic sur l'image ouverte l'agrandit dans la page, à sa taille réelle ou au double si elle est petite. Le curseur suffit pour s'y déplacer. Un deuxième clic ou Échap la remet à la taille de la vue. Elle ne s'ouvre plus dans un nouvel onglet.

### Passer d'une image à l'autre
- Sur la page d'une image, un bouton de chaque côté et les flèches gauche et droite du clavier. On reste dans la liste d'où l'on vient (galerie filtrée, projet, mur de Créer), et la suite se charge toute seule. « Précédent » du navigateur ramène à cette page.

### Projet public
- Licence MIT, et capture des images d'exemple dans le README.

### Guider avec des images d'exemple
- Dans Créer, une à trois images d'exemple accompagnent la phrase : envoyées depuis l'ordinateur, glissées, ou prises dans l'Atelier. Chaque image a un numéro à citer dans la phrase (« image 1 »).
- Page d'une image : bouton « Prendre en exemple », et rappel des exemples suivis. « Repartir de là » et « 4 cousines » les reprennent.
- Deux modèles s'en chargent, déjà présents sur le serveur. Même essai, 928 × 1664 : Flux 2 Klein 21 à 27 s, garde mieux le lieu, choisi par défaut ; Qwen Image Edit 41 à 65 s, garde mieux un objet mais a réinventé le lieu avec trois images.
- Sur une carte sans ces modèles, l'Atelier le dit et propose de changer de carte.
- Les images partent vers ComfyUI sans leurs données cachées, dans son dossier temporaire.
- Traduire et enrichir gardent les numéros d'images, vérifié avec Gemma 26b.
- À vérifier : la ressemblance d'une personne, pas essayée.

### README illustré
- Présentation du projet avec deux captures de l'application (dossier `img`).

### Supprimer un projet avec ses images
- Dans un projet, « Modifier » propose « Supprimer le projet et ses images » : les fichiers sont effacés du disque, corbeille du projet comprise. Le nombre d'images est annoncé et une confirmation demandée. Si ce nombre a changé, ou si un travail du projet est encore dans la file, rien n'est effacé.

### Traduire en français
- Bouton « En français » dans Créer, pour comprendre et retoucher une phrase anglaise. « Traduire en anglais » devient « En anglais ». Avec Claude, Ollama ou Google, et retour en arrière d'un clic.

### Retour de Gemma vérifié
- Suite complète observée en vrai : images, traduction sur le processeur, carte rendue, puis Gemma de nouveau à 95 % sur la carte 12 secondes après.

## 23/12/2026

### Le chatbot retrouve sa vitesse
- En prenant la carte d'un serveur, l'Atelier retient quels modèles Ollama y étaient. Une fois la carte rendue, il vérifie qu'ils y sont revenus, et les y remet si un chatbot les a rechargés sur le processeur entre-temps.

### Traduire pendant que la carte fait des images
- Correction : la deuxième traduction pouvait recharger le modèle sur la carte occupée. Il reste maintenant sur le processeur.
- Correction : une fois la carte rendue, Gemma pouvait rester sur le processeur. L'Atelier l'en retire d'abord, puis il est rechargé sur la carte.
- Mesuré avec Gemma 26b sur le processeur du serveur : 28 s la première fois, chargement compris.
- À vérifier : la suite complète (images, traduction, retour de la carte) en conditions réelles.

### Bouton « Enrichir »
- À côté de « Traduire en anglais » : traduit et complète une phrase courte (cadre, décor, lumière, style), sans changer ce qui est écrit. Les ajouts se voient dans la phrase guidée et s'annulent d'un clic. Avec Claude ou Ollama.
- Mesuré : 4 à 5 s avec Gemma 26b chargé sur la carte du serveur, environ 3 minutes avec Gemma 12b sur un Raspberry Pi. La limite d'attente d'Ollama passe de 3 à 5 minutes.

### Traduire avec Ollama
- Troisième traducteur dans Réglages : un modèle Ollama sur sa propre machine, sans clé. L'adresse, le modèle et l'usage de la carte se choisissent.
- Par défaut le modèle travaille sur le processeur, pour laisser la carte aux images. Un modèle déjà chargé est utilisé tel quel.
- Mesuré : Gemma 26b déjà chargé sur la carte du serveur, 3 à 4 s, fidèle. Gemma e4b sur le processeur du serveur, 11 à 19 s, correct. Sur un Raspberry Pi, granite 3b et phi3 vont en 16 à 90 s mais déforment la phrase ; Gemma 12b est fidèle mais demande 2 minutes ou plus, et dépasse parfois la limite de 3 minutes.

### Le tunnel vers le serveur ne se fige plus
- Correction : quand ComfyUI restait longtemps éteint sur le serveur, la connexion se bloquait. La carte semblait ensuite hors ligne alors qu'elle tournait. Une connexion muette est maintenant remplacée toute seule.

### Plus d'attente muette
- La carte de ce PC se rallume toute seule quand un travail l'attend. Celle du serveur attend toujours un clic, car elle sert à Gemma.
- Si rien ne se calcule, Créer et File disent pourquoi et proposent « Prendre la carte ».

### Le modèle suit la carte
- Correction : en changeant de carte depuis Réglages, le modèle ne suivait pas, et l'image attendait sans fin. Le modèle suit maintenant partout, et l'Atelier refuse un travail impossible en disant pourquoi.
- Dans la file, un travail bloqué propose « Passer en… » le modèle présent sur la carte.

### Page d'aide et journal
- Page **Aide** dans l'application : le mode d'emploi de chaque écran.
- Ce journal, et la règle de les tenir à jour (`CLAUDE.md`).

### À qui est la carte ?
- L'Atelier distingue ses calculs de ceux des autres programmes, dans Réglages, File et Créer.
- On est toujours sur une carte précise, affichée en bas du menu. « Automatique » disparaît. Les travaux en attente suivent la carte choisie.
- « Rendre la carte » n'est plus refusé quand elle est occupée : elle est rendue une fois tous les calculs finis. On peut changer d'avis.
- Un ComfyUI lancé sur ce PC par l'Atelier peut être arrêté même après un redémarrage de l'Atelier.
- Correction : une ancienne vignette pouvait s'afficher à la place d'une image récente portant le même numéro.
- À vérifier : le retour réel de la carte du serveur à Gemma.

### Traduction de la phrase
- Bouton « Traduire en anglais », par Claude (adapté aux modèles d'image) ou Google Traduction. Retour possible à la phrase d'origine.
- À vérifier : une vraie traduction, faute de clé.

### Projets et images personnelles
- Créer, renommer et supprimer des projets. Y déposer ses propres images d'exemple (JPEG, PNG, WebP).
- Ces images ne guident pas encore la création.

### Première version
- Créer (phrase libre ou guidée, conseils, bibliothèque, essai rapide, calcul de nuit), cousines, reprise d'une image.
- Galerie avec recettes, favoris, étiquettes, corbeille, export et arbre généalogique.
- File avec durées mesurées, priorité, annulation et relance. Réglages des machines, en direct ou par SSH.
- Première vraie image calculée sur le serveur.
- À vérifier : Docker Compose, jamais construit ni lancé.
