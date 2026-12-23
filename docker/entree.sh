#!/bin/sh
# Copie la clé SSH avec les droits exigés par ssh, puis abandonne les droits root.
set -e
if [ -f /secrets/cle_ssh ]; then
  install -o atelier -g atelier -m 600 /secrets/cle_ssh /home/atelier/cle_ssh
  export ATELIER_SSH_CLE=/home/atelier/cle_ssh
fi
export HOME=/home/atelier
exec setpriv --reuid=atelier --regid=atelier --init-groups "$@"
