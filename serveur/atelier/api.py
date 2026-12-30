"""API de l'Atelier. Elle lit et écrit la base ; l'ouvrier parle aux machines."""
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import statistics
import tempfile
import time
import uuid
import warnings
import zipfile
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, StringConstraints, field_validator
from starlette.background import BackgroundTask

from . import traduction
from .base import IMAGES, REGLAGES, ajouter, carte, modifier, ouvrir, preparer, reglages, sans_traces, vignette
from .machine import NOM_SSH
from .recettes import RECETTES, taille_clip

MOT_DE_PASSE = os.environ.get("ATELIER_MOT_DE_PASSE", "")
SANS_MOT_DE_PASSE = os.environ.get("ATELIER_SANS_MOT_DE_PASSE") == "1"
DUREE_SESSION = 30 * 86400


@asynccontextmanager
async def vie(_):
    if not MOT_DE_PASSE and not SANS_MOT_DE_PASSE:
        raise RuntimeError("ATELIER_MOT_DE_PASSE est vide : l'Atelier refuse de démarrer sans mot de passe.")
    preparer()
    yield


app = FastAPI(title="L'Atelier", lifespan=vie, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def meme_site(req: Request, suite):
    if req.method not in ("GET", "HEAD") and req.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        return JSONResponse({"detail": "Demande venue d'un autre site"}, 403)
    return await suite(req)


# ---------------------------------------------------------------- session
def signer(expire):
    with ouvrir() as b:
        cle = reglages(b)["_secret"] + MOT_DE_PASSE      # changer le mot de passe ferme les sessions
    return f"{expire}.{hmac.new(cle.encode(), str(expire).encode(), hashlib.sha256).hexdigest()}"


def connecte(req: Request):
    if SANS_MOT_DE_PASSE and not MOT_DE_PASSE:
        return True
    expire = req.cookies.get("atelier", "").split(".")[0]
    return expire.isdigit() and int(expire) > time.time() and hmac.compare_digest(signer(int(expire)), req.cookies["atelier"])


def exiger(req: Request):
    if not connecte(req):
        raise HTTPException(401, "Connexion nécessaire")


echecs: list[float] = []


class Connexion(BaseModel):
    mot_de_passe: str = Field(max_length=500)


@app.post("/api/connexion")
def connexion(x: Connexion, req: Request, rep: Response):
    echecs[:] = [t for t in echecs if t > time.time() - 60]
    if len(echecs) >= 8:
        raise HTTPException(429, "Trop d'essais. Attends une minute.")
    if not MOT_DE_PASSE or not hmac.compare_digest(x.mot_de_passe.encode(), MOT_DE_PASSE.encode()):
        echecs.append(time.time())
        raise HTTPException(403, "Mot de passe incorrect")
    https = req.headers.get("x-forwarded-proto", req.url.scheme) == "https"
    rep.set_cookie("atelier", signer(int(time.time()) + DUREE_SESSION), max_age=DUREE_SESSION, httponly=True, samesite="strict", secure=https)
    return {"connecte": True}


@app.get("/api/session")
def session(req: Request):
    return {"connecte": connecte(req)}


@app.post("/api/deconnexion")
def deconnexion(rep: Response):
    rep.delete_cookie("atelier")
    return {"connecte": False}


@app.get("/api/sante")
def sante():
    with ouvrir() as b:
        b.execute("SELECT 1")
    return {"ok": True}


# ---------------------------------------------------------------- outils
Garde = [Depends(exiger)]
Court = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def ligne(r):
    d = dict(r)
    for k in ("champs", "etat", "reglages", "exemples"):
        if k in d:
            d[k] = json.loads(d[k])
    if "fichier" in d:
        d["src"] = adresse(d["id"], d["fichier"])
    return d


def adresse(i, fichier):
    """Le nom du fichier dans l'adresse : un numéro réutilisé ne ressort pas une vieille image du cache du navigateur."""
    return {q: f"/api/images/{i}/{q}?v={os.path.basename(fichier)[:12]}" for q in ("fichier", "vignette")}


def trouver(b, table, id_):
    r = b.execute(f"SELECT * FROM {table} WHERE id=?", (id_,)).fetchone()
    if not r:
        raise HTTPException(404, "Introuvable")
    return r


def verifier_liens(b, projet_id=None, machine_id=None):
    if projet_id is not None:
        trouver(b, "projets", projet_id)
    if machine_id is not None:
        trouver(b, "machines", machine_id)


# ---------------------------------------------------------------- réglages et machines
@app.get("/api/recettes", dependencies=Garde)
def lire_recettes():
    return [{"cle": k, **{c: v for c, v in r.items() if c != "graphe"}} for k, r in RECETTES.items()]


@app.get("/api/reglages", dependencies=Garde)
def lire_reglages():
    with ouvrir() as b:
        return {k: v for k, v in reglages(b).items() if k in REGLAGES}


Heure = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class Reglages(BaseModel):
    nuit_debut: Heure
    nuit_fin: Heure
    recette: Literal["zimage", "sdxl", "qwen21"]
    format: Literal["vertical", "carre", "paysage"]


@app.put("/api/reglages", dependencies=Garde)
def ecrire_reglages(x: Reglages):
    with ouvrir() as b:
        for k, v in x.model_dump().items():
            b.execute("UPDATE reglages SET valeur=? WHERE cle=?", (v, k))
    return x


@app.get("/api/traduction", dependencies=Garde)
def lire_traduction():
    """Dit quelles clés existent, sans jamais les montrer."""
    with ouvrir() as b:
        r = reglages(b)
    service = r.get("_traducteur", "claude")
    return {"service": service, "pret": bool(traduction.acces(service, r)), "cles": {s: bool(v) for s, v in traduction.cles(r).items()},
            "ollama": traduction.ollama(r), "noms": traduction.NOMS}


AdresseOllama = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300, pattern=r"^https?://[^\s/@?#]+/?$")]


class OllamaReglages(BaseModel):
    url: AdresseOllama
    modele: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    sans_carte: bool = True


class TraductionReglages(BaseModel):
    service: Literal["claude", "google", "ollama"]
    cles: dict[Literal["claude", "google"], Annotated[str, StringConstraints(strip_whitespace=True, max_length=500, pattern=r"^[\x21-\x7e]*$")]] = {}
    ollama: OllamaReglages | None = None


@app.put("/api/traduction", dependencies=Garde)
def ecrire_traduction(x: TraductionReglages):
    """Une clé absente reste inchangée, une clé vide est effacée."""
    v = {"_traducteur": x.service, **{f"_cle_{s}": c for s, c in x.cles.items()}}
    if x.ollama:
        v |= {"_ollama_url": x.ollama.url.rstrip("/"), "_ollama_modele": x.ollama.modele, "_ollama_sans_carte": str(int(x.ollama.sans_carte))}
    with ouvrir() as b:
        for k, valeur in v.items():
            b.execute("INSERT INTO reglages VALUES (?,?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (k, valeur))
    return lire_traduction()


class ServeurOllama(BaseModel):
    url: AdresseOllama


@app.post("/api/traduction/modeles", dependencies=Garde)
def modeles_ollama(x: ServeurOllama):
    try:
        return traduction.modeles_ollama(x.url)
    except traduction.Indisponible as e:
        raise HTTPException(502, str(e)) from e


class MachineEntree(BaseModel):
    nom: Court
    type: Literal["direct", "ssh"]
    url: str | None = Field(None, max_length=300)
    ssh_hote: str | None = Field(None, max_length=200)
    ssh_utilisateur: str | None = Field(None, max_length=100)
    ssh_port: int | None = Field(None, ge=1, le=65535)
    port_distant: int = Field(8188, ge=1, le=65535)
    cmd_demarrer: str | None = Field(None, max_length=300)
    cmd_arreter: str | None = Field(None, max_length=300)
    active: bool = True
    rendre_auto: bool = True

    @field_validator("url", "ssh_hote", "ssh_utilisateur", "cmd_demarrer", "cmd_arreter")
    @classmethod
    def nettoyer(cls, v):
        v = (v or "").strip()
        if "\n" in v or "\r" in v:
            raise ValueError("une seule ligne")
        return v or None

    def controler(self):
        if self.type == "direct" and not re.match(r"^https?://[^\s/]+", self.url or ""):
            raise HTTPException(422, "Indique une adresse, par exemple http://127.0.0.1:8188")
        if self.type == "ssh" and not NOM_SSH.match(self.ssh_hote or ""):
            raise HTTPException(422, "Indique un hôte SSH valide")
        if self.ssh_utilisateur and not NOM_SSH.match(self.ssh_utilisateur):
            raise HTTPException(422, "Nom d'utilisateur SSH non valide")


@app.get("/api/machines", dependencies=Garde)
def lire_machines():
    with ouvrir() as b:
        choisie = carte(b)
        return [{**ligne(m), "choisie": m["id"] == choisie} for m in b.execute("SELECT * FROM machines ORDER BY id")]


@app.post("/api/machines/{i}/choisir", dependencies=Garde)
def choisir_machine(i: int):
    """Les travaux en attente suivent la carte choisie ; ceux déjà envoyés finissent où ils sont."""
    with ouvrir() as b:
        if not trouver(b, "machines", i)["active"]:
            raise HTTPException(409, "Cette machine est désactivée")
        b.execute("INSERT INTO reglages VALUES ('_carte',?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur", (str(i),))
    return {"ok": True}


@app.post("/api/machines", dependencies=Garde)
def creer_machine(x: MachineEntree):
    x.controler()
    with ouvrir() as b:
        return ligne(trouver(b, "machines", ajouter(b, "machines", x.model_dump())))


@app.put("/api/machines/{i}", dependencies=Garde)
def changer_machine(i: int, x: MachineEntree):
    x.controler()
    with ouvrir() as b:
        trouver(b, "machines", i)
        modifier(b, "machines", i, x.model_dump())
        return ligne(trouver(b, "machines", i))


@app.delete("/api/machines/{i}", dependencies=Garde)
def oter_machine(i: int):
    with ouvrir() as b:
        trouver(b, "machines", i)
        if b.execute("SELECT 1 FROM travaux WHERE prise_par=? AND statut IN ('envoye','calcul')", (i,)).fetchone():
            raise HTTPException(409, "Un calcul est en cours sur cette machine")
        b.execute("UPDATE travaux SET machine_id=NULL WHERE machine_id=? AND statut='attente'", (i,))
        b.execute("DELETE FROM machines WHERE id=?", (i,))
    return {"ok": True}


class Ordre(BaseModel):
    action: Literal["demarrer", "arreter", "garder", "tester"]


@app.post("/api/machines/{i}/ordre", dependencies=Garde)
def ordonner(i: int, x: Ordre):
    with ouvrir() as b:
        if trouver(b, "machines", i)["ordre"]:
            raise HTTPException(409, "Une action est déjà en cours sur cette machine")
        modifier(b, "machines", i, {"ordre": x.action})
    return {"ok": True}


# ---------------------------------------------------------------- travaux
Champ = Literal["cadre", "sujet", "action", "decor", "lumiere", "style"]


class Demande(BaseModel):
    phrase: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
    champs: dict[Champ, Annotated[str, Field(max_length=2000)]] = {}
    contre: str = Field("", max_length=2000)
    recette: Literal["zimage", "sdxl", "klein", "qwen", "qwen21", "wan"] = "zimage"
    largeur: int = Field(ge=256, le=2048)
    hauteur: int = Field(ge=256, le=2048)
    graine: int | None = Field(None, ge=0, le=2**53 - 1)
    nombre: int = Field(1, ge=1, le=24)
    machine_id: int | None = None
    projet_id: int | None = None
    parent_id: int | None = None
    exemples: list[int] = Field([], max_length=3)       # images à suivre, dans l'ordre : la première est « image 1 »
    nuit: bool = False
    duree: Literal[0, 3, 5] = 0                         # secondes, pour un clip


class ATraduire(BaseModel):
    phrase: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
    champs: dict[Champ, Annotated[str, Field(max_length=2000)]] = {}
    recette: Literal["zimage", "sdxl", "klein", "qwen", "qwen21", "wan"] = "zimage"
    action: Literal["anglais", "francais", "enrichir"] = "anglais"      # enrichir : traduire en anglais et compléter ce qui est resté ouvert


@app.post("/api/traduire", dependencies=Garde)
def traduire(x: ATraduire):
    with ouvrir() as b:
        r = reglages(b)
    service = r.get("_traducteur", "claude")
    acces = traduction.acces(service, r)
    if not acces:
        raise HTTPException(409, "Choisis un traducteur dans Réglages pour traduire." if service == "ollama" else f"Ajoute ta clé {traduction.NOMS[service]} dans Réglages pour traduire.")
    try:
        return traduction.traduire(service, acces, x.phrase, x.champs, x.recette, x.action)
    except traduction.Indisponible as e:
        raise HTTPException(424, str(e)) from e


class ADecrire(BaseModel):
    recette: Literal["zimage", "sdxl"] = "zimage"


@app.post("/api/images/{i}/decrire", dependencies=Garde)
def decrire(i: int, x: ADecrire):
    with ouvrir() as b:
        im = trouver(b, "images", i)
        acces = traduction.acces("ollama", reglages(b))
    if im["duree"]:
        raise HTTPException(409, "Un clip ne se décrit pas. Décris plutôt son image de départ.")
    if not acces:
        raise HTTPException(409, "Donne l'adresse d'Ollama et un modèle dans Réglages pour décrire une image.")
    try:
        contenu = sans_traces(IMAGES / im["fichier"], 1024, "JPEG")
    except OSError as e:
        raise HTTPException(404, "Le fichier manque dans le volume des images") from e
    try:
        return traduction.decrire(acces, contenu, x.recette)
    except traduction.Indisponible as e:
        raise HTTPException(424, str(e)) from e


def recettes_de(b, machine_id):
    """Les modèles vus sur cette carte, ou None si elle n'a encore jamais répondu."""
    m = b.execute("SELECT nom, etat FROM machines WHERE id=?", (machine_id,)).fetchone()
    return (m["nom"], json.loads(m["etat"]).get("recettes")) if m else ("", None)


def deposer(b, x: Demande, lien=None, auteur=""):
    verifier_liens(b, x.projet_id, x.machine_id)
    suivies = RECETTES[x.recette].get("exemples", 0)
    if len(x.exemples) > suivies or suivies and not x.exemples and not RECETTES[x.recette].get("libre"):
        raise HTTPException(409, f"{RECETTES[x.recette]['nom']} demande une à {suivies} images d'exemple" if suivies
                            else f"{RECETTES[x.recette]['nom']} ne sait pas suivre des images d'exemple")
    if bool(x.duree) != bool(RECETTES[x.recette].get("animation")):
        raise HTTPException(409, "Ce modèle rend une image, pas un clip" if x.duree else "Choisis la durée du clip")
    suivie = [b.execute("SELECT duree FROM images WHERE id=?", (e,)).fetchone() for e in x.exemples]
    if None in suivie:
        raise HTTPException(409, "Une image d'exemple a été supprimée. Choisis-en une autre.")
    if any(e["duree"] for e in suivie):
        raise HTTPException(409, "Un clip ne peut pas servir d'exemple. Choisis une image.")
    nom, presentes = recettes_de(b, x.machine_id or carte(b))
    if presentes is not None and x.recette not in presentes:      # sinon le travail attendrait sans fin
        raise HTTPException(409, f"{nom} n'a pas le modèle {RECETTES[x.recette]['nom']}. Choisis une autre carte ou un autre modèle.")
    if x.parent_id is not None:
        parent = trouver(b, "images", x.parent_id)
        lien = lien or ("graine" if x.graine == parent["graine"] else "reprise")
    commun = x.model_dump(exclude={"graine", "nombre"})
    commun.update(champs=json.dumps(x.champs, ensure_ascii=False), exemples=json.dumps(x.exemples), largeur=x.largeur // 16 * 16, hauteur=x.hauteur // 16 * 16, lien=lien, auteur=auteur)
    # Une graine choisie ne sert qu'à la première image ; les suivantes en tirent d'autres.
    graines = [x.graine if k == 0 and x.graine is not None else secrets.randbelow(2**32) for k in range(x.nombre)]
    return [ajouter(b, "travaux", {**commun, "graine": g}) for g in graines]


@app.post("/api/travaux", dependencies=Garde)
def creer_travaux(x: Demande):
    with ouvrir() as b:
        return {"ids": deposer(b, x)}


class Cousines(BaseModel):
    nombre: int = Field(4, ge=1, le=24)


@app.post("/api/images/{i}/cousines", dependencies=Garde)
def cousines(i: int, x: Cousines):
    with ouvrir() as b:
        im = ligne(trouver(b, "images", i))
        if im["origine"] == "import":
            raise HTTPException(409, "Une image importée n'a pas de recette, donc pas de cousines")
        d = Demande(**{k: im[k] for k in ("phrase", "champs", "contre", "recette", "largeur", "hauteur", "projet_id", "exemples", "duree")},
                    parent_id=i, nombre=x.nombre)
        return {"ids": deposer(b, d, "cousine")}


class Animation(BaseModel):
    mouvement: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    duree: Literal[3, 5] = 5
    nombre: int = Field(1, ge=1, le=3)
    nuit: bool = False


@app.post("/api/images/{i}/animer", dependencies=Garde)
def animer(i: int, x: Animation):
    with ouvrir() as b:
        im = trouver(b, "images", i)
        largeur, hauteur = taille_clip(im["largeur"], im["hauteur"])
        d = Demande(phrase=x.mouvement, recette="wan", largeur=largeur, hauteur=hauteur, duree=x.duree, nombre=x.nombre, nuit=x.nuit,
                    exemples=[i], parent_id=i, projet_id=im["projet_id"])
        return {"ids": deposer(b, d, "animation")}


def durees(b):
    """Secondes par million de pixels (et par seconde de clip), mesurées sur les dernières images de chaque couple machine et recette."""
    q = "SELECT machine_id, recette, calcul_s*1e6/(largeur*hauteur*max(duree,1)) v FROM images WHERE calcul_s>0 ORDER BY id DESC LIMIT 200"
    r = {}
    for x in b.execute(q):
        for cle in ((x["machine_id"], x["recette"]), (None, x["recette"])):
            r.setdefault(cle, []).append(x["v"])
    return {k: statistics.median(v[:20]) for k, v in r.items()}


@app.get("/api/file", dependencies=Garde)
def lire_file():
    with ouvrir() as b:
        choisie = carte(b)
        q = """SELECT *, strftime('%s','now')-strftime('%s',debut_le) ecoule FROM travaux
               WHERE statut IN ('attente','envoye','calcul')
               ORDER BY CASE statut WHEN 'calcul' THEN 0 WHEN 'envoye' THEN 1 ELSE 2 END, priorite DESC, id"""
        actifs = [ligne(t) for t in b.execute(q)]
        recents = [ligne(t) for t in b.execute("SELECT * FROM travaux WHERE statut IN ('fini','rate','annule') ORDER BY fini_le DESC, id DESC LIMIT 40")]
        d = durees(b)
    for t in actifs:
        t["carte"] = t["prise_par"] or t["machine_id"] or choisie
        v = d.get((t["carte"], t["recette"])) or d.get((None, t["recette"]))
        t["estimation_s"] = round(v * t["largeur"] * t["hauteur"] * max(t["duree"], 1) / 1e6, 1) if v else None
    return {"actifs": actifs, "recents": recents,
            "durees": {r: round(d[(None, r)], 2) for r in RECETTES if (None, r) in d}}


@app.post("/api/travaux/{i}/{action}", dependencies=Garde)
def agir(i: int, action: Literal["annuler", "devant", "relancer", "adapter"]):
    with ouvrir() as b:
        b.execute("BEGIN IMMEDIATE")
        t = trouver(b, "travaux", i)
        if action == "annuler":
            if t["statut"] == "attente":
                b.execute("UPDATE travaux SET statut='annule', fini_le=datetime('now') WHERE id=?", (i,))
            elif t["statut"] in ("envoye", "calcul"):
                modifier(b, "travaux", i, {"annuler": 1})
        elif action == "devant" and t["statut"] == "attente":
            b.execute("UPDATE travaux SET priorite=(SELECT max(priorite)+1 FROM travaux) WHERE id=?", (i,))
        elif action == "adapter" and t["statut"] == "attente":
            nom, presentes = recettes_de(b, t["machine_id"] or carte(b))
            if t["exemples"] != "[]":
                raise HTTPException(409, "Ce travail suit des images d'exemple : un autre modèle les ignorerait. Change plutôt de carte.")
            presentes = [r for r in presentes or [] if not RECETTES[r].get("exemples") or RECETTES[r].get("libre")]
            if not presentes:
                raise HTTPException(409, f"{nom or 'Cette carte'} n'a aucun modèle connu de l'Atelier")
            if t["recette"] not in presentes:
                avant, r = RECETTES[t["recette"]], RECETTES[presentes[0]]
                f = "carre" if t["largeur"] == t["hauteur"] else "vertical" if t["largeur"] < t["hauteur"] else "paysage"
                petit = t["largeur"] * t["hauteur"] <= avant["essai"][f][0] * avant["essai"][f][1]
                largeur, hauteur = r["essai" if petit else "formats"][f]
                modifier(b, "travaux", i, {"recette": presentes[0], "largeur": largeur, "hauteur": hauteur})
        elif action == "relancer" and t["statut"] in ("rate", "annule"):
            modifier(b, "travaux", i, {"statut": "attente", "prise_par": None, "prompt_id": None, "tentatives": 0,
                                       "annuler": 0, "erreur": None, "debut_le": None, "fini_le": None})
    return {"ok": True}


# ---------------------------------------------------------------- galerie
@app.get("/api/images", dependencies=Garde)
def lire_images(q: str = "", projet_id: int | None = None, favori: bool = False, corbeille: bool = False,
                avant: int | None = None, limite: int = 60, origine: Literal["calcul", "import"] | None = None):
    ou, v = ["corbeille=?"], [int(corbeille)]
    for mot in q.split()[:10]:
        motif = "%" + re.sub(r"([\\%_])", r"\\\1", mot) + "%"
        ou.append("(phrase LIKE ? ESCAPE '\\' OR etiquettes LIKE ? ESCAPE '\\' OR CAST(graine AS TEXT)=?)")
        v += [motif, motif, mot]
    if projet_id is not None:
        ou.append("projet_id=?")
        v.append(projet_id)
    if favori:
        ou.append("favori=1")
    if origine:
        ou.append("origine=?")
        v.append(origine)
    if avant is not None:
        ou.append("id<?")
        v.append(avant)
    with ouvrir() as b:
        r = b.execute(f"SELECT * FROM images WHERE {' AND '.join(ou)} ORDER BY id DESC LIMIT ?", (*v, max(1, min(limite, 200))))
        return [ligne(i) for i in r]


@app.get("/api/images/{i}", dependencies=Garde)
def lire_image(i: int):
    with ouvrir() as b:
        im = ligne(trouver(b, "images", i))
        ascendants, vus, p = [], {i}, im["parent_id"]
        while p and p not in vus:
            vus.add(p)
            r = b.execute("SELECT * FROM images WHERE id=?", (p,)).fetchone()
            if not r:
                break
            ascendants.insert(0, ligne(r))
            p = r["parent_id"]
        im["ascendants"] = ascendants
        # Une image d'exemple supprimée laisse un trou, pour que les autres gardent leur numéro.
        im["sources"] = [ligne(r) if (r := b.execute("SELECT * FROM images WHERE id=?", (e,)).fetchone()) else None for e in im["exemples"]]
        im["descendants"] = [ligne(r) for r in b.execute("SELECT * FROM images WHERE parent_id=? AND corbeille=0 ORDER BY id", (i,))]
    return im


class ImageChangement(BaseModel):
    favori: bool | None = None
    corbeille: bool | None = None
    projet_id: int | None = None
    etiquettes: str | None = Field(None, max_length=500)


@app.patch("/api/images/{i}", dependencies=Garde)
def changer_image(i: int, x: ImageChangement):
    v = {k: y for k, y in x.model_dump(exclude_unset=True).items() if y is not None or k == "projet_id"}
    with ouvrir() as b:
        trouver(b, "images", i)
        verifier_liens(b, v.get("projet_id"))
        modifier(b, "images", i, v)
        return ligne(trouver(b, "images", i))


@app.delete("/api/images/{i}", dependencies=Garde)
def supprimer_image(i: int):
    with ouvrir() as b:
        im = trouver(b, "images", i)
        if not im["corbeille"]:
            raise HTTPException(409, "Mets d'abord l'image à la corbeille")
        fichiers = oublier(b, [im])
    effacer(fichiers)
    return {"ok": True}


def oublier(b, images):
    """Retire des images de la base. Leurs liens partent aussi : SQLite peut redonner leur numéro à une autre image."""
    for im in images:
        b.execute("DELETE FROM images WHERE id=?", (im["id"],))
        for t, k in (("images", "parent_id"), ("travaux", "parent_id"), ("travaux", "image_id")):
            b.execute(f"UPDATE {t} SET {k}=NULL WHERE {k}=?", (im["id"],))
    partis = {im["id"] for im in images}
    for t in ("images", "travaux"):
        for r in b.execute(f"SELECT id, exemples FROM {t} WHERE exemples<>'[]'").fetchall():
            if partis & set(avant := json.loads(r["exemples"])):
                modifier(b, t, r["id"], {"exemples": json.dumps([0 if e in partis else e for e in avant])})
    return [f for im in images for f in (im["fichier"], im["vignette"])]


def effacer(fichiers):
    """À appeler une fois la base enregistrée. Rend les fichiers restés sur le disque."""
    restes = []
    for f in fichiers:
        try:
            (IMAGES / f).unlink(missing_ok=True)
        except OSError:         # ouvert dans un autre programme, sous Windows
            restes.append(f)
    return restes


@app.get("/api/images/{i}/{quoi}", dependencies=Garde)
def fichier(i: int, quoi: Literal["fichier", "vignette"], telecharger: bool = False):
    with ouvrir() as b:
        im = trouver(b, "images", i)
    f = IMAGES / im[quoi]
    if not f.is_file():
        raise HTTPException(404, "Le fichier manque dans le volume des images")
    return FileResponse(f, filename=f"atelier-{i}{f.suffix}" if telecharger else None,
                        headers={"Cache-Control": "private, max-age=31536000, immutable"})


@app.get("/api/export", dependencies=Garde)
def exporter(projet_id: int | None = None):
    with ouvrir() as b:
        verifier_liens(b, projet_id)
        q = "SELECT * FROM images WHERE corbeille=0" + (" AND projet_id=?" if projet_id is not None else "")
        images = [ligne(i) for i in b.execute(q, () if projet_id is None else (projet_id,))]
    if not images:
        raise HTTPException(404, "Aucune image à exporter")
    fd, chemin = tempfile.mkstemp(suffix=".zip")
    os.close(fd)
    try:
        with zipfile.ZipFile(chemin, "w", zipfile.ZIP_STORED) as z:      # les PNG sont déjà compressés
            for im in images:
                if (IMAGES / im["fichier"]).is_file():
                    z.write(IMAGES / im["fichier"], f"atelier-{im['id']}{os.path.splitext(im['fichier'])[1]}")
            z.writestr("recettes.json", json.dumps(images, indent=1, ensure_ascii=False))
    except BaseException:
        os.unlink(chemin)
        raise
    return FileResponse(chemin, filename="atelier-images.zip", background=BackgroundTask(os.unlink, chemin))


# ---------------------------------------------------------------- projets et bibliothèque de phrases
class Projet(BaseModel):
    nom: Court


@app.get("/api/projets", dependencies=Garde)
def lire_projets():
    with ouvrir() as b:
        return [{**dict(p), "apercu": [adresse(*x)["vignette"] for x in json.loads(p["apercu"])]} for p in b.execute("""SELECT p.*, count(i.id) images, (SELECT count(*) FROM images WHERE projet_id=p.id) total,
                (SELECT json_group_array(json_array(id, fichier)) FROM (SELECT id, fichier FROM images WHERE projet_id=p.id AND corbeille=0 ORDER BY id DESC LIMIT 4)) apercu
                FROM projets p
                LEFT JOIN images i ON i.projet_id=p.id AND i.corbeille=0 GROUP BY p.id ORDER BY p.nom COLLATE NOCASE""")]


@app.post("/api/projets", dependencies=Garde)
def creer_projet(x: Projet):
    with ouvrir() as b:
        return dict(trouver(b, "projets", ajouter(b, "projets", {"nom": x.nom})))


@app.patch("/api/projets/{i}", dependencies=Garde)
def renommer_projet(i: int, x: Projet):
    with ouvrir() as b:
        trouver(b, "projets", i)
        modifier(b, "projets", i, {"nom": x.nom})
    return {"ok": True}


@app.delete("/api/projets/{i}", dependencies=Garde)
def supprimer_projet(i: int, effacer_images: int | None = Query(None, ge=0)):
    """Sans précision, les images restent dans la galerie, sans projet.

    Avec effacer_images, elles sont effacées du disque. C'est le nombre annoncé à l'utilisateur : s'il a changé, rien n'est effacé."""
    fichiers = []
    with ouvrir() as b:
        b.execute("BEGIN IMMEDIATE")        # aucune image ne doit arriver entre le compte et l'effacement
        trouver(b, "projets", i)
        if effacer_images is not None:
            if b.execute("SELECT 1 FROM travaux WHERE projet_id=? AND statut IN ('attente','envoye','calcul')", (i,)).fetchone():
                raise HTTPException(409, "Des images de ce projet sont encore dans la file. Attends la fin ou annule-les.")
            images = b.execute("SELECT id, fichier, vignette FROM images WHERE projet_id=?", (i,)).fetchall()
            if len(images) != effacer_images:
                raise HTTPException(409, f"Ce projet contient maintenant {len(images)} images. Rien n'a été effacé : vérifie, puis recommence.")
            fichiers = oublier(b, images)
        b.execute("DELETE FROM projets WHERE id=?", (i,))
    return {"ok": True, "restes": effacer(fichiers)}


POIDS_MAX = 40 * 2**20
PIXELS_MAX = 80_000_000
FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}


@app.post("/api/images", dependencies=Garde)
@app.post("/api/projets/{i}/images", dependencies=Garde)
async def importer(req: Request, i: int | None = None):
    """Une image par demande, envoyée telle quelle, dans un projet ou non. Son nom arrive dans l'en-tête X-Nom."""
    contenu = bytearray()
    async for bloc in req.stream():
        contenu += bloc
        if len(contenu) > POIDS_MAX:
            raise HTTPException(413, "Image trop lourde : 40 Mo au maximum")
    nom = unquote(req.headers.get("x-nom", ""))[:200]
    return await run_in_threadpool(ranger_import, i, bytes(contenu), nom)


def ranger_import(i, contenu, nom):
    with ouvrir() as b:
        verifier_liens(b, i)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)      # la taille est vérifiée juste après
            im = Image.open(io.BytesIO(contenu), formats=list(FORMATS))
            if im.width * im.height > PIXELS_MAX:
                raise HTTPException(413, "Image trop grande : 80 millions de pixels au maximum")
            suffixe = FORMATS[im.format]
            im = ImageOps.exif_transpose(im)
            im.load()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(415, "Fichier non reconnu. Formats acceptés : JPEG, PNG, WebP") from e
    base = f"{datetime.now():%Y/%m}/{uuid.uuid4().hex}"
    fichier, apercu = base + suffixe, base + ".vignette.webp"
    (IMAGES / fichier).parent.mkdir(parents=True, exist_ok=True)
    try:
        (IMAGES / fichier).write_bytes(contenu)
        vignette(im, IMAGES / apercu)
        with ouvrir() as b:
            return ligne(trouver(b, "images", ajouter(b, "images", {
                "origine": "import", "fichier": fichier, "vignette": apercu, "largeur": im.width, "hauteur": im.height,
                "phrase": os.path.splitext(nom)[0] or "Image importée", "recette": "import", "graine": 0, "projet_id": i})))
    except BaseException:
        for f in (fichier, apercu):
            (IMAGES / f).unlink(missing_ok=True)
        raise


class Phrase(BaseModel):
    nom: Court
    champ: Literal["phrase", "cadre", "sujet", "action", "decor", "lumiere", "style"]
    texte: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]


@app.get("/api/phrases", dependencies=Garde)
def lire_phrases():
    with ouvrir() as b:
        return [dict(p) for p in b.execute("SELECT * FROM phrases ORDER BY champ, nom COLLATE NOCASE")]


@app.post("/api/phrases", dependencies=Garde)
def creer_phrase(x: Phrase):
    with ouvrir() as b:
        return dict(trouver(b, "phrases", ajouter(b, "phrases", x.model_dump())))


@app.delete("/api/phrases/{i}", dependencies=Garde)
def oter_phrase(i: int):
    with ouvrir() as b:
        b.execute("DELETE FROM phrases WHERE id=?", (i,))
    return {"ok": True}


# ---------------------------------------------------------------- accès d'un agent (Hermes)
# Sa clé n'ouvre que les adresses /api/agent. Il ne voit que les images qu'il a demandées : ce qu'il lit
# peut partir vers un modèle en ligne, et les photos de l'utilisateur ne doivent pas quitter ses machines.
ATTENTE_AGENT = 8


def empreinte(cle):
    return hashlib.sha256(cle.encode()).hexdigest()


def exiger_agent(req: Request):
    genre, _, cle = req.headers.get("authorization", "").partition(" ")
    with ouvrir() as b:
        connue = reglages(b).get("_agent_empreinte", "")
    if genre.lower() != "bearer" or not connue or not hmac.compare_digest(empreinte(cle.strip()), connue):
        raise HTTPException(401, "Clé d'agent refusée")


GardeAgent = [Depends(exiger_agent)]


@app.get("/api/cle-agent", dependencies=Garde)
def lire_cle_agent():
    with ouvrir() as b:
        return {"depuis": reglages(b).get("_agent_depuis")}


@app.post("/api/cle-agent", dependencies=Garde)
def creer_cle_agent():
    """La clé n'est montrée qu'ici : la base n'en garde que l'empreinte. Une nouvelle clé remplace l'ancienne."""
    cle, depuis = "atelier_" + secrets.token_urlsafe(32), f"{datetime.now():%Y-%m-%d}"
    with ouvrir() as b:
        for k, v in (("_agent_empreinte", empreinte(cle)), ("_agent_depuis", depuis)):
            b.execute("INSERT OR REPLACE INTO reglages VALUES (?,?)", (k, v))
    return {"cle": cle, "depuis": depuis}


@app.delete("/api/cle-agent", dependencies=Garde)
def oter_cle_agent():
    with ouvrir() as b:
        b.execute("DELETE FROM reglages WHERE cle IN ('_agent_empreinte','_agent_depuis')")
    return {"depuis": None}


def carte_agent(b):
    m = b.execute("SELECT * FROM machines WHERE id=?", (carte(b),)).fetchone()
    return m, json.loads(m["etat"]) if m else {}


def modeles_agent(etat):
    """Les modèles qui suivent des images d'exemple restent à l'utilisateur."""
    return [k for k, r in RECETTES.items() if not r.get("exemples") and k in (etat.get("recettes") or RECETTES)]


@app.get("/api/agent", dependencies=GardeAgent)
def etat_agent():
    with ouvrir() as b:
        m, etat = carte_agent(b)
        attente = b.execute("SELECT count(*) FROM travaux WHERE statut IN ('attente','envoye','calcul')").fetchone()[0]
    return {"carte": "aucune" if not m else "allumée" if etat.get("en_ligne") else "éteinte, elle sera prise à la première demande",
            "file": attente, "formats": ["vertical", "carre", "paysage"],
            "modeles": {k: RECETTES[k]["resume"] for k in modeles_agent(etat)}}


class DemandeAgent(BaseModel):
    phrase: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
    format: Literal["vertical", "carre", "paysage"] = "vertical"
    modele: Literal["zimage", "sdxl"] | None = None
    nombre: int = Field(1, ge=1, le=4)


@app.post("/api/agent/images", dependencies=GardeAgent)
def demander_agent(x: DemandeAgent):
    """Dépose la demande dans la file de tous et prend la carte si elle est éteinte."""
    with ouvrir() as b:
        b.execute("BEGIN IMMEDIATE")
        m, etat = carte_agent(b)
        if not m:
            raise HTTPException(409, "Aucune carte n'est réglée dans l'Atelier")
        deja = b.execute("SELECT count(*) FROM travaux WHERE auteur='agent' AND statut IN ('attente','envoye','calcul')").fetchone()[0]
        if deja + x.nombre > ATTENTE_AGENT:
            raise HTTPException(429, f"Trop d'images en attente : {deja} déjà demandées, {ATTENTE_AGENT} au maximum")
        possibles = modeles_agent(etat)
        recette = x.modele or (possibles[0] if possibles else "zimage")
        largeur, hauteur = RECETTES[recette]["formats"][x.format]
        ids = deposer(b, Demande(phrase=x.phrase, recette=recette, largeur=largeur, hauteur=hauteur, nombre=x.nombre), auteur="agent")
        if not etat.get("en_ligne") and not m["ordre"]:
            modifier(b, "machines", m["id"], {"ordre": "demarrer"})
    return {"ids": ids, "modele": recette, "taille": [largeur, hauteur]}


@app.get("/api/agent/travaux/{i}", dependencies=GardeAgent)
def suivre_agent(i: int):
    with ouvrir() as b:
        t = b.execute("SELECT * FROM travaux WHERE id=? AND auteur='agent'", (i,)).fetchone()
        if not t:
            raise HTTPException(404, "Introuvable")
        m, etat = carte_agent(b)
    message = t["erreur"] or ""
    if t["statut"] == "attente" and not etat.get("en_ligne"):
        message = etat.get("erreur_action") or ("La carte se prépare" if m and m["ordre"] else "La carte est éteinte")
    return {"id": i, "statut": t["statut"], "message": message, "image": t["image_id"]}


@app.get("/api/agent/images/{i}", dependencies=GardeAgent)
def image_agent(i: int):
    with ouvrir() as b:
        im = b.execute("SELECT fichier FROM images WHERE id=? AND auteur='agent' AND corbeille=0", (i,)).fetchone()
    if not im or not (IMAGES / im["fichier"]).is_file():
        raise HTTPException(404, "Introuvable")
    return FileResponse(IMAGES / im["fichier"], headers={"Cache-Control": "no-store"})
