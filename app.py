# -*- coding: utf-8 -*-
"""
app.py
Interfaz visual en Streamlit para el Mini Compilador de MiniLang ESP.
Creado por: Genesis & Anny · IS913 Diseño de Compiladores · UNAH
"""

import base64
import pathlib
import pandas as pd
import streamlit as st

from compiler import compilar

st.set_page_config(
    page_title="MiniLang ESP",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="collapsed",  # Oculto por defecto para limpiar la interfaz inicial
)

# ---------------------------------------------------------------------------
# Estilos CSS (Tema Pastel, Limpio, Moderno y Sin Barra Lateral Pesada)
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp { background: #fdfcff; color: #4a5568; font-family: 'Inter', sans-serif; }
    [data-testid="stSidebar"] { display: none; }

    .hero-container {
        background: linear-gradient(135deg, #f3e8ff 0%, #e0f2fe 100%);
        border: 1px solid #e2e8f0;
        border-radius: 20px;
        padding: 2rem 2.5rem;
        margin-bottom: 1.5rem;
        box-shadow: 0 10px 25px -5px rgba(216, 180, 254, 0.2);
        display: flex;
        justify-content: space-between;
        align-items: center;
    }
    .titulo-esp {
        font-size: 2.5rem;
        font-weight: 800;
        letter-spacing: -0.02em;
        color: #6b21a8;
        margin-bottom: 0px;
    }
    .subtitulo-esp {
        color: #475569;
        font-size: 1rem;
        margin-top: 0.4rem;
        margin-bottom: 0;
        font-weight: 500;
    }

    .tarjeta {
        background: #ffffff;
        border: 1px solid #e9d5ff;
        border-radius: 16px;
        padding: 1.5rem;
        margin-bottom: 1.2rem;
        box-shadow: 0 4px 12px rgba(216, 180, 254, 0.15);
    }
    .tarjeta h4 {
        margin-top: 0;
        color: #581c87;
        font-weight: 700;
        font-size: 1.2rem;
        border-bottom: 2px solid #f3e8ff;
        padding-bottom: 0.75rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 0.5rem;
    }

    .badge-ok {
        background: #dcfce7; color: #166534; border: 1px solid #bbf7d0;
        padding: 6px 16px; border-radius: 999px; font-weight: 600; font-size: 0.9rem;
        display: inline-flex; align-items: center; gap: 0.4rem;
    }
    .badge-error {
        background: #fee2e2; color: #991b1b; border: 1px solid #fecaca;
        padding: 6px 16px; border-radius: 999px; font-weight: 600; font-size: 0.9rem;
        display: inline-flex; align-items: center; gap: 0.4rem;
    }

    .consola {
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        border-radius: 10px;
        padding: 1.2rem;
        font-family: 'JetBrains Mono', monospace;
        color: #0f766e;
        min-height: 140px;
        max-height: 250px;
        overflow-y: auto;
        white-space: pre-wrap;
        font-size: 0.95rem;
    }
    .error-box {
        background: #fff1f2;
        border-left: 4px solid #f43f5e;
        border-radius: 6px;
        padding: 0.8rem 1rem;
        color: #be123c;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.9rem;
        margin-bottom: 0.6rem;
        border: 1px solid #ffe4e6;
    }

    .stTextArea textarea {
        font-family: 'JetBrains Mono', monospace !important;
        font-size: 0.95rem !important;
        background-color: #faf5ff !important;
        color: #3b0764 !important;
        border: 1px solid #d8b4fe !important;
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Manual de usuario: se carga UNA VEZ desde el archivo que viaja con el
# proyecto (Manual_Usuario_ESP.pdf). Cualquier persona que abra la app ve el
# manual de inmediato, sin tener que subir nada — el PDF ya viene incluido.
# ---------------------------------------------------------------------------
RUTA_MANUAL_PDF = pathlib.Path(__file__).parent / "Manual_Usuario_ESP.pdf"


@st.cache_data
def cargar_manual_pdf_base64():
    if RUTA_MANUAL_PDF.exists():
        datos = RUTA_MANUAL_PDF.read_bytes()
        return datos, base64.b64encode(datos).decode("utf-8")
    return None, None


MANUAL_PDF_BYTES, MANUAL_PDF_BASE64 = cargar_manual_pdf_base64()

# ---------------------------------------------------------------------------
# Función para formatear recursivamente el AST basado en esp_ast.py
# ---------------------------------------------------------------------------
def formatear_ast(nodo, nivel=0):
    if nodo is None:
        return "  " * nivel + "• None\n"

    prefijo = "  " * nivel
    resultado = ""
    nombre_clase = type(nodo).__name__
    linea_info = f" (Línea {getattr(nodo, 'linea', '?')})" if hasattr(nodo, 'linea') else ""

    if nombre_clase == "Programa":
        resultado += f"{prefijo}🌳 Programa{linea_info}\n"
        for inst in getattr(nodo, 'instrucciones', []):
            resultado += formatear_ast(inst, nivel + 1)
    elif nombre_clase == "Declaracion":
        resultado += f"{prefijo}📌 Declaración [{getattr(nodo, 'tipo', '')}] '{getattr(nodo, 'nombre', '')}'{linea_info}\n"
        if getattr(nodo, 'expr', None):
            resultado += f"{prefijo}  └── Valor:\n"
            resultado += formatear_ast(nodo.expr, nivel + 2)
    elif nombre_clase == "Asignacion":
        resultado += f"{prefijo}✏️ Asignación '{getattr(nodo, 'nombre', '')}'{linea_info}\n"
        if getattr(nodo, 'expr', None):
            resultado += formatear_ast(nodo.expr, nivel + 1)
    elif nombre_clase == "Si":
        resultado += f"{prefijo}🔀 Condicional (Si){linea_info}\n"
        resultado += f"{prefijo}  ├── Condición:\n"
        resultado += formatear_ast(nodo.condicion, nivel + 2)
        resultado += f"{prefijo}  ├── Bloque Sí:\n"
        for inst in getattr(nodo, 'bloque_si', []):
            resultado += formatear_ast(inst, nivel + 2)
        if getattr(nodo, 'bloque_sino', None):
            resultado += f"{prefijo}  └── Bloque Sino:\n"
            for inst in nodo.bloque_sino:
                resultado += formatear_ast(inst, nivel + 2)
    elif nombre_clase == "Ciclo":
        resultado += f"{prefijo}🔄 Ciclo (Mientras){linea_info}\n"
        resultado += f"{prefijo}  ├── Condición:\n"
        resultado += formatear_ast(nodo.condicion, nivel + 2)
        resultado += f"{prefijo}  └── Bloque:\n"
        for inst in getattr(nodo, 'bloque', []):
            resultado += formatear_ast(inst, nivel + 2)
    elif nombre_clase == "Veces":
        resultado += f"{prefijo}🔁 Ciclo (Veces / For){linea_info}\n"
        resultado += f"{prefijo}  ├── Inicialización:\n"
        resultado += formatear_ast(getattr(nodo, 'inicializacion', None), nivel + 2)
        resultado += f"{prefijo}  ├── Condición:\n"
        resultado += formatear_ast(getattr(nodo, 'condicion', None), nivel + 2)
        resultado += f"{prefijo}  └── Bloque:\n"
        for inst in getattr(nodo, 'bloque', []):
            resultado += formatear_ast(inst, nivel + 2)
    elif nombre_clase == "Ver":
        resultado += f"{prefijo}👁️ Imprimir (Ver){linea_info}\n"
        resultado += formatear_ast(nodo.expr, nivel + 1)
    elif nombre_clase == "Pedir":
        resultado += f"{prefijo}📥 Leer (Pedir) '{getattr(nodo, 'nombre', '')}'{linea_info}\n"
    elif nombre_clase == "Numero":
        resultado += f"{prefijo}🔢 Número: {getattr(nodo, 'valor', '')}{linea_info}\n"
    elif nombre_clase == "Cadena":
        resultado += f"{prefijo}💬 Cadena: \"{getattr(nodo, 'valor', '')}\"{linea_info}\n"
    elif nombre_clase == "Booleano":
        resultado += f"{prefijo}⚖️ Booleano: {getattr(nodo, 'valor', '')}{linea_info}\n"
    elif nombre_clase == "Identificador":
        resultado += f"{prefijo}🏷️ Variable: {getattr(nodo, 'nombre', '')}{linea_info}\n"
    elif nombre_clase == "OperacionBinaria":
        resultado += f"{prefijo}⚙️ Op. Binaria [{getattr(nodo, 'operador', '')}]{linea_info}\n"
        resultado += formatear_ast(nodo.izquierda, nivel + 1)
        resultado += formatear_ast(nodo.derecha, nivel + 1)
    elif nombre_clase == "OperacionUnaria":
        resultado += f"{prefijo}⚡ Op. Unaria [{getattr(nodo, 'operador', '')}]{linea_info}\n"
        resultado += formatear_ast(nodo.expr, nivel + 1)
    else:
        resultado += f"{prefijo}📦 {nombre_clase}{linea_info}\n"
    return resultado

# ---------------------------------------------------------------------------
# Ejemplos predefinidos
# ---------------------------------------------------------------------------
EJEMPLO_BASICO = """inicio() {
    ent edad = 20;
    dec promedio = 85.5;
    txt nombre = "Ana";

    si (edad > 18 y edad < 65) {
        ver("Usuario válido en MiniLang");
    } sino {
        ver("Edad fuera de rango");
    }
}
"""

EJEMPLO_CICLOS = """inicio() {
    ent contador = 0;
    ciclo (contador < 5) {
        ver("Valor iteración: " + contador);
        contador = contador + 1;
    }

    veces (ent i = 0; i < 3; i = i + 1) {
        ver("Bucle veces: " + i);
    }
}
"""

EJEMPLO_PEDIR = """inicio() {
    ent nota;
    pedir(nota);

    si (nota >= 60) {
        ver("¡Aprobado con éxito!");
    } sino {
        ver("Reprobado");
    }
}
"""

EJEMPLO_OPTIMIZACION = """inicio() {
    ent resultado_fijo = 2 + 3 * 4;
    txt saludo = "Hola " + "Mundo";
    ver(resultado_fijo);
    ver(saludo);
}
"""

EJEMPLOS = {
    "✨ Básico (Variables y Condicionales)": EJEMPLO_BASICO,
    "🔄 Ciclos (While & For / veces)": EJEMPLO_CICLOS,
    "📥 Entrada interactiva (pedir)": EJEMPLO_PEDIR,
    "⚡ Optimización (constantes plegadas)": EJEMPLO_OPTIMIZACION,
}

if "codigo" not in st.session_state:
    st.session_state["codigo"] = EJEMPLO_BASICO

# ---------------------------------------------------------------------------
# Encabezado Hero con Créditos para Genesis y Anny
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-container">
        <div>
            <p class="titulo-esp">🌸 MiniLang ESP</p>
            <p class="subtitulo-esp">Compilador Didáctico e Interactivo · IS913 Diseño de Compiladores · UNAH<br>
            <span style="color: #7c3aed; font-size: 0.9rem; font-weight: 600;">Creado por Genesis & Anny</span></p>
        </div>
        <div style="text-align: right; background: rgba(255,255,255,0.7); padding: 10px 18px; border-radius: 12px; border: 1px solid #e9d5ff;">
            <span style="font-size: 0.8rem; color: #6b21a8; font-weight: 700; display: block;">✨ PIPELINE ACTIVO</span>
            <span style="font-size: 0.75rem; color: #475569;">Léxico ➔ Sintáctico ➔ Semántico ➔ TAC ➔ Optimización ➔ VM</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Pestañas principales de navegación superior (Incluyendo Manual en PDF)
# ---------------------------------------------------------------------------
tab_compilador, tab_manual = st.tabs(["🖥️ Entorno de Ejecución y Pruebas", "📖 Manual de Uso del Compilador"])

with tab_compilador:
    col_ctrl1, col_ctrl2, col_ctrl3 = st.columns([2, 2, 2], gap="small")

    with col_ctrl1:
        ejemplo_sel = st.selectbox("📂 Cargar ejemplo predefinido:", list(EJEMPLOS.keys()), label_visibility="collapsed")
        if st.button("📥 Cargar Ejemplo en el Editor", use_container_width=True, type="secondary"):
            st.session_state["codigo"] = EJEMPLOS[ejemplo_sel]
            st.rerun()

    with col_ctrl2:
        archivo_subido = st.file_uploader(
            "Subir archivo fuente (.esp / .txt)",
            type=["esp", "txt", "code"],
            help="Sube un archivo de texto con código MiniLang ESP.",
            label_visibility="collapsed"
        )
        if archivo_subido is not None:
            codigo_leido = archivo_subido.read().decode("utf-8")
            st.session_state["codigo"] = codigo_leido
            st.success(f"¡'{archivo_subido.name}' cargado!")
            st.rerun()

    with col_ctrl3:
        entradas_txt = st.text_input(
            "Entradas para pedir() separadas por coma",
            value=st.session_state.get("entradas_txt", ""),
            placeholder="Valores para pedir() (ej: 85, 90)",
            key="input_entradas_txt"
        )

    st.markdown("<div style='margin-top: 1rem;'></div>", unsafe_allow_html=True)

    col_editor, col_resultado = st.columns(2, gap="medium")

    with col_editor:
        st.markdown('<div class="tarjeta">', unsafe_allow_html=True)
        st.markdown("#### 📝 Código Fuente (MiniLang ESP)")
        codigo = st.text_area(
            "editor",
            value=st.session_state["codigo"],
            height=390,
            label_visibility="collapsed",
            key="editor_codigo",
        )
        st.markdown("<div style='margin-top: 0.8rem;'></div>", unsafe_allow_html=True)
        compilar_click = st.button("▶️ Compilar y Ejecutar Pipeline", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_resultado:
        st.markdown('<div class="tarjeta">', unsafe_allow_html=True)
        st.markdown("#### 📤 Consola y Estado de Compilación")

        if compilar_click:
            texto_ent = entradas_txt.replace(",", "\n")
            entradas = [l.strip() for l in texto_ent.splitlines() if l.strip()] if texto_ent else []
            resultado = compilar(codigo, entradas_simuladas=entradas)
            st.session_state["resultado"] = resultado

        resultado = st.session_state.get("resultado")

        if resultado is None:
            st.info("💡 Escribe o carga un fragmento de código y presiona **Compilar y Ejecutar Pipeline**.")
            st.markdown("<div style='height: 195px;'></div>", unsafe_allow_html=True)
        else:
            if resultado.exito:
                st.markdown('<div style="margin-bottom: 0.8rem;"><span class="badge-ok">✔ Compilación y Ejecución Exitosa</span></div>', unsafe_allow_html=True)
            else:
                fase_err = getattr(resultado, 'fase_alcanzada', 'Desconocida')
                st.markdown(f'<div style="margin-bottom: 0.8rem;"><span class="badge-error">✘ Interrumpido en fase: {fase_err}</span></div>', unsafe_allow_html=True)

            st.markdown("**🖥️ Salida Estándar (`ver`)**")
            contenido_consola = "\n".join(resultado.salida) if resultado.salida else "(Sin salida impresa en consola)"
            st.markdown(f'<div class="consola">{contenido_consola}</div>', unsafe_allow_html=True)

            if resultado.errores:
                st.markdown("<div style='margin-top: 0.8rem;'></div>", unsafe_allow_html=True)
                st.markdown("**🚨 Errores Detectados en el Análisis**")
                for err in resultado.errores:
                    st.markdown(
                        f'<div class="error-box"><b>[{err.get("fase", "Error")}]</b> Línea {err.get("linea", "?")}: '
                        f'{err.get("mensaje", str(err))}</div>',
                        unsafe_allow_html=True,
                    )

        st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.get("resultado") is not None:
        resultado = st.session_state["resultado"]

        st.markdown("---")
        st.markdown("### 🔍 Inspección Profunda del Compilador (Fases del Pipeline)")
        st.caption(
            "El orden real de las fases es: Léxico → Sintáctico → Semántico/Ejecución → "
            "**Código Intermedio (TAC)** → **Optimización** → Código Final. Por eso el TAC "
            "de abajo se muestra *sin* optimizar, y el código final ya *con* las optimizaciones aplicadas."
        )

        tab_tokens, tab_ast, tab_simbolos, tab_tac, tab_opt, tab_final = st.tabs(
            [
                "🔤 Léxico (Tokens)",
                "🌳 Árbol de Sintaxis (AST)",
                "🗂️ Tabla de Símbolos",
                "🔧 Código Intermedio (TAC)",
                "⚡ Optimización",
                "🏭 Código Final (VM)",
            ]
        )

        with tab_tokens:
            if getattr(resultado, 'tokens', None):
                df_tokens = pd.DataFrame(resultado.tokens)
                st.dataframe(df_tokens, use_container_width=True, height=280)
            else:
                st.info("No hay tokens generados.")

        with tab_ast:
            st.info(
                "🌳 **Árbol Sintáctico Abstracto (AST):** jerarquía de nodos producida por "
                "el parser. Este árbol ya refleja las optimizaciones aplicadas (fase 5)."
            )
            ast_data = getattr(resultado, 'ast', None)
            if ast_data:
                texto_arbol = formatear_ast(ast_data)
                st.code(texto_arbol, language="text")
            else:
                st.warning("⚠️ No se generó un AST válido (revisa si hay errores léxicos/sintácticos).")

        with tab_simbolos:
            if getattr(resultado, 'tabla_simbolos', None):
                df_simbolos = pd.DataFrame(resultado.tabla_simbolos)
                st.dataframe(df_simbolos, use_container_width=True, height=250)
            else:
                st.info("La tabla de símbolos se encuentra vacía.")

        with tab_tac:
            st.info("🔧 **Código de Tres Direcciones (TAC), SIN optimizar todavía** — se genera antes de la fase de optimización.")
            if getattr(resultado, 'codigo_intermedio', None):
                st.code("\n".join(resultado.codigo_intermedio), language="text")
            else:
                st.info("No se generó Código de Tres Direcciones.")

        with tab_opt:
            st.info("⚡ **Plegado de constantes (Constant Folding):** ocurre DESPUÉS del código intermedio, sobre el AST.")
            if getattr(resultado, 'optimizaciones', None):
                df_opt = pd.DataFrame(resultado.optimizaciones)
                st.dataframe(df_opt, use_container_width=True, height=250)
            else:
                st.info("No se identificaron expresiones candidatas a optimización estática.")

        with tab_final:
            st.info("🏭 **Código final (bytecode), YA optimizado** — ejecutado y verificado con nuestra propia máquina virtual.")
            if getattr(resultado, 'codigo_final', None):
                st.code("\n".join(resultado.codigo_final), language="text")
                if resultado.vm_coincide:
                    st.success("✔ La salida de la máquina virtual coincide exactamente con la del intérprete.")
                elif resultado.vm_coincide is False:
                    st.error("✘ La salida de la VM NO coincide con la del intérprete.")
            else:
                st.info("No se generó código final de máquina virtual.")

# ---------------------------------------------------------------------------
# Pestaña del Manual de Uso: el PDF oficial ya viene incluido con el
# proyecto (Manual_Usuario_ESP.pdf) y se muestra automáticamente — nadie
# tiene que subir nada para poder consultarlo.
# ---------------------------------------------------------------------------
with tab_manual:
    st.markdown("## 📖 Manual de Uso e Instrucciones del Compilador MiniLang ESP")
    st.markdown(
        "Este es el manual oficial del proyecto. Si no sabes cómo escribir código en "
        "MiniLang ESP o cómo usar esta aplicación, aquí encontrarás todo explicado."
    )

    if MANUAL_PDF_BYTES:
        col_pdf_ver, col_pdf_info = st.columns([2, 1], gap="medium")

        with col_pdf_ver:
            st.markdown('<div class="tarjeta">', unsafe_allow_html=True)
            st.markdown("#### 👁️ Manual de Usuario")
            pdf_display = (
                f'<iframe src="data:application/pdf;base64,{MANUAL_PDF_BASE64}" '
                f'width="100%" height="640px" style="border-radius: 10px; border: 1px solid #e9d5ff;"></iframe>'
            )
            st.markdown(pdf_display, unsafe_allow_html=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with col_pdf_info:
            st.markdown('<div class="tarjeta">', unsafe_allow_html=True)
            st.markdown("#### 📥 Descargar")
            st.download_button(
                label="Descargar Manual (PDF)",
                data=MANUAL_PDF_BYTES,
                file_name="Manual_Usuario_ESP.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
            st.markdown("</div>", unsafe_allow_html=True)

            st.markdown('<div class="tarjeta">', unsafe_allow_html=True)
            st.markdown("#### 💡 Guía Rápida")
            st.markdown(
                """
                1. **Edición:** escribe tu código en el editor o carga un ejemplo.
                2. **Archivos:** puedes subir un `.esp`/`.txt` con el botón superior.
                3. **Ejecución:** presiona **Compilar y Ejecutar Pipeline**.
                4. **Inspección:** explora las pestañas de Tokens, AST, TAC,
                   Optimización y Código Final para ver cada fase por dentro.
                """
            )
            st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.error(
            "⚠️ No se encontró el archivo Manual_Usuario_ESP.pdf junto a esta app. "
            "Asegúrate de que el PDF esté en la misma carpeta que app.py al desplegar."
        )
