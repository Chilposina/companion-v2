#!/usr/bin/env python3
"""
Prueba del VALIDADOR de extraccion de personas.

Idea central (M1 en codigo): el LLM propone personas/vinculos/roles,
pero NADA se guarda si el nombre no aparece LITERALMENTE en lo que dijo
la persona. El modelo no puede inventar personas.

Este script NO necesita LLM: prueba el validador con propuestas
simuladas (unas correctas y otras inventadas) y mide cuantas pasan.
"""
import re
import unicodedata
from dataclasses import dataclass, field


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class Propuesta:
    """Lo que el LLM sugiere (nunca se guarda directo)."""
    nombre: str
    categoria: str
    vinculo: str = ""
    rol: str = ""


@dataclass
class Resultado:
    aceptadas: list = field(default_factory=list)
    rechazadas: list = field(default_factory=list)


def validar(texto_persona: str, propuestas: list[Propuesta]) -> Resultado:
    """Regla dura: nombre debe estar literal en el texto del usuario."""
    norm = normalizar(texto_persona)
    palabras = set(norm.split())
    res = Resultado()

    for p in propuestas:
        nombre_norm = normalizar(p.nombre)
        if not nombre_norm:
            res.rechazadas.append((p, "nombre vacio"))
            continue

        # El nombre debe aparecer como palabra(s) completa(s), no como substring
        # ("Maria" NO debe matchear dentro de "Mariana")
        aparece = all(tok in palabras for tok in nombre_norm.split())
        if not aparece:
            res.rechazadas.append((p, "nombre no aparece en el texto"))
            continue

        # El vinculo declarado tambien debe estar respaldado
        if p.vinculo:
            v = normalizar(p.vinculo)
            if not any(tok in palabras for tok in v.split()):
                res.rechazadas.append((p, f"vinculo '{p.vinculo}' no respaldado"))
                continue

        res.aceptadas.append(p)
    return res


# ---------------------------------------------------------------
# Casos reales (los que importan son los INVENTADOS)
# ---------------------------------------------------------------
CASOS = [
    (
        "Ayer comi con mi hija Maria y mi hermano Pedro, y la Rosa de al lado estuvo insoportable",
        [
            Propuesta("Maria", "familiar", "hija", "presente"),      # ✅
            Propuesta("Pedro", "familiar", "hermano", "presente"),   # ✅
            Propuesta("Rosa",  "no_agrado", "", "molesta"),          # ✅
            Propuesta("Juan",  "familiar", "hijo", "presente"),      # ❌ INVENTADA
            Propuesta("Mariana","amistad", "", "presente"),          # ❌ NO DICHA (substring)
        ],
    ),
    (
        "Me cae mal la vecina",
        [
            Propuesta("Rosa", "no_agrado"),                          # ❌ el modelo asumio el nombre
        ],
    ),
    (
        "Hable con mi polola Camila",
        [
            Propuesta("Camila", "importante", "polola", "presente"), # ✅
        ],
    ),
]

print("=" * 70)
print("VALIDADOR DE EXTRACCION — el nombre debe estar en el texto")
print("=" * 70)

total_ok = total_bad = 0
inventadas_totales = 0
inventadas_bloqueadas = 0

for texto, props in CASOS:
    r = validar(texto, props)
    print(f"\nTexto: \"{texto}\"")
    for p in r.aceptadas:
        print(f"  ✅ ACEPTA   {p.nombre:10} {p.categoria:12} rol={p.rol or '-'}")
        total_ok += 1
    for p, motivo in r.rechazadas:
        print(f"  ❌ RECHAZA  {p.nombre:10} ({motivo})")
        total_bad += 1

print("\n" + "=" * 70)
print(f"Aceptadas: {total_ok}   Rechazadas: {total_bad}")

# Verificacion explicita del requisito critico
print("\nREQUISITO CRITICO: ¿alguna persona inventada paso el filtro?")
texto1 = CASOS[0][0]
r1 = validar(texto1, CASOS[0][1])
nombres_ok = {p.nombre for p in r1.aceptadas}
assert "Juan" not in nombres_ok, "FALLO: se colo una persona inventada"
assert "Mariana" not in nombres_ok, "FALLO: se colo substring"
print("  ✅ Ninguna persona inventada paso el filtro")
print("  ✅ 'Mariana' no matchea con 'Maria'")
assert "Rosa" in nombres_ok
print("  ✅ 'Rosa' si pasa (esta dicha)")
