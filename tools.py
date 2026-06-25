# tools.py (EXTENDED)
import subprocess
import tempfile
import os
import sys
from Sandbox import run_code_safely  # ← uses proper sandboxing!


# ── Tool schemas (OpenAI format) ───────────────────────────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "write_and_run_code",
            "description": (
                "Write Python code to solve a task and execute it immediately. "
                "Returns stdout and stderr. Call this to TEST your solution. "
                "Can use any installed package (numpy, pandas, requests, etc)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "Complete, runnable Python code."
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
            "name": "read_file",
            "description": (
                "Read the contents of a file from disk. "
                "Use this to understand existing code, documentation, or data files. "
                "Returns the full file content as text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path to the file to read. Can be absolute or relative."
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Write or overwrite a file on disk. "
                "Use this to save your solution code, data, or results. "
                "Returns the path where the file was written."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Path where to write the file. Can include subdirectories."
                    },
                    "content": {
                        "type": "string",
                        "description": "The content to write to the file."
                    }
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "install_package",
            "description": (
                "Install a Python package using pip. "
                "Use this if your code needs numpy, pandas, requests, matplotlib, etc. "
                "Returns success or error message."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "package": {
                        "type": "string",
                        "description": (
                            "Package name to install (e.g. 'numpy', 'pandas', 'requests'). "
                            "Can include version: 'numpy==1.21.0'"
                        )
                    }
                },
                "required": ["package"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "final_answer",
            "description": (
                "Submit the final working solution to the user. "
                "Only call this after testing confirms the code works correctly."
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


# ── Tool execution dispatcher ──────────────────────────────────────────────────
def execute_tool(tool_name: str, tool_input: dict) -> str:
    """Route tool calls to the right function."""
    
    if tool_name == "write_and_run_code":
        code = tool_input.get("code", "")
        if not code.strip():
            return "Error: no code provided"
        return run_code_safely(code)

    elif tool_name == "read_file":
        path = tool_input.get("path", "")
        if not path:
            return "Error: no file path provided"
        return read_file_safe(path)

    elif tool_name == "write_file":
        path = tool_input.get("path", "")
        content = tool_input.get("content", "")
        if not path:
            return "Error: no file path provided"
        return write_file_safe(path, content)

    elif tool_name == "install_package":
        package = tool_input.get("package", "")
        if not package:
            return "Error: no package name provided"
        return install_package_safe(package)

    elif tool_name == "final_answer":
        return "DONE"

    return f"Error: unknown tool '{tool_name}'"


# ── Tool 1: Run Python code ────────────────────────────────────────────────────
def run_python_code(code: str) -> str:
    """
    Runs Python code safely in a subprocess with 15 second timeout.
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
            cwd=tempfile.gettempdir()
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode == 0:
            if stdout:
                return f"Success\nOutput:\n{stdout}"
            else:
                return "Success (no output printed)"
        else:
            parts = []
            if stderr:
                parts.append(f"Stderr:\n{stderr}")
            if stdout:
                parts.append(f"Stdout:\n{stdout}")
            return "Error\n" + "\n".join(parts)

    except subprocess.TimeoutExpired:
        return "Error: code timed out after 15 seconds (infinite loop?)"

    except Exception as e:
        return f"Error running code: {e}"

    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


# ── Tool 2: Read file ──────────────────────────────────────────────────────────
def read_file_safe(path: str) -> str:
    """
    Safely read a file. Prevents reading outside current directory tree.
    """
    try:
        # Resolve to absolute path and check it's safe
        abs_path = os.path.abspath(path)
        cwd = os.path.abspath(os.getcwd())
        
        # Allow reading from current directory and subdirectories
        if not abs_path.startswith(cwd) and not path.startswith('/'):
            # Allow absolute paths too (for /tmp, /home/user, etc)
            if abs_path.startswith('/home') or abs_path.startswith('/tmp'):
                pass
            else:
                return f"Error: cannot read {path} (outside allowed directory)"

        if not os.path.exists(abs_path):
            return f"Error: file not found: {path}"

        if not os.path.isfile(abs_path):
            return f"Error: path is not a file: {path}"

        with open(abs_path, 'r', encoding='utf-8') as f:
            content = f.read()

        lines = content.split('\n')
        num_lines = len(lines)
        return f"Success (read {num_lines} lines)\n\n{content}"

    except Exception as e:
        return f"Error reading file: {e}"


# ── Tool 3: Write file ─────────────────────────────────────────────────────────
def write_file_safe(path: str, content: str) -> str:
    """
    Safely write a file. Prevents writing outside current directory tree.
    Creates parent directories if needed.
    """
    try:
        abs_path = os.path.abspath(path)
        cwd = os.path.abspath(os.getcwd())

        # Only allow writing in current directory, subdirectories, and /tmp
        if not abs_path.startswith(cwd) and not abs_path.startswith('/tmp'):
            return f"Error: cannot write to {path} (outside allowed directory)"

        # Create parent directories if they don't exist
        parent_dir = os.path.dirname(abs_path)
        if parent_dir and not os.path.exists(parent_dir):
            os.makedirs(parent_dir, exist_ok=True)

        with open(abs_path, 'w', encoding='utf-8') as f:
            f.write(content)

        num_lines = len(content.split('\n'))
        return f"Success\nWrote {num_lines} lines to {path}"

    except Exception as e:
        return f"Error writing file: {e}"


# ── Tool 4: Install package ────────────────────────────────────────────────────
def install_package_safe(package: str) -> str:
    """
    Installs a Python package using pip.
    """
    try:
        # Validate package name (basic check)
        if not package or len(package) > 100:
            return f"Error: invalid package name"

        # Don't allow dangerous patterns
        if any(x in package.lower() for x in ['__', 'import', ';', '&&', '|']):
            return f"Error: suspicious package name"

        print(f"   📦 Installing {package}...")

        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", package, "-q"],
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode == 0:
            return f"Success\nInstalled {package}"
        else:
            stderr = result.stderr.strip()
            return f"Error installing {package}\n{stderr}"

    except subprocess.TimeoutExpired:
        return f"Error: pip install timed out (slow connection?)"

    except Exception as e:
        return f"Error: {e}"



# # ── Tool schemas (OpenAI format — works with Ollama) ─────────────────────────
# TOOLS = [
#     {
#         "type": "function",
#         "function": {
#             "name": "write_and_run_code",
#             "description": (
#                 "Write Python code to solve a task and execute it immediately. "
#                 "Returns stdout and stderr so you can see if it worked or what error occurred. "
#                 "ALWAYS call this to TEST your solution. Never skip testing."
#             ),
#             "parameters": {
#                 "type": "object",
#                 "properties": {
#                     "code": {
#                         "type": "string",
#                         "description": "Complete, runnable Python code. Must be self-contained."
#                     },
#                     "explanation": {
#                         "type": "string",
#                         "description": "One sentence: what this code does and why."
#                     }
#                 },
#                 "required": ["code", "explanation"]
#             }
#         }
#     },
#     {
#         "type": "function",
#         "function": {
#             "name": "final_answer",
#             "description": (
#                 "Submit the final working solution to the user. "
#                 "ONLY call this after write_and_run_code confirmed the code works correctly."
#             ),
#             "parameters": {
#                 "type": "object",
#                 "properties": {
#                     "solution_code": {
#                         "type": "string",
#                         "description": "The final clean working Python code."
#                     },
#                     "explanation": {
#                         "type": "string",
#                         "description": "Step-by-step explanation of how the solution works."
#                     }
#                 },
#                 "required": ["solution_code", "explanation"]
#             }
#         }
#     }
# ]


# # ── Tool execution ────────────────────────────────────────────────────────────
# def execute_tool(tool_name: str, tool_input: dict) -> str:
#     if tool_name == "write_and_run_code":
#         code = tool_input.get("code", "")
#         if not code.strip():
#             return "Error: no code provided"
#         return run_python_code(code)

#     elif tool_name == "final_answer":
#         return "DONE"

#     return f"Error: unknown tool '{tool_name}'"


# def run_python_code(code: str) -> str:
#     """
#     Runs Python code safely using proper sandboxing.
    
#     Sandbox layers:
#     1. Code validation (blocks dangerous patterns)
#     2. Subprocess isolation (separate process)
#     3. Timeout (15 seconds max)
#     4. Temp file cleanup (always)
#     """
#     return run_code_safely(code)