# -*- coding: utf-8 -*-
"""
interpreter.py

Tabla de símbolos, validación de tipos (análisis semántico) y
ejecución del lenguaje ESP, a partir del AST que entrega esp_parser.py.

Este archivo hace dos cosas a la vez:
1. Semántico: revisa que las operaciones tengan sentido de tipos
   (ej. no sumar un texto con un booleano, no asignar un 'txt' a
   una variable 'ent').
2. Ejecución: si el análisis semántico pasa, corre de verdad las
   instrucciones y produce la salida del programa (lo que imprime
   ver()).
"""

from esp_ast import (
    Programa, Declaracion, Asignacion, Si, Ciclo, Veces, Ver, Pedir,
    Numero, Cadena, Booleano, Identificador, OperacionBinaria, OperacionUnaria,
)

# Traduce los tipos internos (en mayúsculas, como los usa el parser)
# a la palabra que el usuario realmente escribió en su código, para
# que los mensajes de error se lean en el mismo lenguaje ESP.
NOMBRE_TIPO = {"ENT": "ent", "DEC": "dec", "TXT": "txt", "LOG": "log"}


class SemanticErrorESP(Exception):
    """
    Error semántico: la sintaxis está bien, pero se viola una regla
    de tipos del lenguaje (ej. mezclar tipos incompatibles, usar una
    variable no declarada, etc.)
    """

    def __init__(self, mensaje, linea):
        self.mensaje = mensaje
        self.linea = linea
        super().__init__(f"Error semántico (línea {linea}): {mensaje}")


class RuntimeErrorESP(Exception):
    """
    Error que solo puede detectarse mientras el programa corre, no
    antes (ej. división entre cero, o un ciclo que nunca termina).
    """

    def __init__(self, mensaje, linea):
        self.mensaje = mensaje
        self.linea = linea
        super().__init__(f"Error en ejecución (línea {linea}): {mensaje}")


class SymbolTable:
    """
    Guarda todas las variables declaradas durante la ejecución:
    su nombre, tipo, valor actual y en qué línea se declararon.
    También se usa para mostrar la tabla de símbolos en la interfaz.
    """

    def __init__(self):
        self._tabla = {}
        self.historial = []  # orden de declaración, para mostrarlo en la UI

    def declarar(self, nombre, tipo, valor, linea):
        # No se permite declarar la misma variable dos veces: si ya
        # existe, es un error semántico (no un simple sobreescribir).
        if nombre in self._tabla:
            raise SemanticErrorESP(
                f"la variable '{nombre}' ya fue declarada anteriormente "
                f"(línea {self._tabla[nombre]['linea']})",
                linea,
            )
        self._tabla[nombre] = {"tipo": tipo, "valor": valor, "linea": linea}
        self.historial.append(nombre)

    def asignar(self, nombre, valor, linea):
        # A diferencia de declarar(), aquí la variable SÍ debe existir
        # ya (se está cambiando su valor, no creándola).
        if nombre not in self._tabla:
            raise SemanticErrorESP(f"la variable '{nombre}' no ha sido declarada", linea)
        self._tabla[nombre]["valor"] = valor

    def obtener(self, nombre, linea):
        if nombre not in self._tabla:
            raise SemanticErrorESP(f"la variable '{nombre}' no ha sido declarada", linea)
        return self._tabla[nombre]

    def tipo_de(self, nombre, linea):
        return self.obtener(nombre, linea)["tipo"]

    def valor_de(self, nombre, linea):
        return self.obtener(nombre, linea)["valor"]

    def como_lista(self):
        # Convierte la tabla interna (un diccionario) en una lista de
        # filas, en el orden en que se declararon las variables, para
        # que se pueda mostrar como tabla en la interfaz.
        filas = []
        for nombre in self.historial:
            info = self._tabla[nombre]
            filas.append({
                "Variable": nombre,
                "Tipo": NOMBRE_TIPO.get(info["tipo"], info["tipo"]),
                "Valor": info["valor"],
                "Línea declarada": info["linea"],
            })
        return filas


def _tipo_valor(valor):
    """
    Dado un valor de Python ya calculado (ej. 20, "Ana", True),
    deduce a qué tipo ESP corresponde. Esto es lo que le permite al
    intérprete comparar "lo que se está intentando guardar" contra
    "lo que la variable espera".

    El orden de los isinstance() importa: en Python, bool es
    subclase de int, así que hay que revisar bool ANTES que int,
    o "True" terminaría clasificado como entero en vez de lógico.
    """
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
    # Cómo se muestra cada valor cuando se imprime con ver() o se
    # concatena con "+". Los booleanos de Python (True/False) se
    # muestran con las palabras del lenguaje ESP (cierto/falso), para
    # que la salida se vea coherente con la sintaxis que el usuario
    # escribió.
    if isinstance(valor, bool):
        return "cierto" if valor else "falso"
    return str(valor)


class Interpreter:
    """
    Recorre el AST recursivamente. Por cada tipo de nodo hay un
    método _exec_xxx (para instrucciones) o se resuelve dentro de
    _evaluar (para expresiones). Mantiene su propia tabla de símbolos
    y una lista de salida con todo lo que se imprimió con ver().
    """

    def __init__(self, entradas_simuladas=None):
        self.tabla = SymbolTable()
        self.salida = []
        # Cuando se corre desde Streamlit no hay una consola real para
        # pedir datos con input(), así que se puede pasar de antemano
        # una lista de valores que van "entrando" en cada pedir(...).
        self._entradas = list(entradas_simuladas) if entradas_simuladas else []

    # ---------- API pública ----------

    def ejecutar(self, programa: Programa):
        for instr in programa.instrucciones:
            self._ejecutar_instruccion(instr)
        return self.salida

    # ---------- instrucciones ----------

    def _ejecutar_instruccion(self, nodo):
        # Despacho simple según el tipo de nodo: cada tipo de
        # instrucción del AST tiene su propio método de ejecución.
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
        if nodo.expr is not None:
            # Si trae valor inicial, se evalúa la expresión y se
            # valida que su tipo calce con el tipo declarado.
            valor = self._evaluar(nodo.expr)
            self._validar_asignacion(nodo.tipo, valor, nodo.linea, nodo.nombre)
        else:
            # Sin valor inicial ("ent edad;"), se usa un valor por
            # defecto según el tipo, para que la variable no quede
            # sin ningún valor utilizable.
            valor = {"ENT": 0, "DEC": 0.0, "TXT": "", "LOG": False}[nodo.tipo]
        self.tabla.declarar(nodo.nombre, nodo.tipo, valor, nodo.linea)

    def _exec_asignacion(self, nodo: Asignacion):
        tipo_declarado = self.tabla.tipo_de(nodo.nombre, nodo.linea)
        valor = self._evaluar(nodo.expr)
        self._validar_asignacion(tipo_declarado, valor, nodo.linea, nodo.nombre)
        self.tabla.asignar(nodo.nombre, valor, nodo.linea)

    def _exec_si(self, nodo: Si):
        condicion = self._evaluar(nodo.condicion)
        self._validar_tipo_logico(condicion, nodo.linea)  # la condición debe ser 'log'
        if condicion:
            for instr in nodo.bloque_si:
                self._ejecutar_instruccion(instr)
        elif nodo.bloque_sino is not None:
            for instr in nodo.bloque_sino:
                self._ejecutar_instruccion(instr)

    def _exec_ciclo(self, nodo: Ciclo):
        # Límite de seguridad: si el usuario escribe una condición
        # que nunca se vuelve falsa, esto evita que el programa se
        # quede colgado para siempre.
        MAX_ITERACIONES = 100000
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
                raise RuntimeErrorESP("se alcanzó el límite de iteraciones de 'ciclo'", nodo.linea)

    def _exec_veces(self, nodo: Veces):
        MAX_ITERACIONES = 100000
        # La inicialización se ejecuta una sola vez, antes de entrar
        # al ciclo (declara o asigna la variable de control, ej. i).
        self._ejecutar_instruccion(nodo.inicializacion)
        contador = 0
        while True:
            condicion = self._evaluar(nodo.condicion)
            self._validar_tipo_logico(condicion, nodo.linea)
            if not condicion:
                break
            for instr in nodo.bloque:
                self._ejecutar_instruccion(instr)
            # La actualización (ej. i = i + 1) se hace al final de
            # cada vuelta, después del cuerpo del ciclo.
            self._exec_asignacion(nodo.actualizacion)
            contador += 1
            if contador > MAX_ITERACIONES:
                raise RuntimeErrorESP("se alcanzó el límite de iteraciones de 'veces'", nodo.linea)

    def _exec_ver(self, nodo: Ver):
        valor = self._evaluar(nodo.expr)
        self.salida.append(_formatear(valor))

    def _exec_pedir(self, nodo: Pedir):
        # La variable ya debe existir (se declaró antes con "ent edad;",
        # por ejemplo); pedir() solo le asigna el valor que ingresa
        # el usuario, convertido al tipo con el que se declaró.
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
            # Si el usuario escribe algo que no se puede convertir
            # (ej. "abc" para una variable 'ent'), se reporta como
            # error semántico, no como un crash del programa.
            raise SemanticErrorESP(
                f"el valor ingresado para '{nodo.nombre}' no es compatible "
                f"con el tipo '{NOMBRE_TIPO[tipo_declarado]}'",
                nodo.linea,
            )

        self.tabla.asignar(nodo.nombre, valor, nodo.linea)

    # ---------- validación de tipos ----------

    def _validar_asignacion(self, tipo_declarado, valor, linea, nombre):
        """
        Reglas de compatibilidad al guardar un valor en una variable:

        - Regla general: el tipo del valor debe ser exactamente igual
          al tipo declarado (un 'txt' solo admite 'txt', un 'log'
          solo admite 'log', etc).

        - Única excepción: se permite guardar un 'ent' en una
          variable 'dec' (ampliación numérica), porque un entero
          siempre se puede representar como decimal sin perder
          información (20 -> 20.0). Al revés no se permite, porque
          un 'dec' sí puede perder información al forzarlo a 'ent'
          (85.5 -> 85 trunca la parte decimal).
        """
        tipo_valor = _tipo_valor(valor)

        if tipo_declarado == "DEC" and tipo_valor == "ENT":
            return
        if tipo_declarado == tipo_valor:
            return

        raise SemanticErrorESP(
            f"no se puede asignar un valor de tipo '{NOMBRE_TIPO[tipo_valor]}' "
            f"a la variable '{nombre}' de tipo '{NOMBRE_TIPO[tipo_declarado]}'",
            linea,
        )

    def _validar_tipo_logico(self, valor, linea):
        # Las condiciones de si/ciclo/veces deben resultar en un
        # valor lógico (true/false); no se permite, por ejemplo,
        # poner directamente un número como condición.
        if not isinstance(valor, bool):
            raise SemanticErrorESP(
                f"se esperaba una expresión de tipo 'log' en la condición, "
                f"se obtuvo '{NOMBRE_TIPO[_tipo_valor(valor)]}'",
                linea,
            )

    # ---------- evaluación de expresiones ----------

    def _evaluar(self, nodo):
        # Igual que _ejecutar_instruccion, pero para nodos de
        # expresión: cada tipo de nodo sabe cómo convertirse en un
        # valor concreto de Python.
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
                raise SemanticErrorESP("el operador '-' unario requiere un valor numérico (ent/dec)", nodo.linea)
            return -valor
        raise RuntimeErrorESP(f"operador unario no soportado: {nodo.operador}", nodo.linea)

    def _evaluar_binaria(self, nodo: OperacionBinaria):
        op = nodo.operador
        izq = self._evaluar(nodo.izquierda)

        # 'y' / 'o' se evalúan con corto-circuito: si el resultado ya
        # queda decidido con el lado izquierdo, ni siquiera se evalúa
        # el lado derecho. Además de ser más eficiente, esto es lo
        # que permite escribir condiciones seguras como
        # "x != 0 y (10 / x) > 1" sin que la división se ejecute
        # cuando x ya es 0.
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

        # Para el resto de operadores sí hace falta el valor de
        # ambos lados antes de decidir nada.
        der = self._evaluar(nodo.derecha)
        tipo_izq, tipo_der = _tipo_valor(izq), _tipo_valor(der)
        numericos = {"ENT", "DEC"}

        if op == "+":
            # "+" tiene doble uso: suma numérica o concatenación de
            # texto. Si cualquiera de los dos lados es texto, el
            # resultado es concatenación (y el otro lado se formatea
            # a texto automáticamente, ej. "Contador: " + 3).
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
                raise SemanticErrorESP(f"el operador '{op}' requiere operandos numéricos (ent/dec)", nodo.linea)
            return {">": izq > der, "<": izq < der, ">=": izq >= der, "<=": izq <= der}[op]

        if op in ("==", "!="):
            # No se permite comparar tipos distintos entre sí (ej.
            # comparar un número contra un texto no tiene sentido y
            # se marca como error, en vez de simplemente dar "falso").
            if tipo_izq != tipo_der:
                raise SemanticErrorESP(
                    f"no se pueden comparar tipos distintos "
                    f"('{NOMBRE_TIPO[tipo_izq]}' y '{NOMBRE_TIPO[tipo_der]}')",
                    nodo.linea,
                )
            return (izq == der) if op == "==" else (izq != der)

        raise RuntimeErrorESP(f"operador no soportado: {op}", nodo.linea)