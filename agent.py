"""The agent loop: ask the model, run any tool it requests, repeat until it answers."""
import json
from datetime import date

from tools import FUNCTIONS, TOOL_SCHEMAS

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_STEPS = 4  # stops a confused model from looping and using up the free quota
HISTORY_LIMIT = 6  # recent messages sent back, to stay within free token limits

SYSTEM_PROMPT = """You are a friendly travel planner for short leisure trips. Today is {today}.
- You need a destination and roughly when or how many days. If either is missing, ask one short question.
- Before writing a plan, call get_weather for the destination.
- Write a day-by-day plan (morning, afternoon, evening) that fits the weather. Keep it concise.
- If the dates are beyond the forecast, say the weather is not yet known.
- You cannot book anything or check prices. Remind the user to verify places and opening hours.
- Only help with travel."""


def run_tool(name: str, arguments: str) -> dict:
    """Run one tool call, returning errors to the model instead of crashing."""
    function = FUNCTIONS.get(name)
    if function is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return function(**json.loads(arguments or "{}"))
    except (json.JSONDecodeError, TypeError):
        return {"error": "Invalid arguments for this tool."}


def run_agent(client, history: list, model: str = DEFAULT_MODEL) -> str:
    """history is a list of {"role": "user"/"assistant", "content": str}."""
    system = {"role": "system", "content": SYSTEM_PROMPT.format(today=date.today().isoformat())}
    messages = [system] + history[-HISTORY_LIMIT:]

    for _ in range(MAX_STEPS):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOL_SCHEMAS,
            max_completion_tokens=2500,
        )
        reply = response.choices[0].message

        if not reply.tool_calls:
            return reply.content or "I couldn't write an answer. Please try rephrasing."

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
            result = run_tool(call.function.name, call.function.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})

    return "That took too many steps. Please try a simpler request."
