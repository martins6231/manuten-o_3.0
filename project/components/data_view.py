from datetime import datetime

import pandas as pd
import streamlit as st

from utils.calculations import calculate_shifts_distribution
from utils.data_processing import filter_data, to_excel_bytes
from utils.visualizations import (
    create_hourly_chart,
    create_machine_summary_chart,
    create_shifts_distribution_chart,
    create_weekday_chart,
)

WEEKDAY_PT = {
    0: "Segunda",
    1: "Terça",
    2: "Quarta",
    3: "Quinta",
    4: "Sexta",
    5: "Sábado",
    6: "Domingo",
}
WEEKDAY_ORDER = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"]


def show_data_view():
    """Exibe a exploração tabular, resumo por máquina e distribuições temporais."""
    if st.session_state.df is None:
        st.warning("Nenhum dado carregado. Vá ao **Painel Principal** e envie o relatório Excel.")
        return

    df = st.session_state.df
    st.markdown('<div class="section-title">Visualização e Exploração dos Dados</div>', unsafe_allow_html=True)

    with st.container(border=True):
        col1, col2, col3 = st.columns(3)
        with col1:
            available_machines = ["Todas"] + sorted(df["Máquina"].unique().tolist())
            machine_filter = st.selectbox("Filtrar por Máquina", available_machines, key="dv_machine")
        with col2:
            available_months = ["Todos"] + sorted(df["Ano-Mês"].unique().tolist())
            month_filter = st.selectbox("Filtrar por Mês", available_months, key="dv_month")
        with col3:
            use_date_range = st.checkbox("Usar intervalo de datas", key="dv_use_range")
            start_dt = end_dt = None
            if use_date_range:
                min_d = df["Inicio"].min().date()
                max_d = df["Inicio"].max().date()
                s_d = st.date_input("Data Inicial", value=min_d, min_value=min_d, max_value=max_d, key="dv_s")
                e_d = st.date_input("Data Final", value=max_d, min_value=min_d, max_value=max_d, key="dv_e")
                if s_d > e_d:
                    st.error("A data inicial não pode ser posterior à data final.")
                else:
                    start_dt = datetime.combine(s_d, datetime.min.time())
                    end_dt = datetime.combine(e_d, datetime.max.time())

        filtered_df = filter_data(
            df,
            machine=machine_filter,
            month=None if use_date_range else month_filter,
            start_date=start_dt,
            end_date=end_dt,
        )

        st.markdown(f"**Mostrando {len(filtered_df):,} registros**")

        display_cols = [
            c for c in ["Máquina", "Inicio", "Fim", "Duracao_Min", "Parada", "Área Responsável"]
            if c in filtered_df.columns
        ]
        st.dataframe(
            filtered_df[display_cols],
            column_config={
                "Duracao_Min": st.column_config.NumberColumn("Duração (min)", format="%.1f"),
            },
            use_container_width=True,
            hide_index=True,
            height=380,
        )

        st.download_button(
            label="📥 Baixar Dados Filtrados (.xlsx)",
            data=to_excel_bytes(filtered_df, "DadosFiltrados"),
            file_name="dados_filtrados.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    if filtered_df.empty:
        st.info("Nenhum registro encontrado para os filtros aplicados.")
        return

    # ----- RESUMO POR MÁQUINA -----
    st.markdown('<div class="section-title">Resumo por Máquina</div>', unsafe_allow_html=True)
    with st.container(border=True):
        machine_summary = (
            filtered_df.groupby("Máquina", as_index=False)
            .agg(
                Ocorrências=("Duracao_Min", "count"),
                **{
                    "Duração Total (min)": ("Duracao_Min", "sum"),
                    "Duração Média (min)": ("Duracao_Min", "mean"),
                },
            )
            .sort_values("Duração Total (min)", ascending=False)
        )

        st.dataframe(
            machine_summary,
            column_config={
                "Ocorrências": st.column_config.NumberColumn("Ocorrências", format="%d"),
                "Duração Total (min)": st.column_config.NumberColumn("Duração Total (min)", format="%.1f"),
                "Duração Média (min)": st.column_config.NumberColumn("Duração Média (min)", format="%.1f"),
            },
            use_container_width=True,
            hide_index=True,
        )

        fig_mach = create_machine_summary_chart(machine_summary)
        if fig_mach:
            st.plotly_chart(fig_mach, use_container_width=True)

        st.download_button(
            label="📥 Baixar Resumo por Máquina (.xlsx)",
            data=to_excel_bytes(machine_summary, "ResumoMaquinas"),
            file_name="resumo_por_maquina.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    # ----- ANÁLISES ADICIONAIS -----
    st.markdown('<div class="section-title">Análises por Dia, Hora e Turno</div>', unsafe_allow_html=True)
    with st.container(border=True):
        tab1, tab2, tab3 = st.tabs([
            "📅 Dia da Semana",
            "🕒 Hora do Dia",
            "🔄 Turnos de Trabalho",
        ])

        with tab1:
            day_names = filtered_df["Inicio"].dt.dayofweek.map(WEEKDAY_PT)
            weekday_df = (
                pd.DataFrame({"Dia da Semana": day_names, "Duracao_Min": filtered_df["Duracao_Min"]})
                .groupby("Dia da Semana")
                .agg(
                    Ocorrências=("Duracao_Min", "count"),
                    **{"Duração Total (min)": ("Duracao_Min", "sum")},
                )
                .reindex(WEEKDAY_ORDER, fill_value=0)
                .reset_index()
            )
            fig_day = create_weekday_chart(weekday_df)
            if fig_day:
                st.plotly_chart(fig_day, use_container_width=True)
            st.dataframe(
                weekday_df,
                column_config={"Duração Total (min)": st.column_config.NumberColumn(format="%.1f")},
                use_container_width=True,
                hide_index=True,
            )

        with tab2:
            hourly_df = (
                filtered_df.groupby(filtered_df["Inicio"].dt.hour)
                .agg(
                    Ocorrências=("Duracao_Min", "count"),
                    **{"Duração Total (min)": ("Duracao_Min", "sum")},
                )
                .reindex(range(24), fill_value=0)
                .reset_index()
                .rename(columns={"Inicio": "Hora"})
            )
            fig_hour = create_hourly_chart(hourly_df)
            if fig_hour:
                st.plotly_chart(fig_hour, use_container_width=True)
            st.dataframe(
                hourly_df,
                column_config={"Duração Total (min)": st.column_config.NumberColumn(format="%.1f")},
                use_container_width=True,
                hide_index=True,
            )

        with tab3:
            shifts_df = calculate_shifts_distribution(filtered_df)
            fig_shifts = create_shifts_distribution_chart(shifts_df)
            if fig_shifts:
                st.plotly_chart(fig_shifts, use_container_width=True)
            st.dataframe(
                shifts_df,
                column_config={
                    "Ocorrencias": st.column_config.NumberColumn("Ocorrências", format="%d"),
                    "Duracao_Min": st.column_config.NumberColumn("Duração Total (min)", format="%.1f"),
                },
                use_container_width=True,
                hide_index=True,
            )
