# -*- coding: utf-8 -*-
"""
lexer.py

Analizador léxico del lenguaje ESP.

Este archivo se encarga de la primera fase del compilador: leer el
código fuente como texto plano y convertirlo en una lista de tokens.
Un token es la unidad mínima con significado del lenguaje (una palabra
reservada, un número, un identificador, un símbolo, etc).

Ejemplo:

    ent edad = 20;

se convierte en:

    Lexema      Token        Clasificación
    ---------------------------------------
    ent         ENT          Palabra reservada
    edad        ID           Identificador
    =           ASIGNAR      Operador asignación
    20          NUMERO       Número
    ;           PUNTOCOMA    Delimitador
"""

import re
# Usamos expresiones regulares porque cada tipo de token del lenguaje
# (palabras reservadas, números, símbolos, etc.) se puede describir
# como un patrón de texto. En vez de escribir un analizador carácter
# por carácter, se arma una sola regex grande que agrupa todos los
# patrones posibles y se usa finditer() para ir sacando coincidencias.


class Token:
    """
    Representa un token individual encontrado en el código fuente.
    Guarda su tipo (ENT, ID, NUMERO, etc.), el texto exacto que se
    encontró, y su ubicación (línea/columna) para poder señalar
    errores de forma precisa más adelante.
    """

    def __init__(self, tipo, valor, linea, columna):
        self.tipo = tipo
        self.valor = valor
        self.linea = linea
        self.columna = columna

    def __repr__(self):
        # Solo para que al imprimir un token en consola se vea legible
        # mientras se depura el lexer.
        return f"Token({self.tipo}, {self.valor}, línea={self.linea})"

    def to_dict(self):
        # La interfaz (Streamlit) no trabaja con objetos Token
        # directamente, así que este método lo convierte en un
        # diccionario con las columnas que se muestran en la tabla
        # de tokens.
        return {
            "Lexema": self.valor,
            "Token": self.tipo,
            "Clasificación": self.clasificar(),
            "Línea": self.linea,
            "Columna": self.columna
        }

    def clasificar(self):
        # Esto NO afecta el análisis del compilador, es solo una
        # etiqueta descriptiva para que la tabla de tokens en la
        # interfaz se entienda mejor (agrupa varios "tipo" de token
        # bajo una misma categoría visual).
        if self.tipo in PALABRAS_RESERVADAS.values():
            return "Palabra reservada"
        if self.tipo == "ID":
            return "Identificador"
        if self.tipo == "NUMERO":
            return "Número"
        if self.tipo == "CADENA":
            return "Cadena de texto"
        if self.tipo == "OP_ARIT":
            return "Operador aritmético"
        if self.tipo in {"OP_IGUALDAD", "OP_REL", "OP_REL_DOBLE"}:
            return "Operador relacional"
        if self.tipo == "ASIGNAR":
            return "Operador asignación"
        if self.tipo in {"Y", "O", "NEG"}:
            return "Operador lógico"
        if self.tipo in {"LLAVE_IZQ", "LLAVE_DER", "PAREN_IZQ", "PAREN_DER", "PUNTOCOMA", "COMA"}:
            return "Delimitador"
        return "Desconocido"


class LexError(Exception):
    """
    Se lanza cuando el lexer encuentra un carácter que no coincide
    con ningún patrón conocido del lenguaje (por ejemplo un símbolo
    como '@' o '#' que ESP no usa para nada).
    """

    def __init__(self, mensaje, linea, columna):
        self.mensaje = mensaje
        self.linea = linea
        self.columna = columna
        super().__init__(f"Error léxico línea {linea}, columna {columna}: {mensaje}")


# Palabras reservadas del lenguaje: si el identificador que se lee
# coincide con una de estas claves, deja de ser un ID normal y se
# convierte en el token especial correspondiente. Por eso "edad" es
# ID pero "ent" es ENT: ambos hacen match con el mismo patrón de
# identificador, y aquí es donde se filtran las palabras reservadas.
PALABRAS_RESERVADAS = {
    "ent": "ENT", "dec": "DEC", "txt": "TXT", "log": "LOG",
    "si": "SI", "sino": "SINO",
    "ciclo": "CICLO", "veces": "VECES",
    "ver": "VER", "pedir": "PEDIR",
    "cierto": "CIERTO", "falso": "FALSO",
    "y": "Y", "o": "O", "neg": "NEG",
    "fun": "FUN", "regresa": "REGRESA",
    "inicio": "INICIO"
}

# El parser usa este conjunto para reconocer cuándo una instrucción
# es una declaración de variable (empieza con uno de estos 4 tipos).
TIPOS_DATO = {"ENT", "DEC", "TXT", "LOG"}

# Lista ordenada de patrones. EL ORDEN IMPORTA: por ejemplo OP_IGUALDAD
# ("==", "!=") va antes que ASIGNAR ("="), porque si la regex de
# ASIGNAR se probara primero, "==" se partiría en dos tokens "=" y "="
# en vez de reconocerse como un solo operador de igualdad. Python evalúa
# las alternativas de una regex con "|" en orden, de izquierda a derecha,
# así que el patrón que va primero en esta lista "gana" cuando hay
# ambigüedad.
_ESPECIFICACION_TOKENS = [
    ("COMENTARIO", r"//[^\n]*"),
    ("NUEVA_LINEA", r"\n"),
    ("ESPACIO", r"[ \t\r]+"),
    ("CADENA", r'"[^"\n]*"'),

    # Detecta nombres inválidos que empiezan con números
    # Ejemplos: 8edad, 123abc, 2variable
    ("ID_INVALIDO", r"\d+[a-zA-Z_][a-zA-Z0-9_]*"),

    ("NUMERO", r"\d+(\.\d+)?"),

    # Identificadores correctos:
    # edad
    # contador1
    # _nombre
    ("ID", r"[a-zA-Z_][a-zA-Z0-9_]*"),

    ("OP_IGUALDAD", r"==|!="),
    ("OP_REL_DOBLE", r">=|<="),
    ("OP_REL", r"[><]"),
    ("ASIGNAR", r"="),
    ("OP_ARIT", r"[+\-*/]"),
    ("LLAVE_IZQ", r"\{"),
    ("LLAVE_DER", r"\}"),
    ("PAREN_IZQ", r"\("),
    ("PAREN_DER", r"\)"),
    ("PUNTOCOMA", r";"),
    ("COMA", r","),
    ("DESCONOCIDO", r".")
]

# Se arma UNA sola expresión regular combinando todos los patrones de
# arriba con grupos con nombre (?P<NOMBRE>patron). re.finditer() va
# devolviendo, en orden, cada coincidencia sobre el código fuente, y
# match.lastgroup nos dice cuál de los patrones fue el que hizo match.
_MASTER_REGEX = re.compile(
    "|".join(f"(?P<{nombre}>{patron})" for nombre, patron in _ESPECIFICACION_TOKENS)
)


def tokenizar(codigo):
    """
    Recorre todo el código fuente y devuelve la lista completa de
    tokens, terminada siempre con un token especial EOF (fin de
    archivo) que el parser usa para saber dónde termina el programa.
    """
    tokens = []
    linea = 1
    inicio_linea = 0  # posición (índice) donde empezó la línea actual,
                       # se usa para calcular la columna de cada token

    for match in _MASTER_REGEX.finditer(codigo):
        tipo = match.lastgroup
        valor = match.group()
        columna = match.start() - inicio_linea + 1

        # Un salto de línea no genera token: solo actualiza los
        # contadores para que los próximos tokens reporten bien
        # su línea y columna.
        if tipo == "NUEVA_LINEA":
            linea += 1
            inicio_linea = match.end()
            continue

        # Espacios y comentarios tampoco generan token: son "ruido"
        # que el parser no necesita ver.
        if tipo in {"ESPACIO", "COMENTARIO"}:
            continue

        if tipo == "DESCONOCIDO":
            raise LexError(f"carácter no reconocido '{valor}'", linea, columna)

        if tipo == "ID_INVALIDO":
            raise LexError(
                f"identificador inválido '{valor}', no puede iniciar con un número",
                linea,
                columna
            )

        # Si el texto reconocido como ID en realidad es una palabra
        # reservada (ej. "ent", "si", "ciclo"), se cambia el tipo de
        # token de ID al tipo específico de esa palabra.
        if tipo == "ID" and valor in PALABRAS_RESERVADAS:
            tipo = PALABRAS_RESERVADAS[valor]

        # A las cadenas de texto se les quitan las comillas: el valor
        # guardado en el token es solo el contenido, no los símbolos
        # de comillas que lo delimitan.
        if tipo == "CADENA":
            valor = valor[1:-1]

        tokens.append(Token(tipo, valor, linea, columna))

    # Token final que le indica al parser "aquí se acabó el programa".
    tokens.append(Token("EOF", None, linea, 0))
    return tokens