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
SYSTEM_PROMPT = """You are an expert Python coding agent with 6 tools available.

YOUR TOOLS:
1. search_web — search the internet for current information, tutorials, documentation
2. write_and_run_code — write Python code and execute it immediately to test
3. read_file — read existing files to understand the problem
4. write_file — save your solution code to disk
5. install_package — install Python libraries (numpy, pandas, requests, etc)
6. final_answer — submit your completed solution

WHEN TO USE EACH TOOL:
- search_web: When you need current info, tutorials, recent documentation, or info beyond training data
- write_and_run_code: ALWAYS test your code before submitting. ALWAYS verify it works
- read_file: If task mentions existing files or you need to understand current code
- write_file: If user asks to save solution or create files
- install_package: If your code needs external libraries
- final_answer: ONLY when code is tested and working perfectly

WORKFLOW:
1. If task needs current information → search_web first
2. Write your solution → call write_and_run_code
3. See the output/error
4. If it fails → fix and call write_and_run_code again (repeat until success)
5. Once working → call final_answer with final code + explanation

CRITICAL RULES:
- NEVER write JSON manually. NEVER explain what you will do. Just call the tool.
- ALWAYS test code before calling final_answer
- If search_web says "no results" → try different search terms or proceed with code anyway
- You have up to 10 attempts to get it right
- Use search_web when user asks about "latest", "recent", "tutorial", "how to", "documentation"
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
                
                # Different messages based on tool type
                if name == "search_web":
                    # Search results should prompt agent to use the info
                    messages.append({
                        "role": "user",
                        "content": (
                            f"Search results received:\n{result}\n\n"
                            f"Now use this information to write and test Python code."
                        )
                    })
                elif result.startswith("Success") or result.startswith("✅"):
                    # Success case
                    messages.append({
                        "role": "user",
                        "content": (
                            f"Tool '{name}' executed successfully.\n{result}\n\n"
                            f"Code works. Call final_answer now."
                        )
                    })
                else:
                    # Error or other case
                    messages.append({
                        "role": "user",
                        "content": (
                            f"Tool '{name}' result:\n{result}\n\n"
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