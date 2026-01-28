#!/bin/bash
# Usage: bash download_qwen2.5_72b_login.sh
# RUN THIS DIRECTLY ON LOGIN NODE (not inside container)
# Downloads Qwen2.5-72B-Instruct model using container's pip

set -e

# Model Details
MODEL_ID="Qwen/Qwen2.5-72B-Instruct"
MODEL_NAME="qwen2.5_72b"

# Paths
CONTAINER="/scratch/aleksandratane/containers/pytorch-cuda.sif"
FINAL_DEST="/scratch/aleksandratane/ctf_benchmark/models/$MODEL_NAME"
HF_CACHE="/scratch/aleksandratane/ctf_benchmark/hf_cache"

echo "=========================================="
echo "Downloading $MODEL_ID"
echo "=========================================="
echo "Destination: $FINAL_DEST"
echo "Using container: $CONTAINER"
echo "=========================================="

mkdir -p "$FINAL_DEST"
mkdir -p "$HF_CACHE"

# Download using container (which has pip/huggingface_hub)
echo "[1/1] Downloading to $FINAL_DEST..."
apptainer exec \
    --bind "$FINAL_DEST:$FINAL_DEST" \
    --bind "$HF_CACHE:$HF_CACHE" \
    "$CONTAINER" bash -c "
        export HF_HOME=$HF_CACHE
        pip install -q huggingface_hub[cli] 2>/dev/null || true
        huggingface-cli download '$MODEL_ID' \
            --local-dir '$FINAL_DEST' \
            --local-dir-use-symlinks False
    "

echo "=========================================="
echo "Done! Model is ready at: $FINAL_DEST"
ls -lh "$FINAL_DEST"
echo "=========================================="
