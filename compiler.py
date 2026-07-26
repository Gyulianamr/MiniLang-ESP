
# -*- coding: utf-8 -*-
"""
compiler.py
Orquesta las fases del mini compilador ESP:
    1. Léxico             (lexer.py)
    2. Sintáctico          (esp_parser.py)
    3. Semántico + Ejecución (interpreter.py)
    4. Código intermedio   (codegen.py - TAC)
    5. Optimización        (optimizer.py - plegado de constantes, sobre el AST)
    6. Código final         (codegen.py - bytecode) + verificación con VM
 
Expone una única función `compilar()` que devuelve un resultado uniforme,
fácil de consumir tanto desde consola como desde la app de Streamlit.
"""
 
from lexer import tokenizar, LexError
from esp_parser import Parser, SyntaxErrorESP
from optimizer import Optimizador
from interpreter import Interpreter, SemanticErrorESP, RuntimeErrorESP
from codegen import GeneradorTAC, GeneradorBytecode, MaquinaVirtual, formatear_bytecode
 
 
class ResultadoCompilacion:
    def __init__(self):
        self.tokens = []
        self.ast = None             # nodo Programa (AST), para visualización en árbol
        self.tabla_simbolos = []
        self.salida = []
        self.errores = []          # lista de dicts: {"fase", "mensaje", "linea"}
        self.optimizaciones = []   # lista de dicts: {"linea", "antes", "despues"}
        self.codigo_intermedio = []  # líneas de código de 3 direcciones (TAC), SIN optimizar
        self.codigo_final = []       # líneas de bytecode legible, YA optimizado
        self.salida_vm = []          # salida producida por la máquina virtual
        self.vm_coincide = None      # True/False/None: si la VM coincide con el intérprete
        self.exito = False
        self.fase_alcanzada = ""   # 'lexico' | 'sintactico' | 'semantico/ejecucion' | 'completo'
 
    def agregar_error(self, fase, mensaje, linea):
        self.errores.append({"fase": fase, "mensaje": mensaje, "linea": linea})
 
 
def compilar(codigo_fuente, entradas_simuladas=None):
    """
    Ejecuta el pipeline completo del compilador ESP, en este orden:
 
        Léxico -> Sintáctico -> Semántico/Ejecución
               -> Código intermedio (TAC, sin optimizar)
               -> Optimización (plegado de constantes sobre el AST)
               -> Código final (bytecode ya optimizado) -> verificación con VM
 
    Nota de diseño: el código intermedio se genera ANTES de optimizar, para
    poder comparar el TAC "en bruto" contra el árbol ya optimizado que se
    usa para el código final — así se ve el efecto real de la optimización.
 
    `entradas_simuladas`: lista opcional de strings para resolver las
    instrucciones 'pedir(...)' sin necesidad de stdin (útil en Streamlit).
 
    Nota importante: las fases 4 y 6 (TAC y código final) son posteriores
    a un `resultado.exito = True`, así que un fallo ahí NO cambia
    `resultado.exito` a False (la ejecución del programa ya fue correcta).
    En vez de tragarse la excepción en silencio, se registra en
    `resultado.errores` para que sea visible en la interfaz.
    """
    resultado = ResultadoCompilacion()
    entradas_simuladas = entradas_simuladas or []
 
    # ---------- Fase 1: análisis léxico ----------
    try:
        tokens = tokenizar(codigo_fuente)
        resultado.tokens = [t.to_dict() for t in tokens]
    except LexError as e:
        resultado.agregar_error("Léxico", e.mensaje, e.linea)
        resultado.fase_alcanzada = "léxico"
        return resultado
 
    # ---------- Fase 2: análisis sintáctico ----------
    try:
        parser = Parser(tokens)
        programa = parser.parse()
        resultado.ast = programa  # árbol tal como lo entrega el parser
    except SyntaxErrorESP as e:
        resultado.agregar_error("Sintáctico", e.mensaje, e.linea)
        resultado.fase_alcanzada = "sintáctico"
        return resultado
 
    # ---------- Fase 3: semántico + ejecución (modo intérprete) ----------
    # Se ejecuta sobre el AST tal como lo entregó el parser (todavía sin optimizar).
    interprete = Interpreter(entradas_simuladas=list(entradas_simuladas))
    try:
        salida = interprete.ejecutar(programa)
        resultado.salida = salida
        resultado.tabla_simbolos = interprete.tabla.como_lista()
        resultado.exito = True
        resultado.fase_alcanzada = "completo"
    except SemanticErrorESP as e:
        resultado.agregar_error("Semántico", e.mensaje, e.linea)
        resultado.salida = interprete.salida
        resultado.tabla_simbolos = interprete.tabla.como_lista()
        resultado.fase_alcanzada = "semántico"
        return resultado
    except RuntimeErrorESP as e:
        resultado.agregar_error("Ejecución", e.mensaje, e.linea)
        resultado.salida = interprete.salida
        resultado.tabla_simbolos = interprete.tabla.como_lista()
        resultado.fase_alcanzada = "ejecución"
        return resultado
 
    # ---------- Fase 4: código intermedio (TAC), SIN optimizar todavía ----------
    try:
        resultado.codigo_intermedio = GeneradorTAC().generar(programa)
    except Exception as e:
        resultado.codigo_intermedio = []
        resultado.agregar_error(
            "Código Intermedio (TAC)",
            f"{e.__class__.__name__}: {e}",
            "",
        )
 
    # ---------- Fase 5: optimización (plegado de constantes sobre el AST) ----------
    # Ocurre DESPUÉS de generar el código intermedio, tal como en un
    # compilador clásico (se optimiza la representación intermedia/el AST
    # antes de bajar a código final).
    try:
        optimizador = Optimizador()
        programa_optimizado, cambios = optimizador.optimizar(programa)
        resultado.optimizaciones = cambios
        resultado.ast = programa_optimizado  # árbol final, ya con optimizaciones aplicadas
    except Exception as e:
        programa_optimizado = programa  # seguimos con el AST sin optimizar
        resultado.optimizaciones = []
        resultado.agregar_error(
            "Optimización",
            f"{e.__class__.__name__}: {e}",
            "",
        )
 
    # ---------- Fase 6: código final (bytecode YA optimizado) + verificación con VM ----------
    try:
        bytecode = GeneradorBytecode().generar(programa_optimizado)
        resultado.codigo_final = formatear_bytecode(bytecode)
        vm = MaquinaVirtual(entradas_simuladas=list(entradas_simuladas))
        resultado.salida_vm = vm.ejecutar(bytecode)
        resultado.vm_coincide = (resultado.salida_vm == resultado.salida)
    except Exception as e:
        resultado.codigo_final = []
        resultado.salida_vm = []
        resultado.vm_coincide = None
        resultado.agregar_error(
            "Código Final / VM",
            f"{e.__class__.__name__}: {e}",
            "",
        )
 
    return resultado
 
 
if __name__ == "__main__":
    ejemplo = '''
    inicio() {
        ent edad = 20;
        dec promedio = 85.5;
        txt nombre = "Ana";
 
        si (edad > 18 y edad < 65) {
            ver("Usuario válido");
        } sino {
            ver("Edad fuera de rango");
        }
 
        ent contador = 0;
        ciclo (contador < 5) {
            ver("Valor: " + contador);
            contador = contador + 1;
        }
 
        veces (ent i = 0; i < 3; i = i + 1) {
            ver("Iteración veces: " + i);
        }
 
        ent resultado_fijo = 2 + 3 * 4;
    }
    '''
    r = compilar(ejemplo)
    print("=== TOKENS ===")
    for t in r.tokens:
        print(t)
    print("\n=== TABLA DE SÍMBOLOS ===")
    for s in r.tabla_simbolos:
        print(s)
    print("\n=== SALIDA ===")
    for linea in r.salida:
        print(linea)
    print("\n=== ERRORES ===")
    for e in r.errores:
        print(e)
    print("\n=== CÓDIGO INTERMEDIO (TAC, sin optimizar) ===")
    for linea in r.codigo_intermedio:
        print(" ", linea)
    print("\n=== OPTIMIZACIONES APLICADAS (después del TAC) ===")
    for o in r.optimizaciones:
        print(o)
    print("\n=== CÓDIGO FINAL (bytecode, ya optimizado) ===")
    for linea in r.codigo_final:
        print(linea)
    print("\n=== VERIFICACIÓN CON LA VM ===")
    print("Salida VM:", r.salida_vm)
    print("¿Coincide con el intérprete?:", r.vm_coincide)
    print("\nÉxito:", r.exito, "| Fase alcanzada:", r.fase_alcanzada)