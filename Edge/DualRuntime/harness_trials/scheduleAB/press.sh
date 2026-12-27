set -e
cd "$H"
export EDGE_BRAIN_LORA=$D/brain9/v1/brain9.gguf
export PYTHONPATH="$R:$W:/dev/shm/world/tv:$PYTHONPATH"
exec python3 -u "$R/pressure.py" "$@"
