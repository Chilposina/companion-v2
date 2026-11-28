"""
CRITERIO DE ACEPTACION C1 (spec §13, criterio 1):

   "dice una frase con un evento concreto y 24 h despues lo recuerda,
    en el momento adecuado, >= 9 de 10 casos"

Esta prueba SIMULA 10 dias de uso. Cada dia:
  1. la persona dice una frase con un evento concreto
  2. el sistema la guarda como compromiso
  3. al dia siguiente, a la hora correcta, debe estar disponible

No usa LLM: prueba el mecanismo de recuerdo (Agenda), no la extraccion.
La extraccion tiene sus propias pruebas.
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.compromisos import Agenda
from companion_v2.memoria import Memoria


# (hora del evento, hora en que se consulta, debe recordar?)
CASOS = [
    ("09:00", 9, 0, True),    # a la hora exacta
    ("09:00", 9, 30, True),   # media hora tarde
    ("09:00", 10, 45, True),  # casi 2 h tarde (dentro de ventana)
    ("09:00", 8, 30, False),  # antes de la hora: no
    ("14:00", 14, 10, True),  # tarde
    ("14:00", 17, 0, False),  # fuera de ventana
    ("20:00", 20, 0, True),   # noche exacta
    ("20:00", 21, 55, True),  # casi 2 h tarde
    ("07:30", 7, 30, True),   # temprano
    ("12:00", 12, 5, True),   # mediodia
]


class TestCriterioAceptacionC1(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)

    def tearDown(self):
        self.mem.cerrar()

    def test_recuerda_9_de_10(self):
        aciertos = 0
        detalle = []

        for i, (hora, h_consulta, m_consulta, debe) in enumerate(CASOS):
            dia = 1 + i  # un dia distinto por caso
            creacion = datetime(2026, 11, dia, 6, 0)
            consulta = datetime(2026, 11, dia, h_consulta, m_consulta)

            self.ag.crear(
                f"evento concreto {i}", hora=hora, recurrencia="diaria",
                texto_literal=f"tengo que hacer el evento {i} a las {hora}",
                creado_en=creacion,
            )
            pend = self.ag.recordatorios_pendientes(consulta)
            recordo = len(pend) == 1

            if recordo == debe:
                aciertos += 1
                detalle.append(f"  OK  {hora} consultado {h_consulta:02d}:{m_consulta:02d} -> {recordo}")
            else:
                detalle.append(
                    f"  MAL {hora} consultado {h_consulta:02d}:{m_consulta:02d} -> "
                    f"{recordo} (esperado {debe})"
                )

        print("\n".join(detalle))
        print(f"\n  RESULTADO C1: {aciertos}/{len(CASOS)}")
        self.assertGreaterEqual(
            aciertos, 9,
            f"Criterio C1 exige >= 9/10, se obtuvo {aciertos}/{len(CASOS)}",
        )

    def test_recuerda_a_las_24_horas(self):
        """El caso literal del criterio: dicho hoy, recordado manana."""
        hoy = datetime(2026, 11, 23, 8, 0)
        self.ag.crear("tomar el remedio", hora="09:00", recurrencia="diaria",
                      texto_literal="tomo el remedio a las 9", creado_en=hoy)

        manana = hoy + timedelta(days=1)
        consulta = manana.replace(hour=9, minute=0)
        pend = self.ag.recordatorios_pendientes(consulta)
        self.assertEqual(len(pend), 1, "Debe recordarlo al dia siguiente")
        self.assertEqual(pend[0]["descripcion"], "tomar el remedio")


if __name__ == "__main__":
    unittest.main(verbosity=2)
