import pandas as pd
import streamlit as st


def show_about():
    """Exibe a documentação de regras de cálculo e formato dos dados."""
    st.markdown('<div class="section-title">Sobre a Aplicação</div>', unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown(
            """
            ### 🏭 Análise de Eficiência de Máquinas (v4.0)
            Ferramenta desenvolvida para análise operacional e de manutenção industrial,
            com cálculo de **Eficiência pela cascata OEE ($M / G$)** e indicadores de confiabilidade
            (**MTBF** e **MTTR**) padronizados em **minutos**.
            """
        )

    with st.container(border=True):
        st.markdown("### 📐 Fórmulas Utilizadas")
        st.markdown(
            """
            A cascata de tempos segue exatamente a estrutura do relatório OEE:

            1. **$A$ (Horas Totais):** Dias do período $\\times 1.440\\text{ min} \\times \\text{Nº de Máquinas}$
            2. **$C$ (Horas Disponíveis):** $A - B\\text{ (Corporativas)} - SS\\text{ (Sem Sistema)}$
            3. **$E$ (Horas Utilizadas):** $C - D\\text{ (Programadas)}$
            4. **$G$ (Horas Produtivas):** $E - F\\text{ (Externas)}$
            5. **$I$ (Horas de Envase):** $G - H\\text{ (Paradas Corretivas)}$
            6. **$M$ (Prod. Líquida):** $I - J\\text{ (Perda de Velocidade)} - L\\text{ (Perda de Qualidade)}$

            **Indicadores:**
            - **Eficiência:** $M / G \\times 100$
            - **Disponibilidade:** $G / C \\times 100$
            - **OEE:** $M / C \\times 100$
            - **TEEP:** $M / A \\times 100$
            - **MTBF (min):** $(G - H) / N_{\\text{corretivas}}$
            - **MTTR (min):** $H / N_{\\text{corretivas}}$
            """
        )

    with st.container(border=True):
        st.markdown("### 📋 Formato do Arquivo Excel")
        st.markdown(
            """
            O sistema aceita arquivos `.xlsx` ou `.xls` com as colunas abaixo (com ou sem acento):
            - **Máquina:** Código (`78`, `79`, `80`, `89`, `91`) ou nome da linha
            - **Inicio** (ou **Início**): Data e hora de início da parada
            - **Fim:** Data e hora de encerramento da parada
            - **Duração:** Tempo da parada (`HH:MM:SS`, formato hora do Excel ou `timedelta`)
            - **Parada:** Motivo/causa da parada
            - **Área Responsável:** Setor responsável (e opcionalmente uma coluna de classificação da cascata)
            """
        )

        example_data = pd.DataFrame(
            {
                "Máquina": [78, 79, 80, 89, 91],
                "Inicio": pd.date_range(start="2026-11-01 08:00:00", periods=5, freq="D"),
                "Fim": pd.date_range(start="2026-11-01 08:45:00", periods=5, freq="D"),
                "Duração": ["00:45:00"] * 5,
                "Parada": [
                    "Falha Sensor",
                    "Troca de Bobina",
                    "Falta de Insumos",
                    "Falha Elétrica",
                    "Parada Programada",
                ],
                "Área Responsável": [
                    "Manutenção",
                    "Operação",
                    "Externa",
                    "Manutenção",
                    "PCP",
                ],
            }
        )
        st.dataframe(example_data, use_container_width=True, hide_index=True)
