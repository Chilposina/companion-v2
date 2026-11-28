#!/usr/bin/env python3
"""
Demo de C5 — memoria de personas cifrada.

Muestra en vivo lo que el asistente recuerda de una conversacion, y prueba que
el archivo en disco NO es legible sin la clave.

Uso:
    .venv/bin/python demo_c5.py
"""
import os
import shutil
import tempfile

from companion_v2.memoria import Memoria
from companion_v2.validacion import ValidadorExtraccion

SEP = "=" * 68


def main() -> None:
    tmp = tempfile.mkdtemp()
    db = os.path.join(tmp, "memoria.db")
    clave = "mi-clave-secreta-2026"
    mem = Memoria(db, clave=clave)
    val = ValidadorExtraccion()

    print(SEP)
    print("1. EXTRAER — el LLM propone, el codigo decide")
    print(SEP)

    conversaciones = [
        ("Ayer comi con mi hija Maria y mi hermano Pedro, y la Rosa de al lado estuvo insoportable",
         [{"nombre": "Maria", "vinculo": "hija", "rol": "presente"},
          {"nombre": "Pedro", "vinculo": "hermano", "rol": "presente"},
          {"nombre": "Rosa", "vinculo": "", "rol": "molesta"},
          {"nombre": "Juan", "vinculo": "hijo", "rol": "presente"}]),   # INVENTADO
        ("Hable con mi polola Camila, que me tiene preocupada",
         [{"nombre": "Camila", "vinculo": "polola", "rol": "presente"}]),
        ("La Maria del almacen me fio",
         [{"nombre": "Maria", "vinculo": "", "rol": "presente"}]),
    ]

    for texto, propuestas in conversaciones:
        r = val.validar(texto, propuestas)
        print(f'\n  > "{texto}"')
        for p in r.aceptados:
            print(f"      OK    {p['nombre']:8} vinculo={p['vinculo'] or '-':8} rol={p['rol'] or '-'}")
        for p, motivo in r.rechazados:
            print(f"      NO    {p.get('nombre',''):8} ({motivo})")
        for p in r.aceptados:
            mem.registrar_persona(p["nombre"], vinculo=p["vinculo"], rol=p.get("rol",""), texto_literal=texto)

    print()
    print(SEP)
    print("2. MEMORIA — que quedo guardado")
    print(SEP)
    for p in mem.listar_personas():
        print(f"  {p['nombre']:8} [{p['categoria']:10}] vinculo={p['vinculo'] or '-'}")

    print()
    print(SEP)
    print("3. ANECDOTA — tres personas, tres roles")
    print(SEP)
    mem.registrar_anecdota(
        narrativa="Comi con Maria y Pedro, y la Rosa estuvo insoportable",
        texto_literal="Ayer comi con mi hija Maria y mi hermano Pedro, y la Rosa de al lado estuvo insoportable",
        personas=[("Maria", "presente"), ("Pedro", "presente"), ("Rosa", "molesta")],
    )
    for nombre in ("Maria", "Rosa"):
        for a in mem.anecdotas_de(nombre):
            print(f"  {nombre:8} -> rol='{a['rol']}' en: {a['narrativa']}")

    print()
    print(SEP)
    print("4. REGLA DE ASCENSO — repeticion CON afecto, no cantidad")
    print(SEP)
    for _ in range(5):
        mem.registrar_mencion("Maria", texto_literal="la Maria del almacen", afectiva=False)
    print(f"  'Maria' mencionada {mem.contar_menciones('Maria')} veces, todas neutras")
    print(f"  ascenso sugerido: {mem.sugerir_ascenso('Maria')}  <- None, correcto")

    mem2 = Memoria(os.path.join(tmp, "mem2.db"), clave=clave)
    mem2.registrar_persona("Elena", texto_literal="Hable con Elena")
    for _ in range(3):
        mem2.registrar_mencion("Elena", texto_literal="Elena se preocupo por mi", afectiva=True)
    print(f"  'Elena' con 3 menciones afectivas -> {mem2.sugerir_ascenso('Elena')}")
    mem2.cerrar()

    print()
    print(SEP)
    print("5. PRIVACIDAD — el archivo en disco")
    print(SEP)
    mem.cerrar()
    con = open(db, "rb").read()
    for nombre in ("Maria", "Pedro", "Rosa", "Camila"):
        encontrado = nombre.encode() in con
        print(f"  '{nombre}' legible en disco: {'SI (FALLO)' if encontrado else 'NO (cifrado)'}")
    print(f"  tamano del archivo: {len(con):,} bytes")

    print()
    print(SEP)
    print("6. CORRECCION — la persona manda")
    print(SEP)
    mem = Memoria(db, clave=clave)
    print(f"  antes:  Maria = {mem.obtener_persona('Maria')['categoria']}")
    mem.corregir_persona("Maria", categoria="familiar", vinculo="sobrina")
    p = mem.obtener_persona("Maria")
    print(f"  despues: Maria = {p['categoria']} (vinculo={p['vinculo']})")

    print()
    print(SEP)
    print("7. BORRAR TODO")
    print(SEP)
    mem.borrar_todo()
    print(f"  personas restantes: {len(mem.listar_personas())}")
    mem.cerrar()
    shutil.rmtree(tmp, ignore_errors=True)
    print("\nListo.")


if __name__ == "__main__":
    main()
