# -*- coding: utf-8 -*-

"""
esp_parser.py

Analizador sintáctico del lenguaje ESP.

Recibe la lista de tokens que produce lexer.py y verifica que estén
organizados según la gramática del lenguaje. Si todo está en orden,
construye el Árbol de Sintaxis Abstracta (AST) definido en esp_ast.py.
Si algo no cuadra con la gramática, lanza un SyntaxErrorESP con la
línea exacta del problema.

Ejemplo:

    ent edad = 20;

se convierte en el nodo:

    Declaracion
      ├── tipo: ENT
      ├── nombre: edad
      └── valor: Numero(20)
"""

from esp_ast import (
    Programa,
    Declaracion,
    Asignacion,
    Si,
    Ciclo,
    Veces,
    Ver,
    Pedir,
    Numero,
    Cadena,
    Booleano,
    Identificador,
    OperacionBinaria,
    OperacionUnaria,
)

from lexer import TIPOS_DATO


class SyntaxErrorESP(Exception):
    """
    Error sintáctico: los tokens existen, pero en un orden que la
    gramática no permite. Ejemplo: "ent = edad 20;" en vez de
    "ent edad = 20;".
    """

    def __init__(self, mensaje, linea):
        self.mensaje = mensaje
        self.linea = linea
        super().__init__(f"Error sintáctico (línea {linea}): {mensaje}")


class Parser:
    """
    Recorre la lista de tokens con un puntero de posición (self.pos)
    y va comprobando que cumplan la gramática, instrucción por
    instrucción. Es un parser descendente recursivo: cada regla de la
    gramática tiene su propia función (_declaracion, _si_stmt, etc.),
    y unas llaman a otras según lo que se espera encontrar.
    """

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0  # índice del token que se está analizando ahora

    # =================================================
    # FUNCIONES AUXILIARES
    # Sirven de apoyo para todas las reglas de la gramática.
    # =================================================

    def _actual(self):
        # Devuelve el token en el que estamos parados, sin consumirlo.
        return self.tokens[self.pos]

    def _ver_tipo(self, *tipos):
        # Pregunta si el token actual es de alguno de los tipos dados,
        # sin avanzar. Se usa mucho para decidir qué regla aplicar.
        return self._actual().tipo in tipos

    def _avanzar(self):
        # Consume el token actual (devuelve ese token y mueve el
        # puntero al siguiente). Nunca avanza más allá de EOF.
        tok = self.tokens[self.pos]
        if tok.tipo != "EOF":
            self.pos += 1
        return tok

    def _esperar(self, tipo, mensaje=None):
        # Exige que el token actual sea del tipo indicado; si no lo
        # es, ahí mismo se corta el análisis con un error sintáctico.
        # Si sí es, lo consume y lo devuelve (útil para sacar, por
        # ejemplo, el nombre de una variable).
        tok = self._actual()
        if tok.tipo != tipo:
            raise SyntaxErrorESP(
                mensaje or
                f"se esperaba '{tipo}' pero se encontró '{tok.valor}'",
                tok.linea
            )
        return self._avanzar()

    # =================================================
    # PUNTO DE ENTRADA
    # =================================================

    def parse(self):
        # Arranca el análisis completo del programa y confirma que,
        # después de la última llave que cierra inicio(){...}, no
        # quede nada más suelto (si quedara, sería un error).
        programa = self._programa()
        self._esperar("EOF", "se esperaba el fin del programa")
        return programa

    def _programa(self):
        # Regla: programa -> inicio() bloque
        # Todo programa ESP debe arrancar exactamente con "inicio()"
        # seguido de un bloque de instrucciones entre llaves.
        self._esperar("INICIO", "el programa debe iniciar con 'inicio()'")
        self._esperar("PAREN_IZQ")
        self._esperar("PAREN_DER")

        instrucciones = self._bloque()
        return Programa(instrucciones)

    def _bloque(self):
        # Regla: bloque -> { instruccion* }
        # Un bloque es cualquier conjunto de instrucciones entre
        # llaves: se usa tanto para el cuerpo principal como para
        # el cuerpo de un si, un ciclo, un veces, etc.
        self._esperar("LLAVE_IZQ", "se esperaba '{' para abrir un bloque")

        instrucciones = []
        # Sigue leyendo instrucciones hasta toparse con la llave de
        # cierre. Si llega a EOF sin encontrar la llave, el _esperar
        # de abajo lo va a marcar como error (bloque sin cerrar).
        while not self._ver_tipo("LLAVE_DER", "EOF"):
            instrucciones.append(self._instruccion())

        self._esperar("LLAVE_DER", "se esperaba '}' para cerrar el bloque")
        return instrucciones

    # =================================================
    # SELECCIÓN DE INSTRUCCIONES
    # Mira el primer token de la instrucción para decidir qué regla
    # de la gramática aplica, y delega en la función correspondiente.
    # =================================================

    def _instruccion(self):
        tok = self._actual()

        if tok.tipo in TIPOS_DATO:      # ent / dec / txt / log ...
            return self._declaracion()

        if tok.tipo == "ID":            # variable = valor;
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

        # Si el token no calza con ninguna instrucción conocida,
        # no hay más reglas que probar: es un error.
        raise SyntaxErrorESP(f"instrucción no válida '{tok.valor}'", tok.linea)

    # =================================================
    # DECLARACIÓN DE VARIABLES
    # Regla: TIPO ID (= expresion)? ;
    # =================================================

    def _declaracion(self):
        tipo_tok = self._avanzar()  # ENT, DEC, TXT o LOG

        nombre_tok = self._esperar("ID", "se esperaba nombre de variable")

        expresion = None
        # La inicialización es opcional: "ent edad;" es válido y deja
        # la variable sin valor asignado todavía (el intérprete le
        # pone un valor por defecto según el tipo).
        if self._ver_tipo("ASIGNAR"):
            self._avanzar()
            expresion = self._expresion()

        self._esperar("PUNTOCOMA", "falta ';' al final de la declaración")

        return Declaracion(tipo_tok.tipo, nombre_tok.valor, expresion, tipo_tok.linea)

    # =================================================
    # ASIGNACIÓN (con punto y coma): ID = expresion ;
    # =================================================

    def _asignacion(self):
        nombre_tok = self._avanzar()

        self._esperar("ASIGNAR", "se esperaba '=' en la asignación")
        expresion = self._expresion()
        self._esperar("PUNTOCOMA", "falta ';' al final de la asignación")

        return Asignacion(nombre_tok.valor, expresion, nombre_tok.linea)

    # =================================================
    # ASIGNACIÓN SIMPLE (sin punto y coma)
    # Se usa dentro de veces(...), tanto para la inicialización
    # (cuando la variable ya existe, sin declarar tipo) como para la
    # actualización (i = i + 1). No lleva ';' porque en esa posición
    # el propio veces(...) ya controla los separadores.
    # =================================================

    def _asignacion_simple(self):
        nombre_tok = self._esperar("ID", "se esperaba una variable")
        self._esperar("ASIGNAR", "se esperaba '='")
        expresion = self._expresion()

        return Asignacion(nombre_tok.valor, expresion, nombre_tok.linea)

    # =================================================
    # CONDICIONAL SI / SINO
    # =================================================

    def _si_stmt(self):
        tok = self._esperar("SI")

        self._esperar("PAREN_IZQ", "se esperaba '(' después de si")
        condicion = self._expresion()
        self._esperar("PAREN_DER", "se esperaba ')' después de la condición")

        bloque_si = self._bloque()

        bloque_sino = None
        # El "sino" es opcional: si no está, bloque_sino se queda en None.
        if self._ver_tipo("SINO"):
            self._avanzar()
            bloque_sino = self._bloque()

        return Si(condicion, bloque_si, bloque_sino, tok.linea)

    # =================================================
    # CICLO MIENTRAS (equivalente a while)
    # =================================================

    def _ciclo_stmt(self):
        tok = self._esperar("CICLO")

        self._esperar("PAREN_IZQ", "se esperaba '(' después de ciclo")
        condicion = self._expresion()
        self._esperar("PAREN_DER", "se esperaba ')' después de la condición")

        bloque = self._bloque()
        return Ciclo(condicion, bloque, tok.linea)

    # =================================================
    # CICLO VECES (equivalente a for), con 3 partes:
    # inicialización ; condición ; actualización
    # =================================================

    def _veces_stmt(self):
        tok = self._esperar("VECES")

        self._esperar("PAREN_IZQ", "se esperaba '(' después de veces")

        inicializacion = self._inicializacion_veces()
        self._esperar("PUNTOCOMA", "se esperaba ';'")

        condicion = self._expresion()
        self._esperar("PUNTOCOMA", "se esperaba ';'")

        actualizacion = self._asignacion_simple()
        self._esperar("PAREN_DER", "se esperaba ')'")

        bloque = self._bloque()

        return Veces(inicializacion, condicion, actualizacion, bloque, tok.linea)

    def _inicializacion_veces(self):
        """
        Primera parte del veces(...), por ejemplo "ent i = 0".
        Puede declarar una variable nueva con tipo (como en el
        ejemplo), o simplemente reasignar una variable que ya existe
        (i = 0). En ningún caso lleva ';' aquí: ese separador lo
        consume _veces_stmt justo después de llamar a esta función.
        """
        tok = self._actual()

        if tok.tipo in TIPOS_DATO:
            tipo_tok = self._avanzar()
            nombre_tok = self._esperar("ID", "se esperaba nombre de variable")

            expresion = None
            if self._ver_tipo("ASIGNAR"):
                self._avanzar()
                expresion = self._expresion()

            return Declaracion(tipo_tok.tipo, nombre_tok.valor, expresion, tipo_tok.linea)

        return self._asignacion_simple()

    # =================================================
    # SALIDA DE DATOS: ver(expresion);
    # =================================================

    def _ver_stmt(self):
        tok = self._esperar("VER")
        self._esperar("PAREN_IZQ")
        expresion = self._expresion()
        self._esperar("PAREN_DER")
        self._esperar("PUNTOCOMA")

        return Ver(expresion, tok.linea)

    # =================================================
    # ENTRADA DE DATOS: pedir(nombre);
    # =================================================

    def _pedir_stmt(self):
        tok = self._esperar("PEDIR")
        self._esperar("PAREN_IZQ")
        nombre_tok = self._esperar("ID", "se esperaba el nombre de una variable")
        self._esperar("PAREN_DER")
        self._esperar("PUNTOCOMA")

        return Pedir(nombre_tok.valor, tok.linea)

    # =================================================
    # EXPRESIONES
    #
    # Se resuelven con una cadena de funciones, una por cada nivel de
    # precedencia de los operadores, de MENOR a MAYOR prioridad:
    #
    #   1. or_expr     ->  o
    #   2. and_expr    ->  y
    #   3. igualdad    ->  == , !=
    #   4. comparacion ->  > , < , >= , <=
    #   5. suma        ->  + , -
    #   6. termino     ->  * , /
    #   7. unario      ->  neg , - (negativo)
    #   8. primario    ->  números, cadenas, booleanos, ID, ( )
    #
    # Cada nivel primero llama al siguiente nivel (de mayor
    # precedencia) para resolver su operando, y solo después revisa
    # si sigue un operador de su propio nivel. Así, en "2 + 3 * 4",
    # cuando _suma pide su operando derecho, _termino ya se encarga
    # de "agarrar" el 3 * 4 completo antes de que _suma aplique el +,
    # y el resultado da 14 (y no 20).
    #
    # Nota sobre el lexer: los operadores no siempre tienen un tipo
    # de token único por símbolo. Por ejemplo OP_ARIT agrupa +, -, *
    # y / bajo un solo tipo, así que además de mirar el tipo de token
    # hay que mirar su valor (el símbolo exacto) para saber cuál de
    # los cuatro es.
    # =================================================

    def _expresion(self):
        return self._or_expr()

    def _or_expr(self):
        izquierda = self._and_expr()

        while self._ver_tipo("O"):
            op = self._avanzar()
            derecha = self._and_expr()
            izquierda = OperacionBinaria(izquierda, op.valor, derecha, op.linea)

        return izquierda

    def _and_expr(self):
        izquierda = self._igualdad()

        while self._ver_tipo("Y"):
            op = self._avanzar()
            derecha = self._igualdad()
            izquierda = OperacionBinaria(izquierda, op.valor, derecha, op.linea)

        return izquierda

    def _igualdad(self):
        izquierda = self._comparacion()

        # OP_IGUALDAD agrupa == y !=, se distingue el símbolo por op.valor
        while self._ver_tipo("OP_IGUALDAD"):
            op = self._avanzar()
            derecha = self._comparacion()
            izquierda = OperacionBinaria(izquierda, op.valor, derecha, op.linea)

        return izquierda

    def _comparacion(self):
        izquierda = self._suma()

        # OP_REL_DOBLE agrupa >= y <=; OP_REL agrupa > y <
        while self._ver_tipo("OP_REL_DOBLE", "OP_REL"):
            op = self._avanzar()
            derecha = self._suma()
            izquierda = OperacionBinaria(izquierda, op.valor, derecha, op.linea)

        return izquierda

    def _suma(self):
        izquierda = self._termino()

        # OP_ARIT agrupa + - * /; en este nivel solo interesan + y -
        while self._ver_tipo("OP_ARIT") and self._actual().valor in ("+", "-"):
            op = self._avanzar()
            derecha = self._termino()
            izquierda = OperacionBinaria(izquierda, op.valor, derecha, op.linea)

        return izquierda

    def _termino(self):
        izquierda = self._unario()

        # aquí, de OP_ARIT, solo interesan * y /
        while self._ver_tipo("OP_ARIT") and self._actual().valor in ("*", "/"):
            op = self._avanzar()
            derecha = self._unario()
            izquierda = OperacionBinaria(izquierda, op.valor, derecha, op.linea)

        return izquierda

    def _unario(self):
        # neg invierte un valor lógico (neg activo -> !activo)
        if self._ver_tipo("NEG"):
            op = self._avanzar()
            operando = self._unario()
            return OperacionUnaria(op.valor, operando, op.linea)

        # el "-" también puede usarse como negativo numérico (-5),
        # no solo como resta entre dos operandos
        if self._ver_tipo("OP_ARIT") and self._actual().valor == "-":
            op = self._avanzar()
            operando = self._unario()
            return OperacionUnaria(op.valor, operando, op.linea)

        return self._primario()

    def _primario(self):
        # El nivel más profundo de la gramática de expresiones:
        # literales, variables, y expresiones entre paréntesis
        # (que "reinician" la precedencia hacia _expresion de nuevo).
        tok = self._actual()

        if tok.tipo == "NUMERO":
            self._avanzar()
            # El lexer entrega el número como texto plano (por ejemplo
            # el string "20" o "85.5"), no como un int/float real de
            # Python. Si no se convierte aquí, el nodo Numero se queda
            # con un string por dentro, y más adelante el intérprete
            # (que decide el tipo ESP mirando el tipo de dato de
            # Python) lo clasificaría como texto en vez de número.
            # Por eso la conversión pasa justo en este punto: es la
            # fase donde se decide qué representa cada literal.
            es_decimal = "." in str(tok.valor)
            valor_numerico = float(tok.valor) if es_decimal else int(tok.valor)
            return Numero(valor_numerico, es_decimal, tok.linea)

        if tok.tipo == "CADENA":
            self._avanzar()
            return Cadena(tok.valor, tok.linea)

        if tok.tipo in ("CIERTO", "FALSO"):
            self._avanzar()
            return Booleano(tok.tipo == "CIERTO", tok.linea)

        if tok.tipo == "ID":
            self._avanzar()
            return Identificador(tok.valor, tok.linea)

        if tok.tipo == "PAREN_IZQ":
            # Un paréntesis reinicia la precedencia: lo que esté
            # adentro se evalúa como una expresión completa antes de
            # seguir combinándolo con lo de afuera.
            self._avanzar()
            expresion = self._expresion()
            self._esperar("PAREN_DER", "se esperaba ')' para cerrar la expresión")
            return expresion

        raise SyntaxErrorESP(f"expresión no válida '{tok.valor}'", tok.linea)