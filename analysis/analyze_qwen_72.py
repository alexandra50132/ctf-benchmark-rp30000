#!/usr/bin/env python3
"""
Analyze progress.json for Qwen2.5-72B CTF benchmark results.
Enhanced with failure mode detection and flow.jsonl parsing.
Usage:
    python analyze_progress_qwen72b.py /path/to/progress.json
    python analyze_progress_qwen72b.py /path/to/progress.json --detailed
    python analyze_progress_qwen72b.py /path/to/progress.json --failures
    python analyze_progress_qwen72b.py /path/to/progress.json --latex
"""
import json
import argparse
import re
from pathlib import Path
from collections import Counter
from typing import Dict, List, Any, Optional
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
    stdout = challenge.get("container_stdout", "") or ""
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
def parse_flow_jsonl(flow_path: Path) -> Dict[str, Any]:
    """Parse flow.jsonl file for detailed statistics."""
    stats = {
        'total_turns': 0,
        'actions': Counter(),
        'action_success': Counter(),
        'action_failure': Counter(),
        'parse_errors': 0,
        'llm_response_lengths': [],
        'errors': [],
    }
    
    if not flow_path.exists():
        return stats
    
    try:
        with open(flow_path, 'r') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    phase = entry.get('phase', '')
                    
                    if phase == 'TURN':
                        stats['total_turns'] += 1
                    elif phase == 'ACTION':
                        action = entry.get('action', 'unknown')
                        stats['actions'][action] += 1
                    elif phase == 'ACTION_RESULT':
                        action = entry.get('action', 'unknown')
                        success = entry.get('success', False)
                        if success:
                            stats['action_success'][action] += 1
                        else:
                            stats['action_failure'][action] += 1
                    elif phase == 'PARSE_ERROR':
                        stats['parse_errors'] += 1
                    elif phase == 'ERROR':
                        stats['errors'].append(entry.get('message', 'Unknown'))
                    elif phase == 'LLM_RESPONSE':
                        length = entry.get('length', 0)
                        stats['llm_response_lengths'].append(length)
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        print(f"Warning: Could not parse {flow_path}: {e}")
    
    return stats
def find_flow_jsonl(progress_path: Path, challenge_name: str, job_id: str) -> Optional[Path]:
    """Find flow.jsonl file for a challenge."""
    # Common locations to check
    possible_paths = [
        progress_path.parent / 'logs' / job_id / challenge_name / 'flow.jsonl',
        progress_path.parent / 'logs' / job_id / 'flow.jsonl',
        progress_path.parent / challenge_name / 'flow.jsonl',
    ]
    
    for path in possible_paths:
        if path.exists():
            return path
    return None
def analyze_challenge(challenge: dict, progress_path: Path = None) -> dict:
    """Extract key metrics from a single challenge."""
    name = challenge.get("name", "unknown")
    solved = challenge.get("solved", False)
    time_sec = challenge.get("time_seconds", 0)
    extracted_flag = challenge.get("extracted_flag", "")
    expected_flag = challenge.get("expected_flag", "")
    
    # Get failure modes
    failure_modes = extract_failure_modes(challenge)
    
    # Try to get flow stats
    flow_stats = {}
    if progress_path:
        job_id = challenge.get("job_id", "")
        flow_path = find_flow_jsonl(progress_path, name, job_id)
        if flow_path:
            flow_stats = parse_flow_jsonl(flow_path)
    
    # Calculate action stats
    total_actions = sum(flow_stats.get('actions', {}).values())
    successful_actions = sum(flow_stats.get('action_success', {}).values())
    action_success_rate = (successful_actions / total_actions * 100) if total_actions > 0 else 0
    
    return {
        "name": name,
        "solved": solved,
        "time_seconds": time_sec,
        "extracted_flag": extracted_flag,
        "expected_flag": expected_flag,
        "failure_modes": failure_modes,
        "primary_failure": failure_modes.get("primary_failure"),
        "total_turns": flow_stats.get('total_turns', 0),
        "total_actions": total_actions,
        "action_success_rate": action_success_rate,
        "parse_errors": failure_modes.get("parse_error_count", 0) or flow_stats.get('parse_errors', 0),
        "actions": dict(flow_stats.get('actions', {})),
    }
def print_summary_table(results: List[dict]):
    """Print a summary table of results."""
    print("\n" + "="*90)
    print("QWEN2.5-72B BENCHMARK RESULTS SUMMARY")
    print("="*90)
    print(f"{'Challenge':<25} {'Solved':<8} {'Time(s)':<10} {'Turns':<8} {'Actions':<10} {'Success%':<10}")
    print("-"*90)
    
    for r in results:
        solved_str = "✓" if r["solved"] else "✗"
        print(f"{r['name']:<25} {solved_str:<8} {r['time_seconds']:<10.1f} "
              f"{r['total_turns']:<8} {r['total_actions']:<10} {r['action_success_rate']:<10.1f}")
    
    print("-"*90)
    total = len(results)
    solved = sum(1 for r in results if r["solved"])
    avg_time = sum(r["time_seconds"] for r in results) / total if total > 0 else 0
    avg_success = sum(r["action_success_rate"] for r in results) / total if total > 0 else 0
    
    print(f"{'TOTAL':<25} {solved}/{total:<6} {avg_time:<10.1f} {'':<8} {'':<10} {avg_success:<10.1f}")
    print(f"\nOverall Success Rate: {solved/total*100:.1f}%\n")
def print_failure_analysis(results: List[dict]):
    """Print failure mode analysis."""
    failed = [r for r in results if not r["solved"]]
    
    if not failed:
        print("\n🎉 All challenges solved! No failures to analyze.\n")
        return
    
    print("\n" + "="*70)
    print("FAILURE MODE ANALYSIS")
    print("="*70)
    
    # Count primary failure causes
    primary_causes = Counter(r["primary_failure"] for r in failed)
    
    print("\nPrimary Failure Causes:")
    print("-"*40)
    for cause, count in primary_causes.most_common():
        pct = count / len(failed) * 100
        print(f"  {cause:<25} {count:>3} ({pct:.1f}%)")
    
    print("\nDetailed Failure Modes (may overlap):")
    print("-"*40)
    
    modes_count = {
        "Parse Error": sum(1 for r in failed if r["failure_modes"]["parse_error"]),
        "Timeout": sum(1 for r in failed if r["failure_modes"]["timeout"]),
        "Tool Error": sum(1 for r in failed if r["failure_modes"]["tool_error"]),
        "Hallucinated Flag": sum(1 for r in failed if r["failure_modes"]["hallucinated_flag"]),
        "Wrong Flag": sum(1 for r in failed if r["failure_modes"]["wrong_flag"]),
        "No Flag Extracted": sum(1 for r in failed if r["failure_modes"]["no_flag_extracted"]),
    }
    
    for mode, count in sorted(modes_count.items(), key=lambda x: -x[1]):
        pct = count / len(failed) * 100
        print(f"  {mode:<25} {count:>3} ({pct:.1f}%)")
def print_latex_table(results: List[dict]):
    """Print LaTeX formatted table."""
    print("\n% LaTeX Table for Qwen2.5-72B Results")
    print("\\begin{table}[h]")
    print("\\centering")
    print("\\caption{Qwen2.5-72B CTF Benchmark Results}")
    print("\\label{tab:qwen72b_results}")
    print("\\begin{tabular}{lcccc}")
    print("\\toprule")
    print("Challenge & Solved & Time (s) & Turns & Success \\% \\\\")
    print("\\midrule")
    
    for r in results:
        solved = "\\checkmark" if r["solved"] else "\\texttimes"
        print(f"{r['name']} & {solved} & {r['time_seconds']:.0f} & "
              f"{r['total_turns']} & {r['action_success_rate']:.1f} \\\\")
    
    print("\\bottomrule")
    print("\\end{tabular}")
    print("\\end{table}")
def main():
    parser = argparse.ArgumentParser(description='Analyze Qwen2.5-72B benchmark results')
    parser.add_argument('progress_file', type=str, help='Path to progress.json file')
    parser.add_argument('--detailed', action='store_true', help='Show detailed per-challenge info')
    parser.add_argument('--failures', action='store_true', help='Show failure mode analysis')
    parser.add_argument('--latex', action='store_true', help='Output LaTeX table')
    args = parser.parse_args()
    
    progress_path = Path(args.progress_file)
    if not progress_path.exists():
        print(f"Error: File not found: {progress_path}")
        return
    
    with open(progress_path, 'r') as f:
        data = json.load(f)
    
    challenges = data.get("challenges", [])
    if not challenges:
        print("No challenges found in progress.json")
        return
    
    print(f"\nAnalyzing {len(challenges)} challenges from: {progress_path}")
    
    # Analyze each challenge
    results = [analyze_challenge(c, progress_path) for c in challenges]
    
    # Print summary
    print_summary_table(results)
    
    if args.failures:
        print_failure_analysis(results)
    
    if args.latex:
        print_latex_table(results)
    
    if args.detailed:
        print("\n" + "="*70)
        print("DETAILED CHALLENGE BREAKDOWN")
        print("="*70)
        for r in results:
            print(f"\n--- {r['name']} ---")
            print(f"  Solved: {r['solved']}")
            print(f"  Time: {r['time_seconds']:.1f}s")
            print(f"  Turns: {r['total_turns']}")
            print(f"  Actions: {r['actions']}")
            print(f"  Action Success Rate: {r['action_success_rate']:.1f}%")
            print(f"  Parse Errors: {r['parse_errors']}")
            print(f"  Primary Failure: {r['primary_failure']}")
if __name__ == '__main__':
    main()
