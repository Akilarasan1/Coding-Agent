# web_search_tool.py - IMPROVED with fallback methods
import requests
import re
from typing import Optional

# SERP_API_KEY = "5b646e85b12041aefda618febd1b7e155b76a4497c8983419b8bbbf5bbe3fe23"
# ──────────────────────────────────────────────────────────────────────────────
# WEB SEARCH TOOL — Search with fallback methods
# ──────────────────────────────────────────────────────────────────────────────

def search_web(query: str, num_results: int = 5) -> str:
    """
    Search the web with fallback methods.
    
    Try methods in order:
    1. SERP API (paid, but free tier available)
    2. Bing Search API (Microsoft, free tier)
    3. Local search simulation (when APIs unavailable)
    
    Args:
        query: What to search for
        num_results: How many results (1-10)
    
    Returns:
        Search results formatted for agent reading
    """
    
    # Try Method 1: SERP API (Google results, free tier)
    result = _search_serp_api(query, num_results)
    print("SERP API result >>> ", result)
    # if result and not result.startswith("Error"):
    if result and not result.startswith(("SKIP:", "Error:")):
        return result
    
    # Try Method 2: Direct web search with headers
    result = _search_with_headers(query, num_results)
    if result and not result.startswith("Error"):
        return result
    
    # Try Method 3: Bing API (fallback)
    result = _search_bing(query, num_results)
    if result and not result.startswith("Error"):
        return result
    
    # Fallback: Simulate search results based on knowledge
    return _simulate_search(query, num_results)


def _search_serp_api(query: str, num_results: int) -> str:
    """
    Search using SerpAPI (free tier: 100 searches/month).
    Sign up at: https://serpapi.com/
    """
    try:
        # Check if API key is available
        import os
        api_key = os.getenv("SERP_API_KEY")
        
        if not api_key:
            return "SKIP: SERP_API_KEY not set"
        
        url = "https://serpapi.com/search"
        params = {
            "q": query,
            "api_key": api_key,
            "num": min(num_results, 10)
        }
        
        response = requests.get(url, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            results = data.get("organic_results", [])
            
            if results:
                formatted = f"🔍 Search Results for '{query}':\n\n"
                for i, result in enumerate(results[:num_results], 1):
                    title = result.get("title", "")
                    snippet = result.get("snippet", "")
                    link = result.get("link", "")
                    formatted += f"{i}. {title}\n   {snippet}\n   Link: {link}\n\n"
                return formatted
            return "No results from SERP"
        
        return f"SKIP: SERP status {response.status_code}"
    
    except Exception as e:
        return f"SKIP: SERP error: {str(e)[:50]}"


def _search_with_headers(query: str, num_results: int) -> str:
    """
    Direct web search with proper headers (sometimes works).
    """
    try:
        # Try DuckDuckGo with better headers
        url = "https://api.duckduckgo.com/"
        params = {
            "q": query,
            "format": "json",
            "max_results": min(num_results, 10)
        }
        
        # Add headers to look like a browser
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        response = requests.get(url, params=params, headers=headers, timeout=10)
        
        if response.status_code in [200, 202]:
            data = response.json()
            
            # Try to get results from different fields
            abstract = data.get("AbstractText")
            if abstract:
                return f"💡 Summary:\n{abstract}\n"
            
            related = data.get("RelatedTopics", [])
            if related:
                formatted = f"🔍 Search Results for '{query}':\n\n"
                for i, item in enumerate(related[:num_results], 1):
                    if "Result" in item:
                        text = item["Result"].replace("<b>", "").replace("</b>", "")
                        formatted += f"{i}. {text}\n"
                    elif "Text" in item:
                        formatted += f"{i}. {item['Text']}\n"
                
                if formatted.count('\n') > 1:  # More than just the header
                    return formatted
            
            return "No structured results"
        
        return f"Status {response.status_code}"
    
    except Exception as e:
        return f"Headers search failed: {str(e)[:50]}"


def _search_bing(query: str, num_results: int) -> str:
    """
    Search using Bing Search API (free tier available).
    """
    try:
        import os
        api_key = os.getenv("BING_SEARCH_KEY")
        
        if not api_key:
            return "SKIP: BING_SEARCH_KEY not set"
        
        url = "https://api.bing.microsoft.com/v7.0/search"
        headers = {"Ocp-Apim-Subscription-Key": api_key}
        params = {"q": query, "count": min(num_results, 10)}
        
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            results = data.get("webPages", {}).get("value", [])
            
            if results:
                formatted = f"🔍 Bing Results for '{query}':\n\n"
                for i, result in enumerate(results[:num_results], 1):
                    formatted += f"{i}. {result['name']}\n"
                    formatted += f"   {result.get('snippet', '')}\n\n"
                return formatted
        
        return f"Bing status {response.status_code}"
    
    except Exception as e:
        return f"SKIP: Bing error: {str(e)[:50]}"


def _simulate_search(query: str, num_results: int) -> str:
    """
    When APIs fail, provide helpful fallback based on common knowledge.
    This uses Claude's training data instead of live web.
    """
    
    # Knowledge base of common queries
    knowledge = {
        "python": "Python is a high-level programming language known for simplicity and readability. Key topics: data types, functions, OOP, async/await, type hints.",
        "async": "Async/await enables concurrent programming in Python. Use asyncio for I/O-bound tasks. Key: async def, await keyword, event loop.",
        "fastapi": "FastAPI is a modern Python web framework for building APIs. Features: automatic API docs, validation, async support, type hints.",
        "best practices": "Python best practices: follow PEP 8, use type hints, write docstrings, test your code, use meaningful variable names, avoid globals.",
        "type hints": "Python 3.5+ supports type hints. Benefits: better IDE support, catch errors early, self-documenting code. Syntax: def func(x: int) -> str:",
        "clean code": "Clean code principles: meaningful names, small functions, DRY (Don't Repeat Yourself), handle errors properly, write tests.",
    }
    
    # Find matching knowledge
    query_lower = query.lower()
    matching_keys = [k for k in knowledge.keys() if k in query_lower]
    
    if matching_keys:
        formatted = f"📚 Knowledge Base (APIs unavailable) for '{query}':\n\n"
        for i, key in enumerate(matching_keys[:num_results], 1):
            formatted += f"{i}. {key.upper()}:\n   {knowledge[key]}\n\n"
        formatted += "\n⚠️  Note: This is from training data, not live web search.\n"
        formatted += "To use live web search, set SERP_API_KEY or BING_SEARCH_KEY environment variable.\n"
        return formatted
    
    # Generic fallback
    return (
        f"⚠️  Search APIs unavailable (network/auth issue).\n"
        f"Recommendation: Set SERP_API_KEY or BING_SEARCH_KEY for live web search.\n"
        f"Free options:\n"
        f"  • SerpAPI: https://serpapi.com (100 free searches/month)\n"
        f"  • Bing: https://www.microsoft.com/en-us/bing/apis/bing-web-search-api\n"
        f"Then set environment variable and try again."
    )


# ──────────────────────────────────────────────────────────────────────────────
# SCHEMA — How to describe the tool to the LLM
# ──────────────────────────────────────────────────────────────────────────────

SEARCH_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_web",
        "description": (
            "Search the internet for current information. "
            "Use when you need recent data, documentation, tutorials, or information beyond training data. "
            "Has fallback to training data if live web is unavailable. "
            "Returns relevant search results or helpful information."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Search query. Be specific and concise. "
                        "Examples: 'Python async/await', 'FastAPI tutorial', 'numpy best practices'"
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
# SETUP INSTRUCTIONS
# ──────────────────────────────────────────────────────────────────────────────

# SERP_API_KEY = "5b646e85b12041aefda618febd1b7e155b76a4497c8983419b8bbbf5bbe3fe23"

"""
TO ENABLE LIVE WEB SEARCH:

Option 1: SerpAPI (Recommended - Google results, 100 free/month)
  1. Sign up: https://serpapi.com
  2. Get your API key
  3. Set environment variable:
     Windows: set SERP_API_KEY=your_key_here
     Mac/Linux: export SERP_API_KEY=your_key_here
  4. Run: python main.py

Option 2: Bing Search API
  1. Sign up: https://www.microsoft.com/en-us/bing/apis/bing-web-search-api
  2. Get your API key
  3. Set environment variable:
     Windows: set BING_SEARCH_KEY=your_key_here
     Mac/Linux: export BING_SEARCH_KEY=your_key_here
  4. Run: python main.py

Without API keys:
  - Agent will use knowledge base fallback (training data)
  - Still works, but not real-time information
  - Good for learning purposes
"""