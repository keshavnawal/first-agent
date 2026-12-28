# Travel planner: my first AI agent

Fill in a short form; it checks the weather and builds a visual day-by-day plan with photos and map links.
Everything used is free.

## How it works
    you ask -> model asks for get_weather -> our code runs it -> model calls present_plan -> page draws cards

| File | What it does |
|---|---|
| `app.py` | Web chat page (Streamlit) |
| `agent.py` | The agent loop and instructions |
| `tools.py` | Weather lookup (Open-Meteo) |
| `plan.py` | Plan structure and map links |
| `media.py` | Photos from Wikipedia |
| `stays.py` | Places to stay from OpenStreetMap |
| `tests/` | Tests that need no key or network |

## Put it online (about 5 minutes)
1. Create a free key at https://console.groq.com
2. Sign in at https://share.streamlit.io with GitHub and choose **Create app**.
3. Repository `keshavnawal/first-agent`, branch `main`, main file `app.py`.
4. Under **Advanced settings -> Secrets**, add: `GROQ_API_KEY = "your-key"`
5. Deploy. Never put the key in this repository.

If the model name stops working, add `GROQ_MODEL = "..."` to the same secrets.

## Run on your computer (optional)
    pip install -r requirements.txt
    GROQ_API_KEY=your-key streamlit run app.py

## Docs
- [Product backlog (Excel)](docs/travel-planner-backlog.xlsx)
- [Version 2 proposal](docs/v2-proposal.md)
- [Product plan](docs/product-plan.md)
- [Options considered](docs/decisions.md)
