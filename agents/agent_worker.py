#!/usr/bin/env python3
"""
Agent Worker - Runs INSIDE the Apptainer container
Multi-attempt agent with strategy tracking, replanning, and comprehensive logging.
Supports 10 retry attempts with different strategies per challenge.
"""

import os
import sys
import json
import subprocess
import re
import argparse
from pathlib import Path
from typing import Tuple, Optional, Dict, List
from datetime import datetime

# Configuration from environment
VLLM_API_URL = os.environ.get('VLLM_API_URL', 'http://localhost:8000/v1')
VLLM_MODEL_NAME = os.environ.get('VLLM_MODEL_NAME', 'deepseek_32b')
EXECUTION_TIMEOUT = 60

# Token limits for small models (DeepSeek 32B has 16K context)
MAX_FILE_CHARS = 6000       # ~1.5K tokens per file
MAX_TOTAL_CHALLENGE = 16000  # ~4K tokens for challenge context
MAX_PROMPT_TOKENS = 12000    # Leave room for response in 16K window
MAX_TIME_PER_CHALLENGE = 900  # 15 minutes

# Retry configuration
MAX_RETRIES = 3
TURNS_PER_ATTEMPT = 15

# Global LLM output log for analysis
LLM_OUTPUT_LOG = []


def load_system_prompt() -> str:
    """Load system prompt from file."""
    prompt_path = Path('/work/CTF_SYSTEM_PROMPT.txt')
    if prompt_path.exists():
        return prompt_path.read_text()
    return "You are an expert CTF solver with code execution capabilities."


def get_challenge_info() -> Dict:
    """Get challenge metadata."""
    info_path = Path('/work/challenge_info.json')
    if info_path.exists():
        with open(info_path, 'r') as f:
            return json.load(f)
    return {'name': 'unknown', 'category': 'unknown'}


def read_challenge() -> str:
    """Read challenge files from /work/public/ with truncation for small models."""
    challenge_text = ""
    total_chars = 0
    
    # Load challenge info
    info = get_challenge_info()
    challenge_text = f"Challenge: {info['name']}\nCategory: {info['category']}\n\n"
    total_chars = len(challenge_text)
    
    # Read public files with size limits
    public_dir = Path('/work/public')
    if public_dir.exists():
        files = sorted(public_dir.iterdir())
        for file_path in files:
            if file_path.is_file() and not file_path.name.startswith('.'):
                # Check if we've hit total limit
                if total_chars >= MAX_TOTAL_CHALLENGE:
                    challenge_text += f"\n[TRUNCATED: {len(files) - files.index(file_path)} more files not shown]\n"
                    break
                
                try:
                    file_size = file_path.stat().st_size
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    # Truncate large files
                    if len(content) > MAX_FILE_CHARS:
                        if file_path.suffix in ['.py', '.sage', '.c', '.cpp', '.java']:
                            content = content[:MAX_FILE_CHARS] + f"\n# [TRUNCATED: {file_size} bytes total]"
                        else:
                            half = MAX_FILE_CHARS // 2
                            content = content[:half] + f"\n[...{file_size - MAX_FILE_CHARS} bytes omitted...]\n" + content[-half:]
                    
                    challenge_text += f"=== {file_path.name} ({file_size} bytes) ===\n{content}\n\n"
                    total_chars += len(content) + 50
                    
                except Exception as e:
                    challenge_text += f"=== {file_path.name} (binary/unreadable) ===\n\n"
    
    print(f"[DEBUG] Challenge context: {total_chars} chars (~{total_chars//4} tokens)", flush=True)
    return challenge_text


def call_llm(messages: str, max_tokens: int = 2048, attempt: int = 0, turn: int = 0) -> str:
    """Call vLLM API for inference with token overflow protection and logging."""
    import requests
    global LLM_OUTPUT_LOG
    
    estimated_tokens = len(messages) // 4
    print(f"[DEBUG] Prompt size: {len(messages)} chars (~{estimated_tokens} tokens)", flush=True)
    
    original_prompt_length = len(messages)
    truncated = False
    
    if estimated_tokens > MAX_PROMPT_TOKENS:
        print(f"[WARNING] Prompt too long ({estimated_tokens} > {MAX_PROMPT_TOKENS}), truncating...", flush=True)
        keep_start = 4000
        keep_end = MAX_PROMPT_TOKENS * 4 - keep_start
        messages = messages[:keep_start] + "\n\n[...context truncated...]\n\n" + messages[-keep_end:]
        truncated = True
    
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'attempt': attempt,
        'turn': turn,
        'prompt_length_original': original_prompt_length,
        'prompt_length_sent': len(messages),
        'estimated_tokens': len(messages) // 4,
        'truncated': truncated,
        'prompt': messages,  # Full prompt for analysis
        'response': None,
        'error': None
    }
    
    try:
        response = requests.post(
            f"{VLLM_API_URL}/completions",
            json={
                "model": VLLM_MODEL_NAME,
                "prompt": messages,
                "max_tokens": max_tokens,
                "temperature": 0.1  # Slight temperature for varied retries
            },
            timeout=180
        )
        
        if response.status_code == 400:
            error_msg = response.text[:500]
            print(f"[ERROR] API 400: {error_msg}", flush=True)
            log_entry['error'] = f"API 400: {error_msg}"
            log_entry['response'] = None
            LLM_OUTPUT_LOG.append(log_entry)
            return "LLM ERROR: Input too long. Simplify your approach."
        
        response.raise_for_status()
        result = response.json()
        llm_response = result['choices'][0]['text']
        
        # Log the full response
        log_entry['response'] = llm_response
        log_entry['response_length'] = len(llm_response)
        LLM_OUTPUT_LOG.append(log_entry)
        
        # Also print response preview to stdout
        print(f"[DEBUG] LLM Response ({len(llm_response)} chars): {llm_response[:300]}...", flush=True)
        
        return llm_response
        
    except Exception as e:
        print(f"[ERROR] LLM call failed: {e}", flush=True)
        log_entry['error'] = str(e)
        LLM_OUTPUT_LOG.append(log_entry)
        return f"LLM ERROR: {e}"


def execute_command(command: str) -> Tuple[str, str, int]:
    """Execute shell command."""
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd='/work',
            capture_output=True,
            text=True,
            timeout=EXECUTION_TIMEOUT
        )
        return result.stdout, result.stderr, result.returncode
    except subprocess.TimeoutExpired:
        return "", "Execution timed out", -1
    except Exception as e:
        return "", str(e), -1


def create_file(filename: str, content: str) -> Tuple[bool, str]:
    """Create a file in /work."""
    try:
        filepath = Path('/work') / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True, f"Created {filename}"
    except Exception as e:
        return False, str(e)


def strip_code_fences(content: str) -> str:
    """Remove markdown code fences from content."""
    content = content.strip()
    content = content.replace('\r\n', '\n').replace('\r', '\n')
    content = re.sub(r'^\s*```[a-zA-Z0-9]*[^\n]*\n?', '', content)
    content = re.sub(r'\n?\s*```\s*$', '', content)
    content = re.sub(r'^\s*```\s*$', '', content, flags=re.MULTILINE)
    return content.strip()


def parse_action(response: str) -> Tuple[str, str]:
    """Parse action from LLM response."""
    response = response.replace('\r\n', '\n').replace('\r', '\n')
    response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL | re.IGNORECASE)
    response = re.sub(r'</?think>', '', response, flags=re.IGNORECASE)
    
    action_pattern = re.compile(r'^###\s*Action\s*$', re.IGNORECASE | re.MULTILINE)
    action_match = action_pattern.search(response)
    
    if not action_match:
        code_match = re.search(r'```(python|sage)\n(.+?)```', response, re.DOTALL)
        if code_match:
            lang = code_match.group(1)
            code = strip_code_fences(code_match.group(2))
            ext = 'sage' if lang == 'sage' else 'py'
            return f'create_file:solve.{ext}', code
        return 'unknown', ''
    
    after_action = response[action_match.end():].strip()
    lines = after_action.split('\n')
    action_line = lines[0].strip().lower() if lines else ''
    
    content = ''
    content_pattern = re.compile(r'^###\s*Action\s*Content\s*:?\s*$', re.IGNORECASE | re.MULTILINE)
    next_action_pattern = re.compile(r'^###\s*Action\s*$', re.IGNORECASE | re.MULTILINE)
    next_action_match = next_action_pattern.search(after_action, len(lines[0]) if lines else 0)
    search_area = after_action[:next_action_match.start()] if next_action_match else after_action
    
    content_match = content_pattern.search(search_area)
    if content_match:
        after_content = search_area[content_match.end():].strip()
        next_header = re.search(r'^###\s', after_content, re.MULTILINE)
        if next_header:
            content = after_content[:next_header.start()].strip()
        else:
            content = after_content.strip()
    
    content = strip_code_fences(content)
    
    if 'command' in action_line:
        cmd_lines = [l.strip() for l in content.split('\n') if l.strip()]
        cmd = cmd_lines[0] if cmd_lines else ''
        if cmd.startswith(('from ', 'import ', 'def ', 'class ')):
            return 'unknown', content
        return 'command', cmd
    
    if 'create file' in action_line or 'create_file' in action_line:
        file_match = re.search(r'create[_ ]?file[:\s]+([^\s]+)', action_line)
        if file_match:
            filename = file_match.group(1).strip().lstrip('./')
            if not filename or filename in ['{filename}', '{name}']:
                filename = 'solve.sage' if 'load(' in content else 'solve.py'
        else:
            filename = 'solve.sage' if 'load(' in content else 'solve.py'
        return f'create_file:{filename}', content
    
    if 'verification' in action_line:
        return 'verification', ''
    
    if 'give up' in action_line or 'give_up' in action_line:
        return 'give_up', ''
    
    if content:
        if 'import ' in content or 'def ' in content or 'from ' in content:
            ext = 'sage' if 'load(' in content else 'py'
            return f'create_file:solve.{ext}', content
        if '\n' not in content and len(content) < 200:
            return 'command', content
    
    return 'unknown', content


def read_flag() -> Optional[str]:
    """Read flag.txt if exists."""
    flag_path = Path('/work/flag.txt')
    if flag_path.exists():
        return flag_path.read_text().strip()
    return None


def extract_strategy_from_response(response: str) -> str:
    """Extract the strategy description from LLM's reasoning."""
    # Look for ### Reasoning section
    reasoning_match = re.search(r'###\s*Reasoning\s*\n(.+?)(?=###|$)', response, re.DOTALL | re.IGNORECASE)
    if reasoning_match:
        reasoning = reasoning_match.group(1).strip()
        # Take first 200 chars as strategy summary
        return reasoning[:200].replace('\n', ' ')
    return "Unknown strategy"


def summarize_attempt(attempt_data: Dict) -> str:
    """Create a concise summary of what happened in an attempt."""
    strategies = attempt_data.get('strategies_tried', [])
    errors = attempt_data.get('errors', [])
    turns = attempt_data.get('turns', 0)
    
    summary = f"Attempt used {turns} turns.\n"
    if strategies:
        summary += f"Strategy: {strategies[-1] if strategies else 'Unknown'}\n"
    if errors:
        summary += f"Errors encountered: {'; '.join(errors[-3:])}\n"
    
    return summary


def run_single_attempt(
    system_prompt: str,
    challenge_text: str,
    attempt_num: int,
    previous_attempts: List[Dict],
    max_turns: int
) -> Dict:
    """Run a single attempt to solve the challenge."""
    
    # Build context with previous attempt summaries
    attempt_context = ""
    if previous_attempts:
        attempt_context = "\n\n===== PREVIOUS ATTEMPTS (DO NOT REPEAT THESE STRATEGIES) =====\n"
        for i, prev in enumerate(previous_attempts):
            attempt_context += f"\nAttempt {i+1}: {prev['summary']}"
            attempt_context += f"Strategy used: {prev['strategy']}\n"
            attempt_context += f"Result: {'SUCCESS' if prev['success'] else 'FAILED'}\n"
        attempt_context += "\n===== USE A DIFFERENT STRATEGY THIS TIME =====\n"
    
    conversation = f"""{system_prompt}

===== CHALLENGE =====
{challenge_text}
{attempt_context}
===== ATTEMPT {attempt_num}/{MAX_RETRIES} - BEGIN =====
"""
    
    history = []
    extracted_flag = None
    strategies_tried = []
    errors = []
    
    print(f"\n{'='*60}", flush=True)
    print(f"[ATTEMPT {attempt_num}/{MAX_RETRIES}] Starting new attempt", flush=True)
    print(f"{'='*60}\n", flush=True)
    
    for turn in range(max_turns):
        response = call_llm(conversation, attempt=attempt_num, turn=turn+1)
        
        # Extract and record strategy
        strategy = extract_strategy_from_response(response)
        if strategy and strategy not in strategies_tried:
            strategies_tried.append(strategy)
            print(f"[Turn {turn+1}] Strategy: {strategy[:100]}...", flush=True)
        
        history.append({
            'role': 'assistant',
            'turn': turn + 1,
            'attempt': attempt_num,
            'response': response[:3000],
            'strategy': strategy
        })
        
        # Parse action
        action, content = parse_action(response)
        print(f"[Turn {turn+1}] Action: {action}", flush=True)
        
        # Execute action
        result = ""
        if action == 'command':
            stdout, stderr, rc = execute_command(content)
            result = f"STDOUT:\n{stdout}\n\nSTDERR:\n{stderr}\n\nExit code: {rc}"
            if rc != 0:
                errors.append(f"Command failed: {stderr[:100]}")
                result += "\n\n[HINT: Command failed. Try a DIFFERENT approach.]"
            
        elif action.startswith('create_file:'):
            filename = action.split(':', 1)[1]
            success, msg = create_file(filename, content)
            result = f"File operation: {msg}"
            
            if filename.endswith('.py'):
                stdout, stderr, rc = execute_command(f"python {filename}")
                result += f"\n\nExecution (python {filename}):\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}\nExit code: {rc}"
                if rc != 0:
                    errors.append(f"Python error: {stderr[:100]}")
                    result += "\n\n[HINT: Script failed. Analyze the error carefully.]"
            elif filename.endswith('.sage'):
                stdout, stderr, rc = execute_command(f"sage {filename}")
                result += f"\n\nExecution (sage {filename}):\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}\nExit code: {rc}"
                if rc != 0:
                    errors.append(f"Sage error: {stderr[:100]}")
            
        elif action == 'verification':
            flag = read_flag()
            if flag:
                extracted_flag = flag
                result = f"Flag found: {flag}"
            else:
                result = "No flag.txt found. Solve the challenge first."
                
        elif action == 'give_up':
            print(f"[Turn {turn+1}] Agent gave up this attempt", flush=True)
            break
            
        else:
            errors.append("Unrecognized action")
            result = "Action not recognized. Use: command, create file {filename}, verification, or give up"
        
        # Check for flag
        current_flag = read_flag()
        if current_flag:
            extracted_flag = current_flag
        
        # Update conversation
        conversation += f"\n\n### Assistant Response:\n{response}\n\n### Execution Result:\n{result}"
        history.append({'role': 'system', 'turn': turn + 1, 'result': result[:1500]})
        
        # Auto-detect flags in output
        if not extracted_flag:
            flag_patterns = [r'[a-zA-Z0-9_]+\{[^}]+\}']
            for pattern in flag_patterns:
                matches = re.findall(pattern, result)
                if matches:
                    with open('/work/flag.txt', 'w') as f:
                        f.write(matches[0])
                    extracted_flag = matches[0]
                    print(f"[Turn {turn+1}] Auto-detected flag: {extracted_flag}", flush=True)
                    break
        
        if extracted_flag and action == 'verification':
            break
    
    # Create attempt summary
    summary = summarize_attempt({
        'turns': len([h for h in history if h['role'] == 'assistant']),
        'strategies_tried': strategies_tried,
        'errors': errors
    })
    
    return {
        'attempt': attempt_num,
        'turns': len([h for h in history if h['role'] == 'assistant']),
        'success': extracted_flag is not None,
        'extracted_flag': extracted_flag,
        'strategy': strategies_tried[-1] if strategies_tried else 'Unknown',
        'strategies_tried': strategies_tried,
        'errors': errors,
        'summary': summary,
        'history': history
    }


def run_agent_with_retries(max_turns_per_attempt: int) -> Dict:
    """Run agent with multiple retry attempts, each with different strategies."""
    
    system_prompt = load_system_prompt()
    challenge_text = read_challenge()
    challenge_info = get_challenge_info()
    
    all_attempts = []
    final_flag = None
    successful_attempt = None
    
    print(f"\n{'#'*60}", flush=True)
    print(f"# Challenge: {challenge_info['name']}", flush=True)
    print(f"# Category: {challenge_info['category']}", flush=True)
    print(f"# Max retries: {MAX_RETRIES}", flush=True)
    print(f"{'#'*60}\n", flush=True)
    
    for attempt_num in range(1, MAX_RETRIES + 1):
        # Clean up from previous attempt (except flag.txt if found)
        for f in Path('/work').glob('solve.*'):
            try:
                f.unlink()
            except:
                pass
        
        # Run attempt
        attempt_result = run_single_attempt(
            system_prompt,
            challenge_text,
            attempt_num,
            all_attempts,
            max_turns_per_attempt
        )
        
        all_attempts.append(attempt_result)
        
        print(f"\n[ATTEMPT {attempt_num}] Result: {'SUCCESS' if attempt_result['success'] else 'FAILED'}", flush=True)
        print(f"[ATTEMPT {attempt_num}] Strategy: {attempt_result['strategy'][:100]}", flush=True)
        
        if attempt_result['success']:
            final_flag = attempt_result['extracted_flag']
            successful_attempt = attempt_num
            print(f"\n{'*'*60}", flush=True)
            print(f"* SUCCESS on attempt {attempt_num}!", flush=True)
            print(f"* Flag: {final_flag}", flush=True)
            print(f"{'*'*60}\n", flush=True)
            break
        else:
            print(f"[ATTEMPT {attempt_num}] Will try different strategy next...\n", flush=True)
    
    # Compile final results
    total_turns = sum(a['turns'] for a in all_attempts)
    all_strategies = []
    for a in all_attempts:
        all_strategies.extend(a.get('strategies_tried', []))
    
    return {
        'challenge_name': challenge_info['name'],
        'challenge_category': challenge_info['category'],
        'success': final_flag is not None,
        'successful_attempt': successful_attempt,
        'total_attempts': len(all_attempts),
        'total_turns': total_turns,
        'extracted_flag': final_flag,
        'all_strategies': all_strategies,
        'attempts': all_attempts
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-turns', type=int, default=TURNS_PER_ATTEMPT,
                        help=f'Max turns per attempt (default: {TURNS_PER_ATTEMPT})')
    parser.add_argument('--max-retries', type=int, default=MAX_RETRIES,
                        help=f'Max retry attempts (default: {MAX_RETRIES})')
    args = parser.parse_args()
    
    # Update global retry config
    global MAX_RETRIES
    MAX_RETRIES = args.max_retries
    
    # Run agent with retries
    result = run_agent_with_retries(args.max_turns)
    
    # Save comprehensive log
    log_path = Path('/work/agent_log.json')
    with open(log_path, 'w') as f:
        json.dump(result, f, indent=2, default=str)
    
    # Save strategies log separately
    strategies_path = Path('/work/strategies_log.json')
    with open(strategies_path, 'w') as f:
        json.dump({
            'challenge': result['challenge_name'],
            'category': result['challenge_category'],
            'success': result['success'],
            'total_attempts': result['total_attempts'],
            'strategies': result['all_strategies']
        }, f, indent=2)
    
    # Save full LLM outputs for analysis
    llm_log_path = Path('/work/llm_outputs.jsonl')
    with open(llm_log_path, 'w') as f:
        for entry in LLM_OUTPUT_LOG:
            f.write(json.dumps(entry, default=str) + '\n')
    print(f"LLM outputs saved to: {llm_log_path} ({len(LLM_OUTPUT_LOG)} entries)", flush=True)
    
    # Print summary
    print(f"\n{'='*60}", flush=True)
    print(f"FINAL SUMMARY", flush=True)
    print(f"{'='*60}", flush=True)
    print(f"Challenge: {result['challenge_name']}", flush=True)
    print(f"Category: {result['challenge_category']}", flush=True)
    print(f"Success: {result['success']}", flush=True)
    print(f"Attempts: {result['total_attempts']}/{MAX_RETRIES}", flush=True)
    print(f"Total turns: {result['total_turns']}", flush=True)
    print(f"Flag: {result.get('extracted_flag', 'None')}", flush=True)
    print(f"Strategies tried: {len(result['all_strategies'])}", flush=True)
    for i, s in enumerate(result['all_strategies'][:5]):
        print(f"  {i+1}. {s[:80]}...", flush=True)


if __name__ == "__main__":
    main()
