set -eo pipefail
cd "$HOME"
tar -cf - --exclude=.git --exclude=__pycache__ --exclude='*.pyc' --exclude='.pytest_cache' --transform='flags=s;s|^/home/rock/EdgeHarness-NDcwgT|../../../EdgeHarness-NDcwgT|;s|^/home/rock/portable/robots|../robots|' portable EdgeHarness-NDcwgT MotionRuntime marvin-dexhand-sdk marvin-check.GorKED5n/sdk llama.cpp/build/bin models/bge-small-zh-v1.5 Desktop/{BrainDesk,CrowdDesk,StorageDesk,edgeharness-*}.desktop | gzip -1 >Edge/Orin.tar.gz.part
cd Edge
gzip -t Orin.tar.gz.part
mv Orin.tar.gz.part Orin.tar.gz
sha256sum Orin.tar.gz >SHA256SUMS
cd ..
sha256sum models/qwen3.5-9b-q4_k_m.gguf >>Edge/SHA256SUMS
