"""
Pruebas de C5 — memoria de personas (spec §6.4 y §6.5).

Estas pruebas son el CRITERIO DE ACEPTACION de C5, no un extra.
Si algo de aqui falla, C5 no esta cumplido, aunque "parezca" funcionar.

Reglas que se verifican (numeros del spec):
  M1  Solo lo dicho: nombre debe aparecer literal en el texto de la persona.
  M4  Se puede corregir.
  M6  Nada de perfiles de terceros.
  E1  Sin nombre literal, no hay persona.
  E2  El vinculo se guarda solo si se dijo.
  E3  El rol es del relato, no de la persona.
  E4  Un caso de duda no crea dato.
  C5  Cinco categorias; ascenso por vinculo, no por cantidad.
  §6.4-e  Varias personas en una anecdota (tabla puente).
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestExtraccionValidacion(unittest.TestCase):
    """M1 / E1 / E4: el modelo propone, el codigo decide."""

    def setUp(self):
        from companion_v2.memoria import ValidadorExtraccion
        self.val = ValidadorExtraccion()

    def test_nombre_dicho_pasa(self):
        r = self.val.validar(
            "Ayer comí con mi hija María",
            [{"nombre": "María", "vinculo": "hija", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 1)
        self.assertEqual(r.aceptados[0]["nombre"], "María")

    def test_nombre_inventado_se_rechaza(self):
        """E1: si la persona no lo nombró, no existe."""
        r = self.val.validar(
            "Ayer comí con mi hija María",
            [{"nombre": "Juan", "vinculo": "hijo", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 0)
        self.assertEqual(len(r.rechazados), 1)

    def test_substring_no_cuenta(self):
        """Mariana NO debe matchear con María."""
        r = self.val.validar(
            "Hablé con Mariana",
            [{"nombre": "María", "vinculo": "", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 0)

    def test_vinculo_no_respaldado_se_rechaza(self):
        """E2: sin decir el vínculo, no se inventa."""
        r = self.val.validar(
            "Comí con María",
            [{"nombre": "María", "vinculo": "hermana", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 0)

    def test_vinculo_sin_declarar_queda_vacio(self):
        """E2: se puede guardar la persona sin vínculo."""
        r = self.val.validar(
            "Comí con María",
            [{"nombre": "María", "vinculo": "", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 1)
        self.assertEqual(r.aceptados[0]["vinculo"], "")

    def test_acentos_y_mayusculas(self):
        r = self.val.validar(
            "hablé con MARIA",
            [{"nombre": "María", "vinculo": "", "rol": "presente"}],
        )
        self.assertEqual(len(r.aceptados), 1)

    def test_multiples_personas_en_una_frase(self):
        """§6.4-e: tres personas, tres roles."""
        r = self.val.validar(
            "Ayer comí con mi hija María y mi hermano Pedro, y la Rosa estuvo insoportable",
            [
                {"nombre": "María", "vinculo": "hija", "rol": "presente"},
                {"nombre": "Pedro", "vinculo": "hermano", "rol": "presente"},
                {"nombre": "Rosa", "vinculo": "", "rol": "molesta"},
            ],
        )
        self.assertEqual(len(r.aceptados), 3)
        roles = {p["nombre"]: p["rol"] for p in r.aceptados}
        self.assertEqual(roles["Rosa"], "molesta")

    def test_propuesta_vacia_se_rechaza(self):
        r = self.val.validar("hola", [{"nombre": "", "vinculo": "", "rol": ""}])
        self.assertEqual(len(r.aceptados), 0)


class TestCategorias(unittest.TestCase):
    """C5: cinco categorías; ascenso por vínculo, no por cantidad."""

    def setUp(self):
        from companion_v2.memoria import Memoria
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "mem.db"), clave="clave-de-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_categorias_validas(self):
        self.assertEqual(
            set(self.mem.CATEGORIAS),
            {"importante", "familiar", "amistad", "conocido", "no_agrado"},
        )

    def test_persona_nueva_es_conocida(self):
        """Por defecto, nombre nuevo -> conocido."""
        p = self.mem.registrar_persona("María", texto_literal="Hablé con María")
        self.assertEqual(p["categoria"], "conocido")

    def test_pareja_es_importante(self):
        p = self.mem.registrar_persona(
            "Camila", vinculo="polola",
            texto_literal="Hablé con mi polola Camila",
        )
        self.assertEqual(p["categoria"], "importante")

    def test_familiar_por_vinculo(self):
        p = self.mem.registrar_persona(
            "Pedro", vinculo="hermano",
            texto_literal="Mi hermano Pedro",
        )
        self.assertEqual(p["categoria"], "familiar")

    def test_amistad_por_vinculo(self):
        p = self.mem.registrar_persona(
            "Ana", vinculo="amiga",
            texto_literal="Mi amiga Ana",
        )
        self.assertEqual(p["categoria"], "amistad")

    def test_no_agrado(self):
        p = self.mem.registrar_persona(
            "Rosa", categoria="no_agrado",
            texto_literal="La Rosa me cae mal",
        )
        self.assertEqual(p["categoria"], "no_agrado")

    def test_repeticion_sin_afecto_no_asciende(self):
        """La lección: 'la María del almacén' NO se vuelve importante."""
        self.mem.registrar_persona("María", texto_literal="Fui a la María del almacén")
        for _ in range(10):
            self.mem.registrar_mencion("María", texto_literal="la María del almacén", afectiva=False)
        p = self.mem.obtener_persona("María")
        self.assertEqual(p["categoria"], "conocido",
                         "La cantidad sin afecto no es importancia")

    def test_repeticion_con_afecto_sugiere_ascenso(self):
        self.mem.registrar_persona("María", texto_literal="Hablé con María")
        for _ in range(3):
            self.mem.registrar_mencion("María", texto_literal="María me llamó, se preocupó por mí", afectiva=True)
        sugerencia = self.mem.sugerir_ascenso("María")
        self.assertIsNotNone(sugerencia)
        self.assertEqual(sugerencia["propuesta"], "importante")

    def test_corregir_categoria(self):
        """M4: se puede corregir siempre."""
        self.mem.registrar_persona("María", vinculo="hermana",
                                   texto_literal="mi hermana María")
        self.assertEqual(self.mem.obtener_persona("María")["categoria"], "familiar")
        self.mem.corregir_persona("María", vinculo="prima")
        p = self.mem.obtener_persona("María")
        self.assertEqual(p["vinculo"], "prima")

    def test_no_duplica_personas(self):
        self.mem.registrar_persona("María", texto_literal="María")
        self.mem.registrar_persona("María", texto_literal="María otra vez")
        self.assertEqual(len(self.mem.listar_personas()), 1)


class TestAnecdotas(unittest.TestCase):
    """§6.4-e: varias personas en una misma anécdota."""

    def setUp(self):
        from companion_v2.memoria import Memoria
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "mem.db"), clave="clave-de-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_anecdota_con_tres_personas(self):
        self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
        self.mem.registrar_persona("Pedro", vinculo="hermano", texto_literal="mi hermano Pedro")
        self.mem.registrar_persona("Rosa", categoria="no_agrado", texto_literal="la Rosa")

        texto = "Comí con María y Pedro, y la Rosa estuvo insoportable"
        self.mem.registrar_anecdota(
            narrativa=texto, texto_literal=texto,
            personas=[("María", "presente"), ("Pedro", "presente"), ("Rosa", "molesta")],
        )
        anecdotas = self.mem.anecdotas_de("Rosa")
        self.assertEqual(len(anecdotas), 1)
        self.assertEqual(anecdotas[0]["rol"], "molesta")

    def test_rol_no_cambia_categoria(self):
        """E3: el rol es del relato, no de la persona."""
        self.mem.registrar_persona("Rosa", categoria="no_agrado", texto_literal="la Rosa")
        self.mem.registrar_anecdota(
            narrativa="Rosa me ayudó", texto_literal="Rosa me ayudó",
            personas=[("Rosa", "ayudo")],
        )
        # aunque el rol sea positivo, Rosa sigue en no_agrado
        self.assertEqual(self.mem.obtener_persona("Rosa")["categoria"], "no_agrado")

    def test_anecdotas_bidireccional(self):
        self.mem.registrar_persona("María", texto_literal="María")
        self.mem.registrar_persona("Pedro", texto_literal="Pedro")
        self.mem.registrar_anecdota(
            narrativa="María y Pedro vinieron", texto_literal="María y Pedro vinieron",
            personas=[("María", "presente"), ("Pedro", "presente")],
        )
        self.assertEqual(len(self.mem.anecdotas_de("María")), 1)
        self.assertEqual(len(self.mem.anecdotas_de("Pedro")), 1)


class TestPrivacidad(unittest.TestCase):
    """C0.3 / M3 / M6: borrado, sin perfil emocional, sin datos de terceros."""

    def setUp(self):
        from companion_v2.memoria import Memoria
        self.tmp = tempfile.mkdtemp()
        self.db = os.path.join(self.tmp, "mem.db")
        self.mem = Memoria(self.db, clave="clave-de-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_borrar_todo(self):
        self.mem.registrar_persona("María", texto_literal="María")
        self.mem.registrar_anecdota("x", "x", [("María", "presente")])
        self.mem.borrar_todo()
        self.assertEqual(self.mem.listar_personas(), [])
        self.assertEqual(self.mem.listar_anecdotas(), [])

    def test_no_hay_campo_de_estado_emocional(self):
        """M3: no existe columna de estado mental diagnóstico."""
        columnas = self.mem.columnas_de("personas")
        prohibidas = {"diagnostico", "estado_mental", "riesgo", "depresion", "animo"}
        self.assertEqual(columnas & prohibidas, set())

    def test_base_cifrada_no_es_legible_en_plano(self):
        self.mem.registrar_persona("JuanaContrerasSilva", texto_literal="JuanaContrerasSilva")
        self.mem.cerrar()
        with open(self.db, "rb") as f:
            crudo = f.read()
        self.assertNotIn(b"JuanaContrerasSilva", crudo,
                         "El nombre no debe estar en texto plano en el disco")

    def test_clave_incorrecta_no_abre(self):
        from companion_v2.memoria import Memoria, ErrorClave
        self.mem.cerrar()
        with self.assertRaises(ErrorClave):
            Memoria(self.db, clave="clave-equivocada-999")


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestAntiFusion(unittest.TestCase):
    """§6.3: nunca fusionar dos entidades. Bug encontrado en la demo."""

    def setUp(self):
        from companion_v2.memoria import Memoria
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_dos_marias_con_vinculo_distinto_no_se_fusionan(self):
        """Bug real: 'María mi hija' y 'María del almacén' se pisaban."""
        from companion_v2.memoria import AmbiguedadNombre
        self.mem.registrar_persona("María", vinculo="hija",
                                   texto_literal="mi hija María")
        with self.assertRaises(AmbiguedadNombre):
            self.mem.registrar_persona("María", vinculo="vecina",
                                       texto_literal="la María del almacén")

    def test_la_primera_no_cambia_tras_ambiguedad(self):
        from companion_v2.memoria import AmbiguedadNombre
        self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
        try:
            self.mem.registrar_persona("María", vinculo="vecina", texto_literal="la vecina María")
        except AmbiguedadNombre:
            pass
        self.assertEqual(self.mem.obtener_persona("María")["vinculo"], "hija")

    def test_mismo_vinculo_si_se_actualiza(self):
        """Repetir el mismo vínculo no es ambigüedad."""
        self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
        p = self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María otra vez")
        self.assertEqual(p["categoria"], "familiar")


class TestRolRechazo(unittest.TestCase):
    """§6.4-b: la persona dice que le cae mal -> no_agrado. Bug de la demo."""

    def setUp(self):
        from companion_v2.memoria import Memoria
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_rol_molesta_entra_a_no_agrado(self):
        p = self.mem.registrar_persona(
            "Rosa", rol="molesta", texto_literal="la Rosa estuvo insoportable",
        )
        self.assertEqual(p["categoria"], "no_agrado")

    def test_vinculo_explicito_gana_sobre_rol(self):
        """Una pareja de la que se queja sigue siendo pareja."""
        p = self.mem.registrar_persona(
            "Camila", vinculo="polola", rol="molesta",
            texto_literal="mi polola Camila estuvo insoportable",
        )
        self.assertEqual(p["categoria"], "importante")
