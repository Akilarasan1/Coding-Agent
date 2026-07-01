# tools.py
from sandbox import (run_code_safely, read_file_safe, write_file_safe, install_package_safe)
from web_search_tools import search_web, SEARCH_TOOL_SCHEMA

# ── Tool schemas (OpenAI format) ───────────────────────────────────────────────
TOOLS = [
    
    SEARCH_TOOL_SCHEMA ,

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
    
    elif tool_name == "search_web":
        query = tool_input.get("query", "")
        num_results = tool_input.get("num_results", 5)
        if not query:
            return "Error: search query is required"
        return search_web(query, num_results)

    elif tool_name == "final_answer":
        return "DONE"
    


    return f"Error: unknown tool '{tool_name}'"