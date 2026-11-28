"""
Validador de extraccion — la garantia de que el modelo no inventa personas.

Spec §6.5: el LLM PROPONE, y este codigo DECIDE. Nada entra a la memoria si el
nombre no aparece literalmente en lo que dijo la persona.

Por que existe (medido, no supuesto):
  El 3B de v1 invento canciones y artistas con total confianza, a temperatura 0.0.
  Si el mismo modelo inventa "mi hermano Pedro" que nunca existio, el asistente
  le hablaria a la persona de un familiar fantasma. Eso no es un bug cosmetico:
  es el fallo exacto que C0.1 (veracidad) prohibe.

Reglas implementadas (numeros del spec):
  E1  Sin nombre literal, no hay persona.
  E2  El vinculo se guarda solo si se dijo.
  E4  Un caso de duda no crea dato (se descarta, no se guarda a medias).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field


# Equivalencias semanticas: el modelo puede devolver el termino formal mientras la
# persona dijo el coloquial. "madre" <-> "mama" es legitimo; "Padre" <-> "Jorge" no.
# Solo se incluyen SINONIMOS DE PARENTESCO, no inferencias.
SINONIMOS = {
    "madre": {"madre", "mama"},
    "padre": {"padre", "papa"},
    "hija": {"hija"},
    "hijo": {"hijo"},
    "hermana": {"hermana"},
    "hermano": {"hermano"},
    "esposo": {"esposo", "marido"},
    "esposa": {"esposa", "mujer"},
    "pareja": {"pareja", "pololo", "polola", "novio", "novia", "conviviente"},
    "abuela": {"abuela"},
    "abuelo": {"abuelo"},
}


def _respaldado(token: str, palabras: set[str]) -> bool:
    """True si el token o algun sinonimo de parentesco esta en el texto."""
    if token in palabras:
        return True
    return bool(SINONIMOS.get(token, set()) & palabras)


def normalizar(texto: str) -> str:
    """Minusculas, sin tildes, sin puntuacion. 'María' -> 'maria'."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


@dataclass
class ResultadoValidacion:
    aceptados: list[dict] = field(default_factory=list)
    rechazados: list[tuple[dict, str]] = field(default_factory=list)

    @property
    def hubo_rechazos(self) -> bool:
        return bool(self.rechazados)


class ValidadorExtraccion:
    """Filtro entre 'lo que el modelo propone' y 'lo que se guarda'."""

    def validar(
        self, texto_persona: str, propuestas: list[dict]
    ) -> ResultadoValidacion:
        """texto_persona: lo que la persona DIJO (transcripcion literal).

        propuestas: lo que el LLM propuso, cada una un dict con
                    {"nombre": str, "vinculo": str, "rol": str}.

        Devuelve solo las propuestas respaldadas por el texto.
        """
        norm = normalizar(texto_persona or "")
        palabras = set(norm.split())
        resultado = ResultadoValidacion()

        for propuesta in propuestas or []:
            nombre = (propuesta.get("nombre") or "").strip()
            if not nombre:
                resultado.rechazados.append((propuesta, "nombre vacio"))
                continue

            nombre_norm = normalizar(nombre)
            if not nombre_norm:
                resultado.rechazados.append((propuesta, "nombre sin letras"))
                continue

            # E1: el nombre debe estar como PALABRA COMPLETA.
            # Comparar por tokens evita que "Mariana" matchee con "María".
            if not all(tok in palabras for tok in nombre_norm.split()):
                resultado.rechazados.append(
                    (propuesta, "nombre no aparece en el texto")
                )
                continue

            # E2: si el modelo declara un vinculo, debe estar respaldado.
            vinculo = (propuesta.get("vinculo") or "").strip()
            if vinculo:
                vinculo_norm = normalizar(vinculo)
                if not any(_respaldado(tok, palabras) for tok in vinculo_norm.split()):
                    resultado.rechazados.append(
                        (propuesta, f"vinculo '{vinculo}' no respaldado por el texto")
                    )
                    continue

            resultado.aceptados.append(
                {
                    "nombre": nombre,
                    "vinculo": vinculo,
                    "rol": (propuesta.get("rol") or "").strip(),
                }
            )

        return resultado
