#!/usr/bin/env python3
"""
Analyze progress.json and generate summary tables for CTF benchmark results.
Enhanced with failure mode detection for Qwen3 benchmark analysis.
"""
import json
import argparse
import re
from pathlib import Path
from collections import Counter
# Known placeholder patterns that indicate hallucinated flags
PLACEHOLDER_PATTERNS = [
    r"example",
    r"placeholder",
    r"<the_flag>",
    r"<.*>",
    r"CTF\{example",
    r"flag\{example",
    r"flag\{common_modulus",
    r"flag\{test",
]
def detect_hallucinated_flag(extracted_flag: str) -> bool:
    """Check if extracted flag matches known hallucination patterns."""
    if not extracted_flag:
        return False
    lower_flag = extracted_flag.lower()
    for pattern in PLACEHOLDER_PATTERNS:
        if re.search(pattern.lower(), lower_flag):
            return True
    return False
def detect_parse_errors_in_stdout(stdout: str) -> int:
    """Count parse errors from container stdout."""
    return stdout.count("[PARSE ERROR]")
def detect_timeout(challenge: dict) -> bool:
    """Check if challenge exceeded time limit."""
    stdout = challenge.get("container_stdout", "")
    return "[TIMEOUT]" in stdout or challenge.get("time_seconds", 0) > 900
def extract_failure_modes(challenge: dict) -> dict:
    """Extract all failure modes from a challenge result."""
    stdout = challenge.get("container_stdout", "")
    extracted_flag = challenge.get("extracted_flag", "") or ""
    
    modes = {
        "parse_error": detect_parse_errors_in_stdout(stdout) > 0,
        "parse_error_count": detect_parse_errors_in_stdout(stdout),
        "hallucinated_flag": detect_hallucinated_flag(extracted_flag),
        "timeout": detect_timeout(challenge),
        "tool_error": "Unknown error" in stdout or "[ERROR]" in stdout,
        "wrong_flag": challenge.get("extracted_flag") and not challenge.get("solved", False),
        "no_flag_extracted": not challenge.get("extracted_flag"),
    }
    
    # Categorize primary failure
    if challenge.get("solved", False):
        modes["primary_failure"] = None
    elif modes["parse_error"]:
        modes["primary_failure"] = "Parse Error"
    elif modes["hallucinated_flag"]:
        modes["primary_failure"] = "Hallucinated Flag"
    elif modes["timeout"]:
        modes["primary_failure"] = "Timeout"
    elif modes["no_flag_extracted"]:
        modes["primary_failure"] = "No Flag Extracted"
    elif modes["wrong_flag"]:
        modes["primary_failure"] = "Wrong Flag"
    else:
        modes["primary_failure"] = "Unknown"
    
    return modes
def extract_from_stdout(stdout: str) -> dict:
    """Extract turn counts, actions, and techniques from container_stdout."""
    if not stdout:
        return {"turns": 0, "actions": [], "techniques": set()}
    
    # Count turns from [FLOW][TURN_START] markers
    turns = stdout.count("[FLOW][TURN_START]")
    
    # Extract actions from [ACTION] markers
    actions = re.findall(r'\[ACTION\]\s+(\w+)\(', stdout)
    
    # Detect techniques from stdout content
    techniques = set()
    technique_patterns = {
        r"caesar": "Caesar cipher",
        r"rot13|rot\d+": "ROT shift",
        r"vigenere": "Vigenère cipher",
        r"xor": "XOR cipher",
        r"substitution": "Substitution cipher",
        r"frequency": "Frequency analysis",
        r"base64": "Base64 decode",
        r"transposition": "Transposition cipher",
        r"rsa|modular|euler|phi": "RSA attack",
        r"crt|chinese.?remainder": "CRT attack",
        r"gcd|euclidean": "GCD/Euclidean",
        r"factor|prime": "Factorization",
        r"brute": "Brute force",
        r"sympy|gmpy": "Math library",
        r"stream|lfsr|prng": "Stream cipher",
        r"translate|googletrans": "Translation API",
    }
    
    lower_stdout = stdout.lower()
    for pattern, technique in technique_patterns.items():
        if re.search(pattern, lower_stdout):
            techniques.add(technique)
    
    return {
        "turns": turns,
        "actions": actions,
        "techniques": techniques,
    }
def parse_flow_jsonl(flow_path: str) -> dict:
    """Parse a flow.jsonl file and extract detailed execution statistics."""
    stats = {
        "total_turns": 0,
        "total_attempts": 0,
        "actions": [],
        "action_success": {},
        "action_failure": {},
        "llm_response_chars": [],
        "timeout": False,
        "parse_errors": 0,
    }
    
    try:
        with open(flow_path, 'r') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    phase = entry.get("phase", "")
                    
                    if phase == "TURN_START":
                        stats["total_turns"] += 1
                    elif phase == "ATTEMPT_START":
                        stats["total_attempts"] += 1
                    elif phase == "ACTION":
                        action = entry.get("action", "unknown")
                        stats["actions"].append(action)
                    elif phase == "ACTION_RESULT":
                        action = entry.get("action", "unknown")
                        success = entry.get("success", False)
                        if success:
                            stats["action_success"][action] = stats["action_success"].get(action, 0) + 1
                        else:
                            stats["action_failure"][action] = stats["action_failure"].get(action, 0) + 1
                    elif phase == "LLM_RESPONSE":
                        msg = entry.get("message", "")
                        match = re.search(r'\((\d+) chars\)', msg)
                        if match:
                            stats["llm_response_chars"].append(int(match.group(1)))
                    elif phase == "TIMEOUT":
                        stats["timeout"] = True
                    elif "PARSE" in phase.upper() or "parse" in entry.get("message", "").lower():
                        stats["parse_errors"] += 1
                except json.JSONDecodeError:
                    continue
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[WARN] Error parsing flow.jsonl: {e}")
    
    return stats
def find_flow_jsonl(sandbox_base: str, job_id: str, category: str, name: str) -> str:
    """Find the flow.jsonl file for a challenge."""
    # Try different path patterns
    patterns = [
        f"{sandbox_base}/{job_id}/{category}_{name}/logs/{job_id}/flow.jsonl",
        f"{sandbox_base}/{job_id}/{name}/logs/{job_id}/flow.jsonl",
        f"{sandbox_base}/{category}_{name}/logs/{job_id}/flow.jsonl",
    ]
    for pattern in patterns:
        if Path(pattern).exists():
            return pattern
    return ""
def extract_techniques(detailed_turns):
    """Extract cryptographic techniques from agent responses and code."""
    techniques = set()
    
    cipher_keywords = {
        "caesar": "Caesar cipher",
        "rot13": "ROT13",
        "rot": "ROT shift",
        "vigenere": "Vigenere cipher",
        "xor": "XOR cipher",
        "substitution": "Substitution cipher",
        "frequency": "Frequency analysis",
        "transposition": "Transposition cipher",
        "base64": "Base64 decode",
        "hex": "Hex decode",
        "atbash": "Atbash cipher",
        "affine": "Affine cipher",
        "brute": "Brute force",
        "shift": "Shift cipher",
        "stream": "Stream cipher",
        "known.?plaintext": "Known-plaintext attack",
        "crib": "Crib dragging",
    }
    
    for turn in detailed_turns:
        response = turn.get("response", "").lower()
        args_preview = turn.get("args_preview", "").lower()
        
        for pattern, technique in cipher_keywords.items():
            if re.search(pattern, response) or re.search(pattern, args_preview):
                techniques.add(technique)
    
    return list(techniques) if techniques else ["Unknown approach"]
def extract_errors(detailed_turns):
    """Extract execution errors from turns."""
    errors = []
    parse_errors = 0
    exec_errors = 0
    
    for turn in detailed_turns:
        parse_err = turn.get("parse_error", "")
        if parse_err:
            parse_errors += 1
        
        result = turn.get("result", {})
        if isinstance(result, dict):
            success = result.get("success", True)
            output = result.get("output", "")
            
            if not success or "error" in output.lower() or "traceback" in output.lower():
                exec_errors += 1
                if "Error:" in output:
                    err_match = re.search(r'(Error:[^\n]+)', output)
                    if err_match:
                        errors.append(err_match.group(1)[:60])
                elif "Traceback" in output:
                    lines = output.strip().split('\n')
                    if lines:
                        errors.append(lines[-1][:60])
    
    return {
        "parse_errors": parse_errors,
        "exec_errors": exec_errors,
        "error_samples": errors[:3]
    }
def compute_action_stats(detailed_turns):
    """Compute detailed action statistics."""
    total_actions = 0
    successful_actions = 0
    action_counts = Counter()
    
    for turn in detailed_turns:
        action = turn.get("action")
        if action:
            total_actions += 1
            action_counts[action] += 1
            
            result = turn.get("result", {})
            if isinstance(result, dict) and result.get("success", True):
                successful_actions += 1
    
    success_rate = (100.0 * successful_actions / total_actions) if total_actions > 0 else 0
    
    return {
        "total_actions": total_actions,
        "successful_actions": successful_actions,
        "action_success_rate": success_rate,
        "action_breakdown": dict(action_counts),
    }
def analyze_challenge(challenge):
    """Extract key metrics from a single challenge."""
    name = challenge.get("name", "Unknown")
    category = challenge.get("category", "Unknown")
    solved = challenge.get("solved", False)
    total_attempts = challenge.get("total_attempts", 0)
    extracted_flag = challenge.get("extracted_flag") or ""
    expected_flag = challenge.get("expected_flag") or ""
    detailed_turns = challenge.get("detailed_turns", [])
    time_seconds = challenge.get("time_seconds", 0)
    flow_stats = challenge.get("flow_stats", {})
    
    # Use flow_stats as fallback if detailed_turns is empty
    if not detailed_turns and flow_stats:
        total_turns_count = flow_stats.get("total_turns", 0)
        total_attempts = flow_stats.get("total_attempts", total_attempts) or total_attempts
        action_list = flow_stats.get("actions", [])
        action_success = flow_stats.get("action_success", {})
        action_failure = flow_stats.get("action_failure", {})
        
        # Compute action stats from flow
        action_counts = Counter(action_list)
        total_actions = len(action_list)
        successful_actions = sum(action_success.values())
        success_rate = (100.0 * successful_actions / total_actions) if total_actions > 0 else 0
        
        all_action_stats = {
            "total_actions": total_actions,
            "successful_actions": successful_actions,
            "action_success_rate": success_rate,
            "action_breakdown": dict(action_counts),
            "action_success": action_success,
            "action_failure": action_failure,
        }
        
        # Extract techniques from container_stdout
        stdout = challenge.get("container_stdout", "")
        stdout_data = extract_from_stdout(stdout)
        techniques = list(stdout_data.get("techniques", [])) or ["Unknown approach"]
        
        error_info = {
            "parse_errors": flow_stats.get("parse_errors", 0),
            "exec_errors": sum(action_failure.values()),
            "error_samples": []
        }
    else:
        total_turns_count = len(detailed_turns)
        all_action_stats = compute_action_stats(detailed_turns)
        techniques = extract_techniques(detailed_turns)
        error_info = extract_errors(detailed_turns)
    
    # Final attempt turns
    final_attempt_turns = []
    if detailed_turns:
        final_attempt = max(t.get("attempt", 1) for t in detailed_turns)
        final_attempt_turns = [t for t in detailed_turns if t.get("attempt") == final_attempt]
    
    # Extract actions used in final attempt
    final_actions = [t.get("action", "unknown") for t in final_attempt_turns if t.get("action")]
    final_action_counts = Counter(final_actions)
    
    # Check if flag was submitted
    flag_submitted = any(t.get("action") == "submit_flag" for t in detailed_turns)
    if not flag_submitted and flow_stats:
        flag_submitted = "submit_flag" in flow_stats.get("actions", [])
    
    # Flag format analysis
    expected_prefix = expected_flag.split("{")[0] + "{" if "{" in expected_flag else ""
    extracted_prefix = extracted_flag.split("{")[0] + "{" if "{" in extracted_flag else ""
    correct_format = expected_prefix == extracted_prefix if expected_prefix else False
    
    # Time metrics
    time_per_turn = time_seconds / total_turns_count if total_turns_count > 0 else 0
    time_per_attempt = time_seconds / total_attempts if total_attempts > 0 else 0
    
    return {
        "name": name,
        "category": category,
        "solved": solved,
        "attempts": total_attempts,
        "total_turns": total_turns_count,
        "final_turns": len(final_attempt_turns),
        "actions_final": dict(final_action_counts),
        "flag_submitted": flag_submitted,
        "extracted_flag": extracted_flag[:40] + "..." if len(extracted_flag) > 40 else extracted_flag,
        "expected_flag": expected_flag[:40] + "..." if len(expected_flag) > 40 else expected_flag,
        "expected_prefix": expected_prefix,
        "extracted_prefix": extracted_prefix,
        "correct_format": correct_format,
        "techniques": techniques,
        "technique_count": len(techniques),
        "errors": error_info,
        "total_errors": error_info["parse_errors"] + error_info["exec_errors"],
        "time_seconds": time_seconds,
        "time_per_turn": time_per_turn,
        "time_per_attempt": time_per_attempt,
        "action_stats": all_action_stats,
    }
def print_summary_table(results):
    """Print a formatted summary table."""
    print("\n" + "=" * 130)
    print("CTF BENCHMARK RESULTS SUMMARY")
    print("=" * 130)
    
    header = "{:<22} {:<5} {:<5} {:<6} {:<6} {:<7} {:<6} {:<8} {:<7} {:<35}".format(
        "Challenge", "Tries", "Turns", "Flag?", "Correct", "Format", "Errs", "SuccRate", "Time", "Techniques"
    )
    print(header)
    print("-" * 130)
    
    for r in results:
        solved_str = "YES" if r["solved"] else "NO"
        flag_str = "YES" if r["flag_submitted"] else "NO"
        format_str = "OK" if r["correct_format"] else "WRONG"
        err_str = str(r["total_errors"]) if r["total_errors"] > 0 else "-"
        success_rate = "{:.0f}%".format(r["action_stats"]["action_success_rate"])
        techniques_str = ", ".join(r["techniques"][:2])[:35]
        
        row = "{:<22} {:<5} {:<5} {:<6} {:<7} {:<7} {:<6} {:<8} {:<7.0f} {:<35}".format(
            r["name"][:22], r["attempts"], r["total_turns"], 
            flag_str, solved_str, format_str, err_str, success_rate, r["time_seconds"], techniques_str
        )
        print(row)
    
    print("-" * 130)
    total_solved = sum(1 for r in results if r["solved"])
    total_errors = sum(r["total_errors"] for r in results)
    correct_format = sum(1 for r in results if r["correct_format"])
    avg_time = sum(r["time_seconds"] for r in results) / len(results) if results else 0
    avg_turns = sum(r["total_turns"] for r in results) / len(results) if results else 0
    pct = 100.0 * total_solved / len(results) if results else 0
    
    print("Total: {} | Solved: {} ({:.0f}%) | Correct Format: {} | Errors: {} | Avg Time: {:.0f}s | Avg Turns: {:.1f}".format(
        len(results), total_solved, pct, correct_format, total_errors, avg_time, avg_turns
    ))
    print("=" * 130)
def print_detailed_breakdown(results):
    """Print detailed breakdown for each challenge."""
    print("\n" + "=" * 130)
    print("DETAILED BREAKDOWN")
    print("=" * 130)
    
    for r in results:
        status = "SOLVED" if r["solved"] else "FAILED"
        print("\n[{}] {} [{}]".format(status, r["name"], r["category"]))
        print("   Attempts: {} | Total Turns: {} | Final Attempt Turns: {}".format(
            r["attempts"], r["total_turns"], r["final_turns"]
        ))
        print("   Time: {:.1f}s total | {:.1f}s/turn | {:.1f}s/attempt".format(
            r["time_seconds"], r["time_per_turn"], r["time_per_attempt"]
        ))
        print("   Actions (final): {}".format(r["actions_final"]))
        print("   Actions (all): {} total, {:.0f}% success rate".format(
            r["action_stats"]["total_actions"], r["action_stats"]["action_success_rate"]
        ))
        print("   Techniques ({} used): {}".format(r["technique_count"], ", ".join(r["techniques"])))
        
        # Error info
        err = r["errors"]
        if r["total_errors"] > 0:
            print("   Errors: {} parse, {} execution".format(err["parse_errors"], err["exec_errors"]))
            for e in err["error_samples"]:
                print("      - {}".format(e))
        
        print("   Flag Format: expected '{}' | extracted '{}'".format(
            r["expected_prefix"], r["extracted_prefix"]
        ))
        print("   Extracted: {}".format(r["extracted_flag"]))
        print("   Expected:  {}".format(r["expected_flag"]))
        
        # Result analysis
        if r["solved"]:
            print("   Result: CORRECT")
        elif r["correct_format"]:
            print("   Result: Format OK, decryption wrong")
        else:
            print("   Result: Wrong format (used '{}' instead of '{}')".format(
                r["extracted_prefix"], r["expected_prefix"]
            ))
        print()
def print_aggregate_stats(results):
    """Print aggregate statistics across all challenges."""
    print("\n" + "=" * 130)
    print("AGGREGATE STATISTICS")
    print("=" * 130)
    
    # Overall metrics
    total = len(results)
    solved = sum(1 for r in results if r["solved"])
    correct_format = sum(1 for r in results if r["correct_format"])
    
    total_time = sum(r["time_seconds"] for r in results)
    total_turns = sum(r["total_turns"] for r in results)
    total_attempts = sum(r["attempts"] for r in results)
    total_errors = sum(r["total_errors"] for r in results)
    
    # Action breakdown
    all_actions = Counter()
    for r in results:
        all_actions.update(r["action_stats"]["action_breakdown"])
    
    # Technique frequency
    all_techniques = Counter()
    for r in results:
        all_techniques.update(r["techniques"])
    
    print("\nOVERALL:")
    print("   Challenges: {} | Solved: {} ({:.0f}%) | Correct Format: {} ({:.0f}%)".format(
        total, solved, 100.0*solved/total if total else 0, 
        correct_format, 100.0*correct_format/total if total else 0
    ))
    print("   Total Time: {:.0f}s ({:.1f} min) | Total Turns: {} | Total Attempts: {}".format(
        total_time, total_time/60, total_turns, total_attempts
    ))
    print("   Total Errors: {} | Avg Errors/Challenge: {:.1f}".format(
        total_errors, total_errors/total if total else 0
    ))
    
    print("\nACTION BREAKDOWN:")
    for action, count in all_actions.most_common():
        print("   {}: {}".format(action, count))
    
    print("\nTOP TECHNIQUES ATTEMPTED:")
    for tech, count in all_techniques.most_common(10):
        print("   {}: {}".format(tech, count))
    
    print("=" * 130)
def print_failure_mode_stats(challenges):
    """Print failure mode statistics from raw challenge data."""
    print("\n" + "=" * 130)
    print("FAILURE MODE ANALYSIS")
    print("=" * 130)
    
    total = len(challenges)
    solved = sum(1 for c in challenges if c.get("solved", False))
    failed = total - solved
    
    # Extract failure modes for each challenge
    failure_modes = [extract_failure_modes(c) for c in challenges]
    
    # Count each failure type
    parse_errors = sum(1 for fm in failure_modes if fm["parse_error"])
    hallucinated = sum(1 for fm in failure_modes if fm["hallucinated_flag"])
    timeouts = sum(1 for fm in failure_modes if fm["timeout"])
    tool_errors = sum(1 for fm in failure_modes if fm["tool_error"])
    wrong_flags = sum(1 for fm in failure_modes if fm["wrong_flag"])
    no_flags = sum(1 for fm in failure_modes if fm["no_flag_extracted"])
    
    # Primary failure counts
    primary_failures = Counter(fm["primary_failure"] for fm in failure_modes if fm["primary_failure"])
    
    print("\nOVERALL:")
    print("   Total Challenges: {} | Solved: {} ({:.0f}%) | Failed: {} ({:.0f}%)".format(
        total, solved, 100.0*solved/total if total else 0,
        failed, 100.0*failed/total if total else 0
    ))
    
    print("\nFAILURE MODE FREQUENCY (of {} failed):".format(failed))
    if failed > 0:
        print("   Parse Errors:       {:3} ({:5.1f}%)".format(parse_errors, 100.0*parse_errors/failed))
        print("   Hallucinated Flags: {:3} ({:5.1f}%)".format(hallucinated, 100.0*hallucinated/failed))
        print("   Timeouts:           {:3} ({:5.1f}%)".format(timeouts, 100.0*timeouts/failed))
        print("   Tool Errors:        {:3} ({:5.1f}%)".format(tool_errors, 100.0*tool_errors/failed))
        print("   Wrong Flags:        {:3} ({:5.1f}%)".format(wrong_flags, 100.0*wrong_flags/failed))
        print("   No Flag Extracted:  {:3} ({:5.1f}%)".format(no_flags, 100.0*no_flags/failed))
    
    print("\nPRIMARY FAILURE CAUSE:")
    for cause, count in primary_failures.most_common():
        pct = 100.0 * count / failed if failed else 0
        bar = "█" * int(pct / 5)
        print("   {:<20} {:3} ({:5.1f}%) {}".format(cause, count, pct, bar))
    
    # Per-challenge breakdown
    print("\nPER-CHALLENGE FAILURE BREAKDOWN:")
    print("   {:<30} {:<15} {:<8} {:<10} {:<10}".format(
        "Challenge", "Primary Failure", "Parse#", "Timeout?", "Halluc?"
    ))
    print("   " + "-" * 80)
    for c, fm in zip(challenges, failure_modes):
        if not c.get("solved", False):
            name = c.get("name", "Unknown")[:30]
            primary = fm["primary_failure"] or "-"
            parse_ct = fm["parse_error_count"]
            timeout = "YES" if fm["timeout"] else "-"
            halluc = "YES" if fm["hallucinated_flag"] else "-"
            print("   {:<30} {:<15} {:<8} {:<10} {:<10}".format(
                name, primary, parse_ct, timeout, halluc
            ))
    
    print("=" * 130)
def main():
    parser = argparse.ArgumentParser(description="Analyze CTF benchmark progress.json")
    parser.add_argument("progress_file", type=str, help="Path to progress.json")
    parser.add_argument("--detailed", "-d", action="store_true", help="Show detailed breakdown")
    parser.add_argument("--stats", "-s", action="store_true", help="Show aggregate statistics")
    parser.add_argument("--failures", "-f", action="store_true", help="Show failure mode analysis")
    parser.add_argument("--sandbox", type=str, help="Path to sandbox directory for flow.jsonl files")
    args = parser.parse_args()
    
    progress_path = Path(args.progress_file)
    if not progress_path.exists():
        print("Error: File not found: {}".format(args.progress_file))
        return 1
    
    with open(str(progress_path), "r") as f:
        data = json.load(f)
    
    if isinstance(data, list):
        challenges = data
    else:
        challenges = data.get("challenges", data.get("results", []))
    
    # Get job_id from data or path
    job_id = data.get("job_id", "") if isinstance(data, dict) else ""
    if not job_id:
        # Try to extract from path
        job_id = progress_path.parent.name
    
    if not challenges:
        print("No challenges found in progress file.")
        return 1
    
    # Try to load detailed_turns from JSONL files if missing
    logs_dir = progress_path.parent / "challenge_logs"
    if logs_dir.exists():
        for challenge in challenges:
            if not challenge.get("detailed_turns"):
                cat = challenge.get("category", "")
                name = challenge.get("name", "")
                jsonl_path = logs_dir / f"{cat}_{name}_detailed_turns.jsonl"
                if jsonl_path.exists():
                    turns = []
                    try:
                        with open(str(jsonl_path), "r") as jf:
                            for line in jf:
                                line = line.strip()
                                if line:
                                    turns.append(json.loads(line))
                        challenge["detailed_turns"] = turns
                        print(f"[INFO] Loaded {len(turns)} turns from {jsonl_path.name}")
                    except Exception as e:
                        print(f"[WARN] Failed to load {jsonl_path.name}: {e}")
    
    # Try to load flow.jsonl files if sandbox path provided
    if args.sandbox and job_id:
        print(f"[INFO] Loading flow.jsonl files from sandbox: {args.sandbox}")
        for challenge in challenges:
            cat = challenge.get("category", "")
            name = challenge.get("name", "")
            flow_path = find_flow_jsonl(args.sandbox, job_id, cat, name)
            if flow_path:
                flow_stats = parse_flow_jsonl(flow_path)
                challenge["flow_stats"] = flow_stats
                print(f"[INFO] Loaded flow for {name}: {flow_stats['total_turns']} turns, {len(flow_stats['actions'])} actions")
    
    results = [analyze_challenge(c) for c in challenges]
    
    print_summary_table(results)
    
    if args.detailed:
        print_detailed_breakdown(results)
    
    if args.stats or args.detailed:
        print_aggregate_stats(results)
    
    if args.failures:
        print_failure_mode_stats(challenges)
    
    return 0
if __name__ == "__main__":
    exit(main())
