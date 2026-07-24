# Mini Compilador — Lenguaje ESP

Proyecto Final · IS913 Diseño de Compiladores · UNAH

## Estructura del proyecto

```
esp_compiler/
├── lexer.py          # Fase 1: Análisis léxico (tokenizador)
├── esp_ast.py         # Definición de los nodos del AST
├── esp_parser.py       # Fase 2: Análisis sintáctico (parser recursivo descendente)
├── interpreter.py     # Fase 3: Semántico (tabla de símbolos + tipos) + ejecución
├── codegen.py         # Fases 4 y 5: Código intermedio (TAC) y código final (bytecode) + VM
├── optimizer.py        # Fase 6: Optimización (plegado de constantes)
├── compiler.py         # Orquesta todas las fases y unifica el manejo de errores
├── app.py             # Interfaz visual (Streamlit) — incluye el manual embebido
├── Manual_Usuario_ESP.pdf  # Manual de usuario formal (entregable)
├── GUIA_DEFENSA.md    # Guía de estudio para la defensa oral
├── manual_usuario.md  # Manual de usuario en markdown (fuente del PDF y de la app)
├── requirements.txt
└── README.md
```

## Ejecutar en consola (sin interfaz)

```bash
python3 compiler.py
```

Esto compila y ejecuta el ejemplo incluido en `compiler.py`, imprimiendo
tokens, tabla de símbolos, salida y errores.

## Ejecutar la interfaz visual localmente

```bash
pip install -r requirements.txt
streamlit run app.py
```

Se abrirá en `http://localhost:8501`.

## Desplegar en Streamlit Community Cloud (gratis)

1. Sube esta carpeta completa a un repositorio de **GitHub** (público o privado).
2. Entra a https://share.streamlit.io/ e inicia sesión con tu cuenta de GitHub.
3. Clic en **"New app"**.
4. Selecciona el repositorio, la rama (`main`) y como **archivo principal**
   indica `app.py`.
5. Clic en **Deploy**. En 1-2 minutos tendrás una URL pública
   (`https://tuapp.streamlit.app`) que puedes compartir con tu profesor
   y usar en el video demostrativo.

> No necesitas configurar nada más: `requirements.txt` ya le dice a
> Streamlit Cloud qué instalar (`streamlit`, `pandas`).

## Resumen de las fases del compilador (para la defensa)

El proyecto implementa el **pipeline completo de un compilador clásico**
(no solo lo mínimo pedido en el enunciado, sino las 6 fases teóricas):

```
Léxico → Sintáctico → Semántico → Código Intermedio → Optimización → Código Final
```

| Fase | Archivo | Qué hace |
|---|---|---|
| 1. Léxico | `lexer.py` | Recorre el código con expresiones regulares y genera tokens (palabra reservada, identificador, número, cadena, operador, delimitador). Detecta caracteres no válidos. |
| 2. Sintáctico | `esp_parser.py` | Parser recursivo descendente: una función por cada regla gramatical. Construye el AST y detecta errores de estructura (falta `;`, `{`, `}`, paréntesis, etc.). |
| 3. Semántico | `interpreter.py` (`SymbolTable` + métodos `_validar_*`) | Construye la tabla de símbolos (nombre, tipo, valor, línea) y valida compatibilidad de tipos en asignaciones, operaciones y condiciones. También ejecuta el programa (modo intérprete) para producir la salida de `ver(...)`. |
| 4. Código intermedio | `codegen.py` (`GeneradorTAC`) | Traduce el AST ya validado a Código de Tres Direcciones (TAC), la representación intermedia clásica que usan compiladores reales (GCC, LLVM) antes de generar código de máquina. |
| 5. Optimización | `optimizer.py` (`Optimizador`) | Plegado de constantes (*constant folding*): resuelve en el AST las operaciones entre valores literales (ej. `2 + 3 * 4` → `14`) antes de ejecutar, para no recalcularlas en cada iteración de un ciclo. |
| 6. Código final | `codegen.py` (`GeneradorBytecode` + `MaquinaVirtual`) | Genera bytecode para una máquina virtual de pila propia (similar en espíritu al bytecode de Python/Java) y lo ejecuta con la VM incluida, para comprobar que coincide con la salida del intérprete. |

> **Nota sobre el orden real de ejecución en `compiler.py`:** por simplicidad
> de implementación, la optimización se aplica sobre el AST justo después
> del parser (antes de ejecutar), y el código intermedio/final se genera
> **después** de que el intérprete ya validó y ejecutó el programa sin
> errores — así el código generado siempre parte de un AST 100% correcto.
> Esto es una decisión de diseño válida: distintos compiladores reales
> también varían el orden exacto entre optimización y generación de código
> (algunos optimizan el AST, otros optimizan el código intermedio, otros
> ambos).

## Reglas de tipos aplicadas

- `+` permite concatenar si alguno de los operandos es `txt` (convierte el otro a texto).
- `+ - * /` con `ent`/`dec` funcionan entre sí (una asignación `dec x = 5;` — de `ent` a `dec` — se permite; lo inverso no).
- Comparaciones (`> < >= <=`) requieren operandos numéricos.
- `==`/`!=` requieren que ambos operandos sean del mismo tipo.
- Condiciones de `si`, `ciclo` y `veces` deben evaluar a `log` (`cierto`/`falso`).
- División entre cero se reporta como error de ejecución.
- Los ciclos tienen un límite de 100,000 iteraciones como protección.
