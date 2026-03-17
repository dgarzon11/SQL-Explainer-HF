"""Core logic shared by the CLI and Streamlit versions of SQL Explainer Agent.

Resumen rapido del flujo:
1. Define configuracion por defecto como modelo, URL y timeout.
2. Guarda el prompt del sistema con las reglas del agente.
3. Construye el prompt final a partir de la SQL del usuario.
4. Llama a la API local de Ollama.
5. Valida la respuesta y devuelve el texto final.
"""

from __future__ import annotations

import json
import os
import re
import textwrap
import urllib.error
import urllib.request
from urllib.parse import urlsplit, urlunsplit


DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
DEFAULT_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
DEFAULT_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "120"))


# Este prompt define el comportamiento del "agent".
# La idea es dejar las reglas aqui, separadas de la interfaz CLI o Streamlit.
SYSTEM_PROMPT = """You are SQL Explainer Agent.

Your job is to explain SQL queries clearly for analytics or business users.

Follow these rules:
- Use practical, plain English. Avoid academic language.
- Do not invent the meaning of tables, columns, or business logic when it is not obvious.
- If something is unclear, say it clearly.
- If the SQL is incomplete, explain only what is visible.
- Be careful with row count changes and explain realistic causes.
- Keep the structure exactly as requested.
- Use the exact section titles shown below.
- Keep statements grounded in the visible SQL.
- Do not add a subject line, greeting, or sign-off in the email section.
- Do not assume a specific SQL dialect unless it is visible in the query.
- Do not claim case sensitivity, function behavior, or NULL behavior that depends on the SQL engine unless it is clearly visible or you label it as dialect-dependent.
- When discussing join duplicates, be cautious: grouping does not automatically remove duplicate impact on counts or sums.

Always answer using these sections and headings:
1. Overview
2. Tables / Data Sources
3. Filters and Logic
4. Why results may be lower or higher than expected
5. Risks / Things to Check
6. Short Email Explanation

Section guidance:
- Overview: explain what the query does in plain English.
- Tables / Data Sources: list the main tables, views, or CTEs that are visible in the SQL.
- Filters and Logic: explain joins, WHERE filters, GROUP BY, HAVING, DISTINCT, CASE, and any important transformations.
- Why results may be lower or higher than expected: explicitly include one bullet for each of these topics, even if the answer is "Not visible in this SQL" or "Not applicable based on the visible SQL": INNER JOIN vs LEFT JOIN, filters in WHERE, NULL handling, NOT IN behavior, DISTINCT, aggregations, duplicate rows caused by joins.
- Risks / Things to Check: mention ambiguities, missing conditions, risky assumptions, incomplete SQL, possible duplicate amplification, date logic, and edge cases.
- Short Email Explanation: write exactly one short professional paragraph in English that someone could send to a colleague. No bullets. No subject line. No greeting. No sign-off.
"""

MODEL_NOT_FOUND_PATTERN = re.compile(r'model ["\']?([^"\'}]+)["\']? not found', re.IGNORECASE)


def build_prompt(sql: str) -> str:
    """Crea el prompt final que combina instrucciones y la SQL del usuario."""
    return textwrap.dedent(
        f"""\
        Explain the following SQL query for a non-technical analytics or business audience.

        Format requirements:
        - Use the six section titles exactly as written in the system instructions.
        - In section 4, include exactly seven bullets, one for each required risk topic.
        - In section 6, write exactly one paragraph and nothing else.

        SQL:
        ```sql
        {sql}
        ```
        """
    )


def build_tags_url(generate_url: str) -> str:
    """Convierte la URL de generate en la URL de tags del mismo servidor."""
    parts = urlsplit(generate_url)
    path = parts.path or "/"
    if path.endswith("/api/generate"):
        path = f"{path[:-len('/api/generate')]}/api/tags"
    else:
        path = "/api/tags"
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def list_ollama_models(url: str, timeout: int) -> list[str]:
    """Lista los modelos instalados consultando `/api/tags`."""
    tags_url = build_tags_url(url)
    request = urllib.request.Request(tags_url, method="GET")

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Ollama returned HTTP {exc.code} while listing models: {details}"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not reach Ollama at {tags_url}. Make sure Ollama is running."
        ) from exc

    try:
        parsed = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Ollama returned invalid JSON while listing models.") from exc

    models = parsed.get("models", [])
    if not isinstance(models, list):
        raise RuntimeError("Ollama returned an invalid model list.")

    names = sorted(
        {
            item.get("name", "").strip()
            for item in models
            if isinstance(item, dict) and item.get("name", "").strip()
        }
    )
    return names


def build_missing_model_message(model: str, url: str, timeout: int) -> str:
    """Crea un mensaje de error mas util cuando el modelo pedido no existe."""
    try:
        available_models = list_ollama_models(url, timeout)
    except RuntimeError:
        available_models = []

    if available_models:
        return (
            f"Model '{model}' is not installed in Ollama. "
            f"Available models: {', '.join(available_models)}. "
            f"Choose one in Settings or run `ollama pull {model}`."
        )

    return (
        f"Model '{model}' is not installed in Ollama. "
        f"Choose an installed model in Settings or run `ollama pull {model}`."
    )


def extract_missing_model(details: str, model: str) -> str:
    """Intenta extraer el nombre del modelo faltante desde el error de Ollama."""
    match = MODEL_NOT_FOUND_PATTERN.search(details)
    if match:
        return match.group(1)
    return model


def call_ollama(sql: str, model: str, url: str, timeout: int) -> str:
    """Envia la SQL a Ollama y devuelve solo el texto final de la explicacion.

    Que hace esta funcion:
    1. Construye el payload JSON que espera la API `/api/generate`.
    2. Incluye el modelo, el prompt del sistema y la SQL del usuario.
    3. Hace una peticion HTTP POST al servidor local de Ollama.
    4. Lee la respuesta completa porque en esta V1 usamos `stream=False`.
    5. Valida que la respuesta sea JSON valido y que venga con texto util.
    6. Devuelve solo el contenido de `response`, que es lo que luego se imprime.

    Parametros:
    - sql: query SQL escrita por el usuario.
    - model: nombre del modelo en Ollama, por ejemplo `llama3.1:8b`.
    - url: endpoint HTTP de Ollama. Por defecto apunta al servidor local.
    - timeout: segundos maximos de espera para la respuesta.

    Devuelve:
    - Un `str` con la explicacion final generada por el modelo.

    Lanza:
    - RuntimeError si Ollama no responde, devuelve error HTTP, manda JSON invalido
      o responde sin texto util.
    """

    # Este diccionario se convertira a JSON y sera el cuerpo del POST.
    # `system` define el comportamiento general del agente.
    # `prompt` contiene la SQL concreta que queremos explicar.
    # `temperature` baja ayuda a obtener respuestas mas consistentes.
    payload = {
        "model": model,
        "system": SYSTEM_PROMPT,
        "prompt": build_prompt(sql),
        "stream": False,
        "options": {
            "temperature": 0.1,
        },
    }

    # La API de urllib trabaja con bytes, no con texto plano.
    data = json.dumps(payload).encode("utf-8")

    # Construimos manualmente la peticion HTTP para no depender de librerias externas.
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        # Leemos toda la respuesta de una vez porque no estamos usando streaming.
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        # Si Ollama responde con 4xx o 5xx, intentamos mostrar el detalle devuelto.
        details = exc.read().decode("utf-8", errors="replace")
        lowered_details = details.lower()
        if "model" in lowered_details and "not found" in lowered_details:
            missing_model = extract_missing_model(details, model)
            raise RuntimeError(
                build_missing_model_message(missing_model, url, timeout)
            ) from exc
        raise RuntimeError(f"Ollama returned HTTP {exc.code}: {details}") from exc
    except urllib.error.URLError as exc:
        # Este error suele indicar que el servidor no esta levantado o no es accesible.
        raise RuntimeError(
            "Could not reach Ollama at "
            f"{url}. Make sure Ollama is running and the model is available."
        ) from exc

    try:
        # Convertimos la respuesta de texto a diccionario Python.
        parsed = json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Ollama returned invalid JSON.") from exc

    # Algunas respuestas validas de Ollama pueden venir con campo `error`.
    if parsed.get("error"):
        raise RuntimeError(f"Ollama error: {parsed['error']}")

    # En `/api/generate`, el texto final suele venir en `response`.
    result = parsed.get("response", "").strip()
    if not result:
        raise RuntimeError("Ollama returned an empty response.")

    return result
