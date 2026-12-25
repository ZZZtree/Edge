#include "robot.hpp"
int main() {
  Pinned p(4 << 20);
  Arena a(p.ptr, 4 << 20);
  Net n("policy.plan", a);
  Robot bot;
  History h;
  Act act{};
  for (int i = 0; i < 350; i++) {
    State s = bot.read(act);
    if (i % 25 == 0)
      cout << i << " x=" << s.x << " y=" << s.y << " z=" << s.z
           << " tilt=" << s.tilt << " speed=" << s.speed << endl;
    if (s.z < .42 || s.tilt > 1.1) return 2;
    auto x = h.push(s, i > 30 && i < 145 ? .65 : 0);
    upload(n, x.data(), x.size());
    n.run();
    act = decode(n);
    for (int j = 0; j < 10; j++) bot.step(act);
  }
  return bot.read(act).x > 0.6 ? 0 : 3;
}
