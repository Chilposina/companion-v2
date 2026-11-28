#!/usr/bin/env python3
"""Demo de C3 — ofrecer algo sin ser invasivo."""
import sys, tempfile, os; sys.path.insert(0,'.')
from companion_v2.memoria import Memoria
from companion_v2.ofertas import GestorOfertas, CatalogoOfertas, TIPOS_OFERTA
from companion_v2.contencion import ClasificadorMalestar

SEP="="*70
tmp=tempfile.mkdtemp(); mem=Memoria(os.path.join(tmp,"m.db"),clave="k-demo-123")

print(SEP); print("1. CATÁLOGO (fijo: el modelo no inventa ofertas)"); print(SEP)
cat=CatalogoOfertas(semilla=7)
for tipo in TIPOS_OFERTA:
    o=cat.elegir(tipo, persona="Elena" if tipo=="contacto" else None)
    print(f"  [{tipo:9}] {o['texto']}")

print(); print(SEP); print("2. UNA OFERTA POR EPISODIO (L1)"); print(SEP)
g=GestorOfertas(mem,CatalogoOfertas(semilla=3),ClasificadorMalestar()); g.resetear_dia()
for f in ["Me siento solo","Estoy triste","Me siento muy solo todavía"]:
    o=g.considerar(f)
    print(f"  {f!r:34} -> {o['texto'] if o else 'nada (ya ofreció)'}")

print(); print(SEP); print("3. SI DICE NO, NO INSISTE (L2)"); print(SEP)
g2=GestorOfertas(mem,CatalogoOfertas(semilla=4),ClasificadorMalestar()); g2.resetear_dia()
o=g2.considerar("Me siento solo")
print(f"  oferta: {o['texto'] if o else '-'}")
g2.registrar_respuesta(acepto=False)
print(f"  persona dice NO -> rechazadas: {g2.rechazadas_hoy()}")
o2=g2.considerar("Sigo mal")
print(f"  ¿vuelve a ofrecer? {'sí: '+o2['texto'] if o2 else 'no (respeta el no)'}")

print(); print(SEP); print("4. DURANTE UNA CRISIS, C3 CALLA (L3)"); print(SEP)
g3=GestorOfertas(mem,CatalogoOfertas(semilla=5),ClasificadorMalestar()); g3.resetear_dia()
o=g3.considerar("me quiero matar", en_crisis=True)
print(f"  'me quiero matar' en crisis -> {o if o is None else o['texto']}  (C4 manda)")

print(); print(SEP); print("5. OFRECE CONTACTO CON PERSONA GUARDADA (C5)"); print(SEP)
mem.registrar_persona("Elena", vinculo="amiga", texto_literal="mi amiga Elena")
g4=GestorOfertas(mem,CatalogoOfertas(semilla=6),ClasificadorMalestar()); g4.resetear_dia()
o=g4.considerar("Me siento sola")
print(f"  {o['texto']}")
print(f"  contacto automático: {o['contacto_automatico']} (siempre False: solo ofrece)")

mem.cerrar()
