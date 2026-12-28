"""The agent loop: ask the model, run any tool it requests, repeat until it answers."""
import json
import re
from datetime import date, timedelta

from plan import MAX_DAYS, PLAN_TOOL, clean_plan
from tools import FUNCTIONS, TOOL_SCHEMAS

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_STEPS = 4  # stops a confused model from looping and using up the free quota
HISTORY_LIMIT = 6  # recent messages sent back, to stay within free token limits

SYSTEM_PROMPT = """You are a friendly travel planner for short leisure trips. Today is {today}.
Upcoming dates: {calendar}.
- You need a destination and roughly when or how many days. If either is missing, ask one short question.
- Call get_weather for the destination first, then call present_plan with the full plan.
- When the user asks for a change, call present_plan again with the whole updated plan.
- Plan at most {max_days} days. For more than 5 days, keep notes very short and leave "alt" empty. Fit the plan to the weather and keep each note short.
- "This weekend" means the coming Saturday and Sunday; for 3 days, start on Friday.
- Use well-known, real places. Put only the place name in "place". Never state opening hours or prices.
- You cannot book anything. Only help with travel."""


def calendar(today: date) -> str:
    return ", ".join(f"{today + timedelta(days=n):%a %d %b %Y}" for n in range(1, 17))


def run_tool(name: str, arguments: str) -> dict:
    """Run one tool call, returning errors to the model instead of crashing."""
    function = FUNCTIONS.get(name)
    if function is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return function(**json.loads(arguments or "{}"))
    except (json.JSONDecodeError, TypeError):
        return {"error": "Invalid arguments for this tool."}


def model_options(model: str) -> dict:
    """Short reasoning keeps each request inside the free per-minute token limit."""
    return {"reasoning_effort": "low"} if model.startswith("openai/gpt-oss") else {}


def output_budget(history: list) -> int:
    """Long trips need more room. Short ones ask for less, to stay inside the free limit."""
    text = " ".join(m["content"] for m in history[-HISTORY_LIMIT:])
    days = [int(n) for n in re.findall(r"(\d+)[\s-]*days?\b", text, re.IGNORECASE)]
    days += [len(re.findall(r"^\d{4}-\d{2}-\d{2}:", text, re.MULTILINE))]
    return 5000 if max(days) > 5 else 2500


def plain_plan(client, history: list, model: str = DEFAULT_MODEL) -> str:
    """Backup when the card version fails: ask for a simple text plan, with no tools."""
    messages = [{"role": "system", "content": "You are a travel planner. Reply with a short day-by-day plan "
                 "with morning, afternoon, evening and one food to try. No tables, no prices or opening hours."}]
    messages += [{"role": m["role"], "content": m["content"]} for m in history[-HISTORY_LIMIT:]]
    response = client.chat.completions.create(
        model=model, messages=messages, max_completion_tokens=output_budget(history), **model_options(model))
    return response.choices[0].message.content or "I couldn't write an answer. Please try again."


def run_agent(client, history: list, model: str = DEFAULT_MODEL, city: str = "") -> dict:
    """Return {"text": str, "plan": dict or None, "weather": list of tool results}."""
    today = date.today()
    system = {"role": "system", "content": SYSTEM_PROMPT.format(today=f"{today:%a %d %b %Y}", calendar=calendar(today), max_days=MAX_DAYS)}
    messages = [system] + [{"role": m["role"], "content": m["content"]} for m in history[-HISTORY_LIMIT:]]
    weather = []
    tools = TOOL_SCHEMAS + [PLAN_TOOL]
    if city:
        weather.append(FUNCTIONS["get_weather"](city=city))
        system["content"] += f"\nWeather for {city} is already here, so call present_plan now: {json.dumps(weather[0])}"
        tools = [PLAN_TOOL]

    def reply_with(text="", plan=None):
        return {"text": text, "plan": plan, "weather": weather}

    for _ in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            max_completion_tokens=output_budget(history),
            **model_options(model),
        )
        reply = response.choices[0].message

        if not reply.tool_calls:
            return reply_with(reply.content or "I couldn't write an answer. Please try rephrasing.")

        messages.append(
            {
                "role": "assistant",
                "content": reply.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {"name": call.function.name, "arguments": call.function.arguments},
                    }
                    for call in reply.tool_calls
                ],
            }
        )
        for call in reply.tool_calls:
            if call.function.name == PLAN_TOOL["function"]["name"]:
                try:
                    plan = clean_plan(json.loads(call.function.arguments))
                except json.JSONDecodeError:
                    plan = None
                if plan:
                    return reply_with(plan["summary"], plan)
                result = {"error": "The plan was incomplete. Send every field again."}
            else:
                result = run_tool(call.function.name, call.function.arguments)
                weather.append(result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})

    return reply_with("That took too many steps. Please try a simpler request.")
