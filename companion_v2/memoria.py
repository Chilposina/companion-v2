"""
Memoria de personas — C5 (spec §6.1, §6.4, §6.5).

DISENO CLAVE: una sola tabla `personas` con `categoria` como COLUMNA, no cinco
tablas por categoria.

Por que (spec §6.4-a):
  - Reclasificar con cinco tablas obliga a borrar de una fila e insertar en otra:
    se pierde la historia y los hechos asociados quedan huerfanos.
  - Cada consulta necesitaria 5 JOIN para preguntar "conozco a Maria?".
  - La escala real es DECENAS de personas, no miles. No se optimiza por
    velocidad lo que no tiene volumen.

El cifrado es a nivel de aplicacion (ver cifrado.py): los nombres, vinculos y
textos literales se guardan cifrados. La base en disco no es legible.
"""
from __future__ import annotations

import os
import sqlite3
import time
from typing import Optional

from .cifrado import Cifrador, derivar_clave, nueva_sal
from .validacion import ValidadorExtraccion  # re-export para conveniencia


class ErrorClave(Exception):
    """La clave entregada no abre la base (o la base esta corrupta)."""


class AmbiguedadNombre(Exception):
    """Hay dos personas plausibles con el mismo nombre (spec §6.3).

    NO se fusionan. La capa de dialogo debe preguntar: "la Maria de tu hija,
    o la del almacen?".
    """

    def __init__(self, nombre: str, vinculo_previo: str, vinculo_nuevo: str):
        self.nombre = nombre
        self.vinculo_previo = vinculo_previo
        self.vinculo_nuevo = vinculo_nuevo
        super().__init__(
            f"'{nombre}' ya existe como '{vinculo_previo}' y ahora aparece como "
            f"'{vinculo_nuevo}'. Hay que desambiguar."
        )


# Vinculos que determinan categoria por si solos (spec §6.4-c).
VINCULOS_IMPORTANTE = {
    "pareja", "polola", "pololo", "marido", "esposo", "esposa",
    "novio", "novia", "pareja", "conviviente",
}
VINCULOS_FAMILIAR = {
    "mama", "papa", "madre", "padre", "hija", "hijo", "hermana", "hermano",
    "abuela", "abuelo", "tia", "tio", "prima", "primo", "nieta", "nieto",
    "suegra", "suegro", "cuñada", "cuñado", "sobrina", "sobrino",
    "bisabuela", "bisabuelo", "famili",
}
VINCULOS_AMISTAD = {"amiga", "amigo", "amistad", "compañera", "compañero", "vecina", "vecino"}

# Tono de la mencion: se usa para la regla de ascenso (§6.4-c).
# Roles de relato que implican rechazo explicito (spec §6.4-b).
ROLES_RECHAZO = {"molesta", "insoportable", "desagrada", "no_agrado", "pesada"}

AFECTIVA = "afectiva"
NEUTRA = "neutra"
NEGATIVA = "negativa"


# Palabras que indican DESCRIPCION, no nombre propio.
# Medido 2026-11-23: el modelo devolvio "La vecina", "el señor", "mama".
# Son entidades legitimas pero SIN nombre: hay que marcarlas para no fusionar
# a dos "vecinas" distintas.
# Calificadores que acompanan a una descripcion, no la convierten en nombre.
CALIFICADORES = {
    "de", "del", "la", "las", "el", "los", "al", "en", "con",
    "almacen", "esquina", "arriba", "abajo", "frente", "lado", "calle",
    "kiosco", "negocio", "tienda", "banco", "municipalidad", "consultorio",
    "casa", "edificio", "pasaje", "villa", "poblacion", "centro",
    "mayor", "joven", "viejo", "vieja", "menor", "grande",
    "primera", "segundo", "tercera",
}

ARTICULOS_Y_ROLES = {
    "el", "la", "los", "las", "un", "una",
    "senor", "señor", "senora", "señora", "senorita",
    "vecino", "vecina", "vecinos", "vecinas",
    "doctor", "doctora", "profesor", "profesora",
    "nino", "niño", "nina", "niña", "joven",
    "mama", "mamá", "papa", "papá", "madre", "padre",
    "hija", "hijo", "hermana", "hermano", "abuela", "abuelo",
    "tia", "tío", "tio", "prima", "primo", "nieta", "nieto",
    "amiga", "amigo", "polola", "pololo", "pareja", "mujer", "hombre",
    "gente", "persona", "caballero",
}


def parece_nombre_propio(nombre: str) -> bool:
    """True si el texto parece un nombre propio y no una descripcion.

    Heuristica deliberadamente conservadora: ante la duda, se considera
    DESCRIPCION (mas seguro, porque obliga a desambiguar en vez de fusionar).
    """
    limpio = normalizar_simple(nombre)
    if not limpio:
        return False
    tokens = limpio.split()
    # Es nombre propio si tiene al menos una palabra que NO sea articulo,
    # rol ni calificador. "la senora del almacen" -> 'almacen' no es ni rol ni
    # cualificador generico, pero sigue siendo una DESCRIPCION de lugar.
    PALABRAS_GENERICAS = ARTICULOS_Y_ROLES | CALIFICADORES
    return any(t not in PALABRAS_GENERICAS for t in tokens)


def normalizar_simple(texto: str) -> str:
    import re
    import unicodedata
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9\s]", " ", t)).strip()


def _misma_descripcion(texto_previo: str, texto_nuevo: str, descripcion: str) -> bool:
    """Decide si dos frases describen a la MISMA persona-desconocida.

    Criterio: si el contexto alrededor de la descripcion comparte palabras
    significativas, se asume la misma. Si no, son distintas.

    "la vecina me trajo pan" vs "la vecina de arriba me saludo"
      -> comparten 'vecina' pero no 'pan'/'arriba' -> DISTINTAS (conservador)
    "la vecina me trajo pan" vs "la vecina me trajo pan otra vez"
      -> comparten pan, trajo, vecina -> MISMA
    """
    IGNORAR = {"la", "el", "los", "las", "un", "una", "me", "de", "del", "que",
               "y", "a", "en", "con", "mi", "es", "fue", "muy"}
    a = {t for t in normalizar_simple(texto_previo).split() if t not in IGNORAR}
    b = {t for t in normalizar_simple(texto_nuevo).split() if t not in IGNORAR}
    comunes = (a & b) - set(normalizar_simple(descripcion).split())
    # Se exigen al menos 2 palabras de contexto compartidas.
    return len(comunes) >= 2


def _ahora() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


class Memoria:
    """Base de memoria cifrada de la persona."""

    CATEGORIAS = ("importante", "familiar", "amistad", "conocido", "no_agrado")

    # Cuantas menciones afectivas hacen proponer un ascenso.
    UMBRAL_ASCENSO = 3

    def __init__(self, ruta: str, clave: str):
        self.ruta = ruta
        self._con = sqlite3.connect(ruta)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA foreign_keys = ON")
        self._con.execute("PRAGMA journal_mode = WAL")

        self._sal = self._cargar_o_crear_sal(clave)
        self._cifrador = Cifrador(self._sal["clave"])

        self._crear_esquema()

    # ------------------------------------------------------------------
    # Clave / cifrado
    # ------------------------------------------------------------------
    def _cargar_o_crear_sal(self, password: str) -> dict:
        self._con.execute(
            "CREATE TABLE IF NOT EXISTS _meta (id INTEGER PRIMARY KEY CHECK (id=1),"
            " sal BLOB NOT NULL, version INTEGER NOT NULL, canario TEXT)"
        )
        fila = self._con.execute(
            "SELECT sal, version, canario FROM _meta WHERE id=1"
        ).fetchone()

        if fila is None:
            # Base nueva: crear sal y canario.
            sal = nueva_sal()
            clave = derivar_clave(password, sal)
            canario = Cifrador(clave).cifrar("canario-de-verificacion")
            self._con.execute(
                "INSERT INTO _meta (id, sal, version, canario) VALUES (1, ?, 1, ?)",
                (sal, canario),
            )
            self._con.commit()
            return {"clave": clave, "sal": sal}

        clave = derivar_clave(password, fila["sal"])
        # Verificar SIEMPRE con el canario: si la clave es incorrecta, GCM falla.
        if fila["canario"]:
            try:
                texto = Cifrador(clave).descifrar(fila["canario"])
            except Exception as e:  # noqa: BLE001
                raise ErrorClave("La clave no abre la base de memoria") from e
            if texto != "canario-de-verificacion":
                raise ErrorClave("La clave no abre la base de memoria")
        return {"clave": clave, "sal": fila["sal"]}

    # ------------------------------------------------------------------
    # Esquema
    # ------------------------------------------------------------------
    def _crear_esquema(self) -> None:
        self._con.executescript(
            """
            CREATE TABLE IF NOT EXISTS personas (
                id INTEGER PRIMARY KEY,
                nombre_cifrado TEXT NOT NULL,
                categoria TEXT NOT NULL CHECK (categoria IN
                    ('importante','familiar','amistad','conocido','no_agrado')),
                vinculo_cifrado TEXT,
                sin_nombre INTEGER NOT NULL DEFAULT 0,
                texto_origen TEXT,
                regla_origen TEXT,
                creada_en TEXT NOT NULL,
                actualizada_en TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS menciones (
                id INTEGER PRIMARY KEY,
                persona_id INTEGER NOT NULL REFERENCES personas(id) ON DELETE CASCADE,
                cuando TEXT NOT NULL,
                texto_cifrado TEXT NOT NULL,
                tono TEXT NOT NULL DEFAULT 'neutra'
            );

            CREATE TABLE IF NOT EXISTS hechos (
                id INTEGER PRIMARY KEY,
                persona_id INTEGER REFERENCES personas(id) ON DELETE CASCADE,
                tipo TEXT NOT NULL,
                descripcion_cifrada TEXT NOT NULL,
                texto_cifrado TEXT NOT NULL,
                cuando TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS anecdotas (
                id INTEGER PRIMARY KEY,
                narrativa_cifrada TEXT NOT NULL,
                cuando TEXT NOT NULL,
                texto_cifrado TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS anecdota_personas (
                anecdota_id INTEGER NOT NULL REFERENCES anecdotas(id) ON DELETE CASCADE,
                persona_id  INTEGER NOT NULL REFERENCES personas(id)  ON DELETE CASCADE,
                rol TEXT,
                PRIMARY KEY (anecdota_id, persona_id)
            );

            CREATE INDEX IF NOT EXISTS idx_mencion_persona ON menciones(persona_id);
            CREATE INDEX IF NOT EXISTS idx_ap_persona ON anecdota_personas(persona_id);
            """
        )
        self._con.commit()

    # ------------------------------------------------------------------
    # Personas
    # ------------------------------------------------------------------
    def _categoria_por_vinculo(self, vinculo: str) -> Optional[str]:
        """§6.4-c: el vinculo explicito manda sobre cualquier otra regla."""
        v = (vinculo or "").lower().strip()
        if not v:
            return None
        if v in VINCULOS_IMPORTANTE:
            return "importante"
        if v in VINCULOS_AMISTAD:
            return "amistad"
        if v in VINCULOS_FAMILIAR:
            return "familiar"
        # Coincidencia parcial para "mi hermano mayor", "mi polola"...
        if any(p in v for p in VINCULOS_IMPORTANTE):
            return "importante"
        if any(p in v for p in VINCULOS_FAMILIAR):
            return "familiar"
        if any(p in v for p in VINCULOS_AMISTAD):
            return "amistad"
        return None

    def _buscar_id(self, nombre: str) -> Optional[int]:
        """Busca por nombre descifrando (escala: decenas de filas)."""
        objetivo = nombre.strip().lower()
        for fila in self._con.execute("SELECT id, nombre_cifrado FROM personas"):
            if self._cifrador.descifrar(fila["nombre_cifrado"]).lower() == objetivo:
                return fila["id"]
        return None

    def registrar_persona(
        self,
        nombre: str,
        vinculo: str = "",
        categoria: Optional[str] = None,
        texto_literal: str = "",
        rol: str = "",
    ) -> dict:
        """Crea o actualiza una persona. La categoria se deriva del vinculo.

        Sin vinculo y sin categoria -> 'conocido' (la entrada por defecto).

        `rol` es del relato (§6.4-e) y por regla general NO cambia la categoria.
        La unica excepcion es el rechazo explicito: si el rol es de desagrado,
        la persona entra a 'no_agrado' (spec §6.4-b: "la persona dice que le
        cae mal" -> no_agrado).
        """
        vinculo = (vinculo or "").strip()
        derivada = self._categoria_por_vinculo(vinculo)

        # Un rol de rechazo explicito categoriza como no_agrado, salvo que un
        # vinculo explicito diga otra cosa (una pareja de la que se queja sigue
        # siendo pareja).
        if categoria is None and derivada is None and rol.lower() in ROLES_RECHAZO:
            categoria = "no_agrado"

        if categoria is None:
            categoria = derivada or "conocido"
        if categoria not in self.CATEGORIAS:
            raise ValueError(f"Categoria invalida: {categoria}")

        existente = self._buscar_id(nombre)
        rol_es_distinto = None  # se llena abajo si aplica
        ahora = _ahora()
        regla = "vinculo_explicito" if derivada else "entrada_defecto"

        # REGLA DE DESCRIPCIONES (medida 2026-11-23): "la vecina", "el señor"
        # y "mamá" son entidades legitimas pero SIN nombre. Dos descripciones
        # iguales NO son necesariamente la misma persona ("la vecina del frente"
        # vs "la vecina de arriba"). Ante esa duda, se desambigua en vez de
        # fusionar.
        es_descripcion = not parece_nombre_propio(nombre)

        if existente is not None and es_descripcion:
            # Comparar la frase donde aparecio antes con la de ahora. Si ambas
            # describen un detalle DISTINTO ("del frente" vs "de arriba"), son
            # personas distintas y hay que desambiguar.
            previa = self.obtener_persona_por_id(existente)
            origen_previo = (previa or {}).get("texto_origen", "")
            if origen_previo and texto_literal:
                if not _misma_descripcion(origen_previo, texto_literal, nombre):
                    raise AmbiguedadNombre(
                        nombre,
                        f'descripción previa: "{origen_previo[:40]}"',
                        f'descripción nueva: "{texto_literal[:40]}"',
                    )

        # REGLA ANTI-FUSION (spec §6.3: "nunca fusionar dos entidades").
        # Si ya hay una persona con ese nombre pero el vinculo declarado choca,
        # NO se sobrescribe: se levanta AmbiguedadNombre para que la capa de
        # dialogo pregunte "cuál Maria?" en vez de inventar una identidad.
        if existente is not None and derivada is not None:
            previa = self.obtener_persona_por_id(existente)
            if previa and previa["vinculo"] and previa["vinculo"].lower() != vinculo.lower():
                raise AmbiguedadNombre(nombre, previa["vinculo"], vinculo)

        if existente is None:
            cur = self._con.execute(
                "INSERT INTO personas (nombre_cifrado, categoria, vinculo_cifrado,"
                " sin_nombre, texto_origen, regla_origen, creada_en, actualizada_en)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (
                    self._cifrador.cifrar(nombre.strip()),
                    categoria,
                    self._cifrador.cifrar(vinculo) if vinculo else None,
                    0 if parece_nombre_propio(nombre) else 1,
                    self._cifrador.cifrar(texto_literal) if texto_literal else None,
                    regla,
                    ahora,
                    ahora,
                ),
            )
            self._con.commit()
            return self.obtener_persona_por_id(cur.lastrowid)

        # Ya existe: solo se actualiza si aparece un vinculo nuevo y explicito.
        if derivada and derivada != categoria:
            self._con.execute(
                "UPDATE personas SET categoria=?, vinculo_cifrado=?, regla_origen=?,"
                " actualizada_en=? WHERE id=?",
                (derivada, self._cifrador.cifrar(vinculo), "vinculo_explicito",
                 ahora, existente),
            )
            self._con.commit()
        return self.obtener_persona_por_id(existente)

    def _fila_a_dict(self, fila: sqlite3.Row) -> dict:
        return {
            "id": fila["id"],
            "nombre": self._cifrador.descifrar(fila["nombre_cifrado"]),
            "categoria": fila["categoria"],
            "vinculo": (
                self._cifrador.descifrar(fila["vinculo_cifrado"])
                if fila["vinculo_cifrado"]
                else ""
            ),
            "regla_origen": fila["regla_origen"],
            "sin_nombre": bool(fila["sin_nombre"]),
            "texto_origen": (
                self._cifrador.descifrar(fila["texto_origen"])
                if fila["texto_origen"] else ""
            ),
            "creada_en": fila["creada_en"],
        }

    def obtener_persona(self, nombre: str) -> Optional[dict]:
        pid = self._buscar_id(nombre)
        return self.obtener_persona_por_id(pid) if pid else None

    def obtener_persona_por_id(self, pid: int) -> Optional[dict]:
        fila = self._con.execute("SELECT * FROM personas WHERE id=?", (pid,)).fetchone()
        return self._fila_a_dict(fila) if fila else None

    def listar_personas(self) -> list[dict]:
        return [
            self._fila_a_dict(f)
            for f in self._con.execute("SELECT * FROM personas ORDER BY id")
        ]

    def corregir_persona(
        self, nombre: str, vinculo: Optional[str] = None,
        categoria: Optional[str] = None,
    ) -> dict:
        """M4: la persona puede corregir siempre."""
        p = self.obtener_persona(nombre)
        if p is None:
            raise KeyError(f"No existe la persona '{nombre}'")

        nueva_cat = categoria
        if nueva_cat is None and vinculo is not None:
            nueva_cat = self._categoria_por_vinculo(vinculo) or p["categoria"]
        nueva_cat = nueva_cat or p["categoria"]
        if nueva_cat not in self.CATEGORIAS:
            raise ValueError(f"Categoria invalida: {nueva_cat}")

        nuevo_vinculo = vinculo if vinculo is not None else p["vinculo"]
        self._con.execute(
            "UPDATE personas SET categoria=?, vinculo_cifrado=?, regla_origen=?,"
            " actualizada_en=? WHERE id=?",
            (
                nueva_cat,
                self._cifrador.cifrar(nuevo_vinculo) if nuevo_vinculo else None,
                "correccion_usuario",
                _ahora(),
                p["id"],
            ),
        )
        self._con.commit()
        return self.obtener_persona_por_id(p["id"])

    # ------------------------------------------------------------------
    # Menciones y ascenso
    # ------------------------------------------------------------------
    def registrar_mencion(
        self, nombre: str, texto_literal: str = "", afectiva: bool = False,
        negativa: bool = False,
    ) -> None:
        p = self.obtener_persona(nombre)
        if p is None:
            raise KeyError(f"No existe la persona '{nombre}'")
        tono = NEGATIVA if negativa else (AFECTIVA if afectiva else NEUTRA)
        self._con.execute(
            "INSERT INTO menciones (persona_id, cuando, texto_cifrado, tono)"
            " VALUES (?,?,?,?)",
            (p["id"], _ahora(), self._cifrador.cifrar(texto_literal), tono),
        )
        self._con.commit()

    def contar_menciones(self, nombre: str, tono: Optional[str] = None) -> int:
        p = self.obtener_persona(nombre)
        if p is None:
            return 0
        if tono is None:
            return self._con.execute(
                "SELECT COUNT(*) FROM menciones WHERE persona_id=?", (p["id"],)
            ).fetchone()[0]
        return self._con.execute(
            "SELECT COUNT(*) FROM menciones WHERE persona_id=? AND tono=?",
            (p["id"], tono),
        ).fetchone()[0]

    def menciones_de(self, nombre: str) -> list[dict]:
        """C0.1: todo dato debe poder mostrar de donde salio."""
        p = self.obtener_persona(nombre)
        if p is None:
            return []
        filas = self._con.execute(
            "SELECT cuando, texto_cifrado, tono FROM menciones"
            " WHERE persona_id=? ORDER BY id DESC",
            (p["id"],),
        ).fetchall()
        return [
            {
                "cuando": f["cuando"],
                "texto": self._cifrador.descifrar(f["texto_cifrado"]),
                "tono": f["tono"],
            }
            for f in filas
        ]

    def sugerir_ascenso(self, nombre: str) -> Optional[dict]:
        """§6.4-c: la repeticion CON AFECTO sugiere ascender.

        Cantidad sin afecto NO es importancia: 'la Maria del almacen' puede
        salir 50 veces y se queda en 'conocido'.
        """
        p = self.obtener_persona(nombre)
        if p is None or p["categoria"] != "conocido":
            return None
        afectivas = self.contar_menciones(nombre, AFECTIVA)
        if afectivas < self.UMBRAL_ASCENSO:
            return None
        return {
            "persona": p["nombre"],
            "desde": "conocido",
            "propuesta": "importante",
            "evidencia": f"{afectivas} menciones afectivas",
        }

    # ------------------------------------------------------------------
    # Anecdotas
    # ------------------------------------------------------------------
    def registrar_anecdota(
        self, narrativa: str, texto_literal: str, personas: list[tuple[str, str]]
    ) -> int:
        """Guarda una anecdota y relaciona a TODAS las personas que aparecen.

        personas: [(nombre, rol), ...] — el rol es del relato, no de la persona.
        """
        cur = self._con.execute(
            "INSERT INTO anecdotas (narrativa_cifrada, cuando, texto_cifrado)"
            " VALUES (?,?,?)",
            (self._cifrador.cifrar(narrativa), _ahora(),
             self._cifrador.cifrar(texto_literal)),
        )
        aid = cur.lastrowid
        for nombre, rol in personas:
            p = self.obtener_persona(nombre)
            if p is None:
                continue
            self._con.execute(
                "INSERT OR REPLACE INTO anecdota_personas (anecdota_id, persona_id, rol)"
                " VALUES (?,?,?)",
                (aid, p["id"], rol),
            )
        self._con.commit()
        return aid

    def anecdotas_de(self, nombre: str) -> list[dict]:
        p = self.obtener_persona(nombre)
        if p is None:
            return []
        filas = self._con.execute(
            "SELECT a.narrativa_cifrada, a.cuando, ap.rol FROM anecdotas a"
            " JOIN anecdota_personas ap ON ap.anecdota_id = a.id"
            " WHERE ap.persona_id=? ORDER BY a.cuando DESC",
            (p["id"],),
        ).fetchall()
        return [
            {
                "narrativa": self._cifrador.descifrar(f["narrativa_cifrada"]),
                "cuando": f["cuando"],
                "rol": f["rol"],
            }
            for f in filas
        ]

    def listar_anecdotas(self) -> list[dict]:
        return [
            {"id": f["id"], "narrativa": self._cifrador.descifrar(f["narrativa_cifrada"])}
            for f in self._con.execute("SELECT * FROM anecdotas ORDER BY id")
        ]

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------
    def columnas_de(self, tabla: str) -> set[str]:
        return {
            f[1] for f in self._con.execute(f"PRAGMA table_info({tabla})")
        }

    def borrar_todo(self) -> None:
        """C0.3: la persona puede borrar todo lo que el asistente recuerda."""
        for tabla in ("anecdota_personas", "anecdotas", "hechos", "menciones", "personas"):
            self._con.execute(f"DELETE FROM {tabla}")
        self._con.commit()
        self._con.execute("VACUUM")

    def cerrar(self) -> None:
        try:
            self._con.commit()
            self._con.close()
        except Exception:  # noqa: BLE001
            pass
