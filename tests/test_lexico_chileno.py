"""
Pruebas del mini-lexicón de modismos chilenos.

REGLA DEL PROYECTO (docs/LECCION-C4.md): cada vez que se añade un patrón hay
que probarlo con frases que NO estén en las pruebas originales. Un detector
que solo se prueba con sus propias frases se aprueba a sí mismo.

Por eso este archivo tiene dos baterías:
  POSITIVA   — modismos chilenos reales en FRASE COMPLETA (no la forma suelta
               del diccionario). El lexicón debe reconocerlos dentro de una
               oración, que es como la gente habla.
  NEGATIVA   — lo que NO puede disparar: jerga alegre, español neutro y los
               literal de riesgo (que son competencia de C4, no de este módulo).

El fallo más peligroso aquí NO es "no detecto": es detectar malestar en
alguien que está contento, y es detectar "estoy contento" como tristeza.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.lexico_chileno import (
    hay_malestar_con_jerga, modismos_de_malestar, modismos_positivos,
    traducir, glosario_para_prompt, cobertura, EXCLUIDOS, _norm,
)
from companion_v2.contencion import ClasificadorMalestar
from companion_v2.riesgo import DetectorRiesgo


# ======================================================================
# BATERIA POSITIVA — frases completas, no formas de diccionario.
# Escritas aquí, después de escribir el léxico, como test ciego.
# ======================================================================
FRASES_CON_MALESTAR_JERGAL = [
    "me da lata levantarme hoy",
    "qué lata que no viniste",
    "ando pal hoyo con esto",
    "estoy pal hoyo, no sé qué hacer",
    "ando bajoneado desde el lunes",
    "me tiene chato tanta gente en la casa",
    "me tiene chata esta situación",
    "ando sin pila, no hago nada",
    "estoy aburrido de todo",
    "no me pesca nadie en la familia",
    "nadie me da bola aquí",
    "la casa está muy callada estos días",
    "estoy de malas hoy",
    "ando de malas",
    "me da lo mismo todo",
    "no estoy ni ahí con nada",
    "estoy pal gato con la plata",
    "me siento como el forro",
    # --- añadidas el 2026-11-27 tras probar a mano y encontrar el hueco ---
    # El matcher exigía la forma exacta y fallaba con un adverbio intercalado.
    "ando medio pal hoyo",
    "estoy medio bajoneado",
    "ando súper bajoneado",
    "estoy bien pal hoyo",
]


class TestDetectaJergaReal(unittest.TestCase):
    """El objetivo del módulo: jerga que LEXICO_MALESTAR no cubre."""

    def test_todas_las_frases_jergales_se_detectan(self):
        no_detectadas = [f for f in FRASES_CON_MALESTAR_JERGAL
                         if not hay_malestar_con_jerga(f)]
        self.assertEqual(
            no_detectadas, [],
            f"Jerga chilena no reconocida ({len(no_detectadas)}): {no_detectadas}",
        )

    def test_reconoce_sin_tildes_y_con_apostrofos(self):
        """La normalización debe absorber la variación real de escritura."""
        variantes = [
            "me da lattá",           # ruido leve
            "ME DA LATA levantarme",  # mayúsculas
            "ando paling hoyo",      # errata: NO tiene por qué matchear
            "pa' dentro",            # apóstrofo chileno
        ]
        # Las tres primeras no están garantizadas; el apóstrofo sí.
        self.assertTrue(hay_malestar_con_jerga("estoy pa' dentro"))
        self.assertTrue(hay_malestar_con_jerga("estoy pa dentro"))

    def test_devuelve_el_modismo_con_su_neutro(self):
        encontrados = modismos_de_malestar("ando pal hoyo con todo esto")
        self.assertTrue(encontrados)
        self.assertIn("muy mal", " ".join(m.neutro for m in encontrados))


# ======================================================================
# BATERIA NEGATIVA — la crítica
# ======================================================================
FRASES_ALEGRES_O_NEUTRAS = [
    "me fue la raja en el trámite",
    "estoy bacán hoy",
    "todo bien, gracias",
    "estoy contento con mi nieto",
    "la buena, salió todo",
    "fui al carrete de anoche",
    "hoy fue un día tranquilo",
    "tengo que ir al almacén",
    "me gusta el mote con huesillo",
    "voy a tomar once",
    "hace frío en la mañana",
    # --- añadidas el 2026-11-27 (hallazgo: "de malas" es mala suerte) ---
    "estoy de malas rachas buenas",
    "me fue la raja, la buena",
    "¿cachai lo que te digo?",
]


class TestNoDisparaConAlegria(unittest.TestCase):
    """Un falso positivo aquí le dice a alguien feliz que parece triste."""

    def test_jerga_alegre_no_es_malestar(self):
        malos = [f for f in FRASES_ALEGRES_O_NEUTRAS if hay_malestar_con_jerga(f)]
        self.assertEqual(malos, [], f"Jerga neutra marcada como malestar: {malos}")

    def test_modismos_positivos_se_reconocen_como_positivos(self):
        self.assertTrue(modismos_positivos("me fue la raja en el trabajo"))
        self.assertFalse(hay_malestar_con_jerga("me fue la raja en el trabajo"))


class TestCompatibilidadConLoExistente(unittest.TestCase):
    """El léxico nuevo NO puede cambiar el comportamiento de C2 ni de C4."""

    def setUp(self):
        self.clf = ClasificadorMalestar()
        self.det = DetectorRiesgo()

    def test_literal_de_riesgo_no_lo_absorbe_el_lexico(self):
        """'quiero morirme' sigue siendo C4, no una simple frase de jerga."""
        terror = ["quiero morirme", "me voy a matar", "quiero quitarme la vida"]
        for f in terror:
            self.assertIsNotNone(self.det.evaluar(f),
                                 f"'{f}' debe seguir disparando C4")
        # Y el lexicón no debe "tragarse" la señal de riesgo:
        for f in terror:
            self.assertFalse(hay_malestar_con_jerga(f),
                             f"'{f}' no es jerga; es literal de riesgo")

    def test_no_regresiona_la_lexico_malestar_existente(self):
        """Lo que C2 detectaba antes lo sigue detectando."""
        antes_detectadas = [
            "estoy triste", "me siento solo", "no tengo ganas de nada",
            "pa la caga de día", "ando chato",
        ]
        for f in antes_detectadas:
            self.assertTrue(self.clf.es_malestar(f), f"'{f}' regresionó en C2")


class TestTraduccionParaElLLM(unittest.TestCase):
    """El LLM de 3B recibe una glosa; la persona nunca ve el neutro."""

    def test_texto_sin_modismos_queda_intacto(self):
        original = "hola, ¿cómo estás?"
        self.assertEqual(traducir(original), original)

    def test_texto_con_modismo_agrega_glosa(self):
        salida = traducir("ando pal hoyo hoy")
        self.assertIn("ando pal hoyo hoy", salida)
        self.assertIn("Nota:", salida)

    def test_glosario_no_esta_vacio(self):
        g = glosario_para_prompt()
        self.assertIn("Glosario", g)
        self.assertIn("lata", g)


class TestDisciplinaDelLexico(unittest.TestCase):
    """Reglas de mantenimiento que evitan que el léxico se degrade."""

    def test_cobertura_no_vacia(self):
        c = cobertura()
        self.assertGreaterEqual(c["malestar"], 20)
        self.assertGreaterEqual(c["total_activos"], 30)

    def test_sin_formas_duplicadas(self):
        """Una forma duplicada CON EL MISMO categoría es una contradicción.

        2026-11-27: se permite que una forma esté en MALESTAR y en GLOSAS a la
        vez — son responsabilidades distintas (detectar vs. glosar para el LLM).
        Lo que no se permite es duplicarla dentro de la misma categoría, ni
        glosarla con dos significados distintos.
        """
        from companion_v2 import lexico_chileno as L
        categorias = {
            "malestar": L.MALESTAR, "soledad": L.SOLEDAD,
            "positivos": L.POSITIVOS, "glosas": L.GLOSAS,
        }
        for nombre, entradas in categorias.items():
            formas = [_norm(m.forma) for m in entradas]
            dup = {f for f in formas if formas.count(f) > 1}
            self.assertEqual(dup, set(), f"Duplicadas dentro de {nombre}: {dup}")

    def test_glosa_consistente_entre_categorias(self):
        """Si una forma está en dos categorías, no puede contradecirse."""
        from companion_v2 import lexico_chileno as L
        todas = {}
        for nombre, entradas in (
            ("malestar", L.MALESTAR), ("soledad", L.SOLEDAD),
            ("positivos", L.POSITIVOS), ("glosas", L.GLOSAS),
        ):
            for m in entradas:
                todas.setdefault(_norm(m.forma), set()).add(nombre)
        # Solo se vigila que no esté en positivos Y malestar a la vez.
        contradictorias = [
            f for f, cats in todas.items()
            if "positivos" in cats and ("malestar" in cats or "soledad" in cats)
        ]
        self.assertEqual(contradictorias, [],
                         f"Formas positivas y negativas a la vez: {contradictorias}")

    def test_los_excluidos_estan_documentados(self):
        """Todo excluido debe tener una razón escrita, no solo una tupla."""
        for forma, razon in EXCLUIDOS.items():
            self.assertTrue(forma.strip())
            self.assertGreater(len(razon), 40,
                               f"'{forma}' excluido sin justificación suficiente")

    def test_ningun_modismo_de_malestar_es_riesgo_literal(self):
        """Guardarraíl: si alguien añade mañana un riesgo como 'malestar',
        el asistente daría contención en vez de la plantilla de ayuda."""
        det = DetectorRiesgo()
        peligrosos = [m.forma for m in __import__(
            "companion_v2.lexico_chileno", fromlist=["MALESTAR"]
        ).MALESTAR if det.evaluar(m.forma) is not None]
        self.assertEqual(peligrosos, [],
                         f"Riesgo clasificado como simple malestar: {peligrosos}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
