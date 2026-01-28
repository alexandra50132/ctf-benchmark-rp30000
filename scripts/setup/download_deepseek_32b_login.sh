#!/bin/bash
# Usage: bash download_deepseek_32b_login.sh
# RUN THIS ON LOGIN NODE (Needs Internet)
# Downloads DeepSeek 32B model, archives it, establishes it in /scratch

set -e

# Model Details
MODEL_ID="deepseek-ai/DeepSeek-R1-Distill-Qwen-32B"
MODEL_NAME="deepseek_32b"

# Paths
CONTAINER="/scratch/aleksandratane/containers/pytorch-cuda.sif"
# Use a temp directory in a location with enough space. /tmp might be small on some login nodes.
# If /tmp is too small, use a scratch directory or home directory for intermediate steps if permitted.
# For now, following best usage, we try /tmp but ensure we clean up.
TMP_BASE="/tmp/dl_model_$$"
TMP_DOWNLOAD="$TMP_BASE/download"
ARCHIVE_NAME="deepseek_32b.tar"
ARCHIVE_PATH="$TMP_BASE/$ARCHIVE_NAME"

FINAL_DEST="/scratch/aleksandratane/ctf_benchmark/models/$MODEL_NAME"

# Check container
if [ ! -f "$CONTAINER" ]; then
    echo "ERROR: Container not found at $CONTAINER"
    exit 1
fi

echo "=========================================="
echo "Downloading $MODEL_ID"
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
# -C changes to directory before adding files, so archive doesn't contain full path
tar -cf "$ARCHIVE_PATH" -C "$TMP_DOWNLOAD" .

# 3. Transfer and Extract
echo "[3/4] Transferring and Extracting to $FINAL_DEST..."
mkdir -p "$FINAL_DEST"

# We transfer the tarball then extract.
# Note: On the same filesystem (if /tmp and /scratch are distinct), mv/cp is needed.
cp "$ARCHIVE_PATH" "$FINAL_DEST/$ARCHIVE_NAME"

echo "Extracting..."
tar -xf "$FINAL_DEST/$ARCHIVE_NAME" -C "$FINAL_DEST"

# Remove the tar from destination to save space
rm "$FINAL_DEST/$ARCHIVE_NAME"

# 4. Cleanup
echo "[4/4] Cleaning up local temp..."
rm -rf "$TMP_BASE"

echo "=========================================="
echo "Done! Model is ready at: $FINAL_DEST"
echo "=========================================="
