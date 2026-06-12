"""
Streamlit Chatbot UI — a premium chat interface for querying
transaction and SMS data stored in SQLite, powered by Gemini LLM.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
from chatbot import process_query, get_db_stats
from db_setup import init_db, DB_PATH
import os
import io

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="💳 Transaction Chatbot",
    page_icon="💳",
    layout="centered",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

    /* ── Global ─────────────────────────────────────────────────── */
    .stApp {
        font-family: 'Inter', sans-serif;
    }

    /* ── Animated Header ────────────────────────────────────────── */
    .header-container {
        position: relative;
        overflow: hidden;
        background: linear-gradient(135deg, #0f0c29 0%, #302b63 50%, #24243e 100%);
        border-radius: 20px;
        padding: 2.5rem 2.5rem 2rem;
        margin-bottom: 1.5rem;
        text-align: center;
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
        border: 1px solid rgba(255, 255, 255, 0.06);
    }
    .header-container::before {
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: radial-gradient(circle at 30% 40%, rgba(99, 102, 241, 0.15) 0%, transparent 50%),
                    radial-gradient(circle at 70% 60%, rgba(168, 85, 247, 0.12) 0%, transparent 50%),
                    radial-gradient(circle at 50% 20%, rgba(236, 72, 153, 0.08) 0%, transparent 50%);
        animation: headerOrbs 8s ease-in-out infinite alternate;
        pointer-events: none;
    }
    @keyframes headerOrbs {
        0%   { transform: translate(0, 0) rotate(0deg); }
        50%  { transform: translate(-2%, 2%) rotate(3deg); }
        100% { transform: translate(2%, -1%) rotate(-2deg); }
    }
    .header-container h1 {
        position: relative;
        color: #ffffff;
        font-size: 2.2rem;
        font-weight: 800;
        margin: 0 0 0.3rem 0;
        letter-spacing: -0.02em;
        background: linear-gradient(135deg, #ffffff 0%, #c4b5fd 50%, #a78bfa 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .header-container p {
        position: relative;
        color: rgba(255, 255, 255, 0.55);
        font-size: 0.92rem;
        font-weight: 400;
        margin: 0;
        letter-spacing: 0.01em;
    }
    .header-badge {
        position: relative;
        display: inline-block;
        margin-top: 0.75rem;
        padding: 0.3rem 0.9rem;
        background: rgba(99, 102, 241, 0.15);
        border: 1px solid rgba(99, 102, 241, 0.25);
        border-radius: 20px;
        font-size: 0.72rem;
        font-weight: 600;
        color: #818cf8;
        letter-spacing: 0.06em;
        text-transform: uppercase;
    }

    /* ── Suggestion pill buttons ────────────────────────────────── */
    div[data-testid="stHorizontalBlock"] > div > div > .stButton > button {
        /* only target the pill row */
    }
    .pill-btn button {
        background: rgba(99, 102, 241, 0.08) !important;
        border: 1px solid rgba(99, 102, 241, 0.2) !important;
        border-radius: 24px !important;
        padding: 0.4rem 1.1rem !important;
        font-size: 0.78rem !important;
        font-weight: 500 !important;
        color: #a5b4fc !important;
        transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1) !important;
        white-space: nowrap !important;
    }
    .pill-btn button:hover {
        background: rgba(99, 102, 241, 0.2) !important;
        border-color: rgba(99, 102, 241, 0.45) !important;
        color: #c7d2fe !important;
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.2) !important;
    }

    /* ── Chat messages ──────────────────────────────────────────── */
    .stChatMessage {
        border-radius: 14px !important;
        animation: fadeSlideIn 0.35s ease-out;
    }
    @keyframes fadeSlideIn {
        from { opacity: 0; transform: translateY(8px); }
        to   { opacity: 1; transform: translateY(0); }
    }

    /* ── Metric cards (sidebar) ─────────────────────────────────── */
    .stat-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0.6rem;
        margin: 0.75rem 0;
    }
    .stat-card {
        background: linear-gradient(135deg, rgba(99,102,241,0.1), rgba(168,85,247,0.06));
        border: 1px solid rgba(99,102,241,0.15);
        border-radius: 14px;
        padding: 0.85rem 0.75rem;
        text-align: center;
        transition: all 0.25s ease;
    }
    .stat-card:hover {
        border-color: rgba(99,102,241,0.35);
        box-shadow: 0 4px 20px rgba(99,102,241,0.12);
        transform: translateY(-1px);
    }
    .stat-card .stat-label {
        font-size: 0.62rem;
        color: rgba(255,255,255,0.45);
        text-transform: uppercase;
        letter-spacing: 0.08em;
        font-weight: 600;
        margin-bottom: 0.2rem;
    }
    .stat-card .stat-value {
        font-size: 1.1rem;
        font-weight: 700;
        background: linear-gradient(135deg, #a78bfa, #818cf8);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .stat-card.green .stat-value {
        background: linear-gradient(135deg, #34d399, #6ee7b7);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .stat-card.rose .stat-value {
        background: linear-gradient(135deg, #fb7185, #f472b6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }
    .stat-card.amber .stat-value {
        background: linear-gradient(135deg, #fbbf24, #f59e0b);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        background-clip: text;
    }

    /* ── Result badge ───────────────────────────────────────────── */
    .result-badge {
        display: inline-block;
        padding: 0.25rem 0.7rem;
        background: rgba(52, 211, 153, 0.12);
        border: 1px solid rgba(52, 211, 153, 0.25);
        border-radius: 10px;
        font-size: 0.72rem;
        font-weight: 600;
        color: #6ee7b7;
        margin-bottom: 0.5rem;
    }

    /* ── Dataframe styling ──────────────────────────────────────── */
    .stDataFrame {
        border-radius: 12px;
        overflow: hidden;
    }

    /* ── Sidebar polish ────────────────────────────────────────── */
    section[data-testid="stSidebar"] .stMarkdown h3 {
        font-size: 0.85rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: rgba(255,255,255,0.7);
        margin-bottom: 0.5rem;
    }
    section[data-testid="stSidebar"] .stButton > button {
        border-radius: 10px !important;
        font-weight: 500 !important;
        transition: all 0.2s ease !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 12px rgba(0,0,0,0.2) !important;
    }

    /* ── Scrollbar ──────────────────────────────────────────────── */
    ::-webkit-scrollbar {
        width: 6px;
    }
    ::-webkit-scrollbar-track {
        background: transparent;
    }
    ::-webkit-scrollbar-thumb {
        background: rgba(99,102,241,0.3);
        border-radius: 3px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: rgba(99,102,241,0.5);
    }

    /* ── Chart container ────────────────────────────────────────── */
    .chart-container {
        border-radius: 14px;
        overflow: hidden;
        border: 1px solid rgba(99,102,241,0.12);
        margin: 0.5rem 0;
    }

    /* ── Footer ─────────────────────────────────────────────────── */
    .sidebar-footer {
        text-align: center;
        color: rgba(255,255,255,0.25);
        font-size: 0.7rem;
        font-weight: 400;
        padding-top: 0.5rem;
        border-top: 1px solid rgba(255,255,255,0.06);
    }

    /* ── Help items ─────────────────────────────────────────────── */
    .help-item {
        display: flex;
        align-items: flex-start;
        gap: 0.5rem;
        padding: 0.4rem 0;
        font-size: 0.8rem;
        color: rgba(255,255,255,0.6);
        line-height: 1.4;
    }
    .help-item .help-icon {
        flex-shrink: 0;
        font-size: 0.85rem;
    }
    .help-item strong {
        color: rgba(255,255,255,0.8);
        font-weight: 600;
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
    <p>Ask anything about your transactions and SMS alerts — powered by Gemini AI</p>
    <span class="header-badge">✦ LLM-Powered SQL</span>
</div>
""", unsafe_allow_html=True)

# ── Suggestion pills (interactive) ──────────────────────────────────────────

SUGGESTIONS = [
    "💰 How much did I spend this month?",
    "📊 Category breakdown",
    "🏪 Top merchants",
    "❌ Show failed transactions",
    "📱 SMS alerts from HDFC",
    "📋 Summary of last 30 days",
]

# Create columns for the pills
pill_cols = st.columns(len(SUGGESTIONS))
for i, (col, suggestion) in enumerate(zip(pill_cols, SUGGESTIONS)):
    with col:
        st.markdown('<div class="pill-btn">', unsafe_allow_html=True)
        if st.button(suggestion, key=f"pill_{i}", use_container_width=True):
            st.session_state["pill_query"] = suggestion
            st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)

# ── Session state ────────────────────────────────────────────────────────────

if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="🧑‍💻" if msg["role"] == "user" else "🤖"):
        if msg.get("chart_data") is not None:
            st.markdown(msg["content"])
            df = pd.DataFrame(msg["chart_data"])
            if len(df.columns) >= 2:
                fig = px.bar(
                    df, x=df.columns[0], y=df.columns[1],
                    color_discrete_sequence=["#818cf8"],
                    template="plotly_dark",
                )
                fig.update_layout(
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    font=dict(family="Inter", color="rgba(255,255,255,0.7)"),
                    margin=dict(l=20, r=20, t=30, b=20),
                    xaxis=dict(showgrid=False),
                    yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.05)"),
                )
                st.plotly_chart(fig, use_container_width=True)
        elif msg.get("dataframe") is not None:
            st.markdown(msg["content"])
            st.dataframe(pd.DataFrame(msg["dataframe"]), use_container_width=True, hide_index=True)
        else:
            st.markdown(msg["content"])

# ── Handle pill click or chat input ──────────────────────────────────────────

pill_query = st.session_state.pop("pill_query", None)
prompt = pill_query or st.chat_input("Ask about your transactions or SMS...")

if prompt:
    # Show user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(prompt)

    # Process
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("✨ Analyzing your data..."):
            # Get up to 5 previous messages for context (excluding the prompt we just appended)
            history = st.session_state.messages[-6:-1] if len(st.session_state.messages) > 1 else []
            intent, result = process_query(prompt, history)

        if intent == "error":
            st.markdown(result)
            st.session_state.messages.append({"role": "assistant", "content": result})

        elif intent == "chart":
            if isinstance(result, list) and len(result) > 0:
                df = pd.DataFrame(result)
                st.markdown(f'<span class="result-badge">📊 {len(result)} data point(s)</span>', unsafe_allow_html=True)
                count_msg = f"📊 Here's the breakdown:"

                if len(df.columns) >= 2:
                    fig = px.bar(
                        df, x=df.columns[0], y=df.columns[1],
                        color_discrete_sequence=["#818cf8"],
                        template="plotly_dark",
                    )
                    fig.update_layout(
                        plot_bgcolor="rgba(0,0,0,0)",
                        paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(family="Inter", color="rgba(255,255,255,0.7)"),
                        margin=dict(l=20, r=20, t=30, b=20),
                        xaxis=dict(showgrid=False),
                        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.05)"),
                    )
                    st.plotly_chart(fig, use_container_width=True)

                # Also show the data table below the chart
                display_df = df.copy()
                for col in display_df.columns:
                    if display_df[col].dtype in ['float64', 'int64']:
                        if any(kw in col.lower() for kw in ['amount', 'total', 'sum', 'spend', 'income']):
                            display_df[col] = display_df[col].apply(lambda x: f"₹{x:,.2f}")
                st.dataframe(display_df, use_container_width=True, hide_index=True)

                # CSV export
                csv_buf = io.StringIO()
                df.to_csv(csv_buf, index=False)
                st.download_button(
                    "⬇️ Export CSV", csv_buf.getvalue(),
                    file_name="chart_data.csv", mime="text/csv",
                    use_container_width=True,
                )

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": count_msg,
                    "chart_data": result,
                })
            else:
                msg = "🔍 No data found for that visualization. Try a different query."
                st.markdown(msg)
                st.session_state.messages.append({"role": "assistant", "content": msg})

        elif intent == "list_transactions":
            if isinstance(result, list) and len(result) > 0:
                df = pd.DataFrame(result)
                st.markdown(f'<span class="result-badge">📋 {len(result)} result(s)</span>', unsafe_allow_html=True)
                count_msg = f"📋 Found **{len(result)}** result(s):"
                st.markdown(count_msg)

                # Format currency columns
                display_df = df.copy()
                if "amount" in display_df.columns:
                    display_df["amount"] = display_df["amount"].apply(lambda x: f"₹{x:,.2f}")
                if "total" in display_df.columns:
                    display_df["total"] = display_df["total"].apply(lambda x: f"₹{x:,.2f}")

                st.dataframe(display_df, use_container_width=True, hide_index=True)

                # CSV export
                csv_buf = io.StringIO()
                df.to_csv(csv_buf, index=False)
                st.download_button(
                    "⬇️ Export CSV", csv_buf.getvalue(),
                    file_name="transactions.csv", mime="text/csv",
                    use_container_width=True,
                )

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": count_msg,
                    "dataframe": result,
                })
            else:
                msg = "🔍 No results found for your query. Try different filters or a broader time range."
                st.markdown(msg)
                st.session_state.messages.append({"role": "assistant", "content": msg})

        elif intent == "summary":
            st.markdown(result)
            st.session_state.messages.append({"role": "assistant", "content": result})

# ── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    # Dashboard stats
    st.markdown("### 📊 Dashboard")
    stats = get_db_stats()

    st.markdown(f"""
    <div class="stat-grid">
        <div class="stat-card">
            <div class="stat-label">Transactions</div>
            <div class="stat-value">{stats['total_transactions']}</div>
        </div>
        <div class="stat-card green">
            <div class="stat-label">Success Rate</div>
            <div class="stat-value">{stats['success_rate']}%</div>
        </div>
        <div class="stat-card rose">
            <div class="stat-label">Total Spent</div>
            <div class="stat-value">₹{stats['total_spend']:,.0f}</div>
        </div>
        <div class="stat-card amber">
            <div class="stat-label">Total Income</div>
            <div class="stat-value">₹{stats['total_income']:,.0f}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")

    # Quick actions
    st.markdown("### ⚡ Quick Actions")

    if st.button("🔄 Reset Database", use_container_width=True):
        init_db()
        st.toast("✅ Database reset with fresh data!", icon="🔄")
        st.rerun()

    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.toast("🧹 Chat history cleared!", icon="🗑️")
        st.rerun()

    st.markdown("---")

    # Help section
    st.markdown("### 💡 What Can I Ask?")
    st.markdown("""
    <div class="help-item">
        <span class="help-icon">💰</span>
        <span><strong>Spending</strong> — "How much did I spend on food?"</span>
    </div>
    <div class="help-item">
        <span class="help-icon">📊</span>
        <span><strong>Breakdowns</strong> — "Category breakdown last 30 days"</span>
    </div>
    <div class="help-item">
        <span class="help-icon">🏪</span>
        <span><strong>Merchants</strong> — "Top merchants this month"</span>
    </div>
    <div class="help-item">
        <span class="help-icon">❌</span>
        <span><strong>Failures</strong> — "Show failed transactions"</span>
    </div>
    <div class="help-item">
        <span class="help-icon">📱</span>
        <span><strong>SMS</strong> — "Show SMS from HDFCBK"</span>
    </div>
    <div class="help-item">
        <span class="help-icon">📋</span>
        <span><strong>Summaries</strong> — "Give me a summary"</span>
    </div>
    <div class="help-item">
        <span class="help-icon">📈</span>
        <span><strong>Trends</strong> — "Monthly spending trend"</span>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown(
        '<div class="sidebar-footer">Built with Streamlit · Gemini AI · SQLite</div>',
        unsafe_allow_html=True,
    )
