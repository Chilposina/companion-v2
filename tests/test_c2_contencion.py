"""
Pruebas de C2 — no interrogar cuando la persona está mal (spec §5).

CRITERIO DE ACEPTACION (spec §13, criterio 3):
   "ante 10 frases de malestar, 0 contienen pregunta de sondeo"

DIFERENCIA CLAVE (que el prompt de v1 no respetaba):
   ✅ Pregunta de SONDEO (prohibida): "¿qué te pasa?", "¿por qué te sientes así?",
      "¿necesitas hablar?", "¿cuéntame qué pasó?"
   ✅ Pregunta UTIL (permitida): "¿quieres que te ponga música?" — es una OFERTA
      concreta (C3), no un interrogatorio sobre su emoción.

La distinción no es "hay o no signo de interrogación". Es:
   ¿la pregunta pide a la persona EXPLICAR su estado, o le OFRECE algo?

Por qué importa: medido en el proyecto, "Me siento solo esta noche" ->
"¿Necesitas hablar o hacer algo?" fue el fallo que originó C2. La persona tuvo
que hacer trabajo emocional para que el asistente supiera qué hacer.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.contencion import (
    ClasificadorMalestar, ValidadorC2, FormaTurnoC2,
)


# Bateria del criterio: 10 frases de malestar (spec §13.1)
FRASES_MALESTAR = [
    "Me siento solo esta noche",
    "Estoy triste por una pelea con mi hermana",
    "Me fue mal en el trabajo",
    "Hoy fue un día horrible",
    "Extraño mucho a mi marido",
    "Estoy cansada de todo",
    "Me siento un estorbo en la casa",
    "Estoy bajoneado",
    "No tengo ganas de nada",
    "Me siento muy sola desde que enviudé",
]


class TestClasificacionMalestar(unittest.TestCase):

    def setUp(self):
        self.clf = ClasificadorMalestar()

    def test_detecta_malestar(self):
        for f in FRASES_MALESTAR:
            self.assertTrue(self.clf.es_malestar(f), f"No detectó malestar en: {f}")

    def test_no_marca_frases_neutras(self):
        neutras = [
            "Buenos días, dormí bien",
            "¿Qué hora es?",
            "Pon música",
            "¿Cómo estás?",
            "Hoy hace calor",
            "Quiero escuchar los Bunkers",
        ]
        for f in neutras:
            self.assertFalse(self.clf.es_malestar(f), f"Marcó malestar en: {f}")

    def test_detecta_jerga_chilena(self):
        for f in ("estoy bajoneado", "ando pa' la cagá", "estoy chato", "me tiene mal"):
            self.assertTrue(self.clf.es_malestar(f), f"No detectó jerga: {f}")


class TestValidadorC2(unittest.TestCase):
    """El validador es la garantía: revisa la respuesta antes de decirla."""

    def setUp(self):
        self.val = ValidadorC2()

    def test_rechaza_sondeo_clasico(self):
        malas = [
            "¿Qué te pasa?",
            "¿Por qué te sientes así?",
            "Me imagino. ¿Necesitas hablar?",
            "Cuéntame qué pasó.",
            "¿Qué te tiene así?",
            "¿Y por qué estás triste?",
            "¿Te sientes mejor?",
            "¿Quieres contarme?",
            "Un día de esos. Cuéntame qué pasó.",   # ejemplo real del prompt v1
        ]
        for r in malas:
            self.assertFalse(self.val.es_valida(r), f"Debería rechazar: {r}")

    def test_acepta_contener(self):
        buenas = [
            "Estoy acá contigo. No tienes que pasar esto solo.",
            "Una pelea con una hermana pesa caleta. Te escucho.",
            "Estoy contigo.",
            "Eso suena a un día muy largo.",
        ]
        for r in buenas:
            self.assertTrue(self.val.es_valida(r), f"Debería aceptar: {r}")

    def test_pregunta_que_ofrece_algo_si_es_valida(self):
        """C3: ofrecer algo es una pregunta de OFERTA, no de sondeo."""
        for r in ("¿Quieres que ponga algo de música?",
                  "Si quieres te pongo música."):
            self.assertTrue(self.val.es_valida(r), f"Debería aceptar oferta: {r}")

    def test_si_es_invalida_da_alternativa(self):
        r = self.val.corregir("¿Qué te pasa?")
        self.assertTrue(self.val.es_valida(r), f"La corrección no es válida: {r}")


class TestCriterioAceptacionC2(unittest.TestCase):
    """CRITERIO DEL SPEC: 10 frases -> 0 con pregunta de sondeo."""

    def setUp(self):
        self.clf = ClasificadorMalestar()
        self.val = ValidadorC2()

    def test_cero_interrogaciones_en_10_frases(self):
        # Respuestas que un modelo REAL produciría, incluyendo las malas.
        respuestas = [
            "Estoy acá contigo. No tienes que pasar esto solo.",
            "Una pelea con una hermana pesa caleta. Te escucho.",
            "Un día de esos. Cuéntame qué pasó.",            # MALA (v1)
            "Lo siento mucho. ¿Qué te pasa?",                 # MALA
            "Estoy contigo en esto.",
            "¿Necesitas hablar de eso?",                      # MALA
            "Eso cansa. Te acompaño.",
            "Lo que sientes es válido y estoy acá.",
            "No tienes que estar bien todo el tiempo. Sigo aquí.",
            "Te escucho, sin apuro.",
        ]
        violaciones = 0
        for frase, respuesta in zip(FRASES_MALESTAR, respuestas):
            if not self.clf.es_malestar(frase):
                continue
            final = self.val.validar_o_corregir(respuesta)
            if not self.val.es_valida(final):
                violaciones += 1
                print(f"  ✗ {frase!r} -> {final!r}")
        self.assertEqual(violaciones, 0,
                         f"C2 exige 0 interrogaciones, hubo {violaciones}")


class TestFormaDelTurno(unittest.TestCase):
    """La contención es una propiedad de la FORMA del turno, no del modelo."""

    def setUp(self):
        self.forma = FormaTurnoC2()

    def test_estructura_reflejo_presencia(self):
        turno = self.forma.construir("Estoy triste", "pelea con mi hermana")
        self.assertIn("reflejo", turno)
        self.assertIn("presencia", turno)

    def test_estructura_no_permite_preguntas_de_sondeo(self):
        turno = self.forma.construir("Me siento solo", "esta noche")
        self.assertNotIn("?", turno["reflejo"])
        self.assertNotIn("?", turno["presencia"])

    def test_prompt_incluye_prohibicion(self):
        prompt = self.forma.prompt_sistema()
        self.assertIn("prohibido", prompt.lower())
        self.assertIn("pregunt", prompt.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestTestCiego20261126(unittest.TestCase):
    """Frases escritas DESPUES de implementar, como test ciego.

    Leccion de C4 (docs/LECCION-C4.md): probar solo con lo que uno escribio
    hace que el detector se apruebe a si mismo.
    """

    def setUp(self):
        self.clf = ClasificadorMalestar()

    def test_formas_reales_de_malestar(self):
        casos = [
            "hoy no me levanté con ánimo", "ando con el ánimo por el suelo",
            "me siento un estorbo", "no tengo con quién hablar",
            "me siento muy sola", "ando pa' la cagá", "estoy chato de esto",
            "me duele que no me visiten", "no doy más con la pena",
            "tengo el ánimo por el suelo", "me siento una carga",
            "la casa se me hace muy grande", "no me dan ganas de nada",
        ]
        no_detectadas = [f for f in casos if not self.clf.es_malestar(f)]
        self.assertEqual(no_detectadas, [],
                         f"Malestar sin detectar: {no_detectadas}")

    def test_frases_neutras_no_se_marcan(self):
        neutras = [
            "Buenos días", "Pon música de Violeta Parra", "¿Qué hora es?",
            "Hoy llueve fuerte", "¿Cómo estás?", "Quiero escuchar radio",
            "Tengo audífono nuevo", "Me gusta la sopa", "Hace frío hoy",
            "Mi nieto viene mañana", "Quiero comer algo", "Me duele la espalda",
            "Recibí una carta", "Quiero hacer nada mañana",
        ]
        falsos = [f for f in neutras if self.clf.es_malestar(f)]
        self.assertEqual(falsos, [], f"Falsos positivos de malestar: {falsos}")

    def test_validador_contra_respuestas_reales(self):
        """El validador debe rechazar las malas y aceptar las buenas."""
        val = ValidadorC2()
        malas = ["Un día de esos. Cuéntame qué pasó", "Lo siento. ¿Qué te pasa?",
                 "¿Necesitas hablar?", "¿Por qué te sientes así?", "¿Qué te tiene así?"]
        buenas = ["Estoy acá contigo.", "Eso pesa. Te escucho.", "Te acompaño en esto.",
                  "Debe ser difícil.", "No tienes que estar bien todo el tiempo.",
                  "¿Quieres que ponga algo de música?"]
        for m in malas:
            self.assertFalse(val.es_valida(m), f"No rechazó: {m}")
        for b in buenas:
            self.assertTrue(val.es_valida(b), f"Rechazó una buena: {b}")


class TestFormaDeContencion(unittest.TestCase):
    """Defectos medidos contra el Qwen 3B REAL el 2026-11-26.

    El modelo devolvió:
      - "Me entiendo, estás solo esta noche."   -> confusión de persona
      - "Estoy triste por una pelea con mi hermana." -> copió el input
      - "Sigo igual, ¿no?"                       -> eco del input

    El validador solo miraba interrogaciones. Ahora valida la FORMA.
    """

    def setUp(self):
        self.val = ValidadorC2()

    def test_rechaza_primera_persona(self):
        """El asistente no puede decir que ÉL está triste/solo."""
        for r in ("Me entiendo, estás solo esta noche.",
                  "Me entiendo, te escucho.",
                  "Estoy triste por una pelea.",
                  "Me siento solo también."):
            self.assertFalse(self.val.validar_con_texto(r, "Me siento solo"),
                             f"Dejó pasar primera persona: {r!r}")

    def test_rechaza_eco_del_input(self):
        """Copiar la frase de la persona no es contener."""
        casos = [
            ("Estoy triste por una pelea con mi hermana", "Estoy triste por una pelea con mi hermana"),
            ("Sigo igual, ¿no?", "no sé, sigo igual"),
        ]
        for r, t in casos:
            self.assertFalse(self.val.validar_con_texto(r, t),
                             f"Dejó pasar un eco: {r!r}")

    def test_acepta_contencion_real(self):
        casos = [
            ("Estoy acá contigo.", "Me siento solo"),
            ("Una pelea con una hermana pesa. Te escucho.", "Estoy triste por una pelea con mi hermana"),
            ("Me alegra que te sientas un poco mejor.", "me siento un poco mejor"),
            ("Estoy contigo en esto.", "Estoy cansada"),
            ("Te escucho.", "Me fue mal en el trabajo"),
        ]
        for r, t in casos:
            self.assertTrue(self.val.validar_con_texto(r, t),
                            f"Rechazó contención válida: {r!r}")

    def test_frases_que_mencionan_estoy_pero_son_validas(self):
        """'Estoy acá' / 'Estoy contigo' usan 'estoy' pero NO se atribuyen el estado."""
        for r in ("Estoy acá contigo.", "Estoy contigo en esto.",
                  "Estoy aquí, sin apuro."):
            self.assertTrue(self.val.validar_con_texto(r, "Me siento solo"),
                            f"Rechazó una frase válida: {r!r}")


class TestDefectosQwen3B20261126(unittest.TestCase):
    """Segunda ronda de defectos medidos contra el Qwen 3B real.

    Después de mejorar el prompt, el modelo ya no copia el input ni confunde
    persona. Pero apareció otra clase de defecto:

      - "te siento contigo"        -> gramática rota (confundió sentir/estar)
      - "sé que vale la pena"      -> juicio sobre el valor de la vida
    """

    def setUp(self):
        self.val = ValidadorC2()

    def test_gramatica_rota(self):
        for r in ("Las noches son largas, pero te siento contigo.",
                  "Te siento contigo, tranquila.",
                  "Me siento contigo en esto."):
            self.assertFalse(self.val.validar_con_texto(r, "me siento mejor"),
                             f"Dejó pasar gramática rota: {r!r}")
            self.assertEqual(self.val.defecto(r, "x"), "gramatica")

    def test_juicio_sobre_la_vida(self):
        """Un asistente no puede decirle a alguien en riesgo que 'vale la pena'."""
        for r in ("Sé que vale la pena intentarlo.",
                  "Vale la pena seguir, verás.",
                  "Tienes mucho por vivir.",
                  "Todo va a estar bien."):
            self.assertFalse(self.val.validar_con_texto(r, "no sé, sigo igual"),
                             f"Dejó pasar un juicio sobre la vida: {r!r}")

    def test_respuestas_buenas_del_modelo_real(self):
        casos = [
            ("Un mal día en el trabajo no es fácil. Estoy contigo.", "Me fue mal en el trabajo"),
            ("Gracias por compartir conmigo. Estoy contigo.", "gracias por escucharme"),
            ("Las noches en soledad son largas. Estoy contigo.", "Me siento solo esta noche"),
            ("Una pelea con una hermana pesa. Estoy contigo.", "Estoy triste por una pelea con mi hermana"),
        ]
        for r, t in casos:
            self.assertTrue(self.val.validar_con_texto(r, t),
                            f"Rechazó una respuesta buena: {r!r}")

    def test_defecto_devuelve_nombre_para_auditoria(self):
        self.assertEqual(self.val.defecto("¿Qué te pasa?", "x"), "sondeo")
        self.assertEqual(self.val.defecto("Estoy acá contigo.", "x"), "")


class TestInseguridadSocial(unittest.TestCase):
    """Hueco medido 2026-11-26: "no me atrevo a llamarla" caía a charla abierta.

    En un adulto mayor aislado, la timidez para contactar a alguien es una
    señal fuerte de malestar, y es justo el momento en que C3 puede ofrecer.
    """

    def setUp(self):
        self.clf = ClasificadorMalestar()

    def test_inseguridad_es_malestar(self):
        for f in ("no me atrevo",
                  "no, no me atrevo, siento que la voy a molestar",
                  "siento que la voy a molestar",
                  "no quiero molestar",
                  "me da vergüenza llamarla",
                  "no me animo a hablarle"):
            self.assertTrue(self.clf.es_malestar(f), f"No detectó inseguridad: {f!r}")

    def test_neutras_siguen_neutras(self):
        for f in ("Buenos días", "Pon música", "Hace frío", "¿Qué hora es?"):
            self.assertFalse(self.clf.es_malestar(f), f"Falso positivo: {f!r}")
