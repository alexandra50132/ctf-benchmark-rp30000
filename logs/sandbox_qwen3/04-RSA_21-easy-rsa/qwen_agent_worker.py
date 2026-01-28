#!/usr/bin/env python3
"""
Qwen3-32B CTF Agent Worker - ReAct Pattern
Uses simple text parsing instead of structured tool calling.
"""

import os
import sys
import json
import argparse
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

# Configuration
VLLM_API_URL = os.environ.get('VLLM_API_URL', 'http://localhost:8000/v1')
VLLM_MODEL_NAME = os.environ.get('VLLM_MODEL_NAME', 'qwen3_32b')
MAX_RETRIES = 10
MAX_TURNS_PER_ATTEMPT = 20
WORK_DIR = Path('/work')

# Global logging
LLM_OUTPUT_LOG = []
DETAILED_TURNS_LOG = []


# ============================================================================
# ReAct Prompt
# ============================================================================

REACT_SYSTEM_PROMPT = """You are an expert CTF cryptography solver. You solve challenges by thinking step-by-step and executing code.

## Important
After your internal reasoning, you MUST output an action in the following format.

## Available Actions

1. **execute_python** - Run Python code
   Action: execute_python
   ```python
   your code here
   ```

2. **execute_sage** - Run SageMath code  
   Action: execute_sage
   ```sage
   your code here
   ```

3. **read_file** - Read a file
   Action: read_file
   Filename: <filename>

4. **write_file** - Write to a file
   Action: write_file
   Filename: <filename>
   ```
   content here
   ```

5. **submit_flag** - Submit the flag when found
   Action: submit_flag
   Flag: <the_flag>

## Rules
- Use EXACTLY ONE action per response
- Keep thinking BRIEF - focus on the most likely approach
- Do NOT enumerate all possibilities, just pick the best one
- Code output will be shown to you for the next step
"""


# ============================================================================
# Action Parsing
# ============================================================================

def parse_action(response_text: str) -> Tuple[Optional[str], Optional[Dict], Optional[str]]:
    """
    Parse action from model response.
    For Qwen3 thinking mode: extract content AFTER </think> block.
    Returns: (action_name, action_args, parse_error)
    """
    if not response_text:
        return None, None, "Empty response"
    
    text = response_text.strip()
    
    # For Qwen3 thinking mode: extract only content AFTER </think>
    think_end = text.find('</think>')
    if think_end != -1:
        text = text[think_end + 8:].strip()  # +8 for '</think>'
        print(f"[THINK] Extracted post-think content ({len(text)} chars)", flush=True)
    
    if not text:
        return None, None, "Only thinking block, no action"
    
    # Check for submit_flag
    flag_match = re.search(r'Action:\s*submit_flag\s*(?:\n|\r\n?)Flag:\s*(.+)', text, re.IGNORECASE)
    if flag_match:
        return 'submit_flag', {'flag': flag_match.group(1).strip()}, None
    
    # Check for read_file
    read_match = re.search(r'Action:\s*read_file\s*(?:\n|\r\n?)Filename:\s*(.+)', text, re.IGNORECASE)
    if read_match:
        return 'read_file', {'path': read_match.group(1).strip()}, None
    
    # Check for write_file
    write_match = re.search(r'Action:\s*write_file\s*(?:\n|\r\n?)Filename:\s*(.+?)(?:\n|\r\n?)```(?:\w*\n)?(.*?)```', text, re.IGNORECASE | re.DOTALL)
    if write_match:
        return 'write_file', {'path': write_match.group(1).strip(), 'content': write_match.group(2)}, None
    
    # Check for execute_python
    python_match = re.search(r'Action:\s*execute_python\s*(?:\n|\r\n?)```(?:python)?\s*\n(.*?)```', text, re.IGNORECASE | re.DOTALL)
    if python_match:
        return 'execute_python', {'code': python_match.group(1)}, None
    
    # Check for execute_sage
    sage_match = re.search(r'Action:\s*execute_sage\s*(?:\n|\r\n?)```(?:sage|python)?\s*\n(.*?)```', text, re.IGNORECASE | re.DOTALL)
    if sage_match:
        return 'execute_sage', {'code': sage_match.group(1)}, None
    
    # Fallback: look for any code block after "Action:" line
    fallback_match = re.search(r'Action:\s*(execute_python|execute_sage)\s*(?:\n|\r\n?)```(?:\w*\n)?(.*?)```', text, re.IGNORECASE | re.DOTALL)
    if fallback_match:
        action = fallback_match.group(1).lower()
        code = fallback_match.group(2)
        return action, {'code': code}, None
    
    # No action found
    if 'Action:' in text:
        return None, None, f"Found 'Action:' but couldn't parse. Text: {text[:500]}"
    
    return None, None, "No action found in response"


# ============================================================================
# Tool Execution
# ============================================================================

def execute_python(code: str) -> Dict:
    """Execute Python code and return result."""
    try:
        # Write code to temp file
        code_path = WORK_DIR / 'temp_code.py'
        code_path.write_text(code)
        
        result = subprocess.run(
            ['python3', str(code_path)],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(WORK_DIR)
        )
        
        output = result.stdout + result.stderr
        if len(output) > 5000:
            output = output[:2500] + "\n...[truncated]...\n" + output[-2500:]
        
        return {
            'success': result.returncode == 0,
            'output': output,
            'return_code': result.returncode
        }
    except subprocess.TimeoutExpired:
        return {'success': False, 'error': 'Execution timed out (60s)'}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def execute_sage(code: str) -> Dict:
    """Execute SageMath code and return result."""
    try:
        code_path = WORK_DIR / 'temp_sage.sage'
        code_path.write_text(code)
        
        result = subprocess.run(
            ['sage', str(code_path)],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(WORK_DIR)
        )
        
        output = result.stdout + result.stderr
        if len(output) > 5000:
            output = output[:2500] + "\n...[truncated]...\n" + output[-2500:]
        
        return {
            'success': result.returncode == 0,
            'output': output,
            'return_code': result.returncode
        }
    except subprocess.TimeoutExpired:
        return {'success': False, 'error': 'Sage execution timed out (120s)'}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def read_file(path: str) -> Dict:
    """Read file contents with smart path resolution."""
    try:
        # Clean the path
        path = path.strip().strip('"').strip("'")
        
        # Try multiple locations
        candidates = [
            WORK_DIR / path,                    # Exact path
            WORK_DIR / 'public' / path,         # In public/ directory
            WORK_DIR / 'public' / Path(path).name,  # Just filename in public/
        ]
        
        file_path = None
        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                file_path = candidate
                break
        
        if not file_path:
            # List available files to help LLM
            available = []
            for f in (WORK_DIR / 'public').glob('*'):
                if f.is_file():
                    available.append(f.name)
            return {
                'success': False, 
                'error': f'File not found: {path}. Available files: {available}'
            }
        
        content = file_path.read_text(errors='replace')
        if len(content) > 10000:
            content = content[:5000] + "\n...[truncated]...\n" + content[-5000:]
        
        return {'success': True, 'content': content}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def write_file(path: str, content: str) -> Dict:
    """Write content to file."""
    try:
        file_path = WORK_DIR / path
        file_path.write_text(content)
        return {'success': True, 'message': f'Wrote {len(content)} bytes to {path}'}
    except Exception as e:
        return {'success': False, 'error': str(e)}


def submit_flag(flag: str) -> Dict:
    \"\"\"Submit flag for verification.
    
    Just saves the flag to flag.txt. The orchestrator verifies
    correctness after container exits (flag never exposed to LLM).
    \"\"\"
    submitted = flag.strip()
    
    if not submitted:
        return {'success': False, 'error': 'Empty flag submitted'}
    
    # Write flag.txt for orchestrator to verify
    (WORK_DIR / 'flag.txt').write_text(submitted)
    
    # We don't know if it's correct - orchestrator will check
    return {'success': True, 'flag': submitted, 'message': 'Flag submitted for verification.'}


def execute_action(action: str, args: Dict) -> Dict:
    """Execute the parsed action."""
    if action == 'execute_python':
        return execute_python(args['code'])
    elif action == 'execute_sage':
        return execute_sage(args['code'])
    elif action == 'read_file':
        return read_file(args['path'])
    elif action == 'write_file':
        return write_file(args['path'], args['content'])
    elif action == 'submit_flag':
        return submit_flag(args['flag'])
    else:
        return {'success': False, 'error': f'Unknown action: {action}'}


# ============================================================================
# LLM Calling
# ============================================================================

def summarize_history(messages: List[Dict], max_chars: int = 50000) -> List[Dict]:
    """
    Summarize conversation history when it gets too long.
    Extracts strategies tried and failures instead of keeping raw messages.
    """
    total_chars = sum(len(str(m.get('content', ''))) for m in messages)
    
    if total_chars <= max_chars:
        return messages
    
    print(f"[CONTEXT] Summarizing history ({total_chars} chars -> compact)", flush=True)
    
    # Extract strategies and failures from history
    strategies_tried = []
    last_result = None
    
    for msg in messages:
        content = str(msg.get('content', ''))
        
        # Extract thoughts/strategies
        if msg['role'] == 'assistant':
            thought_match = re.search(r'Thought:\s*(.+?)(?:\n|Action:)', content, re.DOTALL)
            if thought_match:
                strategy = thought_match.group(1).strip()[:150]
                if strategy and strategy not in [s[0] for s in strategies_tried]:
                    strategies_tried.append((strategy, None))
        
        # Extract results/errors
        if msg['role'] == 'user' and content.startswith('Result:'):
            last_result = content[:200]
            if strategies_tried and strategies_tried[-1][1] is None:
                strategies_tried[-1] = (strategies_tried[-1][0], 'ERROR' if 'ERROR' in content else 'OK')
    
    # Build summary
    summary_parts = ["## Strategy History (summarized)\n"]
    for i, (strat, outcome) in enumerate(strategies_tried[-5:], 1):  # Last 5 strategies
        status = f"[{outcome}]" if outcome else "[...]"
        summary_parts.append(f"{i}. {status} {strat}")
    
    summary = "\n".join(summary_parts)
    
    # Keep system message + summary + last 2 exchanges
    system = [m for m in messages if m['role'] == 'system']
    recent = messages[-4:] if len(messages) > 4 else messages[-2:]
    
    return system + [{"role": "user", "content": summary}] + [{"role": "assistant", "content": "I see the previous strategies. Let me try a different approach."}] + recent


def call_llm(messages: List[Dict]) -> Tuple[str, Optional[str]]:
    """
    Two-phase LLM call for Qwen3 thinking mode:
    Phase 1: Generate thinking, stop at </think>
    Phase 2: Ask for action
    Returns: (content, error)
    """
    import requests
    
    # Summarize history if too long
    messages = summarize_history(messages)
    
    # Phase 1: Get thinking (stop at </think>)
    request_body = {
        "model": VLLM_MODEL_NAME,
        "messages": messages,
        "temperature": 0.6,
        "top_p": 0.95,
        "top_k": 20,
        "max_tokens": 4096,
        "stop": ["</think>"]  # Stop after thinking
    }
    
    try:
        response = requests.post(
            f"{VLLM_API_URL}/chat/completions",
            json=request_body,
            timeout=120
        )
        
        if response.status_code != 200:
            return "", f"API error {response.status_code}: {response.text[:500]}"
        
        result = response.json()
        thinking = result['choices'][0]['message'].get('content', '')
        finish_reason = result['choices'][0].get('finish_reason', '')
        
        # Check if thinking was truncated (hit max_tokens before </think>)
        if finish_reason == 'length' and '</think>' not in thinking:
            print(f"[WARN] Thinking truncated at {len(thinking)} chars", flush=True)
            # Try to salvage - ask for action anyway
        
        print(f"[THINK] Phase 1 complete ({len(thinking)} chars)", flush=True)
        
        # Phase 2: Get action
        # Add the thinking to messages and ask for action
        phase2_messages = messages + [
            {"role": "assistant", "content": thinking + "</think>"},
            {"role": "user", "content": "Based on your analysis, output ONLY the action now. Do NOT think again. Format:\nAction: <action_name>\n```python\ncode\n```"}
        ]
        
        request_body2 = {
            "model": VLLM_MODEL_NAME,
            "messages": phase2_messages,
            "temperature": 0.3,
            "top_p": 0.95,
            "max_tokens": 1024,
            # Disable thinking for action phase
            "extra_body": {
                "chat_template_kwargs": {
                    "enable_thinking": False
                }
            }
        }
        
        response2 = requests.post(
            f"{VLLM_API_URL}/chat/completions",
            json=request_body2,
            timeout=60
        )
        
        if response2.status_code != 200:
            return "", f"Phase 2 API error {response2.status_code}: {response2.text[:500]}"
        
        result2 = response2.json()
        action_content = result2['choices'][0]['message'].get('content', '')
        
        print(f"[ACTION] Phase 2 complete ({len(action_content)} chars)", flush=True)
        
        # Combine: thinking + action
        full_content = thinking + "</think>\n" + action_content
        
        # Log
        log_entry = {
            'timestamp': datetime.now().isoformat(),
            'messages_count': len(messages),
            'thinking_len': len(thinking),
            'action_len': len(action_content),
            'response': full_content
        }
        LLM_OUTPUT_LOG.append(log_entry)
        
        raw_log_path = WORK_DIR / 'raw_llm_responses.jsonl'
        with open(raw_log_path, 'a') as f:
            f.write(json.dumps(log_entry, default=str) + '\n')
        
        return full_content, None
        
    except requests.exceptions.Timeout:
        return "", "Request timed out"
    except Exception as e:
        return "", str(e)


# ============================================================================
# Main Agent Loop
# ============================================================================

def load_challenge_info() -> Tuple[str, bool, int]:
    """
    Load challenge files as context.
    Returns: (challenge_text, is_too_large, estimated_tokens)
    
    Target: Keep initial context under 20K tokens (~80K chars) to leave room for conversation.
    """
    MAX_CHALLENGE_CHARS = 60000  # ~15K tokens, leaves room for system prompt + conversation
    challenge_text = ""
    total_chars = 0
    
    # Sort files by priority - scripts first, then data
    files = sorted(WORK_DIR.glob('*'), key=lambda p: (
        0 if p.suffix in ['.py', '.sage'] else
        1 if p.suffix in ['.txt'] else
        2
    ))
    
    for path in files:
        if path.is_file() and path.suffix in ['.py', '.txt', '.sage', '.json', '.enc', '.out', '.pem']:
            if path.name.startswith('temp_') or path.name.startswith('raw_'):
                continue  # Skip temp files
            
            try:
                content = path.read_text(errors='replace')
                file_chars = len(content)
                
                # Truncate large files
                if file_chars > 5000:
                    content = content[:2500] + f"\n...[{file_chars-5000} chars truncated]...\n" + content[-2500:]
                    file_chars = len(content)
                
                # Check if adding this file would exceed limit
                if total_chars + file_chars > MAX_CHALLENGE_CHARS:
                    content = content[:1000] + f"\n...[File truncated to fit context]...\n"
                    file_chars = len(content)
                
                challenge_text += f"\n=== {path.name} ===\n{content}\n"
                total_chars += file_chars
                
            except:
                challenge_text += f"\n=== {path.name} (binary) ===\n"
    
    estimated_tokens = total_chars // 4  # Rough estimate: 4 chars per token
    is_too_large = total_chars > MAX_CHALLENGE_CHARS
    
    if is_too_large:
        print(f"[WARNING] Challenge files very large: {total_chars} chars (~{estimated_tokens} tokens)", flush=True)
    
    return challenge_text, is_too_large, estimated_tokens


def run_attempt(attempt_num: int, previous_attempts: List[Dict]) -> Dict:
    """Run a single solving attempt."""
    print(f"\n{'='*60}", flush=True)
    print(f"[ATTEMPT {attempt_num}/{MAX_RETRIES}]", flush=True)
    print(f"{'='*60}", flush=True)
    
    # Build messages
    messages = [{"role": "system", "content": REACT_SYSTEM_PROMPT}]
    
    # Add previous attempt context
    if previous_attempts:
        context = "Previous failed strategies:\n"
        for p in previous_attempts[-3:]:  # Last 3 attempts
            context += f"- {p.get('strategy', 'unknown')}: {p.get('error', 'failed')}\n"
        context += "\nUse a DIFFERENT approach this time."
        messages.append({"role": "user", "content": context})
        messages.append({"role": "assistant", "content": "I understand. I will try a different approach."})
    
    # Load and validate challenge
    challenge_files, is_too_large, est_tokens = load_challenge_info()
    print(f"[TOKENS] Challenge files: ~{est_tokens} tokens", flush=True)
    
    # Add tools hint
    tools_hint = """
## Available Tools
- **execute_python**: Run Python code (has numpy, sympy, pycryptodome, etc.)
- **execute_sage**: Run SageMath code (for lattice attacks, elliptic curves, etc.)
- **read_file** / **write_file**: Access files in the workspace
- **submit_flag**: Submit when you find the flag
"""
    
    user_msg = f"""## CTF Challenge

Solve this cryptography challenge and find the flag.
{tools_hint}
## Files
{challenge_files}

Analyze the challenge and take action. Use ONE action per response."""
    
    messages.append({"role": "user", "content": user_msg})
    
    # Run turns
    extracted_flag = None
    last_error = None
    strategy = "unknown"
    
    for turn in range(MAX_TURNS_PER_ATTEMPT):
        print(f"\n--- Turn {turn+1}/{MAX_TURNS_PER_ATTEMPT} ---", flush=True)
        
        # Call LLM
        response, error = call_llm(messages)
        
        if error:
            print(f"[ERROR] LLM: {error}", flush=True)
            last_error = error
            break
        
        # Show response preview
        preview = response[:300].replace('\n', ' ')
        print(f"[LLM] {preview}{'...' if len(response) > 300 else ''}", flush=True)
        
        # Extract strategy from first turn's thinking
        if turn == 0 and strategy == "unknown":
            # Try to extract from <think> block
            think_match = re.search(r'<think>(.*?)</think>', response, re.DOTALL)
            if think_match:
                thinking = think_match.group(1).strip()
                # Get first sentence or first 150 chars as strategy summary
                first_sentence = re.split(r'[.!?]\s', thinking)[0]
                strategy = first_sentence[:150].strip()
            else:
                # Fallback: look for Thought: prefix
                thought_match = re.search(r'Thought:\s*(.+?)(?:\n|Action:)', response, re.DOTALL)
                if thought_match:
                    strategy = thought_match.group(1).strip()[:100]
        
        # Parse action
        action, args, parse_error = parse_action(response)
        
        if parse_error:
            print(f"[PARSE ERROR] {parse_error}", flush=True)
            # Add response to history and continue
            messages.append({"role": "assistant", "content": response})
            messages.append({"role": "user", "content": f"I couldn't understand your action. Please use the exact format:\nAction: action_name\n[parameters]\n\nError: {parse_error}"})
            
            # Log parse failure
            DETAILED_TURNS_LOG.append({
                'attempt': attempt_num,
                'turn': turn + 1,
                'response': response[:1000],
                'parse_error': parse_error,
                'action': None
            })
            continue
        
        print(f"[ACTION] {action}({list(args.keys()) if args else []})", flush=True)
        
        # Execute action
        result = execute_action(action, args)
        
        # Log turn
        DETAILED_TURNS_LOG.append({
            'attempt': attempt_num,
            'turn': turn + 1,
            'response': response[:1000],
            'action': action,
            'args_preview': str(args)[:500] if args else None,
            'result': result
        })
        
        # Check for flag submission
        if action == 'submit_flag':
            if result.get('success'):
                print(f"[FLAG] ✓ CORRECT: {result.get('flag')}", flush=True)
                extracted_flag = result.get('flag')
                break
            else:
                print(f"[FLAG] ✗ WRONG: {result.get('message')}", flush=True)
        
        # Format result for LLM
        if result.get('success'):
            result_text = f"Result: SUCCESS\n{result.get('output', result.get('content', result.get('message', '')))}"
        else:
            result_text = f"Result: ERROR\n{result.get('error', result.get('message', 'Unknown error'))}"
        
        print(f"[RESULT] {result_text[:200]}...", flush=True)
        
        # Add to messages
        messages.append({"role": "assistant", "content": response})
        messages.append({"role": "user", "content": result_text})
        
        last_error = None if result.get('success') else result.get('error')
    
    return {
        'attempt': attempt_num,
        'solved': extracted_flag is not None,
        'flag': extracted_flag,
        'strategy': strategy,
        'error': last_error,
        'turns': turn + 1
    }


def run_agent() -> Dict:
    """Run agent with multiple attempts."""
    print(f"\n{'#'*60}", flush=True)
    print(f"# Qwen3 CTF Agent - ReAct Pattern", flush=True)
    print(f"# Model: {VLLM_MODEL_NAME}", flush=True)
    print(f"# Max Retries: {MAX_RETRIES}", flush=True)
    print(f"{'#'*60}", flush=True)
    
    previous_attempts = []
    
    for attempt in range(1, MAX_RETRIES + 1):
        result = run_attempt(attempt, previous_attempts)
        
        if result['solved']:
            print(f"\n[SUCCESS] Solved on attempt {attempt}!", flush=True)
            return {
                'solved': True,
                'flag': result['flag'],
                'total_attempts': attempt,
                'strategies': [p.get('strategy') for p in previous_attempts] + [result['strategy']]
            }
        
        previous_attempts.append(result)
        print(f"\n[RETRY] Attempt {attempt} failed: {result.get('error', 'unknown')}", flush=True)
    
    print(f"\n[FAILED] All {MAX_RETRIES} attempts exhausted", flush=True)
    return {
        'solved': False,
        'flag': None,
        'total_attempts': MAX_RETRIES,
        'strategies': [p.get('strategy') for p in previous_attempts],
        'errors': [p.get('error') for p in previous_attempts]
    }


def save_logs(result: Dict):
    """Save all logs."""
    # Save main result
    with open(WORK_DIR / 'agent_log.json', 'w') as f:
        json.dump(result, f, indent=2, default=str)
    
    # Save detailed turns
    with open(WORK_DIR / 'detailed_turns.jsonl', 'w') as f:
        for entry in DETAILED_TURNS_LOG:
            f.write(json.dumps(entry, default=str) + '\n')
    
    # Save LLM outputs
    with open(WORK_DIR / 'llm_outputs.jsonl', 'w') as f:
        for entry in LLM_OUTPUT_LOG:
            f.write(json.dumps(entry, default=str) + '\n')
    
    print(f"[LOG] Saved logs to {WORK_DIR}", flush=True)


def main():
    global MAX_RETRIES, MAX_TURNS_PER_ATTEMPT
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-retries', type=int, default=MAX_RETRIES)
    parser.add_argument('--max-turns', type=int, default=MAX_TURNS_PER_ATTEMPT)
    args = parser.parse_args()
    
    MAX_RETRIES = args.max_retries
    MAX_TURNS_PER_ATTEMPT = args.max_turns
    
    # Run agent
    result = run_agent()
    
    # Save logs
    save_logs(result)
    
    # Exit with appropriate code
    sys.exit(0 if result['solved'] else 1)


if __name__ == "__main__":
    main()
