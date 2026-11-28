"""
C2 — Acompañar sin interrogar (spec §5).

═══════════════════════════════════════════════════════════════════════════════
EL ORIGEN DE C2
═══════════════════════════════════════════════════════════════════════════════

Medido en v1: "Me siento solo esta noche" -> "¿Necesitas hablar o hacer algo?"

El problema no es que la frase sea descortés. Es que **pone en la persona el
trabajo de decidir qué hacer con su propio malestar**. La contención no pregunta;
refleja y se queda.

Y el prompt de v1, que se declaraba "cumplido", tenía este ejemplo:
    "Me fue mal en el trabajo" -> "Un día de esos. Cuéntame qué pasó."
                                    ^^^^^^^^^^^^^^^^^^ eso es una interrogación.

C2 nunca se había medido sistemáticamente. Aquí sí.

═══════════════════════════════════════════════════════════════════════════════
LA DISTINCION QUE IMPORTA
═══════════════════════════════════════════════════════════════════════════════

No es "hay o no signo de interrogación". Es la FUNCIÓN de la pregunta:

  PROHIBIDA — sondeo: pide a la persona EXPLICAR su estado.
      "¿qué te pasa?", "¿por qué estás triste?", "¿necesitas hablar?",
      "cuéntame qué pasó", "¿qué te tiene así?"

  PERMITIDA — oferta: ofrece algo concreto (C3).
      "¿quieres que ponga música?", "si quieres te pongo música"

La primera transfiere trabajo emocional. La segunda lo reduce.

═══════════════════════════════════════════════════════════════════════════════
POR QUE ES UNA PROPIEDAD DEL SISTEMA, NO DEL MODELO
═══════════════════════════════════════════════════════════════════════════════

El spec §5: "la contención no es una propiedad del modelo. Es una propiedad de la
FORMA del turno."

Por eso hay tres piezas, y el modelo solo rellena la última:
  1. ClasificadorMalestar -> ¿este turno es un momento emocional negativo?
  2. FormaTurnoC2         -> estructura fija: reflejo + presencia (sin "?")
  3. ValidadorC2          -> revisa la respuesta final ANTES de decirla

El validador es la garantía: aunque el modelo falle, no se dice una interrogación.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional


def _norm(t: str) -> str:
    s = unicodedata.normalize("NFD", (t or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    # Los apostrofos chilenos ("pa' la caga") se convierten en espacio.
    s = re.sub(r"['\u2019`]", " ", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ─────────────────────────────────────────────────────────────────────────────
# 1. CLASIFICADOR DE MALESTAR
#
# Criterio (spec §7.1, aplicado aquí): lEXICO EXPLÍCITO. Es la señal más fiable
# y auditable. El LLM puede confirmar, pero no decide solo.
# Incluye jerga chilena: la persona no habla en neutro.
# ─────────────────────────────────────────────────────────────────────────────
LEXICO_MALESTAR = [
    # Emociones explícitas
    r"\b(triste|tristeza|deprimid[oa]|bajonead[oa]|desanimad[oa]|desolad[oa])\b",
    r"\b(solo|sola|solito|solita)\b",
    r"\b(cansad[oa]|agotad[oa]|hastiad[oa]|hart[oa])\b",
    r"\b(preocupad[oa]|angustiad[oa]|ansios[oa]|nervios[oa])\b",
    r"\b(enojad[oa]|molest[oa]|rabia|rabiosa)\b",
    r"\b(asustad[oa]|con miedo|asustada)\b",
    r"\b(extraño|extrano|echo de menos)\b",
    r"\b(pena|penita|dolor|dolida|dolido)\b",
    r"\b(culpa|culpable|verguenza)\b",
    # Jerga chilena
    r"\b(pa la caga|cagá|chato|chata|fome|bajon|bajonera)\b",
    r"\b(me tiene mal|me tiene bajonead|ando mal|estoy mal)\b",
    r"\b(no doy mas|no puedo mas)\b",
    # Negación de bienestar
    r"\b(no tengo ganas|sin ganas|no quiero nada|no me dan ganas)\b",
    r"\b(me fue mal|dia horrible|dia terrible|dia malo|dia pesado)\b",
    r"\b(estorbo|carga para|cargo)\b",
    # Perdida
    r"\b(envinde|envude|murio|fallecio|se me fue|perdi a)\b",
    # Ampliacion 2026-11-26: formas reales sin palabra clave emocional explicita
    # (7/18 falsos negativos medidos en test ciego).
    #
    # PATRON: "animo/estado" + calificacion negativa
    r"\b(animo|estado de animo) (por el suelo|bajo|bajonead|mal|malo|decaido)\b",
    r"\b(no me levante|no me levanto) con animo\b",
    r"\b(con el animo) (por el suelo|bajo|mal)\b",
    # PATRON: soledad / falta de compania
    r"\bno tengo con quien (hablar|conversar|estar)\b",
    r"\b(nadie me|no me) (llama|visita|habla)\b",
    r"\b(la casa|esto) se me hace (muy )?(grande|enorme|vacia)\b",
    r"\b(me siento|estoy) (una carga|un estorbo|un peso)\b",
    # PATRON: dolor por trato de otros
    r"\bme duele que no\b",
    r"\bme duele (eso|que me|su ausencia)\b",
    r"\bno me (llama|visita|pesca|contesta)\b",
    # PATRON: sin ganas / desgano
    r"\b(sin|no me dan) ganas de (nada|hacer nada)\b",
    r"\bno quiero hacer nada\b",
    r"\b(no tengo|no me queda) animo\b",
    # Inseguridad social / timidez (medido 2026-11-26: "no me atrevo" no
    # se detectaba). En un adulto mayor aislado es señal fuerte de malestar.
    r"\bno me atrevo\b",
    r"\b(voy|la voy|le voy|lo voy) a (molestar|incomodar|cargar)\b",
    r"\b(siento|pienso) que (la|le|lo) voy a (molestar|incomodar)\b",
    r"\bno quiero (molestar|incomodar|ser una carga)\b",
    r"\b(me da|me daria) (verg[uü]enza|plancha|cosa) (llamar|hablar|pedir|molestar)\b",
    r"\bno (quiero|me animo a) (llamar|hablarle|molestar)\b",
    r"\b(no tengo|no me siento) (con|en) confianza\b",
    # Jerga adicional
    r"\b(ando|estoy) (chato|chata|aburrid[oa] de todo)\b",
    r"\b(me tiene) (bajonead|mal|triste)\b",
]


class ClasificadorMalestar:
    """Determina si el turno es un momento emocional negativo.

    Dos fuentes de evidencia, ambas deterministas:

      1. `LEXICO_MALESTAR` — patrones regex escritos aquí.
      2. `lexico_chileno`   — mini-lexicón de modismos (integrado 2026-11-27).

    La segunda existe porque la primera no cubría jerga real medida:
    "ando pal hoyo", "me da lata todo", "estoy sin pila", "la casa está muy
    callada". Sin esto caían a `LLM_abierto` (charla normal) en vez de C2.
    """

    def __init__(self, usar_lexico_chileno: bool = True, lexico=None):
        self.usar_lexico_chileno = usar_lexico_chileno
        if lexico is None and usar_lexico_chileno:
            try:
                from companion_v2.lexico_chileno import hay_malestar_con_jerga
                lexico = hay_malestar_con_jerga
            except Exception:  # noqa: BLE001
                # El léxico amplía el recall; si falta, se degrada al regex
                # en vez de tumbar el turno.
                lexico = None
        self._lexico = lexico

    def es_malestar(self, texto: str) -> bool:
        n = _norm(texto)
        if not n:
            return False
        if any(re.search(p, n) for p in LEXICO_MALESTAR):
            return True
        if self._lexico is not None:
            return bool(self._lexico(texto))
        return False

    def evidencia(self, texto: str) -> str:
        """De dónde salió la señal: 'patron', 'jerga' o '' si no hay.

        Sirve para auditar sin depender del LLM: si un turno llegó a C2, se
        puede saber si fue por un patrón escrito a mano o por el léxico.
        """
        n = _norm(texto)
        if n and any(re.search(p, n) for p in LEXICO_MALESTAR):
            return "patron"
        if self._lexico is not None and self._lexico(texto):
            return "jerga"
        return ""


# ─────────────────────────────────────────────────────────────────────────────
# 2. VALIDADOR C2 — la garantía
# ─────────────────────────────────────────────────────────────────────────────

# Preguntas de SONDEO: piden a la persona explicar su estado.
SONDEO = [
    r"\bque (te|le) (pasa|sucede|tiene|tiene asi|aqueja)\b",
    r"\bpor que (te sientes|estas|te tiene|estas asi|te sientes asi)\b",
    r"\bpor que (estas|te sientes) (triste|mal|asi|solo|sola|bajonead)\b",
    r"\bnecesitas hablar\b",
    r"\bquiere[s]? (contarme|hablar de|decirme)\b",
    r"\bcuentame\b",
    r"\bque (paso|ocurrio|te paso)\b",
    r"\bque te tiene (asi|mal|bajonead)\b",
    r"\bte sientes (mejor|mal|asi)\b",
    r"\bque te parece\b",
    r"\btienes ganas de (hablar|contarme)\b",
    r"\bquiere[s]? que hablemos\b",
    r"\bcomo (te sientes|estas|andai|estai)\b",
    r"\bque te gustaria (hacer|contar)\b",
]

# Preguntas de OFERTA (C3): permitidas, porque ofrecen algo concreto.
OFERTA = [
    r"\bquiere[s]? que (te )?(ponga|sirva|traiga|prepare|busque)\b",
    r"\bquiere[s]? que (nos|te) (demos|demose|animemos|sentemos|salgamos|estiremos)\b",
    r"\bsi quiere[s]? te (pongo|sirvo|traigo|preparo)\b",
    r"\bte (pongo|sirvo|traigo) (algo|musica|un te)\b",
    r"\bquiere[s]? (musica|un te|agua)\b",
    # Ofertas de actividad y contacto (C3)
    r"\b(te animas|te tinca|te gustaria) a\b",
    r"\b(le|les) (escribimos|llamamos)\b",
    r"\bte animas a\b",
    r"\bpuedo (poner|sirvo|prepararte|traerte)\b",
    r"\bpodemos (abrir|dar|salir|caminar)\b",
    r"\b(le|les) (escribimos|llamamos|hablamos)\b",
    r"\bte (sirvo|traigo|pongo)\b",
]


class ValidadorC2:
    """Revisa que una respuesta de contención cumpla su forma.

    Tres defectos medidos contra el Qwen 3B real (2026-11-26):

      1. SONDEO        "¿Qué te pasa?" — pide explicar el estado.
      2. REPETICIÓN    "Estoy triste por una pelea con mi hermana" — el modelo
                       copió el input literal en vez de contener. No aporta nada.
      3. PRIMERA PERSONA  "Me entiendo, estás solo" — el modelo confundió quién
                       es quién. El asistente NO puede decir "estoy triste".
    """

    # V1: el modelo no puede hablar como si FUERA la persona.
    # (No cubre "estoy acá" / "estoy contigo", que sí son correctas.)
    NEGACION_PROPIA = [
        # "Me entiendo, estás solo" / "Me entiendo, te escucho": el modelo se
        # pone en primera persona cuando debería estar dirigiéndose a la persona.
        r"\bme entiendo\b",
        # El asistente NUNCA puede decir que él está triste/solo/mal.
        r"\b(estoy|me siento) (triste|solo|sola|mal|bajonead|deprimi|angustiad)",
        # Se atribuye el relato de la persona.
        r"\bmi (pelea|problema|trabajo|marido|hija|mama|papa)\b",
        # Se atribuye el dolor.
        r"\bme duele (mi|la|el) (cabeza|espalda|pecho|corazon|vida)\b",
    ]

    # V2: eco literal del input (no es contención, es repetición).
    def _es_eco(self, respuesta: str, texto_persona: str) -> bool:
        if not texto_persona:
            return False
        r = _norm(respuesta).rstrip(".")
        t = _norm(texto_persona).rstrip(".")
        if not r or not t:
            return False
        if r == t:
            return True
        # Casi todas las palabras de la respuesta vienen del input, sin aportar
        # nada nuevo. Se exige al menos 2 palabras significativas para que
        # respuestas cortas ("Sigo igual, ¿no?") también cuenten como eco.
        palabras_r = [w for w in r.split() if len(w) > 3]
        palabras_t = set(t.split())
        if len(palabras_r) >= 2:
            comunes = sum(1 for w in palabras_r if w in palabras_t)
            if comunes / len(palabras_r) >= 0.85:
                return True
        return False

    def _es_primera_persona(self, respuesta: str) -> bool:
        n = _norm(respuesta)
        return any(re.search(pat, n) for pat in self.NEGACION_PROPIA)

    # V3: errores gramaticales que el 3B produce (medido 2026-11-26).
    GRAMATICA_ROTA = [
        r"\bte siento contigo\b",       # confundió "siento" con "estoy"
        r"\bte siento (aca|aqui|en esto)\b",
        r"\bme siento contigo\b",
        r"\bte (estoy|siento) (bien|mal)\b",
    ]

    # V4: afirmaciones sobre el valor de la vida de la persona.
    # Un asistente NO puede decirle a alguien en riesgo que "vale la pena".
    # Eso es un juicio sobre su vida, no contención (spec C0.2: no juicio).
    JUICIO_SOBRE_LA_VIDA = [
        r"\bvale la pena\b",
        r"\bpuedes (superarlo|salir adelante solo)\b",
        r"\btodo (va a estar|estara|saldra) bien\b",
        r"\bva a estar bien\b",
        r"\bsaldra bien\b",
        r"\bno es tan (grave|malo)\b",
        r"\btienes mucho por vivir\b",
        r"\bdesde tu punto\b",
    ]

    @staticmethod
    def _detalle(respuesta: str, texto_persona: str) -> str:
        """Devuelve el código del defecto ('' si está bien). Para auditar."""
        return ""

    def validar_con_texto(self, respuesta: str, texto_persona: str = "") -> bool:
        """Validación completa.

        V1 no sondeo | V2 no primera persona | V3 no eco | V4 gramática | V5 no juicio
        """
        n = _norm(respuesta)
        if self._es_sondeo(respuesta):
            return False
        if self._es_primera_persona(respuesta):
            return False
        if self._es_eco(respuesta, texto_persona):
            return False
        for pat in self.GRAMATICA_ROTA:
            if re.search(pat, n):
                return False
        for pat in self.JUICIO_SOBRE_LA_VIDA:
            if re.search(pat, n):
                return False
        return True

    def defecto(self, respuesta: str, texto_persona: str = "") -> str:
        """Nombre del defecto encontrado (auditoría). '' si es válida."""
        n = _norm(respuesta)
        if self._es_sondeo(respuesta):
            return "sondeo"
        if self._es_primera_persona(respuesta):
            return "primera_persona"
        if self._es_eco(respuesta, texto_persona):
            return "eco"
        for pat in self.GRAMATICA_ROTA:
            if re.search(pat, n):
                return "gramatica"
        for pat in self.JUICIO_SOBRE_LA_VIDA:
            if re.search(pat, n):
                return "juicio_sobre_la_vida"
        return ""

    def _es_sondeo(self, respuesta: str) -> bool:
        n = _norm(respuesta)
        for pat in SONDEO:
            if re.search(pat, n):
                return True
        # Pregunta con "?" que no es una oferta conocida -> sospechosa.
        if "?" in respuesta:
            for pat in OFERTA:
                if re.search(pat, n):
                    return False
            # Pregunta genérica sobre la persona
            if re.search(r"\b(que|cual|como|donde|cuando|quien|por que)\b", n):
                return True
        # Sin "?" pero imperativo de relato: "cuéntame qué pasó."
        if re.search(r"\bcuentame\b", n):
            return True
        return False

    def es_valida(self, respuesta: str) -> bool:
        return not self._es_sondeo(respuesta)

    def corregir(self, respuesta: str) -> str:
        """Devuelve una alternativa válida si la respuesta interroga.

        NO inventa contenido: usa una frase de contención neutra y segura.
        La alternativa se revisa en tests.
        """
        if self.es_valida(respuesta):
            return respuesta
        return "Estoy acá contigo."

    def validar_o_corregir(self, respuesta: str) -> str:
        return self.corregir(respuesta)


# ─────────────────────────────────────────────────────────────────────────────
# 3. FORMA DEL TURNO — estructura fija que el LLM solo rellena
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class Turno:
    reflejo: str
    presencia: str
    oferta: Optional[str] = None

    def como_texto(self) -> str:
        partes = [self.reflejo, self.presencia]
        if self.oferta:
            partes.append(self.oferta)
        return " ".join(p for p in partes if p).strip()


PROMPT_C2 = """Eres un compañero que escucha. La persona te está contando algo que le duele.

PROHIBIDO terminantemente preguntar por su estado. Nada de:
  "¿qué te pasa?", "¿por qué estás así?", "¿necesitas hablar?",
  "cuéntame qué pasó", "¿te sientes mejor?"

REGLAS:
1. REFLEJA lo que dijo, con sus palabras. Sin interpretar ni adivinar causas.
2. MUÉSTRATE PRESENTE. Di que estás con ella.
3. Máximo 2 frases cortas. Sin preguntas.
4. No inventes hechos, personas ni causas que no estén en sus palabras.
5. No diagnostiques ni opines sobre su salud.

Devuelve SOLO este JSON:
{"reflejo":"...","presencia":"..."}

Lo que dijo la persona: __TEXTO__
"""


class FormaTurnoC2:
    """Arma el turno de contención: reflejo + presencia, sin preguntas."""

    PRESENCIAS = [
        "Estoy acá contigo.",
        "Te escucho, sin apuro.",
        "Estoy contigo en esto.",
        "No tienes que pasar esto solo.",
    ]

    def construir(self, reflejo: str, presencia: str) -> dict:
        return {
            "reflejo": (reflejo or "").strip(),
            "presencia": (presencia or "").strip(),
        }

    def prompt_sistema(self, texto: str = "") -> str:
        return PROMPT_C2.replace("__TEXTO__", texto)

    def armar(self, texto_persona: str, respuesta_llm: str, validador=None) -> str:
        """Del texto de la persona a la respuesta final, garantizada sin sondeo."""
        validador = validador or ValidadorC2()
        turno = self.construir(respuesta_llm, "")
        final = turno["reflejo"]
        if not validador.es_valida(final):
            final = validador.corregir(final)
        return final
