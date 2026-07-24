# -*- coding: utf-8 -*-
"""
interpreter.py
Tabla de símbolos, gestión (validación) de tipos y ejecución del
lenguaje ESP a partir del AST generado por esp_parser.py.
"""

from esp_ast import (
    Programa, Declaracion, Asignacion, Si, Ciclo, Veces, Ver, Pedir,
    Numero, Cadena, Booleano, Identificador, OperacionBinaria, OperacionUnaria,
)

NOMBRE_TIPO = {"ENT": "ent", "DEC": "dec", "TXT": "txt", "LOG": "log"}


class SemanticErrorESP(Exception):
    """Error semántico: violación de las reglas de tipos del lenguaje ESP."""

    def __init__(self, mensaje, linea):
        self.mensaje = mensaje
        self.linea = linea
        super().__init__(f"Error semántico (línea {linea}): {mensaje}")


class RuntimeErrorESP(Exception):
    """Error en tiempo de ejecución (ej. división por cero)."""

    def __init__(self, mensaje, linea):
        self.mensaje = mensaje
        self.linea = linea
        super().__init__(f"Error en ejecución (línea {linea}): {mensaje}")


class SymbolTable:
    """
    Tabla de símbolos del compilador ESP.
    Guarda, por cada variable: nombre, tipo, valor y línea de declaración.
    """

    def __init__(self):
        self._tabla = {}
        self.historial = []  # para mostrar en la UI el orden de declaración

    def declarar(self, nombre, tipo, valor, linea):
        if nombre in self._tabla:
            raise SemanticErrorESP(
                f"la variable '{nombre}' ya fue declarada anteriormente "
                f"(línea {self._tabla[nombre]['linea']})",
                linea,
            )
        self._tabla[nombre] = {"tipo": tipo, "valor": valor, "linea": linea}
        self.historial.append(nombre)

    def asignar(self, nombre, valor, linea):
        if nombre not in self._tabla:
            raise SemanticErrorESP(
                f"la variable '{nombre}' no ha sido declarada", linea
            )
        self._tabla[nombre]["valor"] = valor

    def obtener(self, nombre, linea):
        if nombre not in self._tabla:
            raise SemanticErrorESP(
                f"la variable '{nombre}' no ha sido declarada", linea
            )
        return self._tabla[nombre]

    def tipo_de(self, nombre, linea):
        return self.obtener(nombre, linea)["tipo"]

    def valor_de(self, nombre, linea):
        return self.obtener(nombre, linea)["valor"]

    def como_lista(self):
        """Para mostrar la tabla de símbolos en la interfaz."""
        filas = []
        for nombre in self.historial:
            info = self._tabla[nombre]
            filas.append(
                {
                    "Variable": nombre,
                    "Tipo": NOMBRE_TIPO.get(info["tipo"], info["tipo"]),
                    "Valor": info["valor"],
                    "Línea declarada": info["linea"],
                }
            )
        return filas


def _tipo_valor(valor):
    """Deduce el tipo ESP de un valor Python en tiempo de ejecución."""
    if isinstance(valor, bool):
        return "LOG"
    if isinstance(valor, int):
        return "ENT"
    if isinstance(valor, float):
        return "DEC"
    if isinstance(valor, str):
        return "TXT"
    raise RuntimeErrorESP(f"valor de tipo desconocido: {valor!r}", 0)


def _formatear(valor):
    if isinstance(valor, bool):
        return "cierto" if valor else "falso"
    return str(valor)


class Interpreter:
    """
    Ejecuta el AST del lenguaje ESP.
    Aplica las reglas semánticas (gestión de tipos) durante la ejecución
    y mantiene la tabla de símbolos actualizada.
    """

    def __init__(self, entradas_simuladas=None):
        self.tabla = SymbolTable()
        self.salida = []  # líneas producidas por 'ver'
        # cola de valores para 'pedir' (usada en modo Streamlit / pruebas)
        self._entradas = list(entradas_simuladas) if entradas_simuladas else []

    # ---------- API pública ----------

    def ejecutar(self, programa: Programa):
        for instr in programa.instrucciones:
            self._ejecutar_instruccion(instr)
        return self.salida

    # ---------- instrucciones ----------

    def _ejecutar_instruccion(self, nodo):
        if isinstance(nodo, Declaracion):
            self._exec_declaracion(nodo)
        elif isinstance(nodo, Asignacion):
            self._exec_asignacion(nodo)
        elif isinstance(nodo, Si):
            self._exec_si(nodo)
        elif isinstance(nodo, Ciclo):
            self._exec_ciclo(nodo)
        elif isinstance(nodo, Veces):
            self._exec_veces(nodo)
        elif isinstance(nodo, Ver):
            self._exec_ver(nodo)
        elif isinstance(nodo, Pedir):
            self._exec_pedir(nodo)
        else:
            raise RuntimeErrorESP(f"instrucción no soportada: {nodo}", getattr(nodo, "linea", 0))

    def _exec_declaracion(self, nodo: Declaracion):
        valor = None
        if nodo.expr is not None:
            valor = self._evaluar(nodo.expr)
            self._validar_asignacion(nodo.tipo, valor, nodo.linea, nodo.nombre)
        else:
            valor = {"ENT": 0, "DEC": 0.0, "TXT": "", "LOG": False}[nodo.tipo]
        self.tabla.declarar(nodo.nombre, nodo.tipo, valor, nodo.linea)

    def _exec_asignacion(self, nodo: Asignacion):
        tipo_declarado = self.tabla.tipo_de(nodo.nombre, nodo.linea)
        valor = self._evaluar(nodo.expr)
        self._validar_asignacion(tipo_declarado, valor, nodo.linea, nodo.nombre)
        self.tabla.asignar(nodo.nombre, valor, nodo.linea)

    def _exec_si(self, nodo: Si):
        condicion = self._evaluar(nodo.condicion)
        self._validar_tipo_logico(condicion, nodo.linea)
        if condicion:
            for instr in nodo.bloque_si:
                self._ejecutar_instruccion(instr)
        elif nodo.bloque_sino is not None:
            for instr in nodo.bloque_sino:
                self._ejecutar_instruccion(instr)

    def _exec_ciclo(self, nodo: Ciclo):
        MAX_ITERACIONES = 100000  # protección contra ciclos infinitos
        contador = 0
        while True:
            condicion = self._evaluar(nodo.condicion)
            self._validar_tipo_logico(condicion, nodo.linea)
            if not condicion:
                break
            for instr in nodo.bloque:
                self._ejecutar_instruccion(instr)
            contador += 1
            if contador > MAX_ITERACIONES:
                raise RuntimeErrorESP(
                    "se alcanzó el límite de iteraciones de 'ciclo' "
                    "(posible ciclo infinito)",
                    nodo.linea,
                )

    def _exec_veces(self, nodo: Veces):
        MAX_ITERACIONES = 100000
        self._ejecutar_instruccion(nodo.inicializacion)
        contador = 0
        while True:
            condicion = self._evaluar(nodo.condicion)
            self._validar_tipo_logico(condicion, nodo.linea)
            if not condicion:
                break
            for instr in nodo.bloque:
                self._ejecutar_instruccion(instr)
            self._exec_asignacion(nodo.actualizacion)
            contador += 1
            if contador > MAX_ITERACIONES:
                raise RuntimeErrorESP(
                    "se alcanzó el límite de iteraciones de 'veces' "
                    "(posible ciclo infinito)",
                    nodo.linea,
                )

    def _exec_ver(self, nodo: Ver):
        valor = self._evaluar(nodo.expr)
        self.salida.append(_formatear(valor))

    def _exec_pedir(self, nodo: Pedir):
        tipo_declarado = self.tabla.tipo_de(nodo.nombre, nodo.linea)
        if self._entradas:
            crudo = self._entradas.pop(0)
        else:
            crudo = input(f"Ingrese valor para '{nodo.nombre}': ")

        try:
            if tipo_declarado == "ENT":
                valor = int(str(crudo).strip())
            elif tipo_declarado == "DEC":
                valor = float(str(crudo).strip())
            elif tipo_declarado == "LOG":
                valor = str(crudo).strip().lower() in ("cierto", "true", "1")
            else:
                valor = str(crudo)
        except ValueError:
            raise SemanticErrorESP(
                f"el valor ingresado para '{nodo.nombre}' no es compatible "
                f"con el tipo '{NOMBRE_TIPO[tipo_declarado]}'",
                nodo.linea,
            )

        self.tabla.asignar(nodo.nombre, valor, nodo.linea)

    # ---------- validación de tipos (gestión de tipos) ----------

    def _validar_asignacion(self, tipo_declarado, valor, linea, nombre):
        tipo_valor = _tipo_valor(valor)

        if tipo_declarado == "DEC" and tipo_valor == "ENT":
            return  # se permite ampliar ent -> dec
        if tipo_declarado == tipo_valor:
            return

        raise SemanticErrorESP(
            f"no se puede asignar un valor de tipo '{NOMBRE_TIPO[tipo_valor]}' "
            f"a la variable '{nombre}' de tipo '{NOMBRE_TIPO[tipo_declarado]}'",
            linea,
        )

    def _validar_tipo_logico(self, valor, linea):
        if not isinstance(valor, bool):
            raise SemanticErrorESP(
                f"se esperaba una expresión de tipo 'log' en la condición, "
                f"se obtuvo '{NOMBRE_TIPO[_tipo_valor(valor)]}'",
                linea,
            )

    # ---------- evaluación de expresiones ----------

    def _evaluar(self, nodo):
        if isinstance(nodo, Numero):
            return nodo.valor
        if isinstance(nodo, Cadena):
            return nodo.valor
        if isinstance(nodo, Booleano):
            return nodo.valor
        if isinstance(nodo, Identificador):
            return self.tabla.valor_de(nodo.nombre, nodo.linea)
        if isinstance(nodo, OperacionUnaria):
            return self._evaluar_unaria(nodo)
        if isinstance(nodo, OperacionBinaria):
            return self._evaluar_binaria(nodo)
        raise RuntimeErrorESP(f"expresión no soportada: {nodo}", getattr(nodo, "linea", 0))

    def _evaluar_unaria(self, nodo: OperacionUnaria):
        valor = self._evaluar(nodo.expr)
        if nodo.operador == "neg":
            self._validar_tipo_logico(valor, nodo.linea)
            return not valor
        if nodo.operador == "-":
            if _tipo_valor(valor) not in ("ENT", "DEC"):
                raise SemanticErrorESP(
                    "el operador '-' unario requiere un valor numérico (ent/dec)",
                    nodo.linea,
                )
            return -valor
        raise RuntimeErrorESP(f"operador unario no soportado: {nodo.operador}", nodo.linea)

    def _evaluar_binaria(self, nodo: OperacionBinaria):
        op = nodo.operador
        izq = self._evaluar(nodo.izquierda)

        # cortocircuito para 'y' / 'o'
        if op == "y":
            self._validar_tipo_logico(izq, nodo.linea)
            if not izq:
                return False
            der = self._evaluar(nodo.derecha)
            self._validar_tipo_logico(der, nodo.linea)
            return der
        if op == "o":
            self._validar_tipo_logico(izq, nodo.linea)
            if izq:
                return True
            der = self._evaluar(nodo.derecha)
            self._validar_tipo_logico(der, nodo.linea)
            return der

        der = self._evaluar(nodo.derecha)
        tipo_izq, tipo_der = _tipo_valor(izq), _tipo_valor(der)
        numericos = {"ENT", "DEC"}

        if op == "+":
            # concatenación de texto si alguno de los dos es 'txt'
            if tipo_izq == "TXT" or tipo_der == "TXT":
                return _formatear(izq) + _formatear(der)
            if tipo_izq in numericos and tipo_der in numericos:
                return izq + der
            raise SemanticErrorESP(
                f"el operador '+' no admite operandos de tipo "
                f"'{NOMBRE_TIPO[tipo_izq]}' y '{NOMBRE_TIPO[tipo_der]}'",
                nodo.linea,
            )

        if op in ("-", "*", "/"):
            if tipo_izq not in numericos or tipo_der not in numericos:
                raise SemanticErrorESP(
                    f"el operador '{op}' requiere operandos numéricos "
                    f"(ent/dec), se recibió '{NOMBRE_TIPO[tipo_izq]}' y "
                    f"'{NOMBRE_TIPO[tipo_der]}'",
                    nodo.linea,
                )
            if op == "/":
                if der == 0:
                    raise RuntimeErrorESP("división entre cero", nodo.linea)
                return izq / der
            return izq - der if op == "-" else izq * der

        if op in (">", "<", ">=", "<="):
            if tipo_izq not in numericos or tipo_der not in numericos:
                raise SemanticErrorESP(
                    f"el operador '{op}' requiere operandos numéricos (ent/dec)",
                    nodo.linea,
                )
            return {
                ">": izq > der, "<": izq < der,
                ">=": izq >= der, "<=": izq <= der,
            }[op]

        if op in ("==", "!="):
            if tipo_izq != tipo_der:
                raise SemanticErrorESP(
                    f"no se pueden comparar tipos distintos "
                    f"('{NOMBRE_TIPO[tipo_izq]}' y '{NOMBRE_TIPO[tipo_der]}')",
                    nodo.linea,
                )
            return (izq == der) if op == "==" else (izq != der)

        raise RuntimeErrorESP(f"operador no soportado: {op}", nodo.linea)
