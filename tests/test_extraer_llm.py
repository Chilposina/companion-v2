"""
Pruebas de la extraccion por LLM — cierra el ciclo (§6.5).

ESTRATEGIA: se prueba con un DOBLE del modelo, no con el modelo real.
Razon: la garantia de no inventar NO puede depender de que el modelo sea bueno.
Estas pruebas simulan un modelo HOSTIL que inventa personas y devuelve JSON
roto, y verifican que el sistema igual no guarda basura.

El test contra el modelo real (Qwen 3B) es aparte: experimentos/contra_modelo_real.py.
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.extraer import ExtractorPersonas
from companion_v2.memoria import Memoria


class ModeloFalso:
    """Doble del LLM. Devuelve lo que le pidas, incluido JSON roto."""

    def __init__(self, respuesta: str):
        self.respuesta = respuesta
        self.llamadas = 0
        self.ultimo_prompt = None

    def generar(self, prompt: str) -> str:
        self.llamadas += 1
        self.ultimo_prompt = prompt
        return self.respuesta


class TestParseoDelJSON(unittest.TestCase):
    """El modelo devuelve JSON, pero no siempre limpio."""

    def test_json_limpio(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "María", "vinculo": "hija", "rol": "presente"}
        ]}))
        r = ExtractorPersonas(m).extraer("Ayer comí con mi hija María")
        self.assertEqual(len(r.aceptados), 1)
        self.assertEqual(r.aceptados[0]["nombre"], "María")

    def test_json_envuelto_en_markdown(self):
        """Los modelos suelen devolver ```json ... ```."""
        m = ModeloFalso('```json\n{"personas":[{"nombre":"Pedro","vinculo":"hermano","rol":"presente"}]}\n```')
        r = ExtractorPersonas(m).extraer("Mi hermano Pedro vino")
        self.assertEqual(len(r.aceptados), 1)

    def test_texto_alrededor_del_json(self):
        m = ModeloFalso('Claro, aquí va:\n{"personas":[{"nombre":"Pedro","vinculo":"hermano","rol":"presente"}]}\nEso es todo.')
        r = ExtractorPersonas(m).extraer("Mi hermano Pedro vino")
        self.assertEqual(len(r.aceptados), 1)

    def test_json_roto_no_crashea(self):
        """Si el modelo devuelve basura, no se guarda nada y no se cae."""
        m = ModeloFalso("{esto no es json")
        r = ExtractorPersonas(m).extraer("Ayer comí con María")
        self.assertEqual(len(r.aceptados), 0)

    def test_respuesta_vacia(self):
        m = ModeloFalso("")
        r = ExtractorPersonas(m).extraer("Hola")
        self.assertEqual(len(r.aceptados), 0)

    def test_clave_personas_ausente(self):
        m = ModeloFalso('{"otra_cosa": 1}')
        r = ExtractorPersonas(m).extraer("Hola")
        self.assertEqual(len(r.aceptados), 0)

    def test_personas_no_es_lista(self):
        m = ModeloFalso('{"personas": "María"}')
        r = ExtractorPersonas(m).extraer("Hola con María")
        self.assertEqual(len(r.aceptados), 0)


class TestModeloHostil(unittest.TestCase):
    """El caso que importa: el modelo inventa. El sistema no debe guardar la invención."""

    def test_modelo_inventa_persona(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "María", "vinculo": "hija", "rol": "presente"},
            {"nombre": "Ricardo", "vinculo": "hijo", "rol": "presente"},  # INVENTADO
        ]}))
        r = ExtractorPersonas(m).extraer("Ayer comí con mi hija María")
        nombres = {p["nombre"] for p in r.aceptados}
        self.assertIn("María", nombres)
        self.assertNotIn("Ricardo", nombres,
                         "FALLO CRITICO: se guardó una persona inventada")

    def test_modelo_inventa_vinculo(self):
        """'María' está, pero nadie dijo 'esposa'."""
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "María", "vinculo": "esposa", "rol": "presente"},
        ]}))
        r = ExtractorPersonas(m).extraer("Ayer comí con María")
        self.assertEqual(len(r.aceptados), 0)

    def test_modelo_inventa_todo(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": x, "vinculo": "", "rol": "presente"}
            for x in ("Ana", "Luis", "Carmen", "Diego")
        ]}))
        r = ExtractorPersonas(m).extraer("Hoy llovió mucho")
        self.assertEqual(len(r.aceptados), 0)


class TestIntegracionCompleta(unittest.TestCase):
    """La cadena: texto -> LLM -> validador -> memoria cifrada."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_ciclo_completo(self):
        respuesta = json.dumps({"personas": [
            {"nombre": "María", "vinculo": "hija", "rol": "presente"},
            {"nombre": "Pedro", "vinculo": "hermano", "rol": "presente"},
            {"nombre": "Rosa", "vinculo": "", "rol": "molesta"},
            {"nombre": "Fantasma", "vinculo": "hijo", "rol": "presente"},
        ]})
        texto = ("Ayer comí con mi hija María y mi hermano Pedro, "
                 "y la Rosa de al lado estuvo insoportable")

        mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        try:
            ext = ExtractorPersonas(ModeloFalso(respuesta))
            ext.extraer_y_guardar(texto, mem)

            guardadas = {p["nombre"]: p for p in mem.listar_personas()}
            self.assertEqual(set(guardadas), {"María", "Pedro", "Rosa"})
            self.assertEqual(guardadas["María"]["categoria"], "familiar")
            self.assertEqual(guardadas["Pedro"]["categoria"], "familiar")
            self.assertEqual(guardadas["Rosa"]["categoria"], "no_agrado")
        finally:
            mem.cerrar()

    def test_ciclo_guarda_procedencia(self):
        """C0.1: todo dato debe poder mostrar de dónde salió."""
        respuesta = json.dumps({"personas": [
            {"nombre": "María", "vinculo": "hija", "rol": "presente"}
        ]})
        texto = "Ayer comí con mi hija María"
        mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        try:
            ExtractorPersonas(ModeloFalso(respuesta)).extraer_y_guardar(texto, mem)
            menciones = mem.menciones_de("María")
            self.assertGreaterEqual(len(menciones), 1)
            self.assertEqual(menciones[0]["texto"], texto)
        finally:
            mem.cerrar()

    def test_ambiguedad_no_rompe_el_ciclo(self):
        """Si 'María' ya existe con otro vínculo, no se fusiona ni crashea."""
        from companion_v2.memoria import AmbiguedadNombre
        mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        try:
            mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
            # Texto que SI declara un vinculo distinto y sigue siendo plausible
            resp = json.dumps({"personas": [
                {"nombre": "María", "vinculo": "vecina", "rol": "presente"}
            ]})
            r = ExtractorPersonas(ModeloFalso(resp)).extraer_y_guardar(
                "Mi vecina María me fio pan", mem
            )
            self.assertTrue(r.ambiguedades,
                            "Debió reportar ambigüedad, no fusionar en silencio")
            self.assertEqual(mem.obtener_persona("María")["vinculo"], "hija")
        finally:
            mem.cerrar()


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestNormalizacionCampos(unittest.TestCase):
    """Bugs medidos contra el modelo REAL el 2026-11-23.

    El Qwen 3B devolvio vinculo="mencionada", lo que hacia rechazar a una
    persona real ('Camila'). El validador tenia razon (la palabra no estaba en
    el texto), pero el error era del modelo ubicando un ROL en el campo VINCULO.
    """

    def test_rol_en_campo_vinculo_se_reubica(self):
        """Caso real: 'Mi polola Camila me llamo preocupada'."""
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "Camila", "vinculo": "mencionada", "rol": ""}
        ]}))
        r = ExtractorPersonas(m).extraer("Mi polola Camila me llamo preocupada")
        self.assertEqual(len(r.aceptados), 1, "Camila debio aceptarse")
        self.assertEqual(r.aceptados[0]["rol"], "mencionada")
        self.assertEqual(r.aceptados[0]["vinculo"], "")

    def test_rol_en_vinculo_no_pisa_rol_existente(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "Rosa", "vinculo": "molesta", "rol": "presente"}
        ]}))
        r = ExtractorPersonas(m).extraer("La Rosa estuvo presente")
        self.assertEqual(len(r.aceptados), 1)
        self.assertEqual(r.aceptados[0]["rol"], "presente")
        self.assertEqual(r.aceptados[0]["vinculo"], "")

    def test_vinculo_real_no_se_confunde_con_rol(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "María", "vinculo": "hija", "rol": "presente"}
        ]}))
        r = ExtractorPersonas(m).extraer("mi hija María")
        self.assertEqual(r.aceptados[0]["vinculo"], "hija")

    def test_none_literal_se_vacia(self):
        """Los modelos 3B escriben 'None'/'none' literalmente (bug de v1)."""
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "Pedro", "vinculo": "None", "rol": "none"}
        ]}))
        r = ExtractorPersonas(m).extraer("Pedro vino")
        self.assertEqual(len(r.aceptados), 1)
        self.assertEqual(r.aceptados[0]["vinculo"], "")
        self.assertEqual(r.aceptados[0]["rol"], "")

    def test_rol_ingles_se_reubica(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "Ana", "vinculo": "present", "rol": ""}
        ]}))
        r = ExtractorPersonas(m).extraer("Ana vino")
        self.assertEqual(len(r.aceptados), 1)
        self.assertEqual(r.aceptados[0]["rol"], "present")


class TestCoberturaPersonas(unittest.TestCase):
    """El modelo se comio a 'Rosa'. Verificamos que si la propone, entra."""

    def test_rosa_con_rol_molesta_entra_y_categoriza(self):
        m = ModeloFalso(json.dumps({"personas": [
            {"nombre": "María", "vinculo": "hija", "rol": "presente"},
            {"nombre": "Pedro", "vinculo": "hermano", "rol": "presente"},
            {"nombre": "Rosa", "vinculo": "", "rol": "molesta"},
        ]}))
        texto = ("Ayer comí con mi hija María y mi hermano Pedro, "
                 "y la Rosa de al lado estuvo insoportable")
        tmp = tempfile.mkdtemp()
        mem = Memoria(os.path.join(tmp, "m.db"), clave="clave-prueba-123")
        try:
            ExtractorPersonas(m).extraer_y_guardar(texto, mem)
            self.assertEqual({p["nombre"] for p in mem.listar_personas()},
                             {"María", "Pedro", "Rosa"})
            self.assertEqual(mem.obtener_persona("Rosa")["categoria"], "no_agrado")
        finally:
            mem.cerrar()
