# CTF Benchmark Framework
This project is part of the CSE3000 course, with author Aleksandra Taneva. The paper is available at https://repository.tudelft.nl/record/uuid:37f889fa-1a26-4015-a160-f9aff2fe58e4
The code is part of https://cse3000-research-project.github.io/2025/Q4

A framework for evaluating Large Language Models (LLMs) on Cryptographic Capture The Flag (CTF) challenges using a ReAct-style agent architecture. Designed to run on HPC clusters with SLURM scheduling and Apptainer/Singularity containers.3


## Repository Structure

```
├── agents/                  # Agent implementations
│   ├── agent_worker.py      # Base agent worker
│   ├── qwen_agent_worker.py # Qwen-specific agent with tool calling
│   └── qwen_tools.py        # Tool definitions for the agent
│
├── benchmarks/              # Benchmark orchestrators
│   ├── run_ctf_benchmark.py       # Main benchmark runner
│   ├── run_qwen3_orchestrator.py  # Qwen3 orchestrator
│   └── validate_benchmark.py      # Benchmark validation
│
├── analysis/                # Analysis and visualization scripts
│   ├── analyze_progress.py  # Progress analysis
│   ├── analyze_qwen_72.py   # Qwen 72B specific analysis
│   └── validate_setup.py    # Setup validation
│
├── containers/              # Apptainer container definitions
│   ├── pytorch-vllm-qwen3.def  # Main container definition
│   ├── build_container.sh      # Container build scripts
│   └── ...
│
├── prompts/                 # System prompts for the agent
│   ├── CTF_QWEN3_PROMPT.txt    # Qwen3 agent prompt
│   └── CTF_SYSTEM_PROMPT.txt   # Base system prompt
│
├── helpers/                 # Runtime helpers (copied into container)
│   ├── helper.py            # Python crypto utilities
│   ├── helper.sage          # SageMath helper
│   └── pwn_helper.py        # Pwn utilities
│
├── scripts/                 # HPC job scripts
│   ├── slurm/               # SLURM batch scripts
│   └── setup/               # Setup scripts (run on login node)
│
├── logs/                    # Benchmark execution logs
│
├── outs/                    # SLURM job output logs
│
└── figures/                 # Generated visualizations
```

## Prerequisites

- Access to an HPC cluster with SLURM and Apptainer/Singularity
- GPU nodes with sufficient VRAM (A100 80GB recommended for 32B+ models)
- Hugging Face account for downloading model weights

### 1. Build the Container

```bash
cd containers
sbatch build_qwen3_vllm.sh
```

### 2. Download Model Weights

```bash
# Run on login node (interactive download)
./scripts/setup/download_qwen3_32b_login.sh

# Or submit as batch job
sbatch scripts/slurm/download_qwen3_32b.sbatch
```

### 3. Run the Benchmark

```bash
sbatch scripts/slurm/run_qwen3_benchmark.sh
```

## Architecture

The framework uses a **ReAct (Reasoning + Acting)** agent pattern:

1. **Orchestrator** (`benchmarks/run_qwen3_orchestrator.py`): Manages challenge execution, spawns agent workers
2. **Agent Worker** (`agents/qwen_agent_worker.py`): Runs inside the container, interacts with the LLM
3. **Tools** (`agents/qwen_tools.py`): Defines available actions (execute_python, execute_sage, read_file, etc.)

```
┌─────────────────────────────────────────────────────────────┐
│                    SLURM Job                                 │
│  ┌───────────────────────────────────────────────────────┐  │
│  │              Orchestrator                              │  │
│  │  • Loads challenges                                    │  │
│  │  • Spawns agent per challenge                          │  │
│  │  • Validates flags                                     │  │
│  └───────────────────┬───────────────────────────────────┘  │
│                      │                                       │
│  ┌───────────────────▼───────────────────────────────────┐  │
│  │          Apptainer Container                          │  │
│  │  ┌─────────────┐    ┌─────────────┐                   │  │
│  │  │ vLLM Server │◄──►│ Agent Worker │                  │  │
│  │  │  (GPU)      │    │  (CPU)       │                  │  │
│  │  └─────────────┘    └─────────────┘                   │  │
│  └───────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Figures

The figures in `figures/` were generated from benchmark runs on the **TU Delft DelftBlue cluster**. To regenerate them:

> **Note:** Paths in the analysis scripts reference cluster-specific locations. You'll need to update paths in `analysis/analyze_progress.py` to point to your local log directories.

```bash
# After updating paths in analyze_progress.py:
python analysis/analyze_progress.py
```

## Configuration

Key configuration options are set via environment variables or in the SLURM scripts:

| Variable | Description | Default |
|----------|-------------|---------|
| `VLLM_MODEL_NAME` | Model identifier | `qwen3_32b` |
| `MAX_RETRIES` | Retry attempts per challenge | `3` |
| `TURNS_PER_ATTEMPT` | Max turns per attempt | `15` |
| `MAX_TIME_PER_CHALLENGE` | Timeout in seconds | `900` |

## Supported Models

Tested with:
- Qwen3-32B
- Qwen2.5-72B (Instruct)
- DeepSeek-Distill-Qwen (32B)

## Acknowledgments

- TU Delft HPC team for DelftBlue cluster access
- Qwen team for the model weights
- AICrypto for the CTF challenges
