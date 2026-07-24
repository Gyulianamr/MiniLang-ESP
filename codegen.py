# -*- coding: utf-8 -*-
"""
codegen.py
Fases de GENERACIÓN DE CÓDIGO del compilador ESP:

  1. Código intermedio: Código de Tres Direcciones (TAC - Three Address
     Code), una representación textual clásica usada por compiladores
     reales (GCC, LLVM) como paso previo a generar código de máquina.

  2. Código final: un bytecode para una máquina virtual de pila (stack
     machine) propia, similar en espíritu al bytecode de Python o Java.

  3. VirtualMachine: ejecuta el código final generado, para demostrar
     que el código generado es correcto (su salida debe coincidir con
     la del intérprete que recorre el AST directamente).

Estas fases se generan DESPUÉS de que el programa ya pasó léxico,
sintáctico, optimización y semántico/ejecución sin errores — es decir,
se asume un AST ya validado. Por eso codegen no repite validaciones de
tipos: esa responsabilidad es de `interpreter.py`.
"""

from esp_ast import (
    Programa, Declaracion, Asignacion, Si, Ciclo, Veces, Ver, Pedir,
    Numero, Cadena, Booleano, Identificador, OperacionBinaria, OperacionUnaria,
)

_DEFECTO_POR_TIPO = {"ENT": 0, "DEC": 0.0, "TXT": "", "LOG": False}


def _formatear(valor):
    if isinstance(valor, bool):
        return "cierto" if valor else "falso"
    return str(valor)


def _literal_repr(valor):
    if isinstance(valor, bool):
        return "cierto" if valor else "falso"
    if isinstance(valor, str):
        return f'"{valor}"'
    return str(valor)


# ===========================================================================
#  FASE: Código intermedio (Código de Tres Direcciones - TAC)
# ===========================================================================

class GeneradorTAC:
    """
    Recorre el AST y produce una lista de instrucciones de tres
    direcciones (texto), del estilo:  t1 = a + b
    """

    def __init__(self):
        self.instrucciones = []
        self._contador_temp = 0
        self._contador_label = 0

    def generar(self, programa: Programa):
        for instr in programa.instrucciones:
            self._gen_instruccion(instr)
        return self.instrucciones

    # ---------- utilidades ----------

    def _emit(self, linea_texto):
        self.instrucciones.append(linea_texto)

    def _nuevo_temp(self):
        self._contador_temp += 1
        return f"t{self._contador_temp}"

    def _nueva_etiqueta(self):
        self._contador_label += 1
        return f"L{self._contador_label}"

    # ---------- instrucciones ----------

    def _gen_instruccion(self, nodo):
        if isinstance(nodo, Declaracion):
            if nodo.expr is not None:
                lugar = self._gen_expr(nodo.expr)
            else:
                lugar = _literal_repr(_DEFECTO_POR_TIPO[nodo.tipo])
            self._emit(f"{nodo.nombre} = {lugar}")

        elif isinstance(nodo, Asignacion):
            lugar = self._gen_expr(nodo.expr)
            self._emit(f"{nodo.nombre} = {lugar}")

        elif isinstance(nodo, Si):
            lugar_cond = self._gen_expr(nodo.condicion)
            l_else = self._nueva_etiqueta()
            l_fin = self._nueva_etiqueta()
            self._emit(f"if_falso {lugar_cond} goto {l_else if nodo.bloque_sino else l_fin}")
            for i in nodo.bloque_si:
                self._gen_instruccion(i)
            if nodo.bloque_sino is not None:
                self._emit(f"goto {l_fin}")
                self._emit(f"{l_else}:")
                for i in nodo.bloque_sino:
                    self._gen_instruccion(i)
            self._emit(f"{l_fin}:")

        elif isinstance(nodo, Ciclo):
            l_inicio = self._nueva_etiqueta()
            l_fin = self._nueva_etiqueta()
            self._emit(f"{l_inicio}:")
            lugar_cond = self._gen_expr(nodo.condicion)
            self._emit(f"if_falso {lugar_cond} goto {l_fin}")
            for i in nodo.bloque:
                self._gen_instruccion(i)
            self._emit(f"goto {l_inicio}")
            self._emit(f"{l_fin}:")

        elif isinstance(nodo, Veces):
            self._gen_instruccion(nodo.inicializacion)
            l_inicio = self._nueva_etiqueta()
            l_fin = self._nueva_etiqueta()
            self._emit(f"{l_inicio}:")
            lugar_cond = self._gen_expr(nodo.condicion)
            self._emit(f"if_falso {lugar_cond} goto {l_fin}")
            for i in nodo.bloque:
                self._gen_instruccion(i)
            self._gen_instruccion(nodo.actualizacion)
            self._emit(f"goto {l_inicio}")
            self._emit(f"{l_fin}:")

        elif isinstance(nodo, Ver):
            lugar = self._gen_expr(nodo.expr)
            self._emit(f"print {lugar}")

        elif isinstance(nodo, Pedir):
            self._emit(f"read {nodo.nombre}")

    # ---------- expresiones ----------

    def _gen_expr(self, nodo):
        if isinstance(nodo, Numero):
            return _literal_repr(nodo.valor)
        if isinstance(nodo, Cadena):
            return _literal_repr(nodo.valor)
        if isinstance(nodo, Booleano):
            return _literal_repr(nodo.valor)
        if isinstance(nodo, Identificador):
            return nodo.nombre
        if isinstance(nodo, OperacionUnaria):
            lugar = self._gen_expr(nodo.expr)
            temp = self._nuevo_temp()
            self._emit(f"{temp} = {nodo.operador} {lugar}")
            return temp
        if isinstance(nodo, OperacionBinaria):
            lugar_izq = self._gen_expr(nodo.izquierda)
            lugar_der = self._gen_expr(nodo.derecha)
            temp = self._nuevo_temp()
            self._emit(f"{temp} = {lugar_izq} {nodo.operador} {lugar_der}")
            return temp
        raise ValueError(f"Nodo de expresión no soportado en TAC: {nodo}")


# ===========================================================================
#  FASE: Código final (bytecode para máquina virtual de pila)
# ===========================================================================

_MAPA_OPERADORES = {
    "+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV",
    ">": "GT", "<": "LT", ">=": "GE", "<=": "LE",
    "==": "EQ", "!=": "NE", "y": "AND", "o": "OR",
}


class GeneradorBytecode:
    """
    Genera una lista de instrucciones (tuplas) para una máquina virtual
    de pila (stack machine), directamente a partir del AST.
    """

    def __init__(self):
        self.instrucciones = []
        self._contador_label = 0
        self._tipos_declarados = {}  # nombre -> tipo ESP, para 'pedir'

    def generar(self, programa: Programa):
        for instr in programa.instrucciones:
            self._gen_instruccion(instr)
        self.instrucciones.append(("HALT",))
        return self.instrucciones

    def _emit(self, *instr):
        self.instrucciones.append(instr)

    def _nueva_etiqueta(self):
        self._contador_label += 1
        return f"L{self._contador_label}"

    def _gen_instruccion(self, nodo):
        if isinstance(nodo, Declaracion):
            self._tipos_declarados[nodo.nombre] = nodo.tipo
            if nodo.expr is not None:
                self._gen_expr(nodo.expr)
            else:
                self._emit("PUSH_CONST", _DEFECTO_POR_TIPO[nodo.tipo])
            self._emit("STORE", nodo.nombre)

        elif isinstance(nodo, Asignacion):
            self._gen_expr(nodo.expr)
            self._emit("STORE", nodo.nombre)

        elif isinstance(nodo, Si):
            self._gen_expr(nodo.condicion)
            l_else = self._nueva_etiqueta()
            l_fin = self._nueva_etiqueta()
            self._emit("JZ", l_else if nodo.bloque_sino else l_fin)
            for i in nodo.bloque_si:
                self._gen_instruccion(i)
            if nodo.bloque_sino is not None:
                self._emit("JMP", l_fin)
                self._emit("LABEL", l_else)
                for i in nodo.bloque_sino:
                    self._gen_instruccion(i)
            self._emit("LABEL", l_fin)

        elif isinstance(nodo, Ciclo):
            l_inicio = self._nueva_etiqueta()
            l_fin = self._nueva_etiqueta()
            self._emit("LABEL", l_inicio)
            self._gen_expr(nodo.condicion)
            self._emit("JZ", l_fin)
            for i in nodo.bloque:
                self._gen_instruccion(i)
            self._emit("JMP", l_inicio)
            self._emit("LABEL", l_fin)

        elif isinstance(nodo, Veces):
            self._gen_instruccion(nodo.inicializacion)
            l_inicio = self._nueva_etiqueta()
            l_fin = self._nueva_etiqueta()
            self._emit("LABEL", l_inicio)
            self._gen_expr(nodo.condicion)
            self._emit("JZ", l_fin)
            for i in nodo.bloque:
                self._gen_instruccion(i)
            self._gen_instruccion(nodo.actualizacion)
            self._emit("JMP", l_inicio)
            self._emit("LABEL", l_fin)

        elif isinstance(nodo, Ver):
            self._gen_expr(nodo.expr)
            self._emit("PRINT")

        elif isinstance(nodo, Pedir):
            tipo = self._tipos_declarados.get(nodo.nombre, "TXT")
            self._emit("READ", nodo.nombre, tipo)

    def _gen_expr(self, nodo):
        if isinstance(nodo, (Numero, Cadena, Booleano)):
            self._emit("PUSH_CONST", nodo.valor)
        elif isinstance(nodo, Identificador):
            self._emit("LOAD", nodo.nombre)
        elif isinstance(nodo, OperacionUnaria):
            self._gen_expr(nodo.expr)
            self._emit("NOT" if nodo.operador == "neg" else "NEG")
        elif isinstance(nodo, OperacionBinaria):
            self._gen_expr(nodo.izquierda)
            self._gen_expr(nodo.derecha)
            self._emit(_MAPA_OPERADORES[nodo.operador])
        else:
            raise ValueError(f"Nodo de expresión no soportado en bytecode: {nodo}")


def formatear_bytecode(instrucciones):
    """Convierte la lista de tuplas de bytecode a texto legible para la UI."""
    lineas = []
    for instr in instrucciones:
        if instr[0] == "LABEL":
            lineas.append(f"{instr[1]}:")
        elif len(instr) == 1:
            lineas.append(f"    {instr[0]}")
        else:
            args = " ".join(_literal_repr(a) if isinstance(a, (str, int, float, bool)) and instr[0] == "PUSH_CONST" else str(a) for a in instr[1:])
            lineas.append(f"    {instr[0]} {args}")
    return lineas


# ===========================================================================
#  Máquina virtual: ejecuta el código final (bytecode)
# ===========================================================================

class MaquinaVirtual:
    """
    Máquina virtual de pila muy simple que ejecuta el bytecode generado
    por GeneradorBytecode. Sirve para demostrar que el código final
    generado realmente es ejecutable y produce el mismo resultado que
    el intérprete que recorre el AST directamente.
    """

    def __init__(self, entradas_simuladas=None):
        self._entradas = list(entradas_simuladas) if entradas_simuladas else []

    def ejecutar(self, instrucciones):
        etiquetas = {
            instr[1]: idx for idx, instr in enumerate(instrucciones)
            if instr[0] == "LABEL"
        }
        pila = []
        variables = {}
        salida = []
        pc = 0

        while pc < len(instrucciones):
            instr = instrucciones[pc]
            op = instr[0]

            if op == "PUSH_CONST":
                pila.append(instr[1])
            elif op == "LOAD":
                pila.append(variables.get(instr[1]))
            elif op == "STORE":
                variables[instr[1]] = pila.pop()
            elif op in ("ADD", "SUB", "MUL", "DIV", "GT", "LT", "GE", "LE", "EQ", "NE", "AND", "OR"):
                b = pila.pop()
                a = pila.pop()
                pila.append(self._aplicar_binaria(op, a, b))
            elif op == "NOT":
                pila.append(not pila.pop())
            elif op == "NEG":
                pila.append(-pila.pop())
            elif op == "JMP":
                pc = etiquetas[instr[1]]
                continue
            elif op == "JZ":
                valor = pila.pop()
                if not valor:
                    pc = etiquetas[instr[1]]
                    continue
            elif op == "LABEL":
                pass
            elif op == "PRINT":
                salida.append(_formatear(pila.pop()))
            elif op == "READ":
                nombre, tipo = instr[1], instr[2]
                crudo = self._entradas.pop(0) if self._entradas else input(f"{nombre}: ")
                if tipo == "ENT":
                    valor = int(str(crudo).strip())
                elif tipo == "DEC":
                    valor = float(str(crudo).strip())
                elif tipo == "LOG":
                    valor = str(crudo).strip().lower() in ("cierto", "true", "1")
                else:
                    valor = str(crudo)
                variables[nombre] = valor
            elif op == "HALT":
                break

            pc += 1

        return salida

    @staticmethod
    def _aplicar_binaria(op, a, b):
        if op == "ADD":
            if isinstance(a, str) or isinstance(b, str):
                return _formatear(a) + _formatear(b)
            return a + b
        if op == "SUB":
            return a - b
        if op == "MUL":
            return a * b
        if op == "DIV":
            return a / b
        if op == "GT":
            return a > b
        if op == "LT":
            return a < b
        if op == "GE":
            return a >= b
        if op == "LE":
            return a <= b
        if op == "EQ":
            return a == b
        if op == "NE":
            return a != b
        if op == "AND":
            return bool(a) and bool(b)
        if op == "OR":
            return bool(a) or bool(b)
        raise ValueError(f"Operador de bytecode no soportado: {op}")


if __name__ == "__main__":
    from lexer import tokenizar
    from esp_parser import Parser
    from optimizer import Optimizador

    ejemplo = '''
    inicio() {
        ent edad = 20;
        ent contador = 0;
        ciclo (contador < 3) {
            ver("Valor: " + contador);
            contador = contador + 1;
        }
        si (edad > 18) {
            ver("Mayor de edad");
        } sino {
            ver("Menor de edad");
        }
    }
    '''
    tokens = tokenizar(ejemplo)
    ast = Parser(tokens).parse()
    ast, _ = Optimizador().optimizar(ast)

    print("=== CÓDIGO INTERMEDIO (TAC) ===")
    tac = GeneradorTAC().generar(ast)
    for linea in tac:
        print(" ", linea)

    print("\n=== CÓDIGO FINAL (bytecode) ===")
    bc = GeneradorBytecode().generar(ast)
    for linea in formatear_bytecode(bc):
        print(linea)

    print("\n=== SALIDA DE LA MÁQUINA VIRTUAL ===")
    vm = MaquinaVirtual()
    for linea in vm.ejecutar(bc):
        print(linea)
