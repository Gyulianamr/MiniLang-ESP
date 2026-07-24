# Manual de Usuario — Compilador ESP

## 1. ¿Qué es ESP?

ESP es un lenguaje de programación sencillo, en español, creado para el
proyecto final de IS913 - Diseño de Compiladores. Permite declarar
variables, hacer operaciones matemáticas, evaluar condicionales, repetir
instrucciones con ciclos e imprimir resultados en pantalla.

## 2. Estructura de un programa ESP

Todo programa debe iniciar con `inicio()` y un bloque de código entre llaves:

```
inicio() {
    // instrucciones aquí
}
```

## 3. Tipos de datos

| Palabra reservada | Significa | Ejemplo |
|---|---|---|
| `ent` | número entero | `ent edad = 20;` |
| `dec` | número decimal | `dec promedio = 85.5;` |
| `txt` | texto / cadena | `txt nombre = "Ana";` |
| `log` | lógico (verdadero/falso) | `log activo = cierto;` |

## 4. Declarar variables

```
ent edad = 20;
ent nota;              // se puede declarar sin valor inicial
```

## 5. Operaciones

```
ent suma = 5 + 3;
ent resta = 5 - 3;
ent multiplicacion = 5 * 3;
dec division = 10 / 2;
txt mensaje = "Total: " + suma;   // concatenación automática con texto
```

## 6. Condicionales

```
si (edad > 18 y edad < 65) {
    ver("Usuario válido");
} sino {
    ver("Edad fuera de rango");
}
```

Operadores relacionales: `>` `<` `>=` `<=` `==` `!=`
Operadores lógicos: `y` (and), `o` (or), `neg` (not)

## 7. Ciclos

**`ciclo`** — equivalente a un `while`:
```
ent contador = 0;
ciclo (contador < 5) {
    ver(contador);
    contador = contador + 1;
}
```

**`veces`** — equivalente a un `for`:
```
veces (ent i = 0; i < 5; i = i + 1) {
    ver(i);
}
```

## 8. Entrada y salida

```
ver("Hola mundo");     // imprime en pantalla

ent nota;
pedir(nota);            // solicita un valor y lo guarda en 'nota'
```

## 9. Cómo usar la interfaz visual

1. Abre la aplicación (local o el link de Streamlit Cloud).
2. Escribe tu código ESP en el panel izquierdo, o carga uno de los
   ejemplos desde la barra lateral.
3. Si tu código usa `pedir(...)`, escribe los valores que quieres
   simular en el cuadro "Entradas simuladas", uno por línea.
4. Presiona **"Compilar y ejecutar"**.
5. En el panel derecho verás:
   - Si la compilación fue exitosa o en qué fase falló.
   - La consola con la salida de `ver(...)`.
   - Los errores detectados (léxicos, sintácticos o semánticos), con
     el número de línea exacto.
6. Más abajo puedes revisar las pestañas:
   - **Análisis léxico**: todos los tokens generados.
   - **Tabla de símbolos**: variables declaradas, su tipo y valor.
   - **Gramática / Estructura**: referencia de la gramática del lenguaje.

## 10. Errores comunes y qué significan

| Mensaje | Causa |
|---|---|
| `carácter no reconocido 'X'` | Usaste un símbolo que no existe en ESP (ej. `@`, `#`). |
| `se esperaba ';' al final...` | Olvidaste el punto y coma. |
| `la variable 'X' ya fue declarada` | Declaraste dos veces la misma variable. |
| `la variable 'X' no ha sido declarada` | Usaste una variable antes de declararla. |
| `no se puede asignar un valor de tipo Y a la variable de tipo Z` | Tipos incompatibles (ej. asignar texto a una variable `ent`). |
| `división entre cero` | Intentaste dividir por 0. |
