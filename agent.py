# agent.py
import json
import re
from openai import OpenAI
from tools import TOOLS, execute_tool

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)

# ─────────────────────────────────────────────────────────────────────────────
# CHANGE THIS to whatever model you have pulled in Ollama.
# Best choices (in order of tool-calling reliability):
#   "qwen2.5-coder:7b"   ← best for coding + tools (pull this!)
#   "qwen2.5:7b"         ← good general tool caller
#   "llama3.1:8b"        ← okay, sometimes prints JSON as text
#   "mistral"            ← bad at tool calling, avoid
# ─────────────────────────────────────────────────────────────────────────────
MODEL = "qwen2.5-coder:7b"


SYSTEM_PROMPT = """You are an expert Python coding agent. You have tools available. USE THEM.

Workflow:
1. Call write_and_run_code to write and test Python code
2. Read the output. If it fails, fix and call write_and_run_code again
3. Only call final_answer once the code runs correctly

Rules:
- NEVER write JSON manually. NEVER explain what you will do. Just call the tool.
- ALWAYS test code before calling final_answer
- You have up to 10 attempts to fix errors
"""


# ─── Robust fallback: extract tool call when model prints JSON as text ────────
def extract_tool_call_from_text(text: str) -> dict | None:
    """
    Handles small models that output tool call JSON as plain text instead of
    using the proper API tool_calls field.

    Supports both formats:
      {"name": "write_and_run_code", "arguments": {...}}
      {"name": "write_and_run_code", "parameters": {...}}
    """
    if not text:
        return None

    # Strategy 1: find ```json ... ``` blocks (markdown code fence)
    match = re.search(r'```json\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        parsed = _try_parse_tool(match.group(1))
        if parsed:
            return parsed

    # Strategy 2: find raw ``` ... ``` blocks
    match = re.search(r'```\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        parsed = _try_parse_tool(match.group(1))
        if parsed:
            return parsed

    # Strategy 3: Brace-depth matching to find complete JSON object
    # This handles multi-line JSON even when truncated with "..."
    depth = 0
    start = -1
    candidates = []
    
    for i, ch in enumerate(text):
        if ch == '{':
            if depth == 0:
                start = i
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0 and start != -1:
                candidates.append(text[start:i+1])
                start = -1

    # Try longest candidates first (most likely to be complete)
    for candidate in sorted(candidates, key=len, reverse=True):
        parsed = _try_parse_tool(candidate)
        if parsed:
            return parsed

    return None


def _try_parse_tool(text: str) -> dict | None:
    """Try to parse a string as a tool call JSON. Returns None if it fails."""
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or "name" not in data:
            return None
        # Support both "arguments" and "parameters" key names
        args = data.get("arguments") or data.get("parameters") or {}
        if not isinstance(args, dict):
            return None
        return {"name": data["name"], "args": args}
    except (json.JSONDecodeError, TypeError):
        return None


# ─── Main agent loop ──────────────────────────────────────────────────────────
def run_agent(task: str, max_iterations: int = 10) -> dict | None:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user",   "content": task}
    ]

    print(f"\n🤖 Task: {task}")
    print("=" * 60)

    final_result = None
    consecutive_chat = 0  # track how many times model just chatted with no tool

    for i in range(1, max_iterations + 1):
        print(f"\n🔄 Iteration {i}/{max_iterations}")

        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto"
            )
        except Exception as e:
            print(f"   ❌ API error: {e}")
            print(f"   Make sure Ollama is running: ollama serve")
            print(f"   And the model is pulled: ollama pull {MODEL}")
            break

        msg = response.choices[0].message
        stop = response.choices[0].finish_reason
        print(f"   Stop reason: {stop}")

        # ── Case 1: Model used tools correctly (ideal path) ───────
        if msg.tool_calls:
            consecutive_chat = 0
            messages.append(msg)  # add assistant message with tool_calls

            for tool_call in msg.tool_calls:
                name = tool_call.function.name
                try:
                    args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    args = {}

                print(f"\n   🔧 Tool called: {name}")
                if "explanation" in args:
                    print(f"   💭 Why: {args['explanation']}")
                if "code" in args:
                    print(f"   💻 Code:\n{'-'*40}\n{args['code']}\n{'-'*40}")

                # Run the tool
                result = execute_tool(name, args)
                print(f"   👀 Result: {result[:400]}")

                if name == "final_answer":
                    final_result = args

                # Feed result back — this is the OBSERVE step
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })

        # ── Case 2: Model printed JSON as text (common with small models) ──
        elif msg.content:
            content = msg.content.strip()
            print(f"   ⚠️  No tool call — model replied as text")
            print(f"   Raw ({len(content)} chars): {content[:300]}")

            fallback = extract_tool_call_from_text(content)

            if fallback:
                # Successfully recovered a tool call from text
                consecutive_chat = 0
                name = fallback["name"]
                args = fallback["args"]
                print(f"   🛟 Recovered tool call: {name}")

                if "code" in args:
                    print(f"   💻 Code:\n{'-'*40}\n{args['code']}\n{'-'*40}")

                result = execute_tool(name, args)
                print(f"   👀 Result: {result[:400]}")

                if name == "final_answer":
                    final_result = args

                # Add the exchange to history so model has context
                # NOTE: we use "user" role for the result because "tool" role
                # requires a matching tool_call_id which we don't have here
                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": (
                        f"Tool '{name}' executed. Result:\n{result}\n\n"
                        f"{'Task complete — now call final_answer.' if result.startswith('Success') else 'Fix the error and try write_and_run_code again.'}"
                    )
                })

            else:
                # Model is just chatting — nudge it back to tool use
                consecutive_chat += 1
                print(f"   💬 Model is chatting (attempt {consecutive_chat})")

                messages.append({"role": "assistant", "content": content})

                if consecutive_chat >= 3:
                    # Strong nudge after 3 failures
                    messages.append({
                        "role": "user",
                        "content": (
                            "STOP. You must call the write_and_run_code tool RIGHT NOW. "
                            "Do not write any text. Call the tool immediately."
                        )
                    })
                else:
                    messages.append({
                        "role": "user",
                        "content": "Call the write_and_run_code tool now. Do not explain — just call it."
                    })

        # ── Stop if we have a final answer ────────────────────────
        if final_result:
            print("\n✅ Agent completed the task!")
            break

    if not final_result:
        print(f"\n⚠️  Agent hit max iterations ({max_iterations}) without finishing.")
        print(f"   Try: ollama pull qwen2.5-coder:7b  (better tool calling)")

    return final_result