#include <iostream>
#include <numeric>
#include <vector>

#include "runtime.hpp"

// Minimal CPU-only integration example. Replace score() with a synchronous
// inference call. Its context stays alive through the captured shared pointer.
struct Scorer {
  double score(const std::vector<float>& x) const {
    return std::inner_product(x.begin(), x.end(), x.begin(), 0.0);
  }
};
int main() {
  using namespace std::chrono_literals;
  using Input = std::vector<float>;
  edge::Runtime rt(4 * 1024 * 1024, 16, edge::Order::EDF);
  rt.register_model({"score", "cpu", 1024, 256, 1, false},
                    [model = std::make_shared<Scorer>()](const std::any& in) {
                      return model->score(std::any_cast<const Input&>(in));
                    });
  rt.start();
  auto t = edge::Clock::now();
  auto first = rt.submit_async("score", Input{1, 2, 3}, {t, t + 20ms, t + 2s});
  auto obsolete = rt.submit_async("score", Input{4}, {t + 5s});
  rt.cancel(obsolete.id);
  auto a = first.result.get();
  auto b = obsolete.result.get();
  if (a.status != edge::Status::Completed ||
      b.status != edge::Status::Cancelled)
    return 1;
  auto score = std::any_cast<double>(a.value);
  std::cout << "score=" << score << " cancelled=" << rt.snapshot().cancelled
            << "\n";
  rt.stop();
  return score == 14 && rt.snapshot().reserved == 0 ? 0 : 1;
}
