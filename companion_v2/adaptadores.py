"""
Adaptadores: conectan los modelos REALES de v1 con el orquestador de v2.

  - ClienteLlama : llama-server por HTTP (LLM)
  - STTWhisper   : faster-whisper (STT)
  - TTSKokoro    : Kokoro ONNX (TTS)

Cada adaptador aísla el ruido del mundo real tras una interfaz simple. Los
errores no se capturan aquí: los atrapa el loop (loop_asistente.py), que ya
está probado para eso.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import urllib.request
from typing import Optional


class ClienteLlama:
    """Cliente mínimo para llama-server (API compatible con OpenAI)."""

    # El system prompt base es corto a propósito: el 3B ya muestra defectos
    # medidos (confunde persona, hace eco) y las reglas duras de C2 viven en el
    # prompt de usuario. Aquí solo se fija el registro.
    SYSTEM_BASE = "Respondes en español de Chile, sin voseo. Sé breve."

    def __init__(self, puerto: int = 8082, temperatura: float = 0.0,
                 max_tokens: int = 80, timeout: int = 25,
                 glosario: bool = False):
        self.url = f"http://127.0.0.1:{puerto}/v1/chat/completions"
        self.temperatura = temperatura
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.ultimo_prompt: Optional[str] = None
        # Glosario chileno en el system prompt. APAGADO POR DEFECTO: medido
        # 2026-11-27 contra el Qwen 3B real, no mejora la validez (8/8 en
        # ambos brazos) y duplica la latencia (6.6 s -> 10.9 s) además de hacer
        # que el modelo repita más la jerga. Ver README §"El glosario NO mejoró".
        # Se conserva el interruptor por si se remide con otro modelo.
        self.usar_glosario = glosario and os.environ.get("CON_GLOSARIO") != "0"
        self._system = self._construir_system()
        # Referencia a la conexion abierta, para poder abortarla desde fuera.
        self._conexion = None

    def _construir_system(self) -> str:
        if not self.usar_glosario:
            return self.SYSTEM_BASE
        try:
            from companion_v2.lexico_chileno import glosario_para_prompt
            return f"{self.SYSTEM_BASE}\n\n{glosario_para_prompt()}"
        except Exception:  # noqa: BLE001
            # El glosario es una mejora, nunca un requisito: si falla, se
            # responde igual que antes en vez de tumbar el turno.
            return self.SYSTEM_BASE

    def abortar(self) -> None:
        """Cierra la conexion en curso. El hilo bloqueado termina.

        Sin esto, cada turno con timeout deja un hilo vivo y una peticion
        abierta en el servidor (medido 2026-11-26: 3 hilos colgados en 5 turnos).
        """
        con = self._conexion
        self._conexion = None
        if con is not None:
            try:
                con.close()
            except Exception:  # noqa: BLE001
                pass

    def generar(self, prompt: str) -> str:
        cuerpo = json.dumps({
            "messages": [
                {"role": "system", "content": self._system},
                {"role": "user", "content": prompt},
            ],
            "temperature": self.temperatura,
            "max_tokens": self.max_tokens,
            "stream": False,
        }).encode()
        req = urllib.request.Request(
            self.url, data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        conexion = urllib.request.urlopen(req, timeout=self.timeout)
        self._conexion = conexion
        try:
            dato = json.loads(conexion.read())
        finally:
            self._conexion = None
            try:
                conexion.close()
            except Exception:  # noqa: BLE001
                pass
        respuesta = dato["choices"][0]["message"]["content"]
        self.ultimo_prompt = prompt
        return respuesta


class STTWhisper:
    """faster-whisper para transcripción."""

    def __init__(self, modelo: str = "small", dispositivo: str = "cpu"):
        from faster_whisper import WhisperModel
        self._m = WhisperModel(modelo, device=dispositivo, compute_type="int8")

    def transcribir(self, audio) -> str:
        if audio is None:
            return ""
        segs, _ = self._m.transcribe(audio, language="es",
                                     vad_filter=True, beam_size=1)
        return " ".join(s.text.strip() for s in segs).strip()


class TTSKokoro:
    """Kokoro para síntesis y reproducción."""

    def __init__(self, modelo: str = "kokoro-v1.0.onnx",
                 voces: str = "voices-v1.0.bin",
                 voz: str = "ef_dora", sonar: bool = True):
        import soundfile as sf
        from kokoro_onnx import Kokoro
        self._k = Kokoro(modelo, voces)
        self._sf = sf
        self.voz = voz
        self.sonar = sonar

    def hablar(self, texto: str) -> str:
        muestras, sr = self._k.create(texto, voice=self.voz, lang="es")
        ruta = os.path.join(tempfile.gettempdir(), "asistente-voz.wav")
        self._sf.write(ruta, muestras, sr)
        if self.sonar:
            subprocess.run(["aplay", "-q", ruta], check=False)
        return texto
