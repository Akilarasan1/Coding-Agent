# agent.py (EXTENDED)
import json
import re
from openai import OpenAI
from tools import TOOLS, execute_tool

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)

MODEL = "qwen2.5-coder:7b"

# Enhanced system prompt that teaches the model about all tools
SYSTEM_PROMPT = """You are an expert Python coding agent with 5 tools available.

YOUR TOOLS:
1. write_and_run_code — write Python code and execute it immediately
2. read_file — read code/data files to understand the problem
3. write_file — save your final solution to disk
4. install_package — install libraries (numpy, pandas, requests, etc)
5. final_answer — submit your completed solution

WORKFLOW:
1. If you need context, use read_file first
2. Use write_and_run_code to test your code
3. If tests pass, optionally use write_file to save it
4. Call final_answer when done
5. search_web — search the internet for current information

IMPORTANT RULES:
- ALWAYS test code with write_and_run_code before submitting
- If code fails, READ the error, understand WHY, and fix it
- Use install_package BEFORE write_and_run_code if you need external libraries
- You have up to 10 attempts to get it right
- Only use final_answer when you are 100% confident the solution works

DO NOT:
- Explain what you will do — just call tools
- Write JSON manually
- Submit without testing

Example workflow for "write a function to sort dicts by key":
1. Call write_and_run_code with the function + test cases
2. If it works → call final_answer
3. If it fails → read error → call write_and_run_code again with fix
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

    # Strategy 1: find ```json ... ``` blocks
    for pattern in [r'```json\s*(\{.*?\})\s*```', r'```\s*(\{.*?\})\s*```']:
        match = re.search(pattern, text, re.DOTALL)
        if match:
            parsed = _try_parse_tool(match.group(1))
            if parsed:
                return parsed

    # Strategy 2: brace-matching to find the outermost JSON object
    # This correctly handles nested braces (e.g. code with dicts inside)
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

    # Try longest candidate first (most likely to be the full tool call)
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
        {"role": "system", 
        "content": SYSTEM_PROMPT},
        {"role": "user",  
        "content": task}
    ]

    print(f"\n🤖 Task: {task}")
    print("=" * 60)

    final_result = None
    consecutive_chat = 0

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
            break

        msg = response.choices[0].message
        stop = response.choices[0].finish_reason
        print(f"   Stop reason: {stop}")

        # ── Case 1: Model used tools correctly ─────────────────────
        if msg.tool_calls:
            consecutive_chat = 0
            messages.append(msg)

            for tool_call in msg.tool_calls:
                name = tool_call.function.name
                try:
                    args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    args = {}

                print(f"\n   🔧 Tool: {name}")
                
                # Show relevant details for each tool
                if name == "write_and_run_code" and "code" in args:
                    preview = args['code'].split('\n')[0][:60]
                    print(f"   💻 Code: {preview}...")
                    
                elif name == "read_file" and "path" in args:
                    print(f"   📖 File: {args['path']}")
                elif name == "write_file" and "path" in args:
                    print(f"   💾 File: {args['path']}")
                elif name == "install_package" and "package" in args:
                    print(f"   📦 Package: {args['package']}")

                if "explanation" in args:
                    print(f"   💭 Why: {args['explanation']}")

                # Run the tool
                result = execute_tool(name, args)
                print(f"   👀 Result: {result[:500]}")

                if name == "final_answer":
                    final_result = args

                # Feed result back
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result
                })

        # ── Case 2: Model printed JSON as text ──────────────────────
        elif msg.content:
            content = msg.content.strip()
            print(f"   ⚠️  No tool call — model replied as text")
            print(f"   Raw: {content[:300]}")

            fallback = extract_tool_call_from_text(content)

            if fallback:
                consecutive_chat = 0
                name = fallback["name"]
                args = fallback["args"]
                print(f"   🛟 Recovered: {name}")

                result = execute_tool(name, args)
                print(f"   👀 Result: {result[:300]}")

                if name == "final_answer":
                    final_result = args

                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": (
                        f"Tool '{name}' executed.\n{result}\n\n"
                        f"Continue with the task."
                    )
                })

            else:
                consecutive_chat += 1
                print(f"   💬 Just chatting (attempt {consecutive_chat})")

                messages.append({"role": "assistant", "content": content})

                if consecutive_chat >= 3:
                    messages.append({
                        "role": "user",
                        "content": (
                            "STOP TALKING. Call a tool NOW. "
                            "Use write_and_run_code, read_file, install_package, or final_answer. "
                            "Do not write any text."
                        )
                    })
                else:
                    messages.append({
                        "role": "user",
                        "content": "Call a tool now. Do not explain."
                    })

        if final_result:
            print("\n✅ Agent completed the task!")
            break

    if not final_result:
        print(f"\n⚠️  Agent hit max iterations ({max_iterations}) without finishing.")

    return final_result
