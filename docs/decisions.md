# Plan and decisions

## What is an agent?
A program where a language model (LLM) decides which of your functions ("tools") to call,
reads the results, and repeats until it can answer.

    you ask -> model picks a tool -> your code runs it -> model reads result -> answer

## Constraint
Free only: no paid APIs, no paid hosting, no credit card. If a sign-up asks for a card, we stop and pick something else.

## 1. Topic (open)
| Option | Tools it needs | Difficulty | Note |
|---|---|---|---|
| **A. Expense tracker** (recommended) | add, list, total expenses | Easy | All tools are our own code, so results are easy to check |
| B. Study buddy | save notes, quiz me, record score | Easy | |
| C. Travel planner | weather lookup, save trip | Medium | Depends on an outside weather service |
| D. Blog writer | web search, save draft | Medium | Free search is less reliable; uses many tokens |

## 2. Model (open)
| Option | Cost | Note |
|---|---|---|
| **Groq free plan** (recommended) | Free | Supports tool calling on its open models; hostable |
| Gemini API free tier | Free | Free-tier data may be used by Google; don't enter sensitive data |
| Ollama (on your computer) | Free | Private, but needs a capable machine and can't easily be hosted free |

## 3. Framework (open)
| Option | Note |
|---|---|
| **Plain Python, our own loop** (recommended) | About 50 lines; you see every step |
| LangGraph or CrewAI | Free libraries; they hide the loop, better as a second project |

## 4. Memory (open)
| Level | What it remembers | When |
|---|---|---|
| Message list | This conversation | Step 1 |
| **JSON file** (recommended next) | Your data, between runs on your computer | Step 2 |
| Free hosted database | Your data, after deployment | Step 4, only if needed |
| Vector database | Search by meaning over lots of text | Not needed here |

## 5. Hosting (proposed)
Streamlit Community Cloud: free, deploys from GitHub.
- The app sleeps when idle.
- Files written by the app are not permanent there, so a JSON file can be wiped on restart.
- Keep the API key in Streamlit's secrets, never in this repo.
- Keep the app private, so strangers can't use up your free quota or see your data.

## Free limits (checked 2026-12-28, not confirmed officially)
Third-party sites disagree; confirm in your own account after signing up.
- Groq: reports range from 10 requests/minute and 100/day to 30/minute and 1,000/day, per model; 8,000 tokens/minute.
- Gemini: reports range from 20 to 1,500 requests/day.
- One question to an agent usually costs 2 or more requests.

## Roadmap
1. Chat with the model in the terminal
2. Add tools and the agent loop
3. Add file memory
4. Add a web page and deploy
