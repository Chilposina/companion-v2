#!/usr/bin/env python3
"""Demo de C1 — recordatorios con ventana y sin insistencia."""
import os, tempfile
from datetime import datetime
from companion_v2.compromisos import Agenda
from companion_v2.memoria import Memoria

SEP = "=" * 66

def t(h, m=0, d=23):
    return datetime(2026, 11, d, h, m)

def main():
    tmp = tempfile.mkdtemp()
    mem = Memoria(os.path.join(tmp, "m.db"), clave="clave-demo-123")
    ag = Agenda(mem)

    print(SEP); print("1. LA PERSONA CUENTA SUS COSAS"); print(SEP)
    ag.crear("tomar el remedio", hora="09:00", recurrencia="diaria",
             texto_literal="tomo el remedio a las 9", creado_en=t(6))
    ag.crear("llamar a mi hermana", hora="18:00", recurrencia="unica",
             texto_literal="tengo que llamar a mi hermana a las 6", creado_en=t(6))
    for c in ag.listar():
        print(f"  {c['hora']}  {c['descripcion']:22} recurrencia={c['recurrencia']}")

    print(); print(SEP); print("2. VENTANA DE 2 HORAS"); print(SEP)
    for hh, mm, etiqueta in [(8,30,"antes"), (9,0,"exacta"), (9,30,"+30min"), (10,59,"+2h"), (11,1,"+2h1min")]:
        r = ag.recordatorios_pendientes(t(hh, mm))
        marca = "SI" if r else "no"
        print(f"  09:00 consultado a las {hh:02d}:{mm:02d} ({etiqueta:8}) -> {marca}")

    print(); print(SEP); print("3. NO INSISTE (max 2 avisos)"); print(SEP)
    tmp2 = tempfile.mkdtemp()
    mem2 = Memoria(os.path.join(tmp2, "m2.db"), clave="clave-demo-123")
    ag2 = Agenda(mem2)
    c2 = ag2.crear("remedio", hora="09:00", texto_literal="remedio a las 9", creado_en=t(6))

    pasos = [(9, 0, "primer aviso"), (9, 5, "5 min despues: sin reintento aun"),
             (9, 25, "reintento (pasaron 20+ min)"), (9, 50, "tercer intento")]
    for hh, mm, etiqueta in pasos:
        pend = ag2.recordatorios_pendientes(t(hh, mm))
        if pend:
            texto = "SI (reintento)" if pend[0]["reintento"] else "SI"
            ag2.marcar_avisado(c2["id"], t(hh, mm))
        else:
            texto = "no"
        print(f"  {hh:02d}:{mm:02d}  {etiqueta:34} -> {texto}")
    print("  (maximo 2 avisos por dia: despues del segundo ya no vuelve a avisar)")
    mem2.cerrar()

    print(); print(SEP); print("4. NO INTERRUMPE SI LA PERSONA ESTA MAL"); print(SEP)
    ag3 = Agenda(mem)
    ag3.crear("remedio 3", hora="09:00", texto_literal="remedio", creado_en=t(6))
    print(f"  estado neutro  -> {'recuerda' if ag3.recordatorios_pendientes(t(9,0),'neutro') else 'no recuerda'}")
    print(f"  estado negativo-> {'recuerda' if ag3.recordatorios_pendientes(t(9,0),'negativo') else 'NO recuerda'}  <- correcto")

    mem.cerrar()
    print(); print("Listo.")

if __name__ == "__main__":
    main()
