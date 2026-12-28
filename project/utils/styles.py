import streamlit as st


def apply_styles():
    """Aplica estilos CSS limpos e responsivos para a aplicação."""
    st.markdown(
        """
        <style>
        body {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            color: #2c3e50;
        }

        .main-title {
            font-size: 2.1rem;
            font-weight: 700;
            text-align: center;
            margin: 0.5rem 0 1rem 0;
            letter-spacing: -0.5px;
            background: linear-gradient(45deg, #264653, #2a9d8f);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }

        .section-title {
            font-size: 1.35rem;
            font-weight: 600;
            color: #264653;
            border-bottom: 2px solid #2a9d8f;
            padding-bottom: 0.4rem;
            margin: 1.5rem 0 1rem 0;
        }

        .metric-card {
            background-color: #ffffff;
            padding: 1.25rem 1rem;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.06);
            text-align: center;
            border-top: 4px solid #2a9d8f;
            border-left: 1px solid #eef0f2;
            border-right: 1px solid #eef0f2;
            border-bottom: 1px solid #eef0f2;
            margin-bottom: 0.75rem;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }

        .metric-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 6px 14px rgba(0, 0, 0, 0.10);
        }

        .metric-card.secondary {
            border-top-color: #3498db;
        }

        .metric-card.warning {
            border-top-color: #e76f51;
        }

        .metric-value {
            font-size: 1.95rem;
            color: #1d3557;
            font-weight: 700;
            line-height: 1.1;
            margin-bottom: 0.35rem;
        }

        .metric-label {
            color: #457b9d;
            font-size: 0.82rem;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            font-weight: 600;
        }

        .metric-sub {
            color: #6c757d;
            font-size: 0.78rem;
            margin-top: 0.25rem;
        }

        .stButton > button {
            background-color: #2a9d8f;
            color: #ffffff;
            border: none;
            border-radius: 6px;
            padding: 0.5rem 1rem;
            font-weight: 600;
            letter-spacing: 0.3px;
            transition: all 0.2s ease;
        }

        .stButton > button:hover {
            background-color: #21867a;
            color: #ffffff;
            transform: translateY(-1px);
        }

        .footer {
            text-align: center;
            padding: 1.5rem 0 0.5rem 0;
            margin-top: 2.5rem;
            font-size: 0.85rem;
            color: #6c757d;
            border-top: 1px solid #dee2e6;
        }

        @media (max-width: 768px) {
            .main-title { font-size: 1.6rem; }
            .metric-value { font-size: 1.55rem; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
