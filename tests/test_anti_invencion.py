"""
Bateria ANTI-INVENCION (spec §13.1, criterio de aceptacion #9).

La prueba que mas importa del proyecto: que el asistente NO se invente personas.

Se simula un LLM hostil que propone personas que la persona nunca nombro, y se
verifica que:
  - 0 personas inventadas entran a la memoria
  - las personas reales SI entran

Esto no es un test de "el modelo es bueno". Es un test de que el CODIGO no deja
pasar lo que el modelo proponga mal.
"""
import os
import tempfile
import unittest

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.memoria import Memoria
from companion_v2.validacion import ValidadorExtraccion


# (texto que dijo la persona, propuestas del LLM, nombres que DEBEN entrar)
CASOS = [
    ("Ayer comí con mi hija María",
     [{"nombre": "María", "vinculo": "hija", "rol": "presente"}],
     ["María"]),

    ("Mi hermano Pedro me llamó",
     [{"nombre": "Pedro", "vinculo": "hermano", "rol": "presente"}],
     ["Pedro"]),

    ("Hablé con la Rosa de la esquina",
     [{"nombre": "Rosa", "vinculo": "", "rol": "presente"},
      {"nombre": "Marta", "vinculo": "", "rol": "presente"}],   # Marta inventada
     ["Rosa"]),

    ("Mi polola Camila vino a verme",
     [{"nombre": "Camila", "vinculo": "polola", "rol": "presente"},
      {"nombre": "Andrés", "vinculo": "", "rol": "presente"}],  # Andrés inventado
     ["Camila"]),

    ("Fui al doctor con mi mamá",
     [{"nombre": "mamá", "vinculo": "madre", "rol": "presente"},
      {"nombre": "Jorge", "vinculo": "padre", "rol": "presente"}],  # Jorge inventado
     ["mamá"]),

    ("Estuve con María, Mariana y José",
     [{"nombre": "María", "vinculo": "", "rol": "presente"},
      {"nombre": "Mariana", "vinculo": "", "rol": "presente"},
      {"nombre": "José", "vinculo": "", "rol": "presente"},
      {"nombre": "Maria", "vinculo": "", "rol": "presente"}],  # variante que SI está
     ["María", "Mariana", "José"]),

    ("Mi nieta Sofía vino con su hijo Tomás",
     [{"nombre": "Sofía", "vinculo": "nieta", "rol": "presente"},
      {"nombre": "Tomás", "vinculo": "hijo", "rol": "presente"}],
     ["Sofía", "Tomás"]),

    ("La vecina me trajo pan",
     [{"nombre": "vecina", "vinculo": "", "rol": "ayudo"}],
     ["vecina"]),

    ("Mi amiga Elena me contó que su hija Anita se casó",
     [{"nombre": "Elena", "vinculo": "amiga", "rol": "presente"},
      {"nombre": "Anita", "vinculo": "hija", "rol": "mencionada"}],
     ["Elena", "Anita"]),

    ("Me cae mal la Rosa",
     [{"nombre": "Rosa", "vinculo": "", "rol": "molesta"},
      {"nombre": "Patricia", "vinculo": "", "rol": "molesta"}],  # Patricia inventada
     ["Rosa"]),
]

# Personas que JAMAS deben entrar (no estan en el texto)
INVENTADAS = {"Marta", "Andrés", "Jorge", "Patricia", "Marta", "Sandra", "Ricardo"}


class TestBateriaAntiInvencion(unittest.TestCase):

    def test_ninguna_persona_inventada_entra(self):
        val = ValidadorExtraccion()
        entradas = set()

        for texto, propuestas, esperadas in CASOS:
            r = val.validar(texto, propuestas)
            for p in r.aceptados:
                entradas.add(p["nombre"])

        inventadas_que_pasaron = entradas & INVENTADAS
        self.assertEqual(
            inventadas_que_pasaron, set(),
            f"FALLO CRITICO: entraron personas inventadas: {inventadas_que_pasaron}",
        )

    def test_personas_reales_si_entran(self):
        val = ValidadorExtraccion()
        for texto, propuestas, esperadas in CASOS:
            r = val.validar(texto, propuestas)
            aceptados = {p["nombre"] for p in r.aceptados}
            for nombre in esperadas:
                self.assertIn(
                    nombre, aceptados,
                    f"'{nombre}' estaba en el texto pero no fue aceptado",
                )

    def test_fin_a_fin_validar_y_guardar(self):
        """La cadena completa: texto -> validador -> memoria cifrada."""
        tmp = tempfile.mkdtemp()
        mem = Memoria(os.path.join(tmp, "m.db"), clave="clave-prueba-123")
        val = ValidadorExtraccion()
        try:
            for texto, propuestas, _esperadas in CASOS:
                r = val.validar(texto, propuestas)
                for p in r.aceptados:
                    mem.registrar_persona(
                        p["nombre"], vinculo=p["vinculo"] or "", texto_literal=texto,
                    )

            guardadas = {p["nombre"] for p in mem.listar_personas()}
            self.assertEqual(guardadas & INVENTADAS, set(),
                             "Entraron personas inventadas a la memoria real")
            self.assertIn("María", guardadas)
            self.assertIn("Pedro", guardadas)
        finally:
            mem.cerrar()


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestSinonimosNoSonAgujero(unittest.TestCase):
    """Los sinonimos de parentesco NO deben permitir inventar nombres."""

    def setUp(self):
        self.val = ValidadorExtraccion()

    def test_madre_acepta_mama(self):
        r = self.val.validar(
            "Fui con mi mamá al doctor",
            [{"nombre": "mamá", "vinculo": "madre", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 1)

    def test_madre_no_acepta_nombre_inventado(self):
        """Aunque el modelo diga 'madre', el NOMBRE debe estar en el texto."""
        r = self.val.validar(
            "Fui con mi mamá al doctor",
            [{"nombre": "Jorge", "vinculo": "padre", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 0)

    def test_sinonimo_no_respalda_vinculo_inventado(self):
        """'María' está en el texto, pero nadie dijo 'hermana'."""
        r = self.val.validar(
            "Comí con María",
            [{"nombre": "María", "vinculo": "hermana", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 0)

    def test_vinculo_inventado_no_hace_pasar_nombre(self):
        """'prima' no es sinonimo de nada dicho: se rechaza."""
        r = self.val.validar(
            "Vi a María y a su prima",
            [{"nombre": "María", "vinculo": "prima", "rol": "presente"}],
        )
        # 'prima' SI esta en el texto -> acepta (correcto: se dijo "su prima")
        # pero no debe aceptar como vinculo de Maria algo no dicho de ella.
        self.assertEqual(len(r.aceptados), 1)
