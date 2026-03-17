#!/usr/bin/env python3
"""Streamlit interface for SQL Explainer Agent."""

from __future__ import annotations

import streamlit as st

from sql_explainer_core import (
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    DEFAULT_URL,
    call_ollama,
    list_ollama_models,
)


EXAMPLE_SQL = """SELECT
    employee_id,
    first_name,
    last_name,
    department,
    salary
FROM employees
WHERE department = 'Sales'
  AND salary > 50000
ORDER BY salary DESC;"""

SQL_INPUT_HEIGHT = 360
EXPLANATION_PANEL_HEIGHT = 430


def initialize_state() -> None:
    """Carga valores iniciales una sola vez para no perder el texto en cada rerun."""
    st.session_state.setdefault("sql_input", "")
    st.session_state.setdefault("explanation", "")
    st.session_state.setdefault("error_message", "")
    st.session_state.setdefault("ollama_model", DEFAULT_MODEL)
    st.session_state.setdefault("ollama_url", DEFAULT_URL)
    st.session_state.setdefault("ollama_timeout", DEFAULT_TIMEOUT)


def render_sidebar() -> tuple[str, str, int]:
    """Dibuja la configuracion lateral y devuelve los valores seleccionados."""
    with st.sidebar:
        st.header("Settings")
        url = st.text_input("Ollama URL", key="ollama_url")
        timeout = st.number_input(
            "Timeout (seconds)",
            min_value=10,
            max_value=600,
            step=10,
            key="ollama_timeout",
        )
        available_models: list[str] = []
        model_lookup_error = ""
        replaced_model = ""

        try:
            available_models = list_ollama_models(url, int(timeout))
        except RuntimeError as exc:
            model_lookup_error = str(exc)

        if available_models:
            if st.session_state.ollama_model not in available_models:
                replaced_model = st.session_state.ollama_model
                st.session_state.ollama_model = available_models[0]

            model = st.selectbox("Model", options=available_models, key="ollama_model")
            if replaced_model:
                st.info(
                    f"Model '{replaced_model}' is not installed. Using '{model}' instead."
                )
            st.caption(f"Detected {len(available_models)} installed model(s) from Ollama.")
        else:
            model = st.text_input("Model", key="ollama_model")
            if model_lookup_error:
                st.caption(model_lookup_error)

        st.divider()
        if st.button("Load Example", use_container_width=True):
            st.session_state.sql_input = EXAMPLE_SQL
        if st.button("Clear", use_container_width=True):
            st.session_state.sql_input = ""
            st.session_state.explanation = ""
            st.session_state.error_message = ""

        st.caption("This app sends your SQL to your local Ollama server.")

    return model, url, int(timeout)


def explain_sql(sql: str, model: str, url: str, timeout: int) -> None:
    """Ejecuta la llamada a Ollama y guarda resultado o error en session_state."""
    if not sql.strip():
        st.session_state.error_message = "Please paste a SQL query before running the explanation."
        st.session_state.explanation = ""
        return

    try:
        with st.spinner("Explaining query with Ollama..."):
            st.session_state.explanation = call_ollama(sql, model, url, timeout)
            st.session_state.error_message = ""
    except Exception as exc:  # noqa: BLE001 - keep Streamlit errors simple for V1.
        st.session_state.error_message = str(exc)
        st.session_state.explanation = ""


def main() -> None:
    """Construye la interfaz Streamlit y conecta la UI con Ollama."""
    st.set_page_config(page_title="SQL Explainer Agent", layout="wide")
    initialize_state()
    model, url, timeout = render_sidebar()

    st.title("SQL Explainer Agent")
    st.caption(
        "Paste a SQL query and get a practical explanation for analytics or business users "
        "using your local Ollama model."
    )

    left_col, right_col = st.columns([1.05, 0.95], gap="large")

    with left_col:
        st.subheader("SQL Query")
        st.text_area(
            "Paste SQL",
            key="sql_input",
            height=SQL_INPUT_HEIGHT,
            label_visibility="collapsed",
            placeholder="SELECT * FROM your_table WHERE created_at >= CURRENT_DATE - INTERVAL '7 days';",
        )

        action_col, clear_col = st.columns(2)
        if action_col.button("Explain Query", type="primary", use_container_width=True):
            explain_sql(st.session_state.sql_input, model, url, timeout)
        if clear_col.button("Clear Result", use_container_width=True):
            st.session_state.explanation = ""
            st.session_state.error_message = ""

    with right_col:
        st.subheader("Explanation")
        with st.container(height=EXPLANATION_PANEL_HEIGHT):
            if st.session_state.error_message:
                st.error(st.session_state.error_message)
            elif st.session_state.explanation:
                st.markdown(st.session_state.explanation)
            else:
                st.info("Run the explanation to see the six-section output here.")


if __name__ == "__main__":
    main()
