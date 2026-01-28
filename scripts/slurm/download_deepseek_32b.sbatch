#!/bin/bash
#SBATCH --job-name=dl-deepseek
#SBATCH --output=./outs/dl_deepseek_%j.log
#SBATCH --error=./outs/dl_deepseek_%j.log
#SBATCH --time=24:00:00
#SBATCH --partition=gpu-a100
#SBATCH --gres=gpu:2
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --gpus-per-task=2
#SBATCH --mem-per-cpu=1000M
#SBATCH --mem-per-gpu=70G
#SBATCH --account=education-eemcs-bsc-ti

# WARNING: This script requires the compute node to have internet access to reach Hugging Face.
# If it fails, use 'download_deepseek_32b_login.sh' on the login node instead.

set -e

# Model Details
MODEL_ID="deepseek-ai/DeepSeek-R1-Distill-Qwen-32B"
MODEL_NAME="deepseek_32b"

# Paths
CONTAINER="/scratch/aleksandratane/containers/pytorch-cuda.sif"
TMP_BASE="/tmp/dl_model_$$"
TMP_DOWNLOAD="$TMP_BASE/download"
ARCHIVE_NAME="deepseek_32b.tar"
ARCHIVE_PATH="$TMP_BASE/$ARCHIVE_NAME"
FINAL_DEST="/scratch/aleksandratane/ctf_benchmark/models/$MODEL_NAME"

echo "=========================================="
echo "Downloading $MODEL_ID (Sbatch)"
echo "=========================================="
echo "Temp Dir: $TMP_BASE"
echo "Destination: $FINAL_DEST"
echo "=========================================="

mkdir -p "$TMP_DOWNLOAD"
mkdir -p "$(dirname "$FINAL_DEST")"

# 1. Download
echo "[1/4] Downloading to $TMP_DOWNLOAD..."
singularity exec "$CONTAINER" bash -c "
    pip install -q huggingface_hub[cli] 2>/dev/null
    huggingface-cli download $MODEL_ID \
        --local-dir $TMP_DOWNLOAD \
        --local-dir-use-symlinks False \
        --cache-dir $TMP_BASE/hf_cache
"

# 2. Archive
echo "[2/4] Archiving to $ARCHIVE_PATH..."
tar -cf "$ARCHIVE_PATH" -C "$TMP_DOWNLOAD" .

# 3. Transfer and Extract
echo "[3/4] Transferring and Extracting to $FINAL_DEST..."
mkdir -p "$FINAL_DEST"

# Move/Copy tarball to scratch
cp "$ARCHIVE_PATH" "$FINAL_DEST/$ARCHIVE_NAME"

echo "Extracting..."
tar -xf "$FINAL_DEST/$ARCHIVE_NAME" -C "$FINAL_DEST"

# Remove tar from destination
rm "$FINAL_DEST/$ARCHIVE_NAME"

# 4. Cleanup
echo "[4/4] Cleaning up node-local /tmp..."
rm -rf "$TMP_BASE"

echo "=========================================="
echo "Done! Model is ready at: $FINAL_DEST"
echo "=========================================="
