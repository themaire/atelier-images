# Facultatif (profil « carte ») : seulement si la machine de destination a une carte NVIDIA.
# Les modèles ne sont pas dans l'image : ils viennent d'un dossier existant ou d'un volume.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch v0.49.0 https://github.com/comfyanonymous/ComfyUI /comfyui
WORKDIR /comfyui
RUN pip install --no-cache-dir torch==2.11.0 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128 \
 && pip install --no-cache-dir -r requirements.txt
COPY docker/telecharger.py .
RUN useradd --uid 10001 --create-home comfy && chown -R comfy:comfy /comfyui
USER comfy
CMD ["python", "main.py", "--listen", "0.0.0.0", "--port", "8188"]
