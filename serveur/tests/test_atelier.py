import io
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import pytest

os.environ["ATELIER_DONNEES"] = tempfile.mkdtemp()
os.environ["ATELIER_MOT_DE_PASSE"] = "secret-é"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from atelier import api, base, machine, ouvrier, recettes, traduction  # noqa: E402

D = {"phrase": "a red fox in the snow", "largeur": 1088, "hauteur": 1920}


class FauxComfy:
    """Assez de ComfyUI pour vérifier l'ouvrier, avec le travail d'un autre programme dans la file."""
    def __init__(self):
        self.en_cours, self.attente, self.historique, self.appels, self.k = [], ["autre"], {}, [], 0
        moi = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def rep(self, x, brut=False):
                d = x if brut else json.dumps(x).encode()
                self.send_response(200); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)

            def do_GET(self):
                p = urlparse(self.path).path
                if p == "/system_stats": self.rep({"system": {"comfyui_version": "test"}, "devices": [{"name": "Carte", "vram_total": 16, "vram_free": 8}]})
                elif p == "/queue": self.rep({"queue_running": [[0, x] for x in moi.en_cours], "queue_pending": [[0, x] for x in moi.attente]})
                elif p == "/object_info/UNETLoader": self.rep({"UNETLoader": {"input": {"required": {"unet_name": [["z_image_turbo_bf16.safetensors"]]}}}})
                elif p.startswith("/object_info/"): self.rep({"CheckpointLoaderSimple": {"input": {"required": {"ckpt_name": ["COMBO", {"options": []}]}}}})
                elif p.startswith("/history/"): x = p.split("/")[-1]; self.rep({x: moi.historique[x]} if x in moi.historique else {})
                elif p == "/view": f = io.BytesIO(); Image.new("RGB", (1088, 1920), "red").save(f, "PNG"); self.rep(f.getvalue(), True)

            def do_POST(self):
                x = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); moi.appels.append((self.path, x))
                if self.path == "/prompt": moi.k += 1; moi.attente.append(f"p{moi.k}"); self.rep({"prompt_id": f"p{moi.k}", "node_errors": {}})
                else:
                    moi.attente = [a for a in moi.attente if a not in x.get("delete", [])]; self.rep({})
        self.s = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.s.server_port}"

    def finir(self, p, ok=True):
        self.attente = [a for a in self.attente if a != p]
        m = [["execution_start", {"timestamp": 1000}], ["execution_success", {"timestamp": 18000}]] if ok else [["execution_error", {"exception_message": "out of memory"}]]
        self.historique[p] = {"status": {"status_str": "success" if ok else "error", "messages": m},
                              "outputs": {"10": {"images": [{"filename": "a.png", "subfolder": "", "type": "temp"}]}}}


@pytest.fixture
def client():
    with TestClient(api.app) as c:
        with base.ouvrir() as b:
            for t in ("travaux", "images", "machines", "projets", "phrases"): b.execute(f"DELETE FROM {t}")
            b.execute("DELETE FROM reglages WHERE cle='_carte' OR cle LIKE '\\_agent\\_%' ESCAPE '\\'")
        api.echecs.clear()
        assert c.post("/api/connexion", json={"mot_de_passe": "secret-é"}).status_code == 200
        yield c


@pytest.fixture
def poste(client):
    f = FauxComfy()
    i = client.post("/api/machines", json={"nom": "Faux", "type": "direct", "url": f.url}).json()["id"]
    yield client, f, ouvrier.Fil(i)
    f.s.shutdown()


def test_tout_est_ferme_sans_connexion():
    with TestClient(api.app) as c:
        for r in api.app.routes:
            if r.path.startswith("/api/") and r.path not in ("/api/connexion", "/api/session", "/api/sante", "/api/deconnexion"):
                p = r.path.replace("{i}", "1").replace("{action}", "annuler").replace("{quoi}", "fichier")
                for m in r.methods - {"HEAD"}: assert c.request(m, p, json={}).status_code == 401, (m, p)
        c.cookies.set("atelier", "9999999999.faux")
        assert c.get("/api/images").status_code == 401


def test_essais_de_mot_de_passe_limites(client):
    assert [client.post("/api/connexion", json={"mot_de_passe": "non"}).status_code for _ in range(9)][-2:] == [403, 429]


def test_autre_site_refuse(client):
    assert client.post("/api/travaux", json=D, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_de_la_phrase_a_la_galerie(poste):
    c, f, fil = poste
    c.post("/api/travaux", json={**D, "graine": 7, "nombre": 3})
    fil.tour()
    a = c.get("/api/file").json()["actifs"]
    assert [t["statut"] for t in a] == ["envoye", "envoye", "attente"] and a[0]["graine"] == 7
    f.finir("p1"); fil.tour()
    im = c.get("/api/images").json()
    assert len(im) == 1 and im[0]["graine"] == 7 and im[0]["calcul_s"] == 17 and im[0]["machine"] == "Faux"
    i = im[0]["id"]
    assert c.get(f"/api/images/{i}/fichier").content[:4] == b"\x89PNG"
    assert c.get(f"/api/images/{i}/vignette").status_code == 200
    assert c.get("/api/file").json()["actifs"][0]["estimation_s"] == 17
    assert c.get("/api/export").content[:2] == b"PK"
    c.post(f"/api/images/{i}/cousines", json={"nombre": 2})
    x = c.get("/api/file").json()["actifs"][-1]
    assert x["parent_id"] == i and x["lien"] == "cousine" and x["phrase"] == D["phrase"] and x["graine"] != 7
    assert c.delete(f"/api/images/{i}").status_code == 409
    c.patch(f"/api/images/{i}", json={"corbeille": True})
    assert c.get("/api/images").json() == [] and c.delete(f"/api/images/{i}").status_code == 200
    assert not list(base.IMAGES.rglob(im[0]["fichier"].split("/")[-1]))


def test_annuler_ne_touche_pas_les_autres_programmes(poste):
    c, f, fil = poste
    i = c.post("/api/travaux", json=D).json()["ids"][0]
    fil.tour(); c.post(f"/api/travaux/{i}/annuler"); fil.tour()
    assert f.attente == ["autre"] and not [a for a in f.appels if a[0] == "/interrupt"]
    assert c.get("/api/file").json()["recents"][0]["statut"] == "annule"


def test_erreur_puis_relance(poste):
    c, f, fil = poste
    i = c.post("/api/travaux", json=D).json()["ids"][0]
    fil.tour(); f.finir("p1", ok=False); fil.tour()
    assert c.get("/api/file").json()["recents"][0]["erreur"] == "out of memory"
    c.post(f"/api/travaux/{i}/relancer"); fil.tour()
    assert c.get("/api/file").json()["actifs"][0]["statut"] == "envoye"


def test_travail_perdu_remis_en_file(poste):
    c, f, fil = poste
    c.post("/api/travaux", json=D); fil.tour(); f.attente = []; fil.tour()
    assert f.attente == ["p2"]


def lire(c): return c.get("/api/machines").json()[0]


def test_distingue_nos_calculs_de_ceux_des_autres(poste):
    c, f, fil = poste
    f.en_cours, f.attente = ["autre0"], ["autre1"]
    c.post("/api/travaux", json=D); fil.tour(); fil.regarder()
    e = lire(c)["etat"]
    assert (e["nous"], e["autres"], e["autres_devant"], e["en_cours"]) == (1, 2, 2, "autre")
    f.en_cours, f.attente = ["p1"], ["autre2"]; fil.regarder()
    e = lire(c)["etat"]
    assert (e["nous"], e["autres"], e["autres_devant"], e["en_cours"]) == (1, 1, 0, "nous")


def test_rendre_attend_la_fin_des_calculs_des_autres(poste, monkeypatch):
    c, f, fil = poste
    rendus = []
    monkeypatch.setattr(fil.c, "commande", rendus.append)
    with base.ouvrir() as b: base.modifier(b, "machines", fil.id, {"type": "ssh", "cmd_arreter": "stop.sh"})
    monkeypatch.setattr(fil.c, "adresse", lambda: f.url)
    c.post(f"/api/machines/{fil.id}/ordre", json={"action": "arreter"}); fil.tour()
    assert lire(c)["a_rendre"] == 1 and rendus == []
    c.post(f"/api/machines/{fil.id}/ordre", json={"action": "garder"}); fil.tour()
    assert lire(c)["a_rendre"] == 0
    c.post(f"/api/machines/{fil.id}/ordre", json={"action": "arreter"}); fil.tour()
    f.attente = []; fil.tour(); fil.vide_depuis -= 60; fil.tour(); fil.tour()
    assert rendus == ["stop.sh"] and lire(c)["a_rendre"] == 0


def test_toujours_sur_une_carte(poste):
    c, f, fil = poste
    fil.tour()
    autre = c.post("/api/machines", json={"nom": "Autre", "type": "direct", "url": "http://x"}).json()["id"]
    choisie = lambda: [m["id"] for m in c.get("/api/machines").json() if m["choisie"]]
    assert choisie() == [fil.id]
    c.post(f"/api/machines/{autre}/choisir"); c.post("/api/travaux", json=D); fil.tour()
    a = c.get("/api/file").json()["actifs"][0]
    assert choisie() == [autre] and a["statut"] == "attente" and a["carte"] == autre
    c.delete(f"/api/machines/{autre}"); fil.tour()
    assert choisie() == [fil.id] and c.get("/api/file").json()["actifs"][0]["statut"] == "envoye"


def test_ancienne_base_completee(client):
    with base.ouvrir() as b: b.execute("ALTER TABLE machines DROP COLUMN a_rendre")
    base.preparer()
    assert client.post("/api/machines", json={"nom": "x", "type": "direct", "url": "http://x"}).json()["a_rendre"] == 0


def test_recette_absente_attend(poste):
    c, f, fil = poste
    c.post("/api/travaux", json={**D, "recette": "sdxl"}); fil.tour()
    assert c.get("/api/file").json()["actifs"][0]["statut"] == "attente"


def test_la_carte_du_pc_se_rallume_pour_un_travail(poste, monkeypatch):
    c, f, fil = poste
    monkeypatch.setenv("ATELIER_LANCEUR_LOCAL", "lanceur.bat")
    monkeypatch.setattr(ouvrier.os, "name", "nt")
    lances, url = [], f.url
    monkeypatch.setattr(fil, "demarrer", lambda m: lances.append(m["id"]))
    with base.ouvrir() as b: base.modifier(b, "machines", fil.id, {"url": "http://127.0.0.1:9"})     # éteinte
    fil.tour()
    assert lances == []                                     # rien à calculer
    c.post("/api/travaux", json=D); fil.tour(); fil.prochain_etat = 0; fil.tour()
    assert lances == [fil.id]                               # une seule tentative
    fil.prochain_reveil = 0
    with base.ouvrir() as b: base.modifier(b, "machines", fil.id, {"type": "ssh", "ssh_hote": "x"})
    monkeypatch.setattr(fil.c, "adresse", lambda: "http://127.0.0.1:9")
    fil.prochain_etat = 0; fil.tour()
    assert fil.eteint and lances == [fil.id]                # jamais celle du serveur


def test_un_tunnel_bavard_ou_muet_ne_bloque_pas(monkeypatch, tmp_path):
    faux = tmp_path / "faux_ssh.py"
    faux.write_text("""import sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer
port = int(sys.argv[sys.argv.index("-L") + 1].split(":")[1])
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/muet": time.sleep(3)
        sys.stderr.write("channel 2: open failed: connect failed\\n" * 5000); sys.stderr.flush()
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", port), H).serve_forever()
""", encoding="utf-8")
    monkeypatch.setattr(machine, "base_ssh", lambda m: [sys.executable, str(faux)])
    c = machine.Machine()
    c.configurer({"type": "ssh", "url": None, "ssh_hote": "x", "ssh_utilisateur": None, "ssh_port": None, "port_distant": 8188})
    try:
        for _ in range(3): assert c.appel("GET", "/", timeout=5).status_code == 200      # 200 Ko d'erreurs à chaque fois
        with pytest.raises(machine.Injoignable): c.appel("GET", "/muet", timeout=0.5)
        assert c.tunnel is None and c.appel("GET", "/", timeout=5).status_code == 200    # nouveau tunnel
    finally:
        c.fermer()


def test_modele_absent_de_la_carte(poste):
    c, f, fil = poste
    i = c.post("/api/travaux", json={**D, "recette": "sdxl", "largeur": 768, "hauteur": 1344}).json()["ids"][0]     # carte pas encore vue
    fil.tour()
    r = c.post("/api/travaux", json={**D, "recette": "sdxl"})
    assert r.status_code == 409 and "Faux n'a pas le modèle SDXL" in r.json()["detail"]
    c.post(f"/api/travaux/{i}/adapter"); fil.tour()
    a = c.get("/api/file").json()["actifs"][0]
    assert (a["statut"], a["recette"], a["largeur"], a["hauteur"]) == ("envoye", "zimage", 1088, 1920)


def test_nuit():
    r = {"nuit_debut": "22:00", "nuit_fin": "07:00"}
    assert [ouvrier.est_la_nuit(r, h) for h in ("21:59", "22:00", "03:00", "07:00")] == [False, True, True, False]


def test_nom_ssh_ne_devient_pas_une_option(client):
    m = {"nom": "x", "type": "ssh", "ssh_hote": "-oProxyCommand=calc"}
    assert client.post("/api/machines", json=m).status_code == 422
    with pytest.raises(machine.Refus): machine.base_ssh({**m, "ssh_utilisateur": None, "ssh_port": None})


def test_recherche_litterale(client):
    with base.ouvrir() as b:
        for p in ("100% wool", "red fox"):
            base.ajouter(b, "images", {"fichier": "a", "vignette": "b", "largeur": 1, "hauteur": 1, "phrase": p, "recette": "zimage", "graine": 5})
    assert [i["phrase"] for i in client.get("/api/images", params={"q": "%"}).json()] == ["100% wool"]


def photo(fmt="JPEG", taille=(60, 40), **k):
    f = io.BytesIO(); Image.new("RGB", taille, "green").save(f, fmt, **k); return f.getvalue()


def test_importer_ses_images_dans_un_projet(client):
    p = client.post("/api/projets", json={"nom": "Marais"}).json()["id"]
    exif = Image.Exif(); exif[0x0112] = 6      # photo prise téléphone tourné
    d = photo(exif=exif)
    r = client.post(f"/api/projets/{p}/images", content=d, headers={"X-Nom": "h%C3%A9ron.jpg"}).json()
    assert (r["phrase"], r["origine"], r["projet_id"], r["largeur"], r["hauteur"]) == ("héron", "import", p, 40, 60)
    assert client.get(f"/api/images/{r['id']}/fichier").content == d
    assert client.post(f"/api/images/{r['id']}/cousines", json={}).status_code == 409
    assert client.get("/api/projets").json()[0]["apercu"] == [r["src"]["vignette"]]
    assert client.get("/api/images", params={"projet_id": p, "origine": "calcul"}).json() == []
    assert client.delete(f"/api/projets/{p}").status_code == 200
    assert client.get("/api/images").json()[0]["projet_id"] is None


def test_supprimer_un_projet_et_ses_images(client):
    p, q = (client.post("/api/projets", json={"nom": n}).json()["id"] for n in ("a", "b"))
    ims = [client.post(f"/api/projets/{p}/images", content=photo()).json() for _ in range(2)]
    autre = client.post(f"/api/projets/{q}/images", content=photo()).json()
    client.patch(f"/api/images/{ims[0]['id']}", json={"corbeille": True})
    with base.ouvrir() as b:
        base.modifier(b, "images", autre["id"], {"parent_id": ims[1]["id"]})
        noms = {k: [r[0] for r in b.execute("SELECT fichier FROM images WHERE projet_id=? UNION ALL SELECT vignette FROM images WHERE projet_id=?", (k, k))] for k in (p, q)}
        t = base.ajouter(b, "travaux", {"phrase": "x", "recette": "zimage", "largeur": 8, "hauteur": 8, "graine": 1, "projet_id": p})
    la = lambda k: [(base.IMAGES / f).is_file() for f in noms[k]]
    projet = next(x for x in client.get("/api/projets").json() if x["id"] == p)
    assert (projet["images"], projet["total"]) == (1, 2)                                     # la corbeille est annoncée aussi
    r = client.delete(f"/api/projets/{p}?effacer_images=2")
    assert r.status_code == 409 and "file" in r.json()["detail"]
    with base.ouvrir() as b: b.execute("DELETE FROM travaux WHERE id=?", (t,))
    r = client.delete(f"/api/projets/{p}?effacer_images=1")
    assert r.status_code == 409 and "Rien n'a été effacé" in r.json()["detail"] and all(la(p))
    assert client.delete(f"/api/projets/{p}?effacer_images=2").json() == {"ok": True, "restes": []}
    assert not any(la(p)) and all(la(q))                                                     # l'autre projet est intact
    reste = client.get("/api/images").json()
    assert [(x["id"], x["parent_id"]) for x in reste] == [(autre["id"], None)]


def test_un_numero_reutilise_change_d_adresse(client):
    p = client.post("/api/projets", json={"nom": "x"}).json()["id"]
    a = client.post(f"/api/projets/{p}/images", content=photo()).json()
    client.patch(f"/api/images/{a['id']}", json={"corbeille": True}); client.delete(f"/api/images/{a['id']}")
    b = client.post(f"/api/projets/{p}/images", content=photo()).json()
    assert a["id"] == b["id"] and a["src"] != b["src"] and client.get(b["src"]["vignette"]).status_code == 200


def test_import_refuse_ce_qui_n_est_pas_une_image(client):
    p = client.post("/api/projets", json={"nom": "x"}).json()["id"]
    avant = len(list(base.IMAGES.rglob("*.*")))
    for d in (b"<svg onload=alert(1)>", b"", photo("GIF"), photo()[:200]):
        assert client.post(f"/api/projets/{p}/images", content=d).status_code == 415
    assert client.post(f"/api/projets/{p}/images", content=b"0" * (api.POIDS_MAX + 1)).status_code == 413
    assert client.post("/api/projets/999/images", content=photo()).status_code == 404
    assert len(list(base.IMAGES.rglob("*.*"))) == avant


def test_routes_bien_verifiees():
    assert sum(r.path.startswith("/api/") for r in api.app.routes) > 25


def test_les_cles_ne_ressortent_jamais(client):
    assert client.post("/api/traduire", json={"phrase": "un phare"}).status_code == 409
    r = client.put("/api/traduction", json={"service": "google", "cles": {"google": "cle-secrete"}})
    assert r.json()["cles"] == {"claude": False, "google": True}
    assert "cle-secrete" not in r.text + client.get("/api/reglages").text + client.get("/api/traduction").text
    client.put("/api/traduction", json={"service": "claude"})
    assert client.get("/api/traduction").json()["cles"]["google"]
    client.put("/api/traduction", json={"service": "claude", "cles": {"google": ""}})
    assert not client.get("/api/traduction").json()["cles"]["google"]


def test_traduire_par_google(client, monkeypatch):
    recu = {}

    def post(url, headers, json, timeout):
        recu.update(url=url, cle=headers["X-Goog-Api-Key"], q=json["q"])
        return traduction.httpx.Response(200, json={"data": {"translations": [{"translatedText": "Wide shot, a lighthouse"}, {"translatedText": "a lighthouse"}, {"translatedText": "Big plan"}]}})
    monkeypatch.setattr(traduction.httpx, "post", post)
    client.put("/api/traduction", json={"service": "google", "cles": {"google": "k"}})
    r = client.post("/api/traduire", json={"phrase": "Plan large, un phare", "champs": {"sujet": "un phare", "cadre": "Plan large"}}).json()
    assert r == {"phrase": "Wide shot, a lighthouse", "champs": {"sujet": "a lighthouse"}, "service": "Google Traduction"}
    assert "k" == recu["cle"] and "key=" not in recu["url"] and recu["q"][0] == "Plan large, un phare"
    client.put("/api/traduction", json={"service": "claude", "cles": {"google": ""}})


def faux_ollama(monkeypatch, charges=(), reponse=None, capacites=("completion", "vision")):
    vus = []

    def request(methode, url, timeout, json=None):
        vus.append((methode, url, json))
        noms = lambda l: {"models": [{"name": n, "model": n} for n in l]}
        if url.endswith("/api/show"):
            return traduction.httpx.Response(200, json={"capabilities": list(capacites)})
        corps = noms(["petit", "grand"]) if url.endswith("/api/tags") else {"models": [{"name": n, "model": n, "context_length": 65536, "size_vram": v, "expires_at": f} for n, v, f in charges]} if url.endswith("/api/ps") else {"message": {"content": reponse}}
        return traduction.httpx.Response(200, json=corps)
    monkeypatch.setattr(traduction.httpx, "request", request)
    return vus


def test_traduire_par_ollama(client, monkeypatch):
    vide = dict.fromkeys(("cadre", "sujet", "action", "decor", "lumiere", "style"), "")
    rep = json.dumps({"phrase": "a backlit fox", "champs": {**vide, "sujet": "fox"}})
    vus = faux_ollama(monkeypatch, reponse=rep)
    assert client.post("/api/traduction/modeles", json={"url": "http://h:11434"}).json() == ["grand", "petit"]
    assert client.put("/api/traduction", json={"service": "ollama"}).json()["pret"] is False
    assert client.post("/api/traduire", json={"phrase": "x"}).status_code == 409
    o = {"url": "http://h:11434/", "modele": "petit"}
    r = client.put("/api/traduction", json={"service": "ollama", "ollama": o}).json()
    assert r["pret"] and r["ollama"] == {"url": "http://h:11434", "modele": "petit", "sans_carte": True}
    assert "h:11434" not in client.get("/api/reglages").text
    r = client.post("/api/traduire", json={"phrase": "un renard", "champs": {"sujet": "un renard"}}).json()
    assert r == {"phrase": "a backlit fox", "champs": {"sujet": "fox"}, "service": "Ollama"}
    methode, url, corps = vus[-1]
    assert url == "http://h:11434/api/chat" and corps["options"]["num_gpu"] == 0 and corps["format"]["type"] == "object"
    vus = faux_ollama(monkeypatch, charges=[("petit", 0, "2319-04-04T22:06:47+02:00")], reponse=rep)          # déjà chargé par quelqu'un : on n'y touche pas
    client.post("/api/traduire", json={"phrase": "un renard"})
    assert vus[-1][2]["options"] == {"num_ctx": 65536} and "keep_alive" not in vus[-1][2]
    faux_ollama(monkeypatch, reponse='{"phrase": "a')
    assert "incomplète" in client.post("/api/traduire", json={"phrase": "x"}).json()["detail"]
    assert client.put("/api/traduction", json={"service": "ollama", "ollama": {**o, "url": "file:///etc"}}).status_code == 422
    client.put("/api/traduction", json={"service": "claude"})


def test_traduire_en_francais(client, monkeypatch):
    champs = {**dict.fromkeys(("cadre", "sujet", "action", "decor", "lumiere", "style"), ""), "sujet": "un renard"}
    vus = faux_ollama(monkeypatch, reponse=json.dumps({"phrase": "un renard à contre-jour", "champs": champs}))
    client.put("/api/traduction", json={"service": "ollama", "ollama": {"url": "http://h:11434", "modele": "petit"}})
    r = client.post("/api/traduire", json={"phrase": "a backlit fox", "champs": {"sujet": "fox"}, "action": "francais"}).json()
    assert r == {"phrase": "un renard à contre-jour", "champs": {"sujet": "un renard"}, "service": "Ollama"}
    assert "into French" in vus[-1][2]["messages"][0]["content"]
    cibles = []

    def post(url, headers, json, timeout):
        cibles.append(json["target"])
        return traduction.httpx.Response(200, json={"data": {"translations": [{"translatedText": "x"}]}})
    monkeypatch.setattr(traduction.httpx, "post", post)
    client.put("/api/traduction", json={"service": "google", "cles": {"google": "k"}})
    for a in ("francais", "anglais"): client.post("/api/traduire", json={"phrase": "a fox", "action": a})
    assert cibles == ["fr", "en"] and client.post("/api/traduire", json={"phrase": "x", "action": "autre"}).status_code == 422
    client.put("/api/traduction", json={"service": "claude", "cles": {"google": ""}})


def test_enrichir(client, monkeypatch):
    champs = {**dict.fromkeys(("cadre", "sujet", "action", "decor", "lumiere", "style"), ""), "sujet": "a cat", "lumiere": "soft morning light"}
    vus = faux_ollama(monkeypatch, reponse=json.dumps({"phrase": "a cat, soft morning light", "champs": champs}))
    client.put("/api/traduction", json={"service": "ollama", "ollama": {"url": "http://h:11434", "modele": "petit"}})
    r = client.post("/api/traduire", json={"phrase": "un chat", "action": "enrichir"}).json()
    assert r["champs"] == {"sujet": "a cat", "lumiere": "soft morning light"}            # l'ajout se voit dans les champs
    enrichi = vus[-1][2]["messages"][0]["content"]
    client.post("/api/traduire", json={"phrase": "un chat"})
    assert "fill in only what they left open" in enrichi and "add no subject" in vus[-1][2]["messages"][0]["content"]
    client.put("/api/traduction", json={"service": "google", "cles": {"google": "k"}})
    r = client.post("/api/traduire", json={"phrase": "un chat", "action": "enrichir"})
    assert r.status_code == 424 and "ne sait pas enrichir" in r.json()["detail"]
    client.put("/api/traduction", json={"service": "claude", "cles": {"google": ""}})


@pytest.mark.parametrize("vram,fin,decharge", [(0, "proche", True), (0, "2319-04-04T22:06:47+02:00", False), (9, "proche", False)])
def test_liberer_seulement_ce_que_l_atelier_a_charge(monkeypatch, vram, fin, decharge):
    fin = traduction.date.today().isoformat() + "T23:00:00+01:00" if fin == "proche" else fin
    vus = faux_ollama(monkeypatch, charges=[("petit", vram, fin)])
    r = {"_traducteur": "ollama", "_ollama_url": "http://h:11434", "_ollama_modele": "petit"}
    traduction.liberer(r)
    assert [v[2] for v in vus if v[0] == "POST"] == ([{"model": "petit", "keep_alive": 0}] if decharge else [])
    # « Décrire » passe par Ollama même quand Claude traduit : la règle est la même.
    vus.clear(); traduction.liberer({**r, "_traducteur": "claude"})
    assert [v[2] for v in vus if v[0] == "POST"] == ([{"model": "petit", "keep_alive": 0}] if decharge else [])
    vus.clear(); traduction.liberer({"_traducteur": "claude"})
    assert not vus


def test_le_modele_du_chatbot_revient_sur_la_carte(poste, monkeypatch):
    c, f, fil = poste
    with base.ouvrir() as b: base.modifier(b, "machines", fil.id, {"type": "ssh", "ssh_hote": "x"})

    def lire():
        with base.ouvrir() as b: return b.execute("SELECT * FROM machines WHERE id=?", (fil.id,)).fetchone()
    charges, demandes = {"g:26b": 96, "p:3b": 0}, []

    def ollama(chemin, corps=None, secondes=10):
        if chemin == "/api/ps": return {"models": [{"name": n, "size": 100, "size_vram": v} for n, v in charges.items()]}
        demandes.append(corps)
        charges.pop(corps["model"]) if corps.get("keep_alive") == 0 else charges.update({corps["model"]: 96})
        return {}
    monkeypatch.setattr(fil.c, "ollama", ollama)
    fil.retenir(lire()); fil.ramener_modeles(lire())
    assert not demandes                                 # carte prise : on ne touche à rien
    charges["g:26b"] = 20                               # rechargé par le chatbot pendant les images
    fil.noter(remettre_avant=machine.time.time() + 900)
    for _ in range(4): fil.ramener_modeles(lire())
    assert demandes == [{"model": "g:26b", "keep_alive": 0}, {"model": "g:26b"}] and charges == {"g:26b": 96, "p:3b": 0}
    e = json.loads(lire()["etat"])
    assert e["sur_carte"] is None and e["remettre_avant"] is None
    charges.clear(); fil.noter(sur_carte={"g:26b": 0.96}, remettre_avant=1); fil.ramener_modeles(lire())
    assert "g:26b" in json.loads(lire()["etat"])["erreur_action"]           # trop tard : on le dit, sans insister


def test_rendre_la_carte_libere_gemma_d_abord(poste, monkeypatch):
    c, f, fil = poste
    ordre = []
    monkeypatch.setattr(fil, "vivante", lambda: False)
    monkeypatch.setattr(fil.c, "commande", lambda t: ordre.append(t))
    def liberer(r): ordre.append("liberer"); raise traduction.Indisponible("éteint")
    monkeypatch.setattr(ouvrier.traduction, "liberer", liberer)
    fil.arreter({"type": "ssh", "cmd_arreter": "arreter.sh"})
    assert ordre == ["liberer", "arreter.sh"]


def test_ollama_absent_reste_clair():
    with pytest.raises(traduction.Indisponible, match="ne répond pas"): traduction.modeles_ollama("http://127.0.0.1:9")


def faux_claude(monkeypatch, statut, corps):
    """Répond à la place de l'API, sous le vrai SDK : la forme de la demande est donc vérifiée."""
    import httpx2
    vu = {}

    def repondre(req):
        vu.update(corps=json.loads(req.content), beta=req.headers.get("anthropic-beta", ""))
        return httpx2.Response(statut, json=corps)
    vrai = traduction.anthropic.Anthropic
    monkeypatch.setattr(traduction.anthropic, "Anthropic", lambda **k: vrai(**{**k, "max_retries": 0}, http_client=httpx2.Client(transport=httpx2.MockTransport(repondre))))
    return vu


def message(texte, arret="end_turn"):
    return {"id": "m", "type": "message", "role": "assistant", "model": "claude-opus-5-6", "content": [{"type": "text", "text": texte}],
            "stop_reason": arret, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}


def test_traduire_par_claude(monkeypatch):
    vide = dict.fromkeys(("cadre", "sujet", "action", "decor", "lumiere", "style"), "")
    vu = faux_claude(monkeypatch, 200, message(json.dumps({"phrase": "a backlit fox", "champs": {**vide, "sujet": "fox", "decor": "absent"}})))
    r = traduction.traduire("claude", "k", "un renard à contre-jour", {"sujet": "un renard", "style": " "}, "sdxl")
    assert r == {"phrase": "a backlit fox", "champs": {"sujet": "fox"}, "service": "Claude"}
    c = vu["corps"]
    assert c["output_config"]["effort"] == "low" and c["output_config"]["format"]["type"] == "json_schema" and c["fallbacks"] == "default"
    assert "keywords" in c["system"] and json.loads(c["messages"][0]["content"])["champs"] == {"sujet": "un renard"}


@pytest.mark.parametrize("statut,corps,attendu", [
    (401, {"type": "error", "error": {"type": "authentication_error", "message": "x"}}, "clé Claude est refusée"),
    (200, message("", "refusal"), "pas voulu"),
    (200, message('{"phrase": "a', "max_tokens"), "incomplète"),
])
def test_claude_en_panne_reste_clair(monkeypatch, statut, corps, attendu):
    faux_claude(monkeypatch, statut, corps)
    with pytest.raises(traduction.Indisponible, match=attendu): traduction.traduire("claude", "k", "x", {}, "zimage")


# ---------------------------------------------------------------- images d'exemple
def exemple(client, couleur="green", exif=False):
    f, im = io.BytesIO(), Image.new("RGB", (300, 200), couleur)
    e = Image.Exif()
    if exif:
        e[0x010F] = "MonAppareil"
    im.save(f, "JPEG", exif=e)
    r = client.post("/api/images", content=f.getvalue(), headers={"X-Nom": "photo.jpg"})
    assert r.status_code == 200 and r.json()["projet_id"] is None
    return r.json()["id"]


GUIDE = {"phrase": "the place of image 1 with the light of image 2", "recette": "klein", "largeur": 928, "hauteur": 1664}


def test_exemples_reserves_aux_bons_modeles(client):
    e = exemple(client)
    assert client.post("/api/travaux", json={**D, "exemples": [e]}).status_code == 409
    assert client.post("/api/travaux", json=GUIDE).status_code == 409
    assert client.post("/api/travaux", json={**GUIDE, "exemples": [e, 9999]}).status_code == 409
    assert client.post("/api/travaux", json={**GUIDE, "exemples": [e] * 4}).status_code == 422
    assert client.post("/api/travaux", json={**GUIDE, "exemples": [e]}).status_code == 200


@pytest.mark.parametrize("recette", ["klein", "qwen", "qwen21"])
def test_exemples_envoyes_dans_l_ordre_et_sans_donnees_cachees(client, recette, monkeypatch):
    a, b_ = exemple(client, "green", exif=True), exemple(client, "blue")
    i = client.post("/api/travaux", json={**GUIDE, "recette": recette, "exemples": [b_, a]}).json()["ids"][0]
    recus, graphes = [], []

    class Comfy:
        def televerser(self, contenu): recus.append(contenu); return f"n{len(recus)}.png [temp]"
        def deposer(self, g): graphes.append(g); return "p1"
    fil = ouvrier.Fil.__new__(ouvrier.Fil)
    fil.c = Comfy()
    with base.ouvrir() as b:
        t = b.execute("SELECT * FROM travaux WHERE id=?", (i,)).fetchone()
    restants = [t]
    monkeypatch.setattr(fil, "reserver", lambda: restants.pop() if restants else None, raising=False)
    fil.envoyer()
    assert [Image.open(io.BytesIO(x)).getpixel((5, 5))[2] > 200 for x in recus] == [True, False]
    assert all(b"MonAppareil" not in x for x in recus)
    g = graphes[0]
    assert (g["21"]["inputs"]["image"], g["22"]["inputs"]["image"]) == ("n1.png [temp]", "n2.png [temp]")
    # chaque lien du graphe mène à un nœud existant
    assert all(v[0] in g for x in g.values() for v in x["inputs"].values() if isinstance(v, list))


def test_un_modele_libre_marche_avec_ou_sans_exemples(poste):
    c, _, _ = poste
    e = exemple(c)
    for ex in ([], [e]):
        assert c.post("/api/travaux", json={**GUIDE, "recette": "qwen21", "exemples": ex}).status_code == 200
    t = {"phrase": "Image 1 by night, an image 12 pixels wide", "largeur": 928, "hauteur": 1664, "graine": 1}
    seul, guide = recettes.qwen21({**t, "fichiers": []}), recettes.qwen21({**t, "fichiers": ["a.png"]})
    assert seul["5"]["inputs"]["prompt"] == t["phrase"] and "LoadImage" not in str(seul)
    assert guide["5"]["inputs"]["prompt"] == "<image1> by night, an image 12 pixels wide" and guide["5"]["inputs"]["images.image_1"] == ["21", 0]
    # « Passer en… » : possible sans exemple, refusé avec
    with base.ouvrir() as b: b.execute("UPDATE machines SET etat=?", (json.dumps({"recettes": ["zimage"]}),))
    sans, avec = [x["id"] for x in sorted(c.get("/api/file").json()["actifs"], key=lambda x: x["id"])]
    assert [c.post(f"/api/travaux/{i}/adapter").status_code for i in (sans, avec)] == [200, 409]
    assert {x["id"]: x["recette"] for x in c.get("/api/file").json()["actifs"]} == {sans: "zimage", avec: "qwen21"}


def test_animer_une_image(poste, monkeypatch):
    c, _, fil = poste
    e = exemple(c)
    M = {"mouvement": "The flames flicker. Static camera.", "duree": 3}
    assert c.post(f"/api/images/{e}/animer", json={**M, "duree": 4}).status_code == 422
    assert c.post("/api/images/9999/animer", json=M).status_code == 404
    i, j = c.post(f"/api/images/{e}/animer", json={**M, "nombre": 2}).json()["ids"]
    with base.ouvrir() as b:
        t = b.execute("SELECT * FROM travaux WHERE id=?", (i,)).fetchone()
    assert (t["recette"], t["duree"], json.loads(t["exemples"]), t["parent_id"], t["lien"]) == ("wan", 3, [e], e, "animation")
    assert t["largeur"] % 32 == t["hauteur"] % 32 == 0
    g = recettes.wan({**dict(t), "fichiers": ["a.png"]})
    assert g["8"]["inputs"]["length"] == 73 and all(v[0] in g for x in g.values() for v in x["inputs"].values() if isinstance(v, list))

    # rangement : la vidéo est gardée, sa première image sert de vignette
    f = io.BytesIO(); Image.new("RGB", (t["largeur"], t["hauteur"]), "red").save(f, "PNG")
    video = b"\0\0\0\x20ftypisom" + b"\0" * 50
    monkeypatch.setattr(fil.c, "telecharger", lambda x: video if x["filename"].endswith(".mp4") else f.getvalue())
    h = lambda *noms: {"status": {"messages": [["execution_start", {"timestamp": 1000}], ["execution_success", {"timestamp": 301000}]]}, "outputs": {str(k): {"images": [{"filename": x}]} for k, x in enumerate(noms)}}
    with pytest.raises(machine.Refus): fil.ranger(t, h("a.png"))
    fil.ranger(t, h("v.mp4", "a.png"))
    k = c.get("/api/images").json()[0]
    assert (k["duree"], k["recette"], k["largeur"]) == (3, "wan", t["largeur"])
    r = c.get(k["src"]["fichier"], headers={"Range": "bytes=4-7"})
    assert (r.status_code, r.content, r.headers["content-type"]) == (206, b"ftyp", "video/mp4")
    assert c.get(k["src"]["vignette"]).content[8:12] == b"WEBP"

    # la durée estimée suit celle du clip
    assert c.get("/api/file").json()["actifs"][0]["estimation_s"] == pytest.approx(300, abs=1)
    c.post(f"/api/images/{e}/animer", json={**M, "duree": 5})
    assert c.get("/api/file").json()["actifs"][-1]["estimation_s"] == pytest.approx(500, abs=1)

    # un clip se refait, mais ne s'anime pas, ne se décrit pas et ne sert pas d'exemple
    assert c.post(f"/api/images/{k['id']}/cousines", json={"nombre": 1}).status_code == 200
    assert c.post(f"/api/images/{k['id']}/animer", json=M).status_code == 409
    assert c.post("/api/travaux", json={**GUIDE, "exemples": [k["id"]]}).status_code == 409
    assert c.post(f"/api/travaux/{j}/adapter").status_code == 409


def test_la_duree_va_avec_un_modele_d_animation(client):
    e = exemple(client)
    assert client.post("/api/travaux", json={**GUIDE, "exemples": [e], "duree": 3}).status_code == 409
    assert client.post("/api/travaux", json={**GUIDE, "recette": "wan", "exemples": [e]}).status_code == 409
    assert recettes.taille_clip(928, 1664) == (704, 1280) and recettes.taille_clip(4000, 100) == (1344, 672)


def test_exemple_supprime_laisse_un_trou(client):
    a, c = exemple(client), exemple(client, "blue")
    i = client.post("/api/travaux", json={**GUIDE, "exemples": [a, c]}).json()["ids"][0]
    with base.ouvrir() as b:
        im = base.ajouter(b, "images", {"fichier": "x.png", "vignette": "x.webp", "largeur": 928, "hauteur": 1664, "phrase": "x",
                                        "recette": "klein", "graine": 1, "exemples": json.dumps([a, c])})
    client.patch(f"/api/images/{a}", json={"corbeille": True})
    assert client.delete(f"/api/images/{a}").status_code == 200
    x = client.get(f"/api/images/{im}").json()
    assert x["exemples"] == [0, c] and x["sources"][0] is None and x["sources"][1]["id"] == c
    assert client.post(f"/api/images/{im}/cousines", json={"nombre": 1}).status_code == 409
    with base.ouvrir() as b:
        t = b.execute("SELECT * FROM travaux WHERE id=?", (i,)).fetchone()
    fil = ouvrier.Fil.__new__(ouvrier.Fil)
    with pytest.raises(ouvrier.Refus, match="supprimée"):
        fil.exemples(t)


def test_travail_guide_ne_change_pas_de_modele(client):
    i = client.post("/api/travaux", json={**GUIDE, "exemples": [exemple(client)]}).json()["ids"][0]
    assert client.post(f"/api/travaux/{i}/adapter").status_code == 409


def test_ancienne_base_completee(client):
    with base.ouvrir() as b:
        b.execute("ALTER TABLE images DROP COLUMN exemples")
        b.execute("ALTER TABLE travaux DROP COLUMN exemples")
    base.preparer()
    with base.ouvrir() as b:
        assert b.execute("SELECT exemples FROM images").fetchall() is not None
        assert b.execute("SELECT exemples FROM travaux").fetchall() is not None


def test_nouveaux_modeles_cartes_a_reverifier(client):
    i = client.post("/api/machines", json={"nom": "Vieille", "type": "direct", "url": "http://127.0.0.1:9"}).json()["id"]

    def connues():
        with base.ouvrir() as b:
            return json.loads(b.execute("SELECT etat FROM machines WHERE id=?", (i,)).fetchone()["etat"]).get("recettes")
    with base.ouvrir() as b:
        b.execute("UPDATE machines SET etat=? WHERE id=?", (json.dumps({"recettes": ["zimage"]}), i))
    base.preparer()
    assert connues() == ["zimage"]
    with base.ouvrir() as b:
        b.execute("UPDATE reglages SET valeur='sdxl,zimage' WHERE cle='_modeles_connus'")
    base.preparer()
    assert connues() is None


def test_decrire_une_image(client, monkeypatch):
    vide = dict.fromkeys(("cadre", "sujet", "action", "decor", "lumiere", "style"), "")
    rep = json.dumps({"phrase": "Close-up, a green wall", "champs": {**vide, "sujet": "a green wall", "decor": "inventé"}})
    i = exemple(client, exif=True)
    vus = faux_ollama(monkeypatch, reponse=rep)
    with base.ouvrir() as b:
        b.execute("DELETE FROM reglages WHERE cle LIKE '\\_ollama%' ESCAPE '\\'")
    assert client.post(f"/api/images/{i}/decrire", json={}).status_code == 409 and not vus
    # Même avec Claude comme traducteur, l'image ne va que chez Ollama.
    client.put("/api/traduction", json={"service": "claude", "ollama": {"url": "http://h:11434", "modele": "petit"}})
    r = client.post(f"/api/images/{i}/decrire", json={"recette": "sdxl"})
    assert r.json() == {"phrase": "Close-up, a green wall", "champs": {"sujet": "a green wall"}, "service": "Ollama"}
    assert all(u.startswith("http://h:11434/") for _, u, _ in vus)
    corps = vus[-1][2]
    assert "keywords" in corps["messages"][0]["content"] and corps["options"]["num_gpu"] == 0
    envoyee = traduction.base64.b64decode(corps["messages"][1]["images"][0])
    assert Image.open(io.BytesIO(envoyee)).size == (300, 200) and b"MonAppareil" not in envoyee
    faux_ollama(monkeypatch, capacites=["completion"])
    r = client.post(f"/api/images/{i}/decrire", json={})
    assert r.status_code == 424 and "ne sait pas lire" in r.json()["detail"]
    assert client.post("/api/images/9999/decrire", json={}).status_code == 404


def cle_agent(c):
    return {"Authorization": "Bearer " + c.post("/api/cle-agent").json()["cle"]}


def test_la_cle_d_un_agent_n_ouvre_que_ses_adresses(client):
    k = cle_agent(client)
    client.post("/api/deconnexion")
    for r in api.app.routes:
        if r.path.startswith("/api/") and not r.path.startswith("/api/agent") and r.path not in ("/api/connexion", "/api/session", "/api/sante", "/api/deconnexion"):
            p = r.path.replace("{i}", "1").replace("{action}", "annuler").replace("{quoi}", "fichier")
            for m in r.methods - {"HEAD"}: assert client.request(m, p, json={}, headers=k).status_code == 401, (m, p)
    assert client.get("/api/agent", headers=k).status_code == 200
    for faux in ("", "Bearer ", "Bearer atelier_faux", "Bearer é".encode(), k["Authorization"][7:]):
        assert client.get("/api/agent", headers={"Authorization": faux}).status_code == 401


def test_cle_d_agent_remplacee_puis_supprimee(client):
    un = cle_agent(client); deux = cle_agent(client)
    assert [client.get("/api/agent", headers=k).status_code for k in (un, deux)] == [401, 200]
    with base.ouvrir() as b: assert deux["Authorization"][7:] not in str(base.reglages(b))     # seule l'empreinte est gardée
    assert "cle" not in client.get("/api/cle-agent").json()
    client.delete("/api/cle-agent")
    assert client.get("/api/agent", headers=deux).status_code == 401 and client.get("/api/agent", headers={"Authorization": "Bearer "}).status_code == 401


def test_un_agent_demande_et_ne_voit_que_ses_images(poste):
    c, f, fil = poste
    k = cle_agent(c)
    mienne = c.post("/api/images", content=photo()).json()["id"]
    t = c.post("/api/travaux", json=D).json()["ids"][0]
    r = c.post("/api/agent/images", json={"phrase": "a lighthouse", "format": "carre"}, headers=k)
    assert r.status_code == 200
    i = r.json()["ids"][0]
    assert lire(c)["ordre"] == "demarrer"       # la carte était éteinte : la demande la prend
    assert c.get(f"/api/agent/travaux/{i}", headers=k).json()["message"] == "La carte se prépare"
    with base.ouvrir() as b: b.execute("UPDATE machines SET ordre=NULL")
    fil.tour(); f.finir("p1"); f.finir("p2"); fil.tour()
    s = c.get(f"/api/agent/travaux/{i}", headers=k).json()
    assert s["statut"] == "fini" and c.get(f"/api/images/{s['image']}").json()["auteur"] == "agent"
    assert c.get(f"/api/agent/images/{s['image']}", headers=k).content[:4] == b"\x89PNG"
    autre = c.get("/api/file").json()["recents"]
    autre = next(x["image_id"] for x in autre if x["id"] == t)
    assert [x["id"] for x in c.get("/api/images?q=hermes").json()] == [s["image"]]
    assert [c.get(p, headers=k).status_code for p in (f"/api/agent/images/{mienne}", f"/api/agent/images/{autre}", f"/api/agent/travaux/{t}")] == [404] * 3
    c.patch(f"/api/images/{s['image']}", json={"corbeille": True})
    assert c.get(f"/api/agent/images/{s['image']}", headers=k).status_code == 404


def test_un_agent_ne_remplit_pas_la_file(poste):
    c, _, _ = poste
    k = cle_agent(c)
    d = {"phrase": "a", "nombre": 4}
    assert [c.post("/api/agent/images", json=d, headers=k).status_code for _ in range(3)] == [200, 200, 429]
    assert c.post("/api/agent/images", json={"phrase": "a", "nombre": 5}, headers=k).status_code == 422
    assert c.post("/api/agent/images", json={"phrase": "a", "modele": "klein"}, headers=k).status_code == 422
