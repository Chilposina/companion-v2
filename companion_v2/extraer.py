"""
Extraccion de personas por LLM — cierra el ciclo de §6.5.

ARQUITECTURA (la parte que importa):

    texto de la persona
          │
          ▼
    ┌─────────────┐
    │ LLM         │  PRODUCE una propuesta JSON. Es una FUENTE NO CONFIABLE.
    └──────┬──────┘
           │ propuestas (pueden ser inventadas)
           ▼
    ┌─────────────┐
    │ Validador   │  CODIGO. Verifica contra el texto literal.
    └──────┬──────┘
           │ solo lo respaldado
           ▼
        Memoria

Por que el LLM no es de confianza: medido en v1, el 3B invento canciones y
artistas a temperatura 0.0. Un modelo que inventa titulos inventa familiares.
La garantia no esta en el prompt (se probo: empeora), esta en este filtro.

CONTENCION DE FALLOS: si el modelo devuelve JSON roto, vacio, o con forma
inesperada, el resultado es CERO personas (nunca una excepcion que tumbe el
turno). Un fallo de extraccion es una perdida de memoria, no un crash.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional, Protocol

from .validacion import ValidadorExtraccion, ResultadoValidacion


PROMPT_EXTRACCION = """Extrae las personas nombradas en el texto.

Devuelve SOLO este JSON, sin explicaciones:
{"personas":[{"nombre":"","vinculo":"","rol":""}]}

Para cada persona nombrada, llena los tres campos:

- nombre: el nombre tal como aparece en el texto. OBLIGATORIO.
- vinculo: SOLO palabras de parentesco o amistad que aparezcan en el texto.
  Ejemplos validos: hija, hijo, hermano, hermana, mama, papa, polola, pololo,
  amiga, amigo, vecina, nieta, tia, prima.
  Si el texto no dice el parentesco, usa "".
- rol: que hacia esa persona. Elige UNA de:
  "presente", "molesta", "ayudo", "llamo", "mencionada".

Ejemplo:
Texto: "Ayer comi con mi hija Maria y mi hermano Pedro, y la Rosa estuvo insoportable"
Salida: {"personas":[
  {"nombre":"Maria","vinculo":"hija","rol":"presente"},
  {"nombre":"Pedro","vinculo":"hermano","rol":"presente"},
  {"nombre":"Rosa","vinculo":"","rol":"molesta"}
]}

Lista TODAS las personas nombradas, no solo la primera.
Si nadie es nombrado, devuelve {"personas":[]}.

Texto: __TEXTO__
Salida:"""


class FuenteLLM(Protocol):
    """Cualquier objeto con un metodo generar(prompt) -> str."""

    def generar(self, prompt: str) -> str: ...


@dataclass
class ResultadoExtraccion:
    """Lo que se acepto, lo que se rechazo y lo que hay que preguntar."""

    aceptados: list[dict] = field(default_factory=list)
    rechazados: list[tuple[dict, str]] = field(default_factory=list)
    ambiguedades: list[str] = field(default_factory=list)
    error_modelo: Optional[str] = None

    @property
    def vacio(self) -> bool:
        return not self.aceptados


def _json_del_texto(bruto: str) -> Optional[dict]:
    """Saca el primer objeto JSON de la respuesta del modelo.

    Los modelos envuelven el JSON en ```json ... ```, agregan texto antes o
    despues, o simplemente fallan. Aqui se intenta rescatar; si no se puede,
    se devuelve None (y el resultado es "cero personas", no un crash).
    """
    if not bruto:
        return None

    # Quitar bloques de markdown
    limpio = re.sub(r"```(?:json)?", "", bruto).strip()

    # Intento directo
    try:
        dato = json.loads(limpio)
        return dato if isinstance(dato, dict) else None
    except (json.JSONDecodeError, TypeError):
        pass

    # Rescatar el primer objeto {...} balanceado
    inicio = limpio.find("{")
    while inicio != -1:
        profundidad = 0
        for i in range(inicio, len(limpio)):
            if limpio[i] == "{":
                profundidad += 1
            elif limpio[i] == "}":
                profundidad -= 1
                if profundidad == 0:
                    candidato = limpio[inicio:i + 1]
                    try:
                        dato = json.loads(candidato)
                        if isinstance(dato, dict):
                            return dato
                    except json.JSONDecodeError:
                        break
        inicio = limpio.find("{", inicio + 1)
    return None


# El modelo 3B confunde los campos `vinculo` y `rol` (medido 2026-11-23:
# devolvio vinculo="mencionada"). Estos son los valores que pertenecen a `rol`,
# no a `vinculo`. Si aparecen en el campo equivocado, se reubican.
VALORES_DE_ROL = {
    "presente", "mencionada", "mencionado", "molesta", "molesto", "ayudo",
    "llamo", "llamo.", "ausente", "present", "mentioned", "annoyed", "helped",
    "presente en el relato", "insoportable", "desagrada",
}

# Vinculos que el modelo puede inventar y que NO son un vinculo real.
VINCULOS_NO_UTILES = {"", "ninguno", "none", "null", "no", "n/a", "ningun"}


def _normalizar_propuesta(p: dict) -> dict:
    """Reubica valores entre `vinculo` y `rol` cuando el modelo se confunde.

    NO inventa ni descarta informacion: si un valor parece un rol, se mueve a
    `rol`. Esto evita el falso negativo medido con 'Camila'.
    """
    nombre = str(p.get("nombre") or "").strip()
    vinculo = str(p.get("vinculo") or "").strip()
    rol = str(p.get("rol") or "").strip()

    # Caso medido: rol en el campo vinculo.
    if vinculo.lower() in VALORES_DE_ROL:
        if not rol:
            rol = vinculo
        vinculo = ""

    # Vinculos "vacios" que el modelo escribe literalmente.
    if vinculo.lower() in VINCULOS_NO_UTILES:
        vinculo = ""
    if rol.lower() in VINCULOS_NO_UTILES:
        rol = ""

    return {"nombre": nombre, "vinculo": vinculo, "rol": rol}


class ExtractorPersonas:
    """Extrae personas de una frase, validando contra el texto original."""

    def __init__(self, modelo: FuenteLLM, plantilla: str = PROMPT_EXTRACCION):
        self._modelo = modelo
        self._plantilla = plantilla
        self._validador = ValidadorExtraccion()

    def extraer(self, texto: str) -> ResultadoValidacion:
        """Devuelve solo lo respaldado por el texto. Nunca lanza por JSON roto."""
        if not texto or not texto.strip():
            return ResultadoValidacion()

        # replace y no format: el ejemplo JSON del prompt tiene {...} que
        # format() interpretaria como campos.
        prompt = self._plantilla.replace("__TEXTO__", texto)
        try:
            bruto = self._modelo.generar(prompt)
        except Exception:  # noqa: BLE001
            # El modelo caido no debe tumbar el turno de la persona.
            return ResultadoValidacion()

        dato = _json_del_texto(bruto)
        if dato is None:
            return ResultadoValidacion()

        propuestas = dato.get("personas")
        if not isinstance(propuestas, list):
            return ResultadoValidacion()

        # Normalizar cada propuesta a dict de strings.
        limpias: list[dict] = []
        for p in propuestas:
            if not isinstance(p, dict):
                continue
            limpias.append(_normalizar_propuesta(p))

        return self._validador.validar(texto, limpias)

    def extraer_y_guardar(self, texto: str, memoria) -> ResultadoExtraccion:
        """Cierra el ciclo: extrae, valida y guarda en la memoria cifrada."""
        validacion = self.extraer(texto)
        salida = ResultadoExtraccion(
            aceptados=list(validacion.aceptados),
            rechazados=list(validacion.rechazados),
        )

        from .memoria import AmbiguedadNombre

        for p in validacion.aceptados:
            try:
                memoria.registrar_persona(
                    p["nombre"],
                    vinculo=p["vinculo"],
                    rol=p["rol"],
                    texto_literal=texto,
                )
            except AmbiguedadNombre as e:
                # No se fusiona en silencio: se reporta para preguntar.
                salida.ambiguedades.append(str(e))
                continue
            except Exception as e:  # noqa: BLE001
                salida.ambiguedades.append(f"{p['nombre']}: {e}")
                continue

            memoria.registrar_mencion(
                p["nombre"],
                texto_literal=texto,
                negativa=p["rol"] in {"molesta", "insoportable", "desagrada"},
            )

        return salida
