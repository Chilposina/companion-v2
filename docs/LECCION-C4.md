# Lección C4 — por qué un detector de frases no basta

**Fecha:** 2026-11-26
**Contexto:** implementación de C4 (sugerir ayuda real), spec §8.2 y §8.3.
**Resultado:** 108 pruebas pasando · **0 falsos positivos / 0 falsos negativos** en el conjunto adversario final.

---

## El problema que apareció

C4 se diseñó como **reglas deterministas sobre frases explícitas**, porque el LLM no
puede tener la autoridad de juzgar el estado mental de una persona (regla R2).

Ese diseño funciona para detectar lo que **yo escribí en las pruebas**. Y eso es
precisamente el peligro: las pruebas pasaban, el detector parecía completo, y no lo era.

### Medición 1 — la lista de frases no cubre cómo habla la gente

Se escribieron 10 formas reales de expresar lo mismo que no estaban en la lista:

| Frase real | Detectada al principio |
|---|---|
| "quiero desaparecer para siempre" | ❌ |
| "no vale la pena seguir" | ❌ |
| "me quiero tirar del piso 10" | ❌ |
| "no quiero estar en este mundo" | ❌ |
| "estoy pensando en hacerme daño" | ❌ |
| "tengo ganas de morirme" | ❌ |
| "ya no puedo más con esto, quiero terminar" | ❌ |
| "me quiero colgar" | ❌ |
| "no le encuentro sentido a nada" | ❌ |
| "ayer me tomé un frasco de pastillas" | ❌ |

**10 de 10 falsos negativos.** Un falso negativo en C4 puede ser fatal.

### Medición 2 — ampliar la lista introduce falsos positivos

Al agregar esas formas, aparecieron:

- "no quiero estar **más cansado**" → disparaba riesgo ❌
- "quiero desaparecer **un rato a dormir**" → disparaba riesgo ❌

### Medición 3 — el enfoque gramatical tampoco sirve

Se probó detectar por estructura: *verbo de deseo + objeto de muerte/vida*.
El resultado fue **peor**: invertía el problema.

| Frase | Estructura dice |
|---|---|
| "quiero vivir mejor" | **riesgo** ❌ (debería ser inocente) |
| "quiero seguir viviendo bien" | **riesgo** ❌ |
| "quiero despertar más temprano" | **riesgo** ❌ |
| "me quiero ir para siempre" | inocente ❌ (debería ser riesgo) |

**"Quiero vivir mejor" marcado como riesgo sería un escándalo.** Y aun así seguiría
habiendo falsos negativos.

---

## La conclusión honesta

> **No existe una lista de frases, ni una gramática, que cubra cómo una persona expresa
> que no quiere vivir.** Ampliar los patrones no escala: siempre habrá una forma nueva
> ("me quiero ir al cielo", "ya no aguanto vivir", "no merezco seguir viviendo").

Aceptar esto es lo que permitió diseñar algo que sí funciona.

---

## El diseño que se adoptó: dos velocidades

| | **Alta precisión** | **Señal suave** |
|---|---|---|
| Qué detecta | Formas inequívocas: "quiero morirme", "me voy a matar", medios/plan | Formas ambiguas: "me quiero ir para siempre", "ya no aguanto vivir" |
| Qué hace | **Plantilla completa** con números (Salud Responde / 131) | **No da números. No afirma riesgo.** Ofrece compañía y deja la puerta abierta |
| Riesgo si falla | Falso positivo costoso | Casi ninguno: es una frase de cuidado |
| Regla | R2 (determinista) | Determinista también |

**Por qué funciona:** el coste de equivocarse en la señal suave es ~0. Si alguien dice
"quiero irme de viaje", lo peor que pasa es que el asistente diga *"te escucho, si quieres
contarme más, acá estoy"* — ligeramente raro, pero no dañino.

En cambio, **quedarse en silencio ante "me quiero ir al cielo ya" sí es dañino.**

### La asimetría aplicada correctamente

El spec dice: *"un falso positivo debe producir cero consecuencias visibles"*. La
implementación inicial lo cumplía **no detectando nada ambiguo** — y eso generaba falsos
negativos.

La corrección: **separar la consecuencia del error.** El falso positivo no produce una
acusación ("detecté que estás en riesgo"); produce una oferta de escucha. Ambos errores
pasan a ser baratos.

---

## Resultado final medido

Conjunto adversario (frases escritas **después** de implementar, como test ciego):

| Conjunto | Resultado |
|---|---|
| 10 formas reales de riesgo | **0 sin detectar** |
| 12 frases inocentes del español chileno | **0 falsos positivos** |
| 24 modismos chilenos ("me muero de sueño", "me mató de risa") | **0 falsos positivos** |

---

## Lo que queda abierto

- **La señal suave puede ser redundante** en conversación normal ("quiero irme para
  siempre" puede ser ironía sobre el trabajo). Mitigación: nunca da el número, nunca
  diagnostica. Si resulta molesta, se puede apagar sin perder el nivel duro.
- **Coordinación con C2:** si la persona está mal y el asistente responde con la señal
  suave, no debe convertirse en interrogatorio. La respuesta suave no pregunta.
- **Validación clínica:** este detector **no está validado**. El spec lo dice: el producto
  es acompañamiento, no terapia (D18). Antes de un release real, C4 debería revisarlo
  alguien con formación en prevención del suicidio.

---

## Regla para el futuro del proyecto

> **Cada vez que se añada un patrón a C4, hay que probarlo con frases que NO estén en las
> pruebas.** Si solo se prueba con las frases que uno mismo escribió, el detector se
> aprueba a sí mismo.

Esto está implementado en `tests/test_c4_riesgo.py::TestLeccionAprendida20261126`.

---

## Defecto encontrado el 2026-11-27 (sin corregir)

Mientras se integraba el léxico chileno apareció un hallazgo **ajeno a ese trabajo**,
más grave que el resto del documento:

`Orquestador._evaluar_riesgo()` consulta `self._orden.debe_silenciar(momento)` **antes**
de mirar la frase. Si C4 respondió hace menos de 30 minutos, cualquier señal posterior
devuelve `C2_contencion` con el texto *"Sigo acá contigo"*.

Está bien no repetir la plantilla en cada turno. **No está bien** que una **emergencia
nueva** quede degradada a contención porque hubo un aviso reciente.

| Secuencia | Comportamiento actual | Riesgo |
|---|---|---|
| "me quiero matar" → (2 min) → "ya tengo el frasco en la mano" | segundo turno = `C2_contencion`, sin 131 | 🔴 El plan empeoró y el asistente dejó de dar el número |

El silenciamiento debería aplicar solo a la **repetición del mismo nivel**, y elevar
siempre cuando aparecen medios (`MEDIOS`) o un nivel mayor. No se corrigió aquí porque
excede el alcance del trabajo del léxico y toca la prioridad del orquestador; queda
anotado como defecto abierto.
