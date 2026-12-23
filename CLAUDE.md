# L'Atelier : règles du projet

Échanger en français, simplement. L'idée de départ et les demandes de Nicolas sont dans `BRIEF.md`, l'organisation du code dans `README.md`.

## À chaque fonctionnalité ajoutée, changée ou retirée

1. **Journal** : ajouter une entrée en haut de `JOURNAL.md` (date, ce qui change pour l'utilisateur, ce qui n'a pas été vérifié).
2. **Aide** : mettre à jour la page d'aide de l'application, `interface/src/app/aide.ts`. Elle décrit ce qui existe, jamais ce qui est prévu.
3. Les deux partent dans le même commit que la fonctionnalité.

## À respecter

- La carte du serveur est partagée. L'Atelier n'annule et n'arrête que ce qui est à lui ; les calculs des autres programmes ne sont jamais touchés ni dépassés dans la file.
- Rien n'est effacé sans demande : la corbeille d'abord. Seule exception : « Supprimer le projet et ses images », après annonce du nombre d'images.
- Les images restent sur les machines de Nicolas. Seule la phrase peut partir en ligne (Claude ou Google ; pas avec Ollama en local), au clic sur « Enrichir », « En anglais » ou « En français ».
- Aucune clé ni mot de passe dans git. Une clé enregistrée n'est jamais renvoyée au navigateur.
- La base de Nicolas contient de vraies images : une nouvelle colonne s'ajoute dans `base.preparer()`, sans recréer la base. Pour essayer, utiliser un autre dossier avec `ATELIER_DONNEES`.
