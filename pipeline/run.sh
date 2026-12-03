#!/usr/bin/env bash
# Uso: bash run.sh <_chat.txt> <central.json> <pasta_saida> [ultimas_posicoes.json]
# Gera os datasets do Radar Noronha a partir do export do WhatsApp e dos dados da Central de Operações.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
CHAT="$(realpath "$1")"; CENTRAL="$(realpath "$2")"; OUT="$(realpath -m "$3")"
AIS=""; if [ "${4:-}" != "" ] && [ -f "$4" ]; then AIS="$(realpath "$4")"; fi
mkdir -p "$OUT"; WORK="$(mktemp -d)"
cd "$HERE"
python3 -I parse_msgs.py "$CHAT" "$WORK/msgs.json"
CENTRAL_JSON="$CENTRAL" python3 build_data.py "$WORK/msgs.json" "$WORK/data.json" > "$WORK/build.log"
AIS_JSON="$AIS" CENTRAL_JSON="$CENTRAL" python3 export_ds.py "$WORK/data.json" "$WORK/msgs.json" "$OUT"
cp "$WORK/build.log" "$OUT/_build.log"
