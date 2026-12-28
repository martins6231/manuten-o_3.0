from datetime import datetime

import pandas as pd
import streamlit as st

from utils.calculations import (
    calculate_efficiency_waterfall,
    calculate_monthly_metrics,
    calculate_mtbf_mttr,
    calculate_scheduled_time,
    calculate_stoppage_by_area,
    calculate_total_stoppage_time_by_area,
    generate_recommendations,
    identify_critical_stoppages,
    most_frequent_stoppages,
    pareto_stoppage_causes,
)
from utils.data_processing import (
    detect_classification_column,
    filter_data,
    format_minutes_as_hm,
    get_month_name,
    load_and_process_excel,
    suggest_waterfall_defaults,
    to_excel_bytes,
)
from utils.visualizations import (
    create_area_pie_chart,
    create_area_time_chart,
    create_critical_areas_pie_chart,
    create_critical_stoppages_chart,
    create_duration_distribution_chart,
    create_monthly_duration_chart,
    create_occurrences_chart,
    create_oee_waterfall_chart,
    create_pareto_chart,
)


def _render_waterfall_config(df: pd.DataFrame) -> tuple[dict, float, float, float]:
    """Configuração das categorias da cascata OEE (B, SS, D, F, J, L) e limite crítico."""
    candidate_cols = [
        c for c in df.columns
        if c not in {"Inicio", "Fim", "Duração", "Duracao_Min", "Duracao_Horas", "Ano", "Mês", "Semana", "Dia_Semana", "Hora"}
        and df[c].nunique(dropna=True) <= 50
    ]
    if "Área Responsável" not in candidate_cols and "Área Responsável" in df.columns:
        candidate_cols.insert(0, "Área Responsável")

    if st.session_state.classification_config is None:
        default_col = detect_classification_column(df)
        st.session_state.classification_config = suggest_waterfall_defaults(df, default_col)

    cfg = st.session_state.classification_config

    with st.expander("⚙️ Configuração do Cálculo de Eficiência (Cascata OEE) e Perdas", expanded=False):
        st.caption(
            "Defina quais categorias do relatório são descontadas antes das **Horas Produtivas (G)**. "
            "Tudo que não for marcado abaixo entra automaticamente como **Paradas Corretivas (H)** "
            "para o cálculo de **Eficiência (M / G)**, **MTBF** e **MTTR**."
        )

        default_idx = candidate_cols.index(cfg["class_col"]) if cfg["class_col"] in candidate_cols else 0
        class_col = st.selectbox(
            "Coluna usada para classificar as paradas",
            candidate_cols,
            index=default_idx,
            key="cfg_class_col",
        )

        # Recalcula sugestões se o usuário trocou de coluna
        if class_col != cfg["class_col"]:
            cfg = suggest_waterfall_defaults(df, class_col)
            st.session_state.classification_config = cfg

        options = sorted(df[class_col].dropna().astype(str).str.strip().unique().tolist())

        c1, c2 = st.columns(2)
        with c1:
            corp = st.multiselect(
                "B — Paradas Corporativas (descontadas de A)",
                options,
                default=[v for v in cfg["corporativa"] if v in options],
                key="cfg_corp",
            )
            ss = st.multiselect(
                "SS — Sem Sistema (descontadas de A)",
                options,
                default=[v for v in cfg["sem_sistema"] if v in options],
                key="cfg_ss",
            )
        with c2:
            prog = st.multiselect(
                "D — Paradas Programadas (descontadas de C)",
                options,
                default=[v for v in cfg["programada"] if v in options],
                key="cfg_prog",
            )
            ext = st.multiselect(
                "F — Paradas Externas (descontadas de E)",
                options,
                default=[v for v in cfg["externa"] if v in options],
                key="cfg_ext",
            )

        st.markdown("---")
        p1, p2, p3 = st.columns(3)
        with p1:
            manual_speed_min = st.number_input(
                "J — Perda de Velocidade adicional (min)",
                min_value=0.0,
                value=0.0,
                step=10.0,
                help="Opcional: informe em minutos caso não conste como linha no Excel de paradas.",
            )
        with p2:
            manual_quality_min = st.number_input(
                "L — Perda de Qualidade adicional (min)",
                min_value=0.0,
                value=0.0,
                step=10.0,
                help="Opcional: informe em minutos caso não conste como linha no Excel de paradas.",
            )
        with p3:
            critical_limit_min = st.number_input(
                "Limite de Parada Crítica (min)",
                min_value=5.0,
                value=60.0,
                step=15.0,
            )

        updated_cfg = {
            "class_col": class_col,
            "corporativa": corp,
            "sem_sistema": ss,
            "programada": prog,
            "externa": ext,
            "velocidade": [v for v in cfg.get("velocidade", []) if v in options],
            "qualidade": [v for v in cfg.get("qualidade", []) if v in options],
        }
        st.session_state.classification_config = updated_cfg

    return updated_cfg, manual_speed_min, manual_quality_min, critical_limit_min


def _run_analysis(
    full_df: pd.DataFrame,
    selected_machine: str,
    classification_config: dict,
    manual_speed_min: float,
    manual_quality_min: float,
    critical_limit_min: float,
    selected_month: str | None = None,
    date_range: tuple | None = None,
) -> dict:
    """Executa todo o pipeline analítico de forma centralizada (sem duplicação entre abas)."""
    start_dt = end_dt = None
    if date_range is not None:
        start_dt = datetime.combine(date_range[0], datetime.min.time())
        end_dt = datetime.combine(date_range[1], datetime.max.time())

    filtered_df = filter_data(
        full_df,
        machine=selected_machine,
        month=selected_month,
        start_date=start_dt,
        end_date=end_dt,
    )

    num_machines = full_df["Máquina"].nunique() if selected_machine == "Todas" else 1

    sched = calculate_scheduled_time(
        filtered_df,
        month_selected=selected_month,
        start_date=start_dt,
        end_date=end_dt,
        num_machines=num_machines,
    )

    waterfall, corrective_df = calculate_efficiency_waterfall(
        filtered_df,
        total_time_min=sched["total_minutes"],
        classification_config=classification_config,
        manual_speed_loss_min=manual_speed_min,
        manual_quality_loss_min=manual_quality_min,
    )

    mtbf_min, mttr_min = calculate_mtbf_mttr(corrective_df, waterfall["G_produtiva_min"])

    pareto_df = pareto_stoppage_causes(corrective_df)
    frequent_df = most_frequent_stoppages(corrective_df)
    area_index = calculate_stoppage_by_area(corrective_df)
    area_time_min = calculate_total_stoppage_time_by_area(corrective_df)
    monthly_df = calculate_monthly_metrics(corrective_df)
    critical_df, critical_pct, top_critical_min = identify_critical_stoppages(
        corrective_df, minute_limit=critical_limit_min
    )

    recommendations = generate_recommendations(
        corrective_df=corrective_df,
        waterfall=waterfall,
        mtbf_min=mtbf_min,
        mttr_min=mttr_min,
        critical_pct=critical_pct,
        monthly_df=monthly_df,
    )

    return {
        "filtered_data": filtered_df,
        "corrective_data": corrective_df,
        "sched": sched,
        "waterfall": waterfall,
        "mtbf_min": mtbf_min,
        "mttr_min": mttr_min,
        "total_stoppages": len(corrective_df),
        "total_all_records": len(filtered_df),
        "total_downtime_min": waterfall["H_corretiva_min"],
        "pareto": pareto_df,
        "frequent": frequent_df,
        "area_index": area_index,
        "area_time_min": area_time_min,
        "monthly": monthly_df,
        "critical_stoppages": critical_df,
        "critical_pct": critical_pct,
        "top_critical_min": top_critical_min,
        "critical_limit_min": critical_limit_min,
        "recommendations": recommendations,
        "selected_machine": selected_machine,
        "selected_month": selected_month,
        "date_range": date_range,
    }


def show_dashboard():
    """Exibe o painel principal."""
    with st.container(border=True):
        st.markdown("### 📤 Upload de Dados")
        uploaded_file = st.file_uploader(
            "Selecione o arquivo Excel (.xlsx ou .xls) com o relatório de paradas",
            type=["xlsx", "xls"],
        )

        if uploaded_file is not None:
            file_sig = (uploaded_file.name, uploaded_file.size)
            if st.session_state.uploaded_file_sig != file_sig:
                try:
                    with st.spinner("Processando relatório de paradas..."):
                        df_clean, load_stats = load_and_process_excel(uploaded_file.getvalue())
                        st.session_state.df = df_clean
                        st.session_state.uploaded_file_sig = file_sig
                        st.session_state.resultados = None
                        st.session_state.comparison_data = None
                        st.session_state.classification_config = None
                    msg = f"✅ Arquivo carregado: **{load_stats['valid_rows']}** registros válidos."
                    if load_stats["dropped_rows"] > 0:
                        msg += f" ({load_stats['dropped_rows']} linhas incompletas descartadas.)"
                    st.success(msg)
                except Exception as exc:
                    st.error(f"❌ Erro ao processar o arquivo: {exc}")
            elif st.session_state.df is not None:
                st.info(
                    f"📄 Base ativa: **{uploaded_file.name}** "
                    f"({len(st.session_state.df)} registros | "
                    f"{st.session_state.df['Máquina'].nunique()} máquinas)."
                )

    if st.session_state.df is None:
        return

    df = st.session_state.df

    # Configuração da cascata OEE
    classification_config, manual_speed_min, manual_quality_min, critical_limit_min = (
        _render_waterfall_config(df)
    )

    # Filtros de análise
    with st.container(border=True):
        st.markdown("### 🔍 Filtros de Análise")
        tab1, tab2 = st.tabs(["Filtros Padrão", "Período Personalizado"])

        available_machines = ["Todas"] + sorted(df["Máquina"].unique().tolist())

        with tab1:
            col1, col2 = st.columns(2)
            with col1:
                selected_machine = st.selectbox("Selecione a Máquina", available_machines, key="dash_machine_std")
            with col2:
                available_months = ["Todos"] + sorted(df["Ano-Mês"].unique().tolist())
                selected_month = st.selectbox("Selecione o Mês", available_months, key="dash_month_std")

            btn_col, _ = st.columns([1, 3])
            with btn_col:
                if st.button("Analisar", key="btn_analyze_standard", use_container_width=True):
                    with st.spinner("Calculando Eficiência e KPIs..."):
                        st.session_state.resultados = _run_analysis(
                            full_df=df,
                            selected_machine=selected_machine,
                            classification_config=classification_config,
                            manual_speed_min=manual_speed_min,
                            manual_quality_min=manual_quality_min,
                            critical_limit_min=critical_limit_min,
                            selected_month=selected_month,
                        )

        with tab2:
            min_date = df["Inicio"].min().date()
            max_date = df["Inicio"].max().date()

            col1, col2, col3 = st.columns(3)
            with col1:
                selected_machine_custom = st.selectbox(
                    "Selecione a Máquina", available_machines, key="dash_machine_custom"
                )
            with col2:
                start_date = st.date_input(
                    "Data Inicial", value=min_date, min_value=min_date, max_value=max_date, key="dash_start"
                )
            with col3:
                end_date = st.date_input(
                    "Data Final", value=max_date, min_value=min_date, max_value=max_date, key="dash_end"
                )

            if start_date > end_date:
                st.error("A data inicial não pode ser posterior à data final.")

            btn_col, _ = st.columns([1, 3])
            with btn_col:
                if st.button("Analisar", key="btn_analyze_custom", use_container_width=True):
                    if start_date <= end_date:
                        with st.spinner("Calculando Eficiência e KPIs..."):
                            st.session_state.resultados = _run_analysis(
                                full_df=df,
                                selected_machine=selected_machine_custom,
                                classification_config=classification_config,
                                manual_speed_min=manual_speed_min,
                                manual_quality_min=manual_quality_min,
                                critical_limit_min=critical_limit_min,
                                date_range=(start_date, end_date),
                            )
                    else:
                        st.error("Corrija o intervalo de datas antes de analisar.")

    if st.session_state.resultados is not None:
        display_analysis_results(st.session_state.resultados)


def display_analysis_results(results: dict):
    """Renderiza KPIs, cascata de Eficiência, tabelas, gráficos e exportação."""
    wf = results["waterfall"]
    sched = results["sched"]

    if results["date_range"]:
        s_dt, e_dt = results["date_range"]
        period_text = f"{s_dt.strftime('%d/%m/%Y')} - {e_dt.strftime('%d/%m/%Y')}"
    else:
        period_text = get_month_name(results["selected_month"])

    st.markdown(
        f'<div class="section-title">Resultados: {results["selected_machine"]} — {period_text}</div>',
        unsafe_allow_html=True,
    )

    # ----- CARDS PRINCIPAIS -----
    mtbf_str = f"{results['mtbf_min']:,.1f} min" if results["mtbf_min"] is not None else "Sem falhas"
    mtbf_sub = (
        f"({format_minutes_as_hm(results['mtbf_min'])})"
        if results["mtbf_min"] is not None
        else "Nenhuma parada corretiva"
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            f"""
            <div class="metric-card">
                <div class="metric-value">{wf['eficiencia']:.2f}%</div>
                <div class="metric-label">Eficiência (M / G)</div>
                <div class="metric-sub">OEE: {wf['oee']:.2f}% | Disp.: {wf['disponibilidade']:.2f}%</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div class="metric-card secondary">
                <div class="metric-value">{mtbf_str}</div>
                <div class="metric-label">MTBF (Minutos)</div>
                <div class="metric-sub">{mtbf_sub}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            f"""
            <div class="metric-card warning">
                <div class="metric-value">{results['mttr_min']:,.1f} min</div>
                <div class="metric-label">MTTR (Minutos)</div>
                <div class="metric-sub">{format_minutes_as_hm(results['mttr_min'])} por parada</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            f"""
            <div class="metric-card secondary">
                <div class="metric-value">{results['total_downtime_min']:,.0f} min</div>
                <div class="metric-label">Paradas Corretivas (H)</div>
                <div class="metric-sub">{results['total_stoppages']} ocorrências ({format_minutes_as_hm(results['total_downtime_min'])})</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ----- CASCATA OEE / EFICIÊNCIA -----
    with st.container(border=True):
        st.markdown("### 📉 Cascata de Tempos (Cálculo de Eficiência)")
        col_chart, col_tbl = st.columns([1.2, 1])

        with col_chart:
            st.plotly_chart(create_oee_waterfall_chart(wf), use_container_width=True)

        with col_tbl:
            cascade_rows = [
                ("A", "Horas Totais", wf["A_total_min"], "100.00%", "—"),
                ("B", "Paradas Corporativas", wf["B_corporativa_min"], f"{wf['pct_B_sobre_A']:.2f}%", "B / A"),
                ("SS", "Sem Sistema", wf["SS_sem_sistema_min"], f"{wf['pct_SS_sobre_A']:.2f}%", "SS / A"),
                ("C", "Horas Disponíveis", wf["C_disponivel_min"], f"{wf['pct_C_sobre_A']:.2f}%", "C / A"),
                ("D", "Paradas Programadas", wf["D_programada_min"], f"{wf['pct_D_sobre_C']:.2f}%", "D / C"),
                ("E", "Horas Utilizadas", wf["E_utilizada_min"], f"{wf['pct_E_sobre_C']:.2f}%", "E / C"),
                ("F", "Paradas Externas", wf["F_externa_min"], f"{wf['pct_F_sobre_E']:.2f}%", "F / E"),
                ("G", "Horas Produtivas", wf["G_produtiva_min"], f"{wf['pct_G_sobre_E']:.2f}%", "G / E"),
                ("H", "Paradas Corretivas", wf["H_corretiva_min"], f"{wf['pct_H_sobre_G']:.2f}%", "H / G"),
                ("I", "Horas de Envase", wf["I_envase_min"], f"{wf['pct_I_sobre_G']:.2f}%", "I / G"),
                ("J", "Perda de Velocidade", wf["J_velocidade_min"], f"{wf['pct_J_sobre_I']:.2f}%", "J / I"),
                ("K", "Horas Prod. Bruta", wf["K_prod_bruta_min"], f"{wf['pct_K_sobre_I']:.2f}%", "K / I"),
                ("L", "Perda de Qualidade", wf["L_qualidade_min"], f"{wf['pct_L_sobre_K']:.2f}%", "L / K"),
                ("M", "Horas Prod. Líquida", wf["M_prod_liquida_min"], f"{wf['pct_M_sobre_K']:.2f}%", "M / K"),
            ]
            cascade_df = pd.DataFrame(
                [
                    {
                        "Cód": r[0],
                        "Etapa": r[1],
                        "Minutos": round(r[2], 1),
                        "H:M:S": format_minutes_as_hm(r[2]),
                        "%": r[3],
                        "Ref": r[4],
                    }
                    for r in cascade_rows
                ]
            )
            st.dataframe(cascade_df, use_container_width=True, hide_index=True, height=340)

        st.caption(
            f"Período: **{sched['days']} dias** | Máquinas consideradas no denominador: **{sched['num_machines']}** | "
            f"TEEP (M / A): **{wf['teep']:.2f}%** | OEE (M / C): **{wf['oee']:.2f}%** | "
            f"Disponibilidade (G / C): **{wf['disponibilidade']:.2f}%** | "
            f"**Eficiência (M / G): {wf['eficiencia']:.2f}%**"
        )

    # ----- TABELAS TOP 10 -----
    st.markdown('<div class="section-title">Tabelas de Resumo (Paradas Corretivas)</div>', unsafe_allow_html=True)
    col1, col2 = st.columns(2)

    with col1:
        with st.container(border=True):
            st.markdown("#### 📋 Top 10 Paradas Mais Frequentes")
            if not results["frequent"].empty:
                st.dataframe(
                    results["frequent"],
                    column_config={
                        "Parada": st.column_config.TextColumn("Causa da Parada"),
                        "Ocorrencias": st.column_config.NumberColumn("Ocorrências", format="%d"),
                        "Duracao_Min": st.column_config.NumberColumn("Tempo Total (min)", format="%.1f"),
                    },
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Sem paradas corretivas no período selecionado.")

    with col2:
        with st.container(border=True):
            st.markdown("#### ⏱️ Top 10 Maiores Paradas (Tempo em Minutos)")
            if not results["pareto"].empty:
                st.dataframe(
                    results["pareto"][["Parada", "Duracao_Min", "Pct", "Pct_Acumulada"]],
                    column_config={
                        "Parada": st.column_config.TextColumn("Causa da Parada"),
                        "Duracao_Min": st.column_config.NumberColumn("Duração (min)", format="%.1f"),
                        "Pct": st.column_config.NumberColumn("% Individual", format="%.1f%%"),
                        "Pct_Acumulada": st.column_config.NumberColumn("% Acumulada", format="%.1f%%"),
                    },
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Sem paradas corretivas no período selecionado.")

    # ----- ANÁLISE TEMPORAL -----
    if len(results["monthly"]) > 1:
        st.markdown('<div class="section-title">Análise Temporal</div>', unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            with st.container(border=True):
                fig_occ = create_occurrences_chart(results["monthly"])
                if fig_occ:
                    st.plotly_chart(fig_occ, use_container_width=True)
        with col2:
            with st.container(border=True):
                fig_dur = create_monthly_duration_chart(results["monthly"])
                if fig_dur:
                    st.plotly_chart(fig_dur, use_container_width=True)

    # ----- ANÁLISE GRÁFICA (PARETO + ÁREAS + DISTRIBUIÇÃO) -----
    st.markdown('<div class="section-title">Análise Gráfica (Paradas Corretivas)</div>', unsafe_allow_html=True)

    with st.container(border=True):
        fig_pareto = create_pareto_chart(results["pareto"])
        if fig_pareto:
            st.plotly_chart(fig_pareto, use_container_width=True)
        else:
            st.info("Dados insuficientes para gerar o gráfico de Pareto.")

    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            fig_area_pie = create_area_pie_chart(results["area_index"])
            if fig_area_pie:
                st.plotly_chart(fig_area_pie, use_container_width=True)
            else:
                st.info("Dados insuficientes.")
    with col2:
        with st.container(border=True):
            fig_area_time = create_area_time_chart(results["area_time_min"])
            if fig_area_time:
                st.plotly_chart(fig_area_time, use_container_width=True)
            else:
                st.info("Dados insuficientes.")

    with st.container(border=True):
        fig_dist = create_duration_distribution_chart(results["corrective_data"])
        if fig_dist:
            st.plotly_chart(fig_dist, use_container_width=True)
        else:
            st.info("Dados insuficientes para histograma.")

    # ----- PARADAS CRÍTICAS -----
    st.markdown(
        f'<div class="section-title">Paradas Críticas (> {results["critical_limit_min"]:.0f} min)</div>',
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            fig_crit = create_critical_stoppages_chart(
                results["top_critical_min"], results["critical_limit_min"]
            )
            if fig_crit:
                st.plotly_chart(fig_crit, use_container_width=True)
            else:
                st.info("Nenhuma parada crítica encontrada acima do limite.")
    with col2:
        with st.container(border=True):
            fig_crit_area = create_critical_areas_pie_chart(results["critical_stoppages"])
            if fig_crit_area:
                st.plotly_chart(fig_crit_area, use_container_width=True)
            else:
                st.info("Nenhuma parada crítica encontrada acima do limite.")

    # ----- RECOMENDAÇÕES -----
    st.markdown('<div class="section-title">Recomendações Automáticas</div>', unsafe_allow_html=True)
    with st.container(border=True):
        for rec in results["recommendations"]:
            st.markdown(f"- {rec}")

    # ----- EXPORTAÇÃO NATIVA -----
    with st.container(border=True):
        st.markdown("### 📥 Exportar Resultados")
        e1, e2, e3 = st.columns(3)
        with e1:
            st.download_button(
                label="📥 Baixar Paradas Corretivas (.xlsx)",
                data=to_excel_bytes(results["corrective_data"], "Corretivas"),
                file_name="paradas_corretivas.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with e2:
            if not results["critical_stoppages"].empty:
                st.download_button(
                    label="📥 Baixar Paradas Críticas (.xlsx)",
                    data=to_excel_bytes(results["critical_stoppages"], "Criticas"),
                    file_name="paradas_criticas.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )
        with e3:
            if st.button("🗑️ Limpar Sessão", key="btn_clear", use_container_width=True):
                st.session_state.df = None
                st.session_state.uploaded_file_sig = None
                st.session_state.resultados = None
                st.session_state.comparison_data = None
                st.session_state.classification_config = None
                st.rerun()
