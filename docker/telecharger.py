"""Télécharge un pack de modèles dans models/, en vérifiant l'empreinte. Usage : python telecharger.py zimage|sdxl"""
import hashlib
import shutil
import sys
import urllib.request
from pathlib import Path

Z = "https://huggingface.co/Comfy-Org/Z-Image-Turbo/resolve/6fc90a3b1b653e935a0d175e260736de25b84df5/split_files/"
PACKS = {
    "zimage": [
        ("diffusion_models/z_image_turbo_bf16.safetensors", Z, 12309866400, "2407613050b809ffdff18a4ac99af83ea6b95443ecebdf80e064a79c825574a6"),
        ("text_encoders/qwen_3_4b.safetensors", Z, 8044982048, "6c671498573ac2f7a5501502ccce8d2b08ea6ca2f661c458e708f36b36edfc5a"),
        ("vae/ae.safetensors", Z, 335304388, "afc8e28272cd15db3919bacdb6918ce9c1ed22e96cb12c4d5ed0fba823529e38"),
    ],
    "sdxl": [("checkpoints/DreamShaperXL_Turbo_v2_1.safetensors",
              "https://huggingface.co/Lykon/dreamshaper-xl-v2-turbo/resolve/f70ad5bce436c640d23fc02cd0a6ccc787280b6e/DreamShaperXL_Turbo_v2_1.safetensors",
              6939220250, "4496b36d48bfd7cfe4e5dbce3485db567bcefa2bef7238d290dbd45612125083")],
}
if len(sys.argv) != 2 or sys.argv[1] not in PACKS:
    sys.exit(__doc__)
a_faire = [x for x in PACKS[sys.argv[1]] if not (Path("models") / x[0]).exists()]
if shutil.disk_usage("models").free < sum(x[2] for x in a_faire) + 5 * 10**9:
    sys.exit(f"Place insuffisante : il faut {sum(x[2] for x in a_faire) / 1e9 + 5:.0f} Go libres.")
for chemin, url, taille, empreinte in a_faire:
    dest = Path("models") / chemin
    dest.parent.mkdir(parents=True, exist_ok=True)
    recu = dest.with_suffix(".recu")
    debut = recu.stat().st_size if recu.exists() else 0
    if debut < taille:                      # reprend un téléchargement interrompu
        r = urllib.request.urlopen(urllib.request.Request(url if url.endswith(".safetensors") else url + chemin, headers={"Range": f"bytes={debut}-"}), timeout=60)
        with open(recu, "ab" if r.status == 206 else "wb") as f:
            while bloc := r.read(1 << 23):
                f.write(bloc)
                print(f"\r{dest.name} : {f.tell() / taille:.0%}", end="", flush=True)
    with open(recu, "rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != empreinte:
            sys.exit(f"\n{dest.name} : empreinte incorrecte. Relance pour reprendre, ou supprime {recu}.")
    recu.replace(dest)
    print(f"\r{dest.name} : prêt")
