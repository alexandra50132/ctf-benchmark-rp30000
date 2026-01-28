#!/bin/bash
#
# Build Updated Container with Qwen3 Support
# Run on login node: bash build_qwen3_container.sh
#

set -e

# Configuration
SCRATCH_ROOT="/scratch/aleksandratane"
SIF_PATH="$SCRATCH_ROOT/containers/pytorch-vllm-qwen3.sif"
DEF_PATH="pytorch-vllm-qwen3.def"

echo "============================================"
echo "Building Qwen3-Compatible Container"
echo "============================================"
echo "Output: $SIF_PATH"
echo "============================================"

# Create directories
mkdir -p "$SCRATCH_ROOT/containers"

# Set Apptainer cache to scratch
export APPTAINER_CACHEDIR="$SCRATCH_ROOT/apptainer_cache"
export APPTAINER_TMPDIR="$SCRATCH_ROOT/apptainer_tmp"
mkdir -p "$APPTAINER_CACHEDIR"
mkdir -p "$APPTAINER_TMPDIR"

# Build (this takes ~20-30 minutes)
echo ""
echo "[1/1] Building container (this takes 20-30 min)..."
apptainer build --force "$SIF_PATH" "$DEF_PATH"

echo ""
echo "============================================"
echo "Build Complete!"
echo "Container: $SIF_PATH"
echo "============================================"
echo ""
echo "Update your benchmark script to use:"
echo "  CONTAINER=\"$SIF_PATH\""
echo "============================================"
