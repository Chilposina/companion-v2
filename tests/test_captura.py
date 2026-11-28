"""Pruebas del VAD de energía (sin torch)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np
from companion_v2.captura import energia, CHUNK


class TestEnergia(unittest.TestCase):
    def test_silencio_es_cero(self):
        self.assertAlmostEqual(energia(np.zeros(CHUNK, dtype=np.int16)), 0.0, places=6)

    def test_voz_es_mayor(self):
        t = np.linspace(0, 0.032, CHUNK)
        voz = (np.sin(2 * np.pi * 200 * t) * 12000).astype(np.int16)
        self.assertGreater(energia(voz), energia(np.zeros(CHUNK, dtype=np.int16)))

    def test_vacio(self):
        self.assertEqual(energia(np.array([], dtype=np.int16)), 0.0)


class TestGrabadorFalso:
    """Simula arecord con audio pregrabado."""

    def test_energia_distingue_voz_de_silencio(self):
        t = np.linspace(0, 0.032, CHUNK)
        voz = (np.sin(2 * np.pi * 220 * t) * 10000).astype(np.int16)
        sil = np.zeros(CHUNK, dtype=np.int16)
        self.assertGreater(energia(voz), 0.01)
        self.assertLess(energia(sil), 0.001)


if __name__ == "__main__":
    unittest.main(verbosity=2)
