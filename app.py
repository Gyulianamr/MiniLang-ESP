# -*- coding: utf-8 -*-
"""
app.py

Interfaz visual del Mini Compilador MiniLang ESP.

Proyecto Final
IS913 Diseño de Compiladores - UNAH

Incluye:
- Editor de código con números de línea
- Compilación del lenguaje ESP
- Visualización de tokens
- AST
- Código intermedio
- Optimización
- Código final VM
"""

import base64
import pathlib
import pandas as pd
import streamlit as st

# Editor avanzado con números de línea
from streamlit_ace import st_ace

from compiler import compilar


# =====================================================
# CONFIGURACIÓN PRINCIPAL
# =====================================================

st.set_page_config(
    page_title="MiniLang ESP",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# =====================================================
# ESTILOS VISUALES
# (nota: todo el HTML se genera SIN indentación de 4+
# espacios por línea; si no, Streamlit/Markdown lo
# interpreta como bloque de código y lo muestra como
# texto plano en vez de renderizarlo)
# =====================================================

st.markdown("""
<style>
.stApp {
background:#fdfcff;
color:#334155;
font-family:'Inter', sans-serif;
}
[data-testid="stSidebar"] { display:none; }

/* Encabezado */
.titulo { font-size:34px; font-weight:800; color:#6b21a8; margin-bottom:0px; }
.subtitulo { color:#64748b; font-size:14px; margin-top:4px; }

/* Consola */
.consola {
background:#0f172a;
color:#38bdf8;
padding:15px;
border-radius:12px;
font-family:monospace;
min-height:150px;
}

/* Errores */
.error-box {
background:#fee2e2;
border-left:5px solid #dc2626;
padding:12px;
border-radius:8px;
color:#991b1b;
margin-bottom:10px;
}

/* Editor */
textarea { font-family:'JetBrains Mono', monospace !important; }

/* Stepper del pipeline */
.pipeline { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:10px 0 4px 0; }
.paso {
background:#f3e8ff;
border:1px solid #d8b4fe;
color:#6b21a8;
padding:6px 14px;
border-radius:999px;
font-size:13px;
font-weight:600;
white-space:nowrap;
}
.flecha { color:#c084fc; font-weight:700; }

/* Nodo AST */
.nodo { text-align:center; margin:10px; }
.caja {
display:inline-block;
background:#f3e8ff;
border:2px solid #9333ea;
padding:10px 14px;
border-radius:12px;
font-weight:bold;
color:#581c87;
font-size:13px;
}
.hijos { display:flex; justify-content:center; gap:18px; margin-top:0; flex-wrap:wrap; }

/* Grupo con etiqueta (condición / entonces / sino / bloque...) */
.grupo { display:flex; flex-direction:column; align-items:center; }
.grupo-etiqueta {
font-size:11px;
color:#9333ea;
font-weight:700;
text-transform:uppercase;
letter-spacing:0.03em;
margin-bottom:6px;
}

/* Líneas conectoras entre nodo padre e hijos, para que se lea
   como un árbol real y no como cajas sueltas. */
.hijos:not(:empty) {
position:relative;
padding-top:40px;
}
.hijos:not(:empty)::before {
content:"";
position:absolute;
top:0;
left:50%;
width:2px;
height:20px;
background:#c4b5fd;
transform:translateX(-50%);
}
.hijos:not(:empty):not(:has(> *:only-child))::after {
content:"";
position:absolute;
top:20px;
left:12%;
right:12%;
height:2px;
background:#c4b5fd;
}
.hijos:not(:empty) > * { position:relative; }
.hijos:not(:empty):has(> *:only-child) > *::before {
content:"";
position:absolute;
top:-40px;
left:50%;
width:2px;
height:40px;
background:#c4b5fd;
transform:translateX(-50%);
}
.hijos:not(:empty):not(:has(> *:only-child)) > *::before {
content:"";
position:absolute;
top:-20px;
left:50%;
width:2px;
height:20px;
background:#c4b5fd;
transform:translateX(-50%);
}
</style>
""", unsafe_allow_html=True)


# =====================================================
# CARGAR MANUAL PDF
# =====================================================

RUTA_MANUAL = pathlib.Path(__file__).parent / "Manual_Usuario_ESP.pdf"


@st.cache_data
def cargar_pdf():
    if RUTA_MANUAL.exists():
        datos = RUTA_MANUAL.read_bytes()
        return datos, base64.b64encode(datos).decode("utf-8")
    return None, None


PDF_BYTES, PDF_BASE64 = cargar_pdf()


# =====================================================
# GENERADOR DE AST EN TEXTO
# Sirve para mostrar la estructura del árbol generado
# por el parser (usado como respaldo/depuración).
# =====================================================

def formatear_ast(nodo, nivel=0):
    if nodo is None:
        return ""

    espacio = "   " * nivel
    nombre = type(nodo).__name__
    resultado = f"{espacio}🌳 {nombre}\n"

    if hasattr(nodo, "instrucciones"):
        for hijo in nodo.instrucciones:
            resultado += formatear_ast(hijo, nivel + 1)
    elif hasattr(nodo, "expr") and nodo.expr:
        resultado += formatear_ast(nodo.expr, nivel + 1)

    return resultado


# =====================================================
# GENERADOR AST VISUAL HTML
#
# IMPORTANTE: se construye SIN saltos de línea ni
# indentación entre etiquetas. Si el HTML resultante
# tiene líneas que empiezan con 4+ espacios, Streamlit
# lo renderiza como bloque de código (texto plano) en
# vez de HTML real. Por eso todo va en una sola línea
# por nodo.
#
# Las etiquetas están adaptadas a las clases reales de
# esp_ast.py (Programa, Declaracion, Si, Ciclo, Veces,
# Ver, Pedir, Numero, Cadena, Booleano, Identificador,
# OperacionBinaria, OperacionUnaria). Los hijos con más
# de un rol (ej. condición / entonces / sino) llevan una
# etiqueta pequeña encima para que se entienda qué es
# cada rama.
# =====================================================

NOMBRES_BONITOS = {
    "Programa": "Programa",
    "Declaracion": "Declaración",
    "Asignacion": "Asignación",
    "Si": "Si",
    "Ciclo": "Ciclo (mientras)",
    "Veces": "Veces (for)",
    "Ver": "Ver",
    "Pedir": "Pedir",
    "Numero": "Número",
    "Cadena": "Cadena",
    "Booleano": "Booleano",
    "Identificador": "Identificador",
    "OperacionBinaria": "Operación",
    "OperacionUnaria": "Operación unaria",
}

# Atributos que no aportan a la lectura del árbol (metadata
# interna usada solo para reportar errores por línea).
_ATRIBUTOS_IGNORADOS = {"linea", "columna", "col", "pos", "posicion", "line", "es_decimal"}


def _es_nodo_ast(valor):
    """True si 'valor' es un objeto de nodo del AST (no un texto/número/bool)."""
    return hasattr(valor, "__dict__") and not isinstance(valor, (str, int, float, bool))


def _caja(contenido, hijos_html=""):
    return (
        f'<div class="nodo">'
        f'<div class="caja">{contenido}</div>'
        f'<div class="hijos">{hijos_html}</div>'
        f'</div>'
    )


def _grupo(etiqueta, html_interno):
    """Envuelve el html de un hijo con una pequeña etiqueta encima
    (ej. 'condición', 'entonces', 'sino') para que se entienda su rol."""
    if not html_interno:
        return ""
    return f'<div class="grupo"><div class="grupo-etiqueta">{etiqueta}</div>{html_interno}</div>'


def _ast_html_generico(nodo):
    """Respaldo automático para cualquier clase de nodo no contemplada
    explícitamente abajo: recorre todos sus atributos, mostrando los
    nodos como hijos y los valores simples como texto en la caja."""
    nombre = type(nodo).__name__
    etiquetas = []
    hijos_html = ""

    for attr, valor in vars(nodo).items():
        if attr in _ATRIBUTOS_IGNORADOS or attr.startswith("_") or valor is None:
            continue
        if isinstance(valor, (list, tuple)):
            if any(_es_nodo_ast(v) for v in valor):
                for v in valor:
                    hijos_html += ast_html(v) if _es_nodo_ast(v) else ""
            elif valor:
                etiquetas.append(f"{attr}: {', '.join(str(v) for v in valor)}")
        elif _es_nodo_ast(valor):
            hijos_html += ast_html(valor)
        else:
            etiquetas.append(f"{attr}: {valor}")

    contenido = nombre
    for etiqueta in etiquetas:
        contenido += f"<br>{etiqueta}"

    return _caja(contenido, hijos_html)


def ast_html(nodo):
    if nodo is None:
        return ""

    # Bloques (listas de instrucciones) se pintan como hermanos.
    if isinstance(nodo, (list, tuple)):
        return "".join(ast_html(hijo) for hijo in nodo)

    tipo = type(nodo).__name__
    etiqueta = NOMBRES_BONITOS.get(tipo, tipo)

    if tipo == "Programa":
        return _caja(etiqueta, ast_html(nodo.instrucciones))

    if tipo == "Declaracion":
        contenido = f"{etiqueta}<br>{nodo.nombre}: {nodo.tipo}"
        hijos = _grupo("valor", ast_html(nodo.expr)) if nodo.expr is not None else ""
        return _caja(contenido, hijos)

    if tipo == "Asignacion":
        return _caja(f"{etiqueta}<br>{nodo.nombre} =", ast_html(nodo.expr))

    if tipo == "Si":
        hijos = (
            _grupo("condición", ast_html(nodo.condicion))
            + _grupo("entonces", ast_html(nodo.bloque_si))
            + (_grupo("sino", ast_html(nodo.bloque_sino)) if nodo.bloque_sino else "")
        )
        return _caja(etiqueta, hijos)

    if tipo == "Ciclo":
        hijos = _grupo("condición", ast_html(nodo.condicion)) + _grupo(
            "bloque", ast_html(nodo.bloque)
        )
        return _caja(etiqueta, hijos)

    if tipo == "Veces":
        hijos = (
            _grupo("inicio", ast_html(nodo.inicializacion))
            + _grupo("condición", ast_html(nodo.condicion))
            + _grupo("actualización", ast_html(nodo.actualizacion))
            + _grupo("bloque", ast_html(nodo.bloque))
        )
        return _caja(etiqueta, hijos)

    if tipo == "Ver":
        return _caja(etiqueta, ast_html(nodo.expr))

    if tipo == "Pedir":
        return _caja(f"{etiqueta}<br>{nodo.nombre}")

    if tipo == "Numero":
        return _caja(f"{etiqueta}<br>{nodo.valor}")

    if tipo == "Cadena":
        return _caja(f'{etiqueta}<br>"{nodo.valor}"')

    if tipo == "Booleano":
        return _caja(f"{etiqueta}<br>{nodo.valor}")

    if tipo == "Identificador":
        return _caja(f"{etiqueta}<br>{nodo.nombre}")

    if tipo == "OperacionBinaria":
        hijos = _grupo("izq", ast_html(nodo.izquierda)) + _grupo(
            "der", ast_html(nodo.derecha)
        )
        return _caja(f"{etiqueta}<br>{nodo.operador}", hijos)

    if tipo == "OperacionUnaria":
        return _caja(f"{etiqueta}<br>{nodo.operador}", ast_html(nodo.expr))

    # Cualquier clase de nodo futura/no contemplada arriba.
    return _ast_html_generico(nodo)


# =====================================================
# STEPPER VISUAL DEL PIPELINE
# =====================================================

def pipeline_html(activo=None):
    pasos = ["Lexer", "Parser", "AST", "Semántico", "TAC", "Optimización", "VM"]
    piezas = []
    for i, paso in enumerate(pasos):
        piezas.append(f'<span class="paso">{paso}</span>')
        if i < len(pasos) - 1:
            piezas.append('<span class="flecha">→</span>')
    return f'<div class="pipeline">{"".join(piezas)}</div>'


# =====================================================
# EJEMPLOS DE CÓDIGO ESP
# =====================================================

EJEMPLO_BASICO = """inicio(){
    ent edad = 20;
    txt nombre = "Ana";

    si(edad > 18){
        ver("Mayor de edad");
    }
}
"""

EJEMPLO_CICLO = """inicio(){
    ent contador = 0;

    ciclo(contador < 5){
        ver(contador);
        contador = contador + 1;
    }
}
"""

EJEMPLO_PEDIR = """inicio(){
    ent nota;
    pedir(nota);

    si(nota >= 60){
        ver("Aprobado");
    } sino {
        ver("Reprobado");
    }
}
"""

EJEMPLO_OPTIMIZACION = """inicio(){
    ent resultado = 2 + 3 * 4;
    ver(resultado);
}
"""

EJEMPLOS = {
    "✨ Variables y Condicionales": EJEMPLO_BASICO,
    "🔄 Ciclos": EJEMPLO_CICLO,
    "📥 Entrada de datos": EJEMPLO_PEDIR,
    "⚡ Optimización": EJEMPLO_OPTIMIZACION,
}


# =====================================================
# VARIABLES DE SESIÓN
# =====================================================

if "codigo" not in st.session_state:
    st.session_state["codigo"] = EJEMPLO_BASICO

if "resultado" not in st.session_state:
    st.session_state["resultado"] = None

# --- FIX editor que no se refrescaba ---
# st_ace recibe key="editor" fijo. Cuando un widget de Streamlit
# tiene un 'key', su valor queda "anclado" en
# st.session_state["editor"] desde la primera vez que se dibuja,
# y en las siguientes ejecuciones IGNORA el argumento 'value=',
# aunque cambiemos st.session_state["codigo"] y hagamos st.rerun().
# Por eso "Cargar ejemplo" y "Subir archivo" no se reflejaban en
# el editor.
#
# La solución es que el 'key' del editor cambie cada vez que el
# código cambia (ejemplo cargado o archivo subido). Al cambiar el
# key, Streamlit trata el editor como un widget NUEVO y sí toma el
# 'value' actualizado. Este contador es el que se usa para armar
# ese key dinámico (ver más abajo: key=f"editor_{editor_version}").
if "editor_version" not in st.session_state:
    st.session_state["editor_version"] = 0

# Guarda el identificador del último archivo ya cargado, para no
# volver a procesarlo (y volver a hacer rerun) en cada ejecución
# posterior mientras el file_uploader siga mostrando ese mismo
# archivo (Streamlit no lo "limpia" solo entre reruns).
if "archivo_procesado" not in st.session_state:
    st.session_state["archivo_procesado"] = None


# =====================================================
# ENCABEZADO PRINCIPAL
# =====================================================

with st.container(border=True):
    st.markdown('<p class="titulo">🌸 MiniLang ESP</p>', unsafe_allow_html=True)
    st.markdown(
        '<p class="subtitulo">Compilador didáctico de lenguaje ESP · '
        'IS913 Diseño de Compiladores - UNAH · Creado por Genesis & Anny</p>',
        unsafe_allow_html=True,
    )


# =====================================================
# PESTAÑAS PRINCIPALES
# =====================================================

tab_compilar, tab_manual = st.tabs(["🖥️ Compilador", "📖 Manual"])


# =====================================================
# PESTAÑA DEL COMPILADOR
# =====================================================

with tab_compilar:

    # -------------------------------------------------
    # CONFIGURACIÓN, EDITOR Y RESULTADO — en paralelo
    # (misma fila, para que se vea equilibrado)
    # -------------------------------------------------
    col_config, col_editor, col_resultado = st.columns([1, 2, 2], gap="medium")

    with col_config:
        with st.container(border=True):
            st.markdown("**⚙️ Configuración**")

            ejemplo = st.selectbox("Ejemplo", list(EJEMPLOS.keys()))
            if st.button("📥 Cargar ejemplo", width="stretch"):
                st.session_state["codigo"] = EJEMPLOS[ejemplo]
                # Cambia el key del editor para forzar que tome
                # el nuevo 'value' en el próximo render.
                st.session_state["editor_version"] += 1
                st.rerun()

            archivo = st.file_uploader("Subir archivo ESP", type=["esp", "txt"])
            if archivo is not None:
                # Identificador único del archivo actual: usamos
                # file_id si el runtime de Streamlit lo expone, y si
                # no, una combinación de nombre + tamaño como respaldo.
                identificador = getattr(archivo, "file_id", None) or f"{archivo.name}_{archivo.size}"

                # Solo procesamos y reiniciamos el editor si es un
                # archivo distinto al último que ya cargamos. Sin este
                # control, como 'archivo' sigue presente en cada rerun,
                # el bloque se repetiría infinitamente (rerun -> sigue
                # habiendo archivo -> vuelve a "cargarlo" -> rerun...).
                if identificador != st.session_state["archivo_procesado"]:
                    contenido = archivo.read().decode("utf-8")
                    st.session_state["codigo"] = contenido
                    st.session_state["editor_version"] += 1
                    st.session_state["archivo_procesado"] = identificador
                    st.success("Archivo cargado")
                    st.rerun()

            entradas = st.text_input(
                "Valores para pedir()",
                placeholder="Ejemplo: 80,90",
            )

    with col_editor:
        st.markdown("#### 📝 Código Fuente ESP")

        codigo = st_ace(
            value=st.session_state["codigo"],
            language="python",
            theme="katzenmilch",  # tema claro/beige
            height=380,
            font_size=15,
            tab_size=4,
            show_gutter=True,
            show_print_margin=False,
            wrap=False,
            auto_update=True,  # toma los cambios mientras escribes, sin
            # necesitar clic afuera o Ctrl+Enter
            # Key dinámico: cambia cada vez que se carga un ejemplo o
            # se sube un archivo, para que el editor tome el nuevo
            # 'value' en vez de aferrarse al que tenía guardado.
            key=f"editor_{st.session_state['editor_version']}",
        )

        compilar_click = st.button(
            "▶️ Compilar y Ejecutar", type="primary", width="stretch"
        )

    with col_resultado:
        st.markdown("#### 🖥️ Resultado")

        if compilar_click:
            try:
                lista_entradas = []
                if entradas:
                    lista_entradas = [x.strip() for x in entradas.split(",")]

                resultado = compilar(codigo, entradas_simuladas=lista_entradas)
                st.session_state["resultado"] = resultado

            except Exception as e:
                st.error(str(e))

        resultado = st.session_state["resultado"]

        if resultado is None:
            st.info("Escribe código ESP y presiona compilar")
        else:
            if resultado.exito:
                st.success("✔ Compilación exitosa")
            else:
                st.error("✘ Error durante compilación")

                # Detalle inmediato de los errores, sin tener que
                # ir hasta la pestaña "Errores" más abajo.
                if getattr(resultado, "errores", None):
                    for error in resultado.errores:
                        st.markdown(
                            f'<div class="error-box">'
                            f'<b>Fase:</b> {error.get("fase", "")}<br>'
                            f'<b>Línea:</b> {error.get("linea", "")}<br>'
                            f'<b>Mensaje:</b> {error.get("mensaje", "")}'
                            f'</div>',
                            unsafe_allow_html=True,
                        )

            st.markdown("**Salida**")
            salida = (
                "\n".join(resultado.salida) if resultado.salida else "(sin salida)"
            )
            st.code(salida, language="text")

    # -------------------------------------------------
    # INSPECCIÓN DEL COMPILADOR (todas las fases juntas)
    # -------------------------------------------------
    if st.session_state.get("resultado") is not None:
        resultado = st.session_state["resultado"]

        st.divider()
        st.markdown("#### 🔍 Inspección del Compilador")
        st.markdown(pipeline_html(), unsafe_allow_html=True)

        (
            tab_tokens,
            tab_ast,
            tab_simbolos,
            tab_tac,
            tab_opt,
            tab_final,
            tab_errores,
        ) = st.tabs(
            [
                "🔤 Tokens",
                "🌳 AST",
                "🗂️ Símbolos",
                "🔧 TAC",
                "⚡ Optimización",
                "🏭 Código Final",
                "🚨 Errores",
            ]
        )

        # --- TOKENS ---
        with tab_tokens:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "El lexer toma el código fuente y lo convierte en unidades "
                    "llamadas tokens. Cada token contiene **lexema** (texto "
                    "original), **token** (categoría interna) y "
                    "**clasificación** (tipo de elemento)."
                )

            if getattr(resultado, "tokens", None):
                df_tokens = pd.DataFrame(resultado.tokens)
                # "Lexema" puede mezclar texto, números y None (el
                # token EOF no tiene lexema). pyarrow, que Streamlit usa
                # por debajo para pintar la tabla, exige un solo tipo
                # de dato por columna, así que se pasa todo a texto
                # solo para mostrarlo.
                df_tokens["Lexema"] = df_tokens["Lexema"].astype(str)
                st.dataframe(df_tokens, width="stretch", height=350)
            else:
                st.warning("No se generaron tokens")

        # --- AST ---
        with tab_ast:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "El AST (Árbol de Sintaxis Abstracta) se genera durante la "
                    "fase sintáctica y representa la estructura del programa "
                    "mediante nodos, por ejemplo una `Declaración` con su "
                    "`Tipo` y su `Valor`."
                )

            ast = getattr(resultado, "ast", None)
            if ast:
                st.markdown(ast_html(ast), unsafe_allow_html=True)
            else:
                st.warning("No se generó AST")

        # --- SÍMBOLOS ---
        with tab_simbolos:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "La tabla de símbolos almacena las variables declaradas "
                    "durante el análisis del programa: **nombre**, **tipo** y "
                    "**valor**."
                )

            if getattr(resultado, "tabla_simbolos", None):
                df_simbolos = pd.DataFrame(resultado.tabla_simbolos)
                # Esto es justo lo que estaba causando el error de pyarrow:
                # "Valor" mezcla int, float, str y bool en la misma tabla,
                # porque un programa ESP normal declara variables de
                # varios tipos ('ent', 'dec', 'txt', 'log') a la vez.
                # pyarrow exige un único tipo por columna para poder
                # renderizarla, así que se convierte a texto solo para
                # mostrarla (el valor real en el intérprete no cambia).
                df_simbolos["Valor"] = df_simbolos["Valor"].astype(str)
                st.dataframe(df_simbolos, width="stretch")
            else:
                st.info("No hay símbolos registrados")

        # --- TAC ---
        with tab_tac:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "El TAC (Código de Tres Direcciones) es una representación "
                    "intermedia que simplifica las instrucciones del programa, "
                    "dividiendo cada operación en pasos pequeños."
                )

            codigo_tac = getattr(resultado, "codigo_intermedio", None)
            if codigo_tac:
                st.code("\n".join(codigo_tac), language="text")
            else:
                st.info("No se generó código intermedio.")

        # --- OPTIMIZACIÓN ---
        with tab_opt:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "El compilador busca mejorar el código sin cambiar el "
                    "resultado. Ejemplo: `2 + 3 * 4` se convierte en `14` "
                    "mediante una técnica llamada **plegado de constantes**."
                )

            optimizaciones = getattr(resultado, "optimizaciones", None)
            if optimizaciones:
                df_opt = pd.DataFrame(optimizaciones)
                st.dataframe(df_opt, width="stretch")
            else:
                st.info("No se realizaron optimizaciones.")

        # --- CÓDIGO FINAL ---
        with tab_final:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "Esta es la salida final generada por el compilador. La "
                    "máquina virtual utiliza estas instrucciones para ejecutar "
                    "el programa."
                )

            codigo_final = getattr(resultado, "codigo_final", None)
            if codigo_final:
                st.code("\n".join(codigo_final), language="text")

                if getattr(resultado, "vm_coincide", False):
                    st.success("✔ La salida VM coincide con la ejecución original")
                else:
                    st.warning("La salida VM no fue comparada.")
            else:
                st.info("No existe código final generado.")

        # --- ERRORES ---
        with tab_errores:
            with st.expander("ℹ️ ¿Qué es esto?"):
                st.markdown(
                    "El compilador puede detectar errores **léxicos** "
                    "(caracteres no reconocidos), **sintácticos** (estructura "
                    "incorrecta) o **semánticos** (errores de significado)."
                )

            if resultado.errores:
                for error in resultado.errores:
                    st.markdown(
                        f'<div class="error-box">'
                        f'<b>Fase:</b> {error.get("fase", "")}<br>'
                        f'<b>Línea:</b> {error.get("linea", "")}<br>'
                        f'<b>Mensaje:</b> {error.get("mensaje", "")}'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
            else:
                st.success("✔ No se encontraron errores")


# =====================================================
# MANUAL DE USUARIO
# =====================================================

with tab_manual:
    st.markdown("### 📖 Manual de Usuario")
    st.markdown(
        "Aquí se encuentra la documentación del lenguaje ESP: estructura del "
        "programa, declaración de variables, condicionales, ciclos y entrada/"
        "salida de datos."
    )

    if PDF_BYTES:
        pdf_view = (
            f'<iframe src="data:application/pdf;base64,{PDF_BASE64}" '
            f'width="100%" height="700px" style="border-radius:15px"></iframe>'
        )
        st.markdown(pdf_view, unsafe_allow_html=True)

        st.download_button(
            "📥 Descargar Manual",
            data=PDF_BYTES,
            file_name="Manual_Usuario_ESP.pdf",
            mime="application/pdf",
        )
    else:
        st.warning("No se encontró Manual_Usuario_ESP.pdf")