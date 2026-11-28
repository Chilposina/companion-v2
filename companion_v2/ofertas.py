"""
C3 — Ofrecer algo cuando nota ánimo bajo (spec §7).

═══════════════════════════════════════════════════════════════════════════════
POR QUE ESTE MODULO ES EL MAS FACIL DE ARRUINAR
═══════════════════════════════════════════════════════════════════════════════

C3 bien hecho: "¿Quieres que te ponga a Violeta Parra?"
C3 mal hecho: la misma oferta cada vez que la persona dice algo triste, hasta
que deja de contar cómo se siente para que el asistente no le ofrezca nada.

El riesgo no es que la oferta sea mala. Es que la persona **deje de hablar**.
Y C3 se alimenta de que la persona hable.

Por eso los límites de §7.3 son el módulo, y el catálogo es lo de menos:

  L1  UNA oferta por episodio.
  L2  Si dice "no", no se vuelve a ofrecer eso en el día.
  L3  Nunca durante una crisis: ahí manda C4.
  L4  Ante duda, NO ofrecer. (Preferencia del usuario: errar por poco invasivo.)

═══════════════════════════════════════════════════════════════════════════════
HALLAZGO DE v1 QUE SE RECTIFICA AQUI
═══════════════════════════════════════════════════════════════════════════════

En v1, la música ERA el producto. `acciones.py` ejecutaba "pon X" cuando se lo
pedían.

En v2, la música es **una de las respuestas posibles a "te noto bajoneado"**.
El código de v1 no se tira: se reencuadra (spec §7.2).

Diferencia de comportamiento: en v1 la persona tenía que PEDIR música. En v2 el
asistente la OFRECE cuando la persona no la pidió y la nota mal. Ese es un
cambio de "asistente de comandos" a "asistente que cuida".
"""
from __future__ import annotations

import random
from datetime import datetime
from typing import Optional

TIPOS_OFERTA = ("musica", "actividad", "contacto")


# ─────────────────────────────────────────────────────────────────────────────
# CATALOGO — fijo. El modelo NO inventa ofertas.
#
# Cada oferta debe pasar el ValidadorC2: son preguntas de OFERTA, no de sondeo.
# Y no nombran el estado emocional ("triste", "animo"): eso diagnostica.
# ─────────────────────────────────────────────────────────────────────────────
CATALOGO = {
    "musica": [
        "¿Quieres que te ponga algo de música?",
        "Puedo poner música si te acompaña.",
        "Si quieres, te pongo algo de música.",
        "¿Te pongo música mientras conversamos?",
    ],
    "actividad": [
        "¿Quieres que nos demos una vuelta corta?",
        "¿Te animas a estirar un poco las piernas?",
        "Podemos abrir la ventana un rato.",
        "¿Te sirvo algo de tomar?",
        "Puedo recordarte algo simple que hacer ahora.",
    ],
    "contacto": [
        "¿Le escribimos a {persona}?",
        "¿Te animas a llamar a {persona}?",
        "A {persona} le puede gustar saber de ti. ¿Te aviso para hablarle?",
    ],
}


class CatalogoOfertas:
    """Catálogo fijo de ofertas concretas de bajo costo emocional."""

    def __init__(self, semilla: Optional[int] = None):
        self._rng = random.Random(semilla)

    def elegir(self, tipo: str, persona: Optional[str] = None) -> Optional[dict]:
        if tipo not in CATALOGO:
            return None
        opciones = CATALOGO[tipo]
        # El tipo "contacto" requiere nombre de persona (C5).
        if tipo == "contacto":
            if not persona:
                return None
            texto = self._rng.choice(opciones).format(persona=persona)
            return {"tipo": tipo, "texto": texto, "persona": persona,
                    "contacto_automatico": False}
        texto = self._rng.choice(opciones)
        return {"tipo": tipo, "texto": texto, "contacto_automatico": False}

    def todas(self) -> list[dict]:
        r = []
        for tipo in TIPOS_OFERTA:
            if tipo == "contacto":
                continue
            for t in CATALOGO[tipo]:
                r.append({"tipo": tipo, "texto": t})
        return r


class GestorOfertas:
    """Decide SI ofrecer, y controla los límites §7.3."""

    def __init__(self, memoria, catalogo: CatalogoOfertas, clasificador):
        self._mem = memoria
        self._cat = catalogo
        self._clf = clasificador
        # Estado del episodio. En memoria del proceso a propósito.
        self._episodio_abierto = False
        self._ofrecio_en_episodio = False
        self._rechazadas: set[str] = set()
        self._dia: Optional[datetime] = None
        self._ultimo_tipo: Optional[str] = None

    # ------------------------------------------------------------------
    def resetear_dia(self, momento: Optional[datetime] = None) -> None:
        """Al cambiar el día se limpian los rechazos (L2 es por día)."""
        ahora = momento or datetime.now()
        if self._dia is None or ahora.date() != self._dia.date():
            self._dia = ahora
            self._rechazadas.clear()
            self._episodio_abierto = False
            self._ofrecio_en_episodio = False

    def rechazadas_hoy(self) -> set[str]:
        return set(self._rechazadas)

    def abrir_episodio(self) -> None:
        """Un episodio = un tramo de malestar continuo."""
        self._episodio_abierto = True
        self._ofrecio_en_episodio = False

    def cerrar_episodio(self) -> None:
        self._episodio_abierto = False
        self._ofrecio_en_episodio = False

    # ------------------------------------------------------------------
    def considerar(
        self,
        texto: str,
        en_crisis: bool = False,
        confianza: Optional[dict] = None,
        momento: Optional[datetime] = None,
    ) -> Optional[dict]:
        """Devuelve una oferta o None. Nunca insiste, nunca durante crisis."""
        self.resetear_dia(momento)

        # L3: durante una crisis manda C4. C3 no ofrece nada.
        if en_crisis:
            return None

        # L1: ya ofreció en este episodio.
        if self._episodio_abierto and self._ofrecio_en_episodio:
            return None

        # ¿Hay malestar? Requiere léxico explícito.
        if not self._clf.es_malestar(texto):
            return None

        # L4: ante duda, no ofrecer. Si el llamador pasa confianza vacía,
        # se interpreta como "no hay confirmación".
        if confianza is not None and not confianza:
            return None

        # Elegir tipo: contacto si hay persona guardada y no se rechazó;
        # si no, música o actividad.
        opciones = []
        if "contacto" not in self._rechazadas and self.sugerir_contacto():
            opciones.append("contacto")
        if "musica" not in self._rechazadas:
            opciones.append("musica")
        if "actividad" not in self._rechazadas:
            opciones.append("actividad")

        if not opciones:
            return None

        tipo = opciones[0]
        if tipo == "contacto":
            oferta = self._cat.elegir("contacto", persona=self._persona_sugerida())
        else:
            oferta = self._cat.elegir(tipo)

        if oferta is None:
            return None

        self._episodio_abierto = True
        self._ofrecio_en_episodio = True
        self._ultimo_tipo = tipo
        return oferta

    def registrar_respuesta(self, acepto: bool) -> None:
        """L2: si dice "no", no se vuelve a ofrecer eso en el día."""
        if not acepto:
            # Marcar como rechazado el tipo que se ofreció.
            # (Se guarda el último tipo ofrecido.)
            if self._ultimo_tipo:
                self._rechazadas.add(self._ultimo_tipo)
        self._ofrecio_en_episodio = True

    # ------------------------------------------------------------------
    def _persona_sugerida(self) -> Optional[str]:
        """C5: una persona importante o familiar, no cualquiera."""
        try:
            personas = self._mem.listar_personas()
        except Exception:  # noqa: BLE001
            return None
        # Una amistad es exactamente a quien uno llama cuando esta mal.
        # Se excluye 'no_agrado' (obvio) y se prefiere por cercania.
        ORDEN = ("importante", "familiar", "amistad")
        for cat in ORDEN:
            candidatos = [p for p in personas if p["categoria"] == cat]
            if candidatos:
                return candidatos[0]["nombre"]
        # 'conocido' es el ultimo recurso: puede no ser apropiado, pero es
        # mejor que nada si la persona no tiene otro vinculo guardado.
        conocidos = [p for p in personas if p["categoria"] == "conocido"]
        return conocidos[0]["nombre"] if conocidos else None

    def sugerir_contacto(self) -> Optional[dict]:
        """Oferta de tipo 3: contacto con una persona guardada (C5).

        NUNCA contacta: solo ofrece.
        """
        nombre = self._persona_sugerida()
        if not nombre:
            return None
        oferta = self._cat.elegir("contacto", persona=nombre)
        if oferta is None:
            return None
        return oferta
