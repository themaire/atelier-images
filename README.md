# L'Atelier

**Tes images, tes machines, ta carte graphique.** Écris une phrase en français, ajoute une photo d'exemple si tu veux, et l'Atelier crée l'image chez toi, sans abonnement.

`Angular` · `FastAPI` · `SQLite` · `ComfyUI` · `Ollama` · `SSH` · [licence MIT](LICENSE)

![Créer avec des images d'exemple : une bibliothèque, une forêt au soleil couchant et une théière](img/exemples.webp)

*Guider avec des **images d'exemple**. La phrase dit ce qu'on prend de chacune : la théière de l'image 3, sur la table de la bibliothèque de l'image 1, avec la lumière de l'image 2. Le résultat est en haut, au milieu du mur : 27 secondes de calcul sur une carte de 16 Go.*

## Pourquoi ce projet ?

> « Pourquoi tu l'as fait, ça existe déjà ? »
>
> **Pour apprendre à le faire.**

Des outils comme InvokeAI ou SwarmUI existent, et ils sont très bons. Mais utiliser un outil et comprendre comment il marche, ce n'est pas pareil.

Il y avait aussi un vrai besoin : ma carte graphique est partagée avec un chatbot. Il me fallait un outil qui sache la prendre, laisser passer les calculs des autres, puis la rendre comme il l'a trouvée.

Projet imaginé, dirigé et testé par moi, codé avec Claude Code.

## Ce qu'on peut faire

- **Écrire sa phrase** librement ou champ par champ : cadre, sujet, action, décor, lumière, style.
- **Écrire en français** : la phrase est traduite en anglais, ou enrichie si elle est courte. Avec Ollama, elle ne quitte pas ses propres machines. Claude et Google sont aussi proposés, avec une clé.
- **Guider avec des images** : une à trois images d'exemple et une phrase, comme « la pièce de l'image 1 avec la lumière de l'image 2 ».
- **Décrire une image existante** : un modèle Ollama qui voit en tire une phrase à retoucher, sans que l'image quitte ses propres machines.
- **Animer une image** : une phrase dit ce qui bouge, et l'image devient un clip muet de 3 ou 5 secondes.
- **Explorer** : quatre « cousines » d'une image, reprise avec la même graine, arbre généalogique.
- **Regarder de près** : zoom d'un clic, et flèches du clavier pour passer d'une image à l'autre.
- **Ranger** : projets, images d'exemple personnelles, favoris, étiquettes, recherche, export en zip.
- **Partager la carte graphique** : l'Atelier reconnaît ses calculs, laisse passer ceux des autres programmes, prend et rend la carte, et y remet les modèles Ollama ensuite.
- **Calculer la nuit** : les travaux choisis attendent l'heure réglée.
- **Demander à un agent** : Hermes crée des images depuis une conversation, avec une clé qui ne lui montre que les siennes. [Le brancher](#brancher-un-agent-hermes).

![L'écran Créer : la phrase et ses réglages à gauche, les dernières images à droite](img/creer.webp)

*L'écran **Créer**. À gauche, la phrase, les boutons pour l'enrichir ou la traduire, le format, le modèle et la carte. À droite, le mur des dernières images. En bas du menu, la carte utilisée et son état.*

![La galerie : les images créées, avec recherche, projets, favoris et corbeille](img/galerie.webp)

*La **Galerie**. On y cherche par mot, étiquette ou graine. Un clic sur une image ouvre sa recette.*

Le mode d'emploi complet est dans l'application, page **Aide**. L'historique des fonctionnalités est dans [`JOURNAL.md`](JOURNAL.md), l'idée de départ dans [`BRIEF.md`](BRIEF.md).

## Comment ça marche

```
navigateur ── interface (Angular) ── API (FastAPI) ── base SQLite ── ouvrier ──┬── ComfyUI sur ce PC
agent (Hermes), avec sa clé ────────────┤                                      └── ComfyUI sur le serveur, par tunnel SSH
                                        ├── Ollama, Claude ou Google (traduire, enrichir)
                                        └── Ollama seulement (décrire une image)
```

| Modèle d'image | Pour quoi | Carte |
|---|---|---|
| Z-Image Turbo | suit bien les phrases | grosse carte (16 Go) |
| SDXL (DreamShaper) | essais simples, avec des mots-clés | petite carte (4 Go) |
| Flux 2 Klein | suit des images d'exemple, garde bien les lieux | grosse carte (16 Go) |
| Qwen Image Edit | suit des images d'exemple, garde bien les objets | grosse carte (16 Go) et 30 Go de mémoire |
| Qwen-Image 2.1 Turbo | avec ou sans images d'exemple, usage non commercial | grosse carte (16 Go) et 30 Go de mémoire |
| Wan 2.2 (5B) | anime une image, clips de 3 ou 5 secondes | grosse carte (16 Go), environ 5 minutes pour 3 secondes |

## Sur ce PC, sans Docker

Double-clic sur `Lancer-Atelier.bat`, puis http://127.0.0.1:4300. Première installation :

```bash
cd serveur && uv venv --python 3.12 .venv && uv pip install -r requirements.txt pytest --python .venv
cd ../interface && npm ci
```

ComfyUI n'est pas recopié : l'Atelier utilise `C:\ComfyUI` et le serveur, repris de `~/.config/images-comfyui/config.json` au premier lancement.

## Avec Docker, sur la machine de destination

Essayé sur Ubuntu avec Docker 29, sans carte sur place. La machine a déjà un site sur le port 80 ? Change `ATELIER_ECOUTE`, `ATELIER_PORT_HTTP` et `ATELIER_PORT_HTTPS` dans `.env`.

```bash
cp .env.exemple .env            # choisir le mot de passe
docker volume create atelier_images && docker volume create atelier_base
docker compose up -d --build
```

- **Carte à distance** : déposer une clé SSH réservée à l'Atelier dans `secrets/cle_ssh`, relancer l'ouvrier, puis ajouter la machine dans Réglages. Limiter cette clé, voir ci-dessous.
- **Carte sur place** : activer le profil `carte` dans `.env` (il faut le NVIDIA Container Toolkit). Donner le dossier de modèles existant, ou les télécharger : `docker compose run --rm modeles zimage`.

### Limiter la clé SSH

Sur la machine à carte, la clé de l'Atelier n'a besoin que de cinq commandes et d'un tunnel vers ComfyUI. Copier `docker/garde-ssh.sh` dans `~/.ssh/garde-atelier.sh` (`chmod 700`), puis écrire la clé ainsi, sur une seule ligne de `~/.ssh/authorized_keys` :

```
restrict,port-forwarding,permitopen="127.0.0.1:8188",permitlisten="127.0.0.1:1",from="ADRESSE_DE_L_ATELIER",command="/home/UTILISATEUR/.ssh/garde-atelier.sh" ssh-ed25519 AAAA… atelier
```

Terminal, copie de fichiers, autres ports et autres commandes sont refusés. Les refus se lisent avec `journalctl -t atelier-ssh`. Les commandes de Réglages doivent rester `comfyui/demarrer.sh` et `comfyui/arreter.sh`, sinon adapter le gardien.

### Sauvegarder les images et la base

```bash
docker compose stop
docker run --rm -v atelier_images:/images:ro -v atelier_base:/base:ro -v "$PWD":/s debian tar czf /s/sauvegarde.tgz /images /base
docker compose start
```

## Brancher un agent (Hermes)

Un agent peut demander des images à ta place : « fais-moi un phare sous la neige ». Il passe par L'Atelier et non par ComfyUI, qui reste fermé au réseau. L'Atelier garde donc la main sur la carte, la file et la galerie.

1. Dans Réglages, « Accès pour un agent », créer une clé. Elle n'est montrée qu'une fois ; la base n'en garde que l'empreinte.
2. Copier `agents/hermes/atelier-images` dans `~/.hermes/skills/creative/` sur la machine de Hermes.
3. Y créer `~/.config/atelier-images/acces.json`, lisible par lui seul (`chmod 600`) :

```json
{"adresse": "http://ADRESSE_DE_L_ATELIER:PORT", "cle": "LA_CLE"}
```

| L'agent peut | L'agent ne peut pas |
|---|---|
| Demander 1 à 4 images, 8 en attente au maximum | Voir les autres images ni les projets |
| Prendre la carte si elle est éteinte | Supprimer, régler, rendre la carte |
| Suivre ses demandes et recevoir ses images | Utiliser des images d'exemple |

Ses images portent son badge sur les miniatures et l'étiquette « hermes », à taper dans la recherche de la galerie pour les retrouver. Leur page indique « Auteur : Hermes ».

Un autre agent peut s'en servir avec l'en-tête `Authorization: Bearer LA_CLE` :

| Adresse | Rôle |
|---|---|
| `GET /api/agent` | carte, file, formats et modèles |
| `POST /api/agent/images` | `{"phrase", "format", "modele", "nombre"}`, rend les numéros des demandes |
| `GET /api/agent/travaux/{id}` | `statut`, `message`, numéro de l'`image` |
| `GET /api/agent/images/{id}` | le fichier |

Sans HTTPS, la clé circule en clair : à garder sur un réseau de confiance.

## Organisation

| Partie | Rôle |
|---|---|
| `serveur/atelier/api.py` | API, seule à répondre au navigateur |
| `serveur/atelier/ouvrier.py` | un fil par machine : tunnel, envoi, suivi, rangement |
| `serveur/atelier/recettes.py` | graphes ComfyUI, repris du skill images-comfyui |
| `serveur/atelier/traduction.py` | traduction et enrichissement de la phrase, par Claude, Ollama ou Google ; description d'image, par Ollama |
| `docker/` | images Docker, et gardien de la clé SSH |
| `agents/hermes/` | skill à donner à Hermes |
| `interface/src/app/` | un fichier par écran : créer, galerie, projets, file, réglages, aide |
| `interface/src/app/phrase.ts` | lien entre la phrase libre et les champs guidés |

L'API et l'ouvrier ne se parlent que par la base. L'ouvrier n'annule que ses propres calculs et ne rend une carte que si sa file est vide.

## Tests

```bash
cd serveur && .venv/Scripts/python -m pytest tests
cd interface && node --test src/app/phrase.spec.ts && npx ng build
```

## Licence

[MIT](LICENSE) : tu peux utiliser, modifier et partager ce code. Les modèles d'image ont chacun leur propre licence, à vérifier avant un usage commercial.

Le badge de Hermes vient de [Hermes Agent](https://github.com/NousResearch/hermes-agent), de Nous Research, sous licence MIT.
