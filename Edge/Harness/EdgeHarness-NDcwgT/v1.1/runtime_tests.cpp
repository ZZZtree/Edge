#include <atomic>
#include <iostream>

#include "runtime.hpp"
using namespace edge;
using namespace std::chrono_literals;
using namespace std;
#define REQUIRE(cond)                        \
  do {                                       \
    if (!(cond)) throw runtime_error(#cond); \
  } while (0)
static any echo(const any& x) { return x; }
Result get(Ticket& t) {
  REQUIRE(t.result.wait_for(3s) == future_status::ready);
  return t.result.get();
}
void lifecycle() {
  Runtime r(100, 8);
  auto x = r.submit_async("a");
  REQUIRE(get(x).status == Status::Rejected);
  bool denied = false;
  try {
    r.register_model({"big", "one", 101}, echo);
  } catch (const length_error&) {
    denied = true;
  }
  REQUIRE(denied);
  r.register_model({"x", "one", 10, 30}, echo);
  try {
    r.register_model({"x", "one"}, echo);
    REQUIRE(false);
  } catch (const invalid_argument&) {
  }
  r.register_model({"bad", "one"},
                   [](const any&) -> any { throw runtime_error("backend"); });
  r.start();
  auto bad = r.submit_async("bad"), absent = r.submit_async("missing");
  REQUIRE(get(bad).reason == "backend");
  REQUIRE(get(absent).status == Status::Rejected);
  Options late;
  late.deadline = Clock::now() - 1ms;
  auto good = r.submit_async("x", 42, late);
  auto result = get(good);
  REQUIRE(result.missed && any_cast<int>(result.value) == 42);
  r.stop();
  r.stop();
  auto end = r.submit_async("x");
  REQUIRE(get(end).status == Status::Rejected);
  auto s = r.snapshot();
  REQUIRE(!s.resident && !s.reserved && !s.outstanding && s.failed == 1 &&
          s.missed == 1 && s.rejected == 3);
}
void ordering(Order order, vector<int> expected) {
  Runtime r(100, 10, order);
  vector<int> seen;
  auto handler = [&](const any& a) {
    seen.push_back(any_cast<int>(a));
    return a;
  };
  r.register_model({"slow", "GPU", 0, 1, 1}, handler);
  r.register_model({"fast", "GPU", 0, 1, 2}, handler);
  r.start();
  auto release = Clock::now() + 40ms;
  auto a = r.submit_async("slow", 1, {release, release + 2s});
  auto b = r.submit_async("fast", 2, {release, release + 3s});
  auto c = r.submit_async("slow", 3, {release, release + 1s});
  REQUIRE(get(a).started >= release);
  get(b);
  get(c);
  REQUIRE(seen == expected);
}
void capacity() {
  Runtime r(100, 1);
  r.register_model({"x", "a", 10, 30}, echo);
  r.start();
  auto q = r.submit_async("x", {}, {Clock::now() + 10s});
  auto rejected = r.submit_async("x");
  REQUIRE(get(rejected).reason == "queue full");
  REQUIRE(r.cancel(q.id) && !r.cancel(q.id));
  REQUIRE(get(q).status == Status::Cancelled);
  auto x = r.submit_async("x", {}, {Clock::now() + 10s});
  r.stop();
  REQUIRE(get(x).status == Status::Cancelled);
  REQUIRE(r.snapshot().cancelled == 2);
}
void blocked(bool cancel_running) {
  Runtime r(100, 6);
  promise<void> started, gate;
  auto go = gate.get_future().share();
  r.register_model({"big", "gpu", 10, 80}, [&](const any&) -> any {
    started.set_value();
    go.wait_for(2s);
    return 12;
  });
  r.register_model({"tiny", "gpu", 0, 1}, echo);
  r.register_model({"cpu", "cpu", 0, 1}, echo);
  r.start();
  auto x =
      r.submit_async("big", {},
                     {Clock::now(), Time::max(),
                      cancel_running ? Time::max() : Clock::now() + 120ms});
  REQUIRE(started.get_future().wait_for(1s) == future_status::ready);
  if (cancel_running) REQUIRE(r.cancel(x.id));
  auto y = r.submit_async("big");
  REQUIRE(get(y).reason == "budget exceeded");
  auto z = r.submit_async("tiny", {},
                          {Clock::now(), Time::max(), Clock::now() + 35ms});
  auto p = r.submit_async("cpu", string("ok"));
  REQUIRE(any_cast<string>(get(p).value) == "ok");
  REQUIRE(get(z).status == Status::Expired);
  if (!cancel_running) this_thread::sleep_for(130ms);
  REQUIRE(x.result.wait_for(0ms) == future_status::timeout);
  REQUIRE(r.snapshot().reserved == 80);
  gate.set_value();
  REQUIRE(get(x).status ==
          (cancel_running ? Status::Cancelled : Status::Expired));
  REQUIRE(!r.snapshot().reserved && !r.snapshot().outstanding);
}
void producers() {
  Runtime r(10000, 10000);
  r.register_model({"echo", "cpu", 0, 1}, echo);
  r.start();
  vector<thread> v;
  atomic<int> ok{0};
  for (int i = 0; i < 8; i++)
    v.emplace_back([&] {
      vector<Ticket> tickets;
      for (int j = 0; j < 125; j++)
        tickets.push_back(r.submit_async("echo", j));
      int i = 0;
      for (auto& t : tickets)
        if (any_cast<int>(get(t).value) == i++) ++ok;
    });
  for (auto& t : v) t.join();
  REQUIRE(ok == 1000 && r.snapshot().completed == 1000 &&
          r.snapshot().reserved == 0);
}
int main() {
  lifecycle();
  ordering(Order::FIFO, {1, 2, 3});
  ordering(Order::Priority, {2, 1, 3});
  ordering(Order::EDF, {3, 1, 2});
  capacity();
  blocked(true);
  blocked(false);
  producers();
  cout << "PASS lifecycle FIFO priority EDF queue cancellation expiry budgets "
          "errors 1000 concurrent submissions\n";
}
