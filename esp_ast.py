# -*- coding: utf-8 -*-
"""
esp_ast.py
Nodos del Árbol de Sintaxis Abstracta (AST) para el lenguaje ESP.
Cada nodo guarda la línea del código fuente para poder reportar errores.
"""


class Nodo:
    linea = 0


class Programa(Nodo):
    def __init__(self, instrucciones):
        self.instrucciones = instrucciones


class Declaracion(Nodo):
    """ ent edad = 20;   o   ent edad;  (sin inicializar) """

    def __init__(self, tipo, nombre, expr, linea):
        self.tipo = tipo          # 'ENT' | 'DEC' | 'TXT' | 'LOG'
        self.nombre = nombre
        self.expr = expr          # puede ser None
        self.linea = linea


class Asignacion(Nodo):
    """ edad = edad + 1; """

    def __init__(self, nombre, expr, linea):
        self.nombre = nombre
        self.expr = expr
        self.linea = linea


class Si(Nodo):
    def __init__(self, condicion, bloque_si, bloque_sino, linea):
        self.condicion = condicion
        self.bloque_si = bloque_si
        self.bloque_sino = bloque_sino  # lista o None
        self.linea = linea


class Ciclo(Nodo):
    """ ciclo (condicion) { ... }  -> equivalente a 'while' """

    def __init__(self, condicion, bloque, linea):
        self.condicion = condicion
        self.bloque = bloque
        self.linea = linea


class Veces(Nodo):
    """ veces (i = 0; i < 5; i = i + 1) { ... } -> equivalente a 'for' """

    def __init__(self, inicializacion, condicion, actualizacion, bloque, linea):
        self.inicializacion = inicializacion
        self.condicion = condicion
        self.actualizacion = actualizacion
        self.bloque = bloque
        self.linea = linea


class Ver(Nodo):
    """ ver(expresion); """

    def __init__(self, expr, linea):
        self.expr = expr
        self.linea = linea


class Pedir(Nodo):
    """ pedir(nombreVariable); """

    def __init__(self, nombre, linea):
        self.nombre = nombre
        self.linea = linea


# ---------- Expresiones ----------

class Numero(Nodo):
    def __init__(self, valor, es_decimal, linea):
        self.valor = valor
        self.es_decimal = es_decimal
        self.linea = linea


class Cadena(Nodo):
    def __init__(self, valor, linea):
        self.valor = valor
        self.linea = linea


class Booleano(Nodo):
    def __init__(self, valor, linea):
        self.valor = valor
        self.linea = linea


class Identificador(Nodo):
    def __init__(self, nombre, linea):
        self.nombre = nombre
        self.linea = linea


class OperacionBinaria(Nodo):
    def __init__(self, izquierda, operador, derecha, linea):
        self.izquierda = izquierda
        self.operador = operador
        self.derecha = derecha
        self.linea = linea


class OperacionUnaria(Nodo):
    def __init__(self, operador, expr, linea):
        self.operador = operador
        self.expr = expr
        self.linea = linea
