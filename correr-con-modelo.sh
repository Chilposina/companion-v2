#!/usr/bin/env bash
# Corre la prueba de extraccion contra el modelo REAL (Qwen 3B).
#
# POR QUE ESTE SCRIPT: el sandbox del harness mata los procesos hijos
# (--die-with-parent) y no expone /dev/dri. La prueba con modelo real debe
# correrse fuera del sandbox, como cualquier benchmark de GPU (regla del
# proyecto, COMPANION-IDEAS.md §4.7).
#
# Uso:  ./correr-con-modelo.sh
set -uo pipefail

PROYECTO="/home/chilposina/asistente"
PUERTO=8093
MODELO="/home/chilposina/ml/models/qwen2.5-3b-instruct-q4_k_m.gguf"
SERVER="/home/chilposina/ml/bin/llama-cpu/llama-b12114/llama-server"
LOG="$PROYECTO/.llama-modelo.log"

cd "$PROYECTO" || exit 1

# Si ya hay un server en el puerto, se usa ese.
if curl -s --max-time 2 "http://127.0.0.1:$PUERTO/health" | grep -q '"ok"'; then
  echo "→ Ya hay un llama-server en :$PUERTO, se usa ese."
  SERVER_PID=""
else
  echo "→ Levantando llama-server en :$PUERTO (CPU, 4 hilos)..."
  "$SERVER" -m "$MODELO" --port "$PUERTO" -c 4096 -t 4 --no-warmup > "$LOG" 2>&1 &
  SERVER_PID=$!
  echo "   PID $SERVER_PID — esperando a que cargue el modelo..."
  for i in $(seq 1 40); do
    sleep 2
    if curl -s --max-time 2 "http://127.0.0.1:$PUERTO/health" | grep -q '"ok"'; then
      echo "   ✅ modelo cargado"
      break
    fi
    [ "$i" -eq 40 ] && { echo "   ❌ no cargó; revisa $LOG"; exit 1; }
  done
fi

echo
.venv/bin/python probar_contra_modelo.py --puerto "$PUERTO"
RC=$?

# Solo cerramos el server que nosotros levantamos.
if [ -n "${SERVER_PID:-}" ]; then
  echo
  echo "→ Cerrando el server que levantamos (PID $SERVER_PID)..."
  kill "$SERVER_PID" 2>/dev/null
  wait "$SERVER_PID" 2>/dev/null
fi
exit $RC
