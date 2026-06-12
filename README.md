# Transaction & SMS Chatbot Engine

A fully offline, natural-language chatbot that translates user queries into dynamic SQL to analyze banking transactions and SMS alerts. Built entirely from scratch without the use of LLMs, API keys, or heavy AI frameworks.

## 🚀 Features

- **Natural Language Processing:** Custom NLP pipeline using Python's `re` module for priority-based intent classification.
- **9 Unique Intents:** Supports a wide variety of queries including spending summaries, category breakdowns, top merchants, failed transactions, and direct SMS lookups.
- **Entity Extraction:** Dynamically extracts date ranges ("last 30 days"), merchants ("swiggy"), payment modes ("upi"), and amount filters ("less than 6000") from plain text.
- **Relational Data Pipeline:** Automatically seeds a SQLite database with 200+ realistic transaction records and foreign-keyed banking SMS templates.
- **Interactive UI:** Built with Streamlit, featuring real-time data tables and chat history session state.
- **Dockerized:** Fully containerized for easy, reproducible deployments.

## 🛠️ Technology Stack

- **Backend Logic:** Python 3, Regex (`re`)
- **Database:** SQLite3
- **Frontend UI:** Streamlit, Pandas
- **Deployment:** Docker

## 💬 Example Queries

You can ask the chatbot questions like:
- *"flipkart transactions less than 6000"*
- *"how much did I spend on food this month?"*
- *"show SMS alerts from HDFC"*
- *"which payment mode used most"*
- *"failed transactions of swiggy"*
- *"give me a summary of last 30 days"*

## 💻 How to Run (Local Setup)

1. **Clone the repository**
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Initialize the Database:**
   ```bash
   python db_setup.py
   ```
   *(This creates `chatbot.db` and seeds it with random dummy transactions).*
4. **Run the Streamlit app:**
   ```bash
   streamlit run app.py
   ```

## 🐳 How to Run (Docker)

If you have Docker installed, you can run the app without installing Python locally:

1. **Build the image:**
   ```bash
   docker build -t transaction-chatbot .
   ```
2. **Run the container:**
   ```bash
   docker run -p 8501:8501 transaction-chatbot
   ```
3. Open `http://localhost:8501` in your browser.
