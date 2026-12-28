import streamlit as st
from streamlit_option_menu import option_menu

from components.about import show_about
from components.comparison import show_comparison
from components.dashboard import show_dashboard
from components.data_view import show_data_view
from utils.styles import apply_styles

# ----- CONFIGURAÇÃO DA PÁGINA -----
st.set_page_config(
    page_title="Análise de Eficiência de Máquinas",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="collapsed",
)

apply_styles()

# ----- ESTADO DA SESSÃO -----
DEFAULT_STATE = {
    "df": None,
    "uploaded_file_sig": None,
    "resultados": None,
    "comparison_data": None,
    "classification_config": None,
}
for key, default_val in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = default_val

# ----- CABEÇALHO -----
LOGO_URL = "https://raw.githubusercontent.com/martins6231/app_atd/main/britvic_logo.png"
col_logo, col_title, col_spacer = st.columns([1.2, 4, 1.2])
with col_logo:
    st.image(LOGO_URL, width=180)
with col_title:
    st.markdown(
        '<div class="main-title">Análise de Eficiência de Máquinas</div>',
        unsafe_allow_html=True,
    )

# ----- MENU DE NAVEGAÇÃO -----
selected = option_menu(
    menu_title=None,
    options=[
        "Painel Principal",
        "Análise Comparativa",
        "Visualização de Dados",
        "Informações",
    ],
    icons=["speedometer2", "graph-up-arrow", "table", "info-circle"],
    default_index=0,
    orientation="horizontal",
    styles={
        "container": {
            "padding": "4px!important",
            "background-color": "#ffffff",
            "border-radius": "10px",
            "margin-bottom": "20px",
            "border": "1px solid #e9ecef",
        },
        "icon": {"color": "#2a9d8f", "font-size": "15px"},
        "nav-link": {
            "font-size": "14px",
            "text-align": "center",
            "margin": "0px",
            "--hover-color": "#f1f3f5",
            "color": "#2c3e50",
        },
        "nav-link-selected": {
            "background-color": "#2a9d8f",
            "color": "white",
            "font-weight": "600",
        },
    },
)

if selected == "Painel Principal":
    show_dashboard()
elif selected == "Análise Comparativa":
    show_comparison()
elif selected == "Visualização de Dados":
    show_data_view()
elif selected == "Informações":
    show_about()

# ----- RODAPÉ -----
st.markdown(
    """
    <div class="footer">
        <p>© 2026 Análise de Eficiência de Máquinas | Desenvolvido por Matheus Martins Lopes em Streamlit</p>
        <p><small>Versão 4.0.0 | Eficiência (M / G) e KPIs em Minutos</small></p>
    </div>
    """,
    unsafe_allow_html=True,
)
