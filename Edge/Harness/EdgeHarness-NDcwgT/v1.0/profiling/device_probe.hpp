#pragma once
#include <cuda_runtime.h>
#include <atomic>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <thread>

class DeviceProbe {
  std::atomic<bool> stop{false};
  std::thread worker;

 public:
  explicit DeviceProbe(const std::filesystem::path& out)
      : worker([this, out] {
          using namespace std::chrono;
          std::ofstream file(out / "cuda.csv");
          file << "time,free_bytes,total_bytes,status,query_us\n" << std::fixed
               << std::setprecision(6);
          if (cudaSetDevice(0) != cudaSuccess) return;
          while (!stop.load()) {
            size_t avail = 0, total = 0;
            auto before = steady_clock::now();
            auto rc = cudaMemGetInfo(&avail, &total);
            auto now = steady_clock::now();
            file << duration<double>(now.time_since_epoch()).count() << ','
                 << avail << ',' << total << ',' << static_cast<int>(rc) << ','
                 << duration_cast<microseconds>(now - before).count() << std::endl;
            std::this_thread::sleep_until(now + milliseconds(250));
          }
        }) {}
  ~DeviceProbe() {
    stop = true;
    worker.join();
  }
};
