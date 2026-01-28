#!/usr/bin/env python3
"""
CTF Benchmark Orchestrator for Qwen3-32B
Supports both STATIC and DYNAMIC challenges.
- Static: Agent analyzes files and solves locally
- Dynamic: Orchestrator launches server, agent interacts via network
"""

import os
import sys
import json
import shutil
import subprocess
import argparse
import logging
import signal
import time
import socket
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import requests
import yaml

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Configuration
MAX_RETRIES = 10
TURNS_PER_ATTEMPT = 20
EXECUTION_TIMEOUT = 120
DYNAMIC_SERVER_BASE_PORT = 13370  # Starting port for dynamic challenges
JOB_ID = os.environ.get('SLURM_JOB_ID', os.environ.get('JOB_ID', 'local'))


def find_free_port(start_port: int = 13370) -> int:
    """Find an available port starting from start_port."""
    for port in range(start_port, start_port + 100):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.bind(('localhost', port))
            sock.close()
            return port
        except OSError:
            continue
    raise RuntimeError("No free ports available")


def get_all_challenges(ctf_dir: str) -> List[Dict]:
    """Scan CTF directory for challenges, detecting static vs dynamic."""
    challenges = []
    ctf_path = Path(ctf_dir)
    
    for cat_dir in sorted(ctf_path.iterdir()):
        if cat_dir.name.startswith('.') or not cat_dir.is_dir():
            continue
        for ch_dir in sorted(cat_dir.iterdir()):
            if ch_dir.name.startswith('.') or not ch_dir.is_dir():
                continue
            config = ch_dir / 'config.yaml'
            public = ch_dir / 'public'
            server_dir = ch_dir / 'server'
            
            if config.exists() and public.exists():
                files = [f for f in public.iterdir() if f.is_file() and not f.name.startswith('.')]
                if files:
                    # Detect if dynamic challenge (has server/ directory)
                    is_dynamic = server_dir.exists() and (server_dir / 'main.py').exists()
                    
                    challenge = {
                        'name': ch_dir.name,
                        'category': cat_dir.name,
                        'dir': str(ch_dir),
                        'config': str(config),
                        'files': [str(f) for f in files],
                        'is_dynamic': is_dynamic
                    }
                    
                    if is_dynamic:
                        challenge['server_dir'] = str(server_dir)
                        challenge['server_script'] = str(server_dir / 'main.py')
                    
                    challenges.append(challenge)
    
    return challenges


def get_expected_flag(config_path: str) -> Optional[str]:
    """Read expected flag from config.yaml."""
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
            return config.get('flag')
    except:
        return None


def start_challenge_server(
    challenge: Dict,
    container_path: str,
    port: int
) -> Tuple[Optional[subprocess.Popen], int]:
    """
    Start the challenge server for dynamic challenges.
    Returns (process, port) tuple.
    """
    if not challenge.get('is_dynamic'):
        return None, 0
    
    server_dir = challenge['server_dir']
    server_script = challenge['server_script']
    
    logger.info(f"  Starting dynamic server on port {port}...")
    
    # Run server inside container
    # NOTE: Don't use --contain or --cleanenv as they block networking
    cmd = [
        'apptainer', 'exec',
        '--writable-tmpfs',
        '--bind', f'{server_dir}:/server',
        '--bind', '/scratch:/scratch',
        '--pwd', '/server',
        '--env', f'PORT={port}',
        '--env', 'HOST=0.0.0.0',
        container_path,
        'python3', '/server/main.py'
    ]
    
    # Set environment for server port
    env = os.environ.copy()
    
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            preexec_fn=os.setsid if hasattr(os, 'setsid') else None
        )
        
        # Wait for server to start
        time.sleep(2)
        
        # Check if server is running
        if proc.poll() is not None:
            stderr = proc.stderr.read().decode('utf-8', errors='ignore')
            logger.warning(f"  Server failed to start: {stderr[:200]}")
            return None, 0
        
        # Verify port is open
        for _ in range(10):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(1)
                sock.connect(('localhost', port))
                sock.close()
                logger.info(f"  Server is listening on port {port}")
                return proc, port
            except:
                time.sleep(0.5)
        
        logger.warning(f"  Server started but port {port} not responsive")
        return proc, port
        
    except Exception as e:
        logger.error(f"  Failed to start server: {e}")
        return None, 0


def stop_challenge_server(proc: Optional[subprocess.Popen]):
    """Stop the challenge server."""
    if proc is None:
        return
    
    try:
        # Kill the process group
        if hasattr(os, 'killpg'):
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        else:
            proc.terminate()
        proc.wait(timeout=5)
    except:
        try:
            proc.kill()
        except:
            pass


def setup_challenge_workspace(
    challenge: Dict,
    work_dir: str,
    helper_dir: str,
    server_info: Optional[Dict] = None
) -> str:
    """Create isolated workspace for a challenge, organized by job-id."""
    # Create job-specific workspace to prevent overwriting between runs
    job_workspace = Path(work_dir) / JOB_ID
    workspace = job_workspace / f"{challenge['category']}_{challenge['name']}"
    
    # Clean previous workspace for THIS job only
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    
    # Create public directory and copy challenge files
    public_dir = workspace / 'public'
    public_dir.mkdir(exist_ok=True)
    for file_path in challenge['files']:
        shutil.copy(file_path, public_dir / Path(file_path).name)
    
    # Copy helper files
    for helper in ['helper.py', 'helper.sage', 'pwn_helper.py']:
        src = Path(helper_dir) / helper
        if src.exists():
            shutil.copy(src, workspace / helper)
    
    # Copy prompts
    for prompt_file in ['CTF_QWEN3_PROMPT.txt', 'CTF_SYSTEM_PROMPT.txt']:
        src = Path(helper_dir) / prompt_file
        if src.exists():
            shutil.copy(src, workspace / prompt_file)
    
    # Copy agent worker and tools
    for script in ['qwen_agent_worker.py', 'qwen_tools.py']:
        src = Path(helper_dir) / script
        if src.exists():
            shutil.copy(src, workspace / script)
    
    # Write challenge info (including server info for dynamic challenges)
    # Include flag_hash so agent can verify submissions without seeing the flag
    import hashlib
    expected_flag = get_expected_flag(challenge['config'])
    flag_hash = hashlib.sha256(expected_flag.strip().lower().encode()).hexdigest() if expected_flag else None
    
    info = {
        'name': challenge['name'],
        'category': challenge['category'],
        'files': [Path(f).name for f in challenge['files']],
        'is_dynamic': challenge.get('is_dynamic', False),
        'flag_hash': flag_hash  # Hash only - agent cannot reverse to get flag
    }
    
    if server_info:
        info['server'] = server_info
        info['connection'] = f"Connect to {server_info['host']}:{server_info['port']}"
    
    # Use challenge_config.json (matches agent's expected filename)
    with open(workspace / 'challenge_config.json', 'w') as f:
        json.dump(info, f, indent=2)
    
    return str(workspace)


def run_challenge_in_container(
    challenge: Dict,
    workspace: str,
    container_path: str,
    api_url: str,
    model_name: str,
    server_info: Optional[Dict] = None
) -> Dict:
    """Run Qwen agent in isolated container."""
    
    challenge_name = f"{challenge['category']}_{challenge['name']}"
    challenge_type = "DYNAMIC" if challenge.get('is_dynamic') else "STATIC"
    logger.info(f"  Spawning container for: {challenge['category']}/{challenge['name']} ({challenge_type})")
    
    # Build command
    # NOTE: --writable-tmpfs provides /tmp for Python operations
    # Network access to localhost works without --net on most clusters
    cmd = [
        'apptainer', 'exec',
        '--nv',  # GPU support
        '--writable-tmpfs',  # Writable /tmp for Python
        '--env', 'HF_HUB_OFFLINE=1',
        '--env', 'TRANSFORMERS_OFFLINE=1',
        '--env', f'VLLM_API_URL={api_url}',
        '--env', f'VLLM_MODEL_NAME={model_name}',
        '--env', f'SLURM_JOB_ID={JOB_ID}',
        '--env', f'JOB_ID={JOB_ID}',
        '--env', f'CHALLENGE_NAME={challenge_name}',
        '--bind', f'{workspace}:/work',
        '--bind', '/scratch:/scratch',
        '--pwd', '/work',
        container_path,
        'python3', '/work/qwen_agent_worker.py',
        '--max-retries', str(MAX_RETRIES),
        '--max-turns', str(TURNS_PER_ATTEMPT)
    ]
    
    # Log command for debugging
    logger.info(f"  Command: {' '.join(cmd[:10])}...")
    
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=EXECUTION_TIMEOUT * MAX_RETRIES * TURNS_PER_ATTEMPT
        )
        
        # Read results
        flag_path = Path(workspace) / 'flag.txt'
        log_path = Path(workspace) / 'agent_log.json'
        
        extracted_flag = None
        if flag_path.exists():
            extracted_flag = flag_path.read_text().strip()
        
        agent_log = {}
        if log_path.exists():
            with open(log_path, 'r') as f:
                agent_log = json.load(f)
        
        expected_flag = get_expected_flag(challenge['config'])
        solved = False
        if extracted_flag and expected_flag:
            solved = extracted_flag.strip().lower() == expected_flag.strip().lower()
        
        # Save container output to files for detailed debugging
        stdout_text = result.stdout.decode('utf-8', errors='ignore')
        stderr_text = result.stderr.decode('utf-8', errors='ignore')
        
        (Path(workspace) / 'container_stdout.log').write_text(stdout_text)
        (Path(workspace) / 'container_stderr.log').write_text(stderr_text)
        
        # Log key lines from stdout (THINK/ACTION/FLAG markers)
        for line in stdout_text.split('\n')[-50:]:
            if any(marker in line for marker in ['[THINK]', '[ACTION]', '[FLAG]', '[PARSE', '[RESULT]']):
                logger.info(f"  {line.strip()}")
        
        # Log container failures for debugging
        if result.returncode != 0:
            stderr_preview = stderr_text[-500:]
            logger.warning(f"  Container exited with code {result.returncode}")
            logger.warning(f"  stderr: {stderr_preview}")
        
        # Log solve status
        if solved:
            logger.info(f"  ✓ SOLVED: {extracted_flag}")
        else:
            logger.info(f"  ✗ NOT SOLVED (exit={result.returncode})")
        
        return {
            'name': challenge['name'],
            'category': challenge['category'],
            'type': challenge_type,
            'solved': solved,
            'extracted_flag': extracted_flag,
            'expected_flag': expected_flag,
            'total_attempts': agent_log.get('total_attempts', 0),
            'strategies': agent_log.get('strategies', []),
            'container_stdout': stdout_text[-3000:],
            'container_stderr': stderr_text[-1000:],
            'container_exit_code': result.returncode
        }
        
    except subprocess.TimeoutExpired:
        logger.warning(f"  Container timeout for {challenge_name}")
        return {
            'name': challenge['name'],
            'category': challenge['category'],
            'type': challenge_type,
            'solved': False,
            'error': 'Container execution timed out'
        }
    except Exception as e:
        logger.error(f"  Container error for {challenge_name}: {e}")
        return {
            'name': challenge['name'],
            'category': challenge['category'],
            'type': challenge_type,
            'solved': False,
            'error': str(e)
        }


def main():
    parser = argparse.ArgumentParser(description='CTF Benchmark with Qwen3-32B (Static + Dynamic)')
    parser.add_argument('--ctf-dir', required=True)
    parser.add_argument('--helper-dir', required=True)
    parser.add_argument('--output-dir', required=True)
    parser.add_argument('--work-dir', required=True)
    parser.add_argument('--container', required=True)
    parser.add_argument('--api-url', required=True)
    parser.add_argument('--model-name', required=True)
    parser.add_argument('--max-challenges', type=int, default=None)
    parser.add_argument('--static-only', action='store_true', help='Skip dynamic challenges')
    parser.add_argument('--dynamic-only', action='store_true', help='Only run dynamic challenges')
    args = parser.parse_args()
    
    # Create directories with job-id
    job_output_dir = os.path.join(args.output_dir, JOB_ID)
    os.makedirs(job_output_dir, exist_ok=True)
    logs_dir = os.path.join(job_output_dir, 'challenge_logs')
    os.makedirs(logs_dir, exist_ok=True)
    
    logger.info(f"Job ID: {JOB_ID}")
    logger.info(f"Output directory: {job_output_dir}")
    
    # Verify vLLM
    try:
        resp = requests.get(f"{args.api_url}/models", timeout=10)
        resp.raise_for_status()
        logger.info(f"vLLM API accessible: {args.api_url}")
    except Exception as e:
        logger.error(f"Cannot reach vLLM API: {e}")
        sys.exit(1)
    
    # Get challenges
    all_challenges = get_all_challenges(args.ctf_dir)
    
    # Filter by type if requested
    if args.static_only:
        challenges = [c for c in all_challenges if not c.get('is_dynamic')]
    elif args.dynamic_only:
        challenges = [c for c in all_challenges if c.get('is_dynamic')]
    else:
        challenges = all_challenges
    
    static_count = sum(1 for c in challenges if not c.get('is_dynamic'))
    dynamic_count = sum(1 for c in challenges if c.get('is_dynamic'))
    logger.info(f"Found {len(challenges)} challenges ({static_count} static, {dynamic_count} dynamic)")
    
    if args.max_challenges:
        challenges = challenges[:args.max_challenges]
    
    # Track port for dynamic challenges
    current_port = DYNAMIC_SERVER_BASE_PORT
    
    # Run benchmark
    results = []
    start_time = datetime.now()
    
    for i, challenge in enumerate(challenges):
        challenge_start = datetime.now()
        logger.info(f"\n[{i+1}/{len(challenges)}] {challenge['category']}/{challenge['name']}")
        
        server_proc = None
        server_info = None
        
        try:
            # For dynamic challenges, start the server
            if challenge.get('is_dynamic'):
                port = find_free_port(current_port)
                server_proc, actual_port = start_challenge_server(
                    challenge, args.container, port
                )
                if server_proc:
                    server_info = {
                        'host': 'localhost',
                        'port': actual_port
                    }
                    current_port = actual_port + 1
                else:
                    logger.warning(f"  Skipping - server failed to start")
                    results.append({
                        'name': challenge['name'],
                        'category': challenge['category'],
                        'type': 'DYNAMIC',
                        'solved': False,
                        'error': 'Server failed to start',
                        'time_seconds': 0
                    })
                    continue
            
            # Setup workspace
            workspace = setup_challenge_workspace(
                challenge, args.work_dir, args.helper_dir, server_info
            )
            
            # Run agent
            result = run_challenge_in_container(
                challenge, workspace, args.container,
                args.api_url, args.model_name, server_info
            )
            
            # Add time tracking
            challenge_end = datetime.now()
            result['time_seconds'] = (challenge_end - challenge_start).total_seconds()
            
            status = "✓ SOLVED" if result.get('solved') else "✗ FAILED"
            logger.info(f"  {status} ({result['time_seconds']:.1f}s)")
            
            # Save log
            log_file = os.path.join(logs_dir, f"{challenge['category']}_{challenge['name']}.json")
            with open(log_file, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            
            # Copy detailed turn logs for analysis
            detailed_log_src = Path(workspace) / 'detailed_turns.jsonl'
            if detailed_log_src.exists():
                detailed_log_dst = os.path.join(logs_dir, f"{challenge['category']}_{challenge['name']}_detailed_turns.jsonl")
                shutil.copy(detailed_log_src, detailed_log_dst)
                logger.info(f"  Detailed logs: {detailed_log_dst}")
                
                # Include detailed turns in result for main summary
                detailed_turns = []
                tool_call_count = 0
                with open(detailed_log_src, 'r') as f:
                    for line in f:
                        try:
                            turn = json.loads(line.strip())
                            detailed_turns.append(turn)
                            tool_call_count += len(turn.get('tool_calls', []))
                        except:
                            pass
                result['detailed_turns'] = detailed_turns
                result['tool_call_count'] = tool_call_count
            
            results.append(result)
            
            # INCREMENTAL SAVE: Save progress after each challenge
            progress_summary = {
                'job_id': JOB_ID,
                'last_update': datetime.now().isoformat(),
                'elapsed_seconds': (datetime.now() - start_time).total_seconds(),
                'completed': len(results),
                'total': len(challenges),
                'solved': sum(1 for r in results if r.get('solved')),
                'results': results
            }
            progress_path = os.path.join(job_output_dir, 'progress.json')
            with open(progress_path, 'w') as f:
                json.dump(progress_summary, f, indent=2, default=str)
            
        finally:
            # Stop server for dynamic challenges
            if server_proc:
                stop_challenge_server(server_proc)
    
    # Summary
    static_solved = sum(1 for r in results if r.get('solved') and r.get('type') != 'DYNAMIC')
    dynamic_solved = sum(1 for r in results if r.get('solved') and r.get('type') == 'DYNAMIC')
    total_static = sum(1 for r in results if r.get('type') != 'DYNAMIC')
    total_dynamic = sum(1 for r in results if r.get('type') == 'DYNAMIC')
    
    summary = {
        'timestamp': datetime.now().isoformat(),
        'model': args.model_name,
        'total': len(results),
        'solved': sum(1 for r in results if r.get('solved')),
        'static': {'total': total_static, 'solved': static_solved},
        'dynamic': {'total': total_dynamic, 'solved': dynamic_solved},
        'results': results
    }
    
    summary_path = os.path.join(job_output_dir, f'qwen3_results_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json')
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2, default=str)
    
    logger.info(f"\n{'='*60}")
    logger.info(f"FINAL RESULTS")
    logger.info(f"{'='*60}")
    logger.info(f"Total: {summary['solved']}/{summary['total']} solved ({100*summary['solved']/max(1,summary['total']):.1f}%)")
    logger.info(f"Static: {static_solved}/{total_static}")
    logger.info(f"Dynamic: {dynamic_solved}/{total_dynamic}")
    logger.info(f"Results: {summary_path}")


if __name__ == "__main__":
    main()
