"""
Chatbot engine — translates natural-language questions into SQL queries
against the transactions / sms_messages tables and returns friendly answers.

Supports Google Gemini and Groq LLM APIs with automatic fallback.
"""

import sqlite3
import json
import os
import re
from dotenv import load_dotenv

load_dotenv()
DB_PATH = "chatbot.db"

# ── Provider setup ────────────────────────────────────────────────────────────

gemini_key = os.environ.get("GEMINI_API_KEY")
groq_key = os.environ.get("GROQ_API_KEY")

# Configure Gemini if available
genai = None
if gemini_key:
    import google.generativeai as _genai
    _genai.configure(api_key=gemini_key)
    genai = _genai

# Configure Groq if available
groq_client = None
if groq_key:
    from groq import Groq
    groq_client = Groq(api_key=groq_key)

if not gemini_key and not groq_key:
    print("WARNING: Neither GEMINI_API_KEY nor GROQ_API_KEY found. Set at least one in .env")

# ── Model fallback chain ─────────────────────────────────────────────────────
# Each entry is (provider, model_name). Tried in order; skips if provider unavailable.

MODELS = []
if gemini_key:
    MODELS += [("gemini", "gemini-2.0-flash"), ("gemini", "gemini-1.5-flash")]
if groq_key:
    MODELS += [("groq", "llama-3.3-70b-versatile"), ("groq", "llama-3.1-8b-instant")]

# If nothing is configured, add a placeholder so error messages work
if not MODELS:
    MODELS = [("none", "none")]


SCHEMA = """
CREATE TABLE transactions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            TEXT    NOT NULL,   -- ISO-8601
    amount          REAL    NOT NULL,
    merchant        TEXT    NOT NULL,
    category        TEXT    NOT NULL,
    txn_type        TEXT    NOT NULL,   -- 'debit' or 'credit'
    payment_mode    TEXT    NOT NULL,
    status          TEXT    NOT NULL,   -- 'success', 'failed', or 'pending'
    reference_id    TEXT    NOT NULL
);

CREATE TABLE sms_messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    received_at     TEXT    NOT NULL,
    sender          TEXT    NOT NULL,
    body            TEXT    NOT NULL,
    transaction_id  INTEGER,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id)
);
"""

# ── SQL Safety ────────────────────────────────────────────────────────────────

DANGEROUS_KEYWORDS = re.compile(
    r'\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|TRUNCATE|REPLACE|ATTACH|DETACH)\b',
    re.IGNORECASE,
)


def _is_safe_sql(query: str) -> bool:
    """Return True only if the query is a read-only SELECT statement."""
    stripped = query.strip().rstrip(';').strip()
    if not stripped.upper().startswith('SELECT'):
        return False
    if DANGEROUS_KEYWORDS.search(stripped):
        return False
    return True


# ── Database helpers ──────────────────────────────────────────────────────────

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def execute_query(query: str):
    if not _is_safe_sql(query):
        return [{"error": "Blocked: only read-only SELECT queries are allowed."}]

    conn = get_connection()
    try:
        rows = conn.execute(query).fetchall()
        return [dict(r) for r in rows]
    except Exception as e:
        return [{"error": str(e)}]
    finally:
        conn.close()

def get_db_stats() -> dict:
    """Return quick aggregate stats for the sidebar dashboard."""
    conn = get_connection()
    try:
        total_txn = conn.execute("SELECT COUNT(*) as n FROM transactions").fetchone()["n"]
        total_spend = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as s FROM transactions WHERE txn_type='debit' AND status='success'"
        ).fetchone()["s"]
        total_income = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) as s FROM transactions WHERE txn_type='credit' AND status='success'"
        ).fetchone()["s"]
        success_rate = conn.execute(
            "SELECT ROUND(100.0 * SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) / COUNT(*), 1) as r FROM transactions"
        ).fetchone()["r"]
        return {
            "total_transactions": total_txn,
            "total_spend": total_spend,
            "total_income": total_income,
            "success_rate": success_rate,
        }
    except Exception:
        return {"total_transactions": 0, "total_spend": 0, "total_income": 0, "success_rate": 0}
    finally:
        conn.close()


# ── JSON helpers ──────────────────────────────────────────────────────────────

def _clean_json(text):
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    if text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def _validate_llm_response(data: dict) -> bool:
    """Validate the shape of the parsed JSON from the LLM."""
    if not isinstance(data, dict):
        return False
    if "sql_query" not in data:
        return False
    if data.get("response_type") not in ("table", "summary", "chart"):
        return False
    return True


# ── Unified LLM call ─────────────────────────────────────────────────────────

def _call_llm(prompt: str, provider: str, model_name: str) -> str:
    """Call the LLM and return raw text. Raises on failure."""
    if provider == "gemini":
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(prompt, request_options={"timeout": 30})
        return response.text
    elif provider == "groq":
        response = groq_client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=1024,
        )
        return response.choices[0].message.content
    else:
        raise RuntimeError("No API key configured. Set GEMINI_API_KEY or GROQ_API_KEY in .env")


def _is_quota_error(error: Exception) -> bool:
    """Check if an exception is a rate-limit / quota error."""
    error_str = str(error).lower()
    return any(kw in error_str for kw in ("quota", "429", "resource", "rate_limit", "rate limit"))


# ── Conversation helpers ─────────────────────────────────────────────────────

def format_history(history: list):
    if not history:
        return "None"
    
    formatted = []
    for msg in history:
        role = "User" if msg.get("role") == "user" else "Assistant"
        # Truncate content slightly if it's too long (like dataframes)
        content = str(msg.get("content", ""))
        if len(content) > 500:
            content = content[:500] + "... [truncated]"
        formatted.append(f"{role}: {content}")
    return "\n".join(formatted)


# ── LLM calls ────────────────────────────────────────────────────────────────

def get_sql_query(user_text: str, history: list = None):
    if not gemini_key and not groq_key:
        return "SELECT 'No API key configured — set GEMINI_API_KEY or GROQ_API_KEY in .env' as error", "summary"

    hist_str = format_history(history)

    prompt = f'''
You are a Text-to-SQL AI for a personal finance chatbot.
Below is the SQLite database schema:

{SCHEMA}

Recent Conversation History:
{hist_str}

The user asks: "{user_text}"

You must respond with ONLY a valid JSON object matching this structure:
{{
  "sql_query": "The SQL query to fetch the requested data",
  "response_type": "table" | "summary" | "chart"
}}

Rules:
- Context Awareness: If the user's question references a previous message (e.g. "what about last month?", "what was the total?", "did any of those fail?"), use the Recent Conversation History to infer what merchant, category, or condition they are talking about.
- If the user asks for a summary (e.g. "Total spent", "Summary of last 30 days", or a single metric answer), set response_type to "summary". The SQL should aggregate the data (e.g. SUM, COUNT, GROUP BY).
- If the user asks to see transactions or messages (e.g. "Show failed transactions", "SMS from HDFC"), set response_type to "table". The SQL should SELECT rows and optionally include LIMIT.
- If the user asks for a breakdown or comparison that is best visualized (e.g. "Category breakdown", "Top merchants", "monthly spending trend", "spending by payment mode"), set response_type to "chart". The SQL should GROUP BY the relevant dimension and include aggregated values. The first column should be the label/category and the second column should be the numeric value.
- The SQL query must be valid SQLite syntax.
- Ensure case-insensitivity where appropriate (e.g. LOWER(merchant) LIKE LOWER('%HDFC%')).
- Ensure the JSON is valid and parsable. Do not add markdown around it.
'''
    last_error = "No models configured"
    for provider, model_name in MODELS:
        try:
            raw = _call_llm(prompt, provider, model_name)
            parsed = json.loads(_clean_json(raw))

            if not _validate_llm_response(parsed):
                return "SELECT 'Invalid response structure from LLM' as error", "summary"

            return parsed.get("sql_query"), parsed.get("response_type", "table")

        except json.JSONDecodeError as e:
            print(f"Error decoding JSON from {provider}/{model_name}:", e)
            print("Raw response:", raw if raw else "None")
            return "SELECT 'Error parsing JSON from LLM' as error", "summary"
        except Exception as e:
            error_str = str(e).lower()
            if "timeout" in error_str:
                return "SELECT 'Request timed out — please try again' as error", "summary"
            print(f"LLM Error ({provider}/{model_name}): {e} — trying next model...")
            last_error = str(e)
            continue

    # All models exhausted
    return f"SELECT 'All models failed. Last error: {last_error}' as error", "summary"

def get_summary_response(user_text: str, data: list, history: list = None) -> str:
    hist_str = format_history(history)
    prompt = f'''
You are a helpful personal finance chatbot. 

Recent Conversation History:
{hist_str}

The user asked: "{user_text}"
I ran a SQL query to get the answer, and here is the result data in JSON format:
{json.dumps(data)}

Please write a brief, friendly, and concise response in markdown format to answer the user's question.
Use the conversation history if needed to understand what the user is referring to.
If the data indicates an error, politely inform the user.
Do not mention the SQL query or the JSON format in your response. Just provide the final answer (e.g., "💰 You spent ₹5,000 on food...").
'''
    last_error = "No models configured"
    for provider, model_name in MODELS:
        try:
            raw = _call_llm(prompt, provider, model_name)
            return raw.strip()
        except Exception as e:
            error_str = str(e).lower()
            if "timeout" in error_str:
                return "⏱️ The request timed out — please try again."
            print(f"LLM Error during summary ({provider}/{model_name}): {e} — trying next...")
            last_error = str(e)
            continue

    return f"⚠️ All models failed — please try again in a moment."


# ── Main entry point ─────────────────────────────────────────────────────────

def process_query(text: str, history: list = None):
    """
    Main entry point for Streamlit. 
    Returns (intent, result).
    intent is one of: "list_transactions", "summary", "chart", "error"
    """
    sql_query, response_type = get_sql_query(text, history)
    
    if not sql_query:
        return "error", "Sorry, I couldn't understand that request."
        
    data = execute_query(sql_query)
    
    # Check for query execution errors
    if len(data) > 0 and "error" in data[0]:
        return "error", f"❌ {data[0]['error']}"

    if response_type == "chart":
        return "chart", data
    elif response_type == "table":
        return "list_transactions", data
    else:
        summary = get_summary_response(text, data, history)
        return "summary", summary
