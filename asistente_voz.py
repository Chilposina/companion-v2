#!/usr/bin/env python3
"""
EL ASISTENTE COMPLETO POR VOZ — micrófono real.

    micrófono -> VAD -> whisper -> ORQUESTADOR -> Kokoro -> parlante

CORRER FUERA DEL SANDBOX (el sandbox no expone /dev/snd ni la GPU):
    ./correr-voz-real.sh

Modos:
    --texto          simula el micrófono escribiendo por teclado (prueba todo
                     menos STT y VAD)
    --turnos N       cuántos turnos antes de salir (default 10)

Activación explícita (spec §10.5): se activa con Enter, y la ventana de 60 s
se renueva con cada turno. No hay escucha pasiva perpetua.
"""
import argparse
import os
import sys
import tempfile
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from companion_v2.memoria import Memoria
from companion_v2.compromisos import Agenda
from companion_v2.ofertas import CatalogoOfertas
from companion_v2.orquestador import Orquestador
from companion_v2.loop_asistente import AsistenteVoz
from companion_v2.adaptadores import ClienteLlama, STTWhisper, TTSKokoro
from companion_v2.captura import Grabador, capturar_turno

MODELOS_V1 = "/home/chilposina/random(?/companion/models"


class STTTeclado:
    """STT simulado: lee de teclado. Para probar sin micrófono."""
    def transcribir(self, audio):
        try:
            return input("  (escribe lo que dirías) > ").strip()
        except EOFError:
            return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=8093)
    ap.add_argument("--turnos", type=int, default=10)
    ap.add_argument("--texto", action="store_true", help="simular micrófono por teclado")
    ap.add_argument("--sin-voz", action="store_true", help="no reproducir audio")
    ap.add_argument("--stt", default="base", help="modelo whisper (base/small)")
    args = ap.parse_args()

    print("=" * 74)
    print("ASISTENTE DE CUIDADO v2 — VOZ COMPLETA")
    print("=" * 74)

    # Memoria cifrada (en /tmp para esta prueba)
    tmp = tempfile.mkdtemp()
    mem = Memoria(os.path.join(tmp, "memoria.db"), clave="clave-de-la-persona-2026")
    ag = Agenda(mem)

    print("\n  Contexto inicial (simulado):")
    mem.registrar_persona("María", vinculo="hija", texto_literal="mi hija María")
    ag.crear("tomar el remedio", hora="09:00", recurrencia="diaria",
             texto_literal="tomo el remedio a las 9", creado_en=datetime.now())
    for p in mem.listar_personas():
        print(f"    persona: {p['nombre']} [{p['categoria']}]")

    # Modelos
    print("\n  Cargando modelos...")
    llm = ClienteLlama(puerto=args.puerto)
    if args.texto:
        stt = STTTeclado()
        print("    STT: teclado (modo --texto)")
    else:
        stt = STTWhisper(args.stt)
        print(f"    STT: whisper {args.stt}")
    tts = TTSKokoro(modelo=f"{MODELOS_V1}/kokoro-v1.0.onnx",
                    voces=f"{MODELOS_V1}/voices-v1.0.bin",
                    sonar=not args.sin_voz)
    print("    TTS: Kokoro")

    orc = Orquestador(mem, ag, CatalogoOfertas(), llm)
    asistente = AsistenteVoz(orc, stt, tts, ventana_segundos=60)

    if args.texto:
        # El modo teclado no usa "capturar": el STT pide la frase directamente.
        # Antes el input se leía dos veces (una por capturar y otra por STT),
        # y el texto se mezclaba entre turnos.
        def capturar():
            return (True, 0)
    else:
        grabador = Grabador()
        def capturar():
            r = capturar_turno(grabador, verbose=False)
            return (r.audio, r.duracion_s)

    print("\n" + "-" * 74)
    print("  ACTIVACIÓN EXPLÍCITA: presiona Enter para empezar a escuchar.")
    print("  La ventana dura 60 s y se renueva con cada turno.")
    print("  Ctrl+C para salir.")
    print("-" * 74)

    turnos = 0
    try:
        while turnos < args.turnos:
            if args.texto:
                print()
            else:
                input("\n[Enter] activar > ")
            asistente.activar(datetime.now())
            print("  🎤 escuchando...")

            if args.texto:
                audio = None
            else:
                audio, dur = capturar()
                if audio is None:
                    print("  (no se escuchó nada)")
                    asistente.cerrar()
                    continue

            tp = asistente.procesar_turno(audio)
            if tp is None:
                print("  (sin transcripción)")
                continue

            turnos += 1
            print(f"\n  VOS:     {tp.texto_escuchado}")
            print(f"  ASIST.:  {tp.decision.texto}")
            print(f"           [{tp.decision.regla}]", end="")
            d = tp.decision.metadata.get("defecto")
            if d:
                print(f"  (LLM descartado: {d})")
            else:
                print()

            if not asistente.esta_escuchando(datetime.now()):
                print("  (ventana cerrada por inactividad)")
    except KeyboardInterrupt:
        print("\n\n  Hasta luego.")

    asistente.cerrar()
    print(f"\n  Turnos: {turnos}  ·  Personas en memoria: {len(mem.listar_personas())}")
    mem.cerrar()


if __name__ == "__main__":
    main()
