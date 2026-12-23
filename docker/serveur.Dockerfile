FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends openssh-client && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY serveur/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY serveur/atelier atelier
COPY docker/entree.sh /entree.sh
RUN useradd --uid 10001 --create-home atelier && mkdir -p /donnees /images && chown atelier:atelier /donnees /images
ENV PYTHONUNBUFFERED=1 ATELIER_DONNEES=/donnees ATELIER_IMAGES=/images
ENTRYPOINT ["sh", "/entree.sh"]
CMD ["uvicorn", "atelier.api:app", "--host", "0.0.0.0", "--port", "8000"]
