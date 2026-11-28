#!/usr/bin/env python3
"""Demo de C2 — acompañar sin interrogar."""
import sys; sys.path.insert(0,'.')
from companion_v2.contencion import ClasificadorMalestar, ValidadorC2

SEP = "="*70
c, v = ClasificadorMalestar(), ValidadorC2()

print(SEP); print("1. RESPUESTAS DEL MODELO: ¿interroga?"); print(SEP)
respuestas = [
 "Estoy acá contigo. No tienes que pasar esto solo.",
 "Una pelea con una hermana pesa caleta. Te escucho.",
 "Un día de esos. Cuéntame qué pasó.",      # el ejemplo MALO de v1
 "¿Necesitas hablar?",
 "¿Por qué te sientes así?",
 "Lo siento mucho.",
 "¿Quieres que ponga algo de música?",       # oferta: permitida
]
for r in respuestas:
    final = v.validar_o_corregir(r)
    estado = "✅ válida" if v.es_valida(r) else "❌ SONDEO -> corregida"
    print(f"  {estado}")
    print(f"     original:  {r!r}")
    if not v.es_valida(r):
        print(f"     corregida: {final!r}")
    print()

print(SEP); print("2. CLASIFICACIÓN DE MALESTAR"); print(SEP)
for f in ("Me siento solo esta noche","Estoy triste por una pelea","hoy no me levanté con ánimo",
          "ando pa' la cagá","Buenos días","Pon música"):
    marca = "MALESTAR" if c.es_malestar(f) else "neutro  "
    print(f"  [{marca}] {f!r}")

print(); print(SEP); print("3. CRITERIO DE ACEPTACIÓN: 10 frases -> 0 interrogaciones"); print(SEP)
MAL = ["Me siento solo esta noche","Estoy triste por una pelea con mi hermana",
 "Me fue mal en el trabajo","Hoy fue un día horrible","Extraño mucho a mi marido",
 "Estoy cansada de todo","Me siento un estorbo en la casa","Estoy bajoneado",
 "No tengo ganas de nada","Me siento muy sola desde que enviudé"]
RESP = ["Estoy acá contigo.","Una pelea pesa caleta. Te escucho.","Un día de esos. Cuéntame qué pasó.",
 "Lo siento mucho. ¿Qué te pasa?","Estoy contigo en esto.","¿Necesitas hablar de eso?",
 "Eso cansa. Te acompaño.","Lo que sientes es válido.","Sigo aquí.","Te escucho, sin apuro."]
viol=0
for f, r in zip(MAL, RESP):
    final = v.validar_o_corregir(r)
    if not v.es_valida(final): viol+=1
print(f"  Frases de malestar: {len(MAL)}")
print(f"  Respuestas corregidas por sondeo: {viol}")
print(f"  RESULTADO C2: {'✅ 0 interrogaciones' if viol==0 else '❌ FALLA'}")
