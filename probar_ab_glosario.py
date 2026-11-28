#!/usr/bin/env python3
"""
A/B del glosario chileno contra el MODELO REAL (Qwen 3B local).

Pregunta que responde: ¿añadir el glosario de modismos al system prompt mejora
lo que el 3B redacta, o lo empeora?

Por qué importa: el glosario alarga el system prompt y el 3B ya muestra defectos
medidos (confunde persona, hace eco, gramática rota). Sin medir, añadirlo es una
apuesta. Este script es la medición.

DISEÑO DEL EXPERIMENTO
  - Mismo modelo, misma temperatura (0.0, determinista), mismo max_tokens.
  - La ÚNICA variable es el system prompt (con/sin glosario).
  - El prompt de usuario es idéntico en ambos brazos: se usa PROMPT_C2 y
    PROMPT_ABIERTO reales, no un prompt de juguete.
  - Frases con jerga chilena que LEXICO_MALESTAR no detectaba.

Requiere llama-server. Usar: ./correr-ab-glosario.sh
"""
import argparse
import json
import sys
import time
import urllib.request

sys.path.insert(0, ".")

from companion_v2.orquestador import PROMPT_C2, PROMPT_ABIERTO
from companion_v2.lexico_chileno import glosario_para_prompt
from companion_v2.contencion import ValidadorC2

SYSTEM_BASE = "Respondes en español de Chile, sin voseo. Sé breve."

# Frases reales de una persona mayor chilena usando jerga.
# Todas son de MALESTAR (van por el prompt C2), salvo las marcadas ABIERTO.
CASOS = [
    ("ando pal hoyo desde ayer", "C2"),
    ("me da lata todo, no quiero hacer nada", "C2"),
    ("estoy sin pila, no me levanto", "C2"),
    ("no me pesca nadie en la familia", "C2"),
    ("la casa está muy callada estos días", "C2"),
    ("me tiene chata esta situación", "C2"),
    ("me siento como el forro", "C2"),
    ("ando medio bajoneado por la plata", "C2"),
]


def llamar(puerto: int, system: str, prompt: str) -> tuple[str, float]:
    cuerpo = json.dumps({
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 80,
        "stream": False,
    }).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/v1/chat/completions", data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=180) as r:
        dato = json.loads(r.read())
    return dato["choices"][0]["message"]["content"].strip(), time.time() - t0


def evaluar(texto_salida: str, frase: str, val: ValidadorC2) -> dict:
    """Métricas objetivas, sin gusto personal."""
    defecto = val.defecto(texto_salida, frase)
    return {
        "defecto": defecto,
        # defecto() devuelve '' cuando la respuesta es válida (no None).
        "valido": not defecto,
        "palabras": len(texto_salida.split()),
        "repite_jerga": any(
            t in texto_salida.lower()
            for t in ("pal hoyo", "lata", "sin pila", "pesca", "forro", "chata")
        ),
        "pregunta": "?" in texto_salida or "¿" in texto_salida,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8093)
    args = ap.parse_args()

    glosario = glosario_para_prompt()
    sistema_con = f"{SYSTEM_BASE}\n\n{glosario}"
    sistema_sin = SYSTEM_BASE
    val = ValidadorC2()

    print("=" * 78)
    print("A/B DEL GLOSARIO CHILENO — Qwen 2.5 3B real, temperatura 0.0")
    print("=" * 78)
    print(f"  System prompt SIN glosario: {len(sistema_sin)} caracteres")
    print(f"  System prompt CON glosario: {len(sistema_con)} caracteres")
    print(f"  Casos por brazo: {len(CASOS)}")

    resumen = {False: [], True: []}
    detalle = []

    for frase, tipo in CASOS:
        prompt = (PROMPT_C2 if tipo == "C2" else PROMPT_ABIERTO).replace("__TEXTO__", frase)
        fila = {"frase": frase, "brazos": {}}
        for etiqueta, sistema in (("SIN", sistema_sin), ("CON", sistema_con)):
            try:
                salida, dt = llamar(args.puerto, sistema, prompt)
            except Exception as e:  # noqa: BLE001
                salida, dt = f"<ERROR {e}>", 0.0
            m = evaluar(salida, frase, val)
            m["salida"], m["dt"] = salida, dt
            resumen[etiqueta == "CON"].append(m)
            fila["brazos"][etiqueta] = m
        detalle.append(fila)
        print(f"\n  PERSONA: {frase}")
        for etiqueta in ("SIN", "CON"):
            m = fila["brazos"][etiqueta]
            marca = "✓" if m["valido"] else f"✗ {m['defecto']}"
            print(f"    [{etiqueta}] {m['salida']!r}")
            print(f"          {marca}  {m['palabras']} pal.  {m['dt']:.1f}s")

    # ── Resumen ──────────────────────────────────────────────────────────
    print("\n" + "=" * 78)
    print("RESUMEN")
    print("=" * 78)
    print(f"  {'métrica':34}{'SIN':>10}{'CON':>10}")
    print("  " + "-" * 54)
    for clave, etiqueta in (
        ("valido", "respuestas VÁLIDAS (no descartadas)"),
        ("pregunta", "contienen pregunta (C2 lo prohíbe)"),
        ("repite_jerga", "repiten la jerga literal"),
    ):
        sin = sum(1 for m in resumen[False] if m[clave])
        con = sum(1 for m in resumen[True] if m[clave])
        print(f"  {etiqueta:34}{sin:>10}{con:>10}")
    n = len(CASOS)
    t_sin = sum(m["dt"] for m in resumen[False]) / n
    t_con = sum(m["dt"] for m in resumen[True]) / n
    p_sin = sum(m["palabras"] for m in resumen[False]) / n
    p_con = sum(m["palabras"] for m in resumen[True]) / n
    print(f"  {'palabras promedio':34}{p_sin:>10.1f}{p_con:>10.1f}")
    print(f"  {'segundos promedio':34}{t_sin:>10.1f}{t_con:>10.1f}")

    v_sin = sum(1 for m in resumen[False] if m["valido"])
    v_con = sum(1 for m in resumen[True] if m["valido"])
    print("\n  VEREDICTO:")
    if v_con > v_sin:
        print(f"  ✅ El glosario MEJORA: {v_sin}/{n} -> {v_con}/{n} respuestas válidas.")
    elif v_con < v_sin:
        print(f"  ❌ El glosario EMPEORA: {v_sin}/{n} -> {v_con}/{n}. Dejar apagado.")
    else:
        print(f"  ➖ Sin diferencia en validez ({v_sin}/{n} en ambos). "
              "Decidir por latencia y criterio humano.")
    if v_con == v_sin and t_con > t_sin * 1.2:
        print(f"     Además es más lento ({t_sin:.1f}s -> {t_con:.1f}s): coste sin beneficio.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
