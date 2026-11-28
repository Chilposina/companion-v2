"""
Captura de turno con VAD sin torch.

═══════════════════════════════════════════════════════════════════════════════
POR QUE ESTE ARCHIVO EXISTE
═══════════════════════════════════════════════════════════════════════════════

v1 detecta fin de habla con silero-vad, que trae 1.2 GB de torch. Para v2 se
evitó torch a propósito (el venv pasó de 6.1 GB a 423 MB).

Whisper trae un `vad_filter`, pero eso filtra silencio DESPUÉS de grabar: no
sirve para decidir CUÁNDO CORTAR. Sin eso, arecord grabaría hasta el timeout
en cada turno y la latencia sería inaceptable.

SOLUCION: VAD de energía con umbral adaptativo.

  - Se mide la energía (RMS) del audio en ventanas de 32 ms.
  - Se calcula un piso de ruido con los primeros ~0.5 s (calibración).
  - Hay habla cuando la energía supera el piso por un margen.
  - El turno termina tras N ms de silencio sostenido.

LIMITE HONESTO: un VAD de energía NO separa voz de música ni de ruido de fondo
constante. El proyecto ya tiene medido este límite con silero también:
"música de fondo rompe el micrófono". Es un límite físico del micrófono, no del
detector, así que no se pierde nada nuevo.

Lo que sí se pierde frente a silero: la detección en ambientes con ruido
variado (TV, ventilador) será menos robusta. Está anotado como deuda.
"""
from __future__ import annotations

import queue
import subprocess
import threading
from dataclasses import dataclass
from typing import Optional

import numpy as np

SR = 16000
CHUNK_MS = 32
CHUNK = SR * CHUNK_MS // 1000

# Parámetros del VAD de energía (calibrables)
CALIBRACION_MS = 500          # primeras muestras para medir el piso de ruido
SILENCIO_FIN_MS = 700         # silencio que marca fin de turno
DURACION_MIN_S = 0.4          # por debajo se descarta (ruido, no habla)
DURACION_MAX_S = 15.0         # corte duro para no grabar eterno
MARGEN_RUIDO = 3.5            # cuántas veces el piso debe superar para ser habla


def energia(chunk_int16: np.ndarray) -> float:
    """RMS normalizado del tramo."""
    if len(chunk_int16) == 0:
        return 0.0
    x = chunk_int16.astype(np.float32) / 32768.0
    return float(np.sqrt(np.mean(x * x)))


@dataclass
class ResultadoCaptura:
    audio: Optional[np.ndarray]
    duracion_s: float
    razon: str          # "silencio" | "maximo" | "sin_habla" | "error"


class Grabador:
    """arecord en streaming, leído en chunks de 32 ms."""

    def __init__(self, dispositivo: Optional[str] = None):
        self.dispositivo = dispositivo
        self.proc = None
        self.hilo = None
        self.cola: queue.Queue = queue.Queue()
        self._activo = False

    def iniciar(self) -> None:
        cmd = ["arecord", "-q", "-f", "S16_LE", "-r", str(SR), "-c", "1", "-t", "raw"]
        if self.dispositivo:
            cmd = ["arecord", "-q", "-D", self.dispositivo, "-f", "S16_LE",
                   "-r", str(SR), "-c", "1", "-t", "raw"]
        self.proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
        )
        self._activo = True
        self.hilo = threading.Thread(target=self._leer, daemon=True)
        self.hilo.start()

    def _leer(self) -> None:
        bytes_chunk = CHUNK * 2
        while self._activo and self.proc and self.proc.poll() is None:
            datos = self.proc.stdout.read(bytes_chunk)
            if not datos:
                break
            self.cola.put(datos)

    def detener(self) -> None:
        self._activo = False
        if self.proc:
            try:
                self.proc.terminate()
                self.proc.wait(timeout=3)
            except Exception:  # noqa: BLE001
                try:
                    self.proc.kill()
                except Exception:  # noqa: BLE001
                    pass
            self.proc = None


def capturar_turno(grabador: Grabador, verbose: bool = False) -> ResultadoCaptura:
    """Espera habla, y devuelve el audio del turno completo."""
    grabador.iniciar()
    trozos: list[np.ndarray] = []
    hablando = False
    silencio_ms = 0
    calibracion: list[float] = []
    piso = 0.0
    total_ms = 0

    try:
        while True:
            try:
                datos = grabador.cola.get(timeout=2.0)
            except queue.Empty:
                if not hablando and total_ms > 10000:
                    return ResultadoCaptura(None, 0.0, "sin_habla")
                continue

            pcm = np.frombuffer(datos, dtype=np.int16)
            if len(pcm) < CHUNK:
                continue
            total_ms += CHUNK_MS
            e = energia(pcm)

            # Calibración inicial del ruido de fondo.
            if len(calibracion) * CHUNK_MS < CALIBRACION_MS:
                calibracion.append(e)
                if len(calibracion) * CHUNK_MS >= CALIBRACION_MS:
                    piso = max(float(np.median(calibracion)), 0.001)
                continue

            umbral = max(piso * MARGEN_RUIDO, 0.012)

            if e > umbral:
                if not hablando:
                    hablando = True
                    if verbose:
                        print("  [VAD] habla detectada")
                silencio_ms = 0
                trozos.append(pcm)
            elif hablando:
                silencio_ms += CHUNK_MS
                trozos.append(pcm)
                if silencio_ms >= SILENCIO_FIN_MS:
                    if verbose:
                        print(f"  [VAD] fin de habla tras {silencio_ms} ms de silencio")
                    break

            if hablando and total_ms > DURACION_MAX_S * 1000:
                break

        if not trozos:
            return ResultadoCaptura(None, 0.0, "sin_habla")

        audio = np.concatenate(trozos).astype(np.float32) / 32768.0
        dur = len(audio) / SR
        if dur < DURACION_MIN_S:
            return ResultadoCaptura(None, dur, "sin_habla")

        razon = "maximo" if total_ms > DURACION_MAX_S * 1000 else "silencio"
        return ResultadoCaptura(audio, dur, razon)
    finally:
        grabador.detener()
