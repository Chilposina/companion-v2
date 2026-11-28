"""
Pruebas del glosario chileno en el system prompt (opción B).

Estas pruebas NO necesitan el modelo real: verifican que el glosario se inyecta
cuando debe y que se puede apagar. La medición de si MEJORA la redacción está en
probar_ab_glosario.py, que sí requiere llama-server.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.adaptadores import ClienteLlama


class TestGlosarioEnSystemPrompt(unittest.TestCase):

    def test_por_defecto_esta_apagado(self):
        """Medido 2026-11-27: no mejora y duplica latencia. Off por defecto."""
        c = ClienteLlama(puerto=9)
        self.assertFalse(c.usar_glosario)
        self.assertEqual(c._system, ClienteLlama.SYSTEM_BASE)

    def test_se_puede_encender(self):
        c = ClienteLlama(puerto=9, glosario=True)
        self.assertTrue(c.usar_glosario)
        self.assertIn("Glosario chileno", c._system)
        self.assertIn("pal hoyo", c._system.lower())

    def test_conserva_la_instruccion_base(self):
        """El registro chileno no se pierde al añadir el glosario."""
        c = ClienteLlama(puerto=9, glosario=True)
        self.assertIn("español de Chile", c._system)
        self.assertIn("sin voseo", c._system)

    def test_glosario_false_lo_desactiva(self):
        c = ClienteLlama(puerto=9, glosario=False)
        self.assertFalse(c.usar_glosario)
        self.assertNotIn("Glosario", c._system)
        self.assertEqual(c._system, ClienteLlama.SYSTEM_BASE)

    def test_variable_de_entorno_lo_desactiva(self):
        """Permite apagarlo aunque el código lo encienda."""
        os.environ["CON_GLOSARIO"] = "0"
        try:
            c = ClienteLlama(puerto=9, glosario=True)
            self.assertFalse(c.usar_glosario)
        finally:
            del os.environ["CON_GLOSARIO"]

    def test_el_system_prompt_queda_corto(self):
        """El 3B rinde peor con prompts inflados: se vigila el tamaño."""
        c = ClienteLlama(puerto=9, glosario=True)
        self.assertLess(len(c._system), 600,
                        f"system prompt demasiado largo: {len(c._system)} chars")

    def test_glosario_no_arrastra_entradas_de_malestar(self):
        """El glosario es de vocabulario, no de detección: no debe incluir
        modismos de malestar, que ya los maneja el orquestador."""
        c = ClienteLlama(puerto=9)
        # "pal hoyo" es vocabulario neutro de glosa... si se colara como
        # instrucción de detección sería un problema de separación.
        self.assertNotIn("hay_malestar", c._system)


if __name__ == "__main__":
    unittest.main(verbosity=2)
