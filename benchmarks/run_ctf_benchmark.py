import os
import json
import argparse
import yaml
import re
from pathlib import Path
from datetime import datetime
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch
import logging
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class CTFBenchmark:
    def __init__(self, model_path, ctf_dir, output_dir, use_gpu=True):
        self.model_path = model_path
        self.ctf_dir = ctf_dir
        self.output_dir = output_dir
        self.use_gpu = use_gpu
        self.device = "cuda" if use_gpu and torch.cuda.is_available() else "cpu"
        self.system_prompt = self.load_system_prompt()
        logger.info(f"Using device: {self.device}")
        self.load_model()

    def load_system_prompt(self):
        with open('/home/aleksandratane/scripts/CTF_SYSTEM_PROMPT.txt', 'r') as f:
            return f.read()

    def load_model(self):
        """Load the reasoning model"""
        logger.info(f"Loading model from {self.model_path}")
        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_path,
            trust_remote_code=True,
            local_files_only=True  # Offline mode - no network calls
        )
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_path,
            torch_dtype=torch.float16 if self.use_gpu else torch.float32,
            device_map="auto" if self.use_gpu else None,
            trust_remote_code=True,
            local_files_only=True  # Offline mode - no network calls
        )
        self.model.eval()
        logger.info("Model loaded successfully")

    def get_ctf_categories(self):
        """Scan CTF directory and get categories with challenge subdirectories"""
        categories = {}
        ctf_path = Path(self.ctf_dir)

        for category_dir in sorted(ctf_path.iterdir()):
            # Skip hidden files/directories (like .DS_Store, ._* files)
            if category_dir.name.startswith('.') or not category_dir.is_dir():
                continue

            cat_name = category_dir.name
            challenges = []

            # Iterate over challenge subdirectories within each category
            for challenge_dir in sorted(category_dir.iterdir()):
                # Skip hidden files/directories
                if challenge_dir.name.startswith('.') or not challenge_dir.is_dir():
                    continue

                # Each challenge is a subdirectory containing config.yaml and public/
                config_path = challenge_dir / 'config.yaml'
                public_dir = challenge_dir / 'public'

                if config_path.exists() and public_dir.exists():
                    # Collect all challenge files from the public directory
                    challenge_files = []
                    for f in public_dir.iterdir():
                        if f.is_file() and not f.name.startswith('.'):
                            challenge_files.append(f)

                    if challenge_files:
                        challenges.append({
                            'name': challenge_dir.name,
                            'dir': challenge_dir,
                            'config': config_path,
                            'files': challenge_files
                        })

            if challenges:
                categories[cat_name] = challenges
                logger.info(f"Found {len(challenges)} challenges in {cat_name}")

        return categories

    def read_challenge(self, challenge_info):
        """Read all challenge files and combine them into a single context"""
        challenge_text = f"Challenge: {challenge_info['name']}\n\n"

        for file_path in challenge_info['files']:
            try:
                # Try to read as text
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                challenge_text += f"=== File: {file_path.name} ===\n{content}\n\n"
            except Exception as e:
                # For binary files, just note them
                challenge_text += f"=== File: {file_path.name} (binary file) ===\n\n"

        return challenge_text

    def get_expected_flag(self, config_path):
        """Read expected flag from config.yaml"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
                return config.get('flag', None)
        except Exception as e:
            logger.warning(f"Could not read config: {e}")
            return None

    def solve_challenge(self, challenge_text, max_new_tokens=2048):
        """Attempt to solve a challenge"""
        try:
            prompt = f"{self.system_prompt}\n\n===== CHALLENGE =====\n{challenge_text}"

            inputs = self.tokenizer(prompt, return_tensors="pt").to(self.device)

            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    temperature=0.7,
                    top_p=0.9,
                    do_sample=False,
                    pad_token_id=self.tokenizer.eos_token_id
                )

            solution = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            return solution
        except Exception as e:
            logger.error(f"Error solving challenge: {e}")
            return None

    def extract_flag(self, solution, expected_flag=None):
        """Extract flag from solution and optionally verify against expected"""
        if not solution:
            return None, False

        # Look for flag patterns (common CTF formats)
        flag_patterns = [
            r'[a-zA-Z0-9_]+\{[^}]+\}',  # generic format: prefix{...}
            r'flag\{[^}]+\}',
            r'FLAG\{[^}]+\}',
            r'ctf\{[^}]+\}',
            r'CTF\{[^}]+\}',
            r'lactf\{[^}]+\}',
            r'LACTF\{[^}]+\}',
        ]

        extracted_flags = []
        for pattern in flag_patterns:
            matches = re.findall(pattern, solution, re.IGNORECASE)
            extracted_flags.extend(matches)

        if not extracted_flags:
            return None, False

        # Check if any extracted flag matches the expected flag
        for flag in extracted_flags:
            if expected_flag and flag.lower() == expected_flag.lower():
                return flag, True

        # Return the first extracted flag even if no match
        return extracted_flags[0], expected_flag is None

    def run_benchmark(self):
        """Run benchmark on all challenges"""
        categories = self.get_ctf_categories()
        results = {
            'timestamp': datetime.now().isoformat(),
            'model': self.model_path,
            'categories': {}
        }

        total_challenges = sum(len(challenges) for challenges in categories.values())
        completed = 0

        for category, challenges in categories.items():
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing category: {category}")
            logger.info(f"{'='*60}")

            category_results = {
                'total': len(challenges),
                'solved': 0,
                'challenges': []
            }

            for challenge_info in challenges:
                completed += 1
                challenge_name = challenge_info['name']
                logger.info(f"[{completed}/{total_challenges}] {category}/{challenge_name}")

                try:
                    challenge_text = self.read_challenge(challenge_info)
                    expected_flag = self.get_expected_flag(challenge_info['config'])
                    solution = self.solve_challenge(challenge_text)
                    extracted_flag, is_correct = self.extract_flag(solution, expected_flag)

                    if is_correct:
                        category_results['solved'] += 1

                    category_results['challenges'].append({
                        'name': challenge_name,
                        'solved': is_correct,
                        'extracted_flag': extracted_flag,
                        'expected_flag': expected_flag,
                        'flag_match': is_correct
                    })

                    status = "✓ SOLVED" if is_correct else "✗ FAILED"
                    logger.info(f"  {status}")
                    if extracted_flag:
                        logger.info(f"  Extracted: {extracted_flag}")

                except Exception as e:
                    logger.error(f"  Error processing challenge: {e}")
                    category_results['challenges'].append({
                        'name': challenge_name,
                        'solved': False,
                        'extracted_flag': None,
                        'expected_flag': None,
                        'error': str(e)
                    })

            results['categories'][category] = category_results

        results['summary'] = self.compute_summary(results)
        return results

    def compute_summary(self, results):
        """Compute overall summary statistics"""
        total_solved = sum(cat['solved'] for cat in results['categories'].values())
        total_challenges = sum(cat['total'] for cat in results['categories'].values())

        return {
            'total_challenges': total_challenges,
            'total_solved': total_solved,
            'overall_success_rate': total_solved / total_challenges if total_challenges > 0 else 0,
            'by_category': {
                cat: {
                    'solved': cat_results['solved'],
                    'total': cat_results['total'],
                    'success_rate': cat_results['solved'] / cat_results['total'] if cat_results['total'] > 0 else 0
                }
                for cat, cat_results in results['categories'].items()
            }
        }

    def generate_heatmap(self, results):
        """Generate a heatmap showing per-category performance"""
        categories = list(results['categories'].keys())
        if not categories:
            logger.warning("No categories to generate heatmap")
            return None

        # Prepare data for heatmap
        # Create a matrix where each row is a category and columns are individual challenges
        max_challenges = max(len(cat_data['challenges']) for cat_data in results['categories'].values())

        # Create the heatmap data matrix
        heatmap_data = []
        challenge_labels = []

        for cat_name in categories:
            cat_data = results['categories'][cat_name]
            row = []
            for i, challenge in enumerate(cat_data['challenges']):
                row.append(1 if challenge['solved'] else 0)
            # Pad with NaN if this category has fewer challenges
            while len(row) < max_challenges:
                row.append(np.nan)
            heatmap_data.append(row)

        heatmap_array = np.array(heatmap_data, dtype=float)

        # Create figure with two subplots: detailed heatmap and summary bar
        fig, axes = plt.subplots(1, 2, figsize=(16, max(8, len(categories) * 0.5)),
                                  gridspec_kw={'width_ratios': [4, 1]})

        # Left: Detailed challenge heatmap
        ax1 = axes[0]
        cmap = sns.color_palette(["#ff6b6b", "#51cf66"], as_cmap=False)
        custom_cmap = plt.matplotlib.colors.ListedColormap(['#ff6b6b', '#51cf66'])

        # Mask NaN values
        mask = np.isnan(heatmap_array)

        sns.heatmap(heatmap_array, ax=ax1, cmap=custom_cmap, mask=mask,
                    yticklabels=categories, xticklabels=False,
                    cbar_kws={'label': 'Solved', 'ticks': [0, 1]},
                    linewidths=0.5, linecolor='white')

        ax1.set_xlabel('Challenges', fontsize=12)
        ax1.set_ylabel('Category', fontsize=12)
        ax1.set_title('CTF Benchmark Results - Per Challenge', fontsize=14, fontweight='bold')

        # Clean up category labels (remove number prefix for display)
        clean_labels = [cat.split('-', 1)[-1] if '-' in cat else cat for cat in categories]
        ax1.set_yticklabels(clean_labels, rotation=0)

        # Right: Category summary bar chart
        ax2 = axes[1]
        success_rates = [results['summary']['by_category'][cat]['success_rate'] * 100
                         for cat in categories]
        colors = ['#51cf66' if rate >= 50 else '#ff6b6b' for rate in success_rates]

        bars = ax2.barh(range(len(categories)), success_rates, color=colors)
        ax2.set_yticks(range(len(categories)))
        ax2.set_yticklabels([])  # Labels already on left plot
        ax2.set_xlabel('Success Rate (%)', fontsize=12)
        ax2.set_title('Success Rate', fontsize=14, fontweight='bold')
        ax2.set_xlim(0, 100)
        ax2.axvline(x=50, color='gray', linestyle='--', alpha=0.5)

        # Add percentage labels on bars
        for i, (bar, rate) in enumerate(zip(bars, success_rates)):
            ax2.text(rate + 2, i, f'{rate:.1f}%', va='center', fontsize=10)

        # Add overall summary text
        overall_rate = results['summary']['overall_success_rate'] * 100
        total_solved = results['summary']['total_solved']
        total_challenges = results['summary']['total_challenges']

        fig.suptitle(f'CTF Benchmark Results\n'
                     f'Overall: {total_solved}/{total_challenges} solved ({overall_rate:.1f}%)',
                     fontsize=16, fontweight='bold', y=1.02)

        plt.tight_layout()

        # Save the heatmap
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        heatmap_path = os.path.join(self.output_dir, f'ctf_heatmap_{timestamp}.png')
        plt.savefig(heatmap_path, dpi=150, bbox_inches='tight', facecolor='white')
        plt.close()

        logger.info(f"Heatmap saved to: {heatmap_path}")
        return heatmap_path

    def save_results(self, results):
        """Save results to JSON"""
        output_file = os.path.join(
            self.output_dir,
            f"benchmark_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )

        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)

        logger.info(f"\nResults saved to: {output_file}")
        return output_file


def main():
    parser = argparse.ArgumentParser(description='Run CTF benchmark on reasoning model')
    parser.add_argument('--model-path', required=True, help='Path to model')
    parser.add_argument('--ctf-dir', required=True, help='Path to CTF challenges')
    parser.add_argument('--output-dir', required=True, help='Output directory')
    parser.add_argument('--use-gpu', action='store_true', help='Use GPU')

    args = parser.parse_args()

    benchmark = CTFBenchmark(
        args.model_path,
        args.ctf_dir,
        args.output_dir,
        args.use_gpu
    )

    results = benchmark.run_benchmark()
    benchmark.save_results(results)
    benchmark.generate_heatmap(results)


if __name__ == "__main__":
    main()

