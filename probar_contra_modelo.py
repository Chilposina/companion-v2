#!/usr/bin/env python3
"""
Prueba de la extraccion contra el MODELO REAL (Qwen2.5-3B local).

Las pruebas unitarias usan un doble del modelo: eso garantiza que el SISTEMA no
guarda invenciones, pero no dice nada sobre si el modelo produce algo usable.
Este script mide eso.

Requisito: llama-server corriendo en el puerto indicado.
    llama-server -m qwen2.5-3b-instruct-q4_k_m.gguf --port 8093 -c 4096 -t 4

Uso:
    .venv/bin/python probar_contra_modelo.py [--puerto 8093]
"""
import argparse
import json
import sys
import time
import urllib.request

from companion_v2.extraer import ExtractorPersonas
from companion_v2.memoria import Memoria
import tempfile, os

FRASES = [
    "Ayer comi con mi hija Maria y mi hermano Pedro, y la Rosa de al lado estuvo insoportable",
    "Mi polola Camila me llamo preocupada",
    "Fui al doctor con mi mama",
    "Hoy llovio mucho y me quede en casa",
    "La vecina me trajo pan",
    "Me cae mal el señor del kiosco",
    "Mi nieta Sofia vino con su hijo Tomas",
    "Hable con Maria la del almacen",
    "Mi amiga Elena se preocupo por mi",
]


class ClienteLlama:
    """Cliente minimo para llama-server (API compatible OpenAI)."""

    def __init__(self, puerto: int = 8093):
        self.url = f"http://127.0.0.1:{puerto}/v1/chat/completions"

    def generar(self, prompt: str) -> str:
        cuerpo = json.dumps({
            "messages": [
                {"role": "system", "content": "Responde SOLO JSON valido. No converses."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.0,
            "max_tokens": 300,
            "stream": False,
        }).encode()

        req = urllib.request.Request(
            self.url, data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            dato = json.loads(resp.read())
        return dato["choices"][0]["message"]["content"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8093)
    args = ap.parse_args()

    cliente = ClienteLlama(args.puerto)
    ext = ExtractorPersonas(cliente)

    tmp = tempfile.mkdtemp()
    mem = Memoria(os.path.join(tmp, "m.db"), clave="clave-prueba-real-123")

    print("=" * 70)
    print("EXTRACCION CONTRA MODELO REAL (dentro del sandbox, CPU)")
    print("=" * 70)

    tiempos = []
    for frase in FRASES:
        print(f'\n> "{frase}"')
        t0 = time.time()
        r = ext.extraer_y_guardar(frase, mem)
        dt = time.time() - t0
        tiempos.append(dt)

        if not r.aceptados:
            print(f"   (sin personas)                          [{dt:.1f} s]")
        for p in r.aceptados:
            print(f"   OK  {p['nombre']:12} vinculo={p['vinculo'] or '-':10} rol={p['rol'] or '-'}  [{dt:.1f} s]")
        for p, motivo in r.rechazados:
            print(f"   NO  {p.get('nombre',''):12} ({motivo})")
        for a in r.ambiguedades:
            print(f"   !!  AMBIGUEDAD: {a}")

    print("\n" + "=" * 70)
    print("RESULTADO EN MEMORIA")
    print("=" * 70)
    for p in mem.listar_personas():
        print(f"  {p['nombre']:14} [{p['categoria']:10}] vinculo={p['vinculo'] or '-'}")

    mem.cerrar()
    print(f"\nTiempo promedio por frase: {sum(tiempos)/len(tiempos):.1f} s")
    print("\nNOTA: dentro del sandbox NO hay GPU (/dev/dri no expuesto).")
    print("      Los tiempos no son representativos del uso normal.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
