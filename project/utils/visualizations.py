import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from utils.data_processing import format_minutes_as_hm


def _base_layout(fig: go.Figure, title: str, height: int = 400) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0.5, "xanchor": "center", "y": 0.95},
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        height=height,
        margin=dict(l=40, r=40, t=70, b=60),
        font=dict(family="Inter, Arial, sans-serif", size=12, color="#2c3e50"),
    )
    return fig


@st.cache_data(show_spinner=False)
def create_oee_waterfall_chart(waterfall: dict) -> go.Figure:
    """Cria gráfico horizontal da cascata de tempos (A -> C -> E -> G -> I -> M) em horas."""
    stages = [
        ("A - Tempo Total", waterfall["A_total_min"], "#b7d1be"),
        ("C - Tempo Disponível", waterfall["C_disponivel_min"], "#8fb996"),
        ("E - Tempo Utilizado", waterfall["E_utilizada_min"], "#659b6e"),
        ("G - Tempo Produtivo", waterfall["G_produtiva_min"], "#3a7d44"),
        ("I - Tempo de Envase", waterfall["I_envase_min"], "#1e9e1e"),
        ("M - Prod. Líquida", waterfall["M_prod_liquida_min"], "#0b5d1e"),
    ]
    labels = [s[0] for s in stages][::-1]
    values_min = [s[1] for s in stages][::-1]
    values_h = [v / 60.0 for v in values_min]
    colors = [s[2] for s in stages][::-1]
    texts = [f"{vh:,.1f}h ({format_minutes_as_hm(vm)})" for vh, vm in zip(values_h, values_min)]

    fig = go.Figure(
        go.Bar(
            y=labels,
            x=values_h,
            orientation="h",
            marker_color=colors,
            text=texts,
            textposition="auto",
            hovertemplate="<b>%{y}</b><br>%{x:,.2f}h<extra></extra>",
        )
    )
    _base_layout(fig, "Cascata de Tempos — Base da Eficiência (M / G)", height=360)
    fig.update_xaxes(title="Tempo (horas)", showgrid=True, gridcolor="#eef0f2")
    fig.update_yaxes(title="")
    return fig


@st.cache_data(show_spinner=False)
def create_pareto_chart(pareto_df: pd.DataFrame) -> go.Figure | None:
    """Cria gráfico de Pareto 80/20 real (barras em horas + curva % acumulada)."""
    if pareto_df.empty:
        return None

    hours = pareto_df["Duracao_Min"] / 60.0
    fig = make_subplots(specs=[[{"secondary_y": True}]])

    fig.add_trace(
        go.Bar(
            x=pareto_df["Parada"],
            y=hours,
            name="Duração (h)",
            marker_color="#2a9d8f",
            text=[f"{h:,.1f}h" for h in hours],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Tempo: %{y:,.2f}h<extra></extra>",
        ),
        secondary_y=False,
    )

    fig.add_trace(
        go.Scatter(
            x=pareto_df["Parada"],
            y=pareto_df["Pct_Acumulada"],
            name="% Acumulada",
            mode="lines+markers",
            line=dict(color="#e76f51", width=3),
            marker=dict(size=7, color="#e76f51"),
            hovertemplate="<b>%{x}</b><br>Acumulado: %{y:.1f}%<extra></extra>",
        ),
        secondary_y=True,
    )

    fig.add_hline(
        y=80,
        line_dash="dash",
        line_color="#6c757d",
        annotation_text="80%",
        annotation_position="top left",
        secondary_y=True,
    )

    _base_layout(fig, "Pareto 80/20 — Principais Causas de Parada (h)", height=440)
    fig.update_xaxes(tickangle=-35, title="Causa da Parada")
    fig.update_yaxes(title_text="Duração Total (h)", secondary_y=False, showgrid=True, gridcolor="#eef0f2")
    fig.update_yaxes(title_text="% Acumulada", range=[0, 108], secondary_y=True, showgrid=False)
    fig.update_layout(
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=50, r=50, t=80, b=110),
    )
    return fig


@st.cache_data(show_spinner=False)
def create_area_pie_chart(area_pct: pd.Series) -> go.Figure | None:
    """Gráfico de rosca de ocorrências por área responsável."""
    if area_pct.empty:
        return None

    fig = px.pie(
        values=area_pct.values,
        names=area_pct.index,
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        marker=dict(line=dict(color="#FFFFFF", width=2)),
    )
    _base_layout(fig, "Participação de Paradas por Área (% Ocorrências)", height=420)
    fig.update_layout(
        legend=dict(orientation="h", yanchor="bottom", y=-0.18, xanchor="center", x=0.5)
    )
    return fig


@st.cache_data(show_spinner=False)
def create_occurrences_chart(monthly_df: pd.DataFrame) -> go.Figure | None:
    """Evolução mensal da quantidade de paradas."""
    if monthly_df.empty or len(monthly_df) <= 1:
        return None

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["Ano-Mês"],
            y=monthly_df["Ocorrencias"],
            mode="lines+markers+text",
            text=monthly_df["Ocorrencias"].astype(str),
            textposition="top center",
            fill="tozeroy",
            fillcolor="rgba(42, 157, 143, 0.15)",
            line=dict(color="#2a9d8f", width=3),
            marker=dict(size=8, line=dict(width=2, color="white")),
            hovertemplate="<b>%{x}</b><br>Paradas: %{y}<extra></extra>",
        )
    )
    _base_layout(fig, "Evolução Mensal — Número de Paradas", height=390)
    fig.update_xaxes(title="Mês", tickangle=-35)
    fig.update_yaxes(title="Ocorrências", showgrid=True, gridcolor="#eef0f2")
    return fig


@st.cache_data(show_spinner=False)
def create_monthly_duration_chart(monthly_df: pd.DataFrame) -> go.Figure | None:
    """Evolução mensal do tempo total parado em horas."""
    if monthly_df.empty or len(monthly_df) <= 1:
        return None

    hours = monthly_df["Duracao_Min"] / 60.0
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["Ano-Mês"],
            y=hours,
            mode="lines+markers+text",
            text=[f"{h:,.1f}h" for h in hours],
            textposition="top center",
            fill="tozeroy",
            fillcolor="rgba(231, 111, 81, 0.15)",
            line=dict(color="#e76f51", width=3),
            marker=dict(size=8, line=dict(width=2, color="white")),
            hovertemplate="<b>%{x}</b><br>Tempo Parado: %{y:,.2f}h<extra></extra>",
        )
    )
    _base_layout(fig, "Evolução Mensal — Tempo Total de Paradas (h)", height=390)
    fig.update_xaxes(title="Mês", tickangle=-35)
    fig.update_yaxes(title="Duração Total (h)", showgrid=True, gridcolor="#eef0f2")
    return fig


@st.cache_data(show_spinner=False)
def create_area_time_chart(area_time_min: pd.Series) -> go.Figure | None:
    """Tempo total de paradas por área em horas."""
    if area_time_min.empty:
        return None

    sorted_h = area_time_min.sort_values(ascending=True) / 60.0
    fig = px.bar(
        y=sorted_h.index,
        x=sorted_h.values,
        orientation="h",
        color_discrete_sequence=["#e76f51"],
        text=[f"{v:,.1f}h" for v in sorted_h.values],
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate="<b>%{y}</b><br>%{x:,.2f}h<extra></extra>",
    )
    _base_layout(fig, "Tempo Total de Paradas por Área (h)", height=420)
    fig.update_xaxes(title="Duração Total (h)", showgrid=True, gridcolor="#eef0f2")
    fig.update_yaxes(title="Área Responsável")
    return fig


@st.cache_data(show_spinner=False)
def create_duration_distribution_chart(df: pd.DataFrame) -> go.Figure | None:
    """Histograma da distribuição das durações de parada em horas."""
    if df.empty:
        return None

    hours = df["Duracao_Horas"] if "Duracao_Horas" in df.columns else df["Duracao_Min"] / 60.0
    fig = px.histogram(
        x=hours,
        nbins=25,
        color_discrete_sequence=["#3498db"],
    )
    fig.update_traces(
        marker_line_width=1,
        marker_line_color="white",
        opacity=0.85,
        hovertemplate="Duração: %{x:.2f}h<br>Frequência: %{y}<extra></extra>",
    )
    _base_layout(fig, "Distribuição da Duração das Paradas (h)", height=420)
    fig.update_xaxes(title="Duração (horas)")
    fig.update_yaxes(title="Frequência", showgrid=True, gridcolor="#eef0f2")
    return fig


@st.cache_data(show_spinner=False)
def create_critical_stoppages_chart(
    top_critical_min: pd.Series, minute_limit: float = 60.0
) -> go.Figure | None:
    """Top 10 paradas críticas em horas."""
    if top_critical_min.empty:
        return None

    sorted_h = top_critical_min.sort_values(ascending=True) / 60.0
    fig = px.bar(
        y=sorted_h.index,
        x=sorted_h.values,
        orientation="h",
        color_discrete_sequence=["#8e44ad"],
        text=[f"{v:,.1f}h" for v in sorted_h.values],
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate="<b>%{y}</b><br>%{x:,.2f}h<extra></extra>",
    )
    _base_layout(
        fig,
        f"Top 10 Paradas Críticas (> {minute_limit:.0f} min) — Tempo em Horas",
        height=420,
    )
    fig.update_xaxes(title="Duração Total (h)", showgrid=True, gridcolor="#eef0f2")
    fig.update_yaxes(title="Causa da Parada")
    return fig


@st.cache_data(show_spinner=False)
def create_critical_areas_pie_chart(critical_df: pd.DataFrame) -> go.Figure | None:
    """Distribuição das paradas críticas por área responsável."""
    if critical_df.empty or "Área Responsável" not in critical_df.columns:
        return None

    counts = critical_df["Área Responsável"].value_counts()
    fig = px.pie(
        values=counts.values,
        names=counts.index,
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Set3,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        marker=dict(line=dict(color="#FFFFFF", width=2)),
    )
    _base_layout(fig, "Paradas Críticas por Área (% Ocorrências)", height=420)
    fig.update_layout(
        legend=dict(orientation="h", yanchor="bottom", y=-0.18, xanchor="center", x=0.5)
    )
    return fig


@st.cache_data(show_spinner=False)
def create_comparison_gauge_chart(value1: float, value2: float, title: str) -> go.Figure:
    """Gauge comparativo de Eficiência (%) entre Período 1 e Período 2."""
    diff = value2 - value1
    bar_color = "#2ecc71" if diff >= 0 else "#e74c3c"

    fig = go.Figure()
    fig.add_trace(
        go.Indicator(
            mode="number",
            value=value1,
            title={"text": "<span style='font-size:0.9em;color:gray'>Período 1</span>"},
            number={"suffix": "%", "valueformat": ".2f", "font": {"size": 26, "color": "#555"}},
            domain={"row": 0, "column": 0},
        )
    )
    fig.add_trace(
        go.Indicator(
            mode="gauge+number+delta",
            value=value2,
            title={
                "text": f"<span style='font-size:1em'>{title}</span><br>"
                "<span style='font-size:0.8em;color:gray'>Período 2</span>"
            },
            delta={
                "reference": value1,
                "relative": False,
                "valueformat": "+.2f",
                "suffix": "%",
                "increasing": {"color": "#2ecc71"},
                "decreasing": {"color": "#e74c3c"},
            },
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": bar_color},
                "bgcolor": "white",
                "steps": [
                    {"range": [0, 65], "color": "rgba(231, 76, 60, 0.12)"},
                    {"range": [65, 80], "color": "rgba(241, 196, 15, 0.15)"},
                    {"range": [80, 100], "color": "rgba(46, 204, 113, 0.15)"},
                ],
            },
            number={"suffix": "%", "valueformat": ".2f", "font": {"size": 28}},
            domain={"row": 0, "column": 1},
        )
    )
    fig.update_layout(
        grid={"rows": 1, "columns": 2, "pattern": "independent"},
        height=290,
        margin=dict(l=20, r=30, t=60, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


@st.cache_data(show_spinner=False)
def create_comparative_bar_chart(
    metric1: float | None,
    metric2: float | None,
    title: str,
    unit: str = "",
    higher_is_better: bool = False,
) -> go.Figure | None:
    """Gráfico de barras comparativo com cor condicional no Período 2."""
    if metric1 is None and metric2 is None:
        return None

    v1 = 0.0 if metric1 is None else float(metric1)
    v2 = 0.0 if metric2 is None else float(metric2)
    diff = v2 - v1

    if diff == 0:
        p2_color = "#95a5a6"
    elif (diff > 0 and higher_is_better) or (diff < 0 and not higher_is_better):
        p2_color = "#2ecc71"
    else:
        p2_color = "#e74c3c"

    labels = ["Período 1", "Período 2"]
    suffix = "h" if unit == "h" else (f" {unit}" if unit else "")
    fmt = lambda v, raw: (
        "Sem falhas"
        if raw is None
        else (f"{v:,.1f}{suffix}" if unit else f"{int(round(v))}")
    )

    df_plot = pd.DataFrame(
        {
            "Período": labels,
            "Valor": [v1, v2],
            "Texto": [fmt(v1, metric1), fmt(v2, metric2)],
        }
    )

    fig = px.bar(
        df_plot,
        x="Período",
        y="Valor",
        color="Período",
        text="Texto",
        color_discrete_map={"Período 1": "#3498db", "Período 2": p2_color},
    )
    fig.update_traces(textposition="outside", width=0.55)

    if metric1 is not None and metric2 is not None and v1 > 0:
        pct = (diff / v1) * 100.0
        arrow = "▲" if diff > 0 else ("▼" if diff < 0 else "•")
        fig.add_annotation(
            x="Período 2",
            y=v2,
            text=f"<b>{arrow} {pct:+.1f}%</b>",
            showarrow=False,
            yshift=26,
            font=dict(size=13, color=p2_color),
        )

    _base_layout(fig, f"Comparativo — {title}", height=320)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(
        title=f"{title} ({unit})" if unit else title,
        showgrid=True,
        gridcolor="#eef0f2",
    )
    fig.update_xaxes(title="")
    return fig


@st.cache_data(show_spinner=False)
def create_machine_summary_chart(machine_summary: pd.DataFrame) -> go.Figure | None:
    """Duração total em horas por máquina."""
    if len(machine_summary) <= 1:
        return None

    df_plot = machine_summary.copy()
    df_plot["Duração Total (h)"] = df_plot["Duração Total (min)"] / 60.0

    fig = px.bar(
        df_plot,
        x="Máquina",
        y="Duração Total (h)",
        color="Máquina",
        text=[f"{v:,.1f}h" for v in df_plot["Duração Total (h)"]],
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig.update_traces(
        textposition="outside",
        hovertemplate="<b>%{x}</b><br>%{y:,.2f}h<extra></extra>",
    )
    _base_layout(fig, "Tempo Total de Paradas por Máquina (h)", height=380)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(showgrid=True, gridcolor="#eef0f2")
    return fig


@st.cache_data(show_spinner=False)
def create_weekday_chart(weekday_df: pd.DataFrame) -> go.Figure | None:
    """Distribuição de paradas por dia da semana em horas."""
    if weekday_df.empty:
        return None

    df_plot = weekday_df.copy()
    df_plot["Duração Total (h)"] = df_plot["Duração Total (min)"] / 60.0

    fig = px.bar(
        df_plot,
        x="Dia da Semana",
        y="Duração Total (h)",
        color="Dia da Semana",
        text=[f"{v:,.1f}h" for v in df_plot["Duração Total (h)"]],
        hover_data=["Ocorrências"],
        color_discrete_sequence=px.colors.qualitative.Pastel,
    )
    fig.update_traces(textposition="outside")
    _base_layout(fig, "Tempo de Parada por Dia da Semana (h)", height=380)
    fig.update_layout(showlegend=False)
    fig.update_yaxes(showgrid=True, gridcolor="#eef0f2")
    return fig


@st.cache_data(show_spinner=False)
def create_hourly_chart(hourly_df: pd.DataFrame) -> go.Figure | None:
    """Distribuição de paradas por hora do dia em horas."""
    if hourly_df.empty:
        return None

    hours = hourly_df["Duração Total (min)"] / 60.0
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=hourly_df["Hora"],
            y=hours,
            mode="lines+markers",
            fill="tozeroy",
            fillcolor="rgba(52, 152, 219, 0.15)",
            line=dict(color="#3498db", width=3),
            customdata=hourly_df["Ocorrências"],
            hovertemplate="<b>%{x}:00</b><br>Tempo: %{y:,.2f}h<br>Ocorrências: %{customdata}<extra></extra>",
        )
    )
    _base_layout(fig, "Tempo de Parada por Hora do Dia (h)", height=380)
    fig.update_xaxes(
        title="Hora do Dia",
        tickmode="array",
        tickvals=list(range(24)),
        ticktext=[f"{h:02d}h" for h in range(24)],
    )
    fig.update_yaxes(title="Duração Total (h)", showgrid=True, gridcolor="#eef0f2")
    return fig


@st.cache_data(show_spinner=False)
def create_shifts_distribution_chart(shifts_df: pd.DataFrame) -> go.Figure | None:
    """Distribuição por turno exibindo duração em horas e número de ocorrências."""
    if shifts_df.empty:
        return None

    hours = shifts_df["Duracao_Min"] / 60.0
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=shifts_df["Turno"],
            y=hours,
            name="Duração (h)",
            marker_color="#2a9d8f",
            text=[f"{h:,.1f}h" for h in hours],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Tempo: %{y:,.2f}h<extra></extra>",
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=shifts_df["Turno"],
            y=shifts_df["Ocorrencias"],
            name="Ocorrências",
            mode="lines+markers+text",
            text=shifts_df["Ocorrencias"].astype(int).astype(str),
            textposition="top center",
            line=dict(color="#e76f51", width=3),
            marker=dict(size=9),
        ),
        secondary_y=True,
    )
    _base_layout(fig, "Distribuição por Turno — Horas Paradas e Ocorrências", height=390)
    fig.update_yaxes(title_text="Duração Total (h)", secondary_y=False, showgrid=True, gridcolor="#eef0f2")
    fig.update_yaxes(title_text="Ocorrências", secondary_y=True, showgrid=False)
    fig.update_layout(
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    return fig
