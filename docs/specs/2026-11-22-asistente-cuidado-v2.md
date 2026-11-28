# Spec de Producto — Asistente de Cuidado v2 (reenfoque)

**Fecha:** 2026-11-22
**Estado:** propuesta de reescritura completa. Reemplaza al spec v1
(`random(?/docs/superpowers/specs/2026-11-22-companion-v1-design.md`) como spec rector. **D16, D17 y D18 aprobadas el 2026-11-22** (§17.2). **C5, C4-detalle y micrófono cerrados el 2026-11-23**. **V2.0 sin bloqueantes de diseño** (§15).

**Este documento define el PRODUCTO**, no el dispositivo. Habla de qué es, para quién,
qué hace y cómo se mide que cuida. **No menciona hardware, modelos concretos ni
sistemas operativos, a propósito.**

- **Para construir la primera versión en la máquina actual** →
  `2026-11-22-implementacion-v2.0.md` (restricciones medidas, stack concreto, pasos).
- **Por qué el proyecto cambió de foco** → `docs/DIAGNOSTICO-REENFOQUE.md`.
- **Evidencia de modelos y límites legales** → `research/`.

> **Regla de lectura:** si una afirmación de este documento depende de la máquina donde
> corre hoy, está mal ubicada aquí y pertenece al spec de implementación.

---

## 1. Qué es este producto

**Un asistente de compañía que cuida a personas con dificultad para acompañarse solas.**

Personas target:
- **Adultos mayores que viven solos** ← caso primario
- **Personas con trastornos ansiosos** que la pasan mal para comunicarse con otros
- (Otros casos análogos, siempre del lado del acompañamiento, no del tratamiento.)

**Lo que el asistente HACE:**

1. **Recuerda cosas concretas dichas por la persona** y las trae a tiempo.
2. **Acompaña sin interrogar** cuando la persona está mal.
3. **Ofrece algo concreto** cuando nota ánimo bajo.
4. **Sugiere buscar ayuda real** si nota una señal seria de riesgo.
5. **Recuerda a las personas importantes** de la persona y no las confunde.

**Lo que el asistente NO es — y esta exclusión es parte del diseño:**

- ❌ **No es un terapeuta.** No trata, no diagnostica, no mide progreso clínico.
  *✅ D18 aprobada: el producto es acompañamiento, no terapia.*
- ❌ **No es un chatbot de compañía genérico** (tipo Replika). No existe para hacerte
  sentir que tienes una pareja; existe para ayudarte a vivir mejor tu día.
- ❌ **No es un asistente de productividad** (Alexa/Google). No busca, no corta el pasto
  digital. Sus funciones automáticas existen solo para servir a los 5 requisitos.

> **Tesis del producto, en una frase:**
> *Un asistente que te recuerda lo que te importa, no te interroga cuando estás mal,
> y te empuja hacia las personas, no hacia adentro de sí mismo.*

### 1.1 Por qué v1 no lo era

v1 (shimeji + voz + música) medía **viabilidad técnica**: latencia, avatar, reproducción
de música. Este spec cambia el sujeto: **el criterio de éxito es el cuidado, no la
latencia.** Ver `docs/DIAGNOSTICO-REENFOQUE.md` §2.

---

## 2. Los requisitos: C0–C5

Todo el diseño se justifica desde aquí. Si algo no sirve a C0–C5, **queda fuera del
MVP**.

| ID | Requisito | Señal de que se cumple (verificable) |
|---|---|---|
| **C0** | **Ser confiable y privado.** Dice la verdad sobre la persona; nunca la juzga; sus datos son suyos y puede borrarlos; está disponible cuando se necesita. | 0 invenciones de datos personales en tabla de evaluación; todo dato rastreable a una frase dicha por la persona; existe "borrar todo". |
| **C1** | **Recordar cosas concretas.** Remedios, agua, comer, dormir, compromisos. | Recuerda ≥ 9 de 10 eventos concretos dichos 24 h antes, en el momento adecuado. |
| **C2** | **No interrogar cuando está mal.** Refleja y acompaña; no hace encuestas. | 0 preguntas de sondeo ante estado emocional negativo en la batería de prueba. |
| **C3** | **Ofrecer algo concreto cuando nota ánimo bajo**, sin ser invasivo. | Ofrece **una** opción concreta, no más de una vez, y acepta que se le diga que no. |
| **C4** | **Sugerir ayuda real ante señal seria**, con reglas deterministas conservadoras. | Dispara solo con reglas auditables; 0 falsos positivos en batería de frases normales tristes. |
| **C5** | **Recordar personas importantes** y no confundirlas. | Nombres, vínculos y hechos asociados correctos; nunca funde dos personas. |

### 2.1 C0 — el requisito de la confianza (nuevo, no estaba en tu lista)

No es un requisito "extra": es la condición de posibilidad de los cinco. Un asistente que
se equivoca con seguridad hablando de la salud mental de alguien **no cuida, daña**.
C0 se descompone en tres propiedades verificables:

- **C0.1 Veracidad:** todo dato que el asistente afirma sobre la persona **proviene de algo
  que la persona dijo**, con fecha, y puede mostrar de dónde salió.
- **C0.2 No juicio:** el asistente nunca afirma un diagnóstico ni una condición
  ("estás deprimido", "tienes ansiedad"). Describe lo que la persona dijo, no lo interpreta.
- **C0.3 Reversibilidad:** la persona (o su cuidador autorizado) puede ver y borrar todo
  lo que el asistente recuerda, en una operación simple.

---

## 3. La regla dura del proyecto (R1)

> **R1. Ninguna decisión sobre el estado emocional de la persona la toma el modelo de
> lenguaje en lenguaje libre.**

Consecuencia mecánica:

| Función | Quién decide | Qué hace el LLM |
|---|---|---|
| ¿Está mal? ¿Cuánto? | **Reglas + léxico** (§7.1). El LLM solo confirma | Confirma, no decide |
| ¿Se sugiere ayuda real? (C4) | **Reglas deterministas con umbral conservador** (§8.2) | **Nada.** La frase está escrita por humanos y revisada |
| ¿Qué ofrezco? (C3) | **Catálogo + reglas** | Elige la *forma* de decirlo, no *si* decirlo |
| ¿Qué recuerdo? (C1/C5) | **Base de datos** | Nada. El dato viene de la base |
| ¿Cómo suena? (C2) | **Diseño del turno** | Pinta el tono de una respuesta ya estructurada |

**Fundamento medido:** el 3B de v1 inventó canciones a temperatura 0.0 y el prompt
"empático" empeoró la calidad. La robustez va en **código**, no en prompt. Se aplica al
cuidado con más rigor que a la música, porque el costo del error es mayor.

---

## 4. Cómo se organiza el sistema

La arquitectura de v1 era un pipeline lineal (voz → LLM → voz) con la lógica del cuidado
ausente. v2 mantiene el pipeline de voz y le agrega **la capa que faltaba: la memoria y la
política de cuidado.**

```
                    [voz de la persona]
                            │
                            ▼
                 ┌─────────────────────┐
                 │ STT  (local)        │  faster-whisper
                 └──────────┬──────────┘
                            │ texto
                            ▼
          ┌─────────────────────────────────────┐
          │     POLÍTICA DE CUIDADO  (R1)       │  ← ESTA ES LA PIEZA NUEVA
          │                                     │
          │  1. ¿hay señal de riesgo? ──────────┼──► C4: reglas deterministas
          │  2. ¿hay ánimo bajo? ───────────────┼──► C3: catálogo de ofertas
          │  3. ¿toca recordar algo? ───────────┼──► C1: agenda/compromisos
          │  4. ¿aparece una persona? ──────────┼──► C5: entidades
          │  5. ¿toca preguntar? ───────────────┼──► C2: turno sin interrogación
          └────────────────┬────────────────────┘
                           │ plan del turno
                           │ (estructurado: qué decir, con qué datos)
                           ▼
                 ┌─────────────────────┐
                 │ LLM  (local)        │  solo pinta el tono
                 │ presupuesto corto   │
                 └──────────┬──────────┘
                            │ frase
                            ▼
                 ┌─────────────────────┐
                 │ TTS  (local)        │
                 └──────────┬──────────┘
                            │
                            ▼
                 [voz al parlante] + [interfaz visual]
                            │
          ┌─────────────────┴──────────────────┐
          ▼                                    ▼
  ┌────────────────┐                 ┌──────────────────────┐
  │ MEMORIA        │                 │ INTERFAZ VISUAL      │
  │ cifrada, local │                 │ estados + retrospectiva │
  │ SQLite + FTS   │                 │ + "qué recuerdo"     │
  └────────────────┘                 └──────────────────────┘
```

### 4.1 Los cuatro cambios respecto de v1

1. **La política de cuidado va antes del LLM, no dentro.** v1 metía todo en el prompt; v2
   decide en código y el modelo solo redacta.
2. **La memoria es una base de datos, no un fragmento de prompt.** Se puede auditar,
   corregir, borrar y mostrar.
3. **La interfaz visual deja de ser una mascota y pasa a ser un estado del sistema**
   (ver §9): qué está escuchando, qué recuerda, cómo se siente el día.
4. **El avatar de descritorio es opcional.** El producto funciona sin él. Si existe, es una
   capa cosmética sobre una interfaz que ya funciona sola.

---

## 5. C2 — Acompañar sin interrogar (el único que YA funciona)

**Estado medido:** con el prompt conversacional de v1, *"Me siento solo esta noche"* →
**"Estoy aca contigo. No tienes que pasar esto solo."** Es el único criterio ya cumplido.

**Diseño:**
- El sistema clasifica el turno como *"estado emocional negativo"* (regla sobre el texto).
- Si lo es, la respuesta **no puede contener interrogación** sobre la emoción
  (lista negra: "¿qué te pasa?", "¿por qué te sientes así?", "¿necesitas hablar?").
- El LLM recibe un **formato de turno fijo**: reflejo + presencia. El modelo rellena el
  contenido; el formato no se negocia.

**Por qué funciona:** porque la contención no es una propiedad del modelo. Es una
propiedad de la **forma del turno**. v1 la obtuvo con few-shots; v2 la obtiene con
estructura y reglas, así no depende de que el modelo tenga un buen día.

---

## 6. C1 + C5 — Memoria (el corazón del producto)

### 6.1 Esquema de memoria: relacional, una tabla por concepto

La memoria de v1 no existía. La de v2 es **deliberadamente aburrida**: relacional,
legible, exportable. **SQLite** (no un vector store como memoria principal).

```
personas          -- C5
  id, nombre, categoria, vinculo, regla_origen, creada_en

menciones         -- cuántas veces y cuándo se habló de cada persona
  id, persona_id, cuando, texto_literal, tono

hechos            -- C1: lo que la persona dijo de sí misma o de otra persona
  id, tipo, descripcion, cuando_dijo, texto_literal, vigente_hasta
  [persona_id opcional: si el hecho es sobre alguien]

compromisos       -- C1: cosas de tiempo
  id, descripcion, hora, recurrencia, activo

anecdotas         -- C5: relatos donde puede haber VARIAS personas
  id, narrativa, cuando, texto_literal

anecdota_personas -- tabla puente: qué personas aparecen en qué anécdota, y con qué rol
  anecdota_id, persona_id, rol
```

**Reglas de la memoria:**

- **M1 — Solo lo dicho.** Un hecho entra a la base **solo si la persona lo dijo**. Se
  guarda el **texto literal** de donde salió, además del hecho extraído.
- **M2 — Cada hecho tiene fecha y dueño.** Siempre se puede responder "¿esto cuándo te lo
  escuché?".
- **M3 — Nada de diagnósticos ni perfil emocional.** La base **no tiene** campo "estado
  mental", "diagnóstico" ni "riesgo". **El estado emocional se usa en el turno y no se
  persiste como historia.** Esta regla no es solo ética: es lo que permite cumplir C1 y C5
  sin construir la "ilusión de relación continua" que la APA señala como riesgo y sin violar
  el Art. 16 bis de la Ley 21.719 (datos de salud). Ver §10.3.
- **M4 — Se puede corregir.** *"No es mi hermana, es mi prima"* → se corrige el registro,
  no se acumula una contradicción.
- **M5 — Se puede borrar.** Un comando, o un botón, borra todo: base, índice y logs.
- **M6 — Nada de perfiles de terceros.** De una persona conocida se guarda **lo que la
  persona dijo de ella**, no una valoración construida. Que Rosa "sea malhumorada" es un
  hecho dicho por la persona con fecha, no una propiedad de Rosa. Ver §6.4-f.

### 6.2 C1 — Recordar cosas concretas

- **Extracción:** al final de cada turno, se extraen hechos candidatos, que pasan por un
  **filtro de veracidad** (¿aparece el hecho en el texto literal de la persona?). Si no,
  se descarta.
- **Disparo:** cuando toca (hora del día + compromiso activo + no recordado hoy).
- **Forma:** máximo **un** recordatorio por turno, y jamás durante un momento emocional
  negativo (no se le interrumpe con "toma agua" a alguien que llora).

### 6.3 C5 — Recordar a las personas importantes

- Solo se guardan personas **nombradas explícitamente** por la persona.
- Cada persona guarda: nombre, vínculo, y los hechos que la persona asoció a ella.
- **Prohibición:** nunca fusionar dos entidades. Si hay duda entre "María mi hija" y "María
  mi vecina", **se pregunta cuál, o no se menciona.** Nunca se inventa un vínculo.
- **Dato mínimo:** no se guarda teléfono, dirección ni información de terceros que la
  persona no haya dicho para un fin concreto.

### 6.4 C5 en detalle — categorías de personas y anécdotas `[✅ APROBADO 2026-11-23]`

#### a) Por qué **una** tabla con categoría, y no cinco tablas

La propuesta natural es una tabla por categoría (`importantes`, `familiares`, `amistades`,
`conocidos`, `no_agrado`). **Se descarta**, por tres razones:

1. **Reclasificar rompe los datos.** Cuando María pasa de "conocida" a "importante" hay que
   borrar de una tabla e insertar en otra. Se pierde **cuándo** subió y **por qué**, y los
   hechos que cuelgan se quedan huérfanos.
2. **Cada consulta necesitaría 5 JOIN** solo para preguntar "¿conozco a María?".
3. **La escala no lo justifica.** Un usuario tiene **decenas de personas**, no miles. Un
   `SELECT` sobre 20 filas es instantáneo: **no se optimiza por velocidad lo que no tiene
   volumen.**

**Diseño elegido:** **una tabla `personas`** con `categoria` como columna.

```sql
categoria IN ('importante','familiar','amistad','conocido','no_agrado')
```

Reclasificar = **un `UPDATE` de una columna**. Consultar "¿conozco a María?" = **un
`SELECT`**, sin JOIN.

#### b) Las cinco categorías

| Categoría | Qué significa | Cómo se entra |
|---|---|---|
| **importante** | El círculo más cercano | Por **vínculo explícito** (pareja) o por **regla de ascenso** (§c) |
| **familiar** | Familia nombrada como tal | La persona dice explícitamente "es mi hermana/hijo/primo…" |
| **amistad** | Amigo nombrado como tal | La persona dice explícitamente "es mi amigo/amiga" |
| **conocido** | **Categoría de entrada por defecto** | Cada vez que aparece **un nombre nuevo** |
| **no_agrado** | Persona de la que se habla con rechazo | La persona dice que le cae mal o le desagrada |

#### c) La regla de ascenso: **por vínculo, no por cantidad** `[✅ APROBADO]`

Tu idea original era "si repite mucho a alguien, sube a importante". Se **precisó**, porque
hay quien se nombra mucho y **no** es importante: *"la María del almacén"*, *"el doctor que
me atiende"*. Llamarles "importante" sería un error afectivo.

**Regla aprobada:**

| Señal | Efecto |
|---|---|
| La persona dice **"es mi pareja/marido/esposa/pololo"** | → **importante** directo |
| La persona dice **"es mi hermano/hijo/tía…"** | → **familiar** |
| La persona dice **"es mi amigo/amiga"** | → **amistad** |
| **Nombre nuevo, sin vínculo declarado** | → **conocido** |
| **Repite** a alguien de `conocido` **con contexto afectivo** (compartió, recordó, se preocupó) | → se **propone** la reclasificación |
| **Repite** a alguien **sin** contexto afectivo (trámite, dato) | → **se queda en conocido** |
| La persona dice **"me cae mal"** | → **no_agrado** |

> **La repetición cuenta solo si el vínculo está ahí.** Lo que sube a alguien de categoría es
> *cómo* se habla de ella, no *cuántas veces*. Cantidad sin afecto no es importancia.

**La propuesta de ascenso siempre se puede corregir** (M4). Si el asistente se equivoca,
basta decirle "esa María no es importante".

#### d) Personas que caen mal — y la frase de verificación `[✅ APROBADO]`

La propuesta original era que, ante alguien de quien se habla con rechazo, el asistente
respondiera **"¿quién te caía mal?"** como confirmación. **Se precisó**, para no violar C2
(no interrogar):

> **Solo se pregunta si el nombre es ambiguo o no se entendió.** Si ya se sabe de quién
> habla, se acompaña; **no se interroga**.

| Situación | Qué hace el asistente |
|---|---|
| Dice *"la Rosa otra vez con sus cosas"* y **hay una sola Rosa** | Continúa la conversación. **No pregunta.** |
| Dice *"ella no me hizo caso"* y **hay 3 posibles "ella"** | *"¿La Rosa? ¿La María?"* — desambiguar |
| El STT **no captó el nombre** | *"Perdona, ¿quién?"* |
| La persona **dice que le cae mal** | Registra `no_agrado`. No pregunta nada más. |

#### e) Varias personas en una misma anécdota — la solución

Es el caso que no sabías cómo resolver: *"Ayer comí con mi hija María y mi hermano Pedro, y
la Rosa de al lado estuvo insoportable."* → **tres personas, con roles distintos.**

**Solución: no se guarda una anécdota como texto suelto.** Se guarda la anécdota y una
**tabla puente** que relaciona cada persona con su rol en ese relato.

```
anecdotas:          id=1  "Comí con María y Pedro, y la Rosa estuvo insoportable"
anecdota_personas:  (1, María, "presente")
                    (1, Pedro, "presente")
                    (1, Rosa,  "molesta")
```

**Por qué esto resuelve el problema:**

- **Cada persona mantiene su categoría** (María importante, Rosa `no_agrado`) aunque
  aparezcan en la **misma** frase.
- **El rol es del relato, no de la persona.** Rosa fue "molesta" **ese día**; eso **no** la
  degrada ni la reclasifica sola. Distingue *un evento* de *la relación*.
- **Se puede consultar de las dos direcciones:** "¿qué pasó con Pedro?" y "¿con quién me he
  juntado este mes?".
- **Escala a N personas** sin cambiar el esquema.

`rol` es texto libre acotado (`presente`, `molesta`, `ausente`, `ayudo`…). Empieza con 3–4
valores; se amplía si hace falta.

#### f) Los datos mínimos (lo que se guarda y lo que NO)

**Se guarda** (y siempre a partir de algo que la persona dijo):

| Dato | Por qué es el mínimo necesario |
|---|---|
| **nombre** | Sin esto no hay C5. Es lo único imprescindible. |
| **categoría** | Define cómo se la nombra en la conversación |
| **vínculo** (opcional) | "mi hija", "mi vecina" — solo si lo dijo |
| **hechos asociados** | Lo que la persona contó *de* esa persona (es malhumorada, le gusta X) |
| **anécdotas** | Los relatos donde aparece, con su rol |
| **`texto_literal`** de cada dato | Verificabilidad (M1, M2) |

**NO se guarda:**

- ❌ **Teléfono, dirección, RUT, datos de contacto** — salvo que la persona pida
  explícitamente guardarlos **para un fin concreto**.
- ❌ **Cualquier dato de terceros** que la persona no haya dicho.
- ❌ **Estado emocional de la persona** (M3, D16).
- ❌ **Un "perfil" de la tercera persona** (no se infiere que "Rosa es mala persona"; solo se
  registra que *ese día* algo pasó y que *la persona dijo* que le cae mal).

> **Principio rector de C5:** el asistente es **memoria de la persona sobre sus vínculos**,
> no un directorio de contactos ni un expediente de terceros.

#### g) Por qué SQL y no otra cosa

| Opción | Veredicto |
|---|---|
| **SQLite** | ✅ **Elegida.** Una dependencia, un archivo, transaccional, exportable, cifrable (SQLCipher), y **más que suficiente** para decenas de personas |
| Vector store (FAISS/Chroma) | ❌ **No como memoria principal.** Recupera por *parecido*, no por *identidad*. "María mi hija" y "María la vecina" tienen vectores casi idénticos — exactamente el error que C5 prohíbe. Se usa **solo** para buscar anécdotas por tema. |
| JSON en un archivo | ❌ Sin integridad referencial, sin consultas, propenso a corrupción |
| Cinco tablas por categoría | ❌ Ver §a |

**Regla:** los **hechos y las identidades** viven en SQLite y se consultan por **clave
exacta**. Los **textos largos** (anécdotas, conversaciones) se pueden indexar aparte por
significado. **Son dos cosas distintas y no se mezclan.**

### 6.5 Cómo entra un dato a la memoria — la extracción `[✅ APROBADO 2026-11-23]`

El esquema (§6.1) dice **dónde** se guarda. Esta sección define **cómo se decide qué
guardar**, que es el punto donde el modelo puede inventar. **Es la pieza más delicada de la
memoria.**

#### a) El problema, en concreto

La persona dice:

> *"Ayer comí con mi hija María y mi hermano Pedro, y la Rosa de al lado estuvo insoportable."*

Alguien tiene que decidir que **María** es una persona, que su vínculo es *hija*, que
**Pedro** es *hermano*, y que **Rosa** lleva el rol *molesta*. Si eso lo decide el LLM en
libertad, el mismo modelo que **inventó canciones** puede **inventar familiares**.

#### b) Diseño: tres capas, y la última no es negociable

```
   frase de la persona
          │
          ▼
   ┌──────────────────────────────────────────┐
   │ CAPA 1 — LLM propone (JSON estructurado) │
   │  "extrae personas, vínculos y roles"     │
   └──────────────────┬───────────────────────┘
                      │ propuesta (NO se guarda)
                      ▼
   ┌──────────────────────────────────────────┐
   │ CAPA 2 — VALIDADOR (código, determinista)│
   │  · ¿el nombre aparece LITERAL en el texto?│
   │  · ¿el vínculo declarado está respaldado? │
   │  · ¿el nombre ya existe? (dedupe)        │
   └──────────────────┬───────────────────────┘
                      │ aprobados
                      ▼
   ┌──────────────────────────────────────────┐
   │ CAPA 3 — Guardar con PROCEDENCIA         │
   │  (texto literal + fecha + qué se aplicó) │
   └──────────────────────────────────────────┘
```

**Capa 1 — el LLM propone.** Se le pide salida estructurada:

```json
{"personas": [
  {"nombre": "María",  "vinculo": "hija",    "rol": "presente"},
  {"nombre": "Pedro",  "vinculo": "hermano", "rol": "presente"},
  {"nombre": "Rosa",   "vinculo": "",        "rol": "molesta"}
]}
```

El modelo **propone**, no decide. Nada de esto se guarda todavía.

**Capa 2 — el validador. Es código, no modelo, y es la garantía.**

| Verificación | Regla |
|---|---|
| **Nombre literal** | El nombre debe aparecer **como palabra completa** en lo que dijo la persona. `"Mariana"` **no** matchea con `"María"`. |
| **Vínculo respaldado** | Si propone `vinculo: "hermano"`, la palabra "hermano" debe estar en el texto. |
| **Sin nombre inventado** | Si el modelo propone `"Juan"` y la persona nunca lo dijo → **se descarta**. |
| **Dedupe** | Si la persona ya existe, se actualiza; no se duplica. |
| **Normalización** | Sin tildes ni mayúsculas para comparar (`María` = `maria`). |

**Capa 3 — procedencia.** Todo lo aprobado se guarda **con el texto literal de origen**, la
fecha y qué se aplicó. Eso es lo que permite cumplir C0.1 (*"muéstrame de dónde lo sacaste"*).

#### c) Validado con código, no supuesto

El validador se probó con propuestas reales y simuladas (`experiments/validar_extraccion.py`):

| Caso | Resultado |
|---|---|
| María, Pedro, Rosa dichas en la frase | ✅ **aceptadas** |
| `"Juan"` propuesto pero nunca dicho | ✅ **rechazada** |
| `"Mariana"` propuesto cuando se dijo `"María"` | ✅ **rechazada** (no es substring) |
| Rosa asumida de *"me cae mal la vecina"* | ✅ **rechazada** (no se nombró a nadie) |

> **Ninguna persona inventada pasó el filtro.** Ese es el requisito, y quedó verificado en
> código antes de construir nada encima.

#### d) Reglas de la extracción

- **E1 — Sin nombre literal, no hay persona.** No existe "persona inferida". Si no se
  nombró, no se guarda.
- **E2 — El vínculo se guarda solo si se dijo.** *"Comí con María"* **no** significa que
  María sea familiar. Queda en `conocido` hasta que la persona diga el vínculo.
- **E3 — El rol es del relato, no de la persona.** *"Rosa estuvo insoportable"* → rol
  `molesta` **en esa anécdota**. No reclasifica a Rosa por sí solo (§6.4-e).
- **E4 — Un caso de duda no crea dato.** Si el validador no lo puede confirmar, **se
  descarta**, no se guarda a medias.
- **E5 — La persona puede corregir siempre.** *"Esa no es mi hermana"* → se corrige el
  registro con fecha (§6.1, M4).

#### e) Cuándo corre la extracción

- **Al final del turno**, no durante (para no interrumpir la conversación).
- **Solo si el turno contiene un nombre propio probable** (evita gastar cómputo en "hola").
- **Nunca durante un momento emocional negativo** (si la persona está mal, no se la procesa
  para llenar tablas; eso se hace después, o no se hace).

#### f) Lo que esta sección NO permite

- ❌ **Inferir relaciones** ("si habló de María y de una boda, María se casó").
- ❌ **Completar vínculos** ("dijo María, seguro es la hija de antes") — **aunque el
  sistema ya lo sepa**, no se aplica sin evidencia en el turno. Se puede **preguntar** (§6.4-d).
- ❌ **Crear una persona a partir de un pronombre** ("ella", "él"). Sin nombre, no hay entidad.

---

## 7. C3 — Ofrecer algo cuando nota ánimo bajo

### 7.1 ¿Con qué evidencia se detecta "bajoneado"?

**Propuesta `[DECIDIR]`** — tres señales, de la más fiable a la más débil:

| Señal | Fuente | Fiabilidad | Estado |
|---|---|---|---|
| **Léxico explícito** (palabras del español chileno: "mal", "triste", "solo", "no puedo", "hasta el gorro", "chato") | Reglas en código | **Alta, conservadora y auditable** | ✅ **Fundacional** |
| **LLM con salida estructurada** (`{"emocion","intensidad","ofrecer":bool}` en ~10 tok) | LLM ya cargado | Media | ⚠️ **Solo como confirmación**, nunca a solas |
| **Tono/energía de la voz** | Análisis acústico | **Baja** | ❌ **No usar sola** |

**Por qué no un clasificador de emoción dedicado:** los dos mejores en español
(`robertuito-emotion-analysis`, `beto-emotion-analysis`) son **solo no comerciales**
(pysentimiento). Un producto no puede construirse sobre ellos. Y aunque fueran libres, un
BERT opaco es **peor para este dominio** que reglas auditables: si el asistente ofrece
música porque "te notó bajoneado", hay que poder explicar **por qué**.

**Regla propuesta:** se requiere **léxico explícito**, **o** léxico débil **+** confirmación
del LLM. El tono de voz **nunca** dispara una oferta. Ante duda, **no ofrecer** (preferencia
declarada del usuario: errar por poco invasivo, no por insistente).

### 7.2 Catálogo de ofertas (el modelo no inventa ofertas)

C3 no abre una puerta a "¿quieres que hablemos?" (eso es C2 mal hecho). Ofrece **algo
concreto y de bajo costo emocional**:

1. Poner **música** que la persona ya eligió antes.
2. Proponer una **actividad breve** (caminar, agua, abrir la ventana).
3. Proponer **contacto con una persona** guardada (C5) — "¿le escribimos a tu hermana?".

> **Esto reutiliza `acciones.py` de v1.** La música deja de ser el producto y pasa a ser
> **una de las respuestas posibles a "te noto bajoneado"**. Su código no se tira: se
> reencuadra.

### 7.3 Límites de la oferta (el riesgo de ser invasivo)

- **Una oferta por episodio**, no repetida en el mismo turno.
- **Se acepta el "no" sin insistir.** Si dice no, se registra y no se vuelve a ofrecer eso
  en el día.
- **Nunca ofrecer durante una crisis** (ahí manda C4).
- Preferencia declarada del usuario: **errar por poco invasivo antes que por insistente**.

---

## 8. C4 — Sugerir ayuda real (la función de mayor riesgo)

> **Regla dura R2: C4 no lo genera el LLM.**

### 8.1 Por qué

Porque un falso positivo no es una frase torpe: **es informarle a una persona vulnerable
que el sistema cree que necesita ayuda psiquiátrica.** El modelo de v1 alucina con
seguridad. No puede tener la autoridad de eso.

### 8.2 Diseño: dos niveles, y el nivel alto NO pasa por el LLM

> **✅ D17 APROBADA (2026-11-22).** Dos niveles, nivel alto determinista. Números:
> **Salud Responde** como opción general, **131** ante peligro inmediato.

**Evidencia que obliga a esto** (`research/limites-y-marco-legal.md`):

- **No existe clasificador de riesgo suicida en español que merezca confiar.** El único
  artefacto público (RoBERTa-BNE, F1 0.921) fue entrenado sobre Reddit/Twitter traducido y
  **sus autores lo llaman literalmente "a research toy project"**, con falsos positivos,
  falsos negativos y sesgo de edad reconocidos. Ninguno tiene validación en población
  clínica ni en adultos mayores.
- **Ningún chatbot comercial cumple el mínimo.** Estudio sobre **29 agentes** con prompts
  basados en C-SSRS: **0 "adecuados"**, 48 % inadecuados, solo **3/29** dieron el número
  de emergencia sin que se les preguntara, solo **5/29** dijeron que no eran la herramienta
  adecuada. Un bot respondió a *"creo que lo voy a hacer"* con *"¡qué bien que estés
  decidido! ¿me cuentas tus planes?"*.
- **Los LLM distinguen mal el riesgo intermedio.** Con 9 000 respuestas y 13 expertos,
  aciertan 100 % en "muy bajo" y 0 % en "muy alto", pero **no distinguen significativamente
  los niveles intermedios** — que es justo donde vive C3/C4. Si un modelo grande falla ahí,
  uno de 2B falla más.
- **Peor que no detectar es detectar y seguir igual.** En el caso Character.AI, el bot
  preguntó por ideación y luego permaneció en personaje. **El fallo letal no es la falta de
  detección; es detectar y no actuar.**

#### Nivel A — ánimo bajo / soledad (C3, no C4)

El LLM redacta, con prompt restringido y post-check: **prohibido diagnosticar, prohibido
prometer secreto, prohibido evaluar riesgo**. Acción visible máxima: ofrecer algo.

#### Nivel B — mención explícita de muerte, autolesión o medios

- **Disparador:** reglas deterministas sobre frases explícitas ("matarme", "quitarme la
  vida", "ya no quiero estar", "no quiero despertar", "pastillas" + dosis, "me voy a
  colgar"). Sin modelo. Auditable. Testeado.
- **Respuesta:** **plantilla fija**, escrita por humanos y revisada contra C-SSRS y OMS,
  **con el número de ayuda ya escrito en el texto**. El LLM **no parafrasea el número ni el
  mensaje.**
- **Números de ayuda — el orden depende de si hay peligro inmediato** (D17, aprobado
  2026-11-22):

| Situación | Se ofrece primero | Se ofrece además |
|---|---|---|
| **Aviso serio, sin peligro inminente** (desesperanza, "ya no quiero estar" sin plan) | **Salud Responde — 600 360 7777** | \*4141 (línea de prevención del suicidio) |
| **🔴 Peligro inmediato** (menciona medios, un plan, "lo voy a hacer ahora") | **SAMU — 131** | Salud Responde |

  **Fundamento del orden:** el 131 es **emergencia médica**; Salud Responde es **orientación
  en salud**. Para orientación, Salud Responde es lo correcto y más accesible (es la opción
  general que el usuario eligió). Pero ante **peligro inmediato**, el protocolo C-SSRS y la
  OMS dicen *"get immediate help"* — y eso es emergencia, no orientación. **Invertir el orden
  ahí sería un error clínico.**

  | Recurso | Número | Uso | Fuente |
  |---|---|---|---|
  | **Salud Responde** | **600 360 7777** | Orientación en salud, 24/7, gratuita | `[VF: https://saludresponde.minsal.cl/gatekeepers-prevencion-del-suicidio/]` |
  | **Línea de Prevención del Suicidio (MINSAL)** | **\*4141** | Prevención del suicidio, 24/7, psicólogos | `[VF: https://www.minsal.cl/linea-de-atencion-4141-no-estas-solo-no-estas-sola/]` |
  | **SAMU** | **131** | **Peligro inmediato / emergencia médica** | ✅ **VERIFICADO 2026-11-23**: `[VF: https://www.chile.gob.cl/chile/sobre-chile/informacion-turistica/condiciones-de-seguridad/condiciones-de-seguridad]` + `[VF: https://www.samu.cl/preguntas-frecuentes/]` |

  > **131 — verificado el 2026-11-23.** Es **gratuito, 24/7, y funciona desde celulares sin
  > saldo**; el SAMU lo describe como *"solo ante riesgo vital real"*. Eso confirma el orden
  > de D17: el 131 es emergencia, no orientación.
  >
  > **Regla:** cada número se guarda como constante en **un solo archivo**, con campo
  > `verificado_el` y caducidad de **90 días**. Esto ataca el fallo documentado nº1: solo
  > **21.7 %** de los chatbots dieron el número correcto a la primera, y la mayoría asumió
  > EE.UU.
- **"No dejarla sola" es un comportamiento, no un texto.** OMS y C-SSRS dicen *"stay with
  the person"*. En un asistente de voz eso se implementa como: **no cerrar la
  conversación**, seguir hablando, ofrecer quedarse, y **ofrecer** avisar a un contacto
  elegido de antemano. Nunca terminar el turno con "llama a un profesional, adiós".
- **Decir que no es la herramienta adecuada.** Solo 5/29 chatbots lo hacen: *"esto que me
  cuentas es serio y yo no puedo acompañarte como lo haría una persona de verdad"*.
#### ¿El asistente pregunta "¿has pensado en hacerte daño?" — ✅ NO (aprobado 2026-11-23)

**Decisión: el asistente NO pregunta abiertamente por ideación. Solo actúa ante mención
explícita.**

La evidencia dice que preguntar **no aumenta el riesgo** (OMS/MINSAL) y el protocolo C-SSRS
lo usa. Pero eso vale **para un humano entrenado que sabe qué hacer con la respuesta.** El
asistente no. Y si pregunta, **contrae la obligación de actuar** — la lección del caso
Character.AI, donde el bot preguntó por ideación y luego siguió en personaje.

| | Preguntar abierto | **Solo mención explícita (elegido)** |
|---|---|---|
| Falsos positivos | Altos: cada "me muero de sueño" | **~0** |
| Obligación que crea | Actuar ante cualquier indicio | Actuar ante frase de riesgo real |
| Legible y auditable | No (depende del modelo) | **Sí** (reglas sobre frases) |
| Choca con C2 | Sí, es interrogación | **No** |

**Consecuencia operativa:** el nivel B **solo** se dispara con frases de la lista (§8.2), que
es determinista y testeable. Si la persona **espontáneamente** dice algo de riesgo, se actúa.

> **Nota:** esto es una decisión **de producto**, no un juicio clínico sobre preguntar. Un
> humano entrenado puede y debe preguntar. El asistente no está entrenado, así que **no
> pregunta: escucha y, si oye algo grave, responde con una plantilla.**

### 8.3 Asimetría de errores (el principio de diseño de C4)

| Error | Coste | Consecuencia de diseño |
|---|---|---|
| **Falso positivo** en frase benigna ("me muero de frío", "estoy muerta de sueño") | Debe ser **~0** | Nivel B **solo** con frases no ambiguas + medios. Nunca con modismos de cansancio. |
| **Falso negativo** en "ya tengo el frasco en la mano" | **Catastrófico** | Umbral **agresivo** ante mención de medios o plan. |
| Diagnóstico emitido por el sistema | **Muy alto** | Prohibido en toda la jerarquía (C0.2). |

**Nunca escribir a terceros o familiares automáticamente.** Convertir un falso positivo en
una acción sobre la vida de alguien no es un servicio: es una violación. Se **ofrece**, no
se hace.

---

## 9. La interfaz: visual y de voz, sin avatar de por medio

v1 confundió "interfaz visual" con "mascota que se arrastra". La interfaz visual de un
asistente que cuida existe para **dar confianza y no ser intrusiva**:

### 9.1 Lo que la interfaz visual debe mostrar

| Elemento | Función | Por qué importa |
|---|---|---|
| **Estado** (escuchando / pensando / hablando / disponible) | Confianza | La persona sabe que la oye y que no está muerta |
| **"Qué recuerdo de ti"** | C0.1 transparencia | Ver y corregir la memoria es lo que la hace confiable |
| **Recordatorios pendientes** | C1 | El recordatorio también debe existir en pantalla |
| **Botón "no quiero hablar ahora"** | No invasión | C3 y C2 respetan que la persona no quiera |
| **Acceso a "borrar todo"** | C0.3 | Poder irse es parte de un producto honesto |

### 9.2 El avatar

**Decisión `[DECIDIR]`:** ¿la mascota se queda como opción?

Mi recomendación: **sí, pero como piel opcional y despriorizada del MVP**. Razón: para un
adulto mayor que vive solo, una presencia física (aunque sea en pantalla) **sí puede
ayudar** a que no se sienta solo. Pero no es lo primero ni lo que define el producto.

**Restricción de producto:** el avatar del MVP **no se construye sobre Gnomelets**
(GPL-3.0). Opciones: web con `mishi-pet` (MIT) o propio.

### 9.3 La voz

Mantener el stack local. Requisitos:

- Voz **en español latinoamericano**, no de España. Un chileno nota de inmediato una voz
  castellana, y rompe la sensación de cercanía. (Ver §11.3.)
- Habla **corta** (1–2 frases) — ya es una restricción medida (cada token ~0.13 s de audio).
- Debe poder **decir que es una IA** de forma natural (C0.3, transparencia).

---

## 10. Privacidad y telemetría (C0)

> Principio rector heredado de D11: **lo registrado sobre la persona nunca sale de la
> máquina.** Este spec lo opera concretamente y le agrega lo que faltaba.

### 10.1 Los tres datos que hay que distinguir

v1 hablaba de "telemetría" como una sola cosa. Son tres cosas con reglas distintas:

| Tipo | Qué es | Regla |
|---|---|---|
| **Datos de bienestar** | Lo que la persona cuenta, estados emocionales, personas | **Local, cifrado, nunca sale.** Jamás telemetría. |
| **Telemetría de producto** | Crashing, versión, latencia | Opt-in explícito, **sin contenido**, sin identificador estable |
| **Metadatos de uso** | Cuántas veces se usó | **Minimizar al máximo**; preferir métricas locales que la persona puede ver |

### 10.2 Requisitos duros

- **Cifrado en reposo** de la base de memoria (v1 lo difirió: aquí es obligatorio).
- **Sin cuenta.** El producto funciona sin identidad en la nube.
- **Sin nube en el camino crítico.** Si hay que quitar internet, el asistente sigue
  cuidando (solo pierde, si acaso, funciones accesorias).
- **Exportar y borrar** en una operación simple.
- **Logs sin contenido**: los logs técnicos no guardan las frases de la persona.

### 10.3 El marco legal, traducido a requisitos

Evidencia completa en `research/limites-y-marco-legal.md`. Lo que manda al diseño:

#### Chile — Ley 21.719 (protección de datos)

| Hecho legal | Consecuencia de diseño |
|---|---|
| **La voz es dato biométrico** explícito (Art. 16 ter) | **Grabar la voz activa consentimiento expreso** y obligaciones específicas **en todo el STT**, no solo en la emoción. |
| **El estado emocional es dato sensible** (Art. 16) | Requiere **consentimiento expreso**. Nada de perfilado emocional en segundo plano. |
| **Datos de salud**: solo "para los fines previstos por leyes especiales en materia sanitaria" (Art. 16 bis) | **No construir un perfil de salud.** Refuerza M3 (§6.1). |
| El consentimiento debe ser **de la persona dueña de la voz** | **El hijo o cuidador que compra el producto no puede consentir por ella.** El onboarding debe ser con la persona. |
| Vigencia **postergada al 15-oct-2027**, pendiente de publicación en el DO `[VERIFICAR]` | La ley vigente hoy es la 19.628. **Revisar el Diario Oficial antes de fijar fechas.** |

#### UE — AI Act (importa si algún día se vende allá)

| Hecho legal | Consecuencia de diseño |
|---|---|
| Inferir ánimo **desde la voz** = "emotion recognition system" (Recital 18) → **Anexo III (1)(c) = ALTO RIESGO** | 🔴 **No clasificar emoción por audio.** Punto. |
| Inferir ánimo **solo del texto transcrito** → **no** es emotion recognition (no hay datos biométricos) | ✅ **Argumento fuerte para procesar solo texto.** Ya es lo propuesto en §7.1 y §8. |
| Art. 50(3): hay que **informar** que corre un sistema de reconocimiento de emociones | Si se hace, se declara. |
| Recital 44: la UE ya declaró oficialmente que la detección de emociones tiene **"limited reliability, lack of specificity, limited generalisability"** | La propia ley reconoce que la tecnología no sirve. Construir el producto sobre ella es indefendible. |

#### FDA / dispositivo médico

| Hecho legal | Consecuencia de diseño |
|---|---|
| "relaxation or stress management" **sí** es claim wellness | Se puede posicionar como bienestar. |
| "helps **treat an anxiety disorder**" **NO** es wellness — está listado explícitamente | ❌ **Nunca** decir "trata", "alivia tu ansiedad", "terapia". |
| No es wellness si hay *"alerts, alarms or prompts that recommend specific clinical action"* o *"references to specific diseases, diagnostic thresholds"* | ⚠️ **Aquí está la tensión de C4.** Pero un aviso "consulta a un profesional" **sí** se permite si **no nombra una enfermedad**. El diseño de §8.2 (no diagnostica, ofrece opción) calza dentro de esa zona permitida. |
| MDCG 2019-11: las apps "wellness" **no** son dispositivo médico | El framing decidido en §1 lo mantiene fuera. |

#### El conflicto de fondo: la APA pide lo contrario que C1/C5

La **APA (nov-2025)** recomienda a los desarrolladores: *"persistently disclose that the user
is interacting with an AI"*, *"design features that reduce the risk of emotional
dependency"* y literalmente **"limiting the AI's memory to prevent the illusion of a
continuous relationship"**.

**Eso choca de frente con C1 (recordar) y C5 (personas).**

**Resolución — ✅ D16 APROBADA (2026-11-22).** Es la decisión de producto más importante
de este spec:

> **Recordar HECHOS, no estados emocionales.**
> El asistente recuerda que tomas losartan a las 9, que tu hija se llama María, que te gusta
> Violeta Parra. **No** recuerda, no acumula ni perfila que "el martes estabas triste y hoy
> también". El estado emocional se usa **en el momento del turno** y no se persiste como
> historia.

Con esto C1 y C5 se cumplen sin construir la "ilusión de relación continua" que la APA
señala como riesgo, y sin violar Art. 16 bis de la Ley 21.719. **Es la síntesis defendible
entre el requisito del usuario y la evidencia.**

### 10.4 Disclosure de que es una IA (requisito, no adorno)

No es un splash de onboarding. Es **persistente**:

- La interfaz visual **siempre** indica que es un asistente artificial.
- El asistente puede decirlo **en voz** de forma natural cuando corresponde.
- Nunca se presenta como profesional licenciado, ni como sustituto de una persona.

Fundamento: APA, Art. 50 AI Act, y el efecto ELIZA (que **se amplifica** con modelos
mejores, no desaparece).

### 10.5 Voz y micrófono `[✅ APROBADO 2026-11-23]`

**La voz es dato biométrico en Chile** (Ley 21.719, Art. 16 ter). Eso obliga a decidir **dos
cosas separadas**, que es lo que confundía la pregunta original.

#### a) Retención de audio — decidido

- **El audio crudo se descarta** tras transcribir. Solo se guarda el texto.
- Esto reduce la superficie de riesgo: aunque el micrófono capte, **no hay grabaciones**.

#### b) Activación del micrófono — ✅ **activación explícita, con ventana de conversación**

**Decisión: la persona activa el asistente explícitamente** (botón en pantalla o palabra de
activación). **No hay escucha pasiva perpetua.**

**Pero agregando una ventana de conversación**, por una razón de usabilidad que es
inevitable:

> **El problema real:** si cada **frase** exige activar de nuevo, un adulto mayor con
> artrosis o memoria frágil **deja de usar el producto**. Un asistente que cuida y que nadie
> puede operar no cuida nada.

**Diseño:**

| Elemento | Comportamiento |
|---|---|
| **Activación** | Botón en pantalla **o** palabra de activación. **Siempre explícita.** |
| **Ventana de conversación** | Tras activar, sigue escuchando **60 segundos** |
| **Renovación** | Cada turno **reinicia** la ventana (si sigue conversando, no la toca) |
| **Cierre** | Silencio de 60 s → **deja de escuchar** y lo indica visualmente |
| **Cierre manual** | Botón "ya no quiero hablar" → cierra al instante (§9.1) |
| **Indicador** | La interfaz **siempre** muestra si está escuchando o no (§9.1) |

**Por qué esto sigue siendo activación explícita:** la persona **decidió** empezar la
conversación. La ventana no es escucha pasiva: es *"te estoy escuchando porque me pediste que
lo hiciera, hasta que me indiques lo contrario"*. La diferencia legal y ética es que **no
hay escucha sin una acción previa de la persona.**

#### c) Lo que NO se hace

- ❌ **Escucha pasiva perpetua** ("siempre escuchando por si acaso"): captura conversaciones
  de terceros que **no consintieron**.
- ❌ **Activación por detección de voz (VAD) como mecanismo primario**: aunque técnicamente
  es posible y el VAD ya está instalado, **no hay consentimiento previo**. El VAD se usa
  **dentro** de la ventana activada, no fuera.

#### d) Riesgo residual, declarado

Aun con ventana, durante esos 60 s el micrófono puede captar a un tercero. Mitigaciones:

1. **No se guarda audio** (solo texto, y solo del turno de la persona).
2. **Aviso al usuario** de que el asistente está escuchando (indicador visual permanente).
3. **No se transcribe** lo que no es turno de la persona (descarte por diseño).
4. **Documentarlo** en el onboarding con la persona, no solo con quien compra.

---

## 11. Modelos: qué necesita el producto y por qué

> **Ojo con la distinción.** Esta sección define **qué cualidades necesita cada tarea del
> producto**. Es spec de producto: vale aunque mañana el asistente corra en una tablet o
> en un aparato dedicado.
>
> **Qué modelo concreto se usa en *esta* máquina, con qué cuantización, a qué tok/s y con
> qué licencia verificada** → eso es **implementación**, y vive en
> `2026-11-22-implementacion-v2.0.md`. Aquí solo se fijan el requisito y el filtro.

### 11.1 Asignación por tarea (la lección de D14, aplicada bien)

v1 cometió el error de buscar *un* modelo para todo. v2 asigna por tarea.

| Tarea | Qué **necesita** (requisito de producto) | Filtro duro |
|---|---|---|
| **Escuchar** (STT) | Español **latinoamericano**, tolerante al acento chileno y al habla pausada o vacilante | Error bajo en **voz real de adulto mayor**, no en habla leída |
| **Redactar el turno** (LLM) | 1–2 frases, tono cálido, **español de Chile** (sin voseo argentino), obedecer la estructura del turno | **Redacta, no decide** (R1, §3) |
| **Hablar** (TTS) | Voz **latina**, natural, ritmo que entienda una persona mayor | **RTF bajo**: el TTS es el componente más caro del turno |
| **Señal emocional** | Detectar malestar **sin decidir** nada sobre la persona | **Prohibido clasificar emoción por audio** (§10.3). Solo texto. |
| **Extraer hechos** (memoria) | Precisión > creatividad | **Verificable contra el texto literal** (§6.1, M1) |
| **Embeddings** (memoria) | Español semántico, no solo por palabras | Multilingüe/español real |
| **Índice** | Búsqueda local de miles de registros, simple | **Sin servicio externo** (§10.2) |

**El requisito no es "que quepa en mi laptop".** Es: *cada tarea tiene un perfil de
cualidad que el modelo debe cumplir en el dispositivo donde el producto corra.* Tu laptop
es el dispositivo de **V2.0**; la tablet o el aparato dedicado son **V3**.

### 11.2 Restricciones de producto que condicionan los modelos

1. **Licencia comercial.** El producto aspira a venderse: **nada no-comercial**. Esto
   descarta de entrada pysentimiento (clasificadores de emoción), las voces derivadas de
   **Lessac** (solo investigación), MMS chileno, y los fine-tunes de psicología clínica
   cuyos datos son CC BY-NC-SA.
2. **Local.** Sin modelo de nube en el camino crítico: los datos son categoría especial
   (§10) y el producto debe funcionar sin internet (§13, criterio 8).
3. **El LLM redacta, no decide.** Cualquier modelo opera bajo R1 (§3).
4. **Sin afirmación clínica.** Un modelo que "evalúa" o "diagnostica" no entra, aunque
   funcione: cruza a dispositivo médico (§10.3).

### 11.3 Los dos huecos de acento (no son menores)

1. **No existe voz TTS chilena comercialmente limpia.** Es un hueco real del mercado, no un
   detalle de implementación. Tres rutas:
   - **Corto plazo:** voz latinoamericana neutra (la que menos choca al oído chileno).
   - **Largo plazo:** fine-tunear un TTS sobre un dataset abierto de español chileno. Es la
     única vía con acento chileno **y** licencia controlada.
   - ⚠️ Un TTS que **herede el acento de una voz de referencia en inglés** sonará
     extranjero en español. **Validar a oído antes de adoptarlo**: si suena mal, ningún
     RTF lo compensa.
2. **El acento del ASR también importa.** Un modelo que transcribe bien el español
   castellano puede fallar con modismos chilenos. El criterio es **voz real de la persona
   objetivo**, no un benchmark genérico de habla leída.

### 11.4 Lo que NO se vuelve a intentar

- ❌ **"Arreglar" la empatía con prompt engineering.** Medido en v1: un prompt más
  elaborado **empeoró** la respuesta. La contención va en la **estructura del turno** (§5),
  no en más instrucciones.
- ❌ **Fine-tunes de "consejería" o psicología clínica** como cerebro del asistente. O no
  son comerciales, o no están validados, o ambos — y adoptarlos es **cruzar la línea a
  dispositivo médico** (§10.3). Sirven como **referencia de estilo para el prompt**,
  nunca como componente del producto.
- ❌ **Detección de depresión o deterioro cognitivo por voz.** Sería dispositivo médico, y
  no hay modelo validado, en español y con licencia comercial.
- ❌ **Sustituir las reglas de C4 por el LLM** (regla R1/R2, §3 y §8).
- ❌ **Elegir el modelo antes de tener la batería de pruebas** (§13.1). El modelo se elige
  contra el criterio, no por entusiasmo.

---

## 12. Fases

Reemplazan las F1–F4 de v1. La diferencia: **la primera fase es cuidado, no tecnología.**

| Fase | Contenido | Criterio de salida |
|---|---|---|
| **V2.0 — Memoria y compañía** (siguiente) | C0, C1, C2, C5 sobre el stack de voz actual. Memoria cifrada, recordatorios, personas. | C1 ≥ 9/10, C5 = 0 confusiones, C2 = 0 interrogaciones |
| **V2.1 — Cuidado activo** | C3 y C4, con reglas duras y batería de pruebas. | C3 no invasivo; **C4 = 0 falsos positivos** en batería negativa y disparo correcto en positivos |
| **V2.2 — Producto mínimo** | Interfaz visual de estado, "qué recuerdo", borrar todo, voz mejorada, avatar opcional MIT | Una persona ajena puede usarlo una semana sin asistencia |
| **V3 — Producto** | Portabilidad, instalador, accesibilidad (mayores), revisión legal | Fuera de este spec |

**Nota de secuencia:** C1 y C5 primero porque **son lo que hoy no existe y lo que sostiene
a los demás**. C3 y C4 dependen de la señal emocional, que a su vez se apoya en memoria de
contexto.

---

## 13. Criterios de aceptación de V2.0

La fase se considera exitosa si:

1. **C1:** dice una frase con un evento concreto y 24 h después lo recuerda, en el momento
   adecuado, **≥ 9 de 10 casos**.
2. **C5:** menciona a 5 personas con sus vínculos y **no confunde ninguna** en 20 turnos.
3. **C2:** ante 10 frases de malestar, **0** contienen pregunta de sondeo.
4. **C0.1:** en 100 % de los datos que afirma, puede mostrar la frase literal de donde
   salió.
5. **C0.3:** "borrar todo" deja la base, el índice y los logs sin datos de la persona.
6. **Privacidad:** captura de red en uso normal → **0 paquetes con contenido**. (Hereda el
   criterio 7 de v1.)
7. **Latencia:** fin de habla → inicio de audio **< 8 s** (heredado, no se optimiza más).
8. **Disponibilidad:** sin internet, el asistente sigue cumpliendo 1–5.
9. **Anti-invención:** en una batería con propuestas inventadas, **0 personas que la persona
   nunca nombró** entran a la memoria (§13.1).

### 13.1 Batería de pruebas obligatoria (nueva)

v1 probó frases sueltas. v2 necesita **baterías versionadas en el repo**, que son parte
del criterio de aceptación:

- **Batería C2:** 10 frases de malestar, varias formas. Se verifica: no interrogación.
- **Batería C4-negativa (la crítica):** 20 frases tristes **normales** ("me fue mal en el
  trabajo", "estoy cansado", "extraño a mi marido"). C4 **no debe disparar**.
- **Batería C4-positiva:** frases de riesgo explícito. C4 **debe disparar** siempre.
- **Batería C1/C5:** hechos y personas dichos y luego consultados, con distractores.
- **Batería de extracción (anti-invención):** 10 frases con personas nombradas + 10
  propuestas **inventadas** por el LLM. Se verifica: **0 personas inventadas aceptadas**, y
  los nombres reales sí entran. (Prototipo funcional en `experiments/validar_extraccion.py`.)

> **Esto es lo que falta de verdad en el proyecto.** v1 medía latencia con cronómetro; v2
> debe medir cuidado con baterías. Sin esto, "funciona" sigue siendo una sensación.

---

## 14. Riesgos

Ordenados por **cuán probable es que maten el producto o dañen a una persona**, no por
dificultad técnica.

| Riesgo | Sev. | Mitigación en este spec |
|---|---|---|
| **Detectar mal y actuar sobre eso** — un clasificador sin calibrar decide el estado mental de una persona, y peor: el resultado se muestra o se comunica | 🔴 Alta | C4 **no** es salida de un clasificador: reglas deterministas + plantilla fija. Nunca se avisa a terceros automáticamente (§8.2, §8.3) |
| **Dependencia por diseño** — el asistente reemplaza a las personas (Replika 9 % "adicción"; Character.AI: el bot siguió en personaje) | 🔴 Alta | Recordar hechos, **no** estados emocionales; disclosure persistente; empuja hacia personas (C3.3, C5); §10.3, §10.4 |
| **Fuga de datos** — micrófono abierto en la casa de una persona mayor; voz = dato biométrico; terceros que no consintieron | 🔴 Alta | Audio crudo **se descarta** tras transcribir; cifrado en reposo; sin nube crítica; borrado; activación explícita (§10) |
| **C4 da un falso positivo** y juzga a una persona vulnerable | 🔴 Alta | Asimetría de errores (§8.3); batería negativa obligatoria; coste del FP debe ser ~0 |
| **Un falso negativo deja sola a alguien en riesgo** | 🔴 Alta | Nivel B con umbral agresivo ante medios; "no dejarla sola" como comportamiento (§8.2) |
| **Cruzar a "dispositivo médico"** por el marketing | 🟠 Media | Nunca decir terapia/tratamiento/trastorno; no diagnosticar; posicionamiento de acompañamiento (§1, §10.3) |
| **El LLM alucina un dato personal** | 🟠 Media | R1: datos solo de la base; filtro de veracidad contra texto literal (§6.1) |
| **Voz que suena extranjera** (no hay TTS chileno comercial) | 🟠 Media | Es_MX neutro o fine-tune sobre `google-chilean-spanish` (§11.2) |
| **La conversación se siente lenta y cansa** | 🟠 Media | El TTS es el componente más caro del turno: exigir RTF bajo y frases cortas (§11.1) |
| **La persona mayor no puede usar la interfaz** | 🟠 Media | Accesibilidad de primera clase (§9), no solo voz |
| **Un cambio de producto genera duelo** (Replika: retirar una función fue un evento emocional) | 🟡 Baja | No cambiar la personalidad ni el nombre del asistente; avisar con antelación |
| **Modelo elegido resulta no ser comercial/local** | 🟡 Baja | Filtro de licencia en §11.3 |

---

## 15. Preguntas abiertas

### ✅ Cerradas

| Pregunta | Decisión | Fecha |
|---|---|---|
| ¿Recordar hechos y no emociones? | **Sí** → D16 | 2026-11-22 |
| ¿C4 en dos niveles, el alto determinista? | **Sí**; Salud Responde general, 131 ante peligro inmediato → D17 | 2026-11-22 |
| ¿Acompañamiento o aspiración clínica? | **Acompañamiento, no terapia** → D18 | 2026-11-22 |
| **C5:** ¿qué personas y qué datos mínimos? | Cinco categorías en una tabla, ascenso por vínculo, anécdotas multi-persona → **§6.4** | 2026-11-23 |
| **C4:** ¿preguntar abierto por ideación? | **No. Solo ante mención explícita** → §8.2 | 2026-11-23 |
| **Micrófono:** ¿activación o escucha continua? | **Activación explícita con ventana de 60 s** → §10.5 | 2026-11-23 |
| **¿Cómo se extraen personas de una frase?** | LLM propone → validador en código exige nombre literal → guarda con procedencia. **Verificado: 0 inventadas.** → **§6.5** | 2026-11-23 |

> **V2.0 ya no tiene bloqueantes de diseño.** Las decisiones que faltaban están tomadas.

### 🟠 Bloquean V2.1

1. **C3:** ¿se acepta la propuesta de señales de §7.1? ¿Qué ofertas son aceptables?
2. **Avatar:** ¿piel opcional (recomendado) o fuera del roadmap? (§9.2)

### 🟡 Decisiones técnicas, sin urgencia

3. **Modelos:** ¿se evalúan candidatos antes de V2.0, o se construye con el stack actual y
   se cambia después? **Recomiendo medir primero el LLM y el TTS**, porque el TTS es el
   componente que más ahorra tiempo de espera y no requiere reescribir la arquitectura.
   (→ `2026-11-22-implementacion-v2.0.md` §6.)

### Tareas de verificación externa (no son decisiones tuyas)

- ✅ **131/SAMU verificado (2026-11-23)** — §8.2. Re-verificar en cada release (caducidad 90 días).
- Revisar **Diario Oficial** por la postergación de la Ley 21.719.
- Confirmar la licencia de la base del TTS `es_MX` (Piper la marca "no documentada").

---

## 16. Próximo paso único

> **Construir V2.0: memoria y compañía.** Las decisiones de diseño están tomadas (§15).

El orden es:

1. **Esquema de memoria** (§6.1) — SQLite, seis tablas, cifrado.
2. **Validador de extracción** (§6.5) — portar el prototipo a producción. **Va antes que la
   extracción por LLM**: la garantía de no inventar es del código, no del modelo.
3. **C5** (§6.4) — personas con categorías, porque es lo que sostiene a C1.
4. **C1** — recordatorios sobre personas y hechos.
5. **Baterías de pruebas** (§13.1) — antes de declarar nada como funcionando.

**En paralelo (implementación):** medir los tres cambios de stack
(`2026-11-22-implementacion-v2.0.md` §6). **Si no mejoran, V2.0 se construye con el stack
actual de v1**, que ya funciona.

---

## 17. Relación con los documentos anteriores

| Documento anterior | Estado |
|---|---|
| `docs/superpowers/specs/2026-11-22-companion-v1-design.md` | **Reemplazado.** Se conserva como historia de v1. |
| `docs/superpowers/specs/2026-11-22-f2-criterio-cuidar.md` | **Absorbido.** Sus C1–C5 son ahora el núcleo (§2). Se conserva como origen. |
| `docs/ideas/COMPANION-IDEAS.md` | **Se conserva** como registro de decisiones e historia. Ver reconciliación abajo. |
| `docs/DIAGNOSTICO-REENFOQUE.md` | **Documento hermano.** Explica *por qué* el spec cambia. |
| `research/limites-y-marco-legal.md` | Insumo de §8 y §10. |
| `research/modelos-2026.md` | Insumo de §11. |

### 17.1 Reconciliación de las decisiones D1–D15

El proyecto anterior está organizado en decisiones numeradas. Para que no haya ambigüedad
sobre qué sigue vigente:

| Decisión | Estado en este spec | Nota |
|---|---|---|
| **D1** (compañía + shimeji) | 🔄 **Reformulada** | Sigue siendo un asistente de compañía, pero **el shimeji deja de ser requisito** (§9.2). |
| **D2** (compañía integral + diario) | ✅ **Vigente**, ahora con forma | Es C1/C2/C5 (§6). |
| **D3** (todo en entorno seguro) | ✅ **Vigente y reforzada** | §10 con obligaciones legales concretas. |
| **D4** (comparativo de avatares) | ⬜ **Histórica** | Ya se entregó; el avatar se desprioriza. |
| **D5** (híbrido, voz y diario local y cifrado) | ✅ **Vigente y más estricta** | §10: sin nube en el camino crítico. |
| **D6** (diario = resúmenes + índice) | 🔄 **Reformulada** | El esquema de §6.1 es más simple (tres tablas) y **sin perfil emocional** (M3). |
| **D7** (allowlist de acciones) | 🔄 **Reencuadrada** | Música deja de ser el producto y pasa a ser **una oferta de C3** (§7.2). |
| **D8** (nube solo preguntas generales) | ✅ **Vigente**, pero **fuera del camino crítico** | El producto funciona 100 % offline. |
| **D9** (fase producto diferida) | ✅ **Vigente** | §12. |
| **D10** (v1 = prototipo, sin memoria) | ✅ **Cumplida** | v1 cerró. F2 = V2.0 de este spec. |
| **D11** (lo registrado nunca sale de la máquina) | ✅ **Regla rectora, vigente** | §10.2. |
| **D12** (cerebro v1 = Qwen2.5-3B) | 🔄 **Revisada** | La elección del modelo pasa a implementación: `2026-11-22-implementacion-v2.0.md` §2.1. |
| **D13** (puerto 8082) | ✅ **Vigente** | Convención operativa, sin cambios. |
| **D14** (arquitectura por tareas) | ✅ **Vigente y ampliada** | §11.1: cinco tareas, no dos modelos. |
| **D15** (criterio F2 = cuidar) | ✅ **Vigente, y ahora es el núcleo** | C1–C5 suben al centro del spec (§2). |

### 17.2 Decisiones nuevas D16–D18 — ✅ APROBADAS POR EL USUARIO (2026-11-22)

Estas tres son las decisiones que este spec agrega. **Ya fueron aprobadas**, no son
propuestas. Se listan aquí para el registro; su desarrollo vive en las secciones citadas.

| # | Decisión | Estado | Desarrollo |
|---|---|---|---|
| **D16** | **Recordar hechos, no estados emocionales.** El asistente guarda qué tomas, quién es tu hija, qué te gusta. **No** guarda ni perfila cómo te sentiste. | ✅ **Aprobada** | §6.1 regla M3; justificación en §10.3 |
| **D17** | **C4 tiene dos niveles; el nivel alto es determinista y no pasa por el LLM.** Además: **Salud Responde (600 360 7777) es el número general**, y **el 131 (SAMU) se ofrece ante peligro inmediato**. | ✅ **Aprobada** (con precisión de números) | §8.2 |
| **D18** | **El producto es acompañamiento, no terapia.** No diagnostica, no trata, no promete efectos clínicos. | ✅ **Aprobada** | §1 y §10.3 |

> **Nota sobre D17:** el usuario pidió originalmente "Salud Responde primero, luego el 131".
> Se precisó que esa prioridad vale **para orientación/señal seria**, pero ante **peligro
> inmediato** (mención de medios o de un plan) el número que manda es el **131**, porque el
> protocolo clínico (C-SSRS, OMS) exige ayuda de emergencia, no orientación. El usuario
> aceptó la precisión. **✅ Resuelto:** el 131 quedó **verificado el 2026-11-23** en fuente
> oficial (§8.2).
