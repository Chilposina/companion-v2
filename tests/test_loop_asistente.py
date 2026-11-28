"""
Pruebas del LOOP DE VOZ INTEGRADO — el asistente completo por voz.

Cadena: micrófono -> STT -> ORQUESTADOR -> TTS -> parlante

Lo que se prueba aquí NO es el STT ni el TTS (ya funcionan en v1), sino que
**el orquestador sea quien decide**. Es el error clásico de esta integración:
copiar el loop de v1 y dejar que el LLM decida, lo que anularía C2/C3/C4.

Las pruebas usan STT/LLM/TTS falsos: la corrección del sistema no puede
depender de que los modelos sean buenos.
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.loop_asistente import AsistenteVoz, TurnoProcesado
from companion_v2.memoria import Memoria
from companion_v2.compromisos import Agenda
from companion_v2.ofertas import CatalogoOfertas
from companion_v2.orquestador import Orquestador


class STTFalso:
    """Devuelve frases de una lista, en orden."""

    def __init__(self, frases):
        self.frases = list(frases)
        self.i = 0

    def transcribir(self, audio):
        if self.i >= len(self.frases):
            return ""
        f = self.frases[self.i]
        self.i += 1
        return f


class LLMFalso:
    def __init__(self, respuesta="Estoy acá contigo."):
        self.respuesta = respuesta
        self.llamadas = []

    def generar(self, prompt):
        self.llamadas.append(prompt)
        return self.respuesta


class TTSFalso:
    """Registra lo que se habría dicho."""

    def __init__(self):
        self.dichos = []

    def hablar(self, texto):
        self.dichos.append(texto)
        return texto


class TestTurnoCompleto(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)
        self.llm = LLMFalso()
        self.tts = TTSFalso()
        self.orc = Orquestador(self.mem, self.ag, CatalogoOfertas(semilla=1), self.llm)

    def tearDown(self):
        self.mem.cerrar()

    def _asistente(self, frases):
        return AsistenteVoz(
            orquestador=self.orc,
            stt=STTFalso(frases),
            tts=self.tts,
        )

    def test_turno_riesgo_dice_la_plantilla(self):
        a = self._asistente(["me quiero matar"])
        tp = a.procesar_turno(audio=None)
        self.assertEqual(tp.decision.regla, "C4_riesgo")
        self.assertIn("131", self.tts.dichos[-1])

    def test_turno_malestar_no_interroga(self):
        from companion_v2.contencion import ValidadorC2
        a = self._asistente(["Me siento solo"])
        tp = a.procesar_turno(audio=None)
        self.assertTrue(ValidadorC2().es_valida(tp.decision.texto),
                        f"Se dijo una interrogación: {tp.decision.texto!r}")

    def test_el_orquestador_decide_no_el_llm(self):
        """El LLM no puede tener la última palabra en C4."""
        self.llm.respuesta = "¿Quieres hablar de eso?"
        a = self._asistente(["me quiero matar"])
        tp = a.procesar_turno(audio=None)
        self.assertEqual(tp.decision.regla, "C4_riesgo")
        self.assertNotIn("Quieres hablar", self.tts.dichos[-1])

    def test_sin_habla_no_hay_turno(self):
        a = self._asistente([])
        tp = a.procesar_turno(audio=None)
        self.assertIsNone(tp)

    def test_sin_habla_no_hay_tts(self):
        a = self._asistente([])
        a.procesar_turno(audio=None)
        self.assertEqual(self.tts.dichos, [])

    def test_stt_falla_no_tumba_el_loop(self):
        class STTRoto:
            def transcribir(self, audio):
                raise RuntimeError("STT caído")
        a = AsistenteVoz(self.orc, STTRoto(), self.tts)
        tp = a.procesar_turno(audio=None)
        self.assertIsNone(tp)
        self.assertEqual(self.tts.dichos, [])

    def test_tts_falla_no_tumba_el_loop(self):
        class TTSRoto:
            def hablar(self, texto):
                raise RuntimeError("TTS caído")
        a = AsistenteVoz(self.orc, STTFalso(["hola"]), TTSRoto())
        tp = a.procesar_turno(audio=None)
        self.assertIsNotNone(tp)
        self.assertTrue(tp.decision.texto)


class TestConversacionCompleta(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)
        self.tts = TTSFalso()
        self.llm = LLMFalso()
        self.orc = Orquestador(self.mem, self.ag, CatalogoOfertas(semilla=2), self.llm)

    def tearDown(self):
        self.mem.cerrar()

    def test_conversacion_de_5_turnos(self):
        frases = [
            "Buenos días",
            "Me siento solo",
            "me quiero matar",
            "no sé, sigo igual",
            "gracias por escuchar",
        ]
        a = AsistenteVoz(self.orc, STTFalso(frases), self.tts)
        reglas = []
        for _ in frases:
            tp = a.procesar_turno(audio=None)
            self.assertIsNotNone(tp)
            self.assertTrue(tp.decision.texto.strip())
            reglas.append(tp.decision.regla)

        self.assertIn("C4_riesgo", reglas)
        # Tras C4 no se vuelve a charla abierta inmediatamente
        i = reglas.index("C4_riesgo")
        if i + 1 < len(reglas):
            self.assertNotEqual(reglas[i + 1], "LLM_abierto",
                                "Volvió a charla normal tras un aviso de riesgo")

    def test_todos_los_turnos_se_hablan(self):
        frases = ["Buenos días", "Me siento solo", "me quiero matar"]
        a = AsistenteVoz(self.orc, STTFalso(frases), self.tts)
        for _ in frases:
            a.procesar_turno(audio=None)
        self.assertEqual(len(self.tts.dichos), 3,
                         "Cada turno debe producir audio")


class TestActivacionExplicita(unittest.TestCase):
    """§10.5: activación explícita con ventana de 60 s."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), LLMFalso())

    def tearDown(self):
        self.mem.cerrar()

    def test_no_escucha_sin_activar(self):
        a = AsistenteVoz(self.orc, STTFalso([]), TTSFalso(), ventana_segundos=60)
        self.assertFalse(a.esta_escuchando(datetime(2026, 11, 26, 10, 0)))

    def test_activa_y_abre_ventana(self):
        a = AsistenteVoz(self.orc, STTFalso([]), TTSFalso(), ventana_segundos=60)
        a.activar(datetime(2026, 11, 26, 10, 0))
        self.assertTrue(a.esta_escuchando(datetime(2026, 11, 26, 10, 0, 30)))

    def test_ventana_expira(self):
        a = AsistenteVoz(self.orc, STTFalso([]), TTSFalso(), ventana_segundos=60)
        a.activar(datetime(2026, 11, 26, 10, 0))
        self.assertFalse(a.esta_escuchando(datetime(2026, 11, 26, 10, 1, 30)))

    def test_cada_turno_renueva_la_ventana(self):
        a = AsistenteVoz(self.orc, STTFalso([]), TTSFalso(), ventana_segundos=60)
        a.activar(datetime(2026, 11, 26, 10, 0))
        a.renovar_ventana(datetime(2026, 11, 26, 10, 0, 50))
        self.assertTrue(a.esta_escuchando(datetime(2026, 11, 26, 10, 1, 40)))

    def test_silencio_cierra_ventana(self):
        a = AsistenteVoz(self.orc, STTFalso([]), TTSFalso(), ventana_segundos=60)
        a.activar(datetime(2026, 11, 26, 10, 0))
        a.cerrar()
        self.assertFalse(a.esta_escuchando(datetime(2026, 11, 26, 10, 0, 10)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
