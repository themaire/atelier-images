"""Lance l'Atelier sur ce PC, sans Docker : API, ouvrier et interface. Ctrl+C arrête les trois."""
import os
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
PY = ICI / "serveur" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
env = {"ATELIER_DONNEES": str(ICI / "donnees"), "ATELIER_CONFIG_SKILL": str(Path.home() / ".config/images-comfyui/config.json"),
       **os.environ, "PYTHONUTF8": "1"}
env.setdefault("ATELIER_LANCEUR_LOCAL", r"C:\ComfyUI\Lancer-ComfyUI.bat")
if not env.get("ATELIER_MOT_DE_PASSE"):
    env["ATELIER_SANS_MOT_DE_PASSE"] = "1"      # tout n'écoute que sur 127.0.0.1

commandes = [
    ([str(PY), "-m", "uvicorn", "atelier.api:app", "--host", "127.0.0.1", "--port", "8010"], ICI / "serveur"),
    ([str(PY), "-m", "atelier.ouvrier"], ICI / "serveur"),
    (["node", "node_modules/@angular/cli/bin/ng.js", "serve", "--host", "127.0.0.1", "--port", "4300", "--proxy-config", "proxy.json"], ICI / "interface"),
]
p = [subprocess.Popen(c, cwd=d, env=env) for c, d in commandes]
print("L'Atelier s'ouvre sur http://127.0.0.1:4300", flush=True)
try:
    while all(x.poll() is None for x in p):
        time.sleep(1)
    sys.exit("Une partie de l'Atelier s'est arrêtée : voir le message au-dessus.")
except KeyboardInterrupt:
    pass
finally:
    for x in p:
        x.terminate()
