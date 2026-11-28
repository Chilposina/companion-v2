"""
Cifrado en reposo para la memoria (spec §10.2: requisito duro).

DECISION DE DISENO: SQLCipher no esta disponible como wheel portable en este
entorno, y no queremos depender de una libreria nativa. En su lugar:

  - SQLite guarda la base como siempre.
  - Cada VALOR sensible se cifra a nivel de aplicacion (AES-256-GCM) antes de
    escribirlo, y se descifra al leerlo.

Por que GCM y no CBC: GCM es autenticado. Si alguien altera un byte, el
descifrado FALLA en vez de devolver basura silenciosamente. Para datos de
salud/emocionales, un fallo ruidoso es mejor que una corrupcion silenciosa.

Derivacion de clave: PBKDF2-HMAC-SHA256 con sal aleatoria guardada en la base.
(Argon2id seria mejor pero anade dependencia; PBKDF2 con 600k iteraciones es
aceptable y es lo que recomienda el NIST SP 800-132.)
"""
from __future__ import annotations

import os
import base64
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERACIONES = 600_000
LARGO_CLAVE = 32  # AES-256
LARGO_SAL = 16
LARGO_NONCE = 12


def derivar_clave(password: str, sal: bytes) -> bytes:
    """Deriva una clave AES-256 de la frase de la persona."""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=LARGO_CLAVE,
        salt=sal,
        iterations=ITERACIONES,
    )
    return kdf.derive(password.encode("utf-8"))


class Cifrador:
    """Cifra/descifra strings con AES-256-GCM.

    Formato del texto cifrado (lo que se guarda en la columna):
        base64(nonce) . base64(ciphertext)
    """

    def __init__(self, clave: bytes):
        if len(clave) != LARGO_CLAVE:
            raise ValueError("La clave debe ser de 32 bytes (AES-256)")
        self._aes = AESGCM(clave)

    def cifrar(self, texto: str) -> str:
        nonce = os.urandom(LARGO_NONCE)
        ct = self._aes.encrypt(nonce, texto.encode("utf-8"), None)
        return f"{base64.b64encode(nonce).decode()}.{base64.b64encode(ct).decode()}"

    def descifrar(self, blob: str) -> str:
        nonce_b64, ct_b64 = blob.split(".", 1)
        nonce = base64.b64decode(nonce_b64)
        ct = base64.b64decode(ct_b64)
        return self._aes.decrypt(nonce, ct, None).decode("utf-8")


def nueva_sal() -> bytes:
    return os.urandom(LARGO_SAL)
