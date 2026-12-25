#pragma once
#include <mujoco/mujoco.h>

// Background forecast from a snapshot. No mutations of the live simulation.
// Each counterfactual holds the most recent actuator targets for 120 ms.
struct Forecast {
  mjModel* m;
  mjData* d;
  vector<double> friction;
  string snapshot;
  int body;
  explicit Forecast(const string& root):snapshot(root+"/snapshot") {
    m=mj_loadModel((root+"/scene.mjb").c_str(),nullptr);
    check(m!=nullptr,"invalid model snapshot");
    d=mj_makeData(m);
    check(d!=nullptr,"forecast data");
    body=mj_name2id(m,mjOBJ_BODY,"payload");
    check(body>=0 && abs(m->opt.timestep-.001)<1e-8,"invalid forecast model");
    for(int i=0;i<m->ngeom;++i)friction.push_back(m->geom_friction[i*3]);
  }
  ~Forecast(){mj_deleteData(d);mj_deleteModel(m);}
  double evaluate() {
    // Snapshot is atomically renamed by the producer.
    ifstream file(snapshot,ios::binary);
    vector<double> state(m->nq+m->nv+m->nu);
    check(bool(file.read(reinterpret_cast<char*>(state.data()),state.size()*sizeof(double))),"missing snapshot");
    double minHeight=1e9;
    for (double mu : {1.0,0.75,0.55,0.35}) {
      for(int i=0;i<m->ngeom;++i)m->geom_friction[i*3]=min(mu,friction[i]);
      mj_resetData(m,d);
      mju_copy(d->qpos,state.data(),m->nq);
      mju_copy(d->qvel,state.data()+m->nq,m->nv);
      mju_copy(d->ctrl,state.data()+m->nq+m->nv,m->nu);
      for(int k=0;k<120;++k) mj_step(m,d);
      for(int w=0;w<mjNWARNING;++w)check(!d->warning[w].number,"unstable forecast");
      minHeight=min(minHeight,d->xpos[body*3+2]);
    }
    check(isfinite(minHeight),"invalid forecast");
    return (minHeight+.155)*1000;
  }
};
