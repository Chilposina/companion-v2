"""
Asistente por voz — el loop completo: micrófono -> STT -> ORQUESTADOR -> TTS -> parlante.

═══════════════════════════════════════════════════════════════════════════════
QUE SE REUTILIZA DE v1 Y QUE SE TIRA
═══════════════════════════════════════════════════════════════════════════════

SE REUTILIZA (funcionaba):
  - VAD + captura con arecord (conversar.py de v1): corta al terminar de hablar.
  - faster-whisper para STT.
  - Kokoro para TTS.

SE TIRA:
  - El router de intenciones y el prompt JSON de v1 (decidían sobre música).
  - La "sanación" de títulos de canciones (ya no hay canciones por comando).

SE REEMPLAZA por:
  - El ORQUESTADOR de v2, que decide con C4 -> C2 -> C3 -> C1 -> LLM.

═══════════════════════════════════════════════════════════════════════════════
EL ERROR QUE ESTO EVITA
═══════════════════════════════════════════════════════════════════════════════

El error clásico de esta integración es copiar el loop de v1 y dejar que el LLM
decida directamente. Eso anularía C2/C3/C4 completos: el modelo volvería a
preguntar "¿necesitas hablar?" y podría ignorar una señal de riesgo.

Aquí el LLM solo **redacta**. La decisión es del orquestador, que es determinista.

═══════════════════════════════════════════════════════════════════════════════
ACTIVACIÓN (spec §10.5)
═══════════════════════════════════════════════════════════════════════════════

Activación explícita con ventana de 60 s: la persona activa (botón o palabra),
y la ventana se renueva con cada turno. No hay escucha pasiva perpetua.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Protocol

from .orquestador import Orquestador, Decision


class FuenteSTT(Protocol):
    def transcribir(self, audio) -> str: ...


class FuenteTTS(Protocol):
    def hablar(self, texto: str) -> str: ...


@dataclass
class TurnoProcesado:
    texto_escuchado: str
    decision: Decision
    audio_dicho: Optional[str] = None


class AsistenteVoz:
    """El loop de voz. El orquestador decide; este objeto transporta."""

    def __init__(
        self,
        orquestador: Orquestador,
        stt: FuenteSTT,
        tts: FuenteTTS,
        ventana_segundos: int = 60,
        ahora=None,
    ):
        self._orc = orquestador
        self._stt = stt
        self._tts = tts
        self._ventana = ventana_segundos
        self._ahora = ahora or datetime.now
        self._activado_en: Optional[datetime] = None

    # ------------------------------------------------------------------
    # Activación explícita (§10.5)
    # ------------------------------------------------------------------
    def activar(self, momento: Optional[datetime] = None) -> None:
        self._activado_en = momento or self._ahora()

    def renovar_ventana(self, momento: Optional[datetime] = None) -> None:
        """Cada turno renueva la ventana: si la persona sigue conversando,
        no tiene que volver a activar."""
        if self._activado_en is not None:
            self._activado_en = momento or self._ahora()

    def cerrar(self) -> None:
        self._activado_en = None

    def esta_escuchando(self, momento: Optional[datetime] = None) -> bool:
        if self._activado_en is None:
            return False
        momento = momento or self._ahora()
        return (momento - self._activado_en) < timedelta(seconds=self._ventana)

    # ------------------------------------------------------------------
    # Un turno
    # ------------------------------------------------------------------
    def procesar_turno(self, audio) -> Optional[TurnoProcesado]:
        """Un turno completo. Devuelve None si no hubo habla.

        Nunca lanza: una falla de STT, de decisión o de TTS no puede tumbar
        el loop (spec §7: "ninguna falla deja al usuario esperando en silencio").
        """
        # 1. Escuchar
        try:
            texto = (self._stt.transcribir(audio) or "").strip()
        except Exception:  # noqa: BLE001
            return None

        if not texto:
            return None

        # 2. Decidir (el orquestador, NO el LLM)
        try:
            decision = self._orc.decidir(texto)
        except Exception:  # noqa: BLE001
            decision = Decision(
                texto="Te escucho.",
                regla="fallback",
                metadata={"error": "orquestador"},
            )

        # 3. Hablar
        audio_dicho = None
        try:
            audio_dicho = self._tts.hablar(decision.texto)
        except Exception:  # noqa: BLE001
            audio_dicho = None  # el texto ya está disponible para mostrarlo

        self.renovar_ventana()

        return TurnoProcesado(
            texto_escuchado=texto,
            decision=decision,
            audio_dicho=audio_dicho,
        )

    # ------------------------------------------------------------------
    def conversar(self, capturar, max_turnos: Optional[int] = None,
                  verbose: bool = True):
        """Loop completo con captura de audio real.

        capturar: callable -> (audio, duracion) o (None, 0).
        """
        turnos = 0
        while max_turnos is None or turnos < max_turnos:
            if not self.esta_escuchando():
                break
            audio, _dur = capturar()
            if audio is None:
                self.cerrar()
                break
            tp = self.procesar_turno(audio)
            if tp is None:
                continue
            turnos += 1
            if verbose:
                print(f"  vos:     {tp.texto_escuchado}")
                print(f"  asist.:  {tp.decision.texto}")
                print(f"           [{tp.decision.regla}]")
        return turnos
