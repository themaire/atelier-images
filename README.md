# L'Atelier

Application web de création d'images avec ComfyUI, sur ce PC ou sur une machine distante jointe en SSH.
Angular pour l'interface, FastAPI et SQLite pour le serveur. L'idée de départ est dans `BRIEF.md`.

## Sur ce PC, sans Docker

Double-clic sur `Lancer-Atelier.bat`, puis http://127.0.0.1:4300. Première installation :

```bash
cd serveur && uv venv --python 3.12 .venv && uv pip install -r requirements.txt pytest --python .venv
cd ../interface && npm ci
```

ComfyUI n'est pas recopié : l'Atelier utilise `C:\ComfyUI` et le serveur, repris de `~/.config/images-comfyui/config.json` au premier lancement.

## Avec Docker, sur la machine de destination

```bash
cp .env.exemple .env            # choisir le mot de passe
docker volume create atelier_images && docker volume create atelier_base
docker compose up -d --build
```

- **Carte à distance** : déposer une clé SSH réservée à l'Atelier dans `secrets/cle_ssh`, relancer l'ouvrier, puis ajouter la machine dans Réglages.
- **Carte sur place** : activer le profil `carte` dans `.env` (il faut le NVIDIA Container Toolkit). Donner le dossier de modèles existant, ou les télécharger : `docker compose run --rm modeles zimage`.

Sauvegarder les images et la base :

```bash
docker compose stop
docker run --rm -v atelier_images:/images:ro -v atelier_base:/base:ro -v "$PWD":/s debian tar czf /s/sauvegarde.tgz /images /base
docker compose start
```

## Organisation

| Partie | Rôle |
|---|---|
| `serveur/atelier/api.py` | API, seule à répondre au navigateur |
| `serveur/atelier/ouvrier.py` | un fil par machine : tunnel, envoi, suivi, rangement |
| `serveur/atelier/recettes.py` | graphes ComfyUI, repris du skill images-comfyui |
| `serveur/atelier/traduction.py` | traduction de la phrase, par Claude, Ollama ou Google |
| `interface/src/app/phrase.ts` | lien entre la phrase libre et les champs guidés |

L'API et l'ouvrier ne se parlent que par la base. L'ouvrier n'annule que ses propres calculs et ne rend une carte que si sa file est vide.

## Tests

```bash
cd serveur && .venv/Scripts/python -m pytest tests
cd interface && node --test src/app/phrase.spec.ts && npx ng build
```
