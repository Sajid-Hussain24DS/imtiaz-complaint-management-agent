# Imtiaz CRM Complaint Management Agent

Streamlit + LangGraph complaint assistant for checking processed complaints and
registering new complaints in the pending queue.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

By default the agent uses Ollama:

```bash
OLLAMA_MODEL=llama3.2:3b
LLM_PROVIDER=ollama
```

To use Google Gemini instead:

```bash
LLM_PROVIDER=google
GOOGLE_MODEL=gemini-1.5-flash
GOOGLE_API_KEY=your_key_here
```

## Database

The app reads and writes `database/imtiaz_crm.db`.

- `user_complaint_processed`: existing processed complaint records
- `user_complaint_pending`: new complaint staging queue

## Supported Queries

- `Check complaint PK-88421`
- `Why was PK-77109 rejected?`
- `Was my refund approved for PK-11023?`
- `My order PK-99999 arrived damaged`
- `Please register complaint for PK-99999`
