"""Finger normal-force feedback and wrist motion in a downward-facing end effector."""
import numpy as np
import mujoco as mj
from world import ik
from sim import Simulation

class ForceArm(Simulation):
 def reset(self):
  self.pred=[];self.budget=getattr(self,"budget",8);self.predicting=False
  self.yaw=0.;self.regulating=None;self.normal=0.;self.goal=0.
  self.loads=np.zeros(5);self.peak=0.;self.lost=0;self.monitor=False
  super().reset()

 def sense(self,key):
  self.loads.fill(0)
  obj=self.m.geom(key).id
  wrench=np.zeros(6)
  for j,c in enumerate(self.d.contact):
   if c.efc_address<0:continue
   g=c.geom2 if c.geom1==obj else c.geom1 if c.geom2==obj else -1
   if g<0:continue
   name=self.m.body(self.m.geom_bodyid[g]).name
   if name.startswith('f') and name[1].isdigit():
    mj.mj_contactForce(self.m,self.d,j,wrench)
    self.loads[int(name[1])]+=max(0,wrench[0])
  return float(sum(self.loads))

 def step(self):
  # Recompute the world-aligned wrist command without accumulating yaw offsets.
  if self.yaw:self.d.ctrl[4]=ik(self.target)[4]+self.yaw
  key=self.regulating
  if key and not self.predicting:
   self.grip=np.clip(self.grip+np.clip((self.goal-self.normal)*.00032,-.0018,.0018),0.,1.2)
   self.d.ctrl[6:]=[-.16+.21*self.grip,.30*self.grip,.33*self.grip]*5
  super().step()
  if not key:return
  instant=self.sense(key)
  self.normal+=.14*(instant-self.normal)
  self.peak=max(self.peak,instant)
  if not np.isfinite(instant) or instant>42:raise ValueError('指端接触力超过仿真限值')
  self.lost=0 if self.loads[4]>.2 and sum(self.loads[:4])>.2 else self.lost+1
  if self.monitor and self.lost>35:raise ValueError('对指接触丢失，停止运动')

 def squeeze(self,key,force):
  if not 5<=force<=16:raise ValueError('夹持目标超出 5 至 16 N')
  if self.regulating!=key:self.normal=self.sense(key);self.peak=0.
  self.regulating=key;self.goal=force
  settled=0
  for i in range(1100):
   self.step();yield
   settled=settled+1 if self.lost==0 and abs(self.normal-force)<.65 else 0
   if settled>=55:
    self.monitor=True;return
  raise ValueError('无法建立稳定对指夹持')

 def rotate(self,delta,seconds,dz=0.):
  start=self.yaw;base=self.target.copy();n=round(seconds*500)
  if abs(start+delta)>np.pi:raise ValueError('腕部旋转超出本场景范围')
  for i in range(n):
   t=(i+1)/n;t=t*t*(3-2*t)
   self.yaw=start+t*delta
   self.target=base+np.array([0.,0.,t*dz])
   self.d.ctrl[:6]=ik(self.target)
   self.step();yield

 def adjust(self,key,op):
  if self.held!=key:raise ValueError('需要先抓住目标物体')
  self.phase='调节夹持力'
  yield from self.squeeze(key,6 if op=='soften' else 13 if op=='tighten' else self.goal or 10)
  if op in ('turn_cw','turn_ccw'):
   self.phase='旋转手腕'
   angle=-np.pi/2 if op=='turn_cw' else np.pi/2
   def heading():
    R=self.d.body(key).xmat
    return np.arctan2(R[3],R[0])
   start=heading()
   yield from self.rotate(angle,1.5)
   yield from self.wait(.24)
   if np.cos(heading()-start-angle)<.97:raise ValueError('物体旋转角度偏差过大')
 def high(self):
  yield from super().high()
  if not self.held and self.yaw:yield from self.rotate(-self.yaw,1.35)
 def open(self):
  self.regulating=None;self.monitor=False;self.goal=0.
  yield from super().open()
  self.normal=0.;self.loads.fill(0)
