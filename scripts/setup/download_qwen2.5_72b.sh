#!/bin/bash
#
# Download Qwen2.5-72B-Instruct to Scratch
# Run on login node: bash download_qwen2.5_72b.sh
#

set -e

# Configuration
MODEL_ID="Qwen/Qwen2.5-72B-Instruct"
OUTPUT_DIR="/scratch/aleksandratane/ctf_benchmark/models/qwen2.5_72b"
HF_CACHE="/scratch/aleksandratane/ctf_benchmark/hf_cache"
PIP_TARGET="/scratch/aleksandratane/ctf_benchmark/python_packages"

echo "============================================"
echo "Downloading Qwen2.5-72B-Instruct"
echo "============================================"
echo "Model: $MODEL_ID"
echo "Output: $OUTPUT_DIR"
echo "Cache: $HF_CACHE"
echo "============================================"

# Load modules
module load 2025
module load python/3.11.9

# Set environment to use scratch only
export HF_HOME="$HF_CACHE"
export PIP_CACHE_DIR="$HF_CACHE/pip"
export PYTHONPATH="$PIP_TARGET:$PYTHONPATH"

# Create directories
mkdir -p "$HF_CACHE"
mkdir -p "$OUTPUT_DIR"
mkdir -p "$PIP_TARGET"

# Install huggingface_hub to scratch
echo ""
echo "[1/2] Installing huggingface_hub..."
python3 -m pip install --target="$PIP_TARGET" --upgrade huggingface_hub

# Download model
echo ""
echo "[2/2] Downloading model (this will take a while ~140GB)..."
python3 << 'EOF'
import os
os.environ['HF_HOME'] = '/scratch/aleksandratane/ctf_benchmark/hf_cache'

from huggingface_hub import snapshot_download

snapshot_download(
    'Qwen/Qwen2.5-72B-Instruct',
    local_dir='/scratch/aleksandratane/ctf_benchmark/models/qwen2.5_72b',
    local_dir_use_symlinks=False,
    resume_download=True
)
print("Download complete!")
EOF

echo ""
echo "============================================"
echo "Download Complete!"
echo "Model saved to: $OUTPUT_DIR"
ls -lh "$OUTPUT_DIR"
echo "============================================"
