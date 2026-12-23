"""Dialogue avec un ComfyUI, en direct ou à travers un tunnel SSH."""
from collections import deque
import threading
import json
import os
import re
import shlex
import socket
import subprocess
import time
import uuid

import httpx

from .base import DONNEES
from .recettes import RECETTES

NOM_SSH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*$")   # jamais de tiret en tête : ssh y verrait une option


class Injoignable(Exception):
    pass


class Eteint(Injoignable):
    """La machine répond, mais ComfyUI n'y tourne pas."""


class Refus(Exception):
    pass


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def base_ssh(m):
    for v in (m["ssh_hote"], m["ssh_utilisateur"]):
        if v and not NOM_SSH.match(v):
            raise Refus(f"Nom SSH refusé : {v}")
    if not m["ssh_hote"]:
        raise Refus("Aucun hôte SSH indiqué")
    a = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15"]
    if cle := os.environ.get("ATELIER_SSH_CLE"):
        a += ["-i", cle, "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=accept-new",
              "-o", f"UserKnownHostsFile={DONNEES / 'known_hosts'}"]
    if m["ssh_port"]:
        a += ["-p", str(int(m["ssh_port"]))]
    if m["ssh_utilisateur"]:
        a += ["-l", m["ssh_utilisateur"]]
    return a


class Machine:
    def __init__(self):
        self.m = None
        self.tunnel = None
        self.port = None
        self.http = httpx.Client(timeout=30)

    def configurer(self, m):
        cles = ("type", "url", "ssh_hote", "ssh_utilisateur", "ssh_port", "port_distant")
        if self.m and any(self.m[k] != m[k] for k in cles):
            self.fermer()
        self.m = dict(m)

    def fermer(self):
        if self.tunnel and self.tunnel.poll() is None:
            self.tunnel.terminate()
            self.tunnel.wait(timeout=10)
        self.tunnel = None

    def adresse(self):
        if self.m["type"] == "direct":
            return (self.m["url"] or "").rstrip("/")
        if not self.tunnel or self.tunnel.poll() is not None:
            self.ouvrir_tunnel()
        return f"http://127.0.0.1:{self.port}"

    def ouvrir_tunnel(self):
        self.port = port_libre()
        a = base_ssh(self.m) + ["-N", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=20",
                                "-L", f"127.0.0.1:{self.port}:127.0.0.1:{int(self.m['port_distant'])}", "--", self.m["ssh_hote"]]
        self.tunnel = subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        # ssh écrit une ligne à chaque essai refusé. Sans lecteur, le tampon se remplit et le tunnel se fige.
        lignes = deque(maxlen=5)
        lecteur = threading.Thread(target=lambda f=self.tunnel.stderr: lignes.extend(f), daemon=True)
        lecteur.start()
        fin = time.time() + 20
        while time.time() < fin:
            if self.tunnel.poll() is not None:
                lecteur.join(2)
                e = b"".join(lignes).decode(errors="replace").strip().splitlines()
                raise Injoignable("Connexion SSH impossible : " + (e[-1] if e else "raison inconnue"))
            with socket.socket() as s:
                s.settimeout(1)
                if s.connect_ex(("127.0.0.1", self.port)) == 0:
                    return
            time.sleep(0.3)
        self.fermer()
        raise Injoignable("Le tunnel SSH ne s'ouvre pas (VPN actif ?)")

    def appel(self, methode, chemin, **k):
        try:
            r = self.http.request(methode, self.adresse() + chemin, **k)
        except (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadError) as e:
            raise Eteint("ComfyUI n'est pas lancé") from e
        except (httpx.TransportError, httpx.InvalidURL) as e:
            if isinstance(e, httpx.TimeoutException):
                self.fermer()       # un tunnel muet est remplacé au prochain essai
            raise Injoignable("ComfyUI ne répond pas") from e
        if r.status_code >= 500:
            raise Injoignable(f"ComfyUI en erreur ({r.status_code})")
        if r.status_code >= 400:
            raise Refus(f"ComfyUI refuse la demande : {r.text[:600]}")
        return r

    def etat(self):
        s = self.appel("GET", "/system_stats", timeout=8).json()
        d = (s.get("devices") or [{}])[0]
        return {"en_ligne": True, "version": s["system"].get("comfyui_version", "?"), "carte": d.get("name", "?").split(" : ")[0].removeprefix("cuda:0 "),
                "memoire": d.get("vram_total", 0), "memoire_libre": d.get("vram_free", 0),
                "recettes": self.recettes()}

    def recettes(self):
        noms = set()
        for noeud, entree in (("UNETLoader", "unet_name"), ("CheckpointLoaderSimple", "ckpt_name")):
            x = self.appel("GET", f"/object_info/{noeud}").json()
            choix = x.get(noeud, {}).get("input", {}).get("required", {}).get(entree, [[]])
            liste = choix[0] if isinstance(choix[0], list) else (choix[1] if len(choix) > 1 else {}).get("options", [])
            noms.update(v.replace("\\", "/").split("/")[-1] for v in liste)
        return [k for k, r in RECETTES.items() if r["fichier"] in noms]

    def file(self):
        q = self.appel("GET", "/queue").json()
        return [x[1] for x in q["queue_running"]], [x[1] for x in sorted(q["queue_pending"], key=lambda x: x[0])]

    def televerser(self, contenu):
        """Envoie une image d'exemple. Dossier temporaire et nom neutre : ComfyUI l'efface à son prochain départ."""
        r = self.appel("POST", "/upload/image", files={"image": (f"{uuid.uuid4().hex}.png", contenu, "image/png")}, data={"type": "temp"}, timeout=120).json()
        return f"{r['name']} [temp]"

    def deposer(self, graphe):
        r = self.appel("POST", "/prompt", json={"prompt": graphe}).json()
        if r.get("node_errors"):
            raise Refus(str(r["node_errors"])[:600])
        return r["prompt_id"]

    def resultat(self, prompt_id):
        return self.appel("GET", f"/history/{prompt_id}").json().get(prompt_id)

    def telecharger(self, image):
        return self.appel("GET", "/view", params={k: image[k] for k in ("filename", "subfolder", "type")}, timeout=180).content

    def retirer(self, prompt_id):
        """Ne vise que notre travail : d'autres programmes partagent cette file."""
        self.appel("POST", "/queue", json={"delete": [prompt_id]})
        if prompt_id in self.file()[0]:
            self.appel("POST", "/interrupt", json={"prompt_id": prompt_id})

    def commande(self, texte):
        a = base_ssh(self.m) + ["--", self.m["ssh_hote"], texte]
        try:
            r = subprocess.run(a, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        except subprocess.TimeoutExpired as e:
            raise Injoignable("La commande distante n'a pas répondu en 5 minutes") from e
        if r.returncode:
            raise Injoignable(((r.stdout + r.stderr).strip() or "La commande distante a échoué")[-500:])
        return r.stdout

    def ollama(self, chemin, corps=None, secondes=10):
        """Interroge l'Ollama de cette machine, celui qui partage sa carte. Il peut différer de celui qui traduit."""
        a = ["curl", "-sf", "-m", str(secondes), f"http://127.0.0.1:11434{chemin}"] + (["-d", json.dumps(corps)] if corps else [])
        try:
            return json.loads(self.commande(shlex.join(a)))
        except ValueError as e:
            raise Injoignable("Ollama a donné une réponse illisible") from e
