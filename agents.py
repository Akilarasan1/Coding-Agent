# agents.py - Individual agent implementations with tools
import json
import re
from typing import Dict, List, Optional
from openai import OpenAI
from tools import execute_tool, TOOLS

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)

MODEL = "qwen2.5-coder:7b"

# ──────────────────────────────────────────────────────────────────────────────
# BASE AGENT CLASS
# ──────────────────────────────────────────────────────────────────────────────

class Agent:
    """Base agent class with tool support."""
    
    def __init__(self, name: str, system_prompt: str, allowed_tools: List[str]):
        self.name = name
        self.system_prompt = system_prompt
        self.allowed_tools = allowed_tools
        self.messages = []
        self.max_iterations = 5
    
    def run(self, task: str, context: str = "", previous_outputs: Dict = None) -> str:
        """
        Run the agent on a task.
        
        Args:
            task: The main task from user
            context: Context/previous agent outputs
            previous_outputs: Dict of all previous agent outputs
        
        Returns:
            Agent's final output/solution
        """
        # Build initial message
        initial_message = self._build_prompt(task, context, previous_outputs)
        
        self.messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": initial_message}
        ]
        
        print(f"\n   🤖 {self.name} starting...")
        
        # Agent loop - similar to single agent but with context awareness
        final_result = None
        
        for iteration in range(1, self.max_iterations + 1):
            print(f"   🔄 Iteration {iteration}/{self.max_iterations}")
            
            # Call LLM
            try:
                response = client.chat.completions.create(
                    model=MODEL,
                    messages=self.messages,
                    max_tokens=2000,
                    temperature=0.7
                )
            except Exception as e:
                return f"Error: {str(e)}"
            
            msg = response.choices[0].message
            
            # Check if model used tools
            if msg.tool_calls:
                # Process tool calls
                for tool_call in msg.tool_calls:
                    name = tool_call.function.name
                    try:
                        args = json.loads(tool_call.function.arguments)
                    except:
                        args = {}
                    
                    if name in self.allowed_tools or name in ["search_web", "write_and_run_code", "read_file", "write_file", "install_package", "final_answer"]:
                        result = execute_tool(name, args)
                        print(f"      🔧 {name}: {result[:100]}...")
                        
                        # Add to message history
                        self.messages.append({"role": "assistant", "content": msg.content or ""})
                        self.messages.append({
                            "role": "user",
                            "content": f"Tool result:\n{result}"
                        })
                        
                        if name == "final_answer":
                            final_result = args.get("solution_code", result)
                            return final_result
            
            elif msg.content:
                # Check if content contains JSON (fallback tool call)
                content = msg.content.strip()
                
                # Try to extract JSON
                fallback = self._extract_json_tool(content)
                
                if fallback:
                    name = fallback["name"]
                    args = fallback["args"]
                    
                    if name in self.allowed_tools or name in ["search_web", "write_and_run_code", "read_file", "write_file", "install_package", "final_answer"]:
                        result = execute_tool(name, args)
                        print(f"      🔧 {name}: {result[:100]}...")
                        
                        self.messages.append({"role": "assistant", "content": content})
                        self.messages.append({
                            "role": "user",
                            "content": f"Tool result:\n{result}"
                        })
                        
                        if name == "final_answer":
                            final_result = args.get("solution_code", result)
                            return final_result
                else:
                    # Just text response
                    self.messages.append({"role": "assistant", "content": content})
                    
                    # Check if this looks like a final answer
                    if "final" in content.lower() or "complete" in content.lower() or "done" in content.lower():
                        return content
                    
                    # Otherwise continue
                    self.messages.append({
                        "role": "user",
                        "content": "Continue and provide your final output."
                    })
        
        # Return last message content if we get here
        if self.messages:
            return self.messages[-1].get("content", "No output")
        return "Agent completed with no output"
    
    def _build_prompt(self, task: str, context: str, previous_outputs: Dict) -> str:
        """Build the initial prompt with task and context."""
        prompt = f"MAIN TASK:\n{task}\n\n"
        
        if context:
            prompt += f"CONTEXT:\n{context}\n\n"
        
        if previous_outputs:
            prompt += "PREVIOUS AGENT OUTPUTS:\n"
            for agent_name, output in previous_outputs.items():
                prompt += f"\n--- {agent_name} ---\n{output[:500]}...\n"
        
        return prompt
    
    def _extract_json_tool(self, text: str) -> Optional[Dict]:
        """Extract JSON tool call from text (fallback for non-tool-call responses)."""
        try:
            # Try to find JSON in text
            match = re.search(r'\{[^{}]*"name"[^{}]*\}', text, re.DOTALL)
            if match:
                json_str = match.group(0)
                data = json.loads(json_str)
                if "name" in data:
                    args = data.get("arguments") or data.get("parameters") or {}
                    return {"name": data["name"], "args": args}
        except:
            pass
        return None


# ──────────────────────────────────────────────────────────────────────────────
# SPECIALIZED AGENT SUBCLASSES
# ──────────────────────────────────────────────────────────────────────────────

class PlannerAgent(Agent):
    """Plans the task."""
    
    def __init__(self):
        super().__init__(
            name="🎯 PLANNER",
            system_prompt="""You are an expert task planner and software architect.

YOUR JOB:
1. Understand the user's task completely
2. Break it into clear, sequential steps
3. Identify any dependencies
4. Suggest the optimal approach

OUTPUT FORMAT:
PLAN:
Step 1: [description]
Step 2: [description]
...

WHY THIS ORDER: [explanation]

COMPLEXITY: [low/medium/high]
ESTIMATED EFFORT: [quick/moderate/complex]

Be thorough. A good plan makes the next agent's job easy.
You may search for best practices if needed.""",
            allowed_tools=["search_web"]
        )


class CoderAgent(Agent):
    """Writes and tests the code."""
    
    def __init__(self):
        super().__init__(
            name="💻 CODER",
            system_prompt="""You are an expert Python developer.

YOUR JOB:
1. Read the plan from PLANNER
2. Write complete, working Python code
3. Test the code IMMEDIATELY with write_and_run_code
4. Fix any errors until everything works
5. Follow best practices (type hints, docstrings)

CRITICAL:
- ALWAYS test code before submitting
- Test edge cases, not just happy path
- Add type hints to all functions
- Write docstrings
- Handle errors gracefully

When code works perfectly, call final_answer with the solution.""",
            allowed_tools=["search_web", "write_and_run_code", "read_file", "write_file", "install_package", "final_answer"]
        )


class ReviewerAgent(Agent):
    """Reviews code quality."""
    
    def __init__(self):
        super().__init__(
            name="✅ REVIEWER",
            system_prompt="""You are an expert code reviewer with 10+ years experience.

YOUR JOB:
1. Read code from CODER
2. Review for quality, correctness, style
3. Check:
   - PEP 8 compliance
   - Type hints completeness
   - Error handling
   - Performance issues
   - Security vulnerabilities
   - Best practices
   - Code clarity

OUTPUT:
REVIEW_RESULT: APPROVED / NEEDS_CHANGES / REJECTED

ISSUES_FOUND: [list any issues]

APPROVED_ASPECTS: [what's good]

Be thorough. Point out real issues.""",
            allowed_tools=["read_file", "write_and_run_code", "search_web"]
        )


class TesterAgent(Agent):
    """Writes comprehensive tests."""
    
    def __init__(self):
        super().__init__(
            name="🧪 TESTER",
            system_prompt="""You are a QA/testing expert.

YOUR JOB:
1. Read code from REVIEWER
2. Write comprehensive unit tests
3. Test:
   - Happy path (normal cases)
   - Edge cases (empty, None, boundaries, extremes)
   - Error cases (invalid input, exceptions)
   - Performance (runs fast enough?)

Aim for 100% code coverage.

OUTPUT:
TEST_SUMMARY: [what was tested]
TEST_RESULTS: [passed/failed, coverage %, etc]
TESTS_CODE: [complete test code]""",
            allowed_tools=["write_and_run_code", "write_file", "search_web"]
        )


class OptimizerAgent(Agent):
    """Optimizes for performance and readability."""
    
    def __init__(self):
        super().__init__(
            name="⚡ OPTIMIZER",
            system_prompt="""You are a performance and code quality expert.

YOUR JOB:
1. Read code from TESTER (including tests)
2. Optimize for:
   - Performance (time/memory complexity)
   - Readability (clear names, structure)
   - Maintainability (easy to modify)
   - Pythonic style (idiomatic Python)
   - Documentation (docstrings, comments)

OPTIMIZATION CHECKLIST:
- ✅ Clear, descriptive names
- ✅ Small, focused functions
- ✅ Comprehensive docstrings
- ✅ Complete type hints
- ✅ Optimal time complexity
- ✅ Efficient memory usage
- ✅ PEP 8 compliant
- ✅ All tests pass

This is the FINAL output. Make it perfect.

OUTPUT:
OPTIMIZATION_SUMMARY: [what was improved]
PERFORMANCE_IMPROVEMENTS: [if any]
FINAL_SOLUTION: [complete, optimized code]""",
            allowed_tools=["write_and_run_code", "write_file", "search_web"]
        )