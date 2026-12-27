set -e
cd /dev/shm/visionAB
until [ -s vision.gguf ];do sleep 2;done
echo $$ >pid
exec ~/llama.cpp/build/bin/llama-server -m ~/models/qwen3.5-9b-q4_k_m.gguf --lora ~/Edge/DualRuntime/brain9/v1/brain9.gguf --mmproj vision.gguf --port 18391 --host 127.0.0.1 -ngl 99 -np 1 -c 4096 --reasoning off --cache-ram 0 -t 4
