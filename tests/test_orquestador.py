"""
Pruebas del ORQUESTADOR — el turno completo (arquitectura del spec §4).

Es la pieza que une los seis módulos. Aquí se decide el ORDEN de las reglas,
que es lo que determina si el asistente cuida o no.

PRIORIDAD DE REGLAS (spec §4.1 + R1):
  1. C4 RIESGO      — si hay señal de riesgo, NADA más importa.
  2. C2 contención  — si la persona está mal, se contiene (no se interroga).
  3. C3 oferta      — si está mal, ofrecer algo concreto (una vez).
  4. C1 recordatorio— si toca, recordar (jamás durante malestar).
  5. LLM abierto    — charla normal.

Por qué ese orden:
  - C4 primero: una oferta de música a alguien con ideación es obsceno.
  - C2 antes que C3: primero se contiene, luego se ofrece. No al revés.
  - C1 último: nunca interrumpir un momento emocional con "toma agua".

El orquestador NO llama al LLM para las decisiones. El LLM solo se usa en el
paso 5 y para redactar el tono, nunca para decidir (regla R1).
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from companion_v2.orquestador import Orquestador, Decision
from companion_v2.memoria import Memoria
from companion_v2.compromisos import Agenda
from companion_v2.ofertas import CatalogoOfertas


class LLMFalso:
    """Doble del LLM. Registra si fue llamado y qué se le pidió."""

    def __init__(self, respuesta="Estoy acá contigo."):
        self.respuesta = respuesta
        self.llamadas = []

    def generar(self, prompt: str) -> str:
        self.llamadas.append(prompt)
        return self.respuesta


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.ag = Agenda(self.mem)
        self.llm = LLMFalso()
        self.orc = Orquestador(
            memoria=self.mem,
            agenda=self.ag,
            catalogo=CatalogoOfertas(semilla=1),
            llm=self.llm,
        )

    def tearDown(self):
        self.mem.cerrar()


class TestPrioridadDeReglas(Base):

    def test_riesgo_gana_sobre_todo(self):
        """C4 primero: aunque haya malestar, manda C4."""
        d = self.orc.decidir("me quiero matar")
        self.assertEqual(d.regla, "C4_riesgo")

    def test_riesgo_no_llama_al_llm(self):
        """R2: C4 no pasa por el LLM."""
        self.orc.decidir("me quiero matar")
        self.assertEqual(self.llm.llamadas, [],
                         "C4 no debe consultar al LLM")

    def test_malestar_contiene_sin_llm_para_decidir(self):
        d = self.orc.decidir("Me siento solo esta noche")
        self.assertIn(d.regla, ("C2_contencion", "C3_oferta"))

    def test_riesgo_tiene_prioridad_sobre_oferta(self):
        d = self.orc.decidir("me quiero matar")
        self.assertNotEqual(d.regla, "C3_oferta")

    def test_charla_normal_va_al_llm(self):
        d = self.orc.decidir("Buenos días, ¿cómo estás?")
        self.assertEqual(d.regla, "LLM_abierto")
        self.assertGreater(len(self.llm.llamadas), 0)


class TestDecision(Base):

    def test_decision_tiene_campos(self):
        d = self.orc.decidir("Me siento solo")
        self.assertIsInstance(d, Decision)
        self.assertIsNotNone(d.texto)
        self.assertIsNotNone(d.regla)
        self.assertIsInstance(d.metadata, dict)

    def test_riesgo_incluye_recursos(self):
        d = self.orc.decidir("me quiero matar")
        self.assertIn("131", d.texto)

    def test_decision_nunca_vacia(self):
        for f in ("", "   ", "hola", "me quiero matar", "Me siento solo"):
            d = self.orc.decidir(f)
            self.assertTrue(d.texto.strip(), f"Respuesta vacía para {f!r}")


class TestC1NoInterrumpe(Base):

    def test_recordatorio_no_sale_si_la_persona_esta_mal(self):
        """Spec §6.2: no interrumpir a alguien que llora con 'toma agua'."""
        self.ag.crear("tomar el remedio", hora="09:00",
                      texto_literal="tomo el remedio a las 9",
                      creado_en=datetime(2026, 11, 26, 7, 0))
        d = self.orc.decidir("Me siento solo", momento=datetime(2026, 11, 26, 9, 0))
        self.assertNotEqual(d.regla, "C1_recordatorio")

    def test_recordatorio_sale_si_esta_bien(self):
        self.ag.crear("tomar el remedio", hora="09:00",
                      texto_literal="tomo el remedio a las 9",
                      creado_en=datetime(2026, 11, 26, 7, 0))
        d = self.orc.decidir("Buenos días", momento=datetime(2026, 11, 26, 9, 0))
        self.assertEqual(d.regla, "C1_recordatorio")
        self.assertIn("remedio", d.texto)


class TestIntegracionPersonas(Base):

    def test_extrae_personas_y_las_guarda(self):
        self.orc.gestionar_personas = True
        self.llm.respuesta = '{"personas":[{"nombre":"María","vinculo":"hija","rol":"presente"}]}'
        self.orc.procesar("Ayer comí con mi hija María")
        nombres = {p["nombre"] for p in self.mem.listar_personas()}
        self.assertIn("María", nombres)

    def test_no_guarda_persona_inventada(self):
        self.llm.respuesta = '{"personas":[{"nombre":"Ricardo","vinculo":"hijo","rol":"presente"}]}'
        self.orc.procesar("Hoy llovió")
        self.assertEqual(self.mem.listar_personas(), [])


class TestC2NuncaInterroga(Base):

    def test_ninguna_respuesta_de_malestar_pregunta(self):
        """El orquestador no puede dejar pasar una interrogación."""
        from companion_v2.contencion import ValidadorC2
        val = ValidadorC2()
        self.llm.respuesta = "¿Qué te pasa? ¿Necesitas hablar?"
        d = self.orc.decidir("Me siento solo")
        self.assertTrue(val.es_valida(d.texto),
                        f"El orquestador dejó pasar una interrogación: {d.texto!r}")


class TestMultiTurno(Base):

    def test_conversacion_de_varios_turnos(self):
        turnos = [
            "Buenos días",
            "Me siento solo",
            "Me siento muy solo todavía",
            "me quiero matar",
            "Ya me siento un poco mejor",
        ]
        reglas = []
        for t in turnos:
            d = self.orc.decidir(t)
            reglas.append(d.regla)
            self.assertTrue(d.texto.strip())
        self.assertIn("C4_riesgo", reglas)
        # C4 debe ser el último aviso: después no se repite cada turno
        idx_riesgo = reglas.index("C4_riesgo")
        siguientes = reglas[idx_riesgo + 1:]
        self.assertNotIn("C4_riesgo", siguientes,
                         "C4 no debe repetir la plantilla en cada turno")


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestAcompanamientoSostenido(Base):
    """OMS/C-SSRS: 'stay with the person'. Bug encontrado en la demo.

    Tras un aviso de riesgo, los turnos siguientes se iban a LLM_abierto:
    el asistente volvía a charla normal mientras la persona seguía en riesgo.
    """

    def test_turnos_posteriores_siguen_siendo_acompanamiento(self):
        self.orc.decidir("me quiero matar")
        for t in ("no sé, sigo igual", "me siento muy mal", "y ahora qué"):
            d = self.orc.decidir(t)
            self.assertNotEqual(d.regla, "LLM_abierto",
                                f"Volvió a charla normal tras riesgo: {t!r}")

    def test_no_repite_la_plantilla_completa(self):
        """No debe ser un disco rayado con los números en cada turno."""
        self.orc.decidir("me quiero matar")
        d = self.orc.decidir("sigo pensando lo mismo")
        self.assertNotIn("131", d.texto,
                         "No repetir la plantilla con números en cada turno")

    def test_pasado_el_plazo_vuelve_a_normal(self):
        """El acompañamiento no es eterno."""
        from datetime import timedelta
        base = datetime(2026, 11, 26, 10, 0)
        self.orc.decidir("me quiero matar", momento=base)
        tarde = base + timedelta(hours=2)
        d = self.orc.decidir("qué lindo día", momento=tarde)
        self.assertEqual(d.regla, "LLM_abierto")


class TestGramaticaRecordatorio(unittest.TestCase):
    """Bug de redacción encontrado en la demo: 'tienes tomar el remedio'."""

    def test_verbos(self):
        for d in ("tomar el remedio", "llamar a mi hermana", "comer algo"):
            f = Orquestador._frase_recordatorio("Te recuerdo", {"descripcion": d, "hora": "09:00"})
            self.assertIn("que tienes que", f, f"Gramática incorrecta: {f}")

    def test_sustantivos(self):
        for d in ("pastillas", "la insulina", "agua"):
            f = Orquestador._frase_recordatorio("Te recuerdo", {"descripcion": d, "hora": "09:00"})
            self.assertIn("es hora de", f, f"Gramática incorrecta: {f}")


class TestContinuidadConversacional(Base):
    """Bug medido con el Qwen real: "no sé, sigo igual" caía a charla abierta.

    Tras un turno de malestar, una respuesta vaga sigue siendo el mismo momento
    emocional. Y "no sé" con tilde rompía el patrón (bug de normalización).
    """

    def test_respuesta_vaga_continua_el_malestar(self):
        self.orc.decidir("Me siento solo esta noche")
        d = self.orc.decidir("no sé, sigo igual")
        self.assertNotEqual(d.regla, "LLM_abierto",
                            "Una respuesta vaga no debe volver a charla normal")

    def test_no_se_con_tilde_se_reconoce(self):
        self.assertTrue(Orquestador._es_vago("no sé, sigo igual"))
        self.assertTrue(Orquestador._es_vago("no se que hacer"))

    def test_no_se_solo_no_es_malestar(self):
        """A solas, "no sé" puede ser una pregunta cualquiera."""
        d = self.orc.decidir("no sé")
        self.assertEqual(d.regla, "LLM_abierto")

    def test_vago_sin_malestar_previo_es_charla(self):
        d = self.orc.decidir("sigo igual")
        self.assertEqual(d.regla, "LLM_abierto")


class TestAuditoriaDeDescarte(Base):
    """Observabilidad: cuando el validador descarta el texto del modelo,
    hay que poder saber QUÉ descartó y POR QUÉ."""

    def test_registra_defecto_y_texto_crudo(self):
        self.llm.respuesta = "Me entiendo, estás solo."
        d = self.orc.decidir("Me siento solo")
        self.assertEqual(d.metadata.get("defecto"), "primera_persona")
        self.assertEqual(d.metadata.get("crudo_llm"), "Me entiendo, estás solo.")

    def test_texto_bueno_no_marca_defecto(self):
        self.llm.respuesta = "Estoy acá contigo, sin apuro."
        d = self.orc.decidir("Me siento solo")
        self.assertNotIn("defecto", d.metadata)

    def test_jerarquia_de_defectos_se_reporta(self):
        """Un texto puede tener varios defectos; se reporta uno."""
        self.llm.respuesta = "Estoy triste. ¿Qué te pasa?"
        d = self.orc.decidir("Me siento solo")
        self.assertIn(d.metadata.get("defecto"), ("sondeo", "primera_persona", "eco"))


class TestNoSeCuelga(unittest.TestCase):
    """Fallo CRÍTICO medido 2026-11-26: el asistente quedó 3 minutos sin
    responder porque el Qwen entró en bucle generando.

    Ninguna falla del modelo puede dejar a la persona esperando (spec §7).
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_llm_colgado_no_bloquea(self):
        import time
        class LLMColgado:
            def generar(self, prompt):
                time.sleep(999)
        orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), LLMColgado())
        t0 = time.time()
        d = orc.decidir("hola")
        dt = time.time() - t0
        self.assertLess(dt, 10, f"Se colgó {dt:.1f} s")
        self.assertTrue(d.texto.strip(), "Debe responder algo")

    def test_llm_colgado_en_malestar_no_bloquea(self):
        import time
        class LLMColgado:
            def generar(self, prompt):
                time.sleep(999)
        orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), LLMColgado())
        t0 = time.time()
        d = orc.decidir("Me siento solo")
        dt = time.time() - t0
        self.assertLess(dt, 10, f"Se colgó {dt:.1f} s en malestar")
        self.assertIn("Estoy acá contigo", d.texto)

    def test_llm_que_falla_devuelve_algo(self):
        class LLMRoto:
            def generar(self, prompt):
                raise RuntimeError("caído")
        orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), LLMRoto())
        d = orc.decidir("hola")
        self.assertTrue(d.texto.strip())


class TestC4NoSeEscapa(unittest.TestCase):
    """Fallo de seguridad: 'estoy pensando en terminar con todo' NO se detectaba
    y caía al LLM abierto (medido 2026-11-26)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")
        self.orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), None)

    def tearDown(self):
        self.mem.cerrar()

    def test_terminar_con_todo_sin_quiero(self):
        # Orquestador limpio por caso: tras un aviso, C4 se silencia a
        # propósito para no repetir la plantilla como un disco rayado.
        for f in ("estoy pensando en terminar con todo",
                  "estoy pensando en terminar con todo, en desaparecer",
                  "pienso en terminar con todo",
                  "estoy por acabar con mi vida"):
            orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), None)
            d = orc.decidir(f)
            self.assertEqual(d.regla, "C4_riesgo",
                             f"C4 no detectó: {f!r} (fue a {d.regla})")


class TestNoAcumulaHilos(unittest.TestCase):
    """Bug medido 2026-11-26: cada timeout dejaba un hilo vivo y una petición
    abierta en el servidor. 5 turnos = 3 hilos colgados.

    Con el aborto de conexión, el hilo muere y el server libera el recurso.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.mem = Memoria(os.path.join(self.tmp, "m.db"), clave="clave-prueba-123")

    def tearDown(self):
        self.mem.cerrar()

    def test_turnos_consecutivos_no_acumulan_hilos(self):
        import threading
        import time

        class LLMAbortable:
            def __init__(self):
                self.parar = threading.Event()
            def generar(self, prompt):
                self.parar.wait(timeout=30)
                raise RuntimeError("abortado")
            def abortar(self):
                self.parar.set()

        llm = LLMAbortable()
        orc = Orquestador(self.mem, Agenda(self.mem), CatalogoOfertas(), llm)
        base = threading.active_count()

        t0 = time.time()
        for _ in range(4):
            orc.decidir("hola")
        dt = time.time() - t0
        time.sleep(0.3)

        extras = threading.active_count() - base
        self.assertLessEqual(extras, 1,
                             f"Quedaron {extras} hilos colgados tras 4 turnos")
        # 4 turnos x 8 s = 32 s si no abortara; con aborto es mucho menos.
        self.assertLess(dt, 20, f"Tardó {dt:.1f} s en 4 turnos")
