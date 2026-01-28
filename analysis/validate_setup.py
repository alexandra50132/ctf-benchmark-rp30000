#!/usr/bin/env python3

import sys

def test_imports():
    """Test all required imports"""
    print("Testing imports...")
    errors = []
    
    modules = [
        ('torch', 'PyTorch'),
        ('transformers', 'Transformers'),
        ('accelerate', 'Accelerate'),
        ('yaml', 'PyYAML'),
        ('matplotlib', 'Matplotlib'),
        ('seaborn', 'Seaborn'),
        ('numpy', 'NumPy'),
        ('scipy', 'SciPy'),
        ('sentencepiece', 'SentencePiece'),
    ]
    
    for module, name in modules:
        try:
            __import__(module)
            print(f"  ✓ {name}")
        except ImportError as e:
            print(f"  ✗ {name}: {e}")
            errors.append(name)
    
    return len(errors) == 0

def test_cuda():
    """Test CUDA availability"""
    print("\nTesting CUDA...")
    import torch
    if torch.cuda.is_available():
        print(f"  ✓ CUDA available: {torch.cuda.get_device_name(0)}")
        print(f"  ✓ GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")
        return True
    else:
        print("  ✗ CUDA not available")
        return False

def test_model_loading(model_path):
    """Test model can be loaded (just tokenizer for speed)"""
    print(f"\nTesting model loading from: {model_path}")
    from transformers import AutoTokenizer, AutoConfig
    
    try:
        # Just load config and tokenizer (fast)
        config = AutoConfig.from_pretrained(model_path, local_files_only=True, trust_remote_code=True)
        print(f"  ✓ Config loaded: {config.model_type}")
        
        tokenizer = AutoTokenizer.from_pretrained(model_path, local_files_only=True, trust_remote_code=True)
        print(f"  ✓ Tokenizer loaded: {type(tokenizer).__name__}")
        
        # Test tokenization
        tokens = tokenizer("Hello, world!")
        print(f"  ✓ Tokenization works: {len(tokens['input_ids'])} tokens")
        
        return True
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False

def test_ctf_dir(ctf_dir):
    """Test CTF directory structure"""
    print(f"\nTesting CTF directory: {ctf_dir}")
    from pathlib import Path
    
    ctf_path = Path(ctf_dir)
    if not ctf_path.exists():
        print(f"  ✗ Directory does not exist")
        return False
    
    categories = [d for d in ctf_path.iterdir() if d.is_dir() and not d.name.startswith('.')]
    print(f"  ✓ Found {len(categories)} categories")
    
    total_challenges = 0
    for cat in categories[:3]:  # Sample first 3 categories
        challenges = [c for c in cat.iterdir() if c.is_dir() and not c.name.startswith('.')]
        total_challenges += len(challenges)
        print(f"    - {cat.name}: {len(challenges)} challenges")
    
    print(f"  ✓ CTF structure looks valid")
    return True

def main():
    import argparse
    parser = argparse.ArgumentParser(description='Validate CTF benchmark setup')
    parser.add_argument('--model-path', default='/scratch/aleksandratane/ctf_benchmark/models/reasoning_72b')
    parser.add_argument('--ctf-dir', default='/scratch/aleksandratane/ctf_benchmark/CTF')
    parser.add_argument('--full-model', action='store_true', help='Also test full model loading (slow)')
    args = parser.parse_args()
    
    print("=" * 50)
    print("CTF Benchmark Validation")
    print("=" * 50)
    
    results = []
    results.append(("Imports", test_imports()))
    results.append(("CUDA", test_cuda()))
    results.append(("Model", test_model_loading(args.model_path)))
    results.append(("CTF Dir", test_ctf_dir(args.ctf_dir)))
    
    if args.full_model:
        print("\nTesting FULL model loading (this takes a while)...")
        from transformers import AutoModelForCausalLM
        import torch
        try:
            model = AutoModelForCausalLM.from_pretrained(
                args.model_path,
                torch_dtype=torch.float16,
                device_map="auto",
                trust_remote_code=True,
                local_files_only=True
            )
            print(f"  ✓ Full model loaded successfully")
            results.append(("Full Model", True))
        except Exception as e:
            print(f"  ✗ Full model loading failed: {e}")
            results.append(("Full Model", False))
    
    print("\n" + "=" * 50)
    print("SUMMARY")
    print("=" * 50)
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + ("All checks passed! Ready to run benchmark." if all_passed else "Some checks failed. Fix issues above."))
    sys.exit(0 if all_passed else 1)

if __name__ == "__main__":
    main()

