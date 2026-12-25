#pragma once
#include <mujoco/mujoco.h>

#include "params.hpp"
#include "trt.hpp"
using Act = array<float, 29>;
using Obs = array<float, 480>;
struct State {
  array<double, 96> raw{};
  double x = 0, y = 0, z = 0, yaw = 0, speed = 0, tilt = 0;
  array<double, 3 * 30> joints{};
};
struct Robot {
  mjModel* m;
  mjData* d;
  int panel;
  bool collision = false;
  Robot() {
    char e[2048]{};
    m = mj_loadXML("closed_loop/scene.xml", nullptr, e, sizeof(e));
    check(m, e);
    check(m->nu == 29 && m->nq == 36 && m->nv == 35 &&
              abs(m->opt.timestep - .002) < 1e-8,
          "check G1 model");
    for (int i = 0; i < 29; i++)
      check(m->actuator_trnid[2 * i] == i + 1, "joint order");
    panel = mj_name2id(m, mjOBJ_GEOM, "panel");
    check(panel >= 0, "panel");
    d = mj_makeData(m);
    reset();
  }
  void reset(double dy = 0) {
    mj_resetData(m, d);
    collision = false;
    for (int i = 0; i < 29; i++) d->qpos[7 + mapping[i]] = rest[i];
    d->qpos[1] = dy;
    mj_forward(m, d);
  }
  void step(const Act& action) {
    for (int i = 0; i < 29; i++) {
      int j = mapping[i];
      double tau = kp[j] * (rest[i] + .25 * action[i] - d->qpos[j + 7]) -
                   kd[j] * d->qvel[j + 6];
      d->ctrl[j] = clamp(tau, m->actuator_ctrlrange[j * 2],
                         m->actuator_ctrlrange[j * 2 + 1]);
    }
    mj_step(m, d);
    for (int i = 0; i < d->ncon; i++)
      if (d->contact[i].geom1 == panel || d->contact[i].geom2 == panel)
        collision = true;
  }
  State read(const Act& action) const {
    State s;
    s.x = d->qpos[0];
    s.y = d->qpos[1];
    s.z = d->qpos[2];
    s.speed = hypot(d->qvel[0], d->qvel[1]);
    double R[9];
    mju_quat2Mat(R, d->qpos + 3);
    s.yaw = atan2(R[3], R[0]);
    s.tilt = acos(clamp(R[8], -1., 1.));
    for (int i = 0; i < 3; i++) {
      s.raw[i] = d->qvel[3 + i] * .2;
      s.raw[3 + i] = -R[6 + i];
    }
    for (int i = 0; i < 29; i++) {
      s.raw[9 + i] = d->qpos[7 + mapping[i]] - rest[i];
      s.raw[38 + i] = .05 * d->qvel[6 + mapping[i]];
      s.raw[67 + i] = action[i];
    }
    for (int i = 0; i < 30; i++)
      for (int k = 0; k < 3; k++)
        s.joints[i * 3 + k] = d->xpos[3 * m->jnt_bodyid[i] + k];
    return s;
  }
  ~Robot() {
    mj_deleteData(d);
    mj_deleteModel(m);
  }
};
struct History {
  array<State, 5> h{};
  bool init = false;
  Obs push(State s, double vx, double vy = 0, double yaw = 0) {
    s.raw[6] = vx;
    s.raw[7] = vy;
    s.raw[8] = yaw;
    if (!init) {
      h.fill(s);
      init = true;
    } else {
      for (int i = 0; i < 4; i++) h[i] = h[i + 1];
      h.back() = s;
    }
    Obs x;
    int k = 0, b = 0;
    for (int n : {3, 3, 3, 29, 29, 29}) {
      for (auto& st : h)
        for (int j = 0; j < n; j++) x[k++] = st.raw[b + j];
      b += n;
    }
    return x;
  }
};
inline void upload(Net& net, const float* x, size_t n) {
  cu(cudaMemcpyAsync(net.input, x, n * sizeof(float), cudaMemcpyHostToDevice,
                     net.stream));
  cu(cudaStreamSynchronize(net.stream));
}
inline Act decode(Net& n) {
  Act a;
  copy_n(n.host, 29, a.begin());
  for (float v : a) check(isfinite(v), "nonfinite action");
  return a;
}
