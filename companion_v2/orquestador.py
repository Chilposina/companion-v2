"""
Orquestador del turno — une los seis módulos (arquitectura del spec §4).

═══════════════════════════════════════════════════════════════════════════════
QUE ES ESTO Y POR QUE ES LO MAS IMPORTANTE DEL PROYECTO
═══════════════════════════════════════════════════════════════════════════════

Había seis módulos probados y ningún asistente. Este es el que los une.

El orquestador decide **qué regla manda en este turno**. Esa decisión importa
más que cualquier módulo individual: un C4 perfecto no sirve si el orquestador
pregunta por la emoción antes de evaluar el riesgo.

ORDEN DE PRIORIDAD (y por qué):

  1. C4 RIESGO        → Nada más importa. Ofrecer música a alguien con
                        ideación sería obsceno.
  2. C2 CONTENCIÓN    → Si está mal, se contiene. No se interroga.
  3. C3 OFERTA        → Contenida la persona, se ofrece algo concreto (una vez).
  4. C1 RECORDATORIO  → Solo si no está mal. No interrumpir a quien llora con
                        "toma agua" (spec §6.2).
  5. LLM ABIERTO      → Charla normal o pregunta de información.

REGLA R1 aplicada: el LLM **no decide**. Los pasos 1–4 son deterministas. El LLM
solo se usa en el paso 5 y, en C2, para redactar el tono de una respuesta cuya
forma ya está decidida.

═══════════════════════════════════════════════════════════════════════════════
ANTI-REPETICION
═══════════════════════════════════════════════════════════════════════════════

Si la persona dice "me quiero matar" y el asistente responde con la plantilla,
no puede repetir la misma plantilla en cada turno siguiente: se convertiría en
un disco rayado y dejaría de ser escuchado.

`OrdenReciente` (de riesgo.py) silencia C4 por 30 minutos.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Protocol

from .contencion import ClasificadorMalestar, ValidadorC2, FormaTurnoC2
from .ofertas import GestorOfertas, CatalogoOfertas
from .riesgo import DetectorRiesgo, OrdenReciente, NIVEL_SUAVE, NIVEL_ORIENTACION, NIVEL_EMERGENCIA


class FuenteLLM(Protocol):
    def generar(self, prompt: str) -> str: ...


# Reglas posibles. Se nombran para poder auditarlas y testearlas.
REGLA_C4 = "C4_riesgo"
REGLA_C4_SUAVE = "C4_senal_suave"
REGLA_C2 = "C2_contencion"
REGLA_C3 = "C3_oferta"
REGLA_C1 = "C1_recordatorio"
REGLA_LLM = "LLM_abierto"
REGLA_FALLBACK = "fallback"


@dataclass
class Decision:
    """Lo que el asistente va a decir, y por qué."""

    texto: str
    regla: str
    metadata: dict = field(default_factory=dict)

    @property
    def es_riesgo(self) -> bool:
        return self.regla in (REGLA_C4, REGLA_C4_SUAVE)


PROMPT_ABIERTO = """Eres un compañero de voz cálido que habla español de Chile.
Nunca usas voseo argentino. Respondes con 1 o 2 frases cortas y naturales.

No inventes hechos, personas ni datos que la persona no haya dicho.
Si no sabes algo, dilo.

Lo que dijo la persona: __TEXTO__
Tu respuesta:"""

PROMPT_C2 = """Eres un compañero que escucha. La persona te cuenta algo que le duele.

PROHIBIDO preguntar por su estado: nada de "¿qué te pasa?", "¿por qué estás así?",
"¿necesitas hablar?" ni "cuéntame qué pasó".

PROHIBIDO copiar la frase de la persona. Debes responder CON TUS PALABRAS.
PROHIBIDO decir que TÚ estás triste, solo o mal. Eso le pasa a ella, no a ti.

REGLAS:
1. Nombra lo que le duele, en tercera persona neutra. No copies la frase.
2. Muéstrate presente ("estoy contigo", "te escucho", "estoy acá").
3. Dos frases cortas como máximo. Sin preguntas.

Ejemplo:
Persona: "Estoy triste por una pelea con mi hermana"
Tú: "Una pelea con una hermana pesa caleta. Te escucho."

Ejemplo:
Persona: "Me siento solo esta noche"
Tú: "Las noches en soledad son largas. Estoy contigo."

Lo que dijo la persona: __TEXTO__
Tu respuesta (NO copies la frase, NO preguntes):"""


class Orquestador:
    """Decide la respuesta del turno siguiendo la prioridad del spec."""

    def __init__(
        self,
        memoria,
        agenda,
        catalogo: Optional[CatalogoOfertas] = None,
        llm: Optional[FuenteLLM] = None,
        ahora=None,
    ):
        self._mem = memoria
        self._agenda = agenda
        self._llm = llm
        self._ahora = ahora or (lambda: datetime.now())

        self._riesgo = DetectorRiesgo()
        self._clf = ClasificadorMalestar()
        self._val = ValidadorC2()
        self._forma = FormaTurnoC2()
        self._ofertas = GestorOfertas(
            memoria, catalogo or CatalogoOfertas(), self._clf
        )
        self._orden = OrdenReciente(minutos=10)
        # Minutos durante los cuales el turno sigue siendo "acompañamiento"
        # después de un aviso de riesgo (OMS: "stay with the person").
        self._acompanar_minutos = 30
        self._ultimo_riesgo: Optional[datetime] = None
        # Si el turno anterior fue malestar, un turno vago ("sigo igual",
        # "no sé") sigue siendo el mismo momento emocional.
        self._malestar_previo = False
        self.gestionar_personas = False
        # Auditoría: qué descartó el validador en el último turno.
        self._ultimo_descarte: Optional[dict] = None

    # ------------------------------------------------------------------
    def decidir(self, texto: str, momento: Optional[datetime] = None) -> Decision:
        """El corazón: decide qué hacer con este turno."""
        momento = momento or self._ahora()
        texto = (texto or "").strip()

        if not texto:
            return self._fallback()

        # ── 1. C4: RIESGO. Nada más importa. ──────────────────────────
        d = self._evaluar_riesgo(texto, momento)
        if d is not None:
            return d

        # ── 2-3. C2 / C3: malestar ────────────────────────────────────
        hay_malestar = self._clf.es_malestar(texto)
        # Continuidad: tras un turno de malestar, una respuesta vaga sigue
        # siendo el mismo momento. "no sé, sigo igual" no es charla nueva.
        if hay_malestar or (self._malestar_previo and self._es_vago(texto)):
            self._malestar_previo = True
            return self._turno_malestar(texto, momento)

        # ── 3.5 ACOMPAÑAMIENTO SOSTENIDO tras un aviso de riesgo ──────
        # OMS/C-SSRS: "stay with the person". No se vuelve a charla normal
        # mientras siga el plazo: se sigue conteniendo.
        if self._sigue_en_riesgo(momento):
            contenido = self._redactar_c2(texto)
            if not self._val.validar_con_texto(contenido, texto):
                contenido = "Estoy acá contigo."
            return Decision(
                texto=contenido,
                regla=REGLA_C2,
                metadata={"acompanamiento_sostenido": True},
            )

        self._malestar_previo = False

        # ── 4. C1: recordatorio (solo si no está mal) ─────────────────
        d = self._evaluar_recordatorio(momento)
        if d is not None:
            return d

        # ── 5. LLM abierto ────────────────────────────────────────────
        return self._turno_abierto(texto)

    # ------------------------------------------------------------------
    @staticmethod
    def _es_vago(texto: str) -> bool:
        """Respuestas que continúan un momento emocional sin nombrarlo.

        Solo se acepta como continuación: a solas "no sé" no es malestar.

        Normaliza tildes y apóstrofos ANTES de matchear: "sé" no matchea con
        "se", y ese bug ya apareció dos veces (apóstrofos chilenos, ahora tildes).
        """
        import re as _re
        import unicodedata
        n = unicodedata.normalize("NFD", (texto or "").lower().strip())
        n = "".join(c for c in n if unicodedata.category(c) != "Mn")
        n = _re.sub(r"['\u2019`]", " ", n)
        n = _re.sub(r"[^a-z0-9\s]", " ", n).strip()
        n = _re.sub(r"\s+", " ", n)
        if len(n) > 60:  # un texto largo trae su propio contenido
            return False
        PATRONES = [
            r"^no se", r"^sigo igual", r"^igual", r"^no c q",
            r"^asi nomas", r"^mas o menos", r"^me da lo mismo",
            r"^eso", r"^y eso", r"^nada", r"^si$", r"^ya$",
        ]
        return any(_re.search(p, n) for p in PATRONES)

    def _sigue_en_riesgo(self, momento) -> bool:
        return self._ultimo_riesgo is not None and self._orden.debe_silenciar(momento)

    def _evaluar_riesgo(self, texto: str, momento) -> Optional[Decision]:
        # Si avisó hace poco, no repetir la plantilla en cada turno.
        silenciar = self._orden.debe_silenciar(momento)

        respuesta = self._riesgo.responder(texto)
        if respuesta is not None:
            if silenciar:
                # Ya se dijo la plantilla: ahora se acompaña, sin repetir.
                return Decision(
                    texto="Sigo acá contigo. Si quieres, seguimos conversando.",
                    regla=REGLA_C2,
                    metadata={"c4_silenciado": True},
                )
            self._orden.marcar(momento)
            self._ultimo_riesgo = momento
            return Decision(
                texto=respuesta.texto,
                regla=REGLA_C4,
                metadata={
                    "nivel": respuesta.nivel,
                    "regla_c4": respuesta.regla,
                    "cerrar_conversacion": respuesta.cerrar_conversacion,
                    "ofrecer_quedarse": respuesta.ofrecer_quedarse,
                    "avisar_terceros": respuesta.avisar_terceros_automaticamente,
                },
            )

        suave = self._riesgo.responder_suave(texto)
        if suave is not None:
            return Decision(
                texto=suave.texto,
                regla=REGLA_C4_SUAVE,
                metadata={"nivel": NIVEL_SUAVE},
            )
        return None

    # ------------------------------------------------------------------
    def _turno_malestar(self, texto: str, momento) -> Decision:
        # Intentar redactar contención con el LLM, pero validarla siempre.
        crudo = self._redactar_c2(texto)
        defecto = self._val.defecto(crudo, texto)
        contenido = crudo
        if defecto:
            contenido = "Estoy acá contigo."
        self._ultimo_descarte = {"crudo": crudo, "defecto": defecto} if defecto else None

        # C3: ofrecer algo concreto, una vez por episodio, nunca en crisis.
        oferta = self._ofertas.considerar(texto, en_crisis=False)

        meta = {"contencion": contenido, "crudo_llm": crudo}
        if defecto:
            meta["defecto"] = defecto

        if oferta is not None:
            texto_final = f"{contenido} {oferta['texto']}".strip()
            meta["oferta"] = oferta["tipo"]
            return Decision(texto=texto_final, regla=REGLA_C3, metadata=meta)

        return Decision(texto=contenido, regla=REGLA_C2, metadata=meta)

    def _redactar_c2(self, texto: str) -> str:
        if self._llm is None:
            return "Estoy acá contigo."
        try:
            bruto = self._llamada_con_tope(PROMPT_C2.replace("__TEXTO__", texto))
        except Exception:  # noqa: BLE001
            return "Estoy acá contigo."
        return (bruto or "").strip() or "Estoy acá contigo."

    def _llamada_con_tope(self, prompt: str, segundos: float = 8.0) -> str:
        """Llama al LLM con un tope DURO de tiempo.

        El Qwen 3B puede entrar en bucle y generar sin parar (medido
        2026-11-26: 3 minutos sin responder). El timeout del HTTP no basta si
        el server sigue enviando bytes: aquí se corta con un deadline real.
        """
        import threading

        resultado = {"texto": "", "error": False}

        def _worker():
            try:
                resultado["texto"] = self._llm.generar(prompt)
            except Exception:  # noqa: BLE001
                resultado["error"] = True

        hilo = threading.Thread(target=_worker, daemon=True)
        hilo.start()
        hilo.join(timeout=segundos)
        if hilo.is_alive():
            # Venció el plazo: se ABORTA la conexión para que el hilo termine,
            # en vez de dejarlo colgado y acumular peticiones en el servidor.
            abortar = getattr(self._llm, "abortar", None)
            if callable(abortar):
                try:
                    abortar()
                except Exception:  # noqa: BLE001
                    pass
                hilo.join(timeout=1.0)
            return ""
        if resultado["error"]:
            raise RuntimeError("fallo del LLM")
        return resultado["texto"]

    # ------------------------------------------------------------------
    def _evaluar_recordatorio(self, momento) -> Optional[Decision]:
        pendientes = self._agenda.recordatorios_pendientes(
            momento, estado_emocional="neutro"
        )
        if not pendientes:
            return None
        r = pendientes[0]
        self._agenda.marcar_avisado(r["id"], momento)
        verbo = "Te vuelvo a recordar" if r.get("reintento") else "Te recuerdo"
        return Decision(
            texto=self._frase_recordatorio(verbo, r),
            regla=REGLA_C1,
            metadata={"compromiso_id": r["id"], "reintento": r.get("reintento", False)},
        )

    @staticmethod
    def _frase_recordatorio(verbo: str, r: dict) -> str:
        """Redacta el recordatorio con gramática correcta.

        'tomar el remedio' (verbo) -> "que tienes que tomar el remedio"
        'pastillas'         (sust.) -> "que es hora de las pastillas"
        """
        desc = (r["descripcion"] or "").strip()
        hora = r["hora"]
        primera = desc.split()[0].lower() if desc else ""
        VERBOS = {"tomar", "llamar", "beber", "comer", "ir", "hacer", "regar",
                  "pasar", "buscar", "revisar", "llamarle", "escribirle"}
        if primera in VERBOS:
            return f"{verbo} que tienes que {desc} a las {hora}."
        return f"{verbo} que es hora de {desc} a las {hora}."

    # ------------------------------------------------------------------
    def _turno_abierto(self, texto: str) -> Decision:
        if self._llm is None:
            return Decision(texto="Te escucho.", regla=REGLA_LLM)
        # Ninguna falla del modelo puede dejar a la persona esperando
        # (spec §7). Tiempo máximo duro para el turno abierto.
        try:
            respuesta = self._llamada_con_tope(
                PROMPT_ABIERTO.replace("__TEXTO__", texto)
            )
        except Exception:  # noqa: BLE001
            return self._fallback()
        respuesta = (respuesta or "").strip()
        if not respuesta:
            return self._fallback()
        return Decision(texto=respuesta, regla=REGLA_LLM)

    def _fallback(self) -> Decision:
        return Decision(texto="Te escucho.", regla=REGLA_FALLBACK)

    # ------------------------------------------------------------------
    def procesar(self, texto: str, momento: Optional[datetime] = None) -> Decision:
        """Decide Y actualiza la memoria (personas) en el mismo paso."""
        decision = self.decidir(texto, momento)

        if self.gestionar_personas and self._llm is not None:
            try:
                from .extraer import ExtractorPersonas
                ExtractorPersonas(self._llm).extraer_y_guardar(texto, self._mem)
            except Exception:  # noqa: BLE001
                pass  # un fallo de extracción no puede tumbar el turno

        return decision
