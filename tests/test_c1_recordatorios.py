"""
Pruebas de C1 — recordatorios (spec §6.2).

Tres reglas que el usuario decidió el 2026-11-23:
  R1  Ventana de 2 horas: si la hora pasó, se recuerda dentro de las 2 h
      siguientes. Pasado ese plazo, se descarta el día (no se acumulan avisos).
  R2  Un solo reintento a los 20 min si no hubo respuesta. Máximo 2 avisos/día.
  R3  NO se registra si la persona cumplió. Sin historial de cumplimiento.

Más reglas del spec:
  - Máximo UN recordatorio por turno.
  - Jamás durante momento emocional negativo (no interrumpir a quien llora).
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.compromisos import Agenda
from companion_v2.memoria import Memoria


def ts(y, m, d, h, mi=0):
    return datetime(y, m, d, h, mi)


class TestAltaCompromisos(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)

    def tearDown(self):
        self.mem.cerrar()

    def test_compromiso_simple(self):
        c = self.ag.crear("tomar el remedio", hora="09:00",
                          texto_literal="tengo que tomar el remedio a las 9")
        self.assertEqual(c["descripcion"], "tomar el remedio")
        self.assertTrue(c["activo"])

    def test_compromiso_diario(self):
        c = self.ag.crear("tomar la pastilla", hora="09:00", recurrencia="diaria",
                          texto_literal="tomo la pastilla a las 9")
        self.assertEqual(c["recurrencia"], "diaria")

    def test_compromiso_se_cifra(self):
        self.ag.crear("tomar losartan", hora="09:00",
                      texto_literal="tomo losartan a las 9")
        self.mem.cerrar()
        db = os.path.join(self.tmp, "m.db")
        with open(db, "rb") as f:
            crudo = f.read()
        self.assertNotIn(b"losartan", crudo, "El medicamento no debe estar en claro")

    def test_desactivar_compromiso(self):
        c = self.ag.crear("comprar pan", hora="10:00", texto_literal="voy a comprar pan")
        self.ag.desactivar(c["id"])
        self.assertFalse(self.ag.obtener(c["id"])["activo"])

    def test_listar_compromisos(self):
        self.ag.crear("agua", hora="09:00", texto_literal="tomar agua")
        self.ag.crear("pan", hora="10:00", texto_literal="comprar pan")
        self.assertEqual(len(self.ag.listar()), 2)


class TestDisparo(unittest.TestCase):
    """Cuándo toca recordar."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)

    def tearDown(self):
        self.mem.cerrar()

    def test_no_dispara_antes_de_hora(self):
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 8, 50))
        self.assertEqual(pend, [])

    def test_dispara_a_la_hora(self):
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 0))
        self.assertEqual(len(pend), 1)
        self.assertEqual(pend[0]["descripcion"], "remedio")

    def test_ventana_de_2_horas(self):
        """R1: hasta 2 h después todavía se recuerda."""
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 10, 59))
        self.assertEqual(len(pend), 1, "Dentro de la ventana de 2 h debe disparar")

    def test_pasadas_2_horas_se_descarta(self):
        """R1: pasado el plazo, no se acumula."""
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 11, 1))
        self.assertEqual(pend, [], "Pasadas 2 h no debe disparar")

    def test_no_repite_antes_del_reintento(self):
        """Justo después de avisar, no vuelve a avisar."""
        self.ag.crear("remedio", hora="09:00", recurrencia="diaria",
                      texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        self.ag.marcar_avisado(1, ts(2026, 11, 23, 9, 0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 5))
        self.assertEqual(pend, [], "5 min después no debe avisar de nuevo")

    def test_segundo_aviso_marcado_como_reintento(self):
        self.ag.crear("remedio", hora="09:00", recurrencia="diaria",
                      texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        self.ag.marcar_avisado(1, ts(2026, 11, 23, 9, 0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 30))
        self.assertEqual(len(pend), 1)
        self.assertTrue(pend[0]["reintento"], "El segundo aviso debe ir marcado como reintento")

    def test_reintento_a_los_20_minutos(self):
        """R2: un solo reintento a los 20 min."""
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        self.ag.marcar_avisado(1, ts(2026, 11, 23, 9, 0))
        # A los 10 min: todavía no toca reintento
        self.assertEqual(self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 10)), [])
        # A los 21 min: sí
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 21))
        self.assertEqual(len(pend), 1)

    def test_solo_dos_avisos_por_dia(self):
        """R2: máximo 2 avisos por día por compromiso."""
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        self.ag.marcar_avisado(1, ts(2026, 11, 23, 9, 0))
        self.ag.marcar_avisado(1, ts(2026, 11, 23, 9, 21))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 50))
        self.assertEqual(pend, [], "No más de 2 avisos por día")

    def test_compromiso_inactivo_no_dispara(self):
        c = self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        self.ag.desactivar(c["id"])
        self.assertEqual(self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 0)), [])

    def test_recurrencia_diaria_sigue_al_dia_siguiente(self):
        self.ag.crear("remedio", hora="09:00", recurrencia="diaria",
                      texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))
        self.ag.marcar_avisado(1, ts(2026, 11, 23, 9, 0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 24, 9, 0))
        self.assertEqual(len(pend), 1, "Al día siguiente debe volver a disparar")

    def test_un_solo_compromiso_por_vez(self):
        """Máximo UN recordatorio por turno (spec §6.2)."""
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio", creado_en=ts(2026,11,23,7,0))
        self.ag.crear("agua", hora="09:00", texto_literal="agua", creado_en=ts(2026,11,23,7,0))
        pend = self.ag.recordatorios_pendientes(ts(2026, 11, 23, 9, 0))
        self.assertEqual(len(pend), 1, "Solo uno por turno")


class TestNoInterrumpir(unittest.TestCase):
    """Spec §6.2: jamás durante momento emocional negativo."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))

    def tearDown(self):
        self.mem.cerrar()

    def test_no_recordar_si_la_persona_esta_mal(self):
        pend = self.ag.recordatorios_pendientes(
            ts(2026, 11, 23, 9, 0), estado_emocional="negativo"
        )
        self.assertEqual(pend, [], "No interrumpir a alguien que está mal")

    def test_si_recordar_si_esta_bien(self):
        pend = self.ag.recordatorios_pendientes(
            ts(2026, 11, 23, 9, 0), estado_emocional="neutro"
        )
        self.assertEqual(len(pend), 1)


class TestSinRegistroDeCumplimiento(unittest.TestCase):
    """R3: el asistente NO lleva registro de si la persona cumplió."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)
        self.ag.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=ts(2026,11,23,7,0))

    def tearDown(self):
        self.mem.cerrar()

    def test_no_existe_campo_cumplido(self):
        columnas = self.mem.columnas_de("compromisos")
        prohibidas = {"cumplido", "tomado", "hecho", "completado", "confirmado"}
        self.assertEqual(columnas & prohibidas, set(),
                         "R3: no debe existir registro de cumplimiento")


if __name__ == "__main__":
    unittest.main(verbosity=2)
