"""
Database setup script — creates SQLite DB with transactions and sms_messages tables,
and populates them with realistic dummy data.
"""

import sqlite3
import random
from datetime import datetime, timedelta

DB_PATH = "chatbot.db"

MERCHANTS = [
    "Amazon", "Flipkart", "Swiggy", "Zomato", "Uber", "Ola",
    "Netflix", "Spotify", "BigBasket", "DMart", "Reliance Fresh",
    "IRCTC", "MakeMyTrip", "PhonePe", "Google Pay", "Paytm",
    "Starbucks", "McDonald's", "Shell Fuel", "HDFC Insurance",
]

CATEGORIES = {
    "Amazon": "Shopping", "Flipkart": "Shopping",
    "Swiggy": "Food", "Zomato": "Food", "Starbucks": "Food", "McDonald's": "Food",
    "Uber": "Travel", "Ola": "Travel", "IRCTC": "Travel", "MakeMyTrip": "Travel",
    "Netflix": "Entertainment", "Spotify": "Entertainment",
    "BigBasket": "Groceries", "DMart": "Groceries", "Reliance Fresh": "Groceries",
    "PhonePe": "Transfer", "Google Pay": "Transfer", "Paytm": "Transfer",
    "Shell Fuel": "Fuel", "HDFC Insurance": "Insurance",
}

TXN_TYPES = ["debit", "credit"]
PAYMENT_MODES = ["UPI", "credit_card", "debit_card", "net_banking", "wallet"]
STATUSES = ["success", "failed", "pending"]

SMS_TEMPLATES_DEBIT = [
    "INR {amount} debited from A/c **{acc} on {date}. {merchant}. Avl Bal: INR {bal}. -HDFC Bank",
    "Rs.{amount} spent on {mode} at {merchant} on {date}. Card ending {card}. Bal: Rs.{bal}",
    "Alert: Rs.{amount} has been debited from your account for {merchant} on {date}. Ref#{ref}",
]

SMS_TEMPLATES_CREDIT = [
    "INR {amount} credited to A/c **{acc} on {date}. Ref: {merchant}. Avl Bal: INR {bal}. -HDFC Bank",
    "Rs.{amount} received from {merchant} on {date} via {mode}. Bal: Rs.{bal}",
]

SMS_SENDERS = ["HDFCBK", "ICICIB", "SBIBNK", "AXISBK", "KOTAKB"]


def random_date(start_days_ago=180):
    """Return a random datetime within the last N days."""
    start = datetime.now() - timedelta(days=start_days_ago)
    offset = random.randint(0, start_days_ago * 24 * 3600)
    return start + timedelta(seconds=offset)


def create_tables(conn: sqlite3.Connection):
    """Create the transactions and sms_messages tables."""
    conn.executescript("""
        DROP TABLE IF EXISTS transactions;
        DROP TABLE IF EXISTS sms_messages;

        CREATE TABLE transactions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT    NOT NULL,   -- ISO-8601
            amount          REAL    NOT NULL,
            merchant        TEXT    NOT NULL,
            category        TEXT    NOT NULL,
            txn_type        TEXT    NOT NULL,   -- debit / credit
            payment_mode    TEXT    NOT NULL,
            status          TEXT    NOT NULL,   -- success / failed / pending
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
    """)


def generate_reference():
    return "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=12))


def seed_data(conn: sqlite3.Connection, n_transactions=200):
    """Insert dummy transactions and matching SMS messages."""
    cursor = conn.cursor()
    balance = round(random.uniform(50000, 200000), 2)

    for _ in range(n_transactions):
        merchant = random.choice(MERCHANTS)
        category = CATEGORIES[merchant]
        txn_type = random.choices(TXN_TYPES, weights=[0.75, 0.25])[0]
        amount = round(random.uniform(50, 15000), 2)
        mode = random.choice(PAYMENT_MODES)
        status = random.choices(STATUSES, weights=[0.85, 0.10, 0.05])[0]
        ref = generate_reference()
        dt = random_date()
        date_str = dt.strftime("%Y-%m-%d %H:%M:%S")

        if txn_type == "debit" and status == "success":
            balance = max(balance - amount, 1000)
        elif txn_type == "credit" and status == "success":
            balance += amount

        cursor.execute(
            """INSERT INTO transactions
               (date, amount, merchant, category, txn_type, payment_mode, status, reference_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (date_str, amount, merchant, category, txn_type, mode, status, ref),
        )
        txn_id = cursor.lastrowid

        # Generate an SMS for ~80 % of successful transactions
        if status == "success" and random.random() < 0.80:
            templates = SMS_TEMPLATES_DEBIT if txn_type == "debit" else SMS_TEMPLATES_CREDIT
            body = random.choice(templates).format(
                amount=f"{amount:,.2f}",
                acc=str(random.randint(1000, 9999)),
                date=dt.strftime("%d-%b-%y"),
                merchant=merchant,
                bal=f"{balance:,.2f}",
                mode=mode.replace("_", " ").title(),
                card=str(random.randint(1000, 9999)),
                ref=ref,
            )
            sms_dt = dt + timedelta(seconds=random.randint(1, 30))
            cursor.execute(
                """INSERT INTO sms_messages (received_at, sender, body, transaction_id)
                   VALUES (?, ?, ?, ?)""",
                (sms_dt.strftime("%Y-%m-%d %H:%M:%S"), random.choice(SMS_SENDERS), body, txn_id),
            )

    conn.commit()


def init_db():
    """Initialize the database (idempotent)."""
    conn = sqlite3.connect(DB_PATH)
    create_tables(conn)
    seed_data(conn)
    conn.close()
    print(f"[OK] Database '{DB_PATH}' created with dummy data.")


if __name__ == "__main__":
    init_db()
