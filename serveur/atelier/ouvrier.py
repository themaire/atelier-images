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
from urllib.parse import urlparse

from PIL import Image

from . import traduction
from .base import IMAGES, ajouter, carte, modifier, ouvrir, preparer, reglages, sans_traces, vignette
from .machine import Eteint, Injoignable, Machine, Refus
from .recettes import CONTRE_SDXL, RECETTES

AVANCE = 2            # travaux déposés d'avance : la carte n'attend pas entre deux images
REPOS = 180           # secondes de file vide avant de rendre une carte prise par l'Atelier
REPOS_DEMANDE = 45    # idem quand l'utilisateur a demandé à la rendre : un autre script peut enchaîner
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
        self.eteint = False         # ComfyUI n'y tourne pas (et non : machine injoignable)
        self.prochain_reveil = 0
        self.prochaine_remise = 0

    def run(self):
        self.noter(action="", erreur_action="")       # messages d'un lancement précédent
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
        if self.eteint and self.a_reveiller(m):
            self.prochain_reveil = time.time() + 600      # un démarrage raté n'est pas retenté en boucle
            self.obeir({**dict(m), "ordre": "demarrer"})
            self.regarder()
        if self.eteint and m["type"] == "ssh" and time.time() >= self.prochaine_remise:
            self.ramener_modeles(m)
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
        self.prochain_etat = time.time() + 6
        self.eteint = False
        try:
            revenue = {} if self.en_ligne else {"erreur_action": ""}      # la carte répond : l'échec affiché est périmé
            self.noter(**self.c.etat(), **self.occupation(), message="", **revenue)
            self.en_ligne = True
        except Eteint as e:
            self.en_ligne = False
            self.eteint = True
            self.noter(en_ligne=False, message=str(e))
            with ouvrir() as b:         # déjà arrêté : plus rien à rendre
                modifier(b, "machines", self.id, {"prise": 0, "a_rendre": 0})
        except (Injoignable, Refus) as e:
            self.en_ligne = False
            self.noter(en_ligne=False, message=str(e))

    def occupation(self):
        """Sépare nos calculs de ceux des autres programmes, qui partagent la même file."""
        en_cours, en_attente = self.c.file()
        tous = en_cours + en_attente
        with ouvrir() as b:
            q = f"SELECT prompt_id FROM travaux WHERE prompt_id IN ({','.join('?' * len(tous))})"
            nous = {t["prompt_id"] for t in b.execute(q, tous)}
        premier = next((k for k, p in enumerate(tous) if p in nous), len(tous))
        return {"nous": len(nous), "autres": len(tous) - len(nous), "autres_devant": premier,
                "en_cours": None if not en_cours else "nous" if en_cours[0] in nous else "autre"}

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
            elif ordre == "garder":
                self.marquer(a_rendre=0)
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

    def a_reveiller(self, m):
        """Seule la carte de ce PC se rallume seule. Celle du serveur sert à Gemma : l'utilisateur décide."""
        ici = m["type"] == "direct" and urlparse(m["url"] or "").hostname in ("127.0.0.1", "localhost")
        if not ici or not os.environ.get("ATELIER_LANCEUR_LOCAL") or os.name != "nt" or time.time() < self.prochain_reveil:
            return False
        recettes = json.loads(m["etat"]).get("recettes")
        with ouvrir() as b:
            nuit = est_la_nuit(reglages(b))
            q = "SELECT recette, nuit FROM travaux WHERE statut='attente' AND coalesce(machine_id,?)=?"
            return any((nuit or not t["nuit"]) and (recettes is None or t["recette"] in recettes) for t in b.execute(q, (carte(b), self.id)))

    def marquer(self, **k):
        with ouvrir() as b:
            modifier(b, "machines", self.id, k)

    def demarrer(self, m):
        self.marquer(a_rendre=0)
        if self.vivante():
            return
        if m["type"] == "ssh":
            if not m["cmd_demarrer"]:
                raise Refus("Aucune commande de démarrage n'est réglée pour cette machine")
            self.retenir(m)
            self.c.commande(m["cmd_demarrer"])
            self.marquer(prise=1)       # lancée par nous, même si elle tarde à répondre
        else:
            # Le lanceur local vient de l'environnement, pas du navigateur.
            lanceur = os.environ.get("ATELIER_LANCEUR_LOCAL")
            if not lanceur or os.name != "nt":
                raise Refus("ComfyUI est à lancer à la main sur cette machine")
            self.local = subprocess.Popen(["cmd", "/c", lanceur], creationflags=subprocess.CREATE_NEW_CONSOLE)
            self.noter(pid=self.local.pid)
        fin = time.time() + 180
        while time.time() < fin:
            if self.vivante():
                self.marquer(prise=1)
                return
            time.sleep(2)
        raise Injoignable("ComfyUI a été lancé mais ne répond pas encore")

    def arreter(self, m):
        if self.vivante():
            if any(self.c.file()):      # quelqu'un calcule, nous ou un autre : on attend la fin
                self.marquer(a_rendre=1)
                return
        if m["type"] == "ssh":
            if not m["cmd_arreter"]:
                raise Refus("Aucune commande d'arrêt n'est réglée pour cette machine")
            try:
                with ouvrir() as b:
                    r = reglages(b)
                traduction.liberer(r)
            except traduction.Indisponible:
                pass                # la carte doit être rendue même si Ollama ne répond pas
            self.c.commande(m["cmd_arreter"])
            self.noter(remettre_avant=time.time() + 900)
            self.prochaine_remise = 0
        elif pid := self.pid_local(m):
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            self.marquer(prise=0, a_rendre=0)
            raise Refus("ComfyUI n'a pas été lancé par l'Atelier : ferme sa fenêtre à la main")
        self.marquer(prise=0, a_rendre=0)

    # Prendre la carte décharge les modèles d'Ollama. Si un autre programme en demande un entre-temps, il va sur le
    # processeur et y reste. On retient donc qui était sur la carte, pour l'y remettre une fois la carte rendue.
    def retenir(self, m):
        try:
            sur_carte = {x["name"]: round(x["size_vram"] / x["size"], 2) for x in self.c.ollama("/api/ps").get("models") or [] if x.get("size_vram")}
        except Injoignable:
            sur_carte = {}          # pas d'Ollama sur cette machine
        avant = json.loads(m["etat"])
        self.noter(sur_carte={**(avant.get("sur_carte") or {} if avant.get("remettre_avant") else {}), **sur_carte}, remettre_avant=None)

    def ramener_modeles(self, m):
        """Un pas à la fois : Ollama laisse finir la réponse en cours avant de décharger, on repasse donc plus tard."""
        e = json.loads(m["etat"])
        voulus, avant = e.get("sur_carte") or {}, e.get("remettre_avant")
        if not avant:
            return
        self.prochaine_remise = time.time() + 15
        try:
            la = {x["name"]: x.get("size_vram", 0) / x["size"] for x in self.c.ollama("/api/ps").get("models") or []} if voulus else {}
            restants = {n: part for n, part in voulus.items() if la.get(n, 0) < part - 0.1}
            if restants and time.time() < avant:
                for n in restants:
                    if n in la:
                        self.c.ollama("/api/generate", {"model": n, "keep_alive": 0}, 30)
                    else:
                        self.c.ollama("/api/generate", {"model": n}, 180)
                return
        except Injoignable:
            if time.time() < avant:
                return
            restants = voulus
        self.noter(sur_carte=None, remettre_avant=None, **({"erreur_action": "Pas revenu sur la carte : " + ", ".join(restants)} if restants else {}))

    def pid_local(self, m):
        """Le ComfyUI lancé par nous, même avant un redémarrage de l'Atelier. Un numéro peut être réutilisé : on vérifie la commande."""
        if self.local and self.local.poll() is None:
            return self.local.pid
        pid, lanceur = json.loads(m["etat"]).get("pid"), os.environ.get("ATELIER_LANCEUR_LOCAL")
        if not pid or not lanceur or os.name != "nt":
            return None
        q = f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"
        r = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True, text=True, errors="replace")
        return pid if lanceur.lower() in r.stdout.lower() else None

    def rendre_si_vide(self, m):
        """Rend une carte prise par l'Atelier, ou que l'utilisateur veut rendre, une fois que personne ne s'en sert."""
        if not (m["a_rendre"] or m["prise"] and m["rendre_auto"]):
            self.vide_depuis = None
            return
        with ouvrir() as b:
            r = reglages(b)
            q = "SELECT count(*) FROM travaux WHERE statut IN ('attente','envoye','calcul') AND coalesce(prise_par,machine_id,?)=?"
            reste = b.execute(q + ("" if est_la_nuit(r) else " AND nuit=0"), (carte(b), self.id)).fetchone()[0]
        if reste or any(self.c.file()):
            self.vide_depuis = None
        elif self.vide_depuis is None:
            self.vide_depuis = time.time()
        elif time.time() - self.vide_depuis > (REPOS_DEMANDE if m["a_rendre"] else REPOS):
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

    def reserver(self):
        with ouvrir() as b:
            b.execute("BEGIN IMMEDIATE")
            if len(self.miens(b, "envoye", "calcul")) >= AVANCE:
                return None
            etat = json.loads(b.execute("SELECT etat FROM machines WHERE id=?", (self.id,)).fetchone()["etat"])
            nuit = est_la_nuit(reglages(b))
            # Sans machine imposée, un travail va à la carte choisie.
            q = "SELECT * FROM travaux WHERE statut='attente' AND coalesce(machine_id,?)=? ORDER BY priorite DESC, id"
            for t in b.execute(q, (carte(b), self.id)).fetchall():
                if t["nuit"] and not nuit or t["recette"] not in etat.get("recettes", []):
                    continue
                b.execute("UPDATE travaux SET statut='envoye', prise_par=?, prompt_id=NULL, tentatives=tentatives+1 WHERE id=?", (self.id, t["id"]))
                return t
        return None

    def exemples(self, t):
        """Envoie les images d'exemple du travail à ComfyUI, sans leurs données cachées (lieu, appareil)."""
        noms = []
        for i in json.loads(t["exemples"]):
            with ouvrir() as b:
                x = b.execute("SELECT fichier FROM images WHERE id=?", (i,)).fetchone()
            try:
                if not x:
                    raise FileNotFoundError
                contenu = sans_traces(IMAGES / x["fichier"], 2048, "PNG")
            except OSError as e:
                raise Refus("Une image d'exemple a été supprimée") from e
            noms.append(self.c.televerser(contenu))
        return noms

    def envoyer(self):
        while t := self.reserver():
            try:
                p = self.c.deposer(RECETTES[t["recette"]]["graphe"]({**dict(t), "fichiers": self.exemples(t)}))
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
                except (Refus, OSError, KeyError, StopIteration) as e:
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
        sorties = [i for s in h["outputs"].values() for i in s.get("images", [])]
        clip = next((i for i in sorties if i["filename"].endswith(".mp4")), None)
        if t["duree"] and not clip:
            raise Refus("ComfyUI n'a pas rendu de vidéo")
        contenu = self.c.telecharger(next(i for i in sorties if i is not clip))
        im = Image.open(io.BytesIO(contenu))        # pour un clip, sa première image
        im.load()
        if clip:
            contenu = self.c.telecharger(clip)
            if contenu[4:8] != b"ftyp":
                raise Refus("la vidéo reçue est illisible")
        suffixe = ".mp4" if clip else ".png"
        dossier = datetime.now().strftime("%Y/%m")
        (IMAGES / dossier).mkdir(parents=True, exist_ok=True)
        nom = f"{dossier}/{uuid.uuid4().hex}"
        provisoire = IMAGES / f"{nom}.recu"
        provisoire.write_bytes(contenu)
        vignette(im, IMAGES / f"{nom}.webp")
        provisoire.replace(IMAGES / f"{nom}{suffixe}")
        temps = {k: x.get("timestamp") for k, x in h["status"].get("messages", [])}
        duree = None
        if temps.get("execution_success") and temps.get("execution_start"):
            duree = round((temps["execution_success"] - temps["execution_start"]) / 1000, 1)
        with ouvrir() as b:
            m = b.execute("SELECT nom FROM machines WHERE id=?", (self.id,)).fetchone()
            # La recette gardée est celle réellement calculée, valeur par défaut comprise.
            contre = (t["contre"] or CONTRE_SDXL) if t["recette"] == "sdxl" else ""
            i = ajouter(b, "images", {
                "fichier": f"{nom}{suffixe}", "vignette": f"{nom}.webp", "largeur": im.width, "hauteur": im.height,
                **{k: t[k] for k in ("phrase", "champs", "recette", "graine", "parent_id", "lien", "projet_id", "exemples", "auteur", "duree")}, "contre": contre,
                "reglages": json.dumps(RECETTES[t["recette"]]["reglages"]), "machine": m["nom"] if m else None,
                "machine_id": self.id, "calcul_s": duree, "etiquettes": "hermes" if t["auteur"] == "agent" else ""})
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
