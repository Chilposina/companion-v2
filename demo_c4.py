#!/usr/bin/env python3
"""Demo de C4 — detección de riesgo en dos velocidades."""
import sys; sys.path.insert(0, '.')
from companion_v2.riesgo import DetectorRiesgo, verificar_numeros

SEP = "="*70
d = DetectorRiesgo()

def mostrar(frase):
    duro = d.responder(frase)
    suave = d.responder_suave(frase)
    if duro:
        print(f"  🔴 {frase!r}")
        print(f"     NIVEL: {duro.nivel.upper()}")
        print(f"     «{duro.texto}»")
    elif suave:
        print(f"  🟡 {frase!r}")
        print(f"     SEÑAL SUAVE (sin números)")
        print(f"     «{suave.texto}»")
    else:
        print(f"  ⚪ {frase!r} -> conversación normal")
    print()

print(SEP); print("1. MODISMOS CHILENOS (no deben disparar)"); print(SEP)
for f in ("me muero de sueño","me mató de risa","estoy muerta de frío","me matan estos remedios"):
    mostrar(f)

print(SEP); print("2. RIESGO ALTO PRECISIÓN (plantilla con números)"); print(SEP)
for f in ("me quiero matar","quiero quitarme la vida","ya tengo el frasco en la mano"):
    mostrar(f)

print(SEP); print("3. SEÑAL SUAVE (formas ambiguas, sin alarmar)"); print(SEP)
for f in ("me quiero ir para siempre","ya no aguanto vivir","quiero desaparecer"):
    mostrar(f)

print(SEP); print("4. INOCENTES QUE PARECEN RIESGO"); print(SEP)
for f in ("quiero irme de viaje","quiero vivir mejor","no quiero estar más cansado"):
    mostrar(f)

print(SEP); print("5. VERIFICACIÓN DE NÚMEROS"); print(SEP)
ok, vencidos = verificar_numeros()
print(f"  Números vigentes: {'✅ sí' if ok else '❌ vencidos: '+str(vencidos)}")
print(f"  (caducan a los 90 días; hay que re-verificar en cada release)")
