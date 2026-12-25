#!/bin/bash
set -eu
cd "$(dirname "$0")"
export HF_HUB_OFFLINE=1 OMP_NUM_THREADS=4 PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
test -e verified
.venv/bin/python -u -c "import torch; print(torch.__version__,torch.cuda.get_device_name(),torch.cuda.is_bf16_supported());print((torch.ones(8,8,device='cuda',dtype=torch.bfloat16)@torch.eye(8,device='cuda',dtype=torch.bfloat16)).sum())"
.venv/bin/python -u train5090.py --smoke > smoke.log 2>&1
.venv/bin/python -u train5090.py > train.log 2>&1
.venv/bin/python -u train5090.py --reload > reload.log 2>&1
echo DONE
