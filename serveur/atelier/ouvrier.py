"""L'ouvrier : un fil par machine. Il envoie les travaux, suit leur calcul et range les images."""
import io
import json
import os
import subprocess
import threading
import time
import traceback
import uuid
from datetime import datetime

from PIL import Image

from .base import IMAGES, ajouter, modifier, ouvrir, preparer, reglages, vignette
from .machine import Injoignable, Machine, Refus
from .recettes import CONTRE_SDXL, RECETTES

AVANCE = 2            # travaux déposés d'avance : la carte n'attend pas entre deux images
REPOS = 180           # secondes de file vide avant de rendre la carte
MAINTENANT = "datetime('now')"


def est_la_nuit(r, heure=None):
    h = heure or datetime.now().strftime("%H:%M")
    d, f = r["nuit_debut"], r["nuit_fin"]
    return d <= h < f if d <= f else h >= d or h < f


class Fil(threading.Thread):
    def __init__(self, machine_id):
        super().__init__(daemon=True, name=f"machine-{machine_id}")
        self.id = machine_id
        self.c = Machine()
        self.local = None          # ComfyUI lancé par nous sur ce PC
        self.vide_depuis = None
        self.prochain_etat = 0
        self.en_ligne = False

    def run(self):
        while True:
            try:
                if not self.tour():
                    self.c.fermer()
                    return
            except Exception:       # un incident ne doit pas arrêter la file
                traceback.print_exc()
            time.sleep(2 if self.en_ligne else 5)

    def tour(self):
        with ouvrir() as b:
            m = b.execute("SELECT * FROM machines WHERE id=?", (self.id,)).fetchone()
        if not m:
            return False
        self.c.configurer(m)
        if m["ordre"]:
            self.obeir(m)
        if not m["active"]:
            if self.en_ligne:
                self.noter(en_ligne=False, message="Machine désactivée")
            self.en_ligne = False
            self.c.fermer()
            return True
        if time.time() >= self.prochain_etat:
            self.regarder()
        if self.en_ligne:
            try:
                self.annuler()
                self.recolter()
                self.envoyer()
                self.rendre_si_vide(m)
            except Injoignable as e:
                self.en_ligne = False
                self.noter(en_ligne=False, message=str(e))
        return True

    def noter(self, **k):
        with ouvrir() as b:
            m = b.execute("SELECT etat FROM machines WHERE id=?", (self.id,)).fetchone()
            if m:
                e = {**json.loads(m["etat"]), **k, "vu_le": datetime.now().astimezone().isoformat(timespec="seconds")}
                modifier(b, "machines", self.id, {"etat": json.dumps(e, ensure_ascii=False)})

    def regarder(self):
        self.prochain_etat = time.time() + 12
        try:
            self.noter(**self.c.etat(), message="")
            self.en_ligne = True
        except (Injoignable, Refus) as e:
            self.en_ligne = False
            self.noter(en_ligne=False, message=str(e))

    # -------------------------------------------------- prendre et rendre la carte
    def obeir(self, m):
        ordre = m["ordre"]
        self.noter(action=ordre, erreur_action="")
        erreur = ""
        try:
            if ordre == "demarrer":
                self.demarrer(m)
            elif ordre == "arreter":
                self.arreter(m)
        except (Injoignable, Refus, OSError) as e:
            erreur = str(e)
        with ouvrir() as b:
            modifier(b, "machines", self.id, {"ordre": None})
        self.prochain_etat = 0
        self.vide_depuis = None
        self.noter(action="", erreur_action=erreur)

    def vivante(self):
        try:
            self.c.appel("GET", "/system_stats", timeout=5)
            return True
        except (Injoignable, Refus):
            return False

    def demarrer(self, m):
        if self.vivante():
            return
        if m["type"] == "ssh":
            if not m["cmd_demarrer"]:
                raise Refus("Aucune commande de démarrage n'est réglée pour cette machine")
            self.c.commande(m["cmd_demarrer"])
        else:
            # Le lanceur local vient de l'environnement, pas du navigateur.
            lanceur = os.environ.get("ATELIER_LANCEUR_LOCAL")
            if not lanceur or os.name != "nt":
                raise Refus("ComfyUI est à lancer à la main sur cette machine")
            self.local = subprocess.Popen(["cmd", "/c", lanceur], creationflags=subprocess.CREATE_NEW_CONSOLE)
        fin = time.time() + 180
        while time.time() < fin:
            if self.vivante():
                with ouvrir() as b:
                    modifier(b, "machines", self.id, {"prise": 1})
                return
            time.sleep(2)
        raise Injoignable("ComfyUI a été lancé mais ne répond pas encore")

    def arreter(self, m):
        if self.vivante():
            en_cours, en_attente = self.c.file()
            if en_cours or en_attente:
                raise Refus(f"{len(en_cours) + len(en_attente)} calculs encore en file sur cette machine : rien n'a été arrêté")
        if m["type"] == "ssh":
            if not m["cmd_arreter"]:
                raise Refus("Aucune commande d'arrêt n'est réglée pour cette machine")
            self.c.commande(m["cmd_arreter"])
        elif self.local and self.local.poll() is None:
            subprocess.run(["taskkill", "/PID", str(self.local.pid), "/T", "/F"], capture_output=True)
        else:
            raise Refus("ComfyUI n'a pas été lancé par l'Atelier : ferme sa fenêtre à la main")
        with ouvrir() as b:
            modifier(b, "machines", self.id, {"prise": 0})

    def rendre_si_vide(self, m):
        """Rend seulement une carte prise par l'Atelier, et seulement si personne ne s'en sert."""
        if not (m["prise"] and m["rendre_auto"]):
            self.vide_depuis = None
            return
        with ouvrir() as b:
            r = reglages(b)
            q = "SELECT count(*) FROM travaux WHERE statut IN ('attente','envoye','calcul') AND coalesce(machine_id,?)=?"
            reste = b.execute(q + ("" if est_la_nuit(r) else " AND nuit=0"), (self.id, self.id)).fetchone()[0]
        if reste or any(self.c.file()):
            self.vide_depuis = None
        elif self.vide_depuis is None:
            self.vide_depuis = time.time()
        elif time.time() - self.vide_depuis > REPOS:
            with ouvrir() as b:
                b.execute("UPDATE machines SET ordre='arreter' WHERE id=? AND ordre IS NULL", (self.id,))

    # -------------------------------------------------- travaux
    def miens(self, b, *statuts):
        q = f"SELECT * FROM travaux WHERE prise_par=? AND statut IN ({','.join('?' * len(statuts))}) ORDER BY id"
        return b.execute(q, (self.id, *statuts)).fetchall()

    def annuler(self):
        with ouvrir() as b:
            demandes = [t for t in self.miens(b, "envoye", "calcul") if t["annuler"]]
        for t in demandes:
            if t["prompt_id"]:
                self.c.retirer(t["prompt_id"])
            self.clore(t, "annule")

    def clore(self, t, statut, erreur=None):
        with ouvrir() as b:
            b.execute(f"UPDATE travaux SET statut=?, erreur=?, fini_le={MAINTENANT} WHERE id=?", (statut, erreur, t["id"]))

    def meilleure(self, b, recette):
        """En choix automatique, la machine en ligne qui a la plus grosse carte prend le travail."""
        candidates = []
        for m in b.execute("SELECT id, etat FROM machines WHERE active=1"):
            e = json.loads(m["etat"])
            if e.get("en_ligne") and recette in e.get("recettes", []):
                candidates.append((e.get("memoire", 0), -m["id"]))
        return bool(candidates) and -max(candidates)[1] == self.id

    def reserver(self):
        with ouvrir() as b:
            b.execute("BEGIN IMMEDIATE")
            if len(self.miens(b, "envoye", "calcul")) >= AVANCE:
                return None
            etat = json.loads(b.execute("SELECT etat FROM machines WHERE id=?", (self.id,)).fetchone()["etat"])
            nuit = est_la_nuit(reglages(b))
            q = "SELECT * FROM travaux WHERE statut='attente' AND (machine_id IS NULL OR machine_id=?) ORDER BY priorite DESC, id"
            for t in b.execute(q, (self.id,)).fetchall():
                if t["nuit"] and not nuit or t["recette"] not in etat.get("recettes", []):
                    continue
                if t["machine_id"] is None and not self.meilleure(b, t["recette"]):
                    continue
                b.execute("UPDATE travaux SET statut='envoye', prise_par=?, prompt_id=NULL, tentatives=tentatives+1 WHERE id=?", (self.id, t["id"]))
                return t
        return None

    def envoyer(self):
        while t := self.reserver():
            try:
                p = self.c.deposer(RECETTES[t["recette"]]["graphe"](t))
            except Refus as e:
                self.clore(t, "rate", str(e))
                continue
            except Injoignable:
                self.remettre(t)
                raise
            with ouvrir() as b:
                modifier(b, "travaux", t["id"], {"prompt_id": p})

    def remettre(self, t):
        with ouvrir() as b:
            b.execute("UPDATE travaux SET statut='attente', prise_par=NULL, prompt_id=NULL, debut_le=NULL WHERE id=?", (t["id"],))

    def recolter(self):
        with ouvrir() as b:
            travaux = self.miens(b, "envoye", "calcul")
        if not travaux:
            return
        # La file d'abord, l'historique ensuite : un travail qui se termine entre les deux n'est pas cru perdu.
        en_cours, en_attente = self.c.file()
        for t in travaux:
            p = t["prompt_id"]
            if p in en_attente:
                continue
            if p in en_cours:
                if t["statut"] == "envoye":
                    with ouvrir() as b:
                        b.execute(f"UPDATE travaux SET statut='calcul', debut_le={MAINTENANT} WHERE id=?", (t["id"],))
                continue
            h = self.c.resultat(p) if p else None
            if not h:
                if t["tentatives"] < 3:
                    self.remettre(t)
                else:
                    self.clore(t, "rate", "Travail perdu trois fois : ComfyUI a sans doute redémarré")
            elif h["status"]["status_str"] != "success":
                self.clore(t, "rate", self.raison(h))
            else:
                try:
                    self.ranger(t, h)
                except (Refus, OSError, KeyError, IndexError) as e:
                    self.clore(t, "rate", f"Image calculée mais impossible à ranger : {e}")

    @staticmethod
    def raison(h):
        for nom, x in reversed(h["status"].get("messages", [])):
            if nom == "execution_error":
                return x.get("exception_message", "Erreur de calcul").strip()[:600]
            if nom == "execution_interrupted":
                return "Calcul interrompu depuis ComfyUI"
        return "Erreur de calcul"

    def ranger(self, t, h):
        image = [i for s in h["outputs"].values() for i in s.get("images", [])][0]
        contenu = self.c.telecharger(image)
        im = Image.open(io.BytesIO(contenu))
        im.load()
        dossier = datetime.now().strftime("%Y/%m")
        (IMAGES / dossier).mkdir(parents=True, exist_ok=True)
        nom = f"{dossier}/{uuid.uuid4().hex}"
        provisoire = IMAGES / f"{nom}.recu"
        provisoire.write_bytes(contenu)
        vignette(im, IMAGES / f"{nom}.webp")
        provisoire.replace(IMAGES / f"{nom}.png")
        temps = {k: x.get("timestamp") for k, x in h["status"].get("messages", [])}
        duree = None
        if temps.get("execution_success") and temps.get("execution_start"):
            duree = round((temps["execution_success"] - temps["execution_start"]) / 1000, 1)
        with ouvrir() as b:
            m = b.execute("SELECT nom FROM machines WHERE id=?", (self.id,)).fetchone()
            # La recette gardée est celle réellement calculée, valeur par défaut comprise.
            contre = (t["contre"] or CONTRE_SDXL) if t["recette"] == "sdxl" else ""
            i = ajouter(b, "images", {
                "fichier": f"{nom}.png", "vignette": f"{nom}.webp", "largeur": im.width, "hauteur": im.height,
                **{k: t[k] for k in ("phrase", "champs", "recette", "graine", "parent_id", "lien", "projet_id")}, "contre": contre,
                "reglages": json.dumps(RECETTES[t["recette"]]["reglages"]), "machine": m["nom"] if m else None,
                "machine_id": self.id, "calcul_s": duree})
            b.execute(f"UPDATE travaux SET statut='fini', image_id=?, erreur=NULL, fini_le={MAINTENANT} WHERE id=?", (i, t["id"]))


def principal():
    preparer()
    fils = {}
    while True:
        with ouvrir() as b:
            # Machine supprimée : ses travaux repartent dans la file commune.
            b.execute("""UPDATE travaux SET statut='attente', prise_par=NULL, prompt_id=NULL WHERE statut IN ('envoye','calcul')
                         AND prise_par NOT IN (SELECT id FROM machines)""")
            ids = [m["id"] for m in b.execute("SELECT id FROM machines")]
        for i in ids:
            if i not in fils or not fils[i].is_alive():
                fils[i] = Fil(i)
                fils[i].start()
        time.sleep(3)


if __name__ == "__main__":
    principal()
