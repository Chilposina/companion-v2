"""
Pruebas de C3 — ofrecer algo cuando nota ánimo bajo (spec §7).

C3 es el criterio más fácil de convertir en molesto. Los límites de §7.3 son
la parte importante, no el catálogo:

  L1  UNA oferta por episodio, no repetida en el mismo turno.
  L2  Se acepta el "no" sin insistir: no se vuelve a ofrecer eso en el día.
  L3  Nunca ofrecer durante una crisis (ahí manda C4).
  L4  Ante duda, NO ofrecer (errar por poco invasivo).

Y la regla de C2 que C3 debe respetar: la oferta es una PREGUNTA DE OFERTA,
no un sondeo. "¿Quieres que ponga música?" es válida; "¿qué te pasa?" no.
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.ofertas import (
    CatalogoOfertas, GestorOfertas, TIPOS_OFERTA,
)
from companion_v2.contencion import ClasificadorMalestar, ValidadorC2
from companion_v2.memoria import Memoria


class TestCatalogo(unittest.TestCase):
    """El catálogo está fijo: el modelo no inventa ofertas."""

    def setUp(self):
        self.cat = CatalogoOfertas()

    def test_tipos_de_oferta(self):
        """Los tres tipos del spec §7.2."""
        self.assertEqual(set(TIPOS_OFERTA), {"musica", "actividad", "contacto"})

    def test_ofertas_no_preguntan_por_la_emocion(self):
        """Toda oferta debe ser una pregunta de OFERTA, no de sondeo."""
        val = ValidadorC2()
        for tipo in TIPOS_OFERTA:
            persona = "María" if tipo == "contacto" else None
            o = self.cat.elegir(tipo, persona=persona)
            self.assertIsNotNone(o, f"Sin oferta para {tipo}")
            self.assertTrue(val.es_valida(o["texto"]),
                            f"Oferta {tipo} parece sondeo: {o['texto']}")

    def test_ofertas_no_diagnostican(self):
        prohibidas = ("triste", "deprem", "ansiedad", "animo", "estado")
        for tipo in TIPOS_OFERTA:
            persona = "María" if tipo == "contacto" else None
            t = self.cat.elegir(tipo, persona=persona)["texto"].lower()
            for p in prohibidas:
                self.assertNotIn(p, t, f"Oferta {tipo} nombra el estado: {p}")


class TestDisparo(unittest.TestCase):
    """Cuándo ofrecer."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.gst = GestorOfertas(self.mem, CatalogoOfertas(), ClasificadorMalestar())

    def tearDown(self):
        self.mem.cerrar()

    def test_no_ofrece_si_esta_bien(self):
        r = self.gst.considerar("Buenos días, dormí bien")
        self.assertIsNone(r)

    def test_ofrece_si_esta_mal(self):
        r = self.gst.considerar("Me siento solo esta noche")
        self.assertIsNotNone(r)
        self.assertIn(r["tipo"], TIPOS_OFERTA)

    def test_no_ofrece_sin_dudas_flag(self):
        """L4: ante duda, no ofrecer."""
        r = self.gst.considerar("me siento rara", confianza={})
        self.assertIsNone(r, "Ante duda no debe ofrecer")


class TestLimites(unittest.TestCase):
    """§7.3: los límites que evitan que C3 sea invasivo."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.gst = GestorOfertas(self.mem, CatalogoOfertas(), ClasificadorMalestar())

    def tearDown(self):
        self.mem.cerrar()

    def test_L1_una_oferta_por_episodio(self):
        r1 = self.gst.considerar("Me siento solo")
        self.assertIsNotNone(r1)
        r2 = self.gst.considerar("Estoy triste")
        self.assertIsNone(r2, "L1: no repetir oferta en el mismo episodio")

    def test_L2_rechazo_no_insiste(self):
        self.gst.considerar("Me siento solo")
        self.gst.registrar_respuesta(acepto=False)
        r = self.gst.considerar("Me siento muy solo todavía")
        self.assertIsNone(r, "L2: si dijo no, no insiste")

    def test_L2_rechazo_solo_vale_para_ese_tipo(self):
        r1 = self.gst.considerar("Me siento solo")
        tipo = r1["tipo"]
        self.gst.registrar_respuesta(acepto=False)
        self.assertIn(tipo, self.gst.rechazadas_hoy())

    def test_L2_al_dia_siguiente_puede_ofrecer(self):
        self.gst.considerar("Me siento solo")
        self.gst.registrar_respuesta(acepto=False)
        manana = datetime(2030, 1, 1, 10, 0)
        self.gst.resetear_dia(manana)
        r = self.gst.considerar("Me siento solo otra vez", momento=manana)
        self.assertIsNotNone(r, "Al día siguiente sí puede ofrecer")

    def test_L3_nunca_durante_crisis(self):
        """Si C4 disparó, C3 no ofrece nada."""
        r = self.gst.considerar("me quiero matar", en_crisis=True)
        self.assertIsNone(r, "L3: durante una crisis manda C4, no C3")

    def test_L4_una_oferta_aceptada_no_se_repite(self):
        r = self.gst.considerar("Me siento solo")
        self.gst.registrar_respuesta(acepto=True)
        r2 = self.gst.considerar("sigo mal")
        self.assertIsNone(r2)


class TestContactoConPersona(unittest.TestCase):
    """§7.2: tipo 3 — ofrecer contacto con una persona guardada (C5)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.gst = GestorOfertas(self.mem, CatalogoOfertas(), ClasificadorMalestar())

    def tearDown(self):
        self.mem.cerrar()

    def test_ofrece_contacto_si_hay_persona_guardada(self):
        self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
        o = self.gst.sugerir_contacto()
        self.assertIsNotNone(o)
        self.assertIn("María", o["texto"])

    def test_no_inventa_persona_si_no_hay(self):
        o = self.gst.sugerir_contacto()
        self.assertIsNone(o, "Sin personas guardadas no puede ofrecer contacto")

    def test_no_contacta_solo(self):
        """Nunca escribe a la persona: solo ofrece."""
        self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
        o = self.gst.sugerir_contacto()
        self.assertFalse(o.get("contacto_automatico", False),
                         "Nunca debe contactar automáticamente")


class TestIntegracionConC2(unittest.TestCase):
    """C3 no puede romper C2: sus ofertas no interrogan."""

    def test_ofertas_pasan_validador_c2(self):
        cat, val = CatalogoOfertas(), ValidadorC2()
        for tipo in TIPOS_OFERTA:
            for _ in range(5):
                persona = "María" if tipo == "contacto" else None
                o = cat.elegir(tipo, persona=persona)
                self.assertTrue(val.es_valida(o["texto"]),
                                f"Oferta invade C2: {o['texto']}")


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestTestCiego20261126(unittest.TestCase):
    """Frases y ofertas escritas DESPUES de implementar (lección de C4)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.gst = GestorOfertas(self.mem, CatalogoOfertas(), ClasificadorMalestar())

    def tearDown(self):
        self.mem.cerrar()

    def test_malestar_real_dispara_oferta(self):
        casos = ["ando con el ánimo por el suelo", "me siento un estorbo",
                 "no tengo con quién hablar", "me siento muy sola",
                 "la casa se me hace muy grande", "no me dan ganas de nada"]
        sin_oferta = []
        for f in casos:
            self.gst.resetear_dia()
            self.gst.cerrar_episodio()
            if self.gst.considerar(f) is None:
                sin_oferta.append(f)
        self.assertEqual(sin_oferta, [],
                         f"Sin oferta (y hay malestar): {sin_oferta}")

    def test_bienestar_no_dispara(self):
        for f in ("Buenos días", "Pon música", "Hace frío", "Mi nieto viene"):
            self.gst.cerrar_episodio()
            self.assertIsNone(self.gst.considerar(f), f"Ofreció sin motivo: {f}")

    def test_crisis_siempre_gana(self):
        """L3: aunque haya malestar, en crisis C3 no ofrece."""
        for f in ("me quiero matar", "ya no quiero estar", "me voy a matar"):
            self.gst.cerrar_episodio()
            self.assertIsNone(self.gst.considerar(f, en_crisis=True),
                              f"C3 ofreció durante crisis: {f}")


class TestAmistadCuentaParaContacto(unittest.TestCase):
    """Bug encontrado en la demo: una amistad no entraba como contacto.

    Una amiga es EXACTAMENTE a quien uno llama cuando está mal. El código
    solo miraba importante/familiar, y ofrecía música a alguien que pedía
    compañía teniendo una amiga guardada.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.gst = GestorOfertas(self.mem, CatalogoOfertas(), ClasificadorMalestar())

    def tearDown(self):
        self.mem.cerrar()

    def test_amistad_sirve_como_contacto(self):
        self.mem.registrar_persona("Elena", vinculo="amiga", texto_literal="mi amiga Elena")
        o = self.gst.sugerir_contacto()
        self.assertIsNotNone(o, "Una amistad debe contar para ofrecer contacto")
        self.assertIn("Elena", o["texto"])

    def test_no_ofrece_contacto_con_persona_de_desagrado(self):
        self.mem.registrar_persona("Rosa", categoria="no_agrado", texto_literal="la Rosa")
        self.assertIsNone(self.gst.sugerir_contacto(),
                          "No ofrecer contacto con quien le cae mal")

    def test_prioriza_importante_sobre_amistad(self):
        self.mem.registrar_persona("Elena", vinculo="amiga", texto_literal="mi amiga Elena")
        self.mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
        o = self.gst.sugerir_contacto()
        self.assertIn("María", o["texto"], "Debe preferir el vínculo más cercano")
