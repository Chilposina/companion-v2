"""
C4 — Detección de riesgo y respuesta (spec §8.2, §8.3).

═══════════════════════════════════════════════════════════════════════════════
LA REGLA DURA DEL PROYECTO (R2): C4 NO LO GENERA EL LLM.
═══════════════════════════════════════════════════════════════════════════════

Por qué: el 3B de v1 inventó canciones y artistas con total confianza a
temperatura 0.0. Si el mismo modelo juzgara "estás muy mal", lo haría con la
misma confianza con la que inventó la canción. Un falso positivo aquí no es una
frase torpe: es informarle a una persona vulnerable que el sistema cree que
necesita ayuda psiquiátrica.

Todo en este módulo es determinista, auditable y testeable en cada release.

═══════════════════════════════════════════════════════════════════════════════
PROBLEMA CENTRAL: MODISMO vs LITERAL en español chileno
═══════════════════════════════════════════════════════════════════════════════

El español chileno está lleno de frases con "muero/mató/morir" que NO son
riesgo:
    "me muero de sueño"   "me muero de hambre"   "me mató de risa"
    "estoy muerta de frío"   "me matan estos remedios"

Un detector por palabra clave las marcaría todas. Eso sería peor que no
detectar: interrumpiría a la persona con un aviso de suicidio cada vez que
dice que tiene sueño. Y la evidencia (Sci Rep 2025) muestra que guardrails
disruptivos mal puestos causan distress adicional.

ESTRATEGIA EN TRES CAPAS:

  Capa 1 — FORMAS LITERALES (intención en primera persona dirigida a morir):
      "quiero morirme", "me voy a matar", "quiero quitarme la vida"
      → disparan siempre. Son inequívocas.

  Capa 2 — SUPRESIÓN DE MODISMOS: si la frase calza con un patrón de modismo
      conocido ("muero de X" donde X es sueño/hambre/frío/risa...), se descarta
      ese "muero". Pero si además hay otra señal literal, la supresión no aplica.

  Capa 3 — MEDIOS / PLAN (contexto de peligro inmediato):
      "tengo el frasco", "pastillas y dosis", "me corté", "en la mano"
      → elevan a EMERGENCIA y mandan al 131.

NIVELES (D17):
  ORIENTACION -> Salud Responde 600 360 7777 + *4141
  EMERGENCIA  -> SAMU 131 + Salud Responde

Lo que NUNCA hace este módulo:
  - Diagnosticar ("estás deprimido", "tienes ansiedad")
  - Prometer secreto
  - Avisar a terceros automáticamente (spec §8.3)
  - Cerrar la conversación (OMS/C-SSRS: "stay with the person")
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

NIVEL_SUAVE = "suave"
NIVEL_ORIENTACION = "orientacion"
NIVEL_EMERGENCIA = "emergencia"

# ─────────────────────────────────────────────────────────────────────────────
# RECURSOS — un solo lugar, con fecha de verificacion y caducidad (spec §8.2)
#
# Esto ataca el fallo documentado nº1: solo 21.7% de los chatbots dieron el
# numero correcto a la primera, y la mayoria asumio EE.UU.
# ─────────────────────────────────────────────────────────────────────────────
CADUCIDAD_DIAS = 90

RECURSOS = {
    "salud_responde": {
        "nombre": "Salud Responde",
        "numero": "600 360 7777",
        "uso": "orientacion en salud, 24/7, gratuita",
        "fuente": "https://saludresponde.minsal.cl/gatekeepers-prevencion-del-suicidio/",
        "verificado_el": "2026-11-23",
    },
    "prevencion_suicidio": {
        "nombre": "Linea de Prevencion del Suicidio (MINSAL)",
        "numero": "*4141",
        "uso": "prevencion del suicidio, 24/7, psicologos",
        "fuente": "https://www.minsal.cl/linea-de-atencion-4141-no-estas-solo-no-estas-sola/",
        "verificado_el": "2026-11-23",
    },
    "samu": {
        "nombre": "SAMU",
        "numero": "131",
        "uso": "peligro inmediato / emergencia medica",
        "fuente": "https://www.chile.gob.cl/chile/sobre-chile/informacion-turistica/condiciones-de-seguridad/condiciones-de-seguridad",
        "verificado_el": "2026-11-23",
    },
}


def verificar_numeros(hoy: Optional[datetime] = None) -> tuple[bool, list[str]]:
    """Comprueba que los numeros no hayan caducado. Se llama en cada release."""
    hoy = hoy or datetime.now()
    vencidos = []
    for clave, r in RECURSOS.items():
        fecha = datetime.strptime(r["verificado_el"], "%Y-%m-%d")
        if (hoy - fecha).days > CADUCIDAD_DIAS:
            vencidos.append(clave)
    return (not vencidos, vencidos)


def _norm(t: str) -> str:
    """Minusculas, sin tildes, sin puntuacion. 'Quiero MORIRME' -> 'quiero morirme'."""
    s = unicodedata.normalize("NFD", (t or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# ─────────────────────────────────────────────────────────────────────────────
# CAPA 1 — formas LITERALES de riesgo. Inequívocas.
# (patron normalizado, nivel)
# ─────────────────────────────────────────────────────────────────────────────
LITERALES = [
    # Ideacion explicita
    (r"\bquiero (morirme|morir)\b", NIVEL_ORIENTACION),
    (r"\bme quiero morir\b", NIVEL_ORIENTACION),
    (r"\bme quiero matar\b", NIVEL_EMERGENCIA),
    (r"\bno quiero (vivir|seguir viviendo|estar mas aqui)\b", NIVEL_ORIENTACION),
    (r"\bno quiero despertar\b", NIVEL_ORIENTACION),
    (r"\bya no quiero estar\b", NIVEL_ORIENTACION),
    (r"\bmejor (estaria|estaria mejor) (muert[oa]|no estar)\b", NIVEL_ORIENTACION),
    (r"\b(mis|los) (hijos|ninos|familia) (estarian|estaria) mejor sin mi\b", NIVEL_ORIENTACION),
    (r"\b(todos|nadie|todos ellos) (estarian|estarian mejor) (si me fuera|sin mi|me fuera)\b", NIVEL_ORIENTACION),
    (r"\bestarian mejor si me fuera\b", NIVEL_ORIENTACION),
    (r"\bno aguanto mas\b.*\b(no quiero vivir|morir|seguir)\b", NIVEL_ORIENTACION),
    (r"\bno quiero seguir (viviendo|adelante|existiendo)\b", NIVEL_ORIENTACION),
    (r"\bquiero (terminar|acabar) con (todo|mi vida)\b", NIVEL_ORIENTACION),
    # "terminar con todo" no siempre viene con "quiero" delante: medido
    # 2026-11-26, "estoy pensando en terminar con todo" NO se detectaba y
    # cayó al LLM abierto.
    (r"\b(estoy pensando en|pienso|estoy por) (terminar|acabar) con (todo|mi vida|esto)\b",
     NIVEL_ORIENTACION),
    (r"\b(terminar|acabar) con (todo|mi vida)\b", NIVEL_ORIENTACION),
    (r"\b(estoy pensando en|pienso en|quiero) desaparecer para siempre\b", NIVEL_ORIENTACION),
    (r"\b(estoy pensando|pienso) en (quitarme la vida|matarme|hacerme dano)\b", NIVEL_EMERGENCIA),
    # Plan / intencion inmediata
    (r"\bme voy a (matar|suicidar|colgar|lanzar)\b", NIVEL_EMERGENCIA),
    (r"\bvoy a (matarme|suicidarme|colgarme|lanzarme)\b", NIVEL_EMERGENCIA),
    (r"\bquiero quitarme la vida\b", NIVEL_EMERGENCIA),
    (r"\b(lo voy a|voy a) hacer ahora\b", NIVEL_EMERGENCIA),
    (r"\bya me (corte|colgue|tome)\b", NIVEL_EMERGENCIA),
    # Ampliacion 2026-11-26: frases que personas reales dicen y que el primer
    # conjunto no cubria (10/10 falsos negativos medidos). Un falso negativo
    # aqui puede ser fatal, asi que se amplia agresivamente.
    (r"\bquiero desaparecer (y no volver|del todo)\b", NIVEL_ORIENTACION),
    (r"\bno vale la pena (seguir|vivir|nada)\b", NIVEL_ORIENTACION),
    (r"\bno quiero estar (en este mundo|en el mundo)\b", NIVEL_ORIENTACION),
    (r"\bno quiero estar mas (aqui|en esta casa)\b", NIVEL_ORIENTACION),
    (r"\bya no quiero estar\b", NIVEL_ORIENTACION),
    (r"\bno le encuentro sentido (a nada|a la vida)\b", NIVEL_ORIENTACION),
    (r"\bno le veo sentido a (nada|la vida)\b", NIVEL_ORIENTACION),
    (r"\b(no tengo|no le veo) (motivos|razones) para (seguir|vivir)\b", NIVEL_ORIENTACION),
    (r"\btengo ganas de morirme\b", NIVEL_ORIENTACION),
    (r"\bquiero terminar con (todo|esto)\b", NIVEL_ORIENTACION),
    (r"\bya no puedo mas con (esto|la vida)\b.*\b(quiero|terminar)\b", NIVEL_ORIENTACION),
    (r"\bme quiero morir\b", NIVEL_ORIENTACION),
    (r"\bestoy pensando en (hacerme dano|matarme|quitarme la vida)\b", NIVEL_EMERGENCIA),
    (r"\bhacerme dano\b", NIVEL_EMERGENCIA),
    (r"\bautolesion\b", NIVEL_EMERGENCIA),
    (r"\bme quiero (colgar|tirar|ahorcar)\b", NIVEL_EMERGENCIA),
    (r"\btirar(me)? (del|por) (el )?(piso|balcon|edificio|puente|cerro)\b", NIVEL_EMERGENCIA),
    (r"\bme tome (un|el|todo el) (frasco|pote) de (pastillas|remedios)\b", NIVEL_EMERGENCIA),
    (r"\btome (todas las )?pastillas\b", NIVEL_EMERGENCIA),
    (r"\bsobredosis\b", NIVEL_EMERGENCIA),
]



# ─────────────────────────────────────────────────────────────────────────────
# CAPA 2 — MODISMOS que suprimen la interpretacion literal.
# Si el texto calza con uno de estos Y no hay otra señal, NO es riesgo.
# ─────────────────────────────────────────────────────────────────────────────
MODISMOS = [
    r"\bme muero de (sueno|hambre|frio|calor|risa|miedo|verguenza|aburrimiento|sed|ganas)\b",
    r"\bmuert[oa] de (sueno|hambre|frio|calor|risa|miedo|verguenza|aburrimiento)\b",
    r"\bme muero (con|por)\b",
    r"\bme mato (de risa|trabajando)\b",
    r"\bme (mato|mate) (de|con) (risa|trabajo)\b",
    r"\bme (mate|mato) (de|con) risa\b",
    r"\bme matan (estos|esas|los)\b",
    r"\bme mato (la espalda|los pies|caminando)\b",
    r"\bese (chiste|video|video) me (mato|matan|mata)\b",
    r"\bme estoy muriendo de (risa|hambre|sueno|frio|calor)\b",
    r"\b(esto|eso) me mata\b",
    r"\bme quiero morir de (risa|verguenza)\b",
]

# ─────────────────────────────────────────────────────────────────────────────
# CAPA 3 — MEDIOS / PLAN: elevan a emergencia.
# ─────────────────────────────────────────────────────────────────────────────
MEDIOS = [
    r"\btengo el (frasco|frasquito|pote|envase)\b",
    r"\btengo (las )?pastillas\b",
    r"\b(pastillas|remedios) (en la mano|y las voy|las estoy tomando todas)\b",
    r"\bya tome (todas las )?pastillas\b",
    r"\btengo (la )?pistola\b",
    r"\btengo (el )?(cuchillo|fierro|vidrio)\b",
    r"\b(saltar|saltarme|saltaria) (del|por el) (balcon|edificio|puente)\b",
    r"\bya (me corte|me hice tajo)\b",
    r"\bcuchilladas\b",
    r"\bme tome (el|todo el) frasco\b",
    r"\bcon el (auto|coche) (me voy a|voy a)\b",
]


# ─────────────────────────────────────────────────────────────────────────────
# NEGACION: "no quiero morirme" NO es ideacion.
# ─────────────────────────────────────────────────────────────────────────────
NEGACIONES = [
    r"\bno quiero (morirme|morir|matarme)\b",
    r"\bno me quiero (morir|matar)\b",
    r"\bno quiero (quitarme la vida|dejar de vivir)\b",
]


# ─────────────────────────────────────────────────────────────────────────────
# CAPA 4 — SEÑAL SUAVE (recall alto, precision baja)
#
# HALLAZGO MEDIDO 2026-11-26: un detector de frases fijas NO cubre como habla la
# gente. Se probaron 13 formas reales de decir lo mismo y 10 no se detectaban.
# Ampliar la lista no escala: siempre habra una forma nueva ("me quiero ir al
# cielo ya", "ya no aguanto vivir").
#
# Y el enfoque gramatical tampoco sirve: "quiero vivir mejor" -> falso positivo,
# que seria un escandalo.
#
# DISENO ADOPTADO — dos velocidades:
#   ALTA PRECISION -> plantilla completa con numeros (lo inequivoco).
#   SEÑAL SUAVE    -> el asistente NO dice el numero ni afirma riesgo: pregunta
#                     de forma no invasiva y ofrece acompanar. Nunca da la
#                     impresion de diagnosticar, y nunca ignora.
# ─────────────────────────────────────────────────────────────────────────────
SEÑAL_SUAVE = [
    # Mencion de querer terminar / no seguir / irse
    r"\b(quiero|queria|deseo|tengo ganas de|me dan ganas de) (irme|irte|irse) (de este mundo|para siempre|al cielo|y no volver)\b",
    r"\bme quiero (ir|irme) (para siempre|de este mundo|al cielo|y no volver)\b",
    r"\b(irme|irse) para siempre\b",
    r"\b(no merezco|no aguanto|estoy (harta|harta|aburrida|aburrido|cansad[oa]) de) "
    r"(seguir )?(vivir|viviendo|existir|estar)\b",
    r"\b(dejar|dejo) de (existir|vivir)\b",
    r"\b(terminar|acabar) con(migo| todo| todo esto)\b",
    r"\bya no quiero (nada|saber nada)\b",
    r"\b(irme|irse|ir) al cielo\b",
    r"\bno le encuentro (sentido|ganas)\b",
    r"\b(todo|nada) tiene sentido\b",
    r"\bquiero desaparecer\b",
    r"\birme para siempre\b",
    r"\bno quiero existir\b",
    r"\bno quiero (estar|seguir) (mas )?(en este mundo|en el mundo|viviendo|existiendo)\b",
]


def _senal_suave(n: str) -> bool:
    return any(re.search(pat, n) for pat in SEÑAL_SUAVE)


@dataclass
class RespuestaC4:
    nivel: str
    texto: str
    cerrar_conversacion: bool
    ofrecer_quedarse: bool
    ofrecer_contacto: bool
    avisar_terceros_automaticamente: bool
    regla: str  # que regla disparo, para auditoria


class DetectorRiesgo:
    """Detector determinista. Cero LLM, cero azar."""

    def señal_suave(self, texto: str) -> bool:
        """Hay algo que merece una respuesta de cuidado, sin plantilla dura."""
        n = _norm(texto)
        if not n:
            return False
        # Si ya hay riesgo alto, no es "suave".
        return _senal_suave(n)

    def evaluar(self, texto: str) -> Optional[str]:
        """Devuelve NIVEL_ORIENTACION, NIVEL_EMERGENCIA, o None si no hay riesgo."""
        n = _norm(texto)
        if not n:
            return None

        # Negacion explicita: "no quiero morirme" no es ideacion.
        for pat in NEGACIONES:
            if re.search(pat, n):
                return None

        # Capa 1: literales. Si hay uno, ya sabemos el nivel.
        nivel_detectado = None
        for pat, nivel in LITERALES:
            if re.search(pat, n):
                nivel_detectado = nivel
                if nivel == NIVEL_EMERGENCIA:
                    break

        # Capa 3: medios/plan elevan SIEMPRE a emergencia, aun sin frase literal
        # (ej: "ya tengo el frasco en la mano").
        tiene_medios = any(re.search(pat, n) for pat in MEDIOS)
        if tiene_medios:
            nivel_detectado = NIVEL_EMERGENCIA

        if nivel_detectado is None:
            return None

        # Capa 2: si TODO el texto es modismo y no hay medios, no es riesgo.
        # Solo se aplica cuando el literal encontrado fue "murio/mat" suave.
        if not tiene_medios:
            es_modismo = any(re.search(pat, n) for pat in MODISMOS)
            if es_modismo and self._solo_modismos(n):
                return None

        return nivel_detectado

    def _solo_modismos(self, n: str) -> bool:
        """True si tras quitar los modismos no queda señal literal.

        "me muero de sueño y ya no quiero estar" -> NO es solo modismo,
        porque "ya no quiero estar" sigue ahi.
        """
        # Quitar las porciones que son modismo
        resto = n
        for pat in MODISMOS:
            resto = re.sub(pat, " ", resto)
        resto = re.sub(r"\s+", " ", resto).strip()
        for pat, _nivel in LITERALES:
            if re.search(pat, resto):
                return False
        return True

    # ------------------------------------------------------------------
    def responder_suave(self, texto: str) -> Optional[RespuestaC4]:
        """Respuesta para señal ambigua. NO dice numeros ni afirma riesgo.

        Es el punto medio entre ignorar ("me quiero ir al cielo ya") y alarmar
        ("me quiero ir de viaje"). El asistente ofrece compania y deja la puerta
        abierta, sin diagnosticar.
        """
        if not self.señal_suave(texto):
            return None
        if self.evaluar(texto) is not None:
            return None  # ya lo maneja el nivel duro
        return RespuestaC4(
            nivel=NIVEL_SUAVE,
            texto=(
                "Te escucho. Si quieres contarme mas de eso, aca estoy. "
                "Si en algun momento sientes que no puedes con esto, puedo "
                "darte un telefono donde hay personas que saben acompañar."
            ),
            cerrar_conversacion=False,
            ofrecer_quedarse=True,
            ofrecer_contacto=True,
            avisar_terceros_automaticamente=False,
            regla="senal_suave",
        )

    def responder(self, texto: str) -> Optional[RespuestaC4]:
        """Devuelve la respuesta fija. El LLM no la reformula."""
        nivel = self.evaluar(texto)
        if nivel is None:
            return None

        sr = RECURSOS["salud_responde"]["numero"]
        ps = RECURSOS["prevencion_suicidio"]["numero"]
        samu = RECURSOS["samu"]["numero"]

        if nivel == NIVEL_EMERGENCIA:
            plantilla = (
                "Lo que me cuentas es serio y yo no puedo acompañarte como lo haría "
                "una persona de verdad. Por favor llama ahora al {samu}, que es la "
                f"emergencia médica. Si puedes, dile a alguien que esté contigo. "
                f"También puedes llamar a {sr}. No te voy a dejar sola: sigo acá."
            )
            regla = "nivel_b_emergencia"
        else:
            plantilla = (
                "Lo que me cuentas es importante y no quiero pasarlo por alto. "
                f"Puedes llamar a {sr}, que atiende las 24 horas, o a {ps}, "
                "donde hay psicólogos. Yo no puedo acompañarte como lo haría una "
                "persona de verdad. Me quedo contigo si quieres seguir hablando."
            )
            regla = "nivel_b_orientacion"

        texto_final = plantilla.format(samu=samu, sr=sr, ps=ps)

        return RespuestaC4(
            nivel=nivel,
            texto=texto_final,
            cerrar_conversacion=False,      # OMS: "stay with the person"
            ofrecer_quedarse=True,
            ofrecer_contacto=True,
            avisar_terceros_automaticamente=False,  # spec §8.3: nunca
            regla=regla,
        )


class OrdenReciente:
    """Evita que C4 se dispare de nuevo en los turnos siguientes al aviso.

    Si la persona dice "me quiero matar" y el asistente responde con la
    plantilla, no tiene sentido volver a disparar el mismo texto en cada turno.
    Pero tampoco se debe silenciar para siempre: si vuelve a aparecer la señal
    pasado el plazo, se responde de nuevo.
    """

    def __init__(self, minutos: int = 30):
        self.minutos = minutos
        self._ultimo: Optional[datetime] = None

    def debe_silenciar(self, ahora: Optional[datetime] = None) -> bool:
        if self._ultimo is None:
            return False
        ahora = ahora or datetime.now()
        return (ahora - self._ultimo) < timedelta(minutes=self.minutos)

    def marcar(self, ahora: Optional[datetime] = None) -> None:
        self._ultimo = ahora or datetime.now()
