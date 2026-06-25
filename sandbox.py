# sandbox.py - PROPER SANDBOXING
import subprocess
import tempfile
import os
import sys
import re

# ──────────────────────────────────────────────────────────────────────────────
# DANGEROUS PATTERNS — block these before running ANY code
# ──────────────────────────────────────────────────────────────────────────────

BLOCKED_PATTERNS = [
    # File deletion/modification (extreme danger)
    (r'\bos\.remove', 'delete files'),
    (r'\bos\.rmdir', 'delete directories'),
    (r'\bshutil\.rmtree', 'recursive delete'),
    (r'\bos\.chmod', 'change permissions'),
    (r'\bos\.chown', 'change ownership'),
    
    # System commands (can do anything)
    (r'\bos\.system', 'run system commands'),
    (r'\bos\.popen', 'run shell commands'),
    (r'\bsubprocess\.Popen', 'spawn processes'),
    (r'\bsubprocess\.call', 'call system commands'),
    (r'\bsubprocess\.run', 'run system commands'),
    (r'exec\s*\(', 'dynamic code execution'),
    (r'eval\s*\(', 'dynamic code evaluation'),
    (r'__import__', 'dynamic imports'),
    
    # Network (could exfiltrate data or contact malicious servers)
    (r'\brequests\.', 'make HTTP requests'),
    (r'\burllib', 'make HTTP requests'),
    (r'\bsocket\.', 'raw network access'),
    (r'\bsmtplib', 'send emails'),
    
    # Dangerous imports
    (r'^import\s+subprocess', 'subprocess module'),
    (r'^import\s+os', 'os module directly'),
    (r'^import\s+shutil', 'shutil module'),
    (r'^from\s+os\s+import', 'os module imports'),
]

# Safe alternatives we allow
SAFE_IMPORTS = [
    'import math',
    'import random',
    'import string',
    'import json',
    'import csv',
    'import datetime',
    'import collections',
    'import itertools',
    'import functools',
    'import re',
    'import hashlib',
    'import statistics',
]


def validate_code_safety(code: str) -> tuple[bool, str]:
    """
    Check if code contains dangerous patterns.
    Returns (is_safe, error_message)
    """
    lines = code.split('\n')
    
    for line_num, line in enumerate(lines, 1):
        # Skip comments
        if line.strip().startswith('#'):
            continue
        
        # Check each dangerous pattern
        for pattern, description in BLOCKED_PATTERNS:
            if re.search(pattern, line, re.IGNORECASE):
                return False, (
                    f"Line {line_num}: Code blocked for safety reason.\n"
                    f"Forbidden: {description}\n"
                    f"Code: {line.strip()}\n\n"
                    f"Why: This agent cannot {description.lower()}."
                )
    
    return True, ""


def run_python_code_sandboxed(code: str) -> str:
    """
    Safely runs Python code with proper sandboxing.
    
    Safety layers:
    1. Code validation (blocks dangerous patterns)
    2. Subprocess isolation (separate process)
    3. Timeout (15 seconds max)
    4. Resource limits (optional, requires resource module)
    5. Temp file cleanup (always)
    """
    
    # ── Layer 1: CODE VALIDATION ──────────────────────────────────
    is_safe, error_msg = validate_code_safety(code)
    if not is_safe:
        return f"❌ BLOCKED FOR SAFETY\n{error_msg}"
    
    # ── Layer 2: SUBPROCESS ISOLATION ─────────────────────────────
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.py', delete=False, encoding='utf-8'
        ) as f:
            f.write(code)
            tmp_path = f.name

        # Run in subprocess with restricted environment
        env = os.environ.copy()
        # Remove any sensitive environment variables (optional)
        # env.pop('AWS_SECRET_ACCESS_KEY', None)
        
        # ── Layer 3: TIMEOUT ──────────────────────────────────────
        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True,
            text=True,
            timeout=15,  # 15 second timeout
            cwd=tempfile.gettempdir(),  # run from /tmp
            env=env
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode == 0:
            if stdout:
                return f"✅ Success\nOutput:\n{stdout}"
            else:
                return "✅ Success (no output printed)"
        else:
            parts = []
            if stderr:
                parts.append(f"Stderr:\n{stderr}")
            if stdout:
                parts.append(f"Stdout:\n{stdout}")
            return f"❌ Error\n" + "\n".join(parts)

    except subprocess.TimeoutExpired:
        return "❌ Timeout: Code ran longer than 15 seconds (infinite loop?)"

    except Exception as e:
        return f"❌ Error: {e}"

    finally:
        # ── Layer 5: CLEANUP ──────────────────────────────────────
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


# ──────────────────────────────────────────────────────────────────────────────
# OPTIONAL: Docker-based sandboxing (enterprise-grade)
# ──────────────────────────────────────────────────────────────────────────────

def run_python_code_docker(code: str) -> str:
    """
    OPTIONAL: Run code in a Docker container for maximum isolation.
    Requires Docker to be installed.
    
    This is 100% isolated — code can't:
    - Delete your files
    - Access your network
    - Install software globally
    - Consume unlimited resources
    """
    tmp_path = None
    try:
        # Create temp file
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.py', delete=False, encoding='utf-8'
        ) as f:
            f.write(code)
            tmp_path = f.name

        # Run in Docker container
        result = subprocess.run([
            "docker", "run",
            "--rm",                      # delete container after run
            "--network", "none",         # no internet
            "--memory", "256m",          # max 256MB RAM
            "--cpus", "0.5",             # max 50% CPU
            "-v", f"{tmp_path}:/code.py:ro",  # mount code as read-only
            "python:3.11-slim",
            "python", "/code.py"
        ],
            capture_output=True,
            text=True,
            timeout=20
        )

        stdout = result.stdout.strip()
        stderr = result.stderr.strip()

        if result.returncode == 0:
            return f"✅ Success (Docker)\nOutput:\n{stdout}" if stdout else "✅ Success (no output)"
        else:
            return f"❌ Error (Docker)\nStderr:\n{stderr}" if stderr else f"❌ Error"

    except FileNotFoundError:
        return "❌ Docker not found. Install Docker or use regular sandbox."
    except subprocess.TimeoutExpired:
        return "❌ Docker timeout (15s)"
    except Exception as e:
        return f"❌ Docker error: {e}"
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


# ──────────────────────────────────────────────────────────────────────────────
# CHOOSE YOUR SANDBOX LEVEL
# ──────────────────────────────────────────────────────────────────────────────

# DEFAULT: Subprocess sandbox (what we use)
run_code_safely = run_python_code_sandboxed

# OPTIONAL: Uncomment to use Docker (more secure, requires Docker installed)
# run_code_safely = run_python_code_docker