from datetime import datetime

import pandas as pd
import streamlit as st


@st.cache_data(show_spinner=False)
def calculate_scheduled_time(
    df: pd.DataFrame,
    month_selected: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    num_machines: int = 1,
) -> dict:
    """
    Calcula o tempo calendário total (A) em minutos e horas.
    Sempre respeita o intervalo real selecionado (não força 30 dias em períodos menores).
    """
    num_machines = max(1, int(num_machines))

    if start_date is not None and end_date is not None:
        days_in_period = max(1, (end_date.date() - start_date.date()).days + 1)
    elif month_selected and month_selected != "Todos":
        year, month = map(int, month_selected.split("-"))
        days_in_period = pd.Period(f"{year}-{month:02d}").days_in_month
    else:
        if df.empty:
            days_in_period = 1
        else:
            days_in_period = max(
                1, (df["Inicio"].max().date() - df["Inicio"].min().date()).days + 1
            )

    minutes_per_machine = float(days_in_period * 24 * 60)
    total_minutes = minutes_per_machine * num_machines

    return {
        "days": days_in_period,
        "num_machines": num_machines,
        "minutes_per_machine": minutes_per_machine,
        "total_minutes": total_minutes,
        "hours_per_machine": minutes_per_machine / 60.0,
        "total_hours": total_minutes / 60.0,
    }


@st.cache_data(show_spinner=False)
def calculate_efficiency_waterfall(
    df: pd.DataFrame,
    total_time_min: float,
    classification_config: dict,
    manual_speed_loss_min: float = 0.0,
    manual_quality_loss_min: float = 0.0,
) -> tuple[dict, pd.DataFrame]:
    """
    Calcula a cascata de tempos do relatório OEE (A até M) e os indicadores:
      - Eficiência = M / G
      - Disponibilidade = G / C
      - OEE = M / C
      - TEEP = M / A

    Retorna (dict da cascata em minutos e %, DataFrame apenas de Paradas Corretivas H).
    """
    A = float(max(0.0, total_time_min))
    class_col = classification_config.get("class_col", "Área Responsável")

    if df.empty or class_col not in df.columns:
        B = SS = D = F = H = 0.0
        J = float(max(0.0, manual_speed_loss_min))
        L = float(max(0.0, manual_quality_loss_min))
        corrective_df = df.iloc[0:0].copy()
    else:
        col_series = df[class_col].astype(str).str.strip()

        corp_set = set(classification_config.get("corporativa", []))
        ss_set = set(classification_config.get("sem_sistema", []))
        prog_set = set(classification_config.get("programada", []))
        ext_set = set(classification_config.get("externa", []))
        vel_set = set(classification_config.get("velocidade", []))
        qual_set = set(classification_config.get("qualidade", []))

        # Garante que nenhuma linha seja contada em duas categorias (ordem da cascata)
        mask_B = col_series.isin(corp_set)
        mask_SS = (~mask_B) & col_series.isin(ss_set)
        mask_D = (~mask_B) & (~mask_SS) & col_series.isin(prog_set)
        mask_F = (~mask_B) & (~mask_SS) & (~mask_D) & col_series.isin(ext_set)
        mask_J = (~mask_B) & (~mask_SS) & (~mask_D) & (~mask_F) & col_series.isin(vel_set)
        mask_L = (
            (~mask_B) & (~mask_SS) & (~mask_D) & (~mask_F) & (~mask_J) & col_series.isin(qual_set)
        )
        mask_H = ~(mask_B | mask_SS | mask_D | mask_F | mask_J | mask_L)

        B = float(df.loc[mask_B, "Duracao_Min"].sum())
        SS = float(df.loc[mask_SS, "Duracao_Min"].sum())
        D = float(df.loc[mask_D, "Duracao_Min"].sum())
        F = float(df.loc[mask_F, "Duracao_Min"].sum())
        H = float(df.loc[mask_H, "Duracao_Min"].sum())
        J = float(df.loc[mask_J, "Duracao_Min"].sum()) + float(max(0.0, manual_speed_loss_min))
        L = float(df.loc[mask_L, "Duracao_Min"].sum()) + float(max(0.0, manual_quality_loss_min))

        corrective_df = df.loc[mask_H].copy()

    # Cascata de tempos em minutos
    C = max(0.0, A - B - SS)       # Horas Disponíveis
    E = max(0.0, C - D)            # Horas Utilizadas
    G = max(0.0, E - F)            # Horas Produtivas
    I = max(0.0, G - H)            # Horas de Envase
    K = max(0.0, I - J)            # Horas Produção Bruta
    M = max(0.0, K - L)            # Horas Produção Líquida

    def safe_pct(num: float, den: float) -> float:
        if den <= 0:
            return 0.0
        return max(0.0, min(100.0, (num / den) * 100.0))

    waterfall = {
        # Tempos em minutos
        "A_total_min": A,
        "B_corporativa_min": B,
        "SS_sem_sistema_min": SS,
        "C_disponivel_min": C,
        "D_programada_min": D,
        "E_utilizada_min": E,
        "F_externa_min": F,
        "G_produtiva_min": G,
        "H_corretiva_min": H,
        "I_envase_min": I,
        "J_velocidade_min": J,
        "K_prod_bruta_min": K,
        "L_qualidade_min": L,
        "M_prod_liquida_min": M,
        # Percentuais das etapas (conforme relatório OEE)
        "pct_B_sobre_A": safe_pct(B, A),
        "pct_SS_sobre_A": safe_pct(SS, A),
        "pct_C_sobre_A": safe_pct(C, A),
        "pct_D_sobre_C": safe_pct(D, C),
        "pct_E_sobre_C": safe_pct(E, C),
        "pct_F_sobre_E": safe_pct(F, E),
        "pct_G_sobre_E": safe_pct(G, E),
        "pct_H_sobre_G": safe_pct(H, G),
        "pct_I_sobre_G": safe_pct(I, G),
        "pct_J_sobre_I": safe_pct(J, I),
        "pct_K_sobre_I": safe_pct(K, I),
        "pct_L_sobre_K": safe_pct(L, K),
        "pct_M_sobre_K": safe_pct(M, K),
        # KPIs finais
        "eficiencia": safe_pct(M, G),         # M / G
        "disponibilidade": safe_pct(G, C),    # G / C
        "oee": safe_pct(M, C),                # M / C
        "teep": safe_pct(M, A),               # M / A
    }

    return waterfall, corrective_df


@st.cache_data(show_spinner=False)
def calculate_mtbf_mttr(
    corrective_df: pd.DataFrame,
    productive_time_min: float,
) -> tuple[float | None, float]:
    """
    Calcula MTBF e MTTR em MINUTOS a partir das paradas corretivas (H)
    e do tempo produtivo (G).
    - MTBF (min) = Tempo de Envase (G - H) / Nº de paradas corretivas
    - MTTR (min) = Tempo de Paradas Corretivas (H) / Nº de paradas corretivas
    Retorna MTBF = None quando não há falhas no período.
    """
    n_failures = len(corrective_df)
    if n_failures == 0:
        return None, 0.0

    downtime_min = float(corrective_df["Duracao_Min"].sum())
    uptime_min = max(0.0, float(productive_time_min) - downtime_min)

    mtbf_min = uptime_min / n_failures
    mttr_min = downtime_min / n_failures
    return mtbf_min, mttr_min


@st.cache_data(show_spinner=False)
def calculate_stoppage_by_area(df: pd.DataFrame) -> pd.Series:
    """Percentual de ocorrências por área responsável."""
    if df.empty or "Área Responsável" not in df.columns:
        return pd.Series(dtype=float)
    return df["Área Responsável"].value_counts(normalize=True) * 100.0


@st.cache_data(show_spinner=False)
def pareto_stoppage_causes(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """
    Calcula Pareto real (80/20) das causas de parada em minutos,
    com percentual individual e percentual acumulado sobre o total do período.
    """
    if df.empty or "Parada" not in df.columns:
        return pd.DataFrame(columns=["Parada", "Duracao_Min", "Ocorrencias", "Pct", "Pct_Acumulada"])

    grouped = (
        df.groupby("Parada", as_index=False)
        .agg(
            Duracao_Min=("Duracao_Min", "sum"),
            Ocorrencias=("Duracao_Min", "count"),
        )
        .sort_values("Duracao_Min", ascending=False)
    )

    total_min = grouped["Duracao_Min"].sum()
    grouped["Pct"] = (grouped["Duracao_Min"] / total_min * 100.0) if total_min > 0 else 0.0
    grouped["Pct_Acumulada"] = grouped["Pct"].cumsum()

    return grouped.head(top_n).reset_index(drop=True)


@st.cache_data(show_spinner=False)
def most_frequent_stoppages(df: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    """Top N paradas mais frequentes com contagem e tempo total em minutos."""
    if df.empty or "Parada" not in df.columns:
        return pd.DataFrame(columns=["Parada", "Ocorrencias", "Duracao_Min"])

    return (
        df.groupby("Parada", as_index=False)
        .agg(
            Ocorrencias=("Duracao_Min", "count"),
            Duracao_Min=("Duracao_Min", "sum"),
        )
        .sort_values(["Ocorrencias", "Duracao_Min"], ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )


@st.cache_data(show_spinner=False)
def calculate_monthly_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Ocorrências e duração total em minutos por Ano-Mês."""
    if df.empty:
        return pd.DataFrame(columns=["Ano-Mês", "Ocorrencias", "Duracao_Min"])

    return (
        df.groupby("Ano-Mês", as_index=False)
        .agg(
            Ocorrencias=("Duracao_Min", "count"),
            Duracao_Min=("Duracao_Min", "sum"),
        )
        .sort_values("Ano-Mês")
        .reset_index(drop=True)
    )


@st.cache_data(show_spinner=False)
def calculate_total_stoppage_time_by_area(df: pd.DataFrame) -> pd.Series:
    """Tempo total de paradas em minutos por área responsável."""
    if df.empty or "Área Responsável" not in df.columns:
        return pd.Series(dtype=float)
    return df.groupby("Área Responsável")["Duracao_Min"].sum().sort_values(ascending=True)


@st.cache_data(show_spinner=False)
def identify_critical_stoppages(
    df: pd.DataFrame,
    minute_limit: float = 60.0,
) -> tuple[pd.DataFrame, float, pd.Series]:
    """Identifica paradas críticas acima do limite em minutos."""
    if df.empty:
        return pd.DataFrame(), 0.0, pd.Series(dtype=float)

    critical = df[df["Duracao_Min"] > float(minute_limit)].copy()
    critical_pct = (len(critical) / len(df)) * 100.0 if len(df) > 0 else 0.0

    top_critical = (
        critical.groupby("Parada")["Duracao_Min"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        if not critical.empty
        else pd.Series(dtype=float)
    )
    return critical, critical_pct, top_critical


@st.cache_data(show_spinner=False)
def calculate_shifts_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula ocorrências e duração total (min) por turno sem mutar o DataFrame original.
    """
    shift_order = ["06:00 às 14:00", "14:00 às 22:00", "22:00 às 06:00"]
    if df.empty:
        return pd.DataFrame(columns=["Turno", "Ocorrencias", "Duracao_Min"])

    hours = df["Inicio"].dt.hour
    shifts = pd.Series("22:00 às 06:00", index=df.index)
    shifts = shifts.mask((hours >= 6) & (hours < 14), "06:00 às 14:00")
    shifts = shifts.mask((hours >= 14) & (hours < 22), "14:00 às 22:00")

    grouped = (
        pd.DataFrame({"Turno": shifts, "Duracao_Min": df["Duracao_Min"]})
        .groupby("Turno")
        .agg(Ocorrencias=("Duracao_Min", "count"), Duracao_Min=("Duracao_Min", "sum"))
        .reindex(shift_order, fill_value=0)
        .reset_index()
    )
    return grouped


@st.cache_data(show_spinner=False)
def generate_recommendations(
    corrective_df: pd.DataFrame,
    waterfall: dict,
    mtbf_min: float | None,
    mttr_min: float,
    critical_pct: float,
    monthly_df: pd.DataFrame,
) -> list[str]:
    """Gera recomendações objetivas com base em Eficiência, MTBF/MTTR (min) e causas."""
    recs = []
    eff = waterfall["eficiencia"]

    if eff < 75:
        recs.append(
            f"⚠️ Eficiência em **{eff:.2f}%** (abaixo de 75%). Priorize o combate às paradas corretivas no Pareto 80/20."
        )
    elif eff < 85:
        recs.append(
            f"⚠️ Eficiência em **{eff:.2f}%** (faixa intermediária). Atue nas 3 principais causas de parada para romper 85%."
        )
    else:
        recs.append(
            f"✅ Eficiência em **{eff:.2f}%**. Mantenha o controle preventivo e monitore microparadas."
        )

    if mttr_min > 30:
        recs.append(
            f"⚠️ **MTTR elevado ({mttr_min:.1f} min)**. Revise disponibilidade de sobressalentes, diagnóstico rápido e padronização de intervenções."
        )
    elif mttr_min > 0:
        recs.append(
            f"✅ **MTTR controlado ({mttr_min:.1f} min)** por intervenção corretiva."
        )

    if mtbf_min is not None and mtbf_min < 120:
        recs.append(
            f"⚠️ **MTBF baixo ({mtbf_min:.1f} min)** entre falhas. Foco em manutenção preventiva e eliminação de quebras recorrentes."
        )

    if critical_pct > 20:
        recs.append(
            f"⚠️ Alta proporção de paradas críticas (**{critical_pct:.1f}%** acima do limite). Conduza análise de causa raiz (5 Porquês / Ishikawa)."
        )
    elif critical_pct > 10:
        recs.append(
            f"⚠️ Incidência moderada de paradas críticas (**{critical_pct:.1f}%**). Estruture plano de contenção para as paradas longas."
        )

    if not corrective_df.empty:
        area_pct = calculate_stoppage_by_area(corrective_df)
        if not area_pct.empty and area_pct.max() > 40:
            recs.append(
                f"⚠️ A área **{area_pct.idxmax()}** concentra **{area_pct.max():.1f}%** das ocorrências corretivas."
            )

    if len(monthly_df) >= 3:
        trend = monthly_df["Duracao_Min"].iloc[-1] - monthly_df["Duracao_Min"].iloc[0]
        if trend > 0:
            recs.append(
                f"⚠️ Tendência de alta no tempo total parado (**+{trend:.0f} min** entre o primeiro e o último mês analisado)."
            )
        elif trend < 0:
            recs.append(
                f"✅ Tendência de queda no tempo total parado (**{trend:.0f} min** no período analisado)."
            )

    return recs


def _safe_pct_change(v1: float | None, v2: float | None) -> float | None:
    if v1 is None or v2 is None or v1 == 0:
        return None
    return ((v2 - v1) / v1) * 100.0


@st.cache_data(show_spinner=False)
def compare_periods(
    data1: pd.DataFrame,
    data2: pd.DataFrame,
    start_date1: datetime,
    end_date1: datetime,
    start_date2: datetime,
    end_date2: datetime,
    num_machines: int,
    classification_config: dict,
) -> dict:
    """Compara dois períodos usando as datas exatas selecionadas e KPIs em minutos."""
    sched1 = calculate_scheduled_time(
        data1, start_date=start_date1, end_date=end_date1, num_machines=num_machines
    )
    sched2 = calculate_scheduled_time(
        data2, start_date=start_date2, end_date=end_date2, num_machines=num_machines
    )

    wf1, corr1 = calculate_efficiency_waterfall(data1, sched1["total_minutes"], classification_config)
    wf2, corr2 = calculate_efficiency_waterfall(data2, sched2["total_minutes"], classification_config)

    mtbf1, mttr1 = calculate_mtbf_mttr(corr1, wf1["G_produtiva_min"])
    mtbf2, mttr2 = calculate_mtbf_mttr(corr2, wf2["G_produtiva_min"])

    eff1, eff2 = wf1["eficiencia"], wf2["eficiencia"]
    stops1, stops2 = float(len(corr1)), float(len(corr2))
    down1, down2 = wf1["H_corretiva_min"], wf2["H_corretiva_min"]

    diff_mtbf = (mtbf2 - mtbf1) if (mtbf1 is not None and mtbf2 is not None) else None

    return {
        "waterfall1": wf1,
        "waterfall2": wf2,
        "corrective_count1": int(stops1),
        "corrective_count2": int(stops2),
        "metrics": {
            "efficiency": (eff1, eff2, eff2 - eff1, _safe_pct_change(eff1, eff2)),
            "mtbf": (mtbf1, mtbf2, diff_mtbf, _safe_pct_change(mtbf1, mtbf2)),
            "mttr": (mttr1, mttr2, mttr2 - mttr1, _safe_pct_change(mttr1, mttr2)),
            "total_stoppages": (stops1, stops2, stops2 - stops1, _safe_pct_change(stops1, stops2)),
            "total_downtime": (down1, down2, down2 - down1, _safe_pct_change(down1, down2)),
        },
    }
