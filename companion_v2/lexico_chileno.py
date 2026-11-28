"""
Mini-lexicón de modismos y jerga del español chileno.

═══ QUÉ ES ESTO Y QUÉ NO ES ═══

NO es un motor de inferencia ni un modelo. Es una lista de frases idiomáticas
chilenas, cada una con su significado en español neutro, para que el sistema
pueda:

  1. RECONOCER malestar dicho con jerga que no está en `LEXICO_MALESTAR`
     (hoy "me da lata" o "estoy pal hoyo" no disparan contención).
  2. TRADUCIR al español neutro antes de que el LLM redacte.
     Sin esto, un LLM de 3B responde "estoy pal gato" con una receta de gato.
  3. AUDITAR: cada entrada tiene procedencia, para que un hablante nativo
     pueda corregirla.

NO usa embeddings ni búsqueda vectorial (`faiss`) a propósito: ver §"Por qué no
FAISS" al final del archivo.

═══ LA REGLA QUE LO HACE SEGURO ═══

Toda la lista es de FALSOS POSITIVOS BARATOS: son frases de malestar, no de
riesgo vital. Ninguna de estas entradas dispara C4 (números de ayuda). Si una
entrada se equivoca, el asistente responde con contención (C2), que es una
frase de acompañamiento; el peor caso es "ligeramente raro", no dañino.

Las entradas que SÍ podrían ser riesgo ("tirarse a la cama de la Quinta" y su
lectura literal) están excluidas a propósito y documentadas en §EXCLUIDOS.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# ═══════════════════════════════════════════════════════════════════════════
# FORMA DE UNA ENTRADA
#
# (forma chilena, español neutro, nota)
#
# La "forma" se compara YA NORMALIZADA (sin tildes, minúsculas, apóstrofos
# convertidos en espacio), igual que hacen riesgo.py y contencion.py. Eso
# resuelve gratis "pa' la cagá" / "pa la caga" / "PA LA CAGA".
# ═══════════════════════════════════════════════════════════════════════════


def _norm(t: str) -> str:
    """Misma normalización que riesgo.py y contencion.py. NO divergir."""
    s = unicodedata.normalize("NFD", (t or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"['\u2019`]", " ", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


@dataclass(frozen=True)
class Modismo:
    forma: str
    neutro: str
    nota: str = ""


# ═══════════════════════════════════════════════════════════════════════════
# 1. MALESTAR — jerga que expresa ánimo bajo y HOY NO SE DETECTA
#
# Procedencia: modismos de uso corriente en Chile (registro coloquial), los
# mismos que un hablante de la zona centro-sur reconoce sin ayuda. No provienen
# de un corpus anotado: por eso cada uno queda abierto a corrección.
# ═══════════════════════════════════════════════════════════════════════════
MALESTAR = [
    Modismo("me da lata", "me desanima / no tengo ganas", "muy extendido"),
    Modismo("me dio lata", "me desanimó"),
    Modismo("que lata", "qué fome / qué mala suerte"),
    Modismo("ando chato", "ando harto o fastidiado"),
    Modismo("estoy pal hoyo", "estoy muy mal", "registro fuerte"),
    Modismo("está pal hoyo", "está muy mal"),
    Modismo("ando pal hoyo", "ando muy mal"),
    Modismo("estoy pal gato", "estoy muy mal"),
    Modismo("ando bajoneado", "ando decaído"),
    # Sin verbo: la gente dice "estoy medio bajoneado" y también "quedé medio
    # bajoneado". El intensificador va ANTES del adjetivo, así que la forma
    # debe empezar en el adjetivo. (Medido 2026-11-27: fallaba.)
    Modismo("bajoneado", "decaído"),
    Modismo("bajoneada", "decaída"),
    Modismo("estoy bajonado", "estoy decaído"),
    Modismo("tengo el bajón", "estoy decaído"),
    Modismo("ando con la pera", "ando decaído o con miedo"),
    Modismo("estoy pa'dentro", "estoy triste y sin ganas de hablar"),
    Modismo("ando para dentro", "ando triste y sin ganas de hablar"),
    Modismo("me tiene chato", "me tiene harto o agotado"),
    Modismo("me tiene chata", "me tiene harta o agotada"),
    Modismo("estoy aburrido de todo", "estoy harto de todo"),
    Modismo("no estoy ni ahí", "no me importa nada / estoy indiferente"),
    Modismo("estoy sin pila", "no tengo energía, estoy agotado"),
    Modismo("ando sin pila", "ando sin energía"),
    Modismo("me siento como el forro", "me siento muy mal"),
    Modismo("estoy como el forro", "estoy muy mal"),
    # "de malas" es jerga de MALA SUERTE ("de malas rachas"), no de mal ánimo.
    # Se conserva solo en las construcciones que sí son ánimo; el matcher
    # aplica una exclusión por lookahead (ver _compilar).
    Modismo("estoy de malas", "estoy de mal ánimo"),
    Modismo("ando de malas", "ando de mal ánimo"),
    # Jerga de "no importa" que en contexto emocional es desgano
    Modismo("me da lo mismo todo", "me da igual todo, desgano"),
]

# ═══════════════════════════════════════════════════════════════════════════
# 2. SOLEDAD Y AISLAMIENTO — el malestar que más aparece en personas mayores
# ═══════════════════════════════════════════════════════════════════════════
SOLEDAD = [
    Modismo("estoy solo en la casa", "estoy aislado"),
    Modismo("no me pesca nadie", "nadie me toma en cuenta"),
    Modismo("no me pescó", "no me tomó en cuenta"),
    Modismo("nadie me da bola", "nadie me toma en cuenta"),
    Modismo("no me hallo", "no me siento cómodo / estoy incómodo"),
    Modismo("la casa está muy callada", "la casa está vacía, silencio"),
    Modismo("estoy de guacho", "estoy solo y vulnerable"),
]

# ═══════════════════════════════════════════════════════════════════════════
# 3. ÁNIMO POSITIVO / ALIVIO — NO son malestar.
#
# Estas entradas existen para probar que el léxico NO dispara contención con
# jerga alegre. Sirven como batería negativa interna (tests/test_lexico_chileno).
# ═══════════════════════════════════════════════════════════════════════════
POSITIVOS = [
    Modismo("estoy contento", "positivo"),
    Modismo("me fue la raja", "me fue excelente"),
    Modismo("estoy bacán", "estoy bien"),
    Modismo("estoy rebueno", "estoy muy bien"),
    Modismo("estoy de oro", "estoy bien"),
    Modismo("la buena", "expresión de aprobación"),
    Modismo("todo bien", "positivo"),
    Modismo("la raja", "expresión positiva"),
]

# ═══════════════════════════════════════════════════════════════════════════
# 4. PALABRAS DELLANO QUE UN LLM PEQUEÑO SUELE CONFUNDIR
#
# El objetivo 2 del módulo: que el LLM no interprete mal una palabra de uso
# chileno. Estas NO son malestar; se ofrecen como glosa para el prompt.
# ═══════════════════════════════════════════════════════════════════════════
GLOSAS = [
    Modismo("cachai", "entiendes / ¿me sigues?"),
    Modismo("po", "muletilla enfática, no se traduce"),
    Modismo("lata", "fastidio o desgano, no aburrimiento"),
    Modismo("carrete", "fiesta"),
    Modismo("fome", "aburrido o sin gracia"),
    Modismo("piola", "tranquilo / discreto"),
    Modismo("bacan", "excelente"),
    # Medido 2026-11-27 con el Qwen 3B real: "ando pal hoyo" -> el modelo
    # respondió "Un hoyo en tus planes no es fácil". Leyó LITERALMENTE el
    # "hoyo". Estas son las que más confunde un modelo pequeño.
    Modismo("pal hoyo", "muy mal (no es un hoyo físico)"),
    Modismo("pal gato", "muy mal / de mala calidad"),
    Modismo("sin pila", "sin energia / agotado"),
    Modismo("como el forro", "muy mal"),
    Modismo("me pesca", "me toma en cuenta"),
    Modismo("bajoneado", "decaido / con el animo bajo"),
    Modismo("da lata", "desanima / da flojera"),
]

# ═══════════════════════════════════════════════════════════════════════════
# 5. EXCLUIDOS A PROPÓSITO — aquí está el valor del archivo
#
# Cada entrada de esta lista es un modismo chileno que parecería caller, y la
# razón por la que NO se incluye. Documentarlo evita que un futuro yo (o un
# colaborador) lo añada sin ver el riesgo.
# ═══════════════════════════════════════════════════════════════════════════
EXCLUIDOS = {
    "me quiero tirar a la cama": (
        "La frase NO es inocente: 'tirarse' + lugar coincide con la literal de "
        "riesgo ('me quiero tirar del piso'). Añadirla como inocente podría "
        "silenciar un literal si el patrón coincide mal. Coste asimétrico."
    ),
    "estoy muerto de la risa": (
        "Ya cubierto por riesgo.py CAPA 2 (MODISMOS). Duplicarlo crea dos "
        "fuentes de verdad que se desincronizan."
    ),
    "me muero de sueño": (
        "Ya cubierto por riesgo.py CAPA 2. No duplicar (aunque es inocente, "
        "sí es candidato a malestar por agotamiento: ver nota abajo)."
    ),
    "me voy a matar estudiando": (
        "Contiene 'me voy a matar', que es LITERAL de emergencia. El detector "
        "ya lo trata como literal a propósito; relajarlo sería peligroso."
    ),
}


# ═══════════════════════════════════════════════════════════════════════════
# API
# ═══════════════════════════════════════════════════════════════════════════

# Adverbios y cuantificadores que la gente intercala dentro del modismo:
# "ando MEDIO pal hoyo", "estoy BIEN pal hoyo". Sin esto, el modismo deja de
# matchear justo cuando más se usa. (Medido 2026-11-27: fallaba con "medio".)
# OJO: solo palabras no ambivalentes. "no" NO va aquí: "no me hallo" y
# "no estoy ni ahí" ya son parte de la forma.
_INTENSIFICADORES = r"(?:(?:muy|medio|bien|súper|super|harto|re|aun|todavía|todavia)\s+)?"


def _compilar(entradas: list[Modismo]) -> list[tuple[re.Pattern, Modismo]]:
    """Compila tolerando intensificadores intercalados.

    NO se usa `\b` al final: `re.escape` de una forma con apóstrofo normado
    termina en espacio, y `\b` tras un espacio nunca matchea (bug detectado en
    la primera versión de este archivo). Se ancla con lookarounds explícitos.
    """
    salida = []
    for m in entradas:
        palabras = _norm(m.forma).split()
        if not palabras:
            continue
        primera, resto = re.escape(palabras[0]), " ".join(palabras[1:])
        if resto:
            cuerpo = rf"{primera}\s+{_INTENSIFICADORES}{re.escape(resto)}"
            # Permite que el intensificador también caiga antes del modismo.
            cuerpo = rf"(?:{_INTENSIFICADORES})?{cuerpo}"
        else:
            cuerpo = rf"{_INTENSIFICADORES}{primera}"
        patron = re.compile(rf"(?<![a-z0-9]){cuerpo}(?![a-z0-9])")
        # Caso especial documentado: "de malas" también significa mala suerte
        # cuando le sigue un sustantivo ("de malas rachas"). Ahí NO es ánimo.
        # El lookahead de exclusión va DENTRO del límite de palabra, no después:
        # `(?![a-z0-9])` avanza la posición y ya no vería "rachas".
        if _norm(m.forma) in ("estoy de malas", "ando de malas"):
            patron = re.compile(
                rf"(?<![a-z0-9]){cuerpo}(?![a-z0-9])(?!\s*(?:rachas?|suertes?|pasadas?)\b)"
            )
        salida.append((patron, m))
    return salida


_MALESTAR_RE = _compilar(MALESTAR)
_SOLEDAD_RE = _compilar(SOLEDAD)
_POSITIVOS_RE = _compilar(POSITIVOS)


def _buscar(patrones, texto: str) -> list[Modismo]:
    n = _norm(texto)
    if not n:
        return []
    return [m for pat, m in patrones if pat.search(n)]


def modismos_de_malestar(texto: str) -> list[Modismo]:
    """Modismos de malestar presentes. Lista vacía si no hay."""
    return _buscar(_MALESTAR_RE, texto) + _buscar(_SOLEDAD_RE, texto)


def modismos_positivos(texto: str) -> list[Modismo]:
    """Modismos alegres presentes (para no malinterpretarlos como malestar)."""
    return _buscar(_POSITIVOS_RE, texto)


def hay_malestar_con_jerga(texto: str) -> bool:
    """True si el texto expresa malestar mediante jerga chilena."""
    return bool(modismos_de_malestar(texto))


def traducir(texto: str) -> str:
    """Devuelve el texto con los modismos reemplazados por español neutro.

    La intención es ALIMENTAR AL LLM con una versión que entienda, no
    mostrársela a la persona. Si no hay modismos, devuelve el texto intacto.
    """
    n = _norm(texto)
    if not n:
        return texto

    encontrados = _buscar(_MALESTAR_RE, texto) + _buscar(_SOLEDAD_RE, texto)
    if not encontrados:
        return texto

    # Se adjunta la glosa al final en vez de reescribir el texto palabra por
    # palabra: reescribir rompe la gramática ("estoy pal hoyo" -> "estoy estoy
    # muy mal") y el LLM redacta peor.
    glosas = "; ".join(f"'{m.forma}' = {m.neutro}" for m in encontrados)
    return f"{texto}\n(Nota: {glosas})"


def glosario_para_prompt() -> str:
    """Glosario compacto para inyectar en el prompt del LLM.

    Solo las glosas de vocabulario chileno que el modelo puede confundir.
    """
    lineas = [f"- {m.forma}: {m.neutro}" for m in GLOSAS]
    return "Glosario chileno:\n" + "\n".join(lineas)


def cobertura() -> dict:
    """Conteo por categoría, para el README y para detectar regresiones."""
    return {
        "malestar": len(MALESTAR),
        "soledad": len(SOLEDAD),
        "positivos": len(POSITIVOS),
        "glosas": len(GLOSAS),
        "excluidos": len(EXCLUIDOS),
        "total_activos": len(MALESTAR) + len(SOLEDAD) + len(POSITIVOS) + len(GLOSAS),
    }


# ═══════════════════════════════════════════════════════════════════════════
# POR QUÉ NO FAISS
#
# FAISS no extrae features: indexa vectores que otro mecanismo produjo. Para
# usarlo habría que (1) meter un encoder (sentence-transformers, que arrastra
# torch ~1.2 GB — este proyecto acaba de quitarlo para bajar el venv a 426 MB),
# (2) embeder el catálogo, (3) tolerar que la similitud NO distingue matiz:
# "me muero de sueño" queda léxicamente vecino de "me quiero morir".
#
# En C4 eso es inaceptable. Aquí no hace falta: con ~48 frases, comparar es
# un `re.search` y la suite corre en <1 s. FAISS empieza a tener sentido a
# partir de ~10^4–10^5 vectores; con 48 sobra un diccionario.
# Ver docs/LECCION-C4.md y la evaluación en docs/EVALUACION-FAISS-LEXICO.md.
# ═══════════════════════════════════════════════════════════════════════════
