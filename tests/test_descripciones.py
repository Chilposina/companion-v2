"""
Pruebas de descripciones sin nombre — fallo encontrado con el MODELO REAL.

El 2026-11-23, el Qwen 3B (con el prompt mejorado) extrajo correctamente:
    "La vecina", "el señor", "mama"

Son entidades legitimas, pero NO son nombres propios. El peligro: dos
descripciones iguales se fusionarian en una sola persona.

    "la vecina me trajo pan"      -> vecina A
    "la vecina de arriba me saludo" -> vecina B
    Si se fusionan, el asistente cree que hay una sola vecina.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.memoria import Memoria, AmbiguedadNombre, parece_nombre_propio


class TestDeteccionNombrePropio(unittest.TestCase):

    def test_nombres_propios(self):
        for n in ("María", "Pedro", "Camila", "Sofía", "Elena", "Tomás", "Juana"):
            self.assertTrue(parece_nombre_propio(n), f"'{n}' deberia ser nombre propio")

    def test_descripciones(self):
        for n in ("La vecina", "el señor", "mama", "papá",
                  "la señora del almacén", "el señor del kiosco",
                  "la vecina de arriba", "el doctor"):
            self.assertFalse(parece_nombre_propio(n),
                             f"'{n}' deveria ser descripcion, no nombre propio")

    def test_acentos_y_mayusculas(self):
        self.assertFalse(parece_nombre_propio("LA VECINA"))
        self.assertTrue(parece_nombre_propio("MARÍA"))


class TestDescripcionesNoSeFusionan(unittest.TestCase):
    """El bug que esto previene."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_dos_vecinas_distintas_no_se_fusionan(self):
        self.mem.registrar_persona("La vecina", vinculo="vecina",
                                   texto_literal="la vecina me trajo pan")
        with self.assertRaises(AmbiguedadNombre):
            self.mem.registrar_persona("La vecina", vinculo="vecina",
                                       texto_literal="la vecina de arriba me saludó")

    def test_misma_vecina_si_se_reconoce(self):
        self.mem.registrar_persona("La vecina", vinculo="vecina",
                                   texto_literal="la vecina me trajo pan")
        p = self.mem.registrar_persona("La vecina", vinculo="vecina",
                                       texto_literal="la vecina me trajo pan otra vez")
        self.assertEqual(p["nombre"], "La vecina")

    def test_se_marca_como_sin_nombre(self):
        p = self.mem.registrar_persona("La vecina", vinculo="vecina",
                                       texto_literal="la vecina me trajo pan")
        self.assertTrue(p["sin_nombre"],
                        "Una descripcion debe marcarse sin_nombre=True")

    def test_nombre_propio_no_se_marca(self):
        p = self.mem.registrar_persona("María", vinculo="hija",
                                       texto_literal="mi hija María")
        self.assertFalse(p["sin_nombre"])

    def test_dos_señores_del_kiosco_distintos(self):
        self.mem.registrar_persona("el señor", texto_literal="el señor del kiosco me cobró")
        with self.assertRaises(AmbiguedadNombre):
            self.mem.registrar_persona("el señor", texto_literal="el señor del banco me atendió")


if __name__ == "__main__":
    unittest.main(verbosity=2)
