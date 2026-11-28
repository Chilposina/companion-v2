#!/usr/bin/env bash
# Prueba el ASISTENTE COMPLETO contra el Qwen 3B real.
# Correr FUERA del sandbox:  ./correr-asistente.sh
set -uo pipefail
cd /home/chilposina/asistente || exit 1
S="/home/chilposina/ml/bin/llama-cpu/llama-b12114/llama-server"
M="/home/chilposina/ml/models/qwen2.5-3b-instruct-q4_k_m.gguf"
P=8093
SPID=""

if curl -s --max-time 2 "http://127.0.0.1:$P/health" | grep -q '"ok"'; then
  echo "→ Ya hay un llama-server en :$P, se usa ese."
else
  echo "→ Levantando llama-server en :$P (CPU, 4 hilos)..."
  "$S" -m "$M" --port $P -c 4096 -t 4 --no-warmup > .llama-asistente.log 2>&1 &
  SPID=$!
  for i in $(seq 1 40); do
    sleep 2
    if curl -s --max-time 2 "http://127.0.0.1:$P/health" | grep -q '"ok"'; then
      echo "   ✅ modelo cargado"; break
    fi
    [ "$i" -eq 40 ] && { echo "   ❌ no cargó; revisa .llama-asistente.log"; exit 1; }
  done
fi

.venv/bin/python probar_asistente_real.py --puerto "$P"
RC=$?

[ -n "$SPID" ] && { echo; echo "→ Cerrando server (PID $SPID)..."; kill "$SPID" 2>/dev/null; wait "$SPID" 2>/dev/null; }
exit $RC
