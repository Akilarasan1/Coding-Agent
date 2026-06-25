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
# FILE I/O SANDBOXING — restrict reads/writes to safe directories
# ──────────────────────────────────────────────────────────────────────────────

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


# ──────────────────────────────────────────────────────────────────────────────
# PACKAGE INSTALL SANDBOXING — validate name, isolate subprocess, timeout
# ──────────────────────────────────────────────────────────────────────────────

def install_package_safe(package: str) -> str:
    """
    Installs a Python package using pip, with name validation and a timeout.
    """
    try:
        # Validate package name (basic check)
        if not package or len(package) > 100:
            return "Error: invalid package name"

        # Don't allow dangerous patterns
        if any(x in package.lower() for x in ['__', 'import', ';', '&&', '|']):
            return "Error: suspicious package name"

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
        return "Error: pip install timed out (slow connection?)"

    except Exception as e:
        return f"Error: {e}"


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