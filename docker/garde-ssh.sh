#!/bin/bash
# Gardien de la clé SSH de l'Atelier, à poser sur la machine à carte (voir README).
# La clé ne peut lancer que les commandes ci-dessous. Tout le reste est refusé et noté dans le journal du système.
c=$SSH_ORIGINAL_COMMAND
ollama=http://127.0.0.1:11434
lire="^curl -sf -m ([0-9]{1,3}) $ollama/api/ps\$"
charger="^curl -sf -m ([0-9]{1,3}) $ollama/api/generate -d '(\{\"model\": \"[A-Za-z0-9._:/-]{1,120}\"(, \"keep_alive\": 0)?\})'\$"

case $c in
  comfyui/demarrer.sh | comfyui/arreter.sh) exec "$HOME/$c" ;;
esac
# Les commandes sont réécrites à partir des morceaux reconnus : rien de ce qui est reçu n'est exécuté tel quel.
if [[ $c =~ $lire ]]; then exec curl -sf -m "${BASH_REMATCH[1]}" "$ollama/api/ps"; fi
if [[ $c =~ $charger ]]; then exec curl -sf -m "${BASH_REMATCH[1]}" "$ollama/api/generate" -d "${BASH_REMATCH[2]}"; fi

logger -t atelier-ssh -- "refus : ${c:0:200}" 2>/dev/null
echo "Commande refusée par la garde de l'Atelier" >&2
exit 126
