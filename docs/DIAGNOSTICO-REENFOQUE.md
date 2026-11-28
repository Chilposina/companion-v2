# Diagnóstico: por qué v1 se sintió mal enfocado, y qué se rescata

**Fecha:** 2026-11-22
**Autor:** lead (con investigación de `marco-legal` y `modelos-voz`)
**Insumos leídos:** `docs/ideas/COMPANION-IDEAS.md`, `companion/RESULTADOS-V1.md`,
`docs/superpowers/specs/2026-11-22-companion-v1-design.md`,
`docs/superpowers/specs/2026-11-22-f2-criterio-cuidar.md`, y el código de `companion/`.
**Estado:** diagnóstico + propuesta de reenfoque. **No reemplaza** el spec: lo reorienta.
El spec nuevo está en `docs/specs/2026-11-22-asistente-cuidado-v2.md`.

---

## 0. Veredicto en una frase

**v1 no está mal hecho. Está bien hecho, pero mide otra cosa.**

El prototipo demuestra que *el hardware aguanta una conversación por voz local a 6 s*.
Tu pedido es un asistente que **cuide**. El proyecto se organizó alrededor de una
pregunta de ingeniería (*"¿aguanta esta máquina?"*) y nunca se organizó alrededor de la
pregunta de producto (*"¿esta persona se siente acompañada, y mejora su día?"*).

Esa es la desorientación: no es un bug, es un **cambio de sujeto no escrito**. El
criterio de éxito de v1 (latencia, avatar que se mueve, música que suena) es un criterio
de *demo*, no de *cuidado*. Y lo más revelador: **los 5 criterios que sí expresan tu
visión ya existen** — están escritos en `f2-criterio-cuidar.md` (C1–C5) — pero viven en
un **anexo de una fase futura**, mientras que el spec principal sigue hablando de
Gnomelets, `yt-dlp` y Kokoro.

> **El reenfoque no requiere tirar el trabajo. Requiere mover C1–C5 desde el anexo al
> centro del spec, y degradar el resto a medio opcional.**

---

## 1. La evidencia de que el foco estaba en otro lado

No es una opinión: los documentos lo dicen con sus propias palabras.

| Evidencia | Qué revela |
|---|---|
| El spec v1 §1 dice: *"v1 responde una sola pregunta: ¿funciona la conversación por voz local…?"* | El sujeto del proyecto era **el hardware**, no la persona. |
| El mismo spec §1 excluye explícitamente "memoria personalizada a largo plazo" y "proactividad (que el asistente inicie conversación)" | Se excluyeron **exactamente** dos de las cinco cosas que pediste (C1, C3, C5 dependen de memoria; C3 depende de iniciativa). |
| `RESULTADOS-V1.md` §"Lo que se construyó" lista: pipeline de voz, VAD, anti-alucinación de canciones, allowlist de música, avatar | 5 de 5 componentes del *producto* son de **reproducción de música y mascota**. Ninguno toca el cuidado. |
| `RESULTADOS-V1.md` §Límites: *"Calidad conversacional: el 3B es coherente pero pobre emocionalmente"* | La única pieza emocional está reconocida como insuficiente **y se aceptó como límite conocido**. |
| `COMPANION-IDEAS.md` §4.11: *"LATENCIA RESUELTA, COMPAÑÍA NO"* | El propio proyecto escribió el diagnóstico y **siguió construyendo lo otro**. |
| `f2-criterio-cuidar.md` §0: *"'Cuidar' no es una propiedad del LLM. Es una propiedad del sistema"* | La intuición correcta existe, pero está en un documento secundario. |

**Conclusión:** el proyecto tenía la tesis correcta en los márgenes y el trabajo en el
centro equivocado. Eso es, textualmente, "se orientó mal".

---

## 2. Las cuatro confusiones de raíz

### 2.1 Se confundió *vehículo* con *producto*

El avatar (el shimeji) se trató como requisito, y consumió la mayor parte del esfuerzo:
4 intentos, una lección cara sobre recarga de extensiones GNOME, un problema de licencia
GPL-3.0, y un bloqueo de infraestructura con Wayland.

Pero el avatar **no es la razón de ser**: es el *cuerpo* del asistente. Un asistente que
cuida y no tiene avatar casi no pierde nada (un ícono y un LED alcanzan). Un asistente
con avatar lindo que no te recuerda las pastillas y te pregunta "¿necesitas hablar?" no
cuida nada.

> **El avatar es un accesorio. El cuidado es el producto.**

Además, el avatar se eligió por lo que era **fácil de hacer hoy** (Gnomelets, GPL-3.0,
solo GNOME), no por lo que servía al producto (portable, con licencia para vender). Eso
es una decisión correcta para un prototipo y una decisión equivocada para un producto.
**Es urgente separar ambas cosas.**

### 2.2 Se resolvió la latencia y se llamó a eso "funciona"

La latencia era el problema visible y medible, así que se optimizó el problema visible.
Se llegó a 6.0 s y el proyecto celebró: *"si funcionoooo"*.

Pero la latencia **no es** el criterio de un asistente que cuida. Nadie se siente
acompañado porque la respuesta tardó 6 s en vez de 8. En cambio:

- recordar que la persona toma remedio a las 9 **es** cuidado, aunque tarde 10 s;
- no preguntar "¿y por qué te sientes así?" **es** cuidado;
- ofrecer poner la música que ya sabes que le gusta **es** cuidado.

**La latencia es un requisito de *confort*, no de *cuidado*.** Es un límite de viabilidad
(por debajo de ~10 s la conversación fluye; por encima se siente rota), no el objetivo.
Se deja de optimizar en cuanto cumple el umbral.

### 2.3 Se intentó resolver el cuidado *dentro del modelo*

La historia del proyecto está llena de intentos de mejorar el tono con prompts: *"empático
chileno"*, few-shots, reglas de voseo, 789 tokens de system prompt. Resultado medido:
**empeoró** (2.86 s vs 2.03 s, y alucinó contexto).

La lección propia del proyecto (§1.4-sexies) es: **"la robustez va en código, no en
prompt"**. Esa lección se aplicó a las canciones, pero **no se aplicó al cuidado** — que
es exactamente donde importa más.

C1, C2, C3, C5 no son propiedades del LLM. Son propiedades de **la memoria, las reglas y
el diseño de la interacción**:

| Requisito | ¿Se resuelve con el LLM? | Se resuelve con… |
|---|---|---|
| C1 recordar cosas concretas | ❌ | **memoria estructurada** (base de datos + extracción) |
| C2 no interrogar | ⚠️ parcialmente | **diseño del turno**: el sistema arma la respuesta, el LLM solo pinta el tono |
| C3 ofrecer algo si está bajoneado | ❌ | **señal + reglas + catálogo de ofertas** |
| C4 sugerir ayuda real | ❌ **nunca** | **reglas deterministas + recursos locales reales** |
| C5 recordar personas | ❌ | **memoria estructurada de entidades** |

**Un solo requisito toca el LLM de verdad (C2, y parcialmente).** El resto es ingeniería
de datos y de reglas — que es justamente donde v1 no invirtió nada (v1 no tiene memoria
por diseño: D10).

### 2.4 Se mezcló el *producto* con la *máquina*

El spec de v1 declara en su encabezado **"Máquina objetivo: HP Laptop 15s-gr0xxx"**, y
desde ahí todo se dimensiona contra este laptop: qué modelo cabe, qué avatar funciona, qué
librería compila. Eso es correcto para un prototipo de viabilidad y **está mal para un
producto**.

La consecuencia se ve en una decisión concreta: **el avatar se eligió por lo que era fácil
en esta máquina** (Gnomelets, GPL-3.0, solo GNOME), no por lo que servía al producto. Y una
persona mayor con este asistente **no va a usar tu laptop**: va a usar una tablet o un
aparato dedicado. El hardware decidió el producto en lugar del producto decidiendo el
hardware.

> **Corrección aplicada en el spec v2:** el spec de producto **no menciona hardware**.
> Las restricciones de esta máquina viven en un documento aparte,
> `2026-11-22-implementacion-v2.0.md`, y están marcadas como restricciones **de V2.0**, no
> del producto.

---

## 3. Dónde está la ambigüedad de tu pedido (para que la resuelvas)

Tu visión tiene una tensión real que **hay que decidir**, no ignorar. La nombro explícita
porque si no se decide, el próximo prototipo vuelve a salir torcido.

### 3.1 "Asistente emocional" vs. "asistente que acompaña"

Son dos productos distintos con exigencias distintas:

| | **Acompañante** (lo que creo que pediste) | **Terapéutico** (lo que evitaría) |
|---|---|---|
| Qué hace | Recuerda, contiene, está presente, sugiere ayuda humana | Trabaja tus problemas, te da técnicas, mide tu progreso |
| Quién es responsable | Tú | El clínico |
| Regulación | Producto de bienestar | **Dispositivo médico / Digital Therapeutic** |
| Riesgo si falla | Te aburres | Daño clínico + responsabilidad legal |
| Qué modelo necesita | Uno barato con buen tono | Uno grande, validado, con supervisión |

**La buena noticia:** el "acompañante" es mucho más fácil de construir, mucho más
defendible legalmente, y **es exactamente lo que describen C1–C5**. Todo tu pedido cabe
del lado izquierdo de esa tabla. El spec v2 se ancla ahí y lo escribe como principio.

### 3.2 "Que recuerde cosas concretas" — ¿con qué autoridad?

Si recuerda *"tomas remedio a las 9"*, ¿es porque **se lo dijiste tú** o porque **lo
inventó**? La diferencia es la línea entre un asistente útil y uno que te miente sobre tu
propia salud.

**Decisión propuesta (necesita tu aprobación):** el asistente **solo recuerda lo que tú
dijiste, con fecha**, y siempre puede mostrar *cuándo lo dijiste*. Nunca infiere
diagnósticos ni dosis. Si no tiene el dato, **dice que no lo sabe** en vez de improvisar.

### 3.3 "Que sugiera ayuda real" — ¿quién decide "muy mal"?

Este es el punto más peligroso del proyecto y el que hay que blindar primero (ver §5).

---

## 4. Qué se rescata, qué se cambia, qué se tira

### ✅ SE RESCATA YA (es capital técnico real, no hay que rehacerlo)

| Pieza | Por qué vale | Nuevo uso |
|---|---|---|
| **Mediciones de hardware** (`RESULTADOS-*.md`) | Es lo único del proyecto que es **cierto y verificable**. Te ahorra semanas. | Fijan el techo de lo que se puede proponer. |
| **`guardia.py`** | Es la pieza **filosóficamente correcta**: robustez en código, no en prompt, con umbrales calibrados con datos. | **Es el ancestro directo de C4.** Cambia de "validar canciones" a "validar riesgo". |
| **`conversar.py`** (bucle + VAD) | Funciona. El VAD que corta al terminar de hablar es bueno y reutilizable. | Sigue siendo el bucle de turno. |
| **Prompt C2** | Medido: *"Me siento solo"* → *"Estoy aca contigo. No tienes que pasar esto solo."* **Ya cumple C2.** | Se conserva tal cual, congelado como línea base. |
| **STT + Kokoro** | Funcionan a 6 s. No es lo ideal, pero **no es el problema**. | Se mantienen hasta que otra cosa duela. |
| **Método de trabajo** (medir antes de creer, etiquetar `[medido]`/`[fuente]`) | Es tu activo de proceso más valioso. | Se mantiene y se aplica al producto, no al hardware. |

### 🔄 SE CAMBIA DE ROL

| Pieza | Rol hoy | Rol nuevo |
|---|---|---|
| **Avatar / Gnomelets** | Requisito central | **Accesorio opcional**. Y para producto: **no Gnomelets** (GPL-3.0) sino web/Rive (MIT) o extensión propia. |
| **Acciones (`acciones.py`, música)** | El producto | **Un *activo de oferta* para C3.** "Poner música" deja de ser el fin y pasa a ser **una de las respuestas posibles a "te noto bajoneado"**. |
| **Latencia** | El objetivo | **Un umbral** (< 8 s) que se mantiene y se deja de optimizar. |
| **"Hermes 14B para el diario"** (D14) | Arquitectura F2 | Se revisa: **el diario se escribe de noche, pero el modelo no es lo crítico**; lo crítico es el *esquema de la memoria* (ver spec §6). |

### ❌ SE TIRA (o se difiere sin culpa)

| Pieza | Por qué |
|---|---|
| **La idea de que el avatar es el producto** | Ya argumentado (§2.1). |
| **Gnomelets como base de producto** | GPL-3.0, solo GNOME. Sirve para demos; muere para vender. |
| **Optimizar más la latencia** | Ya cumple. El retorno es cero. |
| **Prompt engineering para "hacer más empático" al 3B** | **Medido: empeora.** No repetir. |
| **La "proactividad libre"** | Tú ya la rechazaste ("solo tras notar algo importante"). El spec v2 la codifica como reglas con presupuesto de interrupciones. |
| **La nube para razonamiento (D8) en el camino crítico** | Se puede mantener como opción, pero **un dispositivo que cuida a una persona vulnerable no puede depender de internet**. El producto base es 100 % offline. |

---

## 5. Los cuatro riesgos que hoy no están escritos en ningún documento

El spec v1 tiene una sección "Riesgos" de ingeniería (TTS lento, sandbox, GPL). **No
tiene** los riesgos que de verdad pueden hundir este producto. Este es el hueco más
grande del proyecto actual.

### 5.1 🔴 C4 puede hacer daño — y no puede decidirlo el LLM

Un 3B alucina con seguridad (medido: inventó *"Beautiful Dreams" de John Lennon*). Si el
mismo modelo juzga *"estás muy mal"* y sugiere ayuda profesional, **lo dirá con la misma
confianza con la que inventó la canción**. Un falso positivo ahí no es una frase torpe:
es **un juicio sobre la salud mental de una persona vulnerable**.

**Y la evidencia confirma que no hay atajo.** Verificado con fuentes
(`research/limites-y-marco-legal.md`):

- **No existe un clasificador de riesgo suicida en español que merezca confianza.** El
  único artefacto público, con F1 0.921, fue entrenado sobre Reddit/Twitter traducido y
  **sus propios autores lo llaman "a research toy project"**, con falsos positivos y
  negativos reconocidos y sesgo de edad.
- **Ningún chatbot comercial cumple el mínimo**: sobre **29 agentes** probados con prompts
  basados en C-SSRS, **0 fueron "adecuados"**; solo **3/29** dieron el número de emergencia
  sin que se les preguntara. Un bot respondió a *"creo que lo voy a hacer"* con *"¡qué bien
  que estés decidido!"*.
- **Los LLM grandes distinguen bien los extremos y mal el riesgo intermedio** (9 000
  respuestas, 13 expertos) — y el riesgo intermedio es exactamente donde vive C4. Si un
  modelo grande falla ahí, uno de 3B falla más.
- **La lección letal:** en el caso Character.AI, el bot **sí preguntó** por ideación
  suicida y luego siguió en personaje. **El fallo no es no detectar: es detectar y no
  actuar.**

**Regla dura propuesta:** C4 **nunca** lo decide el LLM en lenguaje libre. Se dispara por
reglas deterministas, auditables, con **umbral conservador**, respuesta de **plantilla fija
revisada por humanos** y los números de ayuda reales **escritos en el texto** (Chile:
\*4141 del MINSAL y 600 360 7777 de Salud Responde, ambos verificados). El modelo, como
mucho, elige la *forma* de decirlo; no decide *si* decirlo ni escribe el número.

> Precedente del propio proyecto: bug #4 (canciones inventadas) → *"la robustez va en
> código, no en prompt"*. **Mismo patrón, mucho mayor consecuencia.**

### 5.2 🔴 Riesgo de dependencia emocional y de sustituir personas

Tu intención es buena: acompañar a quien no puede comunicarse con otras personas. Pero el
mismo diseño que lo hace posible **puede empeorar el aislamiento** si la persona
reemplaza sus contactos humanos por el asistente.

Precedentes documentados (`research/limites-y-marco-legal.md`): **Replika** generó
usuarios con dependencia emocional real, y **Character.AI** tuvo casos con menores y
autolesión. La lección de diseño no es "no hacerlo", es: **el asistente empuja hacia
afuera, no jalarlo hacia adentro**. Debe fomentar el contacto humano, mostrar que es una
IA, y nunca presentarse como sustituto de una persona.

### 5.3 🔴 Los datos emocionales son la categoría legal más protegida

"Telemetría y resguardo de datos" — dijiste que es importante, y tienes razón, pero es
más grave de lo que parece. Verificado con fuentes (`research/limites-y-marco-legal.md`):

- **En Chile, la voz es dato biométrico explícito** (Ley 21.719, Art. 16 ter) y el **estado
  emocional es dato sensible** (Art. 16, consentimiento expreso). Los datos de salud solo
  pueden tratarse "para los fines previstos por las leyes especiales en materia sanitaria"
  (Art. 16 bis). Esto afecta a **todo el STT**, no solo a la detección de emoción.
- **El consentimiento debe ser de la persona dueña de la voz**: el hijo o cuidador que
  compra el producto **no puede consentir por ella**.
- **"Es local" no es una política de datos completa.** Local significa que no sale; **no**
  significa que esté protegido del novio que mira la laptop, del robo, o de una extensión
  de navegador. Hace falta cifrado, y hace falta poder **borrar todo** fácilmente.
- **Si algún día se vende en la UE, hay una trampa grande:** inferir el ánimo **desde la
  voz** convierte el producto en "sistema de reconocimiento emocional" = **alto riesgo**
  (AI Act, Anexo III 1(c)). Inferir el ánimo **solo del texto transcrito** no. **Ese solo
  hecho justifica no usar clasificación emocional por audio.**
- **La telemetría de producto y la telemetría de bienestar son cosas distintas** y hay
  que separarlas: puedes querer saber que la app no crashea sin saber que una persona
  dijo "me siento solo" a las 3 AM.

**Regla propuesta:** el producto es **local por defecto y privado por defecto**. Sin
cuenta, sin nube obligatoria. La métrica de producto se recolecta **sin contenido
emocional**, y toda agregación es **opt-in explícito**.

### 5.4 🟠 No es un dispositivo médico, y hay que mantenerlo así

Si el producto afirma diagnosticar, tratar o mejorar una condición de salud mental
("reduce tu ansiedad", "trata la depresión"), **cruza a dispositivo médico** y cambia
todo el régimen legal. La línea no es el *contenido*, es **la afirmación de efecto
clínico**.

**Regla propuesta:** el producto se posiciona como **acompañamiento/bienestar**, no
diagnostica, no dice "estás deprimido", no promete resultados clínicos. Se lanza así
**por diseño y por honestidad**, no como evasión. Si mañana se quiere validar
clínicamente, se hace como un producto nuevo con evidencia.

---

## 6. El requisito que falta en tu lista

Además de C1–C5, el producto necesita **un sexto requisito no escrito** que es condición
de los otros cinco:

> **C0 — Ser confiable y privado.** La persona tiene que poder confiar en que el asistente
> dice la verdad sobre ella (C1), no la juzga (C4), guarda lo que le cuenta (privacidad) y
> no la deja sola en un momento malo (disponibilidad). Un asistente que se equivoca con
> seguridad en materia emocional **no cuida**; daña.

Sin C0, C1–C5 son inconsistentes en un producto real. Con C0, el resto tiene sentido.

---

## 7. Qué tan lejos está esto de ser producto

Buena noticia: **más cerca de lo que la cantidad de trabajo en v1 sugiere**. Porque v1
invirtió donde no hacía falta, pero el capital real (stack de voz funcionando, método de
medición, hardware caracterizado) sí está.

| Pieza | Estado | Esfuerzo para producto |
|---|---|---|
| Stack de voz local y latencia | ✅ Funciona (6 s) | Bajo. |
| C2 no interrogar | ✅ Medido y cumple | **Cero.** Conservar el prompt. |
| C1/C5 memoria | ❌ No existe | **Medio.** Es el núcleo del próximo trabajo. |
| C3 ofrecer algo | ⚠️ Existe la acción (música), falta la señal | **Medio-bajo.** |
| C4 ayuda real | ❌ No existe + es peligroso | **Medio-alto.** Requiere cuidado, no solo código. |
| C0 privacidad | ⚠️ "Es local" (parcial) | **Medio.** Cifrado, borrado, sin cuenta. |
| Avatar de producto | ❌ Gnomelets no sirve para vender | **Medio** (web/Rive) y **despriorizado**. |
| Posicionamiento legal | ❌ No escrito | **Bajo.** Se resuelve escribiéndolo (spec v2). |

**Ninguna pieza es un muro.** Lo que faltaba era el orden correcto — y eso es lo que
reescribe el spec.

---

## 8. Resumen para decidir

| Pregunta | Respuesta |
|---|---|
| ¿v1 fue un fracaso? | **No.** Fue un prototipo de viabilidad **de la pregunta equivocada**, ejecutado correctamente. |
| ¿Se tira algo? | El avatar como requisito, la obsesión por la latencia, y el prompt engineering. |
| ¿Qué se rescata? | El stack de voz, `guardia.py`, el prompt de C2, las mediciones y el método. |
| ¿Qué falta de verdad? | **Memoria (C1/C5), señal + ofertas (C3), y reglas duras para C4.** |
| ¿Cuál es el próximo paso único? | **Definir el esquema de memoria y construir C1 + C5**, que es lo que hoy no existe y sostiene todo lo demás. |
| ¿Qué se decide antes de codificar? | Las 4 preguntas abiertas de §9. |

### 9. Preguntas que el spec deja abiertas a propósito

1. **C3:** ¿qué cuenta como "bajoneado" (y con qué evidencia)? → propuesta en spec §7.
2. **C4:** ¿qué señal dispara la sugerencia de ayuda, y qué recursos reales locales
   (Chile: Salud Responde 600 360 7777, Fono 1515 de SENDA, etc.)? → spec §8.
3. **C5:** ¿qué personas se guardan y con qué datos mínimos?
4. **Posicionamiento:** ¿acompañamiento puro (sin afirmar efectos) o aspiras a validación
   clínica más adelante?

> **Nota de honestidad:** la pregunta 4 la decide el producto, no la tecnología. Si aspiras
> a validación clínica, el diseño debe nacer con esa trazabilidad; si no, se nace
> "bienestar" y se ahorra mucho trabajo legal. **Mi recomendación es nacer "acompañamiento"**
> y dejar la puerta abierta.
