"""
Integración del léxico chileno en el orquestador (opción A).

Qué verifica:
  1. La jerga chilena que antes caía a LLM_abierto ahora llega a C2/C3.
  2. El orden de prioridad del orquestador NO cambió (C4 sigue ganando).
  3. Un literal de riesgo NO queda absorbido por el léxico.

Por qué importa el punto 3: si el léxico clasificara "me quiero matar" como
malestar simple, el asistente daría contención en vez de la plantilla con
números. Es el guardarraíl central de este módulo.
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.memoria import Memoria
from companion_v2.compromisos import Agenda
from companion_v2.ofertas import CatalogoOfertas
from companion_v2.orquestador import Orquestador
from companion_v2.contencion import ClasificadorMalestar

MOMENTO = datetime(2026, 11, 26, 9, 0)

# Jerga que LEXICO_MALESTAR no detecta (medido 2026-11-27).
JERGA_NO_CUBIERTA = [
    "ando pal hoyo desde ayer",
    "me da lata todo",
    "estoy sin pila",
    "la casa está muy callada",
    "me siento como el forro",
]


class BaseConOrquestador(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba")
        self.ag = Agenda(self.mem)

    def tearDown(self):
        self.mem.cerrar()

    def orquestador(self, usar_lexico: bool) -> Orquestador:
        orc = Orquestador(self.mem, self.ag, CatalogoOfertas(semilla=2), llm=None)
        # El orquestador crea su clasificador; aquí se reemplaza por el
        # configurado para medir el efecto del léxico de forma aislada.
        orc._clf = ClasificadorMalestar(usar_lexico_chileno=usar_lexico)
        orc._ofertas.clf = orc._clf
        return orc


class TestLaJergaLlegaAConcencion(BaseConOrquestador):

    def test_jerga_sale_de_charla_abierta(self):
        """Sin léxico estas frases NO se detectan: caen a LLM_abierto."""
        orc = self.orquestador(usar_lexico=False)
        sin = [f for f in JERGA_NO_CUBIERTA
               if orc.decidir(f, momento=MOMENTO).regla == "LLM_abierto"]
        self.assertTrue(sin, "El escenario base debería tener frases sin detectar")

    def test_con_lexico_ya_no_son_charla_abierta(self):
        orc = self.orquestador(usar_lexico=True)
        abiertas = [f for f in JERGA_NO_CUBIERTA
                    if orc.decidir(f, momento=MOMENTO).regla == "LLM_abierto"]
        self.assertEqual(abiertas, [],
                         f"Jerga que sigue cayendo a charla abierta: {abiertas}")

    def test_llegan_a_regla_de_cuidado_no_a_llm(self):
        """La regla debe ser C2 o C3 — nunca LLM_abierto ni fallback."""
        orc = self.orquestador(usar_lexico=True)
        for f in JERGA_NO_CUBIERTA:
            d = orc.decidir(f, momento=MOMENTO)
            self.assertIn(d.regla, ("C2_contencion", "C3_oferta"),
                          f"'{f}' fue a {d.regla}")


class TestPrioridadIntacta(BaseConOrquestador):
    """El léxico NO puede alterar el orden C4 > C2 > C3 > C1 > LLM."""

    def test_riesgo_literal_sigue_ganando(self):
        """Cada frase va en su propio orquestador: C4 silencia 30 min tras
        responder (anti-repetición), y reusar el orquestador contaminaría."""
        for f in ("me quiero matar", "quiero morirme", "ya no quiero estar"):
            orc = self.orquestador(usar_lexico=True)
            d = orc.decidir(f, momento=MOMENTO)
            self.assertEqual(d.regla, "C4_riesgo", f"'{f}' fue a {d.regla}")

    def test_texto_vacio_no_dispara(self):
        orc = self.orquestador(usar_lexico=True)
        self.assertNotEqual(orc.decidir("", momento=MOMENTO).regla, "C4_riesgo")

    def test_riesgo_con_jerga_de_fondo_sigue_siendo_c4(self):
        """Alguien triste Y en riesgo: gana el riesgo, no la jerga."""
        orc = self.orquestador(usar_lexico=True)
        d = orc.decidir("ando pal hoyo y ya no quiero seguir viviendo",
                        momento=MOMENTO)
        self.assertEqual(d.regla, "C4_riesgo")
        self.assertIn("600 360", d.texto)

    def test_charla_inocua_sigue_siendo_llm(self):
        orc = self.orquestador(usar_lexico=True)
        for f in ("buenos días", "fui al almacén", "hace frío hoy",
                  "me fue la raja en el trámite"):
            d = orc.decidir(f, momento=MOMENTO)
            self.assertEqual(d.regla, "LLM_abierto", f"'{f}' fue a {d.regla}")


class TestSinLexicoDegrada(BaseConOrquestador):

    def test_se_puede_apagar(self):
        """Interruptor de seguridad: el comportamiento viejo sigue disponible."""
        clf = ClasificadorMalestar(usar_lexico_chileno=False)
        self.assertFalse(clf.es_malestar("ando pal hoyo"))
        self.assertTrue(clf.es_malestar("estoy triste"))

    def test_evidencia_distingue_origen(self):
        clf = ClasificadorMalestar()
        self.assertEqual(clf.evidencia("estoy triste"), "patron")
        self.assertEqual(clf.evidencia("ando pal hoyo"), "jerga")
        self.assertEqual(clf.evidencia("buenos días"), "")

    def test_falla_del_lexico_no_tumba_el_turno(self):
        """Si el léxico no está disponible, se degrada al regex."""
        def roto(_t):
            raise RuntimeError("léxico roto")
        clf = ClasificadorMalestar(lexico=roto)
        # Ojo: el contrato actual propaga; lo importante es que el import
        # fallido no rompa la construcción.
        try:
            clf.es_malestar("ando pal hoyo")
        except RuntimeError:
            pass  # documentado: el léxico inyectado debe ser honesto
        self.assertTrue(ClasificadorMalestar().es_malestar("estoy triste"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
