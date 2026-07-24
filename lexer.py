# -*- coding: utf-8 -*-
"""
lexer.py
Analizador léxico del lenguaje ESP.

Convierte el código fuente (texto plano) en una lista de tokens,
usando las expresiones regulares definidas en el documento técnico
del proyecto (Avance de Proyecto Final - Lenguaje ESP).
"""

import re


class Token:
    """Representa un token individual identificado por el lexer."""

    def __init__(self, tipo, valor, linea, columna):
        self.tipo = tipo
        self.valor = valor
        self.linea = linea
        self.columna = columna

    def __repr__(self):
        return f"Token({self.tipo}, {self.valor!r}, línea={self.linea})"

    def to_dict(self):
        return {
            "Tipo": self.tipo,
            "Valor": self.valor,
            "Línea": self.linea,
            "Columna": self.columna,
        }


class LexError(Exception):
    """Error léxico: carácter o secuencia no reconocida por el lenguaje ESP."""

    def __init__(self, mensaje, linea, columna):
        self.mensaje = mensaje
        self.linea = linea
        self.columna = columna
        super().__init__(f"Error léxico (línea {linea}, col {columna}): {mensaje}")


# Palabras reservadas del lenguaje ESP (según el documento técnico)
PALABRAS_RESERVADAS = {
    "ent": "ENT",
    "dec": "DEC",
    "txt": "TXT",
    "log": "LOG",
    "si": "SI",
    "sino": "SINO",
    "ciclo": "CICLO",
    "veces": "VECES",
    "ver": "VER",
    "pedir": "PEDIR",
    "cierto": "CIERTO",
    "falso": "FALSO",
    "y": "Y",
    "o": "O",
    "neg": "NEG",
    "fun": "FUN",
    "regresa": "REGRESA",
    "inicio": "INICIO",
}

# Tipos de dato válidos (subconjunto de palabras reservadas)
TIPOS_DATO = {"ENT", "DEC", "TXT", "LOG"}

# Especificación de tokens en orden de prioridad.
# El orden importa: los patrones más específicos van primero.
_ESPECIFICACION_TOKENS = [
    ("COMENTARIO",   r"//[^\n]*"),
    ("NUEVA_LINEA",  r"\n"),
    ("ESPACIO",      r"[ \t\r]+"),
    ("CADENA",       r'"[^"\n]*"'),
    ("NUMERO",       r"\d+(\.\d+)?"),
    ("ID",           r"[a-zA-Z_][a-zA-Z0-9_]*"),
    ("OP_IGUALDAD",  r"==|!="),
    ("OP_REL_DOBLE", r">=|<="),
    ("OP_REL",       r"[><]"),
    ("ASIGNAR",      r"="),
    ("OP_ARIT",      r"[+\-*/]"),
    ("LLAVE_IZQ",    r"\{"),
    ("LLAVE_DER",    r"\}"),
    ("PAREN_IZQ",    r"\("),
    ("PAREN_DER",    r"\)"),
    ("PUNTOCOMA",    r";"),
    ("COMA",         r","),
    ("DESCONOCIDO",  r"."),
]

_MASTER_REGEX = re.compile(
    "|".join(f"(?P<{nombre}>{patron})" for nombre, patron in _ESPECIFICACION_TOKENS)
)


def tokenizar(codigo):
    """
    Recorre el código fuente en ESP y devuelve una lista de objetos Token.
    Lanza LexError si encuentra un carácter no reconocido por el lenguaje.
    """
    tokens = []
    linea = 1
    inicio_linea = 0

    for match in _MASTER_REGEX.finditer(codigo):
        tipo = match.lastgroup
        valor = match.group()
        columna = match.start() - inicio_linea + 1

        if tipo == "NUEVA_LINEA":
            linea += 1
            inicio_linea = match.end()
            continue
        if tipo in ("ESPACIO", "COMENTARIO"):
            continue
        if tipo == "DESCONOCIDO":
            raise LexError(f"carácter no reconocido '{valor}'", linea, columna)

        if tipo == "ID" and valor in PALABRAS_RESERVADAS:
            tipo = PALABRAS_RESERVADAS[valor]

        if tipo == "CADENA":
            valor = valor[1:-1]  # quitar comillas

        tokens.append(Token(tipo, valor, linea, columna))

    tokens.append(Token("EOF", None, linea, 0))
    return tokens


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
    }
    '''
    for t in tokenizar(ejemplo):
        print(t)
