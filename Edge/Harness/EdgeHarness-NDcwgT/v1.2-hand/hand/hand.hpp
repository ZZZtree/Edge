#pragma once
#include <mujoco/mujoco.h>

#include "trt.hpp"
struct State {
  double x = 0, y = 0, z = 0;
};
void upload(Net& n, float* x, size_t count) {
  cu(cudaMemcpyAsync(n.input, x, count * sizeof(float), cudaMemcpyHostToDevice,
                     n.stream));
  cu(cudaStreamSynchronize(n.stream));
}
struct Hand {
  mjModel* m;
  mjData* d;
  int cube, item;
  Hand() {
    char error[2048]{};
    m = mj_loadXML("hand/hand.xml", nullptr, error, sizeof(error));
    check(m, error);
    check(m->nu == 17 && m->nq == 24, "hand");
    d = mj_makeData(m);
    cube = mj_name2id(m, mjOBJ_BODY, "cube");
    item = mj_name2id(m, mjOBJ_GEOM, "item");
  }
  ~Hand() {
    mj_deleteData(d);
    mj_deleteModel(m);
  }
  State object() { return {d->qpos[17], d->qpos[18], d->qpos[19]}; }
  void reset(double speed) {
    mj_resetData(m, d);
    d->ctrl[0] = d->qpos[0] = d->qpos[17] = -.36 * speed;
    mj_forward(m, d);
  }
  void step(int t, double speed) {
    // Horizontal force only. Release belt before lifting.
    double v = t >= 500 && t < 1220 ? speed : 0;
    d->xfrc_applied[6 * cube] =
        t < 1270 ? .072 * clamp((v - d->qvel[17]) * 80., -5., 5.) : 0;
    mj_step(m, d);
  }
  int fingers() {
    unsigned mask = 0;
    for (int i = 0; i < d->ncon; i++) {
      auto c = d->contact[i];
      int g = c.geom1 == item ? c.geom2 : c.geom2 == item ? c.geom1 : -1;
      if (g >= 0) {
        int b = m->geom_bodyid[g];
        if (b >= 2 && b < 17 && c.efc_address >= 0) mask |= 1u << ((b - 2) / 3);
      }
    }
    return mask;
  }
};
using Act = array<double, 17>;
