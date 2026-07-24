# Guía de Defensa — Compilador ESP

Esta guía es para que cualquiera de los 3 (tú, Jorge, Richard) pueda
defender el proyecto sin importar quién escribió qué parte. Recuerda:
**si no defienden bien, pierden el 50% de la nota aunque el código
funcione perfecto.**

---

## 1. La idea central que debes tener clarísima

Un compilador completo (teóricamente) tiene 6 fases. Nuestro proyecto
las implementa **todas**, aunque el enunciado solo exigía las primeras:

```
CÓDIGO FUENTE (texto)
      ↓
[1] LÉXICO             → convierte el texto en TOKENS
      ↓
[2] SINTÁCTICO         → verifica la GRAMÁTICA → construye un AST
      ↓
[3] SEMÁNTICO          → verifica TIPOS, usa la TABLA DE SÍMBOLOS,
                          y ejecuta el programa (modo intérprete)
      ↓
[4] CÓDIGO INTERMEDIO  → traduce el AST (aún sin optimizar) a
                          Código de Tres Direcciones (TAC)
      ↓
[5] OPTIMIZACIÓN       → simplifica el AST (plegado de constantes),
                          DESPUÉS de haber generado el TAC
      ↓
[6] CÓDIGO FINAL       → genera bytecode a partir del AST YA optimizado
                          y lo ejecuta en una VM propia, para comprobar
                          que coincide con el intérprete
```

Si memorizas este flujo y sabes en qué archivo vive cada fase, ya
tienes el 80% de la defensa resuelta:

| Fase | Archivo | Responde a la pregunta... |
|---|---|---|
| Léxico | `lexer.py` | "¿cómo identificaste cada token?" |
| Sintáctico | `esp_parser.py` | "¿cómo validas la gramática?" |
| Tabla de símbolos | `interpreter.py` (clase `SymbolTable`) | "¿dónde guardas las variables?" |
| Gestión de tipos | `interpreter.py` (métodos `_validar_*`) | "¿cómo comparas tipos?" |
| Código intermedio | `codegen.py` (`GeneradorTAC`) | "¿generan código intermedio?" |
| Optimización | `optimizer.py` | "¿qué optimizaciones aplicaron, y en qué momento?" |
| Código final | `codegen.py` (`GeneradorBytecode` + `MaquinaVirtual`) | "¿generan código final / lo ejecutan?" |
| Manejo de errores | todos los archivos + `compiler.py` | "¿cómo detectas errores?" |

> **Importante:** el orden real en `compiler.py` es Código Intermedio
> **antes** de Optimización (no al revés). Esto es intencional: primero
> se genera el TAC "en bruto" a partir del AST tal como lo entregó el
> parser, y luego el optimizador pliega constantes sobre ese mismo AST.
> El código final (bytecode) se genera ya con las optimizaciones
> aplicadas — por eso la pestaña de Código Intermedio y la de Código
> Final pueden mostrar resultados distintos para la misma expresión
> constante (ej. el TAC muestra `t1 = 3 * 4`, pero el código final ya
> muestra directamente `PUSH_CONST 12`).

> **Aclaración importante para la defensa:** el enunciado del proyecto
> ("mini compilador") solo exige léxico, sintáctico, tabla de símbolos,
> tipos y manejo de errores. Nosotros decidimos ir más allá e
> implementar el pipeline teórico completo de un compilador (incluyendo
> código intermedio, optimización y código final con una máquina
> virtual), para demostrar el entendimiento completo del proceso de
> traducción de lenguajes, aunque no era estrictamente obligatorio.

---

## 2. `lexer.py` — Análisis léxico

### Qué hace
Lee el código como una sola cadena de texto y lo convierte en una
**lista de tokens**. Un token es una pareja (tipo, valor), por ejemplo
el texto `ent edad = 20;` se convierte en:

```
(ENT, 'ent')  (ID, 'edad')  (ASIGNAR, '=')  (NUMERO, '20')  (PUNTOCOMA, ';')
```

### Cómo lo hace (para explicar "cómo identificaste cada token")
1. Se define una **expresión regular por cada tipo de token** (número,
   identificador, cadena, operador, etc.) en la lista
   `_ESPECIFICACION_TOKENS`.
2. Todas esas expresiones se combinan en **una sola regex maestra**
   usando grupos con nombre: `(?P<NUMERO>\d+...)|(?P<ID>[a-zA-Z_]...)`
3. Python recorre el texto con `re.finditer()`, que va encontrando,
   en orden, cuál patrón hace match en cada posición.
4. **El orden de la lista importa muchísimo**: por ejemplo `CADENA` se
   revisa antes que `ID`, y los operadores de dos caracteres (`==`,
   `>=`) se revisan antes que los de un carácter (`=`, `>`), porque si
   no, `==` se leería como dos tokens `=` `=` sueltos.
5. Cuando encuentra un identificador (`ID`), revisa si esa palabra está
   en el diccionario `PALABRAS_RESERVADAS` (como `si`, `ciclo`, `ent`).
   Si está, cambia su tipo de token (por ejemplo de `ID` a `SI`). Así
   se diferencia una palabra reservada de un nombre de variable normal.
6. Si un carácter no coincide con ninguna regex (cae en el patrón
   `DESCONOCIDO`, que es `.` cualquier carácter), se lanza `LexError`
   con el carácter, la línea y la columna exactos.

### Pregunta típica y respuesta
**"¿Qué pasa si escribo `ent eda@d = 5;`?"**
→ El lexer llega al carácter `@`, no coincide con ninguna regex
válida (no es letra, número, ni símbolo conocido), entra en el patrón
`DESCONOCIDO` y lanza un `LexError: carácter no reconocido '@' línea X`.

**"¿Cómo diferencias una palabra reservada de una variable?"**
→ Ambas al inicio hacen match con la regex de `ID`. Después reviso si
esa palabra está en el diccionario `PALABRAS_RESERVADAS`; si está, le
cambio el tipo de token. Por eso alguien no puede usar `ent` como
nombre de variable — ya quedaría tokenizado como palabra reservada, no
como identificador.

---

## 3. `esp_ast.py` — Nodos del árbol (AST)

### Qué hace
Define **clases simples** (una por cada tipo de instrucción o
expresión: `Declaracion`, `Si`, `Ciclo`, `OperacionBinaria`, etc.) que
sirven como "cajas" para representar la estructura del programa después
de que el parser lo entiende. No tiene lógica, solo almacena datos.

### Pregunta típica
**"¿Qué es un AST y para qué sirve?"**
→ Es una representación en forma de árbol del programa, sin los
detalles de sintaxis superficial (paréntesis, punto y coma). Por
ejemplo `edad + 1` se convierte en un nodo `OperacionBinaria` con
`izquierda=Identificador('edad')`, `operador='+'`, `derecha=Numero(1)`.
Facilita que el intérprete lo recorra y ejecute sin tener que
re-analizar texto.

---

## 4. `esp_parser.py` — Análisis sintáctico (parser)

### Qué hace
Toma la lista de tokens del lexer y verifica que sigan la **gramática**
del lenguaje ESP (que las instrucciones estén bien formadas: llaves
cerradas, punto y coma, paréntesis, orden correcto). Si todo es
correcto, construye el AST.

### Cómo lo hace (para explicar "cómo validas la gramática")
Es un **parser recursivo descendente**: por cada regla de la gramática
hay una función. Por ejemplo:

- `_programa()` exige que el código empiece con `inicio()` y un bloque
- `_declaracion()` exige `TIPO ID = expresion ;`
- `_si_stmt()` exige `si ( expresion ) { bloque } [sino {bloque}]`

Cada función revisa el token actual con `_esperar(tipo)`. Si el token
no es el esperado, lanza `SyntaxErrorESP` con la línea. Si es correcto,
avanza al siguiente token (`_avanzar()`).

Las expresiones (`5 + 3 * 2`) se manejan con una **cadena de funciones
por nivel de precedencia** (de menor a mayor):
```
_logica_or → _logica_and → _igualdad → _relacional → _suma → _termino → _unario → _primario
```
Esto es lo que hace que `*` se evalúe antes que `+`, y que las
comparaciones (`>`) se evalúen antes que los operadores lógicos (`y`,
`o`) — es la forma estándar de codificar precedencia de operadores en
un parser recursivo descendente.

### Pregunta típica y respuesta
**"¿Qué pasa si el código dice `ent edad = 20` sin punto y coma?"**
→ La función `_declaracion()` termina llamando a
`self._esperar("PUNTOCOMA", ...)`. Si el siguiente token no es `;`
(por ejemplo es `}` porque ya se acabó el bloque), se lanza
`SyntaxErrorESP` indicando "falta ';' al final de la declaración" con
el número de línea.

**"¿Por qué existen tantas funciones para las expresiones
(`_suma`, `_termino`, etc.)?"**
→ Porque cada nivel representa una precedencia distinta de operadores.
Es la técnica estándar (gramática de precedencia de operadores) para
que `2 + 3 * 4` se lea como `2 + (3 * 4)` y no como `(2 + 3) * 4`.

---

## 5. `optimizer.py` — Optimización (plegado de constantes)

> **Nota sobre el orden:** en el pipeline real (`compiler.py`), esta
> fase se ejecuta **después** de generar el código intermedio (TAC) y
> después de la ejecución semántica — no antes. Esta sección se
> explica aquí para mantener juntos los tres capítulos de "generación
> de código" (TAC, optimización, código final), pero el orden
> cronológico real es el de la sección 1.

### Qué hace
Recorre el AST **después** del parser y **antes** de ejecutar, buscando
operaciones donde ambos operandos ya son valores literales conocidos
(números, texto o booleanos escritos directamente en el código, no
variables). Cuando los encuentra, resuelve la operación ahí mismo y
reemplaza ese pedazo del árbol por el resultado ya calculado.

Ejemplo: `ent x = 2 + 3 * 4;` se convierte, después de esta fase, en
el equivalente de `ent x = 14;` — el intérprete ya no tiene que volver
a sumar ni multiplicar en tiempo de ejecución.

### Por qué importa (más allá de "se ve bien en la rúbrica")
Sin esta fase, si esa misma operación estuviera dentro de un `ciclo`
que se repite 1000 veces, se recalcularía 1000 veces sin necesidad,
porque el resultado nunca cambia. Con el plegado de constantes se
calcula **una sola vez**, en tiempo de compilación.

### Cómo lo hace (para explicar "¿qué optimizaciones aplicaron?")
1. Recorre el AST de forma **recursiva y de abajo hacia arriba**
   (bottom-up): primero optimiza las subexpresiones más profundas,
   luego intenta plegar el nodo que las contiene. Así, en
   `2 + 3 * 4`, primero pliega `3 * 4 → 12`, y luego `2 + 12 → 14`.
2. Antes de plegar, revisa que **ambos lados sean literales**
   (`_es_literal`). Si alguno depende de una variable (ej.
   `edad + 1`), no se pliega — no se puede saber su valor en tiempo
   de compilación.
3. Aplica las mismas reglas de tipos que la fase semántica (números
   entre sí, texto se concatena si alguno es `txt`, comparaciones dan
   `log`, etc.) para calcular el valor plegado.
4. **Importante:** si detecta una operación con tipos incompatibles
   (ej. `"hola" - 5`) o una división entre cero, el optimizador **no
   decide el error** — simplemente no pliega esa expresión y la deja
   intacta. El error lo reporta la fase semántica/ejecución más
   adelante, como corresponde. El optimizador nunca oculta errores del
   programador.
5. Cada vez que pliega algo, lo registra en una lista `self.cambios`
   (línea, expresión antes, expresión después), que se muestra en la
   pestaña **"⚡ Optimización"** de la interfaz.

### Pregunta típica y respuesta
**"¿Por qué la optimización va después del parser y no después del
léxico?"**
→ Porque para plegar constantes se necesita la estructura del árbol
(saber qué es una operación binaria y cuáles son sus dos operandos),
y eso solo existe después de que el parser construye el AST. Con
tokens sueltos no se puede saber la jerarquía de la expresión.

**"¿Por qué va después de generar el código intermedio y no antes?"**
→ Porque nuestro compilador genera primero el TAC "en bruto" a partir
del AST tal como lo entrega el parser (ya validado semánticamente), y
recién después el optimizador pliega constantes sobre ese mismo AST.
Esto tiene una ventaja pedagógica: se puede comparar el TAC sin
optimizar contra el código final ya optimizado, y ver el efecto real
de la optimización lado a lado — algo que no se podría mostrar tan
claramente si optimizáramos antes de generar el TAC.

**"¿Qué pasa si escribo `dec x = 8 / 0;` (constante) en vez de con
variables?"**
→ El optimizador detecta que el divisor es `0` y **decide no plegar**
esa expresión (para no ocultar el problema). Sigue como
`OperacionBinaria` sin resolver, y es la fase de ejecución
(`interpreter.py`) la que la evalúa y lanza el error de "división
entre cero" cuando le toca ejecutarse.

**"Denme un ejemplo de código donde SÍ se optimice y otro donde NO."**
```
// SÍ se optimiza: ambos lados son literales
ent x = 2 + 3;        →  se pliega a  ent x = 5;

// NO se optimiza: depende de una variable
ent y = edad + 3;     →  se deja igual, se resuelve en ejecución
```

---

## 6. `interpreter.py` — Tabla de símbolos, tipos y ejecución

Este archivo cubre **3 criterios de la rúbrica a la vez**, así que es
el más importante de explicar bien.

### 5.1 Tabla de símbolos (clase `SymbolTable`)

**Qué hace:** guarda cada variable declarada en un diccionario interno
`self._tabla`, con esta forma:
```python
{"edad": {"tipo": "ENT", "valor": 20, "linea": 3}}
```

**Cómo responde a "¿dónde guardas las variables?"**
→ En un diccionario de Python dentro de la clase `SymbolTable`. La
llave es el nombre de la variable; el valor es otro diccionario con su
tipo, su valor actual y la línea donde se declaró.

**Método `declarar()`:** antes de guardar, revisa si el nombre ya
existe en el diccionario. Si existe, lanza error semántico de variable
duplicada. Si no, la agrega.

**Método `asignar()`:** revisa que la variable ya exista (si no,
error "no declarada") y actualiza su valor.

**Método `obtener()` / `valor_de()` / `tipo_de()`:** se usan quien
quiera leer una variable (por ejemplo al evaluar `edad + 1`).

### 5.2 Gestión de tipos (métodos `_validar_asignacion`, `_validar_tipo_logico`, y la lógica dentro de `_evaluar_binaria`)

**Cómo responde a "¿cómo comparas tipos?"**
→ Cada valor en tiempo de ejecución es un valor nativo de Python (int,
float, str, bool). La función `_tipo_valor()` traduce ese valor de
Python al tipo ESP correspondiente (`ENT`, `DEC`, `TXT`, `LOG`).
Cuando se hace una asignación, comparo el tipo declarado de la
variable contra el tipo del valor que se le quiere asignar:

```python
if tipo_declarado == "DEC" and tipo_valor == "ENT":
    return   # se permite: un entero cabe en un decimal
if tipo_declarado == tipo_valor:
    return   # tipos iguales, correcto
raise SemanticErrorESP(...)   # cualquier otro caso es error
```

Para operaciones binarias (`+`, `-`, `>`, etc.) reviso el tipo de
ambos operandos antes de aplicar el operador. Por ejemplo `+` permite
número+número o concatenar si alguno es texto; pero `-` exige que
**ambos** sean numéricos.

### Pregunta típica y respuesta
**"¿Por qué `ent edad = 20; dec x = edad;` sí funciona pero
`dec y = 5.5; ent z = y;` no?"**
→ Porque permito ampliar de `ent` a `dec` (un entero siempre cabe en
un decimal, no se pierde información), pero no al revés, ya que
pasar de decimal a entero perdería la parte decimal sin que el
programador lo pida explícitamente. Es una regla de diseño que
nosotros decidimos y así la documentamos.

**"¿Qué pasa con `"Valor: " + contador` si contador es `ent`?"**
→ En `_evaluar_binaria`, el operador `+` primero revisa si alguno de
los dos operandos es de tipo `TXT`. Si es así, no hace suma numérica:
convierte el otro operando a texto con `_formatear()` y concatena.

### 5.3 Ejecución (clase `Interpreter`)

**Qué hace:** recorre el AST nodo por nodo con `_ejecutar_instruccion`
(para instrucciones) y `_evaluar` (para expresiones), aplicando las
reglas anteriores, y va acumulando la salida de `ver(...)` en la lista
`self.salida`.

**Detalle a mencionar:** los ciclos (`ciclo`, `veces`) tienen un límite
de 100,000 iteraciones (`MAX_ITERACIONES`) como protección ante un
ciclo infinito accidental (por ejemplo si el programador olvida
actualizar la variable de control).

---

## 7. `codegen.py` — Código intermedio y código final

Este archivo cubre **dos fases distintas** del compilador clásico, y
solo se ejecuta cuando el programa ya pasó por semántico/ejecución sin
errores (es decir, parte de un AST ya validado y correcto).

### 7.1 Código intermedio (clase `GeneradorTAC`)

**Qué hace:** traduce el AST a **Código de Tres Direcciones (TAC)**,
una representación intermedia de texto donde **cada línea tiene como
máximo un operador**. Por ejemplo, `edad > 18 y saldo > 0` se traduce a:
```
t1 = edad > 18
t2 = saldo > 0
t3 = t1 y t2
```

**Por qué se llama "de tres direcciones":** porque cada instrucción
tiene, como mucho, 3 "direcciones" (variables/temporales) involucradas:
un destino y dos operandos, ej. `t1 = a + b` (destino `t1`, operandos
`a` y `b`).

**Cómo lo hace:** recorre el AST igual que el intérprete, pero en vez
de calcular valores reales, genera texto. Cada vez que hay una
subexpresión compleja, crea una **variable temporal nueva** (`t1`,
`t2`, ...) para guardar el resultado parcial. Los `si`/`ciclo`/`veces`
se traducen usando **etiquetas** (`L1`, `L2`, ...) y saltos
condicionales (`if_falso ... goto ...`), igual que lo haría un
compilador real al bajar de estructuras de control de alto nivel a
saltos de bajo nivel.

**Por qué es útil tenerlo:** es la representación que usan
compiladores reales como **GCC y LLVM** como paso intermedio antes de
generar código de máquina — es independiente del lenguaje de destino,
lo que permite optimizar una sola vez y luego generar código para
distintas arquitecturas (x86, ARM, etc.) desde la misma base.

### 7.2 Código final (clase `GeneradorBytecode`) + Máquina Virtual (clase `MaquinaVirtual`)

**Qué hace `GeneradorBytecode`:** traduce el AST a una lista de
instrucciones de **bytecode para una máquina virtual de pila** (stack
machine) que nosotros mismos diseñamos — en el mismo espíritu que el
bytecode real de Python (`.pyc`) o Java (`.class`).

Instrucciones principales: `PUSH_CONST` (apilar un valor), `LOAD`
(apilar el valor de una variable), `STORE` (guardar el tope de la pila
en una variable), `ADD/SUB/MUL/DIV` y comparaciones (`GT/LT/...`),
`JMP`/`JZ` (saltos), `PRINT`, `READ`, `HALT`.

**Cómo funciona una máquina de pila (para explicarlo si preguntan):**
en vez de usar variables temporales con nombre como el TAC, todo pasa
por una **pila (stack)**. Por ejemplo, `2 + 3` se traduce a:
```
PUSH_CONST 2   // pila: [2]
PUSH_CONST 3   // pila: [2, 3]
ADD            // saca los 2 de arriba, suma, y mete el resultado: pila: [5]
```

**Qué hace `MaquinaVirtual`:** es un intérprete de bytecode — un
`while` que avanza una posición (`pc`, contador de programa) por la
lista de instrucciones, ejecutando cada una y manipulando la pila y un
diccionario de variables, hasta encontrar `HALT`.

**Por qué la incluimos:** para **demostrar que el código generado
funciona de verdad**. No basta con generar bytecode "bonito" — lo
ejecutamos con nuestra propia VM y comparamos su salida contra la del
intérprete original. Si coinciden (`vm_coincide = True`), es una
prueba de que la generación de código es correcta.

### Pregunta típica y respuesta

**"¿Cuál es la diferencia entre el intérprete y la máquina virtual?"**
→ El intérprete (`interpreter.py`) recorre el AST directamente,
nodo por nodo, y ejecuta sobre la marcha. La máquina virtual
(`codegen.py`) en cambio ejecuta una lista de instrucciones de más
bajo nivel (bytecode) que ya fue generada previamente — no toca el
AST en absoluto, solo consume instrucciones lineales con una pila.
Son dos formas distintas de ejecutar el mismo programa, y las dos
deben dar el mismo resultado — por eso las comparamos.

**"¿Por qué generan código intermedio Y código final? ¿No es
redundante?"**
→ Son dos niveles de abstracción distintos y ambos son fases estándar
de un compilador real: el TAC es independiente de cualquier máquina
(fácil de leer y optimizar), mientras que el bytecode ya está pensado
para ejecutarse en una máquina virtual concreta con pila. En un
compilador de verdad, del código intermedio se generaría después
código de máquina real (ensamblador x86, por ejemplo); nuestro
bytecode es el equivalente educativo de ese paso final.

**"¿Por qué usan una pila y no simplemente variables como en el TAC?"**
→ Es la forma más simple de diseñar una máquina virtual: no hay que
inventar nombres de registros ni decidir cuántos "registros" existen.
Es el mismo enfoque que usa la JVM (Java Virtual Machine) y el
intérprete de bytecode de Python.

**"Demuestren con un ejemplo que el bytecode calcula lo mismo que el
AST."**
→ Tener listo el ejemplo de la sección 7.2 de esta guía (`2 + 3`) y
poder trazarlo en la pizarra paso a paso con el estado de la pila.

---

## 8. `compiler.py` — Orquestador y manejo de errores

### Qué hace
Es el punto de entrada que llama a las 3 fases **en orden** y detiene
el proceso en la primera fase que falle:

```python
tokens = tokenizar(codigo)        # si falla -> LexError
programa = Parser(tokens).parse() # si falla -> SyntaxErrorESP
interprete.ejecutar(programa)     # si falla -> SemanticErrorESP / RuntimeErrorESP
```

### Pregunta típica
**"¿Por qué no sigues compilando si hay un error léxico?"**
→ Porque si el texto no se pudo convertir en tokens válidos, no hay
manera confiable de intentar interpretar la sintaxis — cualquier
intento generaría errores en cascada sin sentido. Es la misma lógica
que usan compiladores reales: cada fase depende de que la anterior
haya sido exitosa.

**"¿Cómo saben en qué fase falló?"**
→ El objeto `ResultadoCompilacion` tiene un campo `fase_alcanzada`
que se llena según en cuál `try/except` se detuvo el proceso
(`'léxico'`, `'sintáctico'`, `'semántico'`, `'ejecución'`, o
`'completo'` si todo salió bien).

---

## 9. `app.py` — Interfaz Streamlit

No es parte del "compilador" en sí, es solo la capa visual. Si
preguntan por ella:

**"¿Cómo conecta la interfaz con el compilador?"**
→ `app.py` solo importa la función `compilar()` de `compiler.py` y
muestra su resultado (`tokens`, `tabla_simbolos`, `salida`, `errores`)
en tablas y cajas de texto con `st.dataframe()` y HTML/CSS simple. Toda
la lógica del compilador está separada de la interfaz — si mañana
quisiéramos hacerlo en consola en vez de Streamlit, no habría que
tocar `lexer.py`, `esp_parser.py` ni `interpreter.py`.

---

## 10. Qué hacer si te piden cambiar algo EN VIVO durante la defensa

Esto es lo que más nervios da, pero si entiendes la arquitectura es
manejable. Aquí las peticiones más probables y dónde tocar:

### "Agreguen una nueva palabra reservada / instrucción"
1. Agregarla al diccionario `PALABRAS_RESERVADAS` en `lexer.py`
2. Agregar el manejo en `_instruccion()` de `esp_parser.py` (una nueva
   función `_mi_instruccion_stmt()`)
3. Agregar un nuevo nodo en `esp_ast.py` si hace falta
4. Agregar el caso en `_ejecutar_instruccion()` de `interpreter.py`

**Cómo explicarlo en vivo:** "para agregar una instrucción nueva hay
que tocar las 3 capas: reconocerla como token, definir su regla
gramatical en el parser, y decirle al intérprete qué hacer con ella."

### "¿Por qué no soportan [tal cosa]? Agréguenlo"
Si es algo simple (ej. un nuevo tipo de dato, un nuevo operador), sigue
el mismo patrón de arriba. Si el profesor solo quiere ver que
entienden el proceso, puedes explicar los pasos sin necesariamente
escribir código perfecto en el momento — lo importante es que
demuestres que sabes **en qué archivo y qué función tocarías**.

### "Agreguen un nuevo operador (ej. `%` módulo)"
1. Agregar el símbolo a la regex de `OP_ARIT` en `lexer.py` (si no está ya)
2. Agregar el caso en `_termino()` de `esp_parser.py` (misma precedencia que `*`/`/`)
3. Agregar el caso en `_evaluar_binaria()` de `interpreter.py`
4. Agregar el caso equivalente en `_MAPA_OPERADORES` y `_aplicar_binaria()` de `codegen.py`, y en `_opt_binaria()` de `optimizer.py` si quieren que también se pliegue como constante

**Cómo explicarlo en vivo:** "un operador nuevo toca 4 archivos porque
participa en 4 fases distintas: se reconoce en el léxico, se ubica en
la gramática del parser, se ejecuta en el intérprete, y también debe
soportarse en la generación de código y en el optimizador si queremos
que sea completo."

### "Muéstrenme el código intermedio o el bytecode de esta línea específica"
Usa la pestaña "🔧 Código intermedio" o "🏭 Código final" de la app —
ahí se ve línea por línea. Si preguntan por una instrucción en
particular, ubícala por el número de línea original del código fuente
(el orden de las instrucciones en el TAC/bytecode sigue el mismo orden
que el código fuente).

### "Denme un ejemplo de código que falle en la fase X"
Ten preparados de memoria (o en un archivo aparte) estos 3 ejemplos:

```
// Falla en LÉXICO (carácter inválido)
inicio() { ent x@ = 5; }

// Falla en SINTÁCTICO (falta punto y coma)
inicio() { ent x = 5 }

// Falla en SEMÁNTICO (tipos incompatibles)
inicio() { ent x = "hola"; }
```

> Nota: si el programa falla en léxico, sintáctico o semántico, **no
> se genera código intermedio ni final** — eso es intencional, un
> compilador real tampoco genera código de un programa inválido.

### "Expliquen por qué escogieron esta sintaxis y no otra parecida a C/Java"
→ Porque el proyecto pide un lenguaje propio, no una copia de C/Java.
Decidimos usar palabras en español (`ent`, `si`, `ver`) para que fuera
más legible para hispanohablantes, mantuvimos llaves `{}` y punto y
coma `;` porque son convenciones ampliamente entendidas y fáciles de
tokenizar sin ambigüedad.

### Si se traban con una pregunta técnica
No improvisen una respuesta incorrecta. Es mejor decir: "esa parte
específicamente la trabajó [nombre], pero a nivel general funciona
así: ..." y dar la explicación de alto nivel (la tabla de la sección 1
de esta guía). Lo que penaliza fuerte es no saber ni el flujo general.

---

## 11. Reparto sugerido para que los 3 puedan explicar todo

Aunque cada quien debe poder hablar de todo el proyecto, para dividir
la profundidad del estudio:

- **Persona 1:** `lexer.py` + tokens + errores léxicos
- **Persona 2:** `esp_parser.py` + gramática + errores sintácticos + `optimizer.py`
- **Persona 3:** `interpreter.py` (tabla de símbolos + tipos + ejecución) + `codegen.py` (código intermedio/final + VM) + errores semánticos

Pero **los 3 deben saber la tabla de la sección 1 de memoria** y poder
explicar el flujo completo, porque el profesor puede preguntarle a
cualquiera sobre cualquier parte.

---

## 12. Preguntas de repaso rápido (practíquenlas en voz alta)

1. ¿Qué es un token y da 3 ejemplos de tipos de token en ESP.
2. ¿Por qué el orden de las expresiones regulares en el lexer importa?
3. ¿Qué es un AST y por qué no se ejecuta directamente sobre los tokens?
4. ¿Qué es un parser recursivo descendente?
5. ¿Cómo se maneja la precedencia de operadores en el parser?
6. ¿Qué información guarda la tabla de símbolos por cada variable?
7. ¿Qué pasa si declaras la misma variable dos veces?
8. ¿Qué pasa si usas una variable que no has declarado?
9. Da un ejemplo de regla de tipos que ustedes decidieron (ej. ent→dec sí, dec→ent no).
10. ¿Qué pasa si divides entre cero?
11. ¿Cómo evita el programa quedarse en un ciclo infinito?
12. ¿Qué pasa si el código tiene un error léxico Y uno sintáctico? (Responde: se detiene en el léxico, ni siquiera llega al parser)
13. ¿Qué es el plegado de constantes y da un ejemplo.
14. ¿Por qué `edad + 3` no se optimiza pero `2 + 3` sí?
15. ¿Qué hace el optimizador si encuentra una división entre cero en una constante? (Responde: no la pliega, la deja para que la fase de ejecución la reporte como error)
16. ¿Qué es el Código de Tres Direcciones (TAC) y por qué se llama así?
17. ¿Qué es una máquina virtual de pila y cómo funciona `ADD` en ella?
18. ¿Por qué generan código intermedio Y código final si ya tienen un intérprete que funciona?
19. ¿Qué pasa si el código tiene un error semántico? (Responde: no se llega a generar ni código intermedio ni código final — el pipeline se detiene ahí)
20. ¿Cómo comprueban que el código generado (bytecode) es correcto? (Responde: se ejecuta con la MaquinaVirtual y se compara su salida contra la del intérprete)
