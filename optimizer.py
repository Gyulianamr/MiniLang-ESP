# -*- coding: utf-8 -*-
"""
optimizer.py
Fase de OPTIMIZACIÓN del compilador ESP.

Aplica "plegado de constantes" (constant folding): si una operación
se realiza entre valores literales conocidos en tiempo de compilación
(ej. 2 + 3, o "Hola" + "Mundo"), la resuelve de una vez sobre el AST,
en lugar de dejar que se recalcule cada vez que el intérprete la
encuentre en tiempo de ejecución.

Esto es útil sobre todo dentro de ciclos: una expresión constante
dentro de un 'ciclo' o 'veces' se recalcularía en cada iteración si no
se optimiza; al plegarla una sola vez en el AST, el intérprete ya no
tiene que volver a evaluarla.

Si una operación entre literales tiene tipos incompatibles (ej.
"texto" - 5), el optimizador NO decide el error: simplemente deja la
expresión sin plegar y es la fase semántica (interpreter.py) la que
reporta el error de tipos. El optimizador nunca oculta ni "arregla"
errores del programador.
"""

from esp_ast import (
    Programa, Declaracion, Asignacion, Si, Ciclo, Veces, Ver, Pedir,
    Numero, Cadena, Booleano, Identificador, OperacionBinaria, OperacionUnaria,
)


def _es_literal(nodo):
    return isinstance(nodo, (Numero, Cadena, Booleano))


def _valor_de(nodo):
    return nodo.valor


def _tipo_de(nodo):
    if isinstance(nodo, Booleano):
        return "LOG"
    if isinstance(nodo, Numero):
        return "DEC" if nodo.es_decimal else "ENT"
    if isinstance(nodo, Cadena):
        return "TXT"
    return None


def _crear_literal(valor, linea):
    """Construye el nodo literal adecuado según el tipo del valor calculado."""
    if isinstance(valor, bool):
        return Booleano(valor, linea)
    if isinstance(valor, (int, float)):
        return Numero(valor, isinstance(valor, float), linea)
    if isinstance(valor, str):
        return Cadena(valor, linea)
    return None


def _repr_corto(nodo):
    """Representación breve de un nodo, solo para el reporte de optimización."""
    if isinstance(nodo, Numero):
        return str(nodo.valor)
    if isinstance(nodo, Cadena):
        return f'"{nodo.valor}"'
    if isinstance(nodo, Booleano):
        return "cierto" if nodo.valor else "falso"
    if isinstance(nodo, Identificador):
        return nodo.nombre
    if isinstance(nodo, OperacionBinaria):
        return f"({_repr_corto(nodo.izquierda)} {nodo.operador} {_repr_corto(nodo.derecha)})"
    if isinstance(nodo, OperacionUnaria):
        return f"{nodo.operador}{_repr_corto(nodo.expr)}"
    return "?"


class Optimizador:
    """
    Recorre el AST y aplica plegado de constantes de forma recursiva
    (bottom-up: primero optimiza las subexpresiones, luego intenta
    plegar el nodo actual).
    """

    def __init__(self):
        self.cambios = []  # bitácora de optimizaciones aplicadas, para mostrar en la UI

    # ---------- API pública ----------

    def optimizar(self, programa: Programa):
        nuevas_instrucciones = [self._opt_instruccion(i) for i in programa.instrucciones]
        return Programa(nuevas_instrucciones), self.cambios

    # ---------- instrucciones ----------

    def _opt_instruccion(self, nodo):
        if isinstance(nodo, Declaracion):
            if nodo.expr is not None:
                nodo.expr = self._opt_expr(nodo.expr)
            return nodo
        if isinstance(nodo, Asignacion):
            nodo.expr = self._opt_expr(nodo.expr)
            return nodo
        if isinstance(nodo, Si):
            nodo.condicion = self._opt_expr(nodo.condicion)
            nodo.bloque_si = [self._opt_instruccion(i) for i in nodo.bloque_si]
            if nodo.bloque_sino is not None:
                nodo.bloque_sino = [self._opt_instruccion(i) for i in nodo.bloque_sino]
            return nodo
        if isinstance(nodo, Ciclo):
            nodo.condicion = self._opt_expr(nodo.condicion)
            nodo.bloque = [self._opt_instruccion(i) for i in nodo.bloque]
            return nodo
        if isinstance(nodo, Veces):
            nodo.inicializacion = self._opt_instruccion(nodo.inicializacion)
            nodo.condicion = self._opt_expr(nodo.condicion)
            nodo.actualizacion = self._opt_instruccion(nodo.actualizacion)
            nodo.bloque = [self._opt_instruccion(i) for i in nodo.bloque]
            return nodo
        if isinstance(nodo, Ver):
            nodo.expr = self._opt_expr(nodo.expr)
            return nodo
        if isinstance(nodo, Pedir):
            return nodo
        return nodo

    # ---------- expresiones ----------

    def _opt_expr(self, nodo):
        if isinstance(nodo, OperacionUnaria):
            return self._opt_unaria(nodo)
        if isinstance(nodo, OperacionBinaria):
            return self._opt_binaria(nodo)
        return nodo  # literal o identificador: nada que optimizar

    def _opt_unaria(self, nodo: OperacionUnaria):
        nodo.expr = self._opt_expr(nodo.expr)

        if not _es_literal(nodo.expr):
            return nodo  # depende de una variable, no se puede plegar

        valor = _valor_de(nodo.expr)
        try:
            if nodo.operador == "neg":
                if not isinstance(valor, bool):
                    return nodo
                resultado = not valor
            elif nodo.operador == "-":
                if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                    return nodo
                resultado = -valor
            else:
                return nodo
        except Exception:
            return nodo

        nuevo = _crear_literal(resultado, nodo.linea)
        self.cambios.append(
            {
                "linea": nodo.linea,
                "antes": _repr_corto(nodo),
                "despues": _repr_corto(nuevo),
            }
        )
        return nuevo

    def _opt_binaria(self, nodo: OperacionBinaria):
        # Primero optimiza recursivamente ambos lados (bottom-up).
        nodo.izquierda = self._opt_expr(nodo.izquierda)
        nodo.derecha = self._opt_expr(nodo.derecha)

        if not (_es_literal(nodo.izquierda) and _es_literal(nodo.derecha)):
            return nodo  # al menos un lado depende de una variable

        izq, der = _valor_de(nodo.izquierda), _valor_de(nodo.derecha)
        tipo_izq, tipo_der = _tipo_de(nodo.izquierda), _tipo_de(nodo.derecha)
        op = nodo.operador
        numericos = {"ENT", "DEC"}

        resultado = None
        try:
            if op == "+":
                if tipo_izq == "TXT" or tipo_der == "TXT":
                    resultado = self._formatear(izq) + self._formatear(der)
                elif tipo_izq in numericos and tipo_der in numericos:
                    resultado = izq + der
                else:
                    return nodo  # tipos incompatibles: lo reporta la fase semántica
            elif op in ("-", "*", "/"):
                if tipo_izq not in numericos or tipo_der not in numericos:
                    return nodo
                if op == "-":
                    resultado = izq - der
                elif op == "*":
                    resultado = izq * der
                else:
                    if der == 0:
                        return nodo  # división entre cero: la reporta la ejecución
                    resultado = izq / der
            elif op in (">", "<", ">=", "<="):
                if tipo_izq not in numericos or tipo_der not in numericos:
                    return nodo
                resultado = {
                    ">": izq > der, "<": izq < der,
                    ">=": izq >= der, "<=": izq <= der,
                }[op]
            elif op in ("==", "!="):
                if tipo_izq != tipo_der:
                    return nodo
                resultado = (izq == der) if op == "==" else (izq != der)
            elif op in ("y", "o"):
                if tipo_izq != "LOG" or tipo_der != "LOG":
                    return nodo
                resultado = (izq and der) if op == "y" else (izq or der)
            else:
                return nodo
        except Exception:
            return nodo  # cualquier problema inesperado: no se pliega, se deja intacto

        nuevo = _crear_literal(resultado, nodo.linea)
        if nuevo is None:
            return nodo

        self.cambios.append(
            {
                "linea": nodo.linea,
                "antes": _repr_corto(nodo),
                "despues": _repr_corto(nuevo),
            }
        )
        return nuevo

    @staticmethod
    def _formatear(valor):
        if isinstance(valor, bool):
            return "cierto" if valor else "falso"
        return str(valor)


if __name__ == "__main__":
    from lexer import tokenizar
    from esp_parser import Parser

    ejemplo = '''
    inicio() {
        ent x = 2 + 3 * 4;
        dec promedio2 = (10 / 2) + 1;
        txt saludo = "Hola " + "Mundo";
        log valido = 5 > 3 y 10 > 1;
        ent contador = 0;
        ciclo (contador < 3) {
            ver("Resultado fijo: " + (2 + 2));
            contador = contador + 1;
        }
    }
    '''
    tokens = tokenizar(ejemplo)
    ast = Parser(tokens).parse()
    opt = Optimizador()
    ast_opt, cambios = opt.optimizar(ast)
    print("Optimizaciones aplicadas:")
    for c in cambios:
        print(f"  línea {c['linea']}: {c['antes']}  →  {c['despues']}")
