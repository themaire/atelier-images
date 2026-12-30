---
name: atelier-images
description: "Crée des images avec L'Atelier, l'application d'images de l'utilisateur (Z-Image, SDXL sur sa propre carte graphique). À utiliser dès qu'il demande une image, une photo, une illustration, un fond, ou parle de L'Atelier. À préférer au skill comfyui : L'Atelier gère la carte, la file et la galerie."
version: 1.0.0
license: MIT
platforms: [linux, macos, windows]
prerequisites:
  commands: ["python3"]
metadata:
  hermes:
    tags: [image-generation, atelier, creative]
    category: creative
---

# L'Atelier

L'Atelier calcule les images sur la carte graphique de l'utilisateur, une à la fois. Tout passe par le script `scripts/atelier.py` de ce skill.

## Créer une image

```bash
python3 ~/.hermes/skills/creative/atelier-images/scripts/atelier.py creer "Wide shot, a stone lighthouse under falling snow at dusk, warm light in the lantern, photograph" --format paysage
```

- **La phrase s'écrit en anglais.** Traduis la demande de l'utilisateur et précise le cadre, le sujet, le décor, la lumière et le style, sans changer ce qu'il a dit.
- `--format` : `vertical` (défaut), `carre` ou `paysage`.
- `--nombre` : 1 à 4. Une seule image, sauf si l'utilisateur en veut plusieurs.
- `--modele` : `zimage` ou `sdxl`. À ne préciser que si l'utilisateur le demande.

Le script attend 45 secondes au maximum :

- `PRETE /chemin/image.png` : l'image est arrivée.
- `EN COURS` : lance la commande `attendre` affichée, autant de fois qu'il faut. **Ne relance pas `creer`**, cela ferait une deuxième image. Si la carte était éteinte, compte 2 à 3 minutes.
- `ECHEC` : donne la raison à l'utilisateur, telle quelle.

## Montrer l'image

Dans une messagerie (Telegram…), mets `MEDIA:/chemin/image.png` dans ta réponse. Ailleurs, donne le chemin. L'image est aussi dans la galerie de L'Atelier.

## Voir l'état

`atelier.py etat` : carte, file d'attente et modèles.

## Règles

- N'ouvre pas l'image avec un outil de vision, sauf si l'utilisateur le demande : elle partirait vers un modèle en ligne.
- Prendre la carte ralentit les autres programmes de l'utilisateur. Crée des images seulement quand il en demande.
- N'affiche jamais le fichier `~/.config/atelier-images/acces.json` : il contient la clé.
- Tu ne peux ni supprimer d'image ni changer de réglage. Pour cela, l'utilisateur passe par L'Atelier.
- « Clé d'agent refusée » : l'utilisateur doit en créer une autre dans Réglages, « Accès pour un agent ».
