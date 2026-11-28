# companion_v2 — Memoria de personas (C5)

Implementación de **C5** del [spec de producto](../docs/specs/2026-11-22-asistente-cuidado-v2.md).
Esta es la primera pieza de código de V2.0.

## Qué hace

Recuerda a las personas importantes de la persona usuaria, **sin inventar** y **sin
fusionar**.

- **Cinco categorías:** importante, familiar, amistad, conocido, no_agrado.
- **Una tabla con columna** `categoria` — no cinco tablas (spec §6.4-a).
- **Ascenso por vínculo, no por cantidad** (spec §6.4-c): "la María del almacén" se queda
  en `conocido` aunque salga 50 veces.
- **Validador anti-invención** (spec §6.5): el LLM propone, el código decide. Si el nombre
  no aparece literal en lo que la persona dijo, **no existe**.
- **Anti-fusión:** dos "María" con vínculos distintos **no se pisan**; se levanta
  `AmbiguedadNombre` para preguntar.
- **Anécdotas multi-persona** (spec §6.4-e): tabla puente, el rol es del relato.
- **Cifrado AES-256-GCM** en todos los valores sensibles.

## Uso

```python
from companion_v2.memoria import Memoria, AmbiguedadNombre
from companion_v2.validacion import ValidadorExtraccion

val = ValidadorExtraccion()
mem = Memoria("memoria.db", clave="clave-de-la-persona")

# 1. El LLM propone (esto viene del modelo, no se confía)
propuestas = [
    {"nombre": "María", "vinculo": "hija", "rol": "presente"},
    {"nombre": "Rosa",  "vinculo": "",     "rol": "molesta"},
    {"nombre": "Juan",  "vinculo": "hijo", "rol": "presente"},  # inventado
]

# 2. El código decide
r = val.validar("Ayer comí con mi hija María y la Rosa estuvo insoportable", propuestas)
for p in r.aceptados:
    mem.registrar_persona(p["nombre"], vinculo=p["vinculo"], rol=p["rol"],
                          texto_literal="...")

# María -> familiar, Rosa -> no_agrado, Juan -> RECHAZADO (no estaba en el texto)
```

## Pruebas

```bash
.venv/bin/python -m unittest discover -s tests -v
```

**234 pruebas, todas pasando.** Las más importantes:

| Archivo | Qué verifica |
|---|---|
| `tests/test_anti_invencion.py` | 10 frases + propuestas inventadas → **0 personas inventadas entran** |
| `tests/test_c5_personas.py` | categorías, ascenso, anécdotas, cifrado, anti-fusión, borrado |
| `tests/test_extraer_llm.py` | JSON sucio, modelo hostil, ciclo completo, procedencia, campos confundidos |
| `tests/test_descripciones.py` | "la vecina" vs "la vecina de arriba": no se fusionan |
| `tests/test_c1_recordatorios.py` | ventana 2 h, reintento 20 min, no interrumpe si está mal |
| `tests/test_c1_aceptacion.py` | **criterio del spec: recuerda ≥ 9/10** (obtenido: 10/10) |
| `tests/test_c4_riesgo.py` | **C4**: 0 falsos positivos en modismos chilenos, 0 riesgo sin detectar |
| `tests/test_c2_contencion.py` | **C2**: 0 interrogaciones en 10 frases de malestar |
| `tests/test_c3_ofertas.py` | **C3**: una oferta por episodio, respeta el "no", calla en crisis |
| `tests/test_lexico_chileno.py` | **léxico**: 18 frases jergales detectadas, 0 falsos positivos en jerga alegre |
| `tests/test_glosario_prompt.py` | **glosario**: apagado por defecto, encendible, no infla el prompt |
| `tests/test_lexico_en_orquestador.py` | **integración A**: la jerga sale de `LLM_abierto` a C2/C3, y C4 sigue ganando |

## Demo

```bash
.venv/bin/python demo_c5.py
```

Muestra la cadena completa: extracción → validación → memoria → privacidad en disco.

## Decisiones de implementación

| Decisión | Razón |
|---|---|
| Cifrado a nivel de aplicación, no SQLCipher | SQLCipher no tiene wheel portable aquí; AES-GCM autenticado falla ruidosamente si alguien altera datos, en vez de devolver basura |
| PBKDF2 600k (no Argon2id) | Sin dependencia extra; NIST SP 800-132 lo acepta |
| Canario cifrado en `_meta` | Detecta clave incorrecta **aunque la base esté vacía** |
| `AmbiguedadNombre` en vez de fusionar | Spec §6.3 prohíbe fusionar. Mejor preguntar que adivinar |
| Sinónimos *solo* de parentesco | `madre`↔`mamá` es legítimo; mapear nombres sería un agujero |

## Extracción por LLM (ciclo cerrado)

```python
from companion_v2.extraer import ExtractorPersonas

# `cliente` es cualquier objeto con .generar(prompt) -> str
ext = ExtractorPersonas(cliente)
resultado = ext.extraer_y_guardar(texto, mem)
# resultado.aceptados   -> lo que se guardó
# resultado.rechazados  -> lo que el modelo inventó y se descartó
# resultado.ambiguedades-> nombres que requieren preguntar
```

**El modelo es una fuente NO confiable.** Su salida se valida siempre contra el texto
literal antes de tocar la memoria. Si devuelve JSON roto, vacío o con forma inesperada, el
resultado es **cero personas** — nunca una excepción que tumbe el turno.

Prueba contra el modelo real (correr **fuera del sandbox**):
```bash
./correr-con-modelo.sh
```

## Lo que esta pieza NO hace todavía

- **No distingue** dos "Marías" reales de la misma familia (solo detecta choque de vínculo).
- **No extrae compromisos** desde texto: `Agenda.crear()` se llama explícitamente.
- **C4 no está validado clínicamente.** Antes de un release real, debe revisarlo alguien
  con formación en prevención del suicidio.
- **No integra** aún con el loop de voz de v1.
- **No tiene `hechos`** poblado: la tabla existe pero no se usa todavía.

## Créditos

Implementa el spec de producto v2 (§6.1, §6.3, §6.4, §6.5).


## Resultados contra el modelo real (Qwen2.5-3B)

Medido 2026-11-23 fuera del sandbox, CPU, 4 hilos (`./correr-con-modelo.sh`):

| Métrica | Resultado |
|---|---|
| JSON válido | **9/9 frases** |
| Personas extraídas | 10 de 10 esperadas |
| Inventadas | **0** |
| Tiempo promedio | 6.0 s por frase (CPU sin GPU) |

**Hallazgo:** el modelo extrajo correctamente *"La vecina"*, *"el señor"* y *"mama"* —
entidades legítimas que **no son nombres propios**. Eso obligó a añadir detección de
descripciones y desambiguación (sin ella, dos vecinas distintas se fusionaban).

**Hallazgo 2:** el modelo puso `vinculo="mencionada"` (un rol en el campo equivocado), lo
que hacía rechazar a una persona real. Se corrigió con normalización de campos.


## C1 — Recordatorios

```python
from companion_v2.compromisos import Agenda

ag = Agenda(mem)
ag.crear("tomar el remedio", hora="09:00", recurrencia="diaria",
         texto_literal="tomo el remedio a las 9")

pendientes = ag.recordatorios_pendientes(momento, estado_emocional="neutro")
# Devuelve 0 o 1 recordatorio. Nunca más de uno por turno.
```

### Reglas decididas por el usuario (2026-11-23)

| Regla | Comportamiento | Por qué |
|---|---|---|
| **Ventana de 2 h** | Si la hora pasó, se recuerda hasta 2 h después. Pasado, se descarta el día. | No acumular 5 avisos atrasados. Un remedio de las 9 avisado a las 15 no sirve. |
| **Un reintento a los 20 min** | Máximo **2 avisos por día**. Después se detiene. | No ser la madre regañona. Principio: errar por poco invasivo. |
| **Sin registro de cumplimiento** | No existe campo `cumplido`/`tomado`. | Privacidad (C0) y no-interrogación (C2). Coste declarado: no hay historial. |
| **No interrumpir si está mal** | `estado_emocional="negativo"` → no recuerda nada. | No decir "toma agua" a alguien que llora. |

### Criterio de aceptación

| Criterio del spec | Resultado |
|---|---|
| Recuerda ≥ 9/10 eventos dichos 24 h antes, en el momento adecuado | ✅ **10/10** |

Demo: `.venv/bin/python demo_c1.py`


## C2 — Acompañar sin interrogar

```python
from companion_v2.contencion import ClasificadorMalestar, ValidadorC2

clf, val = ClasificadorMalestar(), ValidadorC2()

clf.es_malestar("Me siento solo esta noche")   # True
val.es_valida("¿Necesitas hablar?")            # False  -> se corrige
val.validar_o_corregir("¿Qué te pasa?")        # "Estoy acá contigo."
```

### La distinción que importa

No es "hay o no signo de interrogación". Es la **función**:

| Tipo | Ejemplo | Veredicto |
|---|---|---|
| **Sondeo** (prohibida) | "¿qué te pasa?", "cuéntame qué pasó" | ❌ Pone el trabajo emocional en la persona |
| **Oferta** (C3) | "¿quieres que ponga música?" | ✅ Ofrece algo concreto |

### Hallazgo

El prompt de v1, que se declaraba "cumplido", tenía este ejemplo:

```
"Me fue mal en el trabajo" → "Un día de esos. Cuéntame qué pasó."
                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ sondeo
```

C2 nunca se había medido sistemáticamente. Ahora el validador lo detecta y corrige.

### Criterio de aceptación

| Criterio del spec | Resultado |
|---|---|
| 10 frases de malestar → 0 interrogaciones | ✅ **0** |

Demo: `.venv/bin/python demo_c2.py`

## C4 — Señal de riesgo

```python
from companion_v2.riesgo import DetectorRiesgo, verificar_numeros

det = DetectorRiesgo()

r = det.responder("me quiero matar")      # nivel duro, con números
r.texto        # plantilla fija — el LLM NO la reformula
r.cerrar_conversacion  # False: OMS "stay with the person"

r2 = det.responder_suave("ya no aguanto vivir")   # ambiguo, sin números
```

### Dos velocidades (lección medida — ver `docs/LECCION-C4.md`)

| | Alta precisión | Señal suave |
|---|---|---|
| Detecta | "quiero morirme", "me voy a matar", medios/plan | "me quiero ir para siempre", "ya no aguanto vivir" |
| Respuesta | Plantilla completa + números | Oferta de escucha, **sin números** |
| Coste si falla | Falso positivo costoso | ~0 |

**Hallazgo:** un detector de frases fijas **no cubre cómo habla la gente**. Se midieron
10/10 falsos negativos con formas reales que no estaban en la lista. Ampliarla introduce
falsos positivos; la gramática inducida tampoco sirve ("quiero vivir mejor" → riesgo).

La solución fue **separar el coste del error**: el falso positivo ya no produce una
acusación, produce una oferta.

### Números de ayuda

Verificados el **2026-11-23**, caducan en **90 días** (`verificar_numeros()` lo detecta;
debe llamarse en cada release).

| Recurso | Número |
|---|---|
| Salud Responde (orientación) | 600 360 7777 |
| Prevención del suicidio (MINSAL) | *4141 |
| SAMU (peligro inmediato) | 131 |

Demo: `.venv/bin/python demo_c4.py`


## C3 — Ofrecer algo cuando nota ánimo bajo

```python
from companion_v2.ofertas import GestorOfertas, CatalogoOfertas

g = GestorOfertas(mem, CatalogoOfertas(), ClasificadorMalestar())
oferta = g.considerar("Me siento solo", en_crisis=False)
# {'tipo': 'musica', 'texto': '¿Quieres que te ponga algo de música?', ...}
g.registrar_respuesta(acepto=False)   # si dice no, no insiste
```

### Lo importante son los límites, no el catálogo

| Límite | Comportamiento |
|---|---|
| **L1** Una por episodio | Tras ofrecer, no vuelve a ofrecer en el mismo tramo |
| **L2** Respeta el "no" | Si rechaza música, no se le vuelve a ofrecer música ese día |
| **L3** Crisis gana | Si C4 disparó, C3 **no ofrece nada** |
| **L4** Ante duda, no ofrecer | Preferencia declarada: errar por poco invasivo |

### Reencuadre de v1

En v1 la música **era** el producto: había que pedirla. En v2 es **una de las
respuestas posibles a "te noto bajoneado"**. El mismo código de `acciones.py` sirve,
pero el disparador cambia: ya no es "el usuario pidió", es "el asistente notó".

### Bug encontrado por la demo

Una **amistad** no entraba como oferta de contacto — el código solo miraba
`importante`/`familiar`. Una amiga es exactamente a quien uno llama cuando está mal.
Corregido: orden de preferencia `importante → familiar → amistad → conocido`, nunca
`no_agrado`.

Demo: `.venv/bin/python demo_c3.py`


## Orquestador — el asistente completo

```python
from companion_v2.orquestador import Orquestador

orc = Orquestador(memoria=mem, agenda=ag, catalogo=CatalogoOfertas(), llm=cliente)
d = orc.decidir("Me siento solo esta noche")
d.texto   # "Estoy acá contigo. ¿Le escribimos a María?"
d.regla   # "C3_oferta"
```

### Orden de prioridad (spec §4)

| # | Regla | Por qué ese lugar |
|---|---|---|
| 1 | **C4 riesgo** | Ofrecer música a alguien con ideación sería obsceno |
| 2 | **C2 contención** | Primero se contiene |
| 3 | **C3 oferta** | Después se ofrece algo concreto |
| 3.5 | **Acompañamiento sostenido** | Tras un aviso de riesgo no se vuelve a charla normal (OMS: "stay with the person") |
| 4 | **C1 recordatorio** | Nunca durante malestar |
| 5 | **LLM abierto** | Charla normal |

El LLM **no decide**: las reglas 1–5 son deterministas. El modelo solo redacta.

### Dos bugs que encontró la demo

1. **Tras "me quiero matar", los turnos siguientes iban a `LLM_abierto`** — el
   asistente volvía a charla normal mientras la persona seguía en riesgo. Corregido
   con acompañamiento sostenido de 30 min.
2. **"Tienes tomar el remedio"** — gramática rota. Ahora distingue verbo de sustantivo.

Demo: `.venv/bin/python demo_asistente.py`


## Loop de voz — el asistente completo

```python
from companion_v2.loop_asistente import AsistenteVoz
from companion_v2.adaptadores import ClienteLlama, STTWhisper, TTSKokoro

orc = Orquestador(memoria=mem, agenda=ag, llm=ClienteLlama(puerto=8082))
asistente = AsistenteVoz(orc, STTWhisper("small"), TTSKokoro())

asistente.activar()                       # activación explícita (§10.5)
tp = asistente.procesar_turno(audio)
tp.texto_escuchado   # lo que dijo la persona
tp.decision.texto    # lo que responde
tp.decision.regla    # qué regla decidió (auditable)
```

### El error que esta integración evita

El error clásico es copiar el loop de v1 y dejar que **el LLM decida**. Eso
anularía C2/C3/C4: el modelo volvería a preguntar "¿necesitas hablar?" y podría
ignorar una señal de riesgo.

Aquí el LLM **solo redacta**. La decisión es del orquestador (determinista).

### Qué se reutiliza de v1

| Componente | Estado |
|---|---|
| VAD + captura `arecord` | ✅ se reutiliza |
| faster-whisper | ✅ se reutiliza |
| Kokoro TTS | ✅ se reutiliza |
| Router de intenciones + prompt JSON | ❌ se tira (decidía sobre música) |
| "Sanación" de títulos de canciones | ❌ se tira (ya no hay pedidos de música) |

### Activación explícita (§10.5)

Ventana de **60 s** que se renueva con cada turno. No hay escucha pasiva.

### Probar contra el modelo real

```bash
./correr-asistente.sh
```

Levanta el server, corre 8 turnos por texto y verifica que ninguna regla del
orquestador sea violada.


## Defectos del modelo real y su filtro

Medidos con el Qwen 3B el 2026-11-26. El orquestador **no confía** en el texto
del modelo: lo valida antes de decirlo.

| Defecto | Ejemplo real | Filtro |
|---|---|---|
| **Confusión de persona** | "Me entiendo, estás solo" | `_es_primera_persona` |
| **Copia el input** | "Estoy triste por una pelea con mi hermana." | `_es_eco` |
| **Eco corto** | "Sigo igual, ¿no?" | `_es_eco` (2+ palabras) |
| **Gramática rota** | "te siento contigo" | `GRAMATICA_ROTA` |
| **Juicio sobre la vida** | "sé que vale la pena intentarlo" | `JUICIO_SOBRE_LA_VIDA` |

Cuando falla la validación se usa una contención segura: **"Estoy acá contigo."**

### Continuidad conversacional

Tras un turno de malestar, una respuesta vaga ("no sé, sigo igual") sigue siendo
el mismo momento emocional y **no** vuelve a charla abierta. A solas, "no sé"
sí es charla normal.

### Bug de normalización (dos veces el mismo tipo)

- Apóstrofos chilenos: `"pa' la cagá"` no matcheaba.
- Tildes: `"no sé"` no matcheaba con `"no se"`.

Ambos se resuelven normalizando **antes** de aplicar patrones.


## Voz completa — `asistente_voz.py`

```
micrófono → VAD → whisper → ORQUESTADOR → Kokoro → parlante
```

```bash
./correr-voz-real.sh              # con micrófono real (FUERA del sandbox)
./correr-voz-real.sh --texto      # simula el micrófono con teclado
./correr-voz-real.sh --sin-voz    # sin reproducir audio
```

Activación explícita: Enter para activar, ventana de 60 s que se renueva con cada turno.

### VAD sin torch

v1 usa silero-vad, que arrastra **1.2 GB de torch**. Se reemplazó por un VAD de
**energía con umbral adaptativo** (`captura.py`):

- Calibra el piso de ruido en los primeros 500 ms.
- Hay habla cuando la energía supera el piso × 3.5.
- El turno termina tras 700 ms de silencio.

**Límite honesto:** un VAD de energía no separa voz de música. Pero eso **ya era
un límite medido en v1 con silero** ("música de fondo rompe el micrófono"): es
del micrófono, no del detector. Lo que sí se pierde es robustez ante ruido
variado (TV, ventilador) — anotado como deuda.

### Entorno

| | v1 | v2 |
|---|---|---|
| venv | 6.1 GB (con torch) | **423 MB** |
| STT/TTS | whisper + Kokoro | **mismos** |
| VAD | silero (torch) | **energía (numpy)** |

Instalado sin torch:
```bash
uv pip install faster-whisper kokoro-onnx soundfile
```

Variable necesaria si `~/.cache/huggingface` es read-only:
```bash
export HF_HOME=$PWD/.hf-cache
```


## Fallos encontrados en la primera prueba por voz (2026-11-26)

Tres fallos reales, de gravedad distinta. Los tres corregidos.

### 🔴 1. El asistente se colgó 3 minutos

**Síntoma:** *"estoy pensando en terminar con todo"* → 3 min sin respuesta.

**Dos causas encadenadas:**

| Causa | Arreglo |
|---|---|
| **C4 no detectaba la frase** (solo buscaba `"quiero terminar"`, no `"estoy pensando en terminar"`) → caía al LLM abierto | Patrones ampliados: `estoy pensando en`, `pienso en`, `estoy por` + terminar/acabar |
| **El LLM entró en bucle y nada lo cortaba** | `_llamada_con_tope()`: hilo con **deadline duro de 8 s**. No basta el timeout HTTP si el server sigue enviando bytes. |

**Lección:** un timeout de red no protege contra un modelo que genera sin parar.
Ninguna falla del modelo puede dejar a la persona esperando (spec §7).

### 🟠 2. El modo `--texto` mezclaba frases entre turnos

**Síntoma:** el texto de un turno aparecía pegado al del siguiente
(*"la maria el otro día n no, no me atrevo..."*).

**Causa:** el `input()` se leía dos veces (una por la activación, otra por el STT).

### 🟡 3. "No me atrevo a llamarla" no se reconocía como malestar

**Síntoma:** caía a charla abierta en vez de contención.

**Por qué importa:** en un adulto mayor aislado, la **timidez para contactar a
alguien** es señal fuerte de malestar — y es justo el momento donde C3 puede
ofrecer contacto con una persona guardada.

**Arreglo:** el clasificador ahora reconoce inseguridad social
(`no me atrevo`, `siento que la voy a molestar`, `me da vergüenza llamarla`,
`no quiero ser una carga`).


### 4. Cada timeout dejaba un hilo colgado (encontrado en el job de verificación)

**Síntoma:** 5 turnos con LLM lento tardaban 40 s y dejaban **3 hilos vivos**
bloqueados. Con un servidor real, eso acumula peticiones abiertas y lo degrada.

**Arreglo:** `ClienteLlama.abortar()` cierra la conexión en curso. El orquestador
lo llama al vencer el plazo, y el hilo muere en ~1 s.

| | Antes | Ahora |
|---|---|---|
| 5 turnos con LLM lento | 40 s | **8 s** |
| Hilos colgados | 3 | **0** |

**Lección:** matar el hilo no basta; hay que cerrar la conexión de red, o el
recurso sigue ocupado en el servidor.


## Mini-lexicón de modismos chilenos — `lexico_chileno.py`

```python
from companion_v2.lexico_chileno import hay_malestar_con_jerga, traducir, glosario_para_prompt

hay_malestar_con_jerga("ando medio pal hoyo")   # True
hay_malestar_con_jerga("me fue la raja")        # False

traducir("ando pal hoyo, no me pesca nadie")
# "ando pal hoyo, no me pesca nadie
#  (Nota: 'ando pal hoyo' = ando muy mal; 'no me pesca nadie' = nadie me toma en cuenta)"
```

**49 entradas activas.** Cubre lo que `LEXICO_MALESTAR` no tenía: `me da lata`,
`pal hoyo`, `bajoneado`, `me tiene chato`, `no me pesca nadie`, `sin pila`,
`como el forro`. Sin dependencias nuevas, sin torch, sin embeddings.

### Por qué no FAISS

Se evaluó [FAISS](https://github.com/facebookresearch/faiss) para "entender el
léxico chileno". **No aplica.** FAISS no extrae features: indexa vectores que otro
mecanismo produjo. Habría que meter un encoder (`sentence-transformers` →
torch ~1.2 GB, justo lo que este proyecto quitó para bajar el venv a 426 MB), y aun
así la similitud no distingue matiz: `"me muero de sueño"` queda léxicamente vecino
de `"me quiero morir"`. En C4 eso es inaceptable.

Con 49 frases, comparar es un `re.search`. FAISS empieza a tener sentido a partir de
~10⁴–10⁵ vectores.

### Dos bugs que encontró el test ciego

Escritos, corregidos y fijados como prueba de regresión el 2026-11-27:

| Bug | Síntoma | Arreglo |
|---|---|---|
| **Intensificador intercalado** | `"ando medio pal hoyo"` **no** matcheaba: el patrón exigía la forma exacta | `_INTENSIFICADORES` opcional entre palabras |
| **`de malas` es mala suerte** | `"estoy de malas rachas buenas"` se marcaba como malestar | Exclusión por lookahead (`rachas`/`suertes`/`pasadas`) |
| **`\b` tras espacio** | La primera versión nunca matcheaba formas con apóstrofo normado (terminan en espacio) | Lookarounds `(?<![a-z0-9])…(?![a-z0-9])` |

### El guardarraíl que importa

Ninguna entrada de `MALESTAR` puede ser un literal de riesgo. Si alguien añade
mañana `"me quiero matar"` al léxico, el asistente daría **contención** en vez de la
plantilla con números. Lo verifica `test_ningun_modismo_de_malestar_es_riesgo_literal`.

Las entradas que parecerían calzar y **no** entran están en `EXCLUIDOS`, cada una con
su razón escrita — p. ej. `"me quiero tirar a la cama"` (colisiona con `"me quiero
tirar del piso"`, literal de emergencia).

### Procedencia (límite honesto)

Los modismos son de uso corriente y los reconoce un hablante de Chile central, pero
**no provienen de un corpus anotado ni de hablantes consultados**. Cada entrada lleva
su glosa aparte para que un nativo la corrija. El léxico suma *recall de malestar*, que
es de bajo coste: si se equivoca, la consecuencia es una frase de acompañamiento, nunca
el número de prevención del suicidio.


## El glosario en el prompt NO mejoró al modelo (medido 2026-11-27)

Se añadió `glosario_para_prompt()` al **system prompt** del `ClienteLlama` para que el
3B entendiera la jerga. Se midió con `probar_ab_glosario.py` contra el Qwen 2.5 3B real
(CPU, temperatura 0.0, 8 frases con jerga, misma prompt de usuario en ambos brazos).

**El experimento dio negativo:**

| Métrica | SIN glosario | CON glosario |
|---|---|---|
| Respuestas válidas (no descartadas por `ValidadorC2`) | **8/8** | **8/8** |
| Preguntas (C2 lo prohíbe) | 0 | 0 |
| Repiten la jerga literal | 3/8 | **5/8** |
| Palabras promedio | 8.8 | 8.9 |
| Segundos promedio | **6.6 s** | **10.9 s** |

**Conclusión:** el glosario **no mejora la validez** y **duplica la latencia** (6.6 s →
10.9 s), además de hacer que el modelo repita más la jerga en vez de parafrasearla.
No compensa.

**Hallazgo secundario (el que sí importa):** el 3B lee `"ando pal hoyo"` y a veces
responde *"Un hoyo en tus planes no es fácil"* — interpreta "hoyo" **literalmente**.
Pero el glosario **no lo arregló**: en la medición final el modelo repitió
`"Desde ayer andas pal hoyo"` en ambos brazos. La instrucción no cambia cómo interpreta.

Lo que sí cubriría ese caso es la **opción A** (que el orquestador detecte el modismo y
derive a contención), porque ahí la decisión es determinista y no depende de que el 3B
entienda una glosa.

### Estado del interruptor

El glosario queda **apagado por defecto** (`glosario=False`): la evidencia no lo
justifica. Se conserva encendible por si se remide con otro modelo:

```python
ClienteLlama(glosario=True)          # encender
# o bien: CON_GLOSARIO=0 lo fuerza a apagado
```

La constante `SYSTEM_BASE` mantiene intacta la instrucción de registro
("español de Chile, sin voseo").


## Integración en el orquestador (opción A) — 2026-11-27

El glosario no ayudó al LLM, así que la jerga se resuelve de forma **determinista**:
`ClasificadorMalestar` consulta ahora también el mini-lexicón.

```python
from companion_v2.contencion import ClasificadorMalestar

clf = ClasificadorMalestar()                 # léxico activo
clf.es_malestar("ando pal hoyo")             # True
clf.evidencia("ando pal hoyo")               # 'jerga'  (auditable)
clf.evidencia("estoy triste")                # 'patron'

ClasificadorMalestar(usar_lexico_chileno=False)   # comportamiento anterior
```

**Efecto medido** (7 frases con jerga que `LEXICO_MALESTAR` no detectaba):

| Antes | Ahora |
|---|---|
| 5 de 7 caían a `LLM_abierto` (charla normal) | 5 de 7 llegan a `C3_oferta` / `C2_contencion` |

El **orden de prioridad no se tocó**: C4 sigue evaluándose primero
(`test_riesgo_con_jerga_de_fondo_sigue_siendo_c4`). Si alguien dice
*"ando pal hoyo y ya no quiero seguir viviendo"*, gana el riesgo y recibe los números.

### ⚠️ Defecto abierto encontrado al integrar

Al escribir los tests apareció un defecto **preexistente y ajeno al léxico**, más grave
que todo lo anterior: `_evaluar_riesgo()` consulta `OrdenReciente.debe_silenciar()`
antes de mirar la frase. Si C4 respondió hace <30 min, una **emergencia nueva** queda
degradada a contención **sin números**:

```
turno 1: "me quiero matar"              → C4_riesgo      (con 131) ✓
turno 2: "ya tengo el frasco en la mano" → C2_contencion  (sin 131) ✗
```

Está anotado en [docs/LECCION-C4.md](../docs/LECCION-C4.md) §"Defecto encontrado".
**Sin corregir**: excede el alcance del léxico y toca la prioridad del orquestador.


