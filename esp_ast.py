# -*- coding: utf-8 -*-
"""
esp_ast.py

Define los nodos del Árbol de Sintaxis Abstracta (AST) del lenguaje ESP.

El AST es la estructura que arma esp_parser.py a partir de los tokens.
Cada clase de este archivo representa un tipo de instrucción o
expresión del lenguaje. El intérprete (interpreter.py) después recorre
este árbol nodo por nodo para saber qué hacer con cada instrucción.

Todas las clases guardan el número de línea del código fuente donde
aparecieron, para que si algo falla (error semántico o de ejecución)
se pueda decir exactamente en qué línea fue.
"""


class Nodo:
    # Clase base de la que heredan todos los nodos del AST.
    # Solo sirve para tener un valor por defecto de "linea" por si
    # algún nodo no lo define explícitamente.
    linea = 0


class Programa(Nodo):
    # Nodo raíz del árbol: representa el programa completo
    # (todo lo que va dentro de inicio(){ ... }).
    def __init__(self, instrucciones):
        self.instrucciones = instrucciones  # lista de nodos, uno por instrucción


class Declaracion(Nodo):
    """
    Representa la creación de una variable nueva.
    Ejemplos:
        ent edad = 20;   -> expr NO es None
        ent edad;        -> expr ES None (variable sin valor inicial)
    """

    def __init__(self, tipo, nombre, expr, linea):
        self.tipo = tipo          # 'ENT' | 'DEC' | 'TXT' | 'LOG'
        self.nombre = nombre
        self.expr = expr          # nodo de expresión, o None
        self.linea = linea


class Asignacion(Nodo):
    """ Cambia el valor de una variable que ya existe: edad = 25; """

    def __init__(self, nombre, expr, linea):
        self.nombre = nombre
        self.expr = expr
        self.linea = linea


class Si(Nodo):
    """
    Condicional si/sino. bloque_si y bloque_sino son listas de
    instrucciones (el cuerpo de cada rama). bloque_sino puede ser
    None si el "sino" no está presente en el código.
    """

    def __init__(self, condicion, bloque_si, bloque_sino, linea):
        self.condicion = condicion
        self.bloque_si = bloque_si
        self.bloque_sino = bloque_sino
        self.linea = linea


class Ciclo(Nodo):
    """ Ciclo tipo 'while': se repite mientras la condición sea cierta. """

    def __init__(self, condicion, bloque, linea):
        self.condicion = condicion
        self.bloque = bloque
        self.linea = linea


class Veces(Nodo):
    """
    Ciclo tipo 'for': veces(ent i=0; i<5; i=i+1){ ... }
    Se guardan las 3 partes por separado porque cada una se ejecuta
    en un momento distinto: inicializacion una sola vez al inicio,
    condicion antes de cada vuelta, y actualizacion al final de cada
    vuelta (ver interpreter.py, _exec_veces).
    """

    def __init__(self, inicializacion, condicion, actualizacion, bloque, linea):
        self.inicializacion = inicializacion
        self.condicion = condicion
        self.actualizacion = actualizacion
        self.bloque = bloque
        self.linea = linea


class Ver(Nodo):
    """ Instrucción de salida: ver(expresion); imprime el resultado. """

    def __init__(self, expr, linea):
        self.expr = expr
        self.linea = linea


class Pedir(Nodo):
    """ Instrucción de entrada: pedir(variable); lee un valor del usuario. """

    def __init__(self, nombre, linea):
        self.nombre = nombre
        self.linea = linea


# ---------- Nodos de expresión ----------
# A diferencia de los de arriba (que son instrucciones), estos nodos
# representan VALORES o cálculos: literales, variables, y operaciones.

class Numero(Nodo):
    # Literal numérico, ej. 20 o 85.5.
    # es_decimal indica si el valor debe tratarse como 'dec' (float)
    # o como 'ent' (int); se decide en el parser mirando si el texto
    # original tenía punto decimal.
    def __init__(self, valor, es_decimal, linea):
        self.valor = valor
        self.es_decimal = es_decimal
        self.linea = linea


class Cadena(Nodo):
    # Literal de texto, ej. "Ana".
    def __init__(self, valor, linea):
        self.valor = valor
        self.linea = linea


class Booleano(Nodo):
    # Literal lógico: cierto / falso.
    def __init__(self, valor, linea):
        self.valor = valor
        self.linea = linea


class Identificador(Nodo):
    # Uso de una variable dentro de una expresión, ej. la "edad" en "edad + 1".
    def __init__(self, nombre, linea):
        self.nombre = nombre
        self.linea = linea


class OperacionBinaria(Nodo):
    # Cualquier operación con dos operandos: suma, resta, comparaciones,
    # y/o lógicos, etc. El operador se guarda como el símbolo real
    # (ej. "+", "==", "y") para que el intérprete lo compare directo.
    def __init__(self, izquierda, operador, derecha, linea):
        self.izquierda = izquierda
        self.operador = operador
        self.derecha = derecha
        self.linea = linea


class OperacionUnaria(Nodo):
    # Operación con un solo operando: negación lógica (neg) o
    # negativo numérico (-5).
    def __init__(self, operador, expr, linea):
        self.operador = operador
        self.expr = expr
        self.linea = linea