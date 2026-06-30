# web_search_tool.py - Add web search capability to your agent
import requests
import json
from typing import List

# ──────────────────────────────────────────────────────────────────────────────
# WEB SEARCH TOOL — Search the web in real-time without an API key
# ──────────────────────────────────────────────────────────────────────────────

def search_web(query: str, num_results: int = 5) -> str:
    """
    Search the web using DuckDuckGo API (free, no API key required).
    
    Args:
        query: What to search for (e.g. "Python async/await tutorial")
        num_results: How many results to return (1-10, default 5)
    
    Returns:
        Formatted search results as a string that the agent can read
    """
    try:
        # DuckDuckGo instant answer API (free, no auth needed)
        url = "https://api.duckduckgo.com/"
        params = {
            "q": query,
            "format": "json",
            "max_results": min(num_results, 10)  # cap at 10
        }
        
        response = requests.get(url, params=params, timeout=10)
        
        # DuckDuckGo returns 200 or 202 (202 = accepted, results processing)
        if response.status_code not in [200, 202]:
            return f"Error: Search failed (status {response.status_code})"
        
        data = response.json()
        
        # Check if we got an instant answer (DuckDuckGo's summary)
        if data.get("AbstractText"):
            abstract = data["AbstractText"]
            source = data.get("AbstractSource", "Unknown")
            return f"💡 Summary from {source}:\n{abstract}\n"
        
        # Fallback: try to get related topics
        if data.get("RelatedTopics"):
            results = []
            for item in data["RelatedTopics"][:num_results]:
                if "Result" in item:
                    results.append(item["Result"])
            
            if results:
                formatted = "🔍 Search Results:\n\n"
                for i, result in enumerate(results, 1):
                    # Strip HTML tags from results
                    clean = result.replace("<b>", "").replace("</b>", "")
                    formatted += f"{i}. {clean}\n"
                return formatted
        
        return "No results found. Try a different search term."
    
    except requests.exceptions.Timeout:
        return "Error: Search timed out (network slow)"
    except requests.exceptions.ConnectionError:
        return "Error: Cannot connect to search API (no internet?)"
    except Exception as e:
        return f"Error: {str(e)}"


def format_search_results(query: str, results: str) -> str:
    """
    Helper function to format search results for agent reading.
    Makes it clear that these are web search results, not other data.
    """
    return f"\n--- Web Search Results for '{query}' ---\n{results}\n--- End of Search Results ---\n"


# ──────────────────────────────────────────────────────────────────────────────
# SCHEMA — How to describe the tool to the LLM
# ──────────────────────────────────────────────────────────────────────────────

SEARCH_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_web",
        "description": (
            "Search the internet in real-time for current information. "
            "Use this when you need recent data, current tutorials, documentation, "
            "or any information beyond your training data. "
            "Returns relevant web search results."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "What to search for. Be specific and concise. "
                        "Examples: 'Python async/await tutorial 2024', "
                        "'FastAPI best practices', 'latest PyTorch documentation'"
                    )
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return (1-10, default 5)",
                    "default": 5
                }
            },
            "required": ["query"]
        }
    }
}


# ──────────────────────────────────────────────────────────────────────────────
# INTEGRATION GUIDE — How to add this to your agent
# ──────────────────────────────────────────────────────────────────────────────

"""
TO USE THIS IN YOUR AGENT:

1. Copy this file (web_search_tool.py) to your project folder

2. In tools.py, add this import at the top:
   from web_search_tool import SEARCH_TOOL_SCHEMA, search_web

3. In tools.py, add SEARCH_TOOL_SCHEMA to your TOOLS list:
   TOOLS = [
       { ... existing tools ... },
       SEARCH_TOOL_SCHEMA  # ← add this
   ]

4. In tools.py, add search_web to the execute_tool function:
   def execute_tool(tool_name: str, tool_input: dict) -> str:
       if tool_name == "write_and_run_code":
           # ... existing code ...
       elif tool_name == "search_web":
           query = tool_input.get("query", "")
           num_results = tool_input.get("num_results", 5)
           return search_web(query, num_results)
       # ... rest of tools ...

5. In agent.py, update SYSTEM_PROMPT to mention the search_web tool:
   SYSTEM_PROMPT = \"\"\"
   ...
   YOUR TOOLS:
   1. write_and_run_code — write Python code and execute it
   2. read_file — read files from disk
   3. write_file — save files to disk
   4. install_package — install Python packages
   5. search_web — search the internet in real-time  ← ADD THIS
   6. final_answer — submit your completed solution
   ...
   \"\"\"

6. Test it:
   python main.py
   
   📋 Task: search for the latest FastAPI documentation and explain what FastAPI is

That's it! Your agent now has web search.
"""