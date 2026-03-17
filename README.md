# SQL Explainer Agent

Simple local app in Python that sends a SQL query to a local Ollama model and returns a structured explanation for analytics or business users.

This branch includes:
- A CLI version in `sql_explainer.py`
- A Streamlit version in `streamlit_app.py`
- Shared Ollama logic in `sql_explainer_core.py`

## Requirements

- Python 3.9+
- [Ollama](https://ollama.com/) running locally
- A downloaded model such as `llama3.1`, `qwen2.5`, `mistral`, or `gemma2`

## Install Streamlit

```bash
python3 -m pip install -r requirements.txt
```

## Run the Streamlit app

```bash
streamlit run streamlit_app.py
```

Then open the local URL shown by Streamlit, paste your SQL query, pick a model if needed, and click `Explain Query`.

## Run the CLI version

```bash
python3 sql_explainer.py
```

Paste the SQL query and finish with one of these options:
- A blank line after the SQL
- A line containing only `:end`
- `Ctrl-D` on macOS/Linux or `Ctrl-Z` then Enter on Windows

## Change the model

```bash
python3 sql_explainer.py --model qwen2.5
```

The Streamlit app also lets you change the model and Ollama URL from the sidebar.

## Environment variables

```bash
export OLLAMA_MODEL=mistral
export OLLAMA_URL=http://localhost:11434/api/generate
export OLLAMA_TIMEOUT=120
```
