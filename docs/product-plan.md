# Travel planner: product plan

**User:** someone planning a short leisure trip who wants a usable plan in minutes.
**Promise:** "Tell me where and when, and I'll give you a day-by-day plan that fits the weather."

## MVP: working and live
- One chat page: destination, dates, interests in plain words.
- One tool: weather lookup (Open-Meteo).
- Reply: a day-by-day plan, adjusted to the forecast.
- Remembers the current chat only.
- Friendly message when the free model limit is hit.

Out: login, saved trips, bookings, prices, maps.

**Done when:** you open the link on your phone and get a sensible 3-day plan, and a follow-up such as "make day 2 relaxed" works.

## Phase 1: make it worth coming back to
| Priority | Feature | Why | Effort |
|---|---|---|---|
| 1 | Short trip form (destination, dates, budget level, interests) | Easier start than a blank box | Small |
| 2 | Real places from a free map data source | Fewer invented places | Medium |
| 3 | Download the plan as a file | Usable during the trip | Small |
| 4 | Thumbs up/down on a plan | Tells us what to fix | Small (lasting storage needed) |
| 5 | Saved trips | Return visits | Medium (free database) |

## Later (only if people use it)
Maps, sharing, currency conversion, login.

## Known risks
- The model can invent places or opening hours; the app should tell users to check.
- Weather forecasts only reach about two weeks ahead; say so for later trips.
- Everyone shares one free model quota.
- Open-Meteo's free service is for non-commercial use.

## Decisions
- Model: Groq free plan. (Groq, not xAI's Grok.)
- Code: plain Python, our own agent loop.
- Hosting: Streamlit Community Cloud. It runs a Python app straight from GitHub, so no separate front end is needed (Vercel would need one built).
