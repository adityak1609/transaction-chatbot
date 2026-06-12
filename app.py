"""
Streamlit Chatbot UI — a sleek chat interface for querying
transaction and SMS data stored in SQLite.
"""

import streamlit as st
import pandas as pd
from chatbot import process_query
from db_setup import init_db, DB_PATH
import os

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="💳 Transaction Chatbot",
    page_icon="💳",
    layout="centered",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    /* Global */
    .stApp {
        font-family: 'Inter', sans-serif;
    }

    /* Header */
    .header-container {
        background: linear-gradient(135deg, #0f0c29, #302b63, #24243e);
        border-radius: 16px;
        padding: 2rem 2.5rem;
        margin-bottom: 1.5rem;
        text-align: center;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.25);
    }
    .header-container h1 {
        color: #ffffff;
        font-size: 2rem;
        font-weight: 700;
        margin: 0 0 0.25rem 0;
    }
    .header-container p {
        color: rgba(255, 255, 255, 0.65);
        font-size: 0.95rem;
        margin: 0;
    }

    /* Suggestion pills */
    .suggestions {
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        justify-content: center;
        margin: 1rem 0 1.5rem 0;
    }
    .pill {
        background: rgba(99, 102, 241, 0.12);
        border: 1px solid rgba(99, 102, 241, 0.25);
        border-radius: 20px;
        padding: 0.4rem 1rem;
        font-size: 0.82rem;
        color: #818cf8;
        cursor: default;
        transition: all 0.2s ease;
    }
    .pill:hover {
        background: rgba(99, 102, 241, 0.22);
        border-color: rgba(99, 102, 241, 0.5);
    }

    /* Chat messages */
    .stChatMessage {
        border-radius: 12px !important;
    }

    /* Metric cards */
    .metric-row {
        display: flex;
        gap: 1rem;
        margin: 0.5rem 0;
    }
    .metric-card {
        flex: 1;
        background: linear-gradient(135deg, rgba(99,102,241,0.08), rgba(168,85,247,0.08));
        border: 1px solid rgba(99,102,241,0.15);
        border-radius: 12px;
        padding: 1rem 1.25rem;
        text-align: center;
    }
    .metric-card .label {
        font-size: 0.75rem;
        color: rgba(255,255,255,0.5);
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 0.25rem;
    }
    .metric-card .value {
        font-size: 1.35rem;
        font-weight: 700;
        color: #a78bfa;
    }

    /* Dataframe styling */
    .stDataFrame {
        border-radius: 10px;
        overflow: hidden;
    }
</style>
""", unsafe_allow_html=True)

# ── Initialize DB if needed ──────────────────────────────────────────────────

if not os.path.exists(DB_PATH):
    init_db()

# ── Header ───────────────────────────────────────────────────────────────────

st.markdown("""
<div class="header-container">
    <h1>💳 Transaction Chatbot</h1>
    <p>Ask questions about your transactions and SMS alerts — powered by SQLite</p>
</div>
""", unsafe_allow_html=True)

# ── Suggestion pills ─────────────────────────────────────────────────────────

st.markdown("""
<div class="suggestions">
    <span class="pill">💰 How much did I spend this month?</span>
    <span class="pill">📊 Show me a category breakdown</span>
    <span class="pill">🏪 Top merchants</span>
    <span class="pill">❌ Show failed transactions</span>
    <span class="pill">📱 SMS alerts from HDFC</span>
    <span class="pill">📋 Summary of last 30 days</span>
</div>
""", unsafe_allow_html=True)

# ── Session state ────────────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="🧑‍💻" if msg["role"] == "user" else "🤖"):
        if msg.get("dataframe") is not None:
            st.markdown(msg["content"])
            st.dataframe(pd.DataFrame(msg["dataframe"]), use_container_width=True, hide_index=True)
        else:
            st.markdown(msg["content"])

# ── Chat input ───────────────────────────────────────────────────────────────

if prompt := st.chat_input("Ask about your transactions or SMS..."):
    # Show user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(prompt)

    # Process
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Querying your data..."):
            intent, result = process_query(prompt)

        if isinstance(result, str):
            st.markdown(result)
            st.session_state.messages.append({"role": "assistant", "content": result})
        elif isinstance(result, list):
            if len(result) == 0:
                msg = "🔍 No results found for your query. Try different filters or a broader time range."
                st.markdown(msg)
                st.session_state.messages.append({"role": "assistant", "content": msg})
            else:
                df = pd.DataFrame(result)
                # Format for display
                if "amount" in df.columns:
                    df["amount"] = df["amount"].apply(lambda x: f"₹{x:,.2f}")
                if "total" in df.columns:
                    df["total"] = df["total"].apply(lambda x: f"₹{x:,.2f}")

                count_msg = f"📋 Found **{len(result)}** result(s):"
                st.markdown(count_msg)
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": count_msg,
                    "dataframe": result,
                })

# ── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("### 🔧 Quick Actions")

    if st.button("🔄 Reset Database", use_container_width=True):
        init_db()
        st.success("Database reset with fresh dummy data!")
        st.rerun()

    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.markdown("### 📖 What can I ask?")
    st.markdown("""
    - **Spending:** _"How much did I spend on food?"_
    - **Income:** _"Total credits this month"_
    - **Transactions:** _"Show Netflix transactions"_
    - **SMS:** _"Show SMS from HDFCBK"_
    - **Categories:** _"Category breakdown last 30 days"_
    - **Merchants:** _"Top merchants this month"_
    - **Failures:** _"Show failed transactions"_
    - **Summary:** _"Give me a summary"_
    """)

    st.markdown("---")
    st.markdown(
        "<p style='text-align:center; color:rgba(255,255,255,0.3); font-size:0.75rem;'>"
        "Built with Streamlit + SQLite</p>",
        unsafe_allow_html=True,
    )
