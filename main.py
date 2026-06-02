# main.py
import subprocess
import sys
from agent import run_agent, MODEL, client

def check_ollama():
    """Check if Ollama is running and the model is available."""
    print("🔍 Checking Ollama setup...")

    # 1. Check if Ollama is reachable
    try:
        models = client.models.list()
        available = [m.id for m in models.data]
    except Exception:
        print("\n❌ Cannot connect to Ollama!")
        print("   Fix: open a terminal and run:  ollama serve")
        sys.exit(1)

    # 2. Check if our model is pulled
    if MODEL not in available:
        print(f"\n❌ Model '{MODEL}' is not pulled!")
        print(f"   Available models: {available if available else 'none'}")
        print(f"\n   Fix: run this command:")
        print(f"   ollama pull {MODEL}")
        print(f"\n   Recommended models (best tool-calling):")
        print(f"   ollama pull qwen2.5-coder:7b   ← best for coding")
        print(f"   ollama pull qwen2.5:7b          ← good general")
        print(f"   ollama pull llama3.1:8b         ← decent")
        sys.exit(1)

    print(f"✅ Ollama running | Model: {MODEL} | Ready!\n")


def main():
    check_ollama()

    print("🤖 Local Coding Agent (powered by Ollama — 100% free!)")
    print(f"   Model: {MODEL}")
    print("   Type your task, or 'quit' to exit.\n")
    print("   Example tasks:")
    print("   → write fibonacci series and test it")
    print("   → create a function to check if a number is prime")
    print("   → sort a list of dictionaries by age key\n")

    while True:
        try:
            task = input("📋 Task: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nBye!")
            break

        if task.lower() in ("quit", "exit", "q"):
            print("Bye!")
            break

        if not task:
            continue

        result = run_agent(task)

        print("\n" + "=" * 60)
        if result and "solution_code" in result:
            print("🎉 FINAL SOLUTION")
            print("=" * 60)
            print(f"\n📖 Explanation:\n{result.get('explanation', '')}")
            print(f"\n💻 Code:\n{result['solution_code']}")
        else:
            print("⚠️  Agent didn't produce a final answer.")
            print(f"   Tip: try 'ollama pull qwen2.5-coder:7b' for better results")
        print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
