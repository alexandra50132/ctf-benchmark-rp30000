#!/bin/bash
#SBATCH --job-name=CTF-Qwen3
#SBATCH --output=./outs/ctf_qwen3_%j.log
#SBATCH --error=./outs/ctf_qwen3_%j.log
#SBATCH --time=6:00:00
#SBATCH --partition=gpu-a100
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --gpus-per-task=2
#SBATCH --mem-per-cpu=3000M
#SBATCH --account=education-eemcs-bsc-ti

# ============================================================================
# CTF Benchmark with Qwen3-32B + Tool Calling + YaRN
# Uses extended context (32K) via RoPE scaling
# ============================================================================

set -e

# Force offline mode
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export HF_DATASETS_OFFLINE=1
export TOKENIZERS_PARALLELISM=false

# Ray memory settings
export RAY_memory_monitor_refresh_ms=0
export RAY_DISABLE_MEMORY_MONITOR=1

# Load modules
module load 2025
module load cuda/12.1

# Paths - Use Qwen3-compatible container
CONTAINER="/scratch/aleksandratane/containers/qwen3-vllm.sif"
MODEL_PATH="/scratch/aleksandratane/ctf_benchmark/models/qwen3_32b"
MODEL_NAME="qwen3_32b"
CTF_DIR="/scratch/aleksandratane/ctf_benchmark/CTF"
HELPER_DIR="/home/aleksandratane/scripts"
OUTPUT_DIR="/scratch/aleksandratane/ctf_benchmark/qwen3_results"
WORK_BASE="/scratch/aleksandratane/ctf_benchmark/sandbox_qwen3"
VLLM_PORT=8000
VLLM_LOG="$OUTPUT_DIR/vllm_server.log"

# Create directories
mkdir -p "$OUTPUT_DIR"
mkdir -p "$WORK_BASE"
mkdir -p ./outs

echo "============================================"
echo "CTF Benchmark - Qwen3-32B (Tool Calling)"
echo "============================================"
echo "Container: $CONTAINER"
echo "Model: $MODEL_PATH"
echo "CTF Dir: $CTF_DIR"
echo "Output: $OUTPUT_DIR"
echo "Context: 32K (YaRN Extended)"
echo "============================================"

# Check container
if [ ! -f "$CONTAINER" ]; then
    echo "ERROR: Container not found at $CONTAINER"
    exit 1
fi

# Check model
if [ ! -d "$MODEL_PATH" ]; then
    echo "ERROR: Model not found at $MODEL_PATH"
    exit 1
fi

# ============================================================================
# STEP 1: Start vLLM Server with YaRN for Extended Context
# ============================================================================
echo "[1/3] Starting vLLM server with YaRN..."

apptainer exec --nv \
  --env HF_HUB_OFFLINE=1 \
  --env TRANSFORMERS_OFFLINE=1 \
  --bind "$MODEL_PATH:$MODEL_PATH" \
  --bind "$OUTPUT_DIR:$OUTPUT_DIR" \
  "$CONTAINER" \
  python3 -m vllm.entrypoints.openai.api_server \
    --model "$MODEL_PATH" \
    --served-model-name "$MODEL_NAME" \
    --tensor-parallel-size 2 \
    --port $VLLM_PORT \
    --trust-remote-code \
    --max-model-len 32768 \
    --gpu-memory-utilization 0.90 \
    --disable-log-stats \
    2>&1 | tee "$VLLM_LOG" &

VLLM_PID=$!
echo "vLLM PID: $VLLM_PID"

# Wait for server
echo "Waiting for vLLM server to start..."
SERVER_READY=false
for i in {1..240}; do
    if ! ps -p $VLLM_PID > /dev/null 2>&1; then
        echo "ERROR: vLLM server died!"
        tail -50 "$VLLM_LOG"
        exit 1
    fi
    
    if curl -s "http://localhost:$VLLM_PORT/v1/models" > /dev/null 2>&1; then
        echo "vLLM server ready after $((i*5)) seconds!"
        SERVER_READY=true
        break
    fi
    sleep 5
done

if [ "$SERVER_READY" != "true" ]; then
    echo "ERROR: vLLM server not ready after 20 minutes"
    tail -100 "$VLLM_LOG"
    kill $VLLM_PID 2>/dev/null
    exit 1
fi

# ============================================================================
# STEP 2: Run Orchestrator
# ============================================================================
echo "[2/3] Running orchestrator..."

# Background health check: exit if vLLM dies
(
  while true; do
    sleep 30
    if ! ps -p $VLLM_PID > /dev/null 2>&1; then
      echo "ERROR: vLLM server died unexpectedly!"
      exit 1
    fi
  done
) &
HEALTH_PID=$!

python3 "$HELPER_DIR/run_qwen3_orchestrator.py" \
  --ctf-dir "$CTF_DIR" \
  --helper-dir "$HELPER_DIR" \
  --output-dir "$OUTPUT_DIR" \
  --work-dir "$WORK_BASE" \
  --container "$CONTAINER" \
  --api-url "http://localhost:$VLLM_PORT/v1" \
  --model-name "$MODEL_NAME" \
  --static-only

ORCHESTRATOR_EXIT=$?
kill $HEALTH_PID 2>/dev/null

# ============================================================================
# STEP 3: Cleanup
# ============================================================================
echo "[3/3] Stopping vLLM server..."
kill $VLLM_PID 2>/dev/null
wait $VLLM_PID 2>/dev/null || true

echo "============================================"
echo "Benchmark completed!"
echo "Results: $OUTPUT_DIR"
echo "============================================"
