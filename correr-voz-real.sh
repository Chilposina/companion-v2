#!/usr/bin/env bash
# EL ASISTENTE COMPLETO POR VOZ (micrófono real).
# Correr FUERA del sandbox:  ./correr-voz-real.sh [--texto] [--sin-voz]
set -uo pipefail
cd /home/chilposina/asistente || exit 1
S="/home/chilposina/ml/bin/llama-cpu/llama-b12114/llama-server"
M="/home/chilposina/ml/models/qwen2.5-3b-instruct-q4_k_m.gguf"
P=8093
SPID=""

# Cache de HuggingFace local (el sandbox/hogar puede ser read-only)
export HF_HOME="$PWD/.hf-cache"

if curl -s --max-time 2 "http://127.0.0.1:$P/health" | grep -q '"ok"'; then
  echo "→ Ya hay un llama-server en :$P"
else
  echo "→ Levantando llama-server en :$P..."
  "$S" -m "$M" --port $P -c 4096 -t 4 --no-warmup > .llama-voz.log 2>&1 &
  SPID=$!
  for i in $(seq 1 40); do
    sleep 2
    curl -s --max-time 2 "http://127.0.0.1:$P/health" | grep -q '"ok"' && { echo "   ✅ modelo cargado"; break; }
    [ "$i" -eq 40 ] && { echo "   ❌ no cargó; revisa .llama-voz.log"; exit 1; }
  done
fi

.venv/bin/python asistente_voz.py --puerto "$P" "$@"
RC=$?

[ -n "$SPID" ] && { echo; echo "→ Cerrando server..."; kill "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null; }
exit $RC
