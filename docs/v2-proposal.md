# Version 2 proposal

## Honest review of the MVP
It works, but a general chatbot can do most of it. To be worth opening, it must be easier and more trustworthy.

| Problem | Why it matters |
|---|---|
| Blank chat box | People don't know what to type |
| Places come from the model's memory | One wrong place and the user stops trusting the plan |
| Long answer | Hard to use on a phone while travelling |
| Nothing survives a refresh | The plan is lost |
| Long plans are sent back on each follow-up | Likely to hit the free per-minute limit (not yet measured) |
| App may be open to anyone | Strangers would use your free quota |
| No feedback or usage signal | We are guessing what to fix |

## Focus
- **User (proposed):** someone planning a 2-3 day weekend trip in India.
- **Job:** "Give me a plan I can trust and follow, without an evening of research."
- **Promise:** a weekend plan in one minute, adjusted to the weather, with every place one tap from a map.
- **Success:** you would follow the plan on a real trip with few changes.

## Releases
**2.0 Easy to start, easy to check**
1. Trip form: city, dates, interests, budget, pace.
2. Short plan: one card per day, three stops and one food pick.
3. "Open in Maps" link on every place (a plain search link, free).
4. One-tap changes: more relaxed, cheaper, rainy day, more food.

**2.1 Fewer wrong places**
5. Look places up in OpenStreetMap and mark those found. It confirms a place exists, not its quality or hours.

**2.2 Useful on the trip, and learning**
6. Download the plan.
7. Thumbs up or down with one reason (needs free storage).

**Not now:** login, saved trips, bookings, live prices, flights, many cities in one trip.

## Changed from the first backlog
Map links and short output move to the front: cheap, and they address trust. Saved trips moves to later.

## How we check each release
Plan three real weekends (Jaipur, Udaipur, Rishikesh). For each, count wrong places and edits needed.
