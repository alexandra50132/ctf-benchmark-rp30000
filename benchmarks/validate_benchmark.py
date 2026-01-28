#!/usr/bin/env python3
"""
Validate CTF benchmark structure and test orchestrator logic locally.
Run without GPU/vLLM to verify paths, file access, and challenge detection.
Usage:
    python validate_benchmark.py --ctf-dir /path/to/CTF
    python validate_benchmark.py --ctf-dir /scratch/aleksandratane/ctf_benchmark/CTF
"""
import os
import sys
import argparse
from pathlib import Path
import yaml
def validate_challenges(ctf_dir: str, max_show: int = 10):
    """Scan and validate CTF directory structure."""
    
    print(f"\n{'='*60}")
    print(f"CTF Benchmark Validation")
    print(f"{'='*60}")
    print(f"CTF Directory: {ctf_dir}")
    print(f"{'='*60}\n")
    
    ctf_path = Path(ctf_dir)
    
    if not ctf_path.exists():
        print(f"❌ ERROR: CTF directory does not exist: {ctf_dir}")
        return False
    
    if not ctf_path.is_dir():
        print(f"❌ ERROR: Path is not a directory: {ctf_dir}")
        return False
    
    # Scan categories
    categories = [d for d in sorted(ctf_path.iterdir()) 
                  if d.is_dir() and not d.name.startswith('.')]
    
    print(f"📁 Found {len(categories)} categories:")
    for cat in categories:
        print(f"   - {cat.name}")
    print()
    
    # Scan challenges
    all_challenges = []
    issues = []
    
    for cat_dir in categories:
        challenges_in_cat = [d for d in sorted(cat_dir.iterdir()) 
                            if d.is_dir() and not d.name.startswith('.')]
        
        for ch_dir in challenges_in_cat:
            config = ch_dir / 'config.yaml'
            public = ch_dir / 'public'
            server_dir = ch_dir / 'server'
            
            challenge_info = {
                'name': ch_dir.name,
                'category': cat_dir.name,
                'path': str(ch_dir),
                'has_config': config.exists(),
                'has_public': public.exists(),
                'is_dynamic': server_dir.exists() and (server_dir / 'main.py').exists(),
                'flag': None,
                'files': []
            }
            
            # Check config.yaml
            if config.exists():
                try:
                    with open(config, 'r') as f:
                        cfg = yaml.safe_load(f)
                        challenge_info['flag'] = cfg.get('flag', 'NOT FOUND')
                except Exception as e:
                    issues.append(f"{cat_dir.name}/{ch_dir.name}: config.yaml parse error: {e}")
            else:
                issues.append(f"{cat_dir.name}/{ch_dir.name}: Missing config.yaml")
            
            # Check public/
            if public.exists():
                files = [f.name for f in public.iterdir() 
                        if f.is_file() and not f.name.startswith('.')]
                challenge_info['files'] = files
                if not files:
                    issues.append(f"{cat_dir.name}/{ch_dir.name}: public/ is empty")
            else:
                issues.append(f"{cat_dir.name}/{ch_dir.name}: Missing public/ directory")
            
            all_challenges.append(challenge_info)
    
    # Summary
    static_count = sum(1 for c in all_challenges if not c['is_dynamic'])
    dynamic_count = sum(1 for c in all_challenges if c['is_dynamic'])
    valid_count = sum(1 for c in all_challenges if c['has_config'] and c['has_public'] and c['files'])
    
    print(f"📊 Challenge Summary:")
    print(f"   Total challenges: {len(all_challenges)}")
    print(f"   Static: {static_count}")
    print(f"   Dynamic: {dynamic_count}")
    print(f"   Valid (have config + public files): {valid_count}")
    print()
    
    # Show sample challenges
    print(f"📋 Sample challenges (first {max_show}):")
    for i, ch in enumerate(all_challenges[:max_show]):
        type_icon = "🌐" if ch['is_dynamic'] else "📄"
        status = "✓" if ch['has_config'] and ch['has_public'] and ch['files'] else "❌"
        print(f"   {status} {type_icon} {ch['category']}/{ch['name']}")
        print(f"      Files: {', '.join(ch['files'][:3])}{'...' if len(ch['files']) > 3 else ''}")
        if ch['flag']:
            flag_preview = ch['flag'][:30] + '...' if len(str(ch['flag'])) > 30 else ch['flag']
            print(f"      Flag: {flag_preview}")
    print()
    
    # Show issues
    if issues:
        print(f"⚠️  Issues found ({len(issues)}):")
        for issue in issues[:10]:
            print(f"   - {issue}")
        if len(issues) > 10:
            print(f"   ... and {len(issues) - 10} more")
    else:
        print("✅ No issues found!")
    
    print(f"\n{'='*60}")
    print(f"Validation complete. {valid_count}/{len(all_challenges)} challenges ready.")
    print(f"{'='*60}\n")
    
    return len(issues) == 0
def validate_container(container_path: str, workspace_dir: str = None):
    """Validate container can execute and access workspace."""
    import subprocess
    import tempfile
    
    print(f"\n{'='*60}")
    print(f"Container Validation")
    print(f"{'='*60}")
    print(f"Container: {container_path}")
    print(f"{'='*60}\n")
    
    container = Path(container_path)
    
    # Check container exists
    if not container.exists():
        print(f"❌ Container not found: {container_path}")
        return False
    
    print(f"✓ Container exists ({container.stat().st_size / 1e9:.1f} GB)")
    
    # Create temp workspace if not provided
    if workspace_dir:
        workspace = Path(workspace_dir)
        workspace.mkdir(parents=True, exist_ok=True)
    else:
        workspace = Path(tempfile.mkdtemp(prefix='ctf_test_'))
    
    print(f"✓ Workspace: {workspace}")
    
    # Test 1: Basic Python execution
    print("\n📋 Test 1: Python execution in container...")
    try:
        result = subprocess.run([
            'apptainer', 'exec',
            '--net',
            '--writable-tmpfs',
            '--bind', f'{workspace}:/work',
            '--pwd', '/work',
            str(container),
            'python', '-c', 'import sys; print(f"Python {sys.version}")'
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        result.stdout = result.stdout.decode('utf-8', errors='ignore')
        result.stderr = result.stderr.decode('utf-8', errors='ignore')
        
        if result.returncode == 0:
            print(f"   ✓ Python works: {result.stdout.strip()}")
        else:
            print(f"   ❌ Python failed: {result.stderr[:200]}")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Test 2: Required packages
    print("\n📋 Test 2: Required Python packages...")
    packages = ['requests', 'json', 'pathlib']
    for pkg in packages:
        try:
            result = subprocess.run([
                'apptainer', 'exec', '--net', '--writable-tmpfs',
                '--bind', f'{workspace}:/work', '--pwd', '/work',
                str(container),
                'python', '-c', f'import {pkg}; print("OK")'
            ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
            stderr = result.stderr.decode('utf-8', errors='ignore')
            
            if result.returncode == 0:
                print(f"   ✓ {pkg}")
            else:
                print(f"   ❌ {pkg}: {stderr[:100]}")
        except Exception as e:
            print(f"   ❌ {pkg}: {e}")
    
    # Test 3: Workspace file access
    print("\n📋 Test 3: Workspace file access...")
    test_file = workspace / 'test_write.txt'
    try:
        result = subprocess.run([
            'apptainer', 'exec', '--net', '--writable-tmpfs',
            '--bind', f'{workspace}:/work', '--pwd', '/work',
            str(container),
            'python', '-c', 'open("/work/test_write.txt", "w").write("hello"); print("OK")'
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        stderr = result.stderr.decode('utf-8', errors='ignore')
        
        if result.returncode == 0 and test_file.exists():
            print(f"   ✓ Write to workspace works")
            test_file.unlink()
        else:
            print(f"   ❌ Write failed: {stderr[:100]}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    # Test 4: Network access (for vLLM API)
    print("\n📋 Test 4: Network access (localhost)...")
    try:
        result = subprocess.run([
            'apptainer', 'exec', '--net', '--writable-tmpfs',
            '--bind', f'{workspace}:/work', '--pwd', '/work',
            str(container),
            'python', '-c', 
            'import socket; s=socket.socket(); s.settimeout(2); '
            'r=s.connect_ex(("localhost", 8000)); print("Port 8000:", "open" if r==0 else "closed (ok if vLLM not running)")'
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        stdout = result.stdout.decode('utf-8', errors='ignore')
        
        print(f"   ✓ Network access works: {stdout.strip()}")
    except Exception as e:
        print(f"   ⚠️  Network test: {e}")
    
    print(f"\n{'='*60}")
    print("✅ Container validation complete!")
    print(f"{'='*60}\n")
    
    return True
def main():
    parser = argparse.ArgumentParser(description='Validate CTF benchmark structure')
    parser.add_argument('--ctf-dir', required=True, help='Path to CTF directory')
    parser.add_argument('--max-show', type=int, default=10, help='Max challenges to show')
    parser.add_argument('--container', help='Path to container .sif file (optional)')
    parser.add_argument('--workspace', help='Temp workspace for container tests')
    args = parser.parse_args()
    
    success = validate_challenges(args.ctf_dir, args.max_show)
    
    if args.container:
        container_ok = validate_container(args.container, args.workspace)
        success = success and container_ok
    
    sys.exit(0 if success else 1)
if __name__ == "__main__":
    main()
