#!/usr/bin/env bash
# Muestra la salida CRUDA del modelo (sin validar).
# Correr FUERA del sandbox:  ./correr-CRUDO.sh
set -uo pipefail
cd /home/chilposina/asistente || exit 1
S="/home/chilposina/ml/bin/llama-cpu/llama-b12114/llama-server"
M="/home/chilposina/ml/models/qwen2.5-3b-instruct-q4_k_m.gguf"
P=8093
SPID=""
if curl -s --max-time 2 "http://127.0.0.1:$P/health" | grep -q '"ok"'; then
  echo "→ usando server ya activo en :$P"
else
  echo "→ levantando server..."
  "$S" -m "$M" --port $P -c 4096 -t 4 --no-warmup > .llama-crudo.log 2>&1 &
  SPID=$!
  for i in $(seq 1 40); do
    sleep 2
    curl -s --max-time 2 "http://127.0.0.1:$P/health" | grep -q '"ok"' && { echo "   ✅ cargado"; break; }
  done
fi
.venv/bin/python ver_salida_cruda.py $P
[ -n "$SPID" ] && { kill "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null; }
exit 0
