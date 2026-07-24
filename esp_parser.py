# -*- coding: utf-8 -*-
"""
esp_parser.py
Analizador sintáctico (parser) del lenguaje ESP.

Implementado como un parser recursivo descendente: cada regla de la
gramática es una función. Recibe la lista de tokens del lexer y produce
un Árbol de Sintaxis Abstracta (AST).

Gramática (simplificada, notación tipo BNF):

    programa      -> 'inicio' '(' ')' bloque
    bloque        -> '{' instruccion* '}'
    instruccion   -> declaracion | asignacion | si_stmt | ciclo_stmt
                    | veces_stmt | ver_stmt | pedir_stmt
    declaracion   -> TIPO ID ('=' expresion)? ';'
    asignacion    -> ID '=' expresion ';'
    si_stmt       -> 'si' '(' expresion ')' bloque ('sino' bloque)?
    ciclo_stmt    -> 'ciclo' '(' expresion ')' bloque
    veces_stmt    -> 'veces' '(' ID '=' expresion ';' expresion ';'
                        ID '=' expresion ')' bloque
    ver_stmt      -> 'ver' '(' expresion ')' ';'
    pedir_stmt    -> 'pedir' '(' ID ')' ';'

    expresion     -> logica_or
    logica_or     -> logica_and ('o' logica_and)*
    logica_and    -> igualdad ('y' igualdad)*
    igualdad      -> relacional (('=='|'!=') relacional)*
    relacional    -> suma (('>'|'<'|'>='|'<=') suma)*
    suma          -> termino (('+'|'-') termino)*
    termino       -> unario (('*'|'/') unario)*
    unario        -> 'neg' unario | primario
    primario      -> NUMERO | CADENA | 'cierto' | 'falso' | ID
                    | '(' expresion ')'
"""

from esp_ast import (
    Programa, Declaracion, Asignacion, Si, Ciclo, Veces, Ver, Pedir,
    Numero, Cadena, Booleano, Identificador, OperacionBinaria, OperacionUnaria,
)
from lexer import TIPOS_DATO


class SyntaxErrorESP(Exception):
    """Error sintáctico del lenguaje ESP."""

    def __init__(self, mensaje, linea):
        self.mensaje = mensaje
        self.linea = linea
        super().__init__(f"Error sintáctico (línea {linea}): {mensaje}")


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    # ---------- utilidades ----------

    def _actual(self):
        return self.tokens[self.pos]

    def _ver_tipo(self, *tipos):
        return self._actual().tipo in tipos

    def _avanzar(self):
        tok = self.tokens[self.pos]
        if tok.tipo != "EOF":
            self.pos += 1
        return tok

    def _esperar(self, tipo, mensaje=None):
        tok = self._actual()
        if tok.tipo != tipo:
            raise SyntaxErrorESP(
                mensaje or f"se esperaba '{tipo}' pero se encontró '{tok.valor}'",
                tok.linea,
            )
        return self._avanzar()

    # ---------- punto de entrada ----------

    def parse(self):
        programa = self._programa()
        self._esperar("EOF", "se esperaba el fin del programa")
        return programa

    def _programa(self):
        self._esperar("INICIO", "el programa debe iniciar con 'inicio()'")
        self._esperar("PAREN_IZQ")
        self._esperar("PAREN_DER")
        instrucciones = self._bloque()
        return Programa(instrucciones)

    def _bloque(self):
        self._esperar("LLAVE_IZQ", "se esperaba '{' para abrir un bloque")
        instrucciones = []
        while not self._ver_tipo("LLAVE_DER", "EOF"):
            instrucciones.append(self._instruccion())
        self._esperar("LLAVE_DER", "se esperaba '}' para cerrar el bloque")
        return instrucciones

    # ---------- instrucciones ----------

    def _instruccion(self):
        tok = self._actual()

        if tok.tipo in TIPOS_DATO:
            return self._declaracion()
        if tok.tipo == "ID":
            return self._asignacion()
        if tok.tipo == "SI":
            return self._si_stmt()
        if tok.tipo == "CICLO":
            return self._ciclo_stmt()
        if tok.tipo == "VECES":
            return self._veces_stmt()
        if tok.tipo == "VER":
            return self._ver_stmt()
        if tok.tipo == "PEDIR":
            return self._pedir_stmt()

        raise SyntaxErrorESP(
            f"instrucción no válida, token inesperado '{tok.valor}'", tok.linea
        )

    def _declaracion(self):
        tipo_tok = self._avanzar()  # ENT / DEC / TXT / LOG
        nombre_tok = self._esperar("ID", "se esperaba un nombre de variable")
        expr = None
        if self._ver_tipo("ASIGNAR"):
            self._avanzar()
            expr = self._expresion()
        self._esperar("PUNTOCOMA", "falta ';' al final de la declaración")
        return Declaracion(tipo_tok.tipo, nombre_tok.valor, expr, tipo_tok.linea)

    def _asignacion(self):
        nombre_tok = self._avanzar()  # ID
        self._esperar("ASIGNAR", "se esperaba '=' en la asignación")
        expr = self._expresion()
        self._esperar("PUNTOCOMA", "falta ';' al final de la asignación")
        return Asignacion(nombre_tok.valor, expr, nombre_tok.linea)

    def _si_stmt(self):
        tok = self._esperar("SI")
        self._esperar("PAREN_IZQ", "se esperaba '(' después de 'si'")
        condicion = self._expresion()
        self._esperar("PAREN_DER", "se esperaba ')' al cerrar la condición")
        bloque_si = self._bloque()
        bloque_sino = None
        if self._ver_tipo("SINO"):
            self._avanzar()
            bloque_sino = self._bloque()
        return Si(condicion, bloque_si, bloque_sino, tok.linea)

    def _ciclo_stmt(self):
        tok = self._esperar("CICLO")
        self._esperar("PAREN_IZQ", "se esperaba '(' después de 'ciclo'")
        condicion = self._expresion()
        self._esperar("PAREN_DER", "se esperaba ')' al cerrar la condición")
        bloque = self._bloque()
        return Ciclo(condicion, bloque, tok.linea)

    def _veces_stmt(self):
        tok = self._esperar("VECES")
        self._esperar("PAREN_IZQ", "se esperaba '(' después de 'veces'")
        inicializacion = self._inicializacion_veces()
        self._esperar("PUNTOCOMA", "se esperaba ';' tras la inicialización de 'veces'")
        condicion = self._expresion()
        self._esperar("PUNTOCOMA", "se esperaba ';' tras la condición de 'veces'")
        actualizacion = self._asignacion_simple()
        self._esperar("PAREN_DER", "se esperaba ')' al cerrar 'veces'")
        bloque = self._bloque()
        return Veces(inicializacion, condicion, actualizacion, bloque, tok.linea)

    def _inicializacion_veces(self):
        """
        Inicialización de 'veces': admite declarar la variable con tipo
        (ent i = 0) o reutilizar una ya declarada (i = 0), sin ';' propio.
        """
        if self._ver_tipo(*TIPOS_DATO):
            tipo_tok = self._avanzar()
            nombre_tok = self._esperar("ID", "se esperaba un nombre de variable")
            self._esperar("ASIGNAR", "se esperaba '=' en la inicialización de 'veces'")
            expr = self._expresion()
            return Declaracion(tipo_tok.tipo, nombre_tok.valor, expr, tipo_tok.linea)
        return self._asignacion_simple()

    def _asignacion_simple(self):
        """ID '=' expresion   (sin ';' -> usado dentro de 'veces')"""
        nombre_tok = self._esperar("ID", "se esperaba un identificador")
        self._esperar("ASIGNAR", "se esperaba '='")
        expr = self._expresion()
        return Asignacion(nombre_tok.valor, expr, nombre_tok.linea)

    def _ver_stmt(self):
        tok = self._esperar("VER")
        self._esperar("PAREN_IZQ", "se esperaba '(' después de 'ver'")
        expr = self._expresion()
        self._esperar("PAREN_DER", "se esperaba ')' al cerrar 'ver'")
        self._esperar("PUNTOCOMA", "falta ';' al final de 'ver'")
        return Ver(expr, tok.linea)

    def _pedir_stmt(self):
        tok = self._esperar("PEDIR")
        self._esperar("PAREN_IZQ", "se esperaba '(' después de 'pedir'")
        nombre_tok = self._esperar("ID", "se esperaba el nombre de una variable")
        self._esperar("PAREN_DER", "se esperaba ')' al cerrar 'pedir'")
        self._esperar("PUNTOCOMA", "falta ';' al final de 'pedir'")
        return Pedir(nombre_tok.valor, tok.linea)

    # ---------- expresiones (precedencia de operadores) ----------

    def _expresion(self):
        return self._logica_or()

    def _logica_or(self):
        izq = self._logica_and()
        while self._ver_tipo("O"):
            op = self._avanzar()
            der = self._logica_and()
            izq = OperacionBinaria(izq, op.valor, der, op.linea)
        return izq

    def _logica_and(self):
        izq = self._igualdad()
        while self._ver_tipo("Y"):
            op = self._avanzar()
            der = self._igualdad()
            izq = OperacionBinaria(izq, op.valor, der, op.linea)
        return izq

    def _igualdad(self):
        izq = self._relacional()
        while self._ver_tipo("OP_IGUALDAD"):
            op = self._avanzar()
            der = self._relacional()
            izq = OperacionBinaria(izq, op.valor, der, op.linea)
        return izq

    def _relacional(self):
        izq = self._suma()
        while self._ver_tipo("OP_REL", "OP_REL_DOBLE"):
            op = self._avanzar()
            der = self._suma()
            izq = OperacionBinaria(izq, op.valor, der, op.linea)
        return izq

    def _suma(self):
        izq = self._termino()
        while self._ver_tipo("OP_ARIT") and self._actual().valor in ("+", "-"):
            op = self._avanzar()
            der = self._termino()
            izq = OperacionBinaria(izq, op.valor, der, op.linea)
        return izq

    def _termino(self):
        izq = self._unario()
        while self._ver_tipo("OP_ARIT") and self._actual().valor in ("*", "/"):
            op = self._avanzar()
            der = self._unario()
            izq = OperacionBinaria(izq, op.valor, der, op.linea)
        return izq

    def _unario(self):
        if self._ver_tipo("NEG"):
            op = self._avanzar()
            expr = self._unario()
            return OperacionUnaria(op.valor, expr, op.linea)
        if self._ver_tipo("OP_ARIT") and self._actual().valor == "-":
            op = self._avanzar()
            expr = self._unario()
            return OperacionUnaria("-", expr, op.linea)
        return self._primario()

    def _primario(self):
        tok = self._actual()

        if tok.tipo == "NUMERO":
            self._avanzar()
            es_decimal = "." in tok.valor
            valor = float(tok.valor) if es_decimal else int(tok.valor)
            return Numero(valor, es_decimal, tok.linea)

        if tok.tipo == "CADENA":
            self._avanzar()
            return Cadena(tok.valor, tok.linea)

        if tok.tipo == "CIERTO":
            self._avanzar()
            return Booleano(True, tok.linea)

        if tok.tipo == "FALSO":
            self._avanzar()
            return Booleano(False, tok.linea)

        if tok.tipo == "ID":
            self._avanzar()
            return Identificador(tok.valor, tok.linea)

        if tok.tipo == "PAREN_IZQ":
            self._avanzar()
            expr = self._expresion()
            self._esperar("PAREN_DER", "se esperaba ')' para cerrar la expresión")
            return expr

        raise SyntaxErrorESP(
            f"se esperaba una expresión válida, se encontró '{tok.valor}'", tok.linea
        )
