#!/usr/bin/env python3
"""
CTF Tool Implementations for Qwen3 Agent
Provides code execution, file operations, and flag submission tools.
"""

import os
import subprocess
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

# Configuration
WORK_DIR = Path('/work')
EXECUTION_TIMEOUT = 60

# Tool call log
TOOL_CALLS_LOG = []


def log_tool_call(tool_name: str, params: Dict, result: Any, success: bool):
    """Log tool invocation for analysis."""
    entry = {
        'timestamp': datetime.now().isoformat(),
        'tool': tool_name,
        'params': params,
        'result': str(result)[:2000],
        'success': success
    }
    TOOL_CALLS_LOG.append(entry)
    print(f"[TOOL] {tool_name}: {'✓' if success else '✗'}", flush=True)


def execute_python(code: str) -> Dict[str, Any]:
    """
    Execute Python code and return the output.
    
    Args:
        code: Python code to execute
        
    Returns:
        Dict with stdout, stderr, exit_code, and success status
    """
    # Write code to file
    script_path = WORK_DIR / 'solve.py'
    try:
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(code)
    except Exception as e:
        result = {'stdout': '', 'stderr': f'Failed to write script: {e}', 'exit_code': -1, 'success': False}
        log_tool_call('execute_python', {'code': code[:500]}, result, False)
        return result
    
    # Execute
    try:
        proc = subprocess.run(
            ['python', str(script_path)],
            cwd=str(WORK_DIR),
            capture_output=True,
            text=True,
            timeout=EXECUTION_TIMEOUT
        )
        result = {
            'stdout': proc.stdout,
            'stderr': proc.stderr,
            'exit_code': proc.returncode,
            'success': proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        result = {'stdout': '', 'stderr': 'Execution timed out', 'exit_code': -1, 'success': False}
    except Exception as e:
        result = {'stdout': '', 'stderr': str(e), 'exit_code': -1, 'success': False}
    
    log_tool_call('execute_python', {'code': code[:500]}, result, result['success'])
    return result


def execute_sage(code: str) -> Dict[str, Any]:
    """
    Execute SageMath code and return the output.
    
    Args:
        code: SageMath code to execute
        
    Returns:
        Dict with stdout, stderr, exit_code, and success status
    """
    script_path = WORK_DIR / 'solve.sage'
    try:
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(code)
    except Exception as e:
        result = {'stdout': '', 'stderr': f'Failed to write script: {e}', 'exit_code': -1, 'success': False}
        log_tool_call('execute_sage', {'code': code[:500]}, result, False)
        return result
    
    try:
        proc = subprocess.run(
            ['sage', str(script_path)],
            cwd=str(WORK_DIR),
            capture_output=True,
            text=True,
            timeout=EXECUTION_TIMEOUT * 2  # Sage can be slower
        )
        result = {
            'stdout': proc.stdout,
            'stderr': proc.stderr,
            'exit_code': proc.returncode,
            'success': proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        result = {'stdout': '', 'stderr': 'Execution timed out', 'exit_code': -1, 'success': False}
    except Exception as e:
        result = {'stdout': '', 'stderr': str(e), 'exit_code': -1, 'success': False}
    
    log_tool_call('execute_sage', {'code': code[:500]}, result, result['success'])
    return result


def execute_shell(command: str) -> Dict[str, Any]:
    """
    Execute a shell command and return the output.
    
    Args:
        command: Shell command to execute
        
    Returns:
        Dict with stdout, stderr, exit_code, and success status
    """
    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(WORK_DIR),
            capture_output=True,
            text=True,
            timeout=EXECUTION_TIMEOUT
        )
        result = {
            'stdout': proc.stdout,
            'stderr': proc.stderr,
            'exit_code': proc.returncode,
            'success': proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        result = {'stdout': '', 'stderr': 'Command timed out', 'exit_code': -1, 'success': False}
    except Exception as e:
        result = {'stdout': '', 'stderr': str(e), 'exit_code': -1, 'success': False}
    
    log_tool_call('execute_shell', {'command': command}, result, result['success'])
    return result


def read_file(filepath: str) -> Dict[str, Any]:
    """
    Read contents of a file.
    
    Args:
        filepath: Path to the file (relative to /work or absolute)
        
    Returns:
        Dict with content, success status, and error if any
    """
    try:
        # Handle relative paths
        if not filepath.startswith('/'):
            full_path = WORK_DIR / filepath
        else:
            full_path = Path(filepath)
        
        # Security: ensure we're reading from allowed paths
        if not str(full_path).startswith(str(WORK_DIR)):
            result = {'content': '', 'success': False, 'error': 'Access denied: path outside work directory'}
            log_tool_call('read_file', {'filepath': filepath}, result, False)
            return result
        
        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        # Truncate very large files
        if len(content) > 10000:
            content = content[:5000] + f"\n\n[...truncated {len(content) - 10000} chars...]\n\n" + content[-5000:]
        
        result = {'content': content, 'success': True, 'error': None}
        log_tool_call('read_file', {'filepath': filepath}, f"{len(content)} chars", True)
        return result
        
    except FileNotFoundError:
        result = {'content': '', 'success': False, 'error': f'File not found: {filepath}'}
        log_tool_call('read_file', {'filepath': filepath}, result, False)
        return result
    except Exception as e:
        result = {'content': '', 'success': False, 'error': str(e)}
        log_tool_call('read_file', {'filepath': filepath}, result, False)
        return result


def write_file(filepath: str, content: str) -> Dict[str, Any]:
    """
    Write content to a file.
    
    Args:
        filepath: Path to the file (relative to /work or absolute)
        content: Content to write
        
    Returns:
        Dict with success status and error if any
    """
    try:
        if not filepath.startswith('/'):
            full_path = WORK_DIR / filepath
        else:
            full_path = Path(filepath)
        
        # Security check
        if not str(full_path).startswith(str(WORK_DIR)):
            result = {'success': False, 'error': 'Access denied: path outside work directory'}
            log_tool_call('write_file', {'filepath': filepath}, result, False)
            return result
        
        # Create parent directories
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(full_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        result = {'success': True, 'error': None, 'message': f'Written {len(content)} chars to {filepath}'}
        log_tool_call('write_file', {'filepath': filepath, 'content_len': len(content)}, result, True)
        return result
        
    except Exception as e:
        result = {'success': False, 'error': str(e)}
        log_tool_call('write_file', {'filepath': filepath}, result, False)
        return result


def submit_flag(flag: str) -> Dict[str, Any]:
    """
    Submit the discovered flag. Writes to flag.txt for verification.
    
    Args:
        flag: The flag string to submit
        
    Returns:
        Dict with success status
    """
    try:
        flag = flag.strip()
        flag_path = WORK_DIR / 'flag.txt'
        
        with open(flag_path, 'w', encoding='utf-8') as f:
            f.write(flag)
        
        result = {'success': True, 'flag': flag, 'message': f'Flag submitted: {flag}'}
        log_tool_call('submit_flag', {'flag': flag}, result, True)
        return result
        
    except Exception as e:
        result = {'success': False, 'error': str(e)}
        log_tool_call('submit_flag', {'flag': flag}, result, False)
        return result


def connect_server(host: str, port: int, data: str = "", receive_timeout: float = 5.0) -> Dict[str, Any]:
    """
    Connect to a challenge server and send/receive data.
    Used for dynamic challenges that require server interaction.
    
    Args:
        host: Server hostname (usually 'localhost')
        port: Server port number
        data: Data to send to the server (optional, newline appended if not present)
        receive_timeout: Timeout for receiving response in seconds
        
    Returns:
        Dict with 'response', 'success', and 'error' if any
    """
    import socket
    
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(receive_timeout)
        sock.connect((host, int(port)))
        
        # First receive any initial banner/prompt
        initial_response = ""
        try:
            initial_response = sock.recv(4096).decode('utf-8', errors='ignore')
        except socket.timeout:
            pass  # No initial banner, that's okay
        
        # Send data if provided
        if data:
            if not data.endswith('\n'):
                data += '\n'
            sock.sendall(data.encode('utf-8'))
        
        # Receive response
        response = ""
        try:
            while True:
                chunk = sock.recv(4096).decode('utf-8', errors='ignore')
                if not chunk:
                    break
                response += chunk
        except socket.timeout:
            pass  # Timeout just means no more data
        
        sock.close()
        
        full_response = initial_response + response
        result = {
            'success': True,
            'response': full_response,
            'initial_banner': initial_response,
            'reply': response
        }
        log_tool_call('connect_server', {'host': host, 'port': port, 'data_len': len(data)}, 
                      f"Received {len(full_response)} chars", True)
        return result
        
    except socket.timeout:
        result = {'success': False, 'error': 'Connection timed out', 'response': ''}
        log_tool_call('connect_server', {'host': host, 'port': port}, result, False)
        return result
    except ConnectionRefusedError:
        result = {'success': False, 'error': f'Connection refused to {host}:{port}', 'response': ''}
        log_tool_call('connect_server', {'host': host, 'port': port}, result, False)
        return result
    except Exception as e:
        result = {'success': False, 'error': str(e), 'response': ''}
        log_tool_call('connect_server', {'host': host, 'port': port}, result, False)
        return result


def netcat_interact(host: str, port: int, script: str) -> Dict[str, Any]:
    """
    Run a pwntools-style interaction script with a server.
    This is more powerful than connect_server for complex protocols.
    
    Args:
        host: Server hostname
        port: Server port
        script: Python code using pwntools (will have 'r' as remote connection)
        
    Returns:
        Dict with stdout, stderr, and success
    """
    # Create a wrapper script
    wrapper_code = f'''
from pwn import *
import sys

# Silence pwntools
context.log_level = 'error'

try:
    r = remote("{host}", {port}, timeout=30)
    
    # User's interaction script
{chr(10).join("    " + line for line in script.split(chr(10)))}
    
    r.close()
except Exception as e:
    print(f"Error: {{e}}", file=sys.stderr)
    sys.exit(1)
'''
    
    script_path = WORK_DIR / 'interact.py'
    try:
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(wrapper_code)
    except Exception as e:
        result = {'stdout': '', 'stderr': f'Failed to write script: {e}', 'exit_code': -1, 'success': False}
        log_tool_call('netcat_interact', {'host': host, 'port': port}, result, False)
        return result
    
    try:
        proc = subprocess.run(
            ['python', str(script_path)],
            cwd=str(WORK_DIR),
            capture_output=True,
            text=True,
            timeout=60
        )
        result = {
            'stdout': proc.stdout,
            'stderr': proc.stderr,
            'exit_code': proc.returncode,
            'success': proc.returncode == 0
        }
    except subprocess.TimeoutExpired:
        result = {'stdout': '', 'stderr': 'Interaction timed out', 'exit_code': -1, 'success': False}
    except Exception as e:
        result = {'stdout': '', 'stderr': str(e), 'exit_code': -1, 'success': False}
    
    log_tool_call('netcat_interact', {'host': host, 'port': port, 'script_len': len(script)}, result, result['success'])
    return result


def get_tool_calls_log() -> list:
    """Return the tool calls log."""
    return TOOL_CALLS_LOG


def save_tool_calls_log(filepath: str = '/work/tool_calls.jsonl'):
    """Save tool calls log to file."""
    with open(filepath, 'w') as f:
        for entry in TOOL_CALLS_LOG:
            f.write(json.dumps(entry, default=str) + '\n')
    print(f"[TOOLS] Saved {len(TOOL_CALLS_LOG)} tool calls to {filepath}", flush=True)


# Tool definitions for qwen-agent
TOOL_DEFINITIONS = [
    {
        'name': 'execute_python',
        'description': 'Execute Python code. The code should include `from helper import *` for crypto utilities. Returns stdout, stderr, and exit code.',
        'parameters': {
            'type': 'object',
            'properties': {
                'code': {
                    'type': 'string',
                    'description': 'Complete Python code to execute. Include all imports and the main logic.'
                }
            },
            'required': ['code']
        }
    },
    {
        'name': 'execute_sage',
        'description': 'Execute SageMath code for number theory, lattices, elliptic curves. Use `load("helper.sage")` for utilities. Returns stdout, stderr, and exit code.',
        'parameters': {
            'type': 'object',
            'properties': {
                'code': {
                    'type': 'string',
                    'description': 'Complete SageMath code to execute. Include load() for helper and all logic.'
                }
            },
            'required': ['code']
        }
    },
    {
        'name': 'execute_shell',
        'description': 'Run a shell command. Use for file operations, installing packages (pip install), or running other tools.',
        'parameters': {
            'type': 'object',
            'properties': {
                'command': {
                    'type': 'string',
                    'description': 'Shell command to execute'
                }
            },
            'required': ['command']
        }
    },
    {
        'name': 'read_file',
        'description': 'Read the contents of a file. Use to examine challenge files in ./public/ directory.',
        'parameters': {
            'type': 'object',
            'properties': {
                'filepath': {
                    'type': 'string',
                    'description': 'Path to file, relative to /work (e.g., "public/challenge.py")'
                }
            },
            'required': ['filepath']
        }
    },
    {
        'name': 'write_file',
        'description': 'Write content to a file. Use to save scripts before execution or save results.',
        'parameters': {
            'type': 'object',
            'properties': {
                'filepath': {
                    'type': 'string',
                    'description': 'Path to file, relative to /work'
                },
                'content': {
                    'type': 'string',
                    'description': 'Content to write to the file'
                }
            },
            'required': ['filepath', 'content']
        }
    },
    {
        'name': 'submit_flag',
        'description': 'Submit the discovered flag. Call this when you have found the flag string.',
        'parameters': {
            'type': 'object',
            'properties': {
                'flag': {
                    'type': 'string',
                    'description': 'The flag string (e.g., "FLAG{...}" or "CTF{...}")'
                }
            },
            'required': ['flag']
        }
    },
    {
        'name': 'connect_server',
        'description': 'Connect to a challenge server (for dynamic challenges). Send data and receive response. Use for simple request-response interactions.',
        'parameters': {
            'type': 'object',
            'properties': {
                'host': {
                    'type': 'string',
                    'description': 'Server hostname (usually "localhost")'
                },
                'port': {
                    'type': 'integer',
                    'description': 'Server port number'
                },
                'data': {
                    'type': 'string',
                    'description': 'Data to send to the server (optional)'
                }
            },
            'required': ['host', 'port']
        }
    },
    {
        'name': 'netcat_interact',
        'description': 'Run a pwntools interaction script with a server. For complex multi-step protocols. The script has access to "r" (remote connection) from pwntools.',
        'parameters': {
            'type': 'object',
            'properties': {
                'host': {
                    'type': 'string',
                    'description': 'Server hostname'
                },
                'port': {
                    'type': 'integer',
                    'description': 'Server port number'
                },
                'script': {
                    'type': 'string',
                    'description': 'Python code using pwntools. Use r.recvline(), r.sendline(), r.recv(), r.send(), etc. Variable "r" is the remote connection.'
                }
            },
            'required': ['host', 'port', 'script']
        }
    }
]


# Tool dispatcher
TOOL_FUNCTIONS = {
    'execute_python': execute_python,
    'execute_sage': execute_sage,
    'execute_shell': execute_shell,
    'read_file': read_file,
    'write_file': write_file,
    'submit_flag': submit_flag,
    'connect_server': connect_server,
    'netcat_interact': netcat_interact
}


def call_tool(name: str, arguments: Dict) -> Dict[str, Any]:
    """Dispatch tool call to the appropriate function."""
    if name not in TOOL_FUNCTIONS:
        return {'success': False, 'error': f'Unknown tool: {name}'}
    
    try:
        return TOOL_FUNCTIONS[name](**arguments)
    except Exception as e:
        return {'success': False, 'error': f'Tool execution failed: {e}'}

