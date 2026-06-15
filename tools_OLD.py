# tools.py
import subprocess
import tempfile
import os
import sys

# ── Tool schemas (OpenAI format — works with Ollama) ─────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write_and_run_code",
            "description": (
                "Write Python code to solve a task and execute it immediately. "
                "Returns stdout and stderr so you can see if it worked or what error occurred. "
                "ALWAYS call this to TEST your solution. Never skip testing."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Complete, runnable Python code. Must be self-contained."
                    },
                    "explanation": {
                        "type": "string",
                        "description": "One sentence: what this code does and why."
                    }
                },
                "required": ["code", "explanation"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "final_answer",
            "description": (
                "Submit the final working solution to the user. "
                "ONLY call this after write_and_run_code confirmed the code works correctly."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "solution_code": {
                        "type": "string",
                        "description": "The final clean working Python code."
                    },
                    "explanation": {
                        "type": "string",
                        "description": "Step-by-step explanation of how the solution works."
                    }
                },
                "required": ["solution_code", "explanation"]
            }
        }
    }
]


# ── Tool execution ────────────────────────────────────────────────────────────
def execute_tool(tool_name: str, tool_input: dict) -> str:
    if tool_name == "write_and_run_code":
        code = tool_input.get("code", "")
        if not code.strip():
            return "Error: no code provided"
        return run_python_code(code)

    elif tool_name == "final_answer":
        return "DONE"

    return f"Error: unknown tool '{tool_name}'"


def run_python_code(code: str) -> str:
    """
    Runs Python code safely in a subprocess.
    - Uses sys.executable so it works on Windows, Mac, Linux
    - 15 second timeout kills infinite loops
    - Captures both stdout and stderr
    - Temp file is always cleaned up
    """
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.py', delete=False, encoding='utf-8'
        ) as f:
            f.write(code)
            tmp_path = f.name

        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True,
            text=True,
            timeout=15,
            cwd=tempfile.gettempdir()  # run from /tmp, not your project folder
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode == 0:
            if stdout:
                return f"Success\nOutput:\n{stdout}"
            else:
                return "Success (no output printed)"
        else:
            # Include both stderr and stdout — sometimes print() runs before an error
            parts = []
            if stderr:
                parts.append(f"Stderr:\n{stderr}")
            if stdout:
                parts.append(f"Stdout:\n{stdout}")
            return "Error\n" + "\n".join(parts)

    except subprocess.TimeoutExpired:
        return "Error: code timed out after 15 seconds (possible infinite loop)"

    except Exception as e:
        return f"Error running code: {e}"

    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
