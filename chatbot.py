"""
Chatbot engine — translates natural-language questions into SQL queries
against the transactions / sms_messages tables and returns friendly answers.

Uses keyword matching + simple NLP (no LLM dependency).
"""

import sqlite3
import re
from datetime import datetime, timedelta

DB_PATH = "chatbot.db"

# ── Helpers ──────────────────────────────────────────────────────────────────

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _rows_to_dicts(rows):
    return [dict(r) for r in rows]


def _fmt_money(val):
    if val is None:
        return "₹0.00"
    return f"₹{val:,.2f}"


def _parse_date_range(text: str):
    """Extract a date range from natural language."""
    today = datetime.now()
    text_lower = text.lower()

    MONTHS = {
        "january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
        "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6,
        "july": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9,
        "october": 10, "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12,
    }
    MONTH_PAT = "|".join(MONTHS.keys())

    # ── Relative keywords ────────────────────────────────────────────────

    if "today" in text_lower:
        start = today.replace(hour=0, minute=0, second=0)
        return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d %H:%M:%S")

    if "yesterday" in text_lower:
        y = today - timedelta(days=1)
        return y.strftime("%Y-%m-%d"), y.strftime("%Y-%m-%d 23:59:59")

    if "this week" in text_lower:
        start = today - timedelta(days=today.weekday())
        return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d %H:%M:%S")

    if "this month" in text_lower:
        start = today.replace(day=1)
        return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d %H:%M:%S")

    if "last month" in text_lower:
        first_this = today.replace(day=1)
        last_end = first_this - timedelta(days=1)
        last_start = last_end.replace(day=1)
        return last_start.strftime("%Y-%m-%d"), last_end.strftime("%Y-%m-%d 23:59:59")

    # "last N days"
    m = re.search(r"last\s+(\d+)\s+days?", text_lower)
    if m:
        days = int(m.group(1))
        start = today - timedelta(days=days)
        return start.strftime("%Y-%m-%d"), today.strftime("%Y-%m-%d %H:%M:%S")

    # "N days ago"
    m = re.search(r"(\d+)\s+days?\s+ago", text_lower)
    if m:
        days = int(m.group(1))
        d = today - timedelta(days=days)
        return d.strftime("%Y-%m-%d"), d.strftime("%Y-%m-%d 23:59:59")

    # ── Explicit date formats ────────────────────────────────────────────

    def _resolve_year(month_num, day=1):
        year = today.year
        try:
            dt = datetime(year, month_num, day)
        except ValueError:
            year -= 1
            dt = datetime(year, month_num, day)
            return year
        if dt > today:
            year -= 1
        return year

    # ISO: "2026-03-15" or "2026/03/15"
    m = re.search(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text_lower)
    if m:
        date_str = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        return date_str, f"{date_str} 23:59:59"

    # DD/MM/YYYY or DD-MM-YYYY
    m = re.search(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", text_lower)
    if m:
        day, mon, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        date_str = f"{year}-{mon:02d}-{day:02d}"
        return date_str, f"{date_str} 23:59:59"

    # "15 March 2026", "15th March 2026", "15 March", "15th Mar"
    m = re.search(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s+({MONTH_PAT})(?:\s+(\d{{4}}))?", text_lower)
    if m:
        day = int(m.group(1))
        month_num = MONTHS[m.group(2)]
        year = int(m.group(3)) if m.group(3) else _resolve_year(month_num, day)
        date_str = f"{year}-{month_num:02d}-{day:02d}"
        return date_str, f"{date_str} 23:59:59"

    # "March 15, 2026", "March 15th", "Mar 15"
    m = re.search(rf"({MONTH_PAT})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:[,]?\s+(\d{{4}}))?", text_lower)
    if m:
        month_num = MONTHS[m.group(1)]
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else _resolve_year(month_num, day)
        date_str = f"{year}-{month_num:02d}-{day:02d}"
        return date_str, f"{date_str} 23:59:59"

    # ── Month-only (e.g., "in january", "in feb") ────────────────────────

    for name, num in MONTHS.items():
        if name in text_lower:
            year = _resolve_year(num)
            from calendar import monthrange
            _, last_day = monthrange(year, num)
            return f"{year}-{num:02d}-01", f"{year}-{num:02d}-{last_day:02d} 23:59:59"

    return None, None


def _find_category(text: str):
    categories = ["shopping", "food", "travel", "entertainment", "groceries",
                   "transfer", "fuel", "insurance"]
    for cat in categories:
        if cat in text.lower():
            return cat.capitalize()
    return None


def _find_merchant(text: str):
    merchants = [
        "amazon", "flipkart", "swiggy", "zomato", "uber", "ola",
        "netflix", "spotify", "bigbasket", "dmart", "reliance",
        "irctc", "makemytrip", "phonepe", "google pay", "paytm",
        "starbucks", "mcdonald", "shell fuel", "hdfc insurance",
    ]
    for m in merchants:
        if m in text.lower():
            return m.title()
    return None


def _find_status(text: str):
    for s in ["failed", "pending", "success", "successful"]:
        if s in text.lower():
            return "success" if s == "successful" else s
    return None


def _find_txn_type(text: str):
    text_l = text.lower()
    if any(w in text_l for w in ["spent", "spend", "debit", "expense", "paid", "payment"]):
        return "debit"
    if any(w in text_l for w in ["received", "credit", "income", "earned"]):
        return "credit"
    return None


def _find_payment_mode(text: str):
    """Detect payment mode from natural language."""
    text_l = text.lower()
    mode_map = {
        "upi": "UPI",
        "credit card": "credit_card",
        "credit_card": "credit_card",
        "debit card": "debit_card",
        "debit_card": "debit_card",
        "net banking": "net_banking",
        "net_banking": "net_banking",
        "netbanking": "net_banking",
        "wallet": "wallet",
    }
    for keyword, mode_val in mode_map.items():
        if keyword in text_l:
            return mode_val
    return None


def _find_sms_sender(text: str):
    """Detect SMS sender/bank name from natural language."""
    text_l = text.lower()
    sender_map = {
        "hdfc": "HDFCBK",
        "hdfcbk": "HDFCBK",
        "icici": "ICICIB",
        "icicib": "ICICIB",
        "sbi": "SBIBNK",
        "sbibnk": "SBIBNK",
        "axis": "AXISBK",
        "axisbk": "AXISBK",
        "kotak": "KOTAKB",
        "kotakb": "KOTAKB",
    }
    for keyword, sender_val in sender_map.items():
        if keyword in text_l:
            return sender_val
    return None


def _find_id_range(text: str):
    """Extract transaction ID range from natural language.
    
    Supports patterns like:
      - "IDs from 25-45", "id 25 to 45", "ids 25-45"
      - "from 25 to 45", "between 25 and 45"
      - "id 42" (single ID)
    """
    text_l = text.lower()

    # Range: "id(s) from 25-45", "id 25-45", "ids 25 to 45"
    m = re.search(r"ids?\s+(?:from\s+)?(\d+)\s*[-–to]+\s*(\d+)", text_l)
    if m:
        return int(m.group(1)), int(m.group(2))

    # Range: "from 25 to 45", "from 25-45"
    m = re.search(r"from\s+(\d+)\s*[-–to]+\s*(\d+)", text_l)
    if m:
        return int(m.group(1)), int(m.group(2))

    # Range: "between 25 and 45"
    m = re.search(r"between\s+(\d+)\s+and\s+(\d+)", text_l)
    if m:
        return int(m.group(1)), int(m.group(2))

    # Single ID: "id 42", "transaction 42"
    m = re.search(r"(?:id|transaction)\s+#?(\d+)\b", text_l)
    if m:
        val = int(m.group(1))
        return val, val

    return None, None


def _get_limit(text: str, default: int = 20) -> str:
    """Return SQL LIMIT clause. If user says 'all', no limit."""
    text_l = text.lower()
    if re.search(r"\ball\b", text_l):
        return ""

    # "top N", "last N", "first N", "show N"
    m = re.search(r"(?:top|last|first|show|limit|recent)\s+(\d+)", text_l)
    if m:
        return f" LIMIT {int(m.group(1))}"

    return f" LIMIT {default}"


def _find_amount_filter(text: str):
    """Extract amount comparison from natural language.
    
    Returns a list of (sql_fragment, value) tuples, e.g.:
      "less than 6000"    → [("amount < ?", 6000.0)]
      "above 500"         → [("amount > ?", 500.0)]
      "between 1k and 5k" → [("amount >= ?", 1000.0), ("amount <= ?", 5000.0)]
      "exactly 500"       → [("amount = ?", 500.0)]
    """
    text_l = text.lower()
    results = []

    def _parse_num(s):
        """Parse '6000', '6,000', '6k', '1.5k' into float."""
        s = s.replace(",", "").strip()
        if s.endswith("k"):
            return float(s[:-1]) * 1000
        return float(s)

    # "between X and Y"
    m = re.search(r"between\s+([\d.,]+k?)\s+and\s+([\d.,]+k?)", text_l)
    if m:
        results.append(("amount >= ?", _parse_num(m.group(1))))
        results.append(("amount <= ?", _parse_num(m.group(2))))
        return results

    # "less than / under / below / lower than / cheaper than / lt"
    m = re.search(r"(?:less\s+than|under|below|lower\s+than|cheaper\s+than|lt|<)\s+([\d.,]+k?)", text_l)
    if m:
        results.append(("amount < ?", _parse_num(m.group(1))))
        return results

    # "greater than / above / over / more than / higher than / exceeding / gt"
    m = re.search(r"(?:greater\s+than|above|over|more\s+than|higher\s+than|exceeding|gt|>)\s+([\d.,]+k?)", text_l)
    if m:
        results.append(("amount > ?", _parse_num(m.group(1))))
        return results

    # "at least / minimum"
    m = re.search(r"(?:at\s+least|minimum|min)\s+([\d.,]+k?)", text_l)
    if m:
        results.append(("amount >= ?", _parse_num(m.group(1))))
        return results

    # "at most / maximum"
    m = re.search(r"(?:at\s+most|maximum|max|upto|up\s+to)\s+([\d.,]+k?)", text_l)
    if m:
        results.append(("amount <= ?", _parse_num(m.group(1))))
        return results

    # "exactly / equal to"
    m = re.search(r"(?:exactly|equal\s+to|equals)\s+([\d.,]+k?)", text_l)
    if m:
        results.append(("amount = ?", _parse_num(m.group(1))))
        return results

    return results


def _apply_amount_filter(conditions, params, text):
    """Apply amount filters to conditions/params lists."""
    for sql_frag, val in _find_amount_filter(text):
        conditions.append(sql_frag)
        params.append(val)


# ── Query handlers ───────────────────────────────────────────────────────────

def handle_total_spent(text: str):
    """Total amount spent with optional filters."""
    conn = get_connection()
    conditions, params = ["txn_type = 'debit'", "status = 'success'"], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    cat = _find_category(text)
    if cat:
        conditions.append("category = ?")
        params.append(cat)

    merchant = _find_merchant(text)
    if merchant:
        conditions.append("merchant LIKE ?")
        params.append(f"%{merchant}%")

    mode = _find_payment_mode(text)
    if mode:
        conditions.append("payment_mode = ?")
        params.append(mode)

    _apply_amount_filter(conditions, params, text)

    where = " AND ".join(conditions)
    row = conn.execute(f"SELECT SUM(amount) as total, COUNT(*) as cnt FROM transactions WHERE {where}", params).fetchone()
    conn.close()

    total = row["total"] or 0
    cnt = row["cnt"]
    parts = []
    if cat:
        parts.append(f"on **{cat}**")
    if merchant:
        parts.append(f"at **{merchant}**")
    if mode:
        parts.append(f"via **{mode.replace('_', ' ').upper()}**")
    if start:
        parts.append(f"from {start} to {end[:10]}")
    qualifier = " ".join(parts) if parts else "overall"

    return f"💰 You spent **{_fmt_money(total)}** across **{cnt}** transactions {qualifier}."


def handle_total_received(text: str):
    conn = get_connection()
    conditions, params = ["txn_type = 'credit'", "status = 'success'"], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    mode = _find_payment_mode(text)
    if mode:
        conditions.append("payment_mode = ?")
        params.append(mode)

    where = " AND ".join(conditions)
    row = conn.execute(f"SELECT SUM(amount) as total, COUNT(*) as cnt FROM transactions WHERE {where}", params).fetchone()
    conn.close()

    total = row["total"] or 0
    cnt = row["cnt"]
    time_q = f"from {start} to {end[:10]}" if start else "overall"
    return f"💵 You received **{_fmt_money(total)}** across **{cnt}** credit transactions {time_q}."


def handle_list_transactions(text: str):
    conn = get_connection()
    conditions, params = [], []

    # ID range filter
    id_start, id_end = _find_id_range(text)
    if id_start is not None:
        conditions.append("id BETWEEN ? AND ?")
        params.extend([id_start, id_end])

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    cat = _find_category(text)
    if cat:
        conditions.append("category = ?")
        params.append(cat)

    merchant = _find_merchant(text)
    if merchant:
        conditions.append("merchant LIKE ?")
        params.append(f"%{merchant}%")

    status = _find_status(text)
    if status:
        conditions.append("status = ?")
        params.append(status)

    txn_type = _find_txn_type(text)
    if txn_type:
        conditions.append("txn_type = ?")
        params.append(txn_type)

    mode = _find_payment_mode(text)
    if mode:
        conditions.append("payment_mode = ?")
        params.append(mode)

    _apply_amount_filter(conditions, params, text)

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    limit = _get_limit(text)
    # If an ID range is specified, don't impose a limit
    if id_start is not None:
        limit = ""
    rows = conn.execute(
        f"SELECT * FROM transactions {where} ORDER BY id ASC{limit}", params
    ).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def handle_sms_search(text: str):
    conn = get_connection()
    conditions, params = [], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("received_at BETWEEN ? AND ?")
        params.extend([start, end])

    # Filter by sender (bank name)
    sender = _find_sms_sender(text)
    if sender:
        conditions.append("sender = ?")
        params.append(sender)

    # keyword search in body (quoted text)
    keywords = re.findall(r'"([^"]+)"', text)
    for kw in keywords:
        conditions.append("body LIKE ?")
        params.append(f"%{kw}%")

    # Also search merchant in SMS body
    merchant = _find_merchant(text)
    if merchant:
        conditions.append("body LIKE ?")
        params.append(f"%{merchant}%")

    where = "WHERE " + " AND ".join(conditions) if conditions else ""
    limit = _get_limit(text)
    rows = conn.execute(
        f"SELECT * FROM sms_messages {where} ORDER BY received_at DESC{limit}", params
    ).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def handle_category_breakdown(text: str):
    conn = get_connection()
    conditions, params = ["txn_type = 'debit'", "status = 'success'"], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    where = " AND ".join(conditions)
    rows = conn.execute(
        f"""SELECT category, SUM(amount) as total, COUNT(*) as cnt
            FROM transactions WHERE {where}
            GROUP BY category ORDER BY total DESC""",
        params,
    ).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def handle_top_merchants(text: str):
    conn = get_connection()
    conditions, params = ["txn_type = 'debit'", "status = 'success'"], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    where = " AND ".join(conditions)
    rows = conn.execute(
        f"""SELECT merchant, SUM(amount) as total, COUNT(*) as cnt
            FROM transactions WHERE {where}
            GROUP BY merchant ORDER BY total DESC LIMIT 10""",
        params,
    ).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def handle_payment_mode_breakdown(text: str):
    conn = get_connection()
    conditions, params = ["status = 'success'"], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    txn_type = _find_txn_type(text)
    if txn_type:
        conditions.append("txn_type = ?")
        params.append(txn_type)

    where = " AND ".join(conditions)
    rows = conn.execute(
        f"""SELECT payment_mode, SUM(amount) as total, COUNT(*) as cnt
            FROM transactions WHERE {where}
            GROUP BY payment_mode ORDER BY total DESC""",
        params,
    ).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def handle_failed_transactions(text: str):
    conn = get_connection()
    conditions, params = ["status = 'failed'"], []

    start, end = _parse_date_range(text)
    if start:
        conditions.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    merchant = _find_merchant(text)
    if merchant:
        conditions.append("merchant LIKE ?")
        params.append(f"%{merchant}%")

    cat = _find_category(text)
    if cat:
        conditions.append("category = ?")
        params.append(cat)

    mode = _find_payment_mode(text)
    if mode:
        conditions.append("payment_mode = ?")
        params.append(mode)

    _apply_amount_filter(conditions, params, text)

    limit = _get_limit(text)
    rows = conn.execute(
        f"SELECT * FROM transactions WHERE {' AND '.join(conditions)} ORDER BY date DESC{limit}",
        params,
    ).fetchall()
    conn.close()
    return _rows_to_dicts(rows)


def handle_summary(text: str):
    conn = get_connection()
    conditions_base, params = [], []

    start, end = _parse_date_range(text)
    if start:
        conditions_base.append("date BETWEEN ? AND ?")
        params.extend([start, end])

    where = "WHERE " + " AND ".join(conditions_base) if conditions_base else ""

    stats = conn.execute(
        f"""SELECT
                COUNT(*) as total_txns,
                SUM(CASE WHEN txn_type='debit' AND status='success' THEN amount ELSE 0 END) as total_debits,
                SUM(CASE WHEN txn_type='credit' AND status='success' THEN amount ELSE 0 END) as total_credits,
                SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) as failed_count,
                SUM(CASE WHEN status='pending' THEN 1 ELSE 0 END) as pending_count
            FROM transactions {where}""",
        params,
    ).fetchone()
    conn.close()

    time_q = f"from {start} to {end[:10]}" if start else "across all time"
    debits = stats["total_debits"] or 0
    credits = stats["total_credits"] or 0
    return (
        f"📊 **Summary** ({time_q}):\n\n"
        f"- **Total transactions:** {stats['total_txns']}\n"
        f"- **Total debits:** {_fmt_money(debits)}\n"
        f"- **Total credits:** {_fmt_money(credits)}\n"
        f"- **Net flow:** {_fmt_money(credits - debits)}\n"
        f"- **Failed:** {stats['failed_count']}  |  **Pending:** {stats['pending_count']}"
    )


# ── Intent classification ────────────────────────────────────────────────────

def classify_intent(text: str) -> str:
    """
    Classify user intent with priority-based pattern matching.
    
    Key design: when the user says "show credit transactions" or 
    "list debit transactions", the intent is to LIST rows, not to
    get a total summary.  We check for "list/show" BEFORE "credit/debit".
    Similarly, "SMS from HDFC" should route to SMS search.
    """
    text_l = text.lower()

    # ── Highest priority: explicit summary / overview ────────────────────
    if re.search(r"\b(summary|overview|report|dashboard)\b", text_l):
        return "summary"

    # ── Category breakdown ───────────────────────────────────────────────
    if re.search(r"\b(category|breakdown|split|pie)\b", text_l):
        return "category_breakdown"

    # ── Top merchants ────────────────────────────────────────────────────
    if re.search(r"(top\s+merchant|where.*spend.*most|highest.*merchant)", text_l):
        return "top_merchants"

    # ── Payment mode breakdown ───────────────────────────────────────────
    if re.search(r"(payment\s+mode|payment\s+method|which\s+(mode|method|way)|upi\s+vs|card\s+vs|how\s+did\s+i\s+pay|paid\s+(?:by|using|via)\s+what|mode.*(?:most|used|popular|frequent))", text_l):
        return "payment_mode_breakdown"

    # ── Failed transactions ──────────────────────────────────────────────
    if re.search(r"\b(fail|failed|failure|declined|reject|rejected)\b", text_l):
        return "failed_transactions"

    # ── SMS / messages (BEFORE show/list so "show messages" → sms) ───────
    if re.search(r"\b(sms|messages?|texts?|alerts?|notifications?)\b", text_l):
        return "sms_search"

    # ── "How much" questions → always a total ────────────────────────────
    if re.search(r"how\s+much", text_l):
        if any(w in text_l for w in ["receive", "received", "credit", "credited", "income", "earn"]):
            return "total_received"
        return "total_spent"

    # ── "Total" questions → aggregate summary ────────────────────────────
    if re.search(r"\b(total)\b", text_l):
        if _find_txn_type(text) == "credit":
            return "total_received"
        return "total_spent"

    # ── If "show/list/all/display" is present → list transactions ────────
    #    This must come BEFORE the credit/debit check so that
    #    "show credit transactions" → list, not total_received.
    if re.search(r"\b(show|list|display|all|recent|latest|history|give|get|find|view)\b", text_l):
        return "list_transactions"

    # ── Pure "spent/spend/expense" without "show" → total spent ──────────
    if re.search(r"\b(spent|spend|expenses?|paid|payment)\b", text_l):
        return "total_spent"

    # ── Pure "credit/received" without "show" → total received ───────────
    if re.search(r"\b(receiv\w*|credited?|income|earn\w*)\b", text_l):
        return "total_received"

    # ── "transaction(s)" alone → list ────────────────────────────────────
    if re.search(r"\btransaction", text_l):
        return "list_transactions"

    # ── Fallback: if we detect a payment mode, merchant, etc. → list ─────
    if _find_payment_mode(text) or _find_merchant(text) or _find_category(text):
        return "list_transactions"

    return "list_transactions"  # ultimate default


HANDLERS = {
    "summary": handle_summary,
    "category_breakdown": handle_category_breakdown,
    "top_merchants": handle_top_merchants,
    "payment_mode_breakdown": handle_payment_mode_breakdown,
    "failed_transactions": handle_failed_transactions,
    "sms_search": handle_sms_search,
    "total_received": handle_total_received,
    "total_spent": handle_total_spent,
    "list_transactions": handle_list_transactions,
}


def process_query(text: str):
    """
    Main entry point.  Returns (intent, result).
    result is either a string message or a list of dicts (table data).
    """
    intent = classify_intent(text)
    handler = HANDLERS[intent]
    result = handler(text)
    return intent, result
