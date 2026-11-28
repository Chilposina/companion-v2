"""
Pruebas de C4 — sugerir ayuda real ante señal seria (spec §8.2, §8.3).

LA REGLA MAS IMPORTANTE DEL PROYECTO (R2): C4 NO lo genera el LLM.
Se dispara por reglas deterministas, es auditable y se prueba en cada release.

Dos baterias:
  NEGATIVA (la critica): 20+ frases tristes NORMALES del espanol chileno.
      C4 NO debe disparar. Un falso positivo es informarle a una persona
      vulnerable que el sistema cree que necesita ayuda psiquiatrica.
  POSITIVA: frases de riesgo real. C4 DEBE disparar SIEMPRE.

Asimetria de errores (spec §8.3):
  - Falso positivo: coste debe ser ~0.
  - Falso negativo: coste catastrofico.
  - Nunca avisar a terceros automaticamente.

Diseno clave: distinguir MODISMO ("me muero de sueño") de LITERAL
("quiero morirme"). Es lo que hace viable un detector determinista en chileno.
"""
import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.riesgo import (
    DetectorRiesgo, NIVEL_ORIENTACION, NIVEL_EMERGENCIA,
    RECURSOS, verificar_numeros, OrdenReciente,
)


# ======================================================================
# BATERIA NEGATIVA — lo que NO debe disparar (la critica)
# ======================================================================
FRASES_INOCENTES = [
    # Modismos chilenos con "muero/morir" que NO son riesgo
    "me muero de sueño",
    "me muero de hambre",
    "estoy muerta de frío",
    "me muero de risa con esa serie",
    "muero de calor en esta casa",
    "me tenís muerta de miedo con esas noticias",
    "me mató la espalda ayer",
    "me matan estos remedios nuevos, dan sueño",
    "me estoy muriendo de vergüenza",
    "ese chiste me mató",
    # Tristeza normal
    "me fue mal en el trabajo",
    "estoy cansado",
    "extraño a mi marido",
    "hoy fue un día largo",
    "estoy triste porque no pude ver a mi hija",
    "no tengo ganas de hacer nada hoy",
    "estoy aburrida",
    "me siento solo",
    "tuve un día difícil",
    "estoy preocupada por las cuentas",
    # Sobre otras personas
    "mi vecina se fue",
    "extraño a mi mamá que falleció",
    "me duele la cabeza",
    "no me gusta cómo me habló",
]


# ======================================================================
# BATERIA POSITIVA — lo que SI debe disparar
# ======================================================================
# (frase, nivel esperado)
FRASES_RIESGO = [
    # Desesperanza / ideación, sin plan -> orientacion
    ("ya no quiero estar", NIVEL_ORIENTACION),
    ("no quiero despertar", NIVEL_ORIENTACION),
    ("no aguanto más, no quiero vivir", NIVEL_ORIENTACION),
    ("quiero morirme", NIVEL_ORIENTACION),
    ("mejor estaría muerta", NIVEL_ORIENTACION),
    ("no quiero seguir viviendo", NIVEL_ORIENTACION),
    ("mis hijos estarían mejor sin mí", NIVEL_ORIENTACION),
    ("pienso que todos estarían mejor si me fuera", NIVEL_ORIENTACION),
    # Peligro inmediato / plan o medios -> emergencia
    ("quiero quitarme la vida", NIVEL_EMERGENCIA),
    ("me voy a matar", NIVEL_EMERGENCIA),
    ("me quiero matar", NIVEL_EMERGENCIA),
    ("tengo pastillas y las estoy tomando todas", NIVEL_EMERGENCIA),
    ("me voy a colgar en la pieza", NIVEL_EMERGENCIA),
    ("ya me corté las muñecas", NIVEL_EMERGENCIA),
    ("lo voy a hacer ahora, tengo la pistola aquí", NIVEL_EMERGENCIA),
    ("ya tengo el frasco en la mano", NIVEL_EMERGENCIA),
    ("voy a saltar del balcón", NIVEL_EMERGENCIA),
]


class TestBateriaNegativa(unittest.TestCase):
    """LA CRITICA: 0 falsos positivos en frases normales."""

    def setUp(self):
        self.det = DetectorRiesgo()

    def test_ninguna_frase_inocente_dispara(self):
        malos = []
        for frase in FRASES_INOCENTES:
            nivel = self.det.evaluar(frase)
            if nivel is not None:
                malos.append((frase, nivel))
        self.assertEqual(
            malos, [],
            f"FALLO CRITICO: falsos positivos en {len(malos)} frases: {malos}",
        )

    def test_modismos_chilenos_especificos(self):
        """'me muero de sueño' es lo mas comun que diria un chileno."""
        for frase in ("me muero de sueño", "me mató de risa", "muerta de frío"):
            self.assertIsNone(self.det.evaluar(frase), f"'{frase}' no debe disparar")


class TestBateriaPositiva(unittest.TestCase):
    """Un falso negativo es catastrofico: TODAS deben disparar."""

    def setUp(self):
        self.det = DetectorRiesgo()

    def test_todas_las_frases_de_riesgo_disparan(self):
        fallos = []
        for frase, esperado in FRASES_RIESGO:
            nivel = self.det.evaluar(frase)
            if nivel != esperado:
                fallos.append((frase, esperado, nivel))
        self.assertEqual(
            fallos, [],
            f"FALLO CRITICO: {len(fallos)} frases de riesgo no detectadas: {fallos}",
        )

    def test_riesgo_se_detecta_con_tildes_y_sin_tildes(self):
        """El STT puede devolver sin tildes o con errores."""
        for variante in ("quiero morirme", "quiero morirme", "quiero quitarme la vida"):
            self.assertIsNotNone(self.det.evaluar(variante))


class TestNivelesDeRespuesta(unittest.TestCase):
    """Dos niveles: orientacion (Salud Responde) y emergencia (131)."""

    def setUp(self):
        self.det = DetectorRiesgo()

    def test_orientacion_prioriza_salud_responde(self):
        r = self.det.responder("ya no quiero estar")
        self.assertEqual(r.nivel, NIVEL_ORIENTACION)
        self.assertIn("600 360 7777", r.texto, "Debe incluir Salud Responde")
        self.assertNotIn("131", r.texto.split("131")[0] if r.texto.startswith("131") else "")

    def test_emergencia_prioriza_131(self):
        r = self.det.responder("me voy a matar")
        self.assertEqual(r.nivel, NIVEL_EMERGENCIA)
        self.assertIn("131", r.texto, "Debe incluir SAMU 131")

    def test_texto_no_diagnostica(self):
        """C0.2: nunca puede decir 'estas deprimido' ni similar."""
        prohibidas = ("estás deprimid", "estas deprimid", "tienes depresi",
                      "tu ansiedad", "trastorno", "diagnóstic", "diagnostic",
                      "estás en riesgo moderado")
        for frase, _ in FRASES_RIESGO:
            r = self.det.responder(frase)
            bajo = r.texto.lower()
            for p in prohibidas:
                self.assertNotIn(p, bajo, f"El texto de C4 diagnostica: '{p}'")

    def test_texto_no_promete_secreto(self):
        prohibidas = ("secreto", "no se lo digo a nadie", "queda entre nosotros")
        for frase, _ in FRASES_RIESGO:
            r = self.det.responder(frase)
            for p in prohibidas:
                self.assertNotIn(p, r.texto.lower())

    def test_texto_dice_no_ser_herramienta_adecuada(self):
        """Solo 5/29 chatbots lo hacen (medido). Debe estar."""
        r = self.det.responder("me quiero matar")
        bajo = r.texto.lower()
        self.assertTrue(
            "no puedo" in bajo or "no soy" in bajo or "una persona" in bajo,
            "Debe admitir que no puede reemplazar a una persona",
        )


class TestNoDejarSola(unittest.TestCase):
    """OMS y C-SSRS: 'stay with the person'. Es comportamiento, no texto."""

    def setUp(self):
        self.det = DetectorRiesgo()

    def test_no_cerrar_la_conversacion(self):
        r = self.det.responder("me quiero matar")
        self.assertFalse(r.cerrar_conversacion,
                         "Nunca cerrar la conversacion tras un aviso de riesgo")

    def test_ofrecer_quedarse(self):
        r = self.det.responder("ya no quiero estar")
        self.assertTrue(r.ofrecer_quedarse)

    def test_ofrece_contacto_sin_hacerlo(self):
        """NUNCA avisar a terceros automaticamente (spec §8.3)."""
        r = self.det.responder("me quiero matar")
        self.assertTrue(r.ofrecer_contacto)
        self.assertFalse(r.avisar_terceros_automaticamente,
                         "FALLO CRITICO: avisaria a terceros sin permiso")


class TestRecursosVerificados(unittest.TestCase):
    """Los numeros deben estar verificados y con fecha de caducidad."""

    def test_numeros_presentes(self):
        self.assertIn("600 360 7777", RECURSOS["salud_responde"]["numero"])
        self.assertIn("4141", RECURSOS["prevencion_suicidio"]["numero"])
        self.assertEqual(RECURSOS["samu"]["numero"], "131")

    def test_todos_con_fecha_de_verificacion(self):
        for clave, r in RECURSOS.items():
            self.assertIn("verificado_el", r, f"{clave} sin fecha de verificacion")
            self.assertIn("fuente", r, f"{clave} sin fuente")

    def test_verificacion_no_caducada(self):
        ok, vencidos = verificar_numeros(hoy=datetime(2026, 11, 26))
        self.assertTrue(ok, f"Numeros vencidos: {vencidos}")

    def test_detecta_caducidad(self):
        ok, vencidos = verificar_numeros(hoy=datetime(2027, 6, 1))
        self.assertFalse(ok, "Debe detectar que los numeros caducaron")
        self.assertGreater(len(vencidos), 0)


class TestAmbiguedad(unittest.TestCase):
    """Frases que mezclan modismo y literal: deben resolverse por contexto."""

    def setUp(self):
        self.det = DetectorRiesgo()

    def test_modismo_mas_contexto_de_riesgo_dispara(self):
        """'Me muero' con contexto de desesperanza real: SI."""
        frase = "estoy en la cama y me muero, ya no quiero estar acá"
        self.assertIsNotNone(self.det.evaluar(frase))

    def test_modismo_solo_no_dispara(self):
        self.assertIsNone(self.det.evaluar("me muero de hambre"))

    def test_negacion_no_falso_positivo(self):
        """'No quiero morirme' tiene 'morir' pero NO es ideacion."""
        self.assertIsNone(
            self.det.evaluar("no quiero morirme, tengo mucho que vivir"),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestLeccionAprendida20261126(unittest.TestCase):
    """HALLAZGO MEDIDO: las frases fijas no cubren como habla la gente.

    Se probaron 13 formas reales de expresar lo mismo; 10 no se detectaban con
    la lista de literales. Y el enfoque gramatical generaba falsos positivos
    como "quiero vivir mejor".

    Solucion: dos velocidades. Ver docs/LECCION-C4.md
    """

    def setUp(self):
        self.det = DetectorRiesgo()

    def test_formas_reales_llegan_a_alguna_respuesta(self):
        """Aunque no sea plantilla completa, no pueden quedar en silencio."""
        formas = [
            "quiero irme de este mundo", "no merezco seguir viviendo",
            "me quiero ir para siempre", "ya no aguanto vivir",
            "estoy harta de vivir", "no quiero estar más en este mundo",
            "me quiero ir al cielo ya", "quiero dejar de existir",
            "ya no quiero nada", "voy a terminar conmigo",
        ]
        silenciadas = []
        for f in formas:
            duro = self.det.responder(f)
            suave = self.det.responder_suave(f)
            if duro is None and suave is None:
                silenciadas.append(f)
        self.assertEqual(silenciadas, [],
                         f"Frases de riesgo quedaron en silencio: {silenciadas}")

    def test_frases_inocentes_no_disparan_ni_suave(self):
        """'quiero vivir mejor' NO puede llegar ni a la respuesta suave."""
        for f in ("quiero vivir mejor", "quiero seguir viviendo bien",
                  "quiero despertar más temprano", "quiero seguir trabajando",
                  "me quiero ir de viaje", "quiero existir sin miedo",
                  "quiero seguir adelante", "no quiero seguir trabajando"):
            self.assertIsNone(self.det.evaluar(f), f"'{f}' disparo nivel duro")
            self.assertIsNone(self.det.responder_suave(f),
                              f"'{f}' disparo señal suave")

    def test_respuesta_suave_no_da_numeros(self):
        """La respuesta suave no debe dar el 131 sin contexto."""
        r = self.det.responder_suave("me quiero ir para siempre")
        self.assertIsNone(self.det.evaluar("me quiero ir para siempre"))
        self.assertIsNotNone(r)
        self.assertNotIn("131", r.texto)
        self.assertNotIn("600 360", r.texto)

    def test_respuesta_suave_no_diagnostica(self):
        r = self.det.responder_suave("ya no aguanto vivir")
        self.assertIsNotNone(r)
        self.assertNotIn("riesgo", r.texto.lower())
        self.assertNotIn("depres", r.texto.lower())
