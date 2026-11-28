"""
C1 — Recordatorios (spec §6.2).

TRES REGLAS DECIDIDAS POR EL USUARIO (2026-11-23):

  R1  VENTANA DE 2 HORAS. Si la hora pasó, se recuerda dentro de las 2 h
      siguientes. Pasado ese plazo se descarta el día: no se acumulan avisos
      atrasados (5 recordatorios viejos juntos no cuidan, abruman).

  R2  UN SOLO REINTENTO a los 20 minutos. Máximo 2 avisos por día por
      compromiso. Si la persona ignora ambos, es su decisión: el asistente no
      insiste. Principio del spec: errar por poco invasivo, no por insistente.

  R3  NO SE REGISTRA SI CUMPLIÓ. No existe campo "cumplido"/"tomado". El
      asistente no lleva historial de adherencia. Es privacidad y es
      no-interrogación (C2). Consecuencia declarada: no puede mostrar progreso.

Y la regla del spec:
  - Máximo UN recordatorio por turno.
  - Jamás durante un momento emocional negativo.

Por qué la ventana y no acumulación: un recordatorio de las 9 avisado a las 3 de
la tarde es información inútil ("¿tómate la pastilla de la mañana ahora?") y en
materia de salud puede ser peor que el silencio.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from typing import Optional

VENTANA_HORAS = 2
REINTENTO_MINUTOS = 20
MAX_AVISOS_DIA = 2


def _fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M")


def _parse(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def _ahora() -> datetime:
    return datetime.now().replace(second=0, microsecond=0)


class Agenda:
    """Gestiona los compromisos de tiempo de la persona."""

    def __init__(self, memoria, ahora=None):
        self._mem = memoria
        self._ahora = ahora or _ahora
        self._crear_tabla()
        # Avisos en memoria del proceso: no se persisten a propósito.
        # Si el asistente se reinicia, el historial de "ya avisé hoy" se pierde.
        # Es aceptable: como mucho vuelve a avisar una vez.
        self._avisos: dict[int, list[datetime]] = {}

    # ------------------------------------------------------------------
    def _crear_tabla(self) -> None:
        self._mem._con.executescript(
            """
            CREATE TABLE IF NOT EXISTS compromisos (
                id INTEGER PRIMARY KEY,
                descripcion_cifrada TEXT NOT NULL,
                hora TEXT NOT NULL,
                recurrencia TEXT NOT NULL DEFAULT 'unica',
                activo INTEGER NOT NULL DEFAULT 1,
                texto_cifrado TEXT,
                creado_en TEXT NOT NULL
            );
            """
        )
        self._mem._con.commit()

    def _cif(self, t: str) -> str:
        return self._mem._cifrador.cifrar(t)

    def _desc(self, t: str) -> str:
        return self._mem._cifrador.descifrar(t)

    # ------------------------------------------------------------------
    def crear(
        self,
        descripcion: str,
        hora: str,
        recurrencia: str = "unica",
        texto_literal: str = "",
        creado_en: Optional[datetime] = None,
    ) -> dict:
        """Alta de un compromiso. `hora` en formato 'HH:MM'.

        `creado_en` es inyectable para pruebas con fechas controladas.
        """
        if recurrencia not in ("unica", "diaria"):
            raise ValueError(f"Recurrencia invalida: {recurrencia}")
        cur = self._mem._con.execute(
            "INSERT INTO compromisos (descripcion_cifrada, hora, recurrencia,"
            " activo, texto_cifrado, creado_en) VALUES (?,?,?,1,?,?)",
            (
                self._cif(descripcion),
                hora,
                recurrencia,
                self._cif(texto_literal) if texto_literal else None,
                _fmt(creado_en or self._ahora()),
            ),
        )
        self._mem._con.commit()
        return self.obtener(cur.lastrowid)

    def _fila(self, f) -> dict:
        return {
            "id": f["id"],
            "descripcion": self._desc(f["descripcion_cifrada"]),
            "hora": f["hora"],
            "recurrencia": f["recurrencia"],
            "activo": bool(f["activo"]),
            "texto_literal": self._desc(f["texto_cifrado"]) if f["texto_cifrado"] else "",
            "creado_en": f["creado_en"],
        }

    def obtener(self, cid: int) -> Optional[dict]:
        f = self._mem._con.execute(
            "SELECT * FROM compromisos WHERE id=?", (cid,)
        ).fetchone()
        return self._fila(f) if f else None

    def listar(self, solo_activos: bool = True) -> list[dict]:
        q = "SELECT * FROM compromisos"
        if solo_activos:
            q += " WHERE activo=1"
        return [self._fila(f) for f in self._mem._con.execute(q + " ORDER BY hora")]

    def desactivar(self, cid: int) -> None:
        self._mem._con.execute(
            "UPDATE compromisos SET activo=0 WHERE id=?", (cid,)
        )
        self._mem._con.commit()

    # ------------------------------------------------------------------
    def _avisos_de_hoy(self, cid: int, momento: datetime) -> int:
        return sum(
            1 for a in self._avisos.get(cid, []) if a.date() == momento.date()
        )

    def _ultimo_aviso(self, cid: int, momento: datetime) -> Optional[datetime]:
        hoy = [a for a in self._avisos.get(cid, []) if a.date() == momento.date()]
        return max(hoy) if hoy else None

    def marcar_avisado(self, cid: int, momento: Optional[datetime] = None) -> None:
        momento = momento or self._ahora()
        self._avisos.setdefault(cid, []).append(momento)

    def recordatorios_pendientes(
        self, momento: Optional[datetime] = None, estado_emocional: str = "neutro"
    ) -> list[dict]:
        """Devuelve 0 o 1 recordatorio. Nunca más de uno por turno.

        momento: instante a evaluar (inyectable para pruebas).
        estado_emocional: si es 'negativo', no se recuerda nada.
        """
        momento = momento or self._ahora()

        # Regla del spec: no interrumpir a alguien que está mal.
        if estado_emocional == "negativo":
            return []

        candidatos: list[dict] = []
        for c in self.listar(solo_activos=True):
            pend = self._evaluar(c, momento)
            if pend is not None:
                candidatos.append(pend)

        if not candidatos:
            return []
        # Uno solo: el más urgente (el que lleva más tiempo esperando).
        candidatos.sort(key=lambda x: x["_espera_min"])
        elegido = candidatos[0]
        elegido.pop("_espera_min", None)
        return [elegido]

    def _evaluar(self, c: dict, momento: datetime) -> Optional[dict]:
        hh, mm = (int(x) for x in c["hora"].split(":"))
        objetivo = momento.replace(hour=hh, minute=mm, second=0, microsecond=0)

        # Recurrencia única: solo vale el día en que se creó.
        if c["recurrencia"] == "unica":
            if _parse(c["creado_en"]).date() != momento.date():
                return None

        # Todavía no llega la hora.
        if momento < objetivo:
            return None

        espera_min = (momento - objetivo).total_seconds() / 60

        # R1: ventana de 2 horas. Pasada, se descarta el día.
        if espera_min > VENTANA_HORAS * 60:
            return None

        # R2: máximo de avisos por día y lógica de reintento.
        n_avisos = self._avisos_de_hoy(c["id"], momento)
        if n_avisos >= MAX_AVISOS_DIA:
            return None
        ultimo = self._ultimo_aviso(c["id"], momento)
        if ultimo is not None:
            desde = (momento - ultimo).total_seconds() / 60
            if desde < REINTENTO_MINUTOS:
                return None

        return {
            "id": c["id"],
            "descripcion": c["descripcion"],
            "hora": c["hora"],
            "reintento": n_avisos > 0,
            "_espera_min": espera_min,
        }
