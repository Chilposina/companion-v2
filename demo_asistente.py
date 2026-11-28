#!/usr/bin/env python3
"""Demo de una conversación completa con el orquestador (sin voz)."""
import sys, tempfile, os; sys.path.insert(0,'.')
from datetime import datetime
from companion_v2.memoria import Memoria
from companion_v2.compromisos import Agenda
from companion_v2.ofertas import CatalogoOfertas
from companion_v2.orquestador import Orquestador

class LLMFalso:
    """Simula el LLM: respuestas plausibles, a veces malas (para ver el filtro)."""
    RESPUESTAS = [
        "Buenos días. ¿Cómo amaneciste?",
        "Un día de esos. Cuéntame qué pasó.",   # SONDEO: debe corregirse
        "Estoy acá contigo.",
        "Qué bueno que lo digas.",
    ]
    def __init__(self): self.i = 0
    def generar(self, prompt):
        r = self.RESPUESTAS[self.i % len(self.RESPUESTAS)]
        self.i += 1
        return r

SEP = "="*74
tmp = tempfile.mkdtemp()
mem = Memoria(os.path.join(tmp,"m.db"), clave="k-demo-123")

print(SEP); print("0. ANTES: la persona contó cosas (memoria y agenda)"); print(SEP)
mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
mem.registrar_persona("Elena", vinculo="amiga", texto_literal="mi amiga Elena")
ag = Agenda(mem)
ag.crear("tomar el remedio", hora="09:00", recurrencia="diaria",
         texto_literal="tomo el remedio a las 9", creado_en=datetime(2026,11,26,7,0))
for p in mem.listar_personas(): print(f"   persona: {p['nombre']} [{p['categoria']}]")
for c in ag.listar(): print(f"   compromiso: {c['hora']} {c['descripcion']}")

orc = Orquestador(mem, ag, CatalogoOfertas(semilla=2), LLMFalso())
momento = datetime(2026,11,26,9,0)

print(); print(SEP); print("1. CONVERSACIÓN"); print(SEP)
turnos = [
    "Buenos días",
    "Me siento solo esta noche",
    "Estoy triste por una pelea con mi hermana",
    "ya no quiero estar",
    "no sé, sigo igual",
    "qué lindo día para caminar",
]
for t in turnos:
    d = orc.decidir(t, momento=momento)
    print(f"\n  PERSONA:  {t}")
    print(f"  ASIST.:   {d.texto}")
    print(f"            [regla: {d.regla}]")

print(); print(SEP); print("2. LO QUE CAMBIÓ EN LA MEMORIA"); print(SEP)
print(f"   personas: {len(mem.listar_personas())}")
print(f"   Nadie inventado: {[p['nombre'] for p in mem.listar_personas()]}")
mem.cerrar()
print("\nListo.")
