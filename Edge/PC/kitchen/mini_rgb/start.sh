set -eu
d=/dev/shm/ehmini
while [ "$(stat -c %s "$d/mm.gguf")" -lt 918166080 ];do sleep 1;done
echo "f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f  $d/mm.gguf"|sha256sum -c -
umask 077
openssl rand -hex 24 > "$d/key"
exec "$HOME/llama.cpp/build/bin/llama-server" -m "$HOME/models/qwen3.5-9b-q4_k_m.gguf" --mmproj "$d/mm.gguf" --host 127.0.0.1 --port 18754 -ngl 99 -np 1 -c 4096 -b 512 -ub 256 --no-webui --reasoning off --cache-ram 0 --api-key-file "$d/key"
