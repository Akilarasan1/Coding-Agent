# multi_agent_main.py - Main entry point for the multi-agent system
import os
from agents import PlannerAgent, CoderAgent, ReviewerAgent, TesterAgent, OptimizerAgent
from openai import OpenAI

# Check Ollama is running
client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)

MODEL = "qwen2.5-coder:7b"


def check_ollama():
    """Verify Ollama is running and model is available."""
    try:
        client.models.list()
        return True
    except Exception as e:
        print(f"❌ Cannot connect to Ollama!")
        print(f"   Error: {e}")
        print(f"   Fix: open a terminal and run:  ollama serve")
        return False


def print_banner():
    """Print welcome banner."""
    print("\n" + "="*70)
    print("🤖 MULTI-AGENT CODING SYSTEM (5 Specialized Agents)")
    print("="*70)
    print("""
Agents:
  🎯 PLANNER   → Breaks task into steps
  💻 CODER     → Writes and tests code
  ✅ REVIEWER  → Reviews code quality
  🧪 TESTER    → Writes comprehensive tests
  ⚡ OPTIMIZER → Optimizes for production

Each agent specializes in their domain for better results.
Type 'quit' to exit.
""")


def run_multi_agent(task: str):
    """Run task through all 5 agents."""
    
    print("\n" + "="*70)
    print(f"📋 TASK: {task}")
    print("="*70 + "\n")
    
    # Store all outputs
    all_outputs = {}
    
    # AGENT 1: PLANNER
    print("\n" + "="*70)
    print("🎯 STEP 1: PLANNER AGENT")
    print("="*70)
    planner = PlannerAgent()
    plan = planner.run(task)
    all_outputs["planner"] = plan
    print(f"\nPlan:\n{plan}\n")
    
    # AGENT 2: CODER
    print("\n" + "="*70)
    print("💻 STEP 2: CODER AGENT")
    print("="*70)
    coder = CoderAgent()
    code = coder.run(task, context=plan, previous_outputs=all_outputs)
    all_outputs["coder"] = code
    print(f"\nCode:\n{code}\n")
    
    # AGENT 3: REVIEWER
    print("\n" + "="*70)
    print("✅ STEP 3: REVIEWER AGENT")
    print("="*70)
    reviewer = ReviewerAgent()
    review = reviewer.run(task, context=code, previous_outputs=all_outputs)
    all_outputs["reviewer"] = review
    print(f"\nReview:\n{review}\n")
    
    # AGENT 4: TESTER
    print("\n" + "="*70)
    print("🧪 STEP 4: TESTER AGENT")
    print("="*70)
    tester = TesterAgent()
    tests = tester.run(task, context=review, previous_outputs=all_outputs)
    all_outputs["tester"] = tests
    print(f"\nTests:\n{tests}\n")
    
    # AGENT 5: OPTIMIZER
    print("\n" + "="*70)
    print("⚡ STEP 5: OPTIMIZER AGENT")
    print("="*70)
    optimizer = OptimizerAgent()
    final_solution = optimizer.run(task, context=tests, previous_outputs=all_outputs)
    all_outputs["optimizer"] = final_solution
    
    # Print final result
    print("\n" + "="*70)
    print("✨ FINAL PRODUCTION-READY SOLUTION")
    print("="*70)
    print(f"\n{final_solution}\n")
    
    return all_outputs


def print_summary(outputs: dict):
    """Print a summary of all agent outputs."""
    print("\n" + "="*70)
    print("📊 AGENT SUMMARY")
    print("="*70)
    
    for agent_name, output in outputs.items():
        print(f"\n🤖 {agent_name.upper()}:")
        print("-" * 70)
        # Print first 300 chars of output
        preview = output[:300] if output else "[No output]"
        print(preview)
        if len(output) > 300:
            print("...")


def main():
    """Main entry point."""
    
    # Check Ollama
    if not check_ollama():
        return
    
    # Print banner
    print_banner()
    
    # Main loop
    while True:
        try:
            task = input("📋 Task: ").strip()
            
            if task.lower() == "quit":
                print("👋 Goodbye!")
                break
            
            if not task:
                print("⚠️  Please enter a task")
                continue
            
            # Run multi-agent system
            outputs = run_multi_agent(task)
            
            # Print summary
            print_summary(outputs)
            
        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()
