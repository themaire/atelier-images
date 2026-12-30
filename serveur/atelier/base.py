"""Base SQLite et dossiers. L'API et l'ouvrier la partagent."""
import io
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from PIL import Image, ImageOps

from .recettes import RECETTES

DONNEES = Path(os.environ.get("ATELIER_DONNEES", "donnees")).resolve()
IMAGES = Path(os.environ.get("ATELIER_IMAGES", DONNEES / "images")).resolve()
BASE = DONNEES / "atelier.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS reglages (cle TEXT PRIMARY KEY, valeur TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS machines (
  id INTEGER PRIMARY KEY, nom TEXT NOT NULL, type TEXT NOT NULL CHECK (type IN ('direct','ssh')),
  url TEXT, ssh_hote TEXT, ssh_utilisateur TEXT, ssh_port INTEGER, port_distant INTEGER NOT NULL DEFAULT 8188,
  cmd_demarrer TEXT, cmd_arreter TEXT, active INTEGER NOT NULL DEFAULT 1,
  rendre_auto INTEGER NOT NULL DEFAULT 1, prise INTEGER NOT NULL DEFAULT 0,
  a_rendre INTEGER NOT NULL DEFAULT 0,
  ordre TEXT, etat TEXT NOT NULL DEFAULT '{}');
CREATE TABLE IF NOT EXISTS projets (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, cree_le TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS travaux (
  id INTEGER PRIMARY KEY, statut TEXT NOT NULL DEFAULT 'attente'
    CHECK (statut IN ('attente','envoye','calcul','fini','rate','annule')),
  phrase TEXT NOT NULL, champs TEXT NOT NULL DEFAULT '{}', contre TEXT NOT NULL DEFAULT '',
  recette TEXT NOT NULL, largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL, graine INTEGER NOT NULL,
  machine_id INTEGER, prise_par INTEGER, nuit INTEGER NOT NULL DEFAULT 0, priorite INTEGER NOT NULL DEFAULT 0,
  projet_id INTEGER REFERENCES projets(id) ON DELETE SET NULL, parent_id INTEGER, lien TEXT,
  exemples TEXT NOT NULL DEFAULT '[]', auteur TEXT NOT NULL DEFAULT '', duree INTEGER NOT NULL DEFAULT 0, prompt_id TEXT, tentatives INTEGER NOT NULL DEFAULT 0, annuler INTEGER NOT NULL DEFAULT 0, erreur TEXT,
  cree_le TEXT NOT NULL DEFAULT (datetime('now')), debut_le TEXT, fini_le TEXT, image_id INTEGER);
CREATE INDEX IF NOT EXISTS travaux_statut ON travaux(statut);
CREATE TABLE IF NOT EXISTS images (
  id INTEGER PRIMARY KEY, origine TEXT NOT NULL DEFAULT 'calcul' CHECK (origine IN ('calcul','import')), fichier TEXT NOT NULL, vignette TEXT NOT NULL, largeur INTEGER NOT NULL, hauteur INTEGER NOT NULL,
  phrase TEXT NOT NULL, champs TEXT NOT NULL DEFAULT '{}', contre TEXT NOT NULL DEFAULT '', recette TEXT NOT NULL,
  reglages TEXT NOT NULL DEFAULT '{}', graine INTEGER NOT NULL, machine TEXT, machine_id INTEGER, calcul_s REAL,
  parent_id INTEGER, lien TEXT, exemples TEXT NOT NULL DEFAULT '[]', auteur TEXT NOT NULL DEFAULT '', duree INTEGER NOT NULL DEFAULT 0, projet_id INTEGER REFERENCES projets(id) ON DELETE SET NULL,
  favori INTEGER NOT NULL DEFAULT 0, corbeille INTEGER NOT NULL DEFAULT 0, etiquettes TEXT NOT NULL DEFAULT '',
  cree_le TEXT NOT NULL DEFAULT (datetime('now')));
CREATE INDEX IF NOT EXISTS images_parent ON images(parent_id);
CREATE TABLE IF NOT EXISTS phrases (id INTEGER PRIMARY KEY, nom TEXT NOT NULL, champ TEXT NOT NULL, texte TEXT NOT NULL);
"""

REGLAGES = {"nuit_debut": "22:00", "nuit_fin": "07:00", "recette": "zimage", "format": "vertical"}


@contextmanager
def ouvrir():
    """Une transaction : validée à la sortie, annulée si une erreur survient."""
    c = sqlite3.connect(BASE, timeout=20)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        with c:
            yield c
    finally:
        c.close()


def preparer():
    DONNEES.mkdir(parents=True, exist_ok=True)
    IMAGES.mkdir(parents=True, exist_ok=True)
    with ouvrir() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        # Colonnes ajoutées après la première version : la base existante est complétée sur place.
        for table, colonne, genre in (("machines", "a_rendre", "INTEGER NOT NULL DEFAULT 0"),
                                      ("travaux", "exemples", "TEXT NOT NULL DEFAULT '[]'"), ("images", "exemples", "TEXT NOT NULL DEFAULT '[]'"),
                                      ("travaux", "auteur", "TEXT NOT NULL DEFAULT ''"), ("images", "auteur", "TEXT NOT NULL DEFAULT ''"),
                                      ("travaux", "duree", "INTEGER NOT NULL DEFAULT 0"), ("images", "duree", "INTEGER NOT NULL DEFAULT 0")):
            if colonne not in [x["name"] for x in c.execute(f"PRAGMA table_info({table})")]:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {colonne} {genre}")
        for k, v in {**REGLAGES, "_secret": secrets.token_hex(32)}.items():
            c.execute("INSERT OR IGNORE INTO reglages VALUES (?,?)", (k, v))
        # De nouveaux modèles pris en charge : ce qu'on savait de chaque carte est à revérifier à sa prochaine réponse.
        connus = ",".join(sorted(RECETTES))
        vus = c.execute("SELECT valeur FROM reglages WHERE cle='_modeles_connus'").fetchone()
        if not vus or vus["valeur"] != connus:
            for m in c.execute("SELECT id, etat FROM machines").fetchall():
                etat = json.loads(m["etat"])
                etat.pop("recettes", None)
                c.execute("UPDATE machines SET etat=? WHERE id=?", (json.dumps(etat), m["id"]))
            c.execute("INSERT OR REPLACE INTO reglages VALUES ('_modeles_connus',?)", (connus,))
        # Une seule fois : si l'utilisateur supprime une machine, elle ne revient pas au redémarrage.
        premiere_fois = c.execute("INSERT OR IGNORE INTO reglages VALUES ('_machines_semees','1')").rowcount
        if premiere_fois:
            for m in machines_de_depart():
                ajouter(c, "machines", m)


def machines_de_depart():
    """ComfyUI embarqué (Docker), ou machines déjà déclarées pour le skill images-comfyui."""
    if url := os.environ.get("ATELIER_COMFY_URL"):
        yield {"nom": "Carte embarquée", "type": "direct", "url": url}
    f = os.environ.get("ATELIER_CONFIG_SKILL")
    if f and Path(f).exists():
        for nom, x in json.loads(Path(f).read_text(encoding="utf-8"))["instances"].items():
            if x.get("ssh"):
                yield {"nom": nom.capitalize(), "type": "ssh", "ssh_hote": x["ssh"], "port_distant": x.get("port_distant", 8188),
                       "cmd_demarrer": x.get("demarrer"), "cmd_arreter": x.get("arreter")}
            else:
                yield {"nom": "Ce PC" if nom == "local" else nom.capitalize(), "type": "direct", "url": x["url"]}


def ajouter(c, table, valeurs):
    q = f"INSERT INTO {table} ({','.join(valeurs)}) VALUES ({','.join('?' * len(valeurs))})"
    return c.execute(q, tuple(valeurs.values())).lastrowid


def modifier(c, table, id_, valeurs):
    """Les noms de colonnes viennent toujours du code ou d'un modèle validé, jamais du navigateur."""
    if valeurs:
        q = f"UPDATE {table} SET {','.join(k + '=?' for k in valeurs)} WHERE id=?"
        return c.execute(q, (*valeurs.values(), id_)).rowcount
    return 1


def reglages(c):
    return {r["cle"]: r["valeur"] for r in c.execute("SELECT * FROM reglages")}


def carte(c):
    """La carte choisie. L'Atelier est toujours sur une carte : à défaut de choix, la plus grosse."""
    ids = [(json.loads(m["etat"]).get("memoire", 0), -m["id"]) for m in c.execute("SELECT id, etat FROM machines WHERE active=1")]
    choix = reglages(c).get("_carte", "")
    if choix.isdigit() and any(-i == int(choix) for _, i in ids):
        return int(choix)
    return -max(ids)[1] if ids else None


def sans_traces(chemin, cote, format_):
    """Copie réduite d'une image, sans ses données cachées (lieu, appareil), prête à être envoyée à un modèle."""
    with Image.open(chemin) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((cote, cote))
    propre, f = Image.new("RGB", im.size), io.BytesIO()
    propre.paste(im)
    propre.save(f, format_, **({"compress_level": 1} if format_ == "PNG" else {"quality": 90}))
    return f.getvalue()


def vignette(image, chemin):
    v = image.convert("RGB")
    v.thumbnail((640, 640))
    v.save(chemin, "WEBP", quality=82)
