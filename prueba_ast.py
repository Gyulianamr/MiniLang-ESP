from lexer import tokenizar
from esp_parser import Parser
from ast_visualizador import crear_arbol


codigo = """

inicio(){

    ent edad = 20;

    ver(edad + 5);

}

"""


# 1. Análisis léxico
tokens = tokenizar(codigo)


print("TOKENS:")
for t in tokens:
    print(t.to_dict())


# 2. Análisis sintáctico
parser = Parser(tokens)


ast = parser.parse()


print("\nAST generado correctamente")


# 3. Crear diagrama
arbol = crear_arbol(ast)


arbol.render(
    "arbol_ast",
    view=True
)


print("Árbol generado")