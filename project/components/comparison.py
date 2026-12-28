from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from utils.calculations import compare_periods
from utils.data_processing import (
    detect_classification_column,
    filter_data,
    suggest_waterfall_defaults,
    to_excel_bytes,
)
from utils.visualizations import (
    create_comparative_bar_chart,
    create_comparison_gauge_chart,
)


def _safe_default_periods(min_date, max_date):
    """Calcula datas padrão sem jamais violar min_value/max_value do st.date_input."""
    span_days = (max_date - min_date).days
    if span_days >= 59:
        end1 = max_date - timedelta(days=30)
        start1 = max(min_date, end1 - timedelta(days=29))
        start2 = max_date - timedelta(days=29)
        end2 = max_date
    elif span_days >= 1:
        mid = min_date + timedelta(days=span_days // 2)
        start1, end1 = min_date, mid
        start2, end2 = min(max_date, mid + timedelta(days=1)), max_date
    else:
        start1 = end1 = start2 = end2 = min_date
    return start1, end1, start2, end2


def show_comparison():
    """Exibe a página de análise comparativa entre dois períodos."""
    if st.session_state.df is None:
        st.warning("Nenhum dado carregado. Vá ao **Painel Principal** e envie o relatório Excel.")
        return

    df = st.session_state.df

    if st.session_state.classification_config is None:
        col = detect_classification_column(df)
        st.session_state.classification_config = suggest_waterfall_defaults(df, col)

    st.markdown('<div class="section-title">Comparação de Períodos</div>', unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("### 📊 Seleção de Máquina e Períodos")

        available_machines = ["Todas"] + sorted(df["Máquina"].unique().tolist())
        selected_machine = st.selectbox("Selecione a Máquina", available_machines, key="comp_machine")

        min_date = df["Inicio"].min().date()
        max_date = df["Inicio"].max().date()
        def_s1, def_e1, def_s2, def_e2 = _safe_default_periods(min_date, max_date)

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### Período 1 (Base)")
            start_date1 = st.date_input(
                "Data Inicial (P1)", value=def_s1, min_value=min_date, max_value=max_date, key="comp_s1"
            )
            end_date1 = st.date_input(
                "Data Final (P1)", value=def_e1, min_value=min_date, max_value=max_date, key="comp_e1"
            )
            if start_date1 > end_date1:
                st.error("Período 1: a data inicial não pode ser posterior à data final.")

        with col2:
            st.markdown("#### Período 2 (Atual)")
            start_date2 = st.date_input(
                "Data Inicial (P2)", value=def_s2, min_value=min_date, max_value=max_date, key="comp_s2"
            )
            end_date2 = st.date_input(
                "Data Final (P2)", value=def_e2, min_value=min_date, max_value=max_date, key="comp_e2"
            )
            if start_date2 > end_date2:
                st.error("Período 2: a data inicial não pode ser posterior à data final.")

        btn_col, _ = st.columns([1, 3])
        with btn_col:
            if st.button("Comparar Períodos", key="btn_compare", use_container_width=True):
                if start_date1 <= end_date1 and start_date2 <= end_date2:
                    with st.spinner("Comparando períodos..."):
                        dt_s1 = datetime.combine(start_date1, datetime.min.time())
                        dt_e1 = datetime.combine(end_date1, datetime.max.time())
                        dt_s2 = datetime.combine(start_date2, datetime.min.time())
                        dt_e2 = datetime.combine(end_date2, datetime.max.time())

                        data1 = filter_data(df, selected_machine, start_date=dt_s1, end_date=dt_e1)
                        data2 = filter_data(df, selected_machine, start_date=dt_s2, end_date=dt_e2)

                        num_machines = df["Máquina"].nunique() if selected_machine == "Todas" else 1

                        comp_results = compare_periods(
                            data1=data1,
                            data2=data2,
                            start_date1=dt_s1,
                            end_date1=dt_e1,
                            start_date2=dt_s2,
                            end_date2=dt_e2,
                            num_machines=num_machines,
                            classification_config=st.session_state.classification_config,
                        )

                        st.session_state.comparison_data = {
                            "period1": (start_date1, end_date1),
                            "period2": (start_date2, end_date2),
                            "machine": selected_machine,
                            "results": comp_results,
                        }
                else:
                    st.error("Corrija os intervalos de datas antes de comparar.")

    if st.session_state.comparison_data:
        display_comparison_results(st.session_state.comparison_data)


def display_comparison_results(comp: dict):
    """Renderiza gráficos comparativos, tabela consolidada e conclusões."""
    res = comp["results"]
    metrics = res["metrics"]
    s1, e1 = comp["period1"]
    s2, e2 = comp["period2"]

    st.markdown('<div class="section-title">Resultados da Comparação</div>', unsafe_allow_html=True)

    with st.container(border=True):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**Período 1:** {s1.strftime('%d/%m/%Y')} a {e1.strftime('%d/%m/%Y')} ({(e1 - s1).days + 1} dias)")
            st.markdown(f"**Máquina:** {comp['machine']}")
            st.markdown(f"**Paradas Corretivas (P1):** {res['corrective_count1']}")
        with c2:
            st.markdown(f"**Período 2:** {s2.strftime('%d/%m/%Y')} a {e2.strftime('%d/%m/%Y')} ({(e2 - s2).days + 1} dias)")
            st.markdown(f"**Paradas Corretivas (P2):** {res['corrective_count2']}")

    eff1, eff2, diff_eff, pct_eff = metrics["efficiency"]
    mtbf1, mtbf2, diff_mtbf, pct_mtbf = metrics["mtbf"]
    mttr1, mttr2, diff_mttr, pct_mttr = metrics["mttr"]
    stops1, stops2, diff_stops, pct_stops = metrics["total_stoppages"]
    down1, down2, diff_down, pct_down = metrics["total_downtime"]

    # Linha 1: Eficiência e MTBF (min)
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.plotly_chart(
                create_comparison_gauge_chart(eff1, eff2, "Eficiência (M / G)"),
                use_container_width=True,
            )
    with col2:
        with st.container(border=True):
            fig_mtbf = create_comparative_bar_chart(
                mtbf1, mtbf2, "MTBF", unit="min", higher_is_better=True
            )
            if fig_mtbf:
                st.plotly_chart(fig_mtbf, use_container_width=True)
            else:
                st.info("Sem falhas em ambos os períodos para comparação de MTBF.")

    # Linha 2: MTTR (min) e Total de Paradas
    col1, col2 = st.columns(2)
    with col1:
        with st.container(border=True):
            st.plotly_chart(
                create_comparative_bar_chart(mttr1, mttr2, "MTTR", unit="min", higher_is_better=False),
                use_container_width=True,
            )
    with col2:
        with st.container(border=True):
            st.plotly_chart(
                create_comparative_bar_chart(stops1, stops2, "Paradas Corretivas", unit="", higher_is_better=False),
                use_container_width=True,
            )

# Linha 3: Tempo Total de Paradas Corretivas (h)
    with st.container(border=True):
        st.plotly_chart(
            create_comparative_bar_chart(
                down1 / 60.0,
                down2 / 60.0,
                "Tempo Total de Paradas Corretivas",
                unit="h",
                higher_is_better=False,
            ),
            use_container_width=True,
        )

    # ----- TABELA CONSOLIDADA -----
    st.markdown('<div class="section-title">Tabela Consolidada de Indicadores</div>', unsafe_allow_html=True)

    def fmt_opt(val, fmt_str, empty="Sem falhas"):
        return empty if val is None else fmt_str.format(val)

    def status_icon(diff, higher_is_better):
        if diff is None or diff == 0:
            return "⚪"
        improved = (diff > 0) if higher_is_better else (diff < 0)
        return "🟢" if improved else "🔴"

    rows = [
        ("Eficiência (M / G)", f"{eff1:.2f}%", f"{eff2:.2f}%", f"{diff_eff:+.2f}%", fmt_opt(pct_eff, "{:+.1f}%", "N/A"), status_icon(diff_eff, True)),
        ("MTBF (min)", fmt_opt(mtbf1, "{:,.1f} min"), fmt_opt(mtbf2, "{:,.1f} min"), fmt_opt(diff_mtbf, "{:+,.1f} min", "N/A"), fmt_opt(pct_mtbf, "{:+.1f}%", "N/A"), status_icon(diff_mtbf, True)),
        ("MTTR (min)", f"{mttr1:,.1f} min", f"{mttr2:,.1f} min", f"{diff_mttr:+,.1f} min", fmt_opt(pct_mttr, "{:+.1f}%", "N/A"), status_icon(diff_mttr, False)),
        ("Paradas Corretivas", f"{int(stops1)}", f"{int(stops2)}", f"{int(diff_stops):+d}", fmt_opt(pct_stops, "{:+.1f}%", "N/A"), status_icon(diff_stops, False)),
        ("Tempo de Paradas (min)", f"{down1:,.1f} min", f"{down2:,.1f} min", f"{diff_down:+,.1f} min", fmt_opt(pct_down, "{:+.1f}%", "N/A"), status_icon(diff_down, False)),
    ]
    summary_df = pd.DataFrame(
        rows,
        columns=["Indicador", "Período 1", "Período 2", "Variação Absoluta", "Variação (%)", "Status"],
    )

    with st.container(border=True):
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
        st.download_button(
            label="📥 Baixar Comparativo (.xlsx)",
            data=to_excel_bytes(summary_df, "Comparativo"),
            file_name="comparacao_periodos.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    # ----- CONCLUSÕES AUTOMÁTICAS -----
    checks = [
        ("Eficiência", diff_eff, pct_eff, "%", True),
        ("MTBF", diff_mtbf, pct_mtbf, " min", True),
        ("MTTR", diff_mttr, pct_mttr, " min", False),
        ("Número de Paradas", diff_stops, pct_stops, "", False),
        ("Tempo Total Parado", diff_down, pct_down, " min", False),
    ]

    improvements = []
    regressions = []
    for name, diff, pct, unit, higher_is_better in checks:
        if diff is None or diff == 0:
            continue
        pct_txt = f" ({pct:+.1f}%)" if pct is not None else ""
        verb = "aumentou" if diff > 0 else "diminuiu"
        line = f"**{name}** {verb} em **{abs(diff):,.1f}{unit}**{pct_txt}"
        is_better = (diff > 0) if higher_is_better else (diff < 0)
        if is_better:
            improvements.append(line)
        else:
            regressions.append(line)

    st.markdown('<div class="section-title">Síntese Comparativa</div>', unsafe_allow_html=True)
    with st.container(border=True):
        if len(improvements) > len(regressions):
            st.success(f"🟢 **Melhoria Geral** — {len(improvements)} de {len(checks)} indicadores evoluíram positivamente.")
        elif len(regressions) > len(improvements):
            st.error(f"🔴 **Piora Geral** — {len(regressions)} de {len(checks)} indicadores regrediram no Período 2.")
        else:
            st.info("⚪ **Desempenho Equilibrado** — mesmo número de melhorias e regressões entre os períodos.")

        if improvements:
            st.markdown("#### Principais Melhorias")
            for item in improvements:
                st.markdown(f"- {item}")

        if regressions:
            st.markdown("#### Pontos de Atenção")
            for item in regressions:
                st.markdown(f"- {item}")
