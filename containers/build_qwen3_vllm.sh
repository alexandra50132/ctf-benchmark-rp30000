#!/bin/bash
#
# Build Qwen3 Container from Official vLLM Image
# Run on login node: bash build_qwen3_vllm.sh
# Container is built to SCRATCH space
#

set -e

# Configuration - ALL on scratch
SCRATCH="/scratch/aleksandratane"
SIF_PATH="$SCRATCH/containers/qwen3-vllm.sif"
DEF_PATH="qwen3-vllm.def"

echo "============================================"
echo "Building Qwen3 Container (Official vLLM)"
echo "============================================"
echo "Output: $SIF_PATH (on scratch)"
echo "============================================"

# Create directories on scratch
mkdir -p "$SCRATCH/containers"

export APPTAINER_CACHEDIR="$SCRATCH/apptainer_cache"
export APPTAINER_TMPDIR="$SCRATCH/apptainer_tmp"
mkdir -p "$APPTAINER_CACHEDIR"
mkdir -p "$APPTAINER_TMPDIR"

# Build container to scratch
echo ""
echo "[1/1] Building container to scratch (this takes 15-30 min)..."
apptainer build --force "$SIF_PATH" "$DEF_PATH"

echo ""
echo "============================================"
echo "Build Complete!"
echo "Container: $SIF_PATH"
echo "Size: $(du -h "$SIF_PATH" | cut -f1)"
echo "============================================"
echo ""
echo "Test with:"
echo "  apptainer exec --nv $SIF_PATH python -c 'import vllm; print(vllm.__version__)'"
echo ""
echo "Run benchmark:"
echo "  sbatch /home/aleksandratane/scripts/scripts_blue/run_qwen3_vllm.sbatch"
echo "============================================"
