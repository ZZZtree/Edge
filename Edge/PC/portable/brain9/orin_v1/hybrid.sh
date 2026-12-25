d=$HOME/portable/brain9/v1
cd ~/EdgeHarness-NDcwgT/v2.2-pool
unset EDGE_BRAIN_LORA
bash v23/env.sh "$d/hybrid.py" >"$d/hybrid_base.log" 2>&1
export EDGE_BRAIN_LORA="$d/brain9.gguf"
bash v23/env.sh "$d/hybrid.py" >"$d/hybrid_sft.log" 2>&1
echo hybrid_done
