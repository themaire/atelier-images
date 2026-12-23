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


def qwen(t):
    """Suit une phrase et jusqu'à trois images d'exemple. Elles arrivent dans t["fichiers"], déjà envoyées à ComfyUI."""
    images = {f"2{k}": n("LoadImage", image=f) for k, f in enumerate(t["fichiers"], 1)}
    return {
        **images,
        "1": n("UNETLoader", unet_name="qwen_image_edit_2511_fp8mixed.safetensors", weight_dtype="default"),
        "2": n("LoraLoaderModelOnly", model=["1", 0], lora_name="Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16.safetensors", strength_model=1.0),
        "3": n("ModelSamplingAuraFlow", model=["2", 0], shift=3.1),
        "4": n("CFGNorm", model=["3", 0], strength=1.0),
        "5": n("CLIPLoader", clip_name="qwen_2.5_vl_7b_fp8_scaled.safetensors", type="qwen_image", device="default"),
        "6": n("VAELoader", vae_name="qwen_image_vae.safetensors"),
        "7": n("TextEncodeQwenImageEditPlus", clip=["5", 0], vae=["6", 0], prompt=t["phrase"],
               **{f"image{k}": [f"2{k}", 0] for k in range(1, len(images) + 1)}),
        "8": n("FluxKontextMultiReferenceLatentMethod", conditioning=["7", 0], reference_latents_method="index_timestep_zero"),
        "9": n("ConditioningZeroOut", conditioning=["8", 0]),
        "10": n("EmptySD3LatentImage", width=t["largeur"], height=t["hauteur"], batch_size=1),
        "11": n("KSampler", model=["4", 0], positive=["8", 0], negative=["9", 0], latent_image=["10", 0], seed=t["graine"],
                steps=4, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0),
        "12": n("VAEDecode", samples=["11", 0], vae=["6", 0]),
        "13": n("PreviewImage", images=["12", 0]),
    }


def klein(t):
    """Même usage que qwen, avec un modèle bien plus léger."""
    g = {
        "1": n("UNETLoader", unet_name="flux-2-klein-4b.safetensors", weight_dtype="default"),
        "2": n("CLIPLoader", clip_name="qwen_3_4b.safetensors", type="flux2", device="default"),
        "3": n("VAELoader", vae_name="flux2-vae.safetensors"),
        "4": n("CLIPTextEncode", clip=["2", 0], text=t["phrase"]),
    }
    suite = ["4", 0]
    for k, f in enumerate(t["fichiers"], 1):
        g[f"2{k}"] = n("LoadImage", image=f)
        g[f"3{k}"] = n("ImageScaleToTotalPixels", image=[f"2{k}", 0], upscale_method="lanczos", megapixels=1.0, resolution_steps=16)
        g[f"4{k}"] = n("VAEEncode", pixels=[f"3{k}", 0], vae=["3", 0])
        g[f"5{k}"] = n("ReferenceLatent", conditioning=suite, latent=[f"4{k}", 0])
        suite = [f"5{k}", 0]
    taille = {"width": t["largeur"], "height": t["hauteur"]}
    g.update({
        "5": n("ConditioningZeroOut", conditioning=suite),
        "6": n("CFGGuider", model=["1", 0], positive=suite, negative=["5", 0], cfg=1.0),
        "7": n("EmptyFlux2LatentImage", batch_size=1, **taille),
        "8": n("Flux2Scheduler", steps=4, **taille),
        "9": n("KSamplerSelect", sampler_name="euler"),
        "10": n("RandomNoise", noise_seed=t["graine"]),
        "11": n("SamplerCustomAdvanced", noise=["10", 0], guider=["6", 0], sampler=["9", 0], sigmas=["8", 0], latent_image=["7", 0]),
        "12": n("VAEDecode", samples=["11", 0], vae=["3", 0]),
        "13": n("PreviewImage", images=["12", 0]),
    })
    return g


GUIDES = {"formats": {"vertical": (928, 1664), "carre": (1248, 1248), "paysage": (1664, 928)},
          "essai": {"vertical": (720, 1280), "carre": (960, 960), "paysage": (1280, 720)}}

# "exemples" : nombre d'images que la recette sait suivre. Elle en demande au moins une.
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
    "klein": {
        "nom": "Flux 2 Klein", "resume": "Suit une à trois images d'exemple. Rapide, garde bien les lieux.",
        "graphe": klein, "fichier": "flux-2-klein-4b.safetensors", "exemples": 3,
        "reglages": {"etapes": 4, "cfg": 1.0, "echantillonneur": "euler"}, **GUIDES,
    },
    "qwen": {
        "nom": "Qwen Image Edit", "resume": "Suit une à trois images d'exemple. Plus lent, garde bien les objets.",
        "graphe": qwen, "fichier": "qwen_image_edit_2511_fp8mixed.safetensors", "exemples": 3,
        "reglages": {"etapes": 4, "cfg": 1.0, "echantillonneur": "euler"}, **GUIDES,
    },
}
