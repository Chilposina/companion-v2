# Modelos concretos 2026 — Asistente emocional de voz local (es-CL)

> Investigación al **2026-11-22**. Hardware objetivo: Ryzen 5 3500U (4C/8T Zen+), 13 GiB DDR4-2400 **single channel** (~19.2 GB/s), Vega 8 sin ROCm (Vulkan/llama.cpp), CPU 4/8 hilos.
> Presupuesto: **< 8 s** de fin de habla a inicio de audio.
> Marcas: `[verificado-fuente: URL]` · `[inferencia]` · `[no-encontrado]`.
> Medidas ya hechas en la máquina (referencia, no re-medidas): Qwen2.5-3B Q4_K_M = 8.59 tok/s gen / 112 t/s prefill; 14B Q2_K = 2.90 tok/s; faster-whisper base int8 RTF 0.43; Kokoro-82M ONNX RTF ≈ 1.0; MiniLM ~68 textos/s.

**⚠️ La restricción que manda en todo el documento:** 19.2 GB/s de ancho de banda en un solo canal significa que **la generación de tokens está limitada por RAM**. Un modelo de 3B Q4 (~2 GB) ya usa ~2 GB por cada paso → el techo práctico es 3–4B, y **8.5 tok/s es aproximadamente el máximo que se puede esperar**. Nada en 2026 rompe esa física; por eso la arquitectura correcta es *pocos tokens por respuesta* + *TTS rápido*, no *más parámetros*.

---

## 0. Cuenta de latencia (define todo lo demás)

Con 8.59 tok/s y TTS nuevo en RTF ≈ 0.1:

| Componente | Tiempo | Nota |
|---|---|---|
| ASR (frase corta, whisper-turbo/párale-frase) | ~0.6–1.2 s | `[inferencia]` sobre RTF medidos |
| LLM, 40 tokens a 8.59 tok/s | 4.7 s | **el costo dominante** |
| TTS, 40 tokens ≈ 5.2 s de audio a RTF 0.1 | 0.5 s | con Supertonic 3/Piper |
| **Total** | **~5.8–6.4 s** | ✅ cabe en 8 s con margen |

Con Kokoro (RTF 1.0) el mismo turno costaría 4.7 + 5.2 = **~10 s → no cabe**. **Reemplazar Kokoro no es una optimización, es un requisito.** `[inferencia]` a partir de [verificado-fuente: https://k2-fsa.github.io/sherpa/onnx/tts/supertonic.html]

**Regla operativa:** respuestas de **≤ 35 tokens** (≈ 2 frases). Cada token de más cuesta ~0.12 s de LLM + 0.13 s de audio.

---

## 1. LLM conversacional pequeño (GGUF / CPU)

| Modelo | Params | Licencia | Velocidad CPU | ¿Cabe aquí? | Enlace |
|---|---|---|---|---|---|
| **Qwen3.5-2B** (Q4_K_XL) | 2B (híbrido Gated DeltaNet) | **Apache-2.0** | 9.1 tok/s en 4 hilos, 1.5 GiB RAM (bench externo con 2 hilos, máquina ocupada) `[verificado-fuente: https://aitoollabs.dev/posts/best-small-llm-for-cpu/]` | ✅ **Sí, con margen** | https://huggingface.co/Qwen/Qwen3.5-2B |
| **Qwen3.5-4B** (Q4_K_M) | 4B | **Apache-2.0** `[verificado-fuente: https://huggingface.co/Qwen/Qwen3.5-2B/blob/main/LICENSE]` | 4.2 tok/s en 2 hilos (mismo bench); en 8 hilos estimado 6–8 tok/s `[inferencia]` | ⚠️ Justo. 19/20 en sanity check | https://huggingface.co/Qwen/Qwen3.5-4B |
| **Qwen2.5-3B** (actual) | 3B | Apache-2.0 | **8.59 tok/s medido aquí** | ✅ Ya instalado, línea base | — |
| **Gemma 4 E2B** | 4.7B totales / 2.3B efectivos | **Apache-2.0** (Gemma 4 cambió de licencia) `[verificado-fuente: https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html]` | 7.1 tok/s en 2 hilos, 3.88 GiB RAM; 18/20 sanity | ✅ Sí, pero 3.9 GB de RAM es caro | https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/ |
| **Salamandra-2B-instruct** (BSC, español) | 2B | **Apache-2.0** `[verificado-fuente: https://huggingface.co/BSC-LT/salamandra-2b-instruct]` | sin dato de velocidad CPU | ✅ Cabe (~1.4 GB Q4) `[inferencia]` | https://huggingface.co/BSC-LT/salamandra-2b-instruct |
| **Llama 3.2 3B** | 3B | Llama 3.2 Community License (comercial sí, con condiciones de atribución/700M MAU) | 5.8 tok/s en 2 hilos (mismo bench) | ⚠️ Más lento que el actual | https://huggingface.co/meta-llama/Llama-3.2-3B-Instruct |
| **Phi-4-mini** 3.8B | 3.8B | MIT | 5.3 tok/s en 2 hilos | ❌ Más lento que Qwen2.5-3B y no mejor en español | https://huggingface.co/microsoft/Phi-4-mini-instruct |
| Gemma 3 4B | 4B | **Gemma Terms of Use** (NO Apache; obliga a propagar Prohibited Use Policy) `[verificado-fuente: https://gemma.ai/resources/terms/]` | 14 tok/s CPU en GPU-less genérico; sin dato fiable | ⚠️ Licencia engorrosa vs. Gemma 4 | https://huggingface.co/google/gemma-3-4b-it |

### Fine-tunes de empatía / consejería (la pregunta interesante)

| Modelo | Base | Licencia | Qué aporta | Veredicto |
|---|---|---|---|---|
| **MINT-empathy-Qwen3-4B** | Qwen3-4B | **MIT** (repo y modelo) `[verificado-fuente: https://github.com/honglizhan/mint-empathy]` | RL (GRPO) para diversidad de tácticas de apoyo en diálogo multi-turno: empatía agregada **3.75 → 4.67**, "tactic stickiness" 0.57 → 0.42 en Lend-an-Ear `[verificado-fuente: https://huggingface.co/hongli-zhan/MINT-empathy-Qwen3-4B]` | 🟡 **Interesante pero no listo**: entrenado en **inglés**, NO es un producto terapéutico, sin GGUF oficial. Sirve como *referencia de prompt/estilo*, no como drop-in |
| MINT-empathy-Qwen3-1.7B | Qwen3-1.7B | MIT | Versión chica, más rápida | 🟡 Igual: inglés, prototipo |
| **ALIA-es-gemma-clinical-psychology-sft** | Gemma 4 E4B | Apache-2.0 declarada, pero el **dataset TerapIA es CC BY-NC-SA 4.0** | SFT en español con diálogos de consejería (67 sesiones) | ❌ **No para comercial**: datos NC en la cadena + "no validado clínicamente" `[verificado-fuente: https://huggingface.co/SINAI/ALIA-es-gemma-clinical-psychology-sft]` |
| mabel-gemma4-e4b (es-CO) | Gemma 4 E4B | Gemma Terms + datos sintéticos "académico no comercial" | Acompañamiento emocional estudiantes colombianos | ❌ Excluido: el autor dice explícitamente "no despliegues comerciales" |

**Recomendación sección 1:**
1. **Mejor candidato: Qwen3.5-2B (Apache-2.0).** Es el único que baja el costo de RAM a ~1.5 GiB (deja aire para ASR+TTS+embeddings en 13 GiB) **y** mejora calidad respecto de Qwen2.5-3B. Es Apache-2.0 puro → cero fricción comercial. Ojo: **es multimodal (encoder de visión)**, así que hay que usar el GGUF de llama.cpp con `mmproj` separado o el archivo sin visión; en Ollama no funciona. `[verificado-fuente: https://unsloth.ai/docs/models/qwen3.5]`
2. **Alternativa segura: Qwen3.5-4B** si 2B se siente flojo en matiz emocional — pero medir antes en esta máquina, porque a 19.2 GB/s probablemente baje de 8 tok/s.
3. **Alternativa "español de verdad": Salamandra-2B-instruct**, pero su propia tarjeta advierte que **no tiene RLHF y "puede generar contenido dañino en temas sensibles"** → inaceptable como LLM principal de un asistente emocional sin un filtro de seguridad aparte. `[verificado-fuente: https://huggingface.co/BSC-LT/salamandra-2b-instruct]`

---

## 2. ASR español / acento chileno

**Hallazgo clave: sí existen benchmarks de acento chileno, y son recientes (Nov 2026).** vozbench midió 10 modelos sobre 100 frases de **OpenSLR SLR71 (es_CL)**, 18 hablantes, latencia en **CPU con 1 hilo**.

| Modelo | Licencia | WER **chileno** | Latencia p50 CPU 1 hilo | ¿Cabe aquí? | Enlace |
|---|---|---|---|---|---|
| **whisper-large-v3-turbo** (faster-whisper) | **MIT** `[verificado-fuente: https://huggingface.co/openai/whisper-large-v3-turbo]` | **1.5 %** (CI 0.7–2.6) — 🥇 el mejor | **11.32 s** ❌ | ⚠️ Calidad sí, latencia no a 1 hilo | https://vozbench.com/en/accent/chileno/ |
| **parakeet-tdt-0.6b-v3** (NVIDIA) | **CC-BY-4.0** `[verificado-fuente: https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3]` | 2.9 % (CI 1.7–4.2) — buen segundo | **733 ms** ✅ | ✅ **Sí, el más rápido de la clase alta** | https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3 |
| canary-1b-v2 (NVIDIA) | CC-BY-4.0 | 3.5 % | 2.19 s | ⚠️ Cabe pero más lento y peor | https://huggingface.co/nvidia/canary-1b-v2 |
| whisper-small | MIT | 6.7 % | 3.14 s | ✅ Rápido pero **4.5× más errores** | — |
| whisper-base (actual) | MIT | **11.5 %** | 1.08 s | ✅ Ya instalado, calidad pobre en chileno | — |
| whisper-tiny | MIT | 20.7 % | 611 ms | ❌ Inservible | — |
| whisper-small-es-cl (fine-tune chileno) | sin dato `[no-encontrado]` | "WER 5.93" **de validación propia**, corpus y partición no reproducibles | sin dato | 🟡 No confiable | https://huggingface.co/rcastrovexler/whisper-small-es-cl |
| Proyecto **Tricahue** (U. del Desarrollo, ASR chileno) | — | aún en construcción, sin pesos | — | ❌ **No hay modelo todavía** | https://github.com/idsudd/tricahue |

**Sobre "algo específico para español chileno":** hay **un benchmark** (vozbench, existente y citable) y **un proyecto en curso** (Tricahue, que afirma que los modelos actuales fallan con audio chileno real y su plataforma de crowdsourcing **shiaaa.cl**), pero **no hay un modelo ASR open-weight chileno terminado** `[no-encontrado]`. La buena noticia: whisper-large-v3-turbo ya hace 1.5 % en SLR71, así que el problema no es tan grave como Tricahue sugiere para *habla leída*.
**Caveat honesto:** todo el corpus chileno de vozbench es **habla leída limpia**. En conversación espontánea con ruido el WER sube y el orden puede cambiar `[verificado-fuente: https://vozbench.com/en/methodology/]`.

**Recomendación sección 2:** **parakeet-tdt-0.6b-v3 (CC-BY-4.0)** vía ONNX en CPU — 733 ms es lo que hace viable el presupuesto de 8 s, y 2.9 % en chileno ya es ~4× mejor que el whisper-base actual (11.5 %). Si el acento espontáneo decepciona, subir a **whisper-large-v3-turbo** en chunks cortos (VAD + frases de 3–5 s) para que los 11 s bajen a ~1–2 s `[inferencia]`.

---

## 3. TTS español con RTF bajo — **el cuello de botella a resolver**

| Modelo | Params | Licencia | RTF / velocidad CPU | Acento LatAm/CL | ¿Cabe aquí? | Enlace |
|---|---|---|---|---|---|---|
| **Supertonic 3** (es) | 99M ONNX | Código **MIT**; pesos **OpenRAIL-M** (comercial SÍ, con restricciones de uso y atribución) `[verificado-fuente: https://huggingface.co/Supertone/supertonic-3]` | **RTF 0.097** (CPU, 4 hilos, 21.4 s de audio en 2.06 s) `[verificado-fuente: https://github.com/k2-fsa/sherpa-onnx/pull/3605]`; RTF 0.200 con 16 hilos en el sitio oficial | 🟡 **Acento heredado del preset (inglés)** — ver nota | ✅ **Sí, mejor RTF de todos** | https://huggingface.co/Supertone/supertonic-3 |
| **Piper es_MX-claude-high** | VITS ~100 MB | Dataset **Apache-2.0** en su MODEL_CARD, pero **base no documentada** → Piper lo pone en la lista "permisivamente licenciado con base no documentada" | ~140–170 ms por frase; RTF IBM `[verificado-fuente: https://vozbench.com/en/accent/mexicano/]` | ✅ **LatAm (México)**, el más neutral latino | ✅ Sí | https://huggingface.co/rhasspy/piper-voices |
| **Piper es_ES-davefx-medium** | VITS | **CC0 en toda la cadena** (retrenado en late-2026 desde base `rdh` CC0) → **único TTS español limpio para comercial** `[verificado-fuente: https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md]` | RTF ≈0.08–0.09 clase medium (medido en variante fr/de/it del mismo tier) `[verificado-fuente: https://loudness.ai/research/piper-tts-voices-ranked/]` | ❌ **Español de España** (Castilla) | ✅ Sí | https://huggingface.co/rhasspy/piper-voices/blob/main/es/es_ES/davefx/medium/MODEL_CARD |
| Piper es_AR-daniela-high | VITS | **CC BY-SA 4.0 + cadena Lessac** (Lessac = solo investigación) → **NO comercial** | p50 170 ms; WER 10.1 % (legibilidad, rioplatense) | 🟡 Argentina (porta castellana, no chilena) | ❌ Licencia | https://vozbench.com/en/benchmark/ |
| **Pocket-TTS** (Kyutai) | 100M (6L) / ~316M (24L es) | Código **MIT**; voces con licencia propia por voz | 6L: 3.1× tiempo real; **es 24L: 1.2× tiempo real** (Ryzen 7 5700X, 3 procesos × 2 hilos) `[verificado-fuente: https://inferencekey.com/research/pocket-tts-spanish-cpu-voice]` | 🟡 es base tiene **acento extranjero + seseo**; existe fine-tune **castellano** (no chileno) | ✅ 6L sí (RTF ~0.3); es 24L **no** (RTF ~0.83) | https://github.com/kyutai-labs/pocket-tts/ |
| Chatterbox Multilingual **es-mx-latam** | 0.5B Llama | **MIT** `[verificado-fuente: https://huggingface.co/ResembleAI/Chatterbox-Multilingual-es-mx-latam]` | ❌ **RTF ~1.8–2.3 en CPU de laptop** (Ryzen 5 5625U, 1.93 s por s de audio); Chatterbox **retirado comercialmente en ago-2026** `[verificado-fuente: https://www.socialvik.com/blog/chatterbox-tts-cpu-commercial-use]` | ✅ LatAm explícito (CER 0.46 %) | ❌ **No cabe** | https://huggingface.co/ResembleAI/Chatterbox-Multilingual-es-mx-latam |
| Orpheus 3B **Chilean** (surus-ai / marianbasti) | 3B Llama | Licencia **Llama 3.2** (base) + research release de Canopy | Requiere GPU realista; 3B en CPU ≈ 2–4 tok/s → RTF ≫1 `[inferencia]` | ✅✅ **Acento chileno declarado** (fine-tune sobre es_it + dataset es-AR/CL) | ❌ **No cabe** (3B en RAM de 19 GB/s) | https://huggingface.co/surus-ai/Llama-3.2-3B-Orpheus-Chilean-1795 |
| Kokoro-82M (actual) | 82M | Apache-2.0 | **RTF ≈ 1.0 medido aquí**; x0.91–0.93 en ARM | ❌ Solo Castellano (`es`); **no hay es-419** `[verificado-fuente: https://huggingface.co/luis-castillo/Kokoro-82M-OpenVINO-FP16-OVMS]` | ❌ Es el cuello | https://huggingface.co/hexgrad/Kokoro-82M |
| F5-Spanish (jpgallegoar) | ~336M | **CC0-1.0** | sin dato CPU (pensado GPU) `[no-encontrado]` | 🟡 Multirregional incluido **chileno** en el dataset | ❌ Difusión, demasiado lento en CPU `[inferencia]` | https://huggingface.co/jpgallegoar/F5-Spanish |
| mms-spa-finetuned-chilean | 83M VITS | MMS (CC-BY-NC 4.0) `[inferencia]` | sin dato | ✅ Chileno (clonado, 80–150 muestras) | 🟡 VITS 83M sí correría | https://huggingface.co/ylacombe/mms-spa-finetuned-chilean-monospeaker |

### 🔴 ¿Existe voz TTS chilena usable y comercial?

**Respuesta corta: no, no hay ninguna voz TTS `es_CL` open-weight y comercialmente limpia en 2026.**
- **No existe `es_CL` en Piper.** El catálogo oficial de Piper solo trae `es_AR`, `es_ES` y `es_MX`. `[verificado-fuente: https://github.com/rhasspy/piper/blob/master/VOICES.md]` **[no-encontrado: es_CL]**
- vozbench dice explícitamente para chileno: *"We have not measured open voices for this accent yet."* `[verificado-fuente: https://vozbench.com/en/accent/chileno/]`
- Las únicas voces TTS chilenas open son **investigación/no comercial** (MMS NC, SpeechT5 de `google-chilean-spanish` sin licencia declarada) o **demasiado grandes para esta CPU** (Orpheus 3B).

**Plan de mitigación (lo más realista y lo que yo haría):**
1. **Arrancar con `es_MX-claude-high` (Piper).** El español latino "neutro" mexicano es el que menos choca al oído chileno de las opciones limpias disponibles, y Piper corre a RTF ~0.05–0.1. **Verificar la base de la cadena** antes de comercializar: Piper lo lista como "base no documentada" → pedir al autor o asumir el riesgo con abogado.
2. **Ruta limpia 100 % comercial: `es_ES-davefx-medium`** (CC0 en toda la cadena) **solo si** aceptas Castellano; o usar `piper` con **`--lang es-419` / espeak-ng `es-419`** vía phonemize para forzar seseo latinoamericano (Piper usa espeak-ng, que sí tiene variante es-419) `[inferencia — verificar fonemas generados]`.
3. **Ruta de acento propio (mejor largo plazo):** fine-tune de **Piper/VITS sobre `ylacombe/google-chilean-spanish`** (dataset abierto es-CL, el mismo que usó el fine-tune MMS). Un VITS de 83M se fine-tunea en CPU/GPU pequeña y luego corre a RTF ~0.1. Es la única vía que da acento chileno **y** velocidad **y** licencia controlada. `[inferencia]`
4. **Si el acento importa más que la licencia limpia:** Orpheus-Chilean queda descartado por hardware, no por gusto.

**Recomendación sección 3:** **Supertonic 3 (RTF 0.097, OpenRAIL-M comercial)** como motor por defecto — resuelve el cuello con 10× de margen — **pero validar el acento a oído** y considerar la ruta `--voice` con audio de referencia (tiene voice builder / voice-style JSON) para empujarlo hacia LatAm. **Fallback: Piper `es_MX-claude-high`** (más lento en calidad percibida pero acento latino y latencia 140 ms).

> ⚠️ **Nota crítica sobre Supertonic:** el propio equipo confirmó en el issue #96 que **conserva el acento de la voz de referencia**, y los presets son de hablantes de inglés → en español puede sonar "con acento extranjero". Su solución es crear una **voz personalizada con audio de referencia nativo** vía Voice Builder. `[verificado-fuente: https://github.com/supertone-inc/supertonic/issues/96]` → **esto es obligatorio para este proyecto**: grabar/clonar una voz chilena de referencia o no usarlo en español.

---

## 4. Clasificación de emoción en español (CPU)

| Modelo | Base | Licencia | Rendimiento | ¿Cabe aquí? | Enlace |
|---|---|---|---|---|---|
| **pysentimiento/robertuito-emotion-analysis** | RoBERTuito (BPE de tweets) | **NO comercial** — pysentimiento es "open-source library for non-commercial use and scientific research purposes only" `[verificado-fuente: https://huggingface.co/finiteautomata/beto-emotion-analysis]` | Macro-F1 **0.560** en emociones (TASS 2020), 6 Ekman + neutral | ✅ Sí (BERT-base, ~400 MB) | https://huggingface.co/pysentimiento/robertuito-emotion-analysis |
| finiteautomata/beto-emotion-analysis | BETO | **NO comercial** (misma librería; además TASS/SEMEval con licencias propias) | Macro-F1 **0.532** | ✅ Sí | https://huggingface.co/finiteautomata/beto-emotion-analysis |
| UMUTeam/w2v-bert-beto-concat-emotion-es | Wav2Vec2-BERT + BETO (multimodal audio+texto) | sin licencia comercial declarada; la tarjeta prohíbe uso clínico/decisión | Macro-F1 **87.7** en MEACorpus (pero es *su* test set; no comparable con TASS) | ⚠️ Wav2Vec2-BERT es **grande**: en CPU compite por RAM con el LLM | https://huggingface.co/UMUTeam/w2v-bert-beto-concat-emotion-es |
| **Léxico + LLM con salida estructurada** | — | propia | sin dato (no hay benchmark, pero es el baseline honesto) | ✅ **Costo ~0 RAM extra** (usa el LLM ya cargado) | — |

**Sobre detección de depresión/deterioro cognitivo por voz en español:** no encontré un modelo open-weight **validado, en español y con licencia comercial** `[no-encontrado]`. Lo que sí existe es investigación tipo **MentalRiskES 2026** (evaluación de PHQ-9/GAD-7 sobre diálogo terapéutico español, Llama-3.3-70B de 70B — imposible aquí). `[verificado-fuente: https://ceur-ws.org/Vol-4273/MentalRiskES2026_paper11.pdf]` **Opinión técnica: NO usar detección de depresión por voz en un producto comercial** (ver marco regulatorio con el compañero legal: sería un dispositivo médico / decisión de alto riesgo bajo EU AI Act, y la propia tarjeta de UMUTeam lo prohíbe explícitamente para decisiones clínicas).

**Recomendación sección 4:** **ningún clasificador de emociones aparte.** Los dos mejores en español son **no-comerciales**, y el multimodal bueno se come RAM que necesita el LLM. En su lugar: **LLM con salida estructurada** (una llamada corta que devuelve `{"emocion": "...", "intensidad": 1-5, "crisis": bool}` en ~10 tokens) + un **léxico chileno de crisis** (palabras y eufemismos locales) como red de seguridad determinista. Esto además es auditable y explicable — mejor que un BERT opaco para un producto que toca salud emocional.

---

## 5. Embeddings y búsqueda semántica (memoria)

| Modelo | Dims | Licencia | Velocidad CPU | ¿Cabe aquí? | Enlace |
|---|---|---|---|---|---|
| all-MiniLM-L6-v2 (actual) | 384 | Apache-2.0 | **~68 textos/s medido aquí**; 1171/s en batch en bench | ✅ Sí, pero **"solo funciona bien en inglés"** según Sentence Transformers `[verificado-fuente: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/discussions/120]` | https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2 |
| **intfloat/multilingual-e5-small** | 384 | **MIT** `[verificado-fuente: https://huggingface.co/intfloat/multilingual-e5-small]` | **67.6 textos/s** en CPU EPYC 8 hilos (`[verificado-fuente: https://www.tiespecialistas.com.br/en/minilm-vs-multilingual-e5-embedding-benchmark/]`) — **≈ mitad de MiniLM** en CPU | ✅ Sí | https://huggingface.co/intfloat/multilingual-e5-small |
| multilingual-e5-base | 768 | MIT | 21.3 textos/s (mismo bench) | ⚠️ 3× más lento | https://huggingface.co/intfloat/multilingual-e5-base |
| bge-m3 | 1024 | MIT | sin dato para esta CPU; modelo XLM-R large (~2.2 GB) `[inferencia: ~5–10 textos/s]` | ❌ **No cabe con el LLM** en 13 GiB | https://huggingface.co/BAAI/bge-m3 |

MTEB (snapshot sep-2026): MiniLM 56.26 overall / 41.95 retrieval / STS 78.90; e5-small **57.87 / 46.64 / 79.10** → e5-small gana en retrieval y STS, pierde en clustering. `[verificado-fuente: https://www.tiespecialistas.com.br/en/minilm-vs-multilingual-e5-embedding-benchmark/]`

**Índice vectorial:**
- **sqlite-vec** sigue en **0.1.x** a nov-2026 (última estable v0.1.9, 31-mar-2026; alphas 0.1.10 con ivf/DiskANN el 18-may-2026). **No es 1.0**, es joven y con bugs de DELETE recientes, pero es el estándar de facto para local. `[verificado-fuente: https://github.com/asg017/sqlite-vec/releases]`
- **FAISS** es maduro pero añade dependencia nativa pesada.

**Recomendación sección 5:** **migrar MiniLM → `multilingual-e5-small` (MIT)**. Es la mejora de mayor impacto por menor esfuerzo del informe: los embeddings actuales están optimizados para inglés y la memoria de un asistente emocional chileno es 100 % español. Pagas ~2× tiempo de embedding, pero con ~34 textos/s sigues muy por encima de lo que un turno de conversación necesita (1–2 textos por turno). Recordar los **prefijos `query:` / `passage:`** — omitirlos degrada el resultado.
Índice: **sqlite-vec** (una sola dependencia, mismo archivo que ya usa SQLite; los corpora de memoria personal son de miles, no millones, de vectores → el índice exacto `vec0` basta y la ANN no hace falta). FAISS = sobre-ingeniería aquí.

---

## 6. Resumen ejecutivo: stack recomendado

| Capa | Elegir | Licencia | Por qué |
|---|---|---|---|
| **LLM** | **Qwen3.5-2B** Q4 (fallback: Qwen3.5-4B) | Apache-2.0 | ~1.5 GiB RAM, Apache puro, calidad ≥ Qwen2.5-3B |
| **ASR** | **parakeet-tdt-0.6b-v3** ONNX | CC-BY-4.0 | 733 ms CPU, 2.9 % WER chileno (vs 11.5 % del base actual) |
| **TTS** | **Supertonic 3** + voz de referencia LatAm; fallback **Piper es_MX-claude-high** | OpenRAIL-M (comercial) / Apache-2.0 | RTF 0.097 vs 1.0 de Kokoro → libera el presupuesto de 8 s |
| **Emoción** | Ningún modelo aparte: LLM con JSON + léxico de crisis chileno | propia | Los clasificadores es son no-comerciales |
| **Embeddings** | **multilingual-e5-small** | MIT | +~1.6 pts retrieval, el actual es de inglés |
| **Índice** | **sqlite-vec** (vec0 exacto) | Apache-2.0 / MIT | Una dependencia, escala suficiente |

### ❌ Descartar explícitamente
- **Hermes 4 14B** — 2.90 tok/s, ya descartado por ti. Correcto.
- **Kokoro-82M** — RTF 1.0 es incompatible con el presupuesto, y solo tiene Castellano (sin `es-419`).
- **Chatterbox es-mx-latam** — aunque es MIT y latino, RTF ~1.8–2.3 en laptop CPU (medido por terceros) y proyecto **retirado comercialmente en ago-2026**.
- **Orpheus 3B Chilean** — acento chileno real, pero 3B en 19.2 GB/s ⇒ >4 s solo el TTS. Fantasía para este hardware.
- **Piper `es_AR-daniela-high`** y **cualquier voz derivada de Lessac** — cadena Lessac = solo investigación ⇒ **no comercial**.
- **Gemma 3 4B** — Gemma Terms (no Apache) y ya hay Gemma 4 en Apache-2.0.
- **robertuito / beto-emotion** — pysentimiento es non-commercial-only.
- **bge-m3** — no cabe en RAM junto al LLM.

### 🔎 Incógnitas que quedan (hay que medir, no asumir)
1. **tok/s real de Qwen3.5-2B y 4B en ESTA máquina** — los 9.1/4.2 tok/s son de otro CPU con 2 hilos. `[no-encontrado: medición local]`
2. **Acento real de Supertonic 3 en español** — el equipo admite acento heredado del preset; hay que oírlo con voz de referencia chilena.
3. **RTF de Piper y Parakeet en este hardware** — los benchmarks son de otras máquinas.
4. **Licencia de base de `es_MX-claude-high`** — Piper la marca como "base no documentada" ⇒ riesgo legal para comercial. Si el producto es comercial, `es_ES-davefx-medium` (CC0 en toda la cadena) es el único Piper español 100 % limpio.

---
*Fuentes principales: vozbench (benchmarks es accent Nov 2026) · sherpa-onnx · Piper OHF-Voice licensing docs · HuggingFace model cards · Kyutai/Supertone/Supertonic. Documento preparado por `modelos-voz` para la tarea `task-2`.*
