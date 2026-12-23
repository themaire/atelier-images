"""Recettes de calcul (graphes ComfyUI), reprises du skill images-comfyui.

PreviewImage plutôt que SaveImage : ComfyUI ne garde qu'une copie temporaire,
l'original vit dans le volume de l'application.
"""

CONTRE_SDXL = "blurry, deformed hands, extra fingers, watermark, text"


def n(classe, **entrees):
    return {"class_type": classe, "inputs": entrees}


def zimage(t):
    return {
        "1": n("UNETLoader", unet_name="z_image_turbo_bf16.safetensors", weight_dtype="default"),
        "2": n("CLIPLoader", clip_name="qwen_3_4b.safetensors", type="lumina2", device="default"),
        "3": n("VAELoader", vae_name="ae.safetensors"),
        "4": n("ModelSamplingAuraFlow", model=["1", 0], shift=3.0),
        "5": n("CLIPTextEncode", clip=["2", 0], text=t["phrase"]),
        "6": n("ConditioningZeroOut", conditioning=["5", 0]),
        "7": n("EmptySD3LatentImage", width=t["largeur"], height=t["hauteur"], batch_size=1),
        "8": n("KSampler", model=["4", 0], positive=["5", 0], negative=["6", 0], latent_image=["7", 0], seed=t["graine"],
               steps=9, cfg=1.0, sampler_name="res_multistep", scheduler="simple", denoise=1.0),
        "9": n("VAEDecode", samples=["8", 0], vae=["3", 0]),
        "10": n("PreviewImage", images=["9", 0]),
    }


def sdxl(t):
    return {
        "4": n("CheckpointLoaderSimple", ckpt_name="DreamShaperXL_Turbo_v2_1.safetensors"),
        "6": n("CLIPTextEncode", clip=["4", 1], text=t["phrase"]),
        "7": n("CLIPTextEncode", clip=["4", 1], text=t["contre"] or CONTRE_SDXL),
        "5": n("EmptyLatentImage", width=t["largeur"], height=t["hauteur"], batch_size=1),
        "3": n("KSampler", model=["4", 0], positive=["6", 0], negative=["7", 0], latent_image=["5", 0], seed=t["graine"],
               steps=8, cfg=2.0, sampler_name="dpmpp_sde", scheduler="karras", denoise=1.0),
        "8": n("VAEDecode", samples=["3", 0], vae=["4", 2]),
        "9": n("PreviewImage", images=["8", 0]),
    }


RECETTES = {
    "zimage": {
        "nom": "Z-Image Turbo", "resume": "Réaliste, suit bien les phrases. Carte de 12 Go ou plus.",
        "graphe": zimage, "fichier": "z_image_turbo_bf16.safetensors",
        "reglages": {"etapes": 9, "cfg": 1.0, "echantillonneur": "res_multistep"},
        "formats": {"vertical": (1088, 1920), "carre": (1440, 1440), "paysage": (1920, 1088)},
        "essai": {"vertical": (720, 1280), "carre": (960, 960), "paysage": (1280, 720)},
    },
    "sdxl": {
        "nom": "SDXL (DreamShaper)", "resume": "Pour petite carte. Préfère des mots-clés.",
        "graphe": sdxl, "fichier": "DreamShaperXL_Turbo_v2_1.safetensors",
        "reglages": {"etapes": 8, "cfg": 2.0, "echantillonneur": "dpmpp_sde"},
        "formats": {"vertical": (768, 1344), "carre": (1024, 1024), "paysage": (1344, 768)},
        "essai": {"vertical": (576, 1024), "carre": (768, 768), "paysage": (1024, 576)},
    },
}
