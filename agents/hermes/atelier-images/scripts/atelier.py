#!/usr/bin/env python3
"""Demande des images à L'Atelier. Aucune dépendance. L'adresse et la clé sont dans ~/.config/atelier-images/acces.json"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ACCES = Path.home() / ".config/atelier-images/acces.json"
SORTIE = Path.home() / "images-atelier"
ATTENTE = 45        # le terminal de Hermes coupe une commande au bout de 60 secondes


class SansDetour(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):     # la clé ne suit jamais une redirection
        return None


ouvreur = urllib.request.build_opener(urllib.request.ProxyHandler({}), SansDetour)


def appel(chemin, corps=None, brut=False):
    try:
        acces = json.loads(ACCES.read_text(encoding="utf-8"))
        adresse, cle = acces["adresse"].rstrip("/"), acces["cle"]
    except (OSError, ValueError, KeyError):
        sys.exit(f"ECHEC Fichier d'accès absent ou incomplet : {ACCES}")
    r = urllib.request.Request(f"{adresse}/api/agent{chemin}", None if corps is None else json.dumps(corps).encode(),
                               {"Authorization": f"Bearer {cle}", "Content-Type": "application/json"})
    try:
        with ouvreur.open(r, timeout=30) as f:
            return f.read() if brut else json.load(f)
    except urllib.error.HTTPError as e:
        try:
            raison = json.load(e)["detail"]
        except (ValueError, KeyError, TypeError):
            raison = ""
        sys.exit(f"ECHEC {raison if isinstance(raison, str) and raison else f'erreur {e.code}'}")
    except OSError as e:
        sys.exit(f"ECHEC L'Atelier ne répond pas : {getattr(e, 'reason', e)}")


def attendre(ids):
    fin, rates = time.time() + ATTENTE, 0
    while True:
        reste, message = [], ""
        for i in ids:
            t = appel(f"/travaux/{i}")
            if t["statut"] == "fini" and t["image"]:
                SORTIE.mkdir(parents=True, exist_ok=True)
                f = SORTIE / f"atelier-{t['image']}.png"
                f.write_bytes(appel(f"/images/{t['image']}", brut=True))
                print(f"PRETE {f}", flush=True)
            elif t["statut"] in ("attente", "envoye", "calcul"):
                reste.append(i)
                message = message or t["message"]
            else:
                rates += 1
                print(f"ECHEC demande {i} : {t['message'] or 'annulée ou supprimée'}", flush=True)
        ids = reste
        if not ids:
            return 1 if rates else 0
        if time.time() > fin:
            print(f"EN COURS {message}\nPour la suite : python3 {Path(__file__).resolve()} attendre {' '.join(map(str, ids))}")
            return 0
        time.sleep(3)


def principal():
    p = argparse.ArgumentParser(description="Demande des images à L'Atelier")
    s = p.add_subparsers(dest="quoi", required=True)
    s.add_parser("etat")
    c = s.add_parser("creer")
    c.add_argument("phrase")
    c.add_argument("--format", choices=["vertical", "carre", "paysage"], default="vertical")
    c.add_argument("--modele", choices=["zimage", "sdxl"])
    c.add_argument("--nombre", type=int, choices=range(1, 5), default=1)
    s.add_parser("attendre").add_argument("ids", type=int, nargs="+")
    x = p.parse_args()
    if x.quoi == "etat":
        print(json.dumps(appel(""), ensure_ascii=False, indent=2))
        return 0
    if x.quoi == "attendre":
        return attendre(x.ids)
    r = appel("/images", {"phrase": x.phrase, "format": x.format, "modele": x.modele, "nombre": x.nombre})
    print(f"Demandes {' '.join(map(str, r['ids']))}, {r['modele']}, {r['taille'][0]} x {r['taille'][1]}", flush=True)
    return attendre(r["ids"])


if __name__ == "__main__":
    sys.exit(principal())
