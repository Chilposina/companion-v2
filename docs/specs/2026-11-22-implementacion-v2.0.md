# Spec de Implementación — V2.0 en la máquina actual

**Fecha:** 2026-11-22
**Estado:** propuesta. Requiere que el spec de producto esté aprobado primero.
**Device objetivo:** HP Laptop 15s-gr0xxx (chilposina15)

> **Qué es este documento y qué no.**
> El **spec de producto** (`2026-11-22-asistente-cuidado-v2.md`) define **qué es** el
> asistente y **cómo se mide que cuida**. Este documento define **cómo se construye la
> primera versión, en este hardware, hoy**.
>
> Todo lo que aquí es específico de esta máquina **deja de ser requisito del producto** en
> cuanto el producto se mueva a otro dispositivo. Es restricción de **V2.0**, no ley.
>
> **Por qué esta separación existe:** v1 mezcló las dos cosas y terminó eligiendo el avatar
> y el stack por lo que era fácil *en este laptop* (Gnomelets es solo GNOME y GPL-3.0),
> no por lo que servía al producto. Esa es una buena razón para un prototipo y una mala
> razón para un producto.

---

## 1. Hardware, medido

Todo lo de esta tabla fue **medido**, no estimado. Fuente: `companion/RESULTADOS-*.md`.

| Recurso | Valor | Consecuencia |
|---|---|---|
| CPU | Ryzen 5 3500U, 4C/8T, Zen+ | Prefill ~14–112 t/s según backend |
| RAM | 13 GiB útiles, **DDR4-2400 single channel (~19.2 GB/s)** | 🔴 **El techo real.** Limita la velocidad de generación. |
| GPU | Radeon Vega 8 (RADV RAVEN), sin ROCm | Solo sirve vía **Vulkan** con llama.cpp |
| Sesión | GNOME Shell 50.1 en **Wayland** | 🔴 Mata ventanas transparentes always-on-top |
| Pantalla | 1366×768 | Poco espacio: la interfaz debe ser mínima |
| Micrófono | Realtek ALC236, funciona | Sirve, pero con deuda (ver §3) |
| Disco | ~171 GB libres | Suficiente para varios modelos |

### 1.1 Benchmarks ya medidos

| Modelo / etapa | Backend | Resultado |
|---|---|---|
| Qwen2.5-3B Q4_K_M | Vulkan | **8.59 t/s** generación, 112 t/s prefill |
| Qwen2.5-3B Q4_K_M | CPU 4 hilos | 7.60 t/s generación, 14.39 t/s prefill |
| Hermes 4 14B Q2_K | Vulkan | **2.90 t/s** → descartado para voz |
| faster-whisper base int8 | CPU | STT RTF 0.43 |
| Kokoro-82M ONNX | CPU | TTS **RTF ≈ 1.0** (constante) |
| all-MiniLM-L6-v2 | CPU | ~68 textos/s |

**Lectura:** la velocidad de generación está limitada por **ancho de banda de RAM**, no por
la GPU. Un 14B a 2.90 t/s no es un problema de configuración: es física de esta máquina.

---

## 2. Cómo se cumple el spec de producto aquí

El spec de producto exige (§11.1): STT tolerante a acento chileno, LLM que redacte corto
en español de Chile, TTS con RTF bajo, señal emocional solo por texto, memoria verificable,
semántica en español.

Aquí se traduce a un stack concreto. **La licencia es requisito de producto, así que todos
los candidatos se filtraron por ella.**

### 2.1 Stack candidato (a medir antes de adoptar)

| Tarea | Candidato | Licencia | Qué resuelve | Riesgo |
|---|---|---|---|---|
| **STT** | `parakeet-tdt-0.6b-v3` (ONNX) | CC-BY-4.0 | **2.9 % WER chileno**, 733 ms CPU (el actual hace 11.5 %) | Benchmark de habla leída; el habla pausada de adulto mayor puede degradar |
| **LLM** | Qwen3.5-2B Q4 | Apache-2.0 | ~1.5 GiB RAM → deja aire para el resto | **tok/s local sin medir**; es multimodal, requiere GGUF sin visión |
| **TTS** | Supertonic 3 | Código MIT, pesos OpenRAIL-M | **RTF 0.097** vs Kokoro 1.0 | ⚠️ **Hereda acento de la voz de referencia** |
| **TTS fallback** | Piper `es_MX` | Apache-2.0 (base no documentada ⚠️) | Acento latino neutro | Licencia de la base no documentada → riesgo comercial |
| **Embeddings** | `multilingual-e5-small` | MIT | Español real (MiniLM es de inglés) | ~2× más lento que MiniLM, irrelevante a 1–2 textos por turno |
| **Índice** | `sqlite-vec` (`vec0`) | Apache-2.0/MIT | Miles de vectores | Proyecto joven (0.1.x), bugs recientes de DELETE |

Detalle completo, fuentes y descartes: **`research/modelos-2026.md`**.

### 2.2 La cuenta de latencia

Con el stack actual (Kokoro RTF 1.0):

```
ASR 1.6 s + LLM 40 tok @ 8.59 t/s = 4.7 s + TTS 5.2 s de audio × 1.0 = ~10 s  ❌
```

Con TTS nuevo (RTF 0.1):

```
ASR ~0.6–1.2 s + LLM 4.7 s + TTS ~0.5 s ≈ 6 s  ✅  (< 8 s del criterio)
```

> **Conclusión:** **el TTS es el cambio de mayor apalancamiento del proyecto.** No es una
> optimización: es la diferencia entre que el producto sea viable o no en este hardware.
> Y no requiere tocar la arquitectura.

### 2.3 Voz y acento (el hueco real)

**No existe una voz TTS chilena open-weight y comercialmente limpia en 2026.** Piper solo
publica `es_AR`, `es_ES`, `es_MX`. Las chilenas que existen son no-comerciales (MMS) o
demasiado grandes para esta CPU (Orpheus 3B).

| Ruta | Cuándo | Qué cuesta |
|---|---|---|
| Voz latina neutra (`es_MX`) | **V2.0** | Acento no chileno, pero neutro |
| Fine-tune sobre dataset chileno abierto | **V3** | Trabajo de entrenamiento; única vía con acento chileno y licencia propia |

**Validación obligatoria:** escuchar el TTS en español **antes** de adoptarlo. Un TTS que
hereda acento inglés suena extranjero y arruina la cercanía, aunque tenga RTF de 0.097.

---

## 3. Deuda técnica heredada de v1 (no re-descubrir)

| Problema | Causa | Solución |
|---|---|---|
| PyAV incompatible en faster-whisper | Falla con ruta de archivo | Pasar `np.ndarray` float32 |
| `~/.cache/uv` read-only en sandbox | Permisos del sandbox | `UV_CACHE_DIR` local al proyecto |
| Server de larga vida muere | `bwrap --die-with-parent` | Lanzar **fuera** del sandbox |
| Benchmarks de GPU inválidos en sandbox | `/dev/dri` no expuesto | Medir **fuera** del sandbox |
| GNOME Sound Recorder produce FLAC corrupto | Encoder | Usar `arecord` |
| Transitorio del codec ALC236 al abrir ALSA | Primeros ms saturados | Calentamiento de 1 s |
| `gnome-extensions enable` no recarga JS | Requiere reinicio de sesión | Solo si se toca la extensión (que V2.0 no hace) |
| Música de fondo rompe el micrófono | No hay separación de fuentes | **Límite físico**, no bug. Documentado. |

> **Nota:** el último es el más importante para el producto. Si el usuario escucha música,
> el asistente **no oye**. Está verificado que no es un problema de energía (CV/p90
> normalizado casi idéntico): es incapacidad de separar voces. **Es un límite de la
> máquina, y hay que asumirlo o cambiar de hardware.**

---

## 4. Qué se reutiliza del código de v1

| Archivo | Se reutiliza | Cambio |
|---|---|---|
| `conversar.py` (bucle + VAD) | ✅ Casi entero | El VAD que corta al terminar de hablar es bueno |
| `guardia.py` | ✅ **Como patrón** | Es la idea correcta (robustez en código); en V2.0 cambia de "validar canciones" a **reglas de C4** |
| `loop_voz.py` — SYSTEM_PROMPT | ✅ **Congelado** | Cumple C2. No se vuelve a tocar. |
| `acciones.py` (música) | 🔄 Reencuadrado | Deja de ser el producto; pasa a ser **una oferta de C3** |
| `avatar_estado.py` / `avatar/` | ❌ **No en V2.0** | El avatar es opcional y posterior. Además Gnomelets es GPL-3.0. |

---

## 5. Entorno

| Aspecto | Decisión |
|---|---|
| Proceso del LLM | Fuera del sandbox, persistente (`systemd --user`) |
| Puerto | **8082** (D13: 8080 queda reservado) |
| Modelos en disco | Fuera de Git (`.gitignore`); respaldo separado si se consideran irrecuperables |
| Terminal | No asumir `kitty` ni `$TERM` específico (v1 solo funcionaba ahí) |

---

## 6. Próximo paso de implementación: medir los 3 cambios

**Objetivo:** cerrar el stack técnico antes de escribir una línea de memoria.

| # | Qué medir | Criterio de aceptación | Si falla |
|---|---|---|---|
| **1** | **TTS**: Supertonic 3 / Piper `es_MX` vs Kokoro | RTF < 0.3 **y** suena chileno/latino aceptable | Probar otra voz; el TTS es no-negociable |
| **2** | **ASR**: parakeet-tdt-0.6b-v3 vs whisper-base | Error de transcripción menor **en tu voz real**, no solo en benchmark | Mantener whisper; es independiente del resto |
| **3** | **LLM**: Qwen3.5-2B vs Qwen2.5-3B | ≥ 8 t/s y el tono de C2 se mantiene | Quedarse con Qwen2.5-3B (ya funciona) |

**Orden recomendado:** 1 primero (mayor apalancamiento, mayor riesgo de bloqueo), luego 3,
luego 2. El ASR es el menos crítico porque **el actual ya funciona a 6 s**.

**Regla:** cada medición se escribe en `companion/RESULTADOS-*.md` con el mismo formato de
v1 (medido, no estimado), y **desde la máquina real, fuera del sandbox**.

---

## 7. Lo que este documento NO decide

- **Qué es el producto** → spec de producto.
- **Las reglas de C4** → spec de producto §8 (son requisitos, no implementación).
- **El esquema de memoria** → spec de producto §6.1.
- **La licencia definitiva del producto** → se decide en V2.2/V3, no aquí.

---

## 8. Riesgos de esta fase

| Riesgo | Mitigación |
|---|---|
| El TTS nuevo suena extranjero en español | Escuchar **primero**; es el único criterio que no se negocia |
| Ningún modelo nuevo mejora lo actual | Quedarse con Qwen2.5-3B y Kokoro. **V2.0 es 100 % construible con v1.** |
| Se invierte tiempo en tuning técnico y no en cuidado | **Este documento es una tarea acotada (§6), no una fase.** Si los 3 puntos no pasan en su tiempo, se congela el stack y se pasa a memoria. |
| Se repite la trampa de v1 | El criterio de la fase **no es la latencia**, es el cuidado. Este documento existe para que el hardware no vuelva a secuestrar el proyecto. |
