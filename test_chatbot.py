"""
Systematic test of every query pattern the chatbot should handle.
Prints PASS/FAIL for each test case.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from chatbot import classify_intent, process_query, _parse_date_range, _find_id_range, _find_merchant, _find_category, _find_payment_mode, _find_sms_sender, _find_txn_type, _find_status, _get_limit

PASS = 0
FAIL = 0

def check(label, expected, actual):
    global PASS, FAIL
    if expected == actual:
        PASS += 1
    else:
        FAIL += 1
        print(f"  FAIL: {label}")
        print(f"        expected: {expected}")
        print(f"        got:      {actual}")

def check_has_results(label, query):
    """Check that a query returns results (non-empty list or non-empty string)."""
    global PASS, FAIL
    intent, result = process_query(query)
    if isinstance(result, str) and len(result) > 0:
        PASS += 1
    elif isinstance(result, list) and len(result) > 0:
        PASS += 1
    else:
        FAIL += 1
        print(f"  FAIL (no results): {label}")
        print(f"        query: {query}")
        print(f"        intent: {intent}, result: {result}")

def check_intent(label, query, expected_intent):
    global PASS, FAIL
    actual = classify_intent(query)
    if actual == expected_intent:
        PASS += 1
    else:
        FAIL += 1
        print(f"  FAIL: {label}")
        print(f"        query:    {query}")
        print(f"        expected: {expected_intent}")
        print(f"        got:      {actual}")

# ═══════════════════════════════════════════════════════════════════════
print("\n=== INTENT CLASSIFICATION ===\n")

# Summary
check_intent("summary basic", "give me a summary", "summary")
check_intent("summary overview", "overview of my spending", "summary")
check_intent("summary report", "monthly report", "summary")
check_intent("summary dashboard", "show dashboard", "summary")

# Category breakdown
check_intent("category breakdown", "category breakdown", "category_breakdown")
check_intent("category split", "spending split", "category_breakdown")
check_intent("category pie", "show pie chart", "category_breakdown")

# Top merchants
check_intent("top merchants", "top merchants", "top_merchants")
check_intent("top merchants v2", "where did I spend the most", "top_merchants")
check_intent("highest merchant", "highest merchant spending", "top_merchants")

# Failed transactions
check_intent("failed basic", "show failed transactions", "failed_transactions")
check_intent("failed declined", "any declined payments", "failed_transactions")
check_intent("failed rejected", "rejected transactions", "failed_transactions")
check_intent("failed swiggy", "failed transactions of swiggy", "failed_transactions")

# SMS search
check_intent("sms basic", "show SMS", "sms_search")
check_intent("sms alerts", "SMS alerts from HDFC", "sms_search")
check_intent("sms messages", "show messages from SBI", "sms_search")
check_intent("sms notifications", "notifications from bank", "sms_search")
check_intent("text alerts", "text alerts", "sms_search")

# How much → totals
check_intent("how much spent", "how much did I spend", "total_spent")
check_intent("how much on food", "how much did I spend on food", "total_spent")
check_intent("how much received", "how much did I receive", "total_received")
check_intent("how much credited", "how much was credited", "total_received")

# Total
check_intent("total spent", "total spent this month", "total_spent")
check_intent("total received", "total credits this month", "total_received")
check_intent("total income", "total income", "total_received")

# Show/list → list_transactions (even with credit/debit)
check_intent("show credit txns", "show credit transactions", "list_transactions")
check_intent("show debit txns", "show debit transactions", "list_transactions")
check_intent("list all", "list all transactions", "list_transactions")
check_intent("recent txns", "recent transactions", "list_transactions")
check_intent("show netflix", "show Netflix transactions", "list_transactions")
check_intent("display upi", "display UPI transactions", "list_transactions")
check_intent("view history", "view transaction history", "list_transactions")
check_intent("find amazon", "find Amazon orders", "list_transactions")
check_intent("get swiggy", "get swiggy transactions", "list_transactions")

# Pure spending without show
check_intent("spent food", "spent on food", "total_spent")
check_intent("expenses", "my expenses this month", "total_spent")
check_intent("paid uber", "paid to uber", "total_spent")

# Pure credit without show
check_intent("received credits", "received from PhonePe", "total_received")
check_intent("income earned", "income earned this month", "total_received")

# Ambiguous / edge cases
check_intent("transactions alone", "transactions", "list_transactions")
check_intent("amazon alone", "amazon", "list_transactions")
check_intent("upi alone", "UPI", "list_transactions")
check_intent("just food", "food", "list_transactions")

# ═══════════════════════════════════════════════════════════════════════
print("\n=== DATE PARSING ===\n")

start, end = _parse_date_range("today")
check("today start", True, start is not None)

start, end = _parse_date_range("yesterday")
check("yesterday", True, start is not None)

start, end = _parse_date_range("this week")
check("this week", True, start is not None)

start, end = _parse_date_range("this month")
check("this month", True, start is not None)

start, end = _parse_date_range("last month")
check("last month", True, start is not None)

start, end = _parse_date_range("last 7 days")
check("last 7 days", True, start is not None)

start, end = _parse_date_range("last 30 days")
check("last 30 days", True, start is not None)

start, end = _parse_date_range("3 days ago")
check("3 days ago", True, start is not None)

start, end = _parse_date_range("in january")
check("in january", True, start is not None and "-01-" in start)

start, end = _parse_date_range("in march")
check("in march", True, start is not None and "-03-" in start)

start, end = _parse_date_range("2026-03-15")
check("ISO date", "2026-03-15", start)

start, end = _parse_date_range("15/03/2026")
check("DD/MM/YYYY", "2026-03-15", start)

start, end = _parse_date_range("15 march 2026")
check("15 March 2026", "2026-03-15", start)

start, end = _parse_date_range("15th march")
check("15th March", True, start is not None and "-03-15" in start)

start, end = _parse_date_range("march 15")
check("March 15", True, start is not None and "-03-15" in start)

start, end = _parse_date_range("march 15th 2026")
check("March 15th 2026", "2026-03-15", start)

start, end = _parse_date_range("on feb 20")
check("on Feb 20", True, start is not None and "-02-20" in start)

start, end = _parse_date_range("show transactions on april 5th")
check("on April 5th", True, start is not None and "-04-05" in start)

# No date
start, end = _parse_date_range("show all transactions")
check("no date", None, start)

# ═══════════════════════════════════════════════════════════════════════
print("\n=== MERCHANT DETECTION ===\n")

check("amazon", "Amazon", _find_merchant("spent at amazon"))
check("Amazon caps", "Amazon", _find_merchant("Amazon orders"))
check("swiggy", "Swiggy", _find_merchant("swiggy delivery"))
check("google pay", "Google Pay", _find_merchant("google pay transfer"))
check("mcdonalds", "Mcdonald", _find_merchant("mcdonald order"))
check("netflix", "Netflix", _find_merchant("netflix subscription"))
check("no merchant", None, _find_merchant("show all transactions"))
check("shell fuel", "Shell Fuel", _find_merchant("shell fuel station"))
check("dmart", "Dmart", _find_merchant("dmart groceries"))
check("phonepe", "Phonepe", _find_merchant("phonepe transfer"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== CATEGORY DETECTION ===\n")

check("food", "Food", _find_category("food expenses"))
check("shopping", "Shopping", _find_category("shopping spree"))
check("travel", "Travel", _find_category("travel expenses"))
check("entertainment", "Entertainment", _find_category("entertainment"))
check("groceries", "Groceries", _find_category("groceries"))
check("transfer", "Transfer", _find_category("transfers"))
check("fuel", "Fuel", _find_category("fuel expenses"))
check("insurance", "Insurance", _find_category("insurance premium"))
check("no category", None, _find_category("show transactions"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== PAYMENT MODE DETECTION ===\n")

check("UPI", "UPI", _find_payment_mode("upi payments"))
check("credit card", "credit_card", _find_payment_mode("credit card"))
check("debit card", "debit_card", _find_payment_mode("debit card"))
check("net banking", "net_banking", _find_payment_mode("net banking"))
check("netbanking", "net_banking", _find_payment_mode("netbanking"))
check("wallet", "wallet", _find_payment_mode("wallet payments"))
check("no mode", None, _find_payment_mode("show all"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== SMS SENDER DETECTION ===\n")

check("hdfc", "HDFCBK", _find_sms_sender("from hdfc"))
check("HDFC caps", "HDFCBK", _find_sms_sender("HDFC bank"))
check("icici", "ICICIB", _find_sms_sender("icici alerts"))
check("sbi", "SBIBNK", _find_sms_sender("sbi messages"))
check("axis", "AXISBK", _find_sms_sender("axis bank"))
check("kotak", "KOTAKB", _find_sms_sender("kotak notifications"))
check("no sender", None, _find_sms_sender("show all sms"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== TXN TYPE DETECTION ===\n")

check("spent", "debit", _find_txn_type("how much spent"))
check("debit", "debit", _find_txn_type("debit transactions"))
check("expense", "debit", _find_txn_type("my expenses"))
check("paid", "debit", _find_txn_type("paid to uber"))
check("payment", "debit", _find_txn_type("payment history"))
check("received", "credit", _find_txn_type("received from"))
check("credit", "credit", _find_txn_type("credit transactions"))
check("income", "credit", _find_txn_type("income"))
check("earned", "credit", _find_txn_type("earned this month"))
check("no type", None, _find_txn_type("show all transactions"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== STATUS DETECTION ===\n")

check("failed", "failed", _find_status("failed transactions"))
check("pending", "pending", _find_status("pending ones"))
check("success", "success", _find_status("successful transactions"))
check("successful", "success", _find_status("successful payments"))
check("no status", None, _find_status("show all"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== ID RANGE DETECTION ===\n")

s, e = _find_id_range("transaction IDs from 25-45")
check("ids from 25-45", (25, 45), (s, e))

s, e = _find_id_range("id 25 to 45")
check("id 25 to 45", (25, 45), (s, e))

s, e = _find_id_range("ids 10-20")
check("ids 10-20", (10, 20), (s, e))

s, e = _find_id_range("between 5 and 15")
check("between 5 and 15", (5, 15), (s, e))

s, e = _find_id_range("transaction 42")
check("single id 42", (42, 42), (s, e))

s, e = _find_id_range("show all transactions")
check("no id range", (None, None), (s, e))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== LIMIT DETECTION ===\n")

check("all", "", _get_limit("show all transactions"))
check("default", " LIMIT 20", _get_limit("show transactions"))
check("show 50", " LIMIT 50", _get_limit("show 50 transactions"))
check("last 10", " LIMIT 10", _get_limit("last 10 transactions"))
check("recent 5", " LIMIT 5", _get_limit("recent 5 transactions"))

# ═══════════════════════════════════════════════════════════════════════
print("\n=== END-TO-END QUERIES (should return results) ===\n")

check_has_results("all transactions", "show all transactions")
check_has_results("summary", "give me a summary")
check_has_results("summary this month", "summary this month")
check_has_results("total spent", "how much did I spend")
check_has_results("total spent food", "how much spent on food")
check_has_results("total received", "how much did I receive")
check_has_results("category breakdown", "category breakdown")
check_has_results("top merchants", "top merchants")
check_has_results("failed txns", "show failed transactions")
check_has_results("recent txns", "recent transactions")
check_has_results("credit txns", "show credit transactions")
check_has_results("debit txns", "show debit transactions")

# ═══════════════════════════════════════════════════════════════════════
print(f"\n{'='*60}")
print(f"RESULTS: {PASS} passed, {FAIL} failed out of {PASS+FAIL} tests")
print(f"{'='*60}\n")

if FAIL > 0:
    sys.exit(1)
