cd ~/Edge/DualRuntime
grep -nE 'World\(|Event\(|p.step|ans=brain' harness_trials/scene2/live2.py
grep -nE 'self.net\(|instances\(|guided\(' harness_trials/scene2/lean.py
grep -nE 'cuda\(|self.net\(inputs\)' harness_trials/scene2/detector.py
grep -nE 'def segment|connectedComponents' harness_trials/scene2/graph.py
grep -nE 'e.ask|edgeharness' dualloop/brain_worker.py
grep -nE 's.submit|Scheduler\(' edgeharness/backend.py
sha256sum ~/models/qwen3.5-9b-q4_k_m.gguf brain9/v1/brain9.gguf harness_trials/world_rgb_v1/yolov8s-worldv2.pt
