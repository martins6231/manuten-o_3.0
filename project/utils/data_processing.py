import io
import unicodedata
from datetime import datetime, time as dt_time, timedelta

import pandas as pd
import streamlit as st

MACHINE_MAPPING = {
    78: "PET",
    79: "TETRA 1000",
    80: "TETRA 200",
    89: "SIG 1000",
    91: "SIG 200",
}

COLUMN_ALIASES = {
    "maquina": "Máquina",
    "linha": "Máquina",
    "inicio": "Inicio",
    "data inicio": "Inicio",
    "fim": "Fim",
    "data fim": "Fim",
    "duracao": "Duração",
    "tempo": "Duração",
    "parada": "Parada",
    "motivo": "Parada",
    "causa": "Parada",
    "area responsavel": "Área Responsável",
    "area": "Área Responsável",
    "setor": "Área Responsável",
}

REQUIRED_COLUMNS = ["Máquina", "Inicio", "Fim", "Duração", "Parada", "Área Responsável"]

MONTHS_PT = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}


def normalize_text(text) -> str:
    """Remove acentos, espaços extras e converte para maiúsculas para comparação segura."""
    if pd.isna(text):
        return ""
    s = str(text).strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return " ".join(s.upper().split())


def _normalize_column_names(df: pd.DataFrame) -> pd.DataFrame:
    """Padroniza nomes de colunas conhecidas aceitando variações com/sem acento."""
    rename_map = {}
    existing_targets = set(df.columns)
    for col in df.columns:
        clean_col = str(col).strip()
        key = normalize_text(clean_col).lower()
        target = COLUMN_ALIASES.get(key)
        if target and target not in existing_targets:
            rename_map[col] = target
            existing_targets.add(target)
        elif clean_col != col:
            rename_map[col] = clean_col
    return df.rename(columns=rename_map)


def _map_machine_name(value) -> str:
    """Mapeia códigos numéricos (int, float ou string numérica) mantendo nomes já legíveis."""
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        code = int(value)
        return MACHINE_MAPPING.get(code, f"Máquina {code}")
    s = str(value).strip()
    try:
        code = int(float(s))
        return MACHINE_MAPPING.get(code, f"Máquina {code}")
    except ValueError:
        return s


def _parse_single_duration(val) -> pd.Timedelta:
    """Converte qualquer formato comum vindo do Excel (time, timedelta, str, float) em Timedelta."""
    if pd.isna(val):
        return pd.NaT
    if isinstance(val, (pd.Timedelta, timedelta)):
        return pd.Timedelta(val)
    if isinstance(val, dt_time):
        return pd.Timedelta(
            hours=val.hour,
            minutes=val.minute,
            seconds=val.second,
            microseconds=val.microsecond,
        )
    if isinstance(val, (int, float)):
        # Fração de dia padrão do Excel (ex: 0.5 = 12h)
        if val >= 0:
            return pd.Timedelta(days=float(val))
        return pd.NaT

    s = str(val).strip()
    if not s:
        return pd.NaT

    # Tenta parser nativo do pandas primeiro
    parsed = pd.to_timedelta(s, errors="coerce")
    if not pd.isna(parsed):
        return parsed

    # Fallback para formatos H:MM:SS (inclusive >24h) ou HH:MM
    parts = s.split(":")
    try:
        if len(parts) == 3:
            h, m, sec = int(parts[0]), int(parts[1]), float(parts[2].replace(",", "."))
            return pd.Timedelta(hours=h, minutes=m, seconds=sec)
        if len(parts) == 2:
            h, m = int(parts[0]), int(parts[1])
            return pd.Timedelta(hours=h, minutes=m)
    except ValueError:
        return pd.NaT
    return pd.NaT


@st.cache_data(show_spinner=False)
def load_and_process_excel(file_bytes: bytes) -> tuple[pd.DataFrame, dict]:
    """Lê os bytes do Excel em cache e executa limpeza, validação e enriquecimento."""
    raw_df = pd.read_excel(io.BytesIO(file_bytes))
    return process_data(raw_df)


def process_data(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Valida, limpa e prepara o DataFrame de paradas."""
    df_processed = _normalize_column_names(df.copy())

    missing = [col for col in REQUIRED_COLUMNS if col not in df_processed.columns]
    if missing:
        raise ValueError(
            f"Colunas obrigatórias não encontradas no Excel: {', '.join(missing)}. "
            f"Colunas presentes: {', '.join(map(str, df_processed.columns))}"
        )

    initial_rows = len(df_processed)

    df_processed["Máquina"] = df_processed["Máquina"].apply(_map_machine_name)

    for col in ["Inicio", "Fim"]:
        df_processed[col] = pd.to_datetime(df_processed[col], errors="coerce", dayfirst=True)

    # Converte Duração de forma robusta
    df_processed["Duração"] = df_processed["Duração"].apply(_parse_single_duration)

    # Fallback: se Duração falhou mas Inicio e Fim são válidos, calcula Fim - Inicio
    missing_dur = df_processed["Duração"].isna() & df_processed["Inicio"].notna() & df_processed["Fim"].notna()
    if missing_dur.any():
        calc_dur = df_processed.loc[missing_dur, "Fim"] - df_processed.loc[missing_dur, "Inicio"]
        df_processed.loc[missing_dur, "Duração"] = calc_dur.where(calc_dur >= pd.Timedelta(0))

    # Limpa colunas textuais
    df_processed["Parada"] = (
        df_processed["Parada"].fillna("Não Informado").astype(str).str.strip()
    )
    df_processed["Área Responsável"] = (
        df_processed["Área Responsável"].fillna("Não Informado").astype(str).str.strip()
    )

    # Remove linhas inválidas ou com duração negativa
    df_processed = df_processed.dropna(subset=["Máquina", "Inicio", "Fim", "Duração"])
    df_processed = df_processed[df_processed["Duração"] >= pd.Timedelta(0)].copy()

    if df_processed.empty:
        raise ValueError(
            "Nenhum registro válido restou após a limpeza. Verifique o formato das datas e durações."
        )

    # Colunas numéricas de duração (base para todos os KPIs)
    df_processed["Duracao_Min"] = df_processed["Duração"].dt.total_seconds() / 60.0
    df_processed["Duracao_Horas"] = df_processed["Duracao_Min"] / 60.0

    # Colunas temporais auxiliares
    df_processed["Ano"] = df_processed["Inicio"].dt.year
    df_processed["Mês"] = df_processed["Inicio"].dt.month
    df_processed["Ano-Mês"] = df_processed["Inicio"].dt.strftime("%Y-%m")
    df_processed["Semana"] = df_processed["Inicio"].dt.isocalendar().week.astype(int)
    df_processed["Dia_Semana"] = df_processed["Inicio"].dt.dayofweek
    df_processed["Hora"] = df_processed["Inicio"].dt.hour

    stats = {
        "initial_rows": initial_rows,
        "valid_rows": len(df_processed),
        "dropped_rows": initial_rows - len(df_processed),
    }
    return df_processed, stats


def detect_classification_column(df: pd.DataFrame) -> str:
    """Escolhe automaticamente a melhor coluna para classificar paradas na cascata OEE."""
    preferred_keywords = [
        "CLASSIFICACAO",
        "TIPO DE PARADA",
        "TIPO PARADA",
        "GRUPO DE PARADA",
        "GRUPO",
        "CATEGORIA",
        "CLASSE",
        "TIPO",
    ]
    for col in df.columns:
        norm = normalize_text(col)
        if any(kw == norm or kw in norm for kw in preferred_keywords):
            if col not in {"Parada", "Inicio", "Fim", "Duração"}:
                return col
    return "Área Responsável"


def suggest_waterfall_defaults(df: pd.DataFrame, class_col: str) -> dict:
    """Pré-seleciona valores da coluna de classificação nas etapas B, SS, D, F, J, L."""
    unique_vals = sorted(df[class_col].dropna().astype(str).str.strip().unique().tolist())

    defaults = {
        "class_col": class_col,
        "corporativa": [],
        "sem_sistema": [],
        "programada": [],
        "externa": [],
        "velocidade": [],
        "qualidade": [],
    }

    for val in unique_vals:
        norm = normalize_text(val)
        if any(k in norm for k in ["CORPORATIV", "PCP", "SEM DEMANDA", "FERIADO"]):
            defaults["corporativa"].append(val)
        elif any(k in norm for k in ["SEM SISTEMA", "SISTEMA OFF"]):
            defaults["sem_sistema"].append(val)
        elif any(k in norm for k in ["PROGRAMAD", "PREVENTIV", "PLANEJAD"]):
            defaults["programada"].append(val)
        elif any(k in norm for k in ["EXTERN", "CONCESSION"]):
            defaults["externa"].append(val)
        elif "VELOCIDAD" in norm:
            defaults["velocidade"].append(val)
        elif "QUALIDAD" in norm and "PERDA" in norm:
            defaults["qualidade"].append(val)

    return defaults


def format_minutes_as_hm(minutes: float) -> str:
    """Formata minutos como 'Xh Ymin' para leitura rápida em subtítulos."""
    if minutes is None or pd.isna(minutes):
        return "—"
    total_sec = int(round(max(0.0, minutes) * 60))
    hours = total_sec // 3600
    mins = (total_sec % 3600) // 60
    secs = total_sec % 60
    return f"{hours}:{mins:02d}:{secs:02d}"


def get_month_name(month_year: str) -> str:
    """Converte 'YYYY-MM' para nome legível em português."""
    if not month_year or month_year == "Todos":
        return "Todos os Meses"
    try:
        dt = datetime.strptime(month_year, "%Y-%m")
        return f"{MONTHS_PT[dt.month]} {dt.year}"
    except ValueError:
        return str(month_year)


@st.cache_data(show_spinner=False)
def filter_data(
    df: pd.DataFrame,
    machine: str = "Todas",
    month: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> pd.DataFrame:
    """Filtra o DataFrame por máquina e por mês ou intervalo de datas."""
    filtered = df
    if machine and machine != "Todas":
        filtered = filtered[filtered["Máquina"] == machine]

    if start_date is not None and end_date is not None:
        filtered = filtered[
            (filtered["Inicio"] >= start_date) & (filtered["Inicio"] <= end_date)
        ]
    elif month and month != "Todos":
        filtered = filtered[filtered["Ano-Mês"] == month]

    return filtered.copy()


@st.cache_data(show_spinner=False)
def to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Dados") -> bytes:
    """Gera bytes de arquivo Excel para uso direto com st.download_button."""
    export_df = df.copy()
    for col in export_df.columns:
        if pd.api.types.is_timedelta64_dtype(export_df[col]):
            export_df[col] = export_df[col].apply(
                lambda x: format_minutes_as_hm(x.total_seconds() / 60.0) if pd.notna(x) else ""
            )

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine="xlsxwriter") as writer:
        export_df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
    return output.getvalue()
