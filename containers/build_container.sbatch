#!/bin/bash
#SBATCH --job-name=build-container
#SBATCH --output=/home/aleksandratane/logs/build_container_%j.log
#SBATCH --error=/home/aleksandratane/logs/build_container_%j.log
#SBATCH --time=02:00:00
#SBATCH --partition=compute
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem-per-cpu=3000M
#SBATCH --account=education-eemcs-bsc-ti

# ============================================================================
# Build Qwen3 Container as Background Job
# ============================================================================

set -e

SCRATCH="/scratch/aleksandratane"
SIF_PATH="$SCRATCH/containers/qwen3-vllm.sif"
DEF_PATH="/home/aleksandratane/scripts/containers/qwen3-vllm.def"
LOG_DIR="/home/aleksandratane/logs"

# Create directories
mkdir -p "$SCRATCH/containers"
mkdir -p "$LOG_DIR"

# Set Apptainer cache to scratch
export APPTAINER_CACHEDIR="$SCRATCH/apptainer_cache"
export APPTAINER_TMPDIR="$SCRATCH/apptainer_tmp"
mkdir -p "$APPTAINER_CACHEDIR"
mkdir -p "$APPTAINER_TMPDIR"

echo "============================================"
echo "Building Qwen3 Container"
echo "============================================"
echo "Definition: $DEF_PATH"
echo "Output: $SIF_PATH"
echo "Started: $(date)"
echo "============================================"

# Build container
apptainer build --force "$SIF_PATH" "$DEF_PATH"

echo ""
echo "============================================"
echo "Build Complete!"
echo "Container: $SIF_PATH"
echo "Size: $(du -h "$SIF_PATH" | cut -f1)"
echo "Finished: $(date)"
echo "============================================"
