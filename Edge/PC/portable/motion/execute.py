def evaluate(sim,robot,a,v,skill,preview):
    side=skill=='side_grasp'
    goal,cmd=sim.target(v,side,0)
    if tuple(cmd)!=robot.POSES[skill]:raise ValueError('mapping mismatch')
    return sim.run(a,side,goal,robot.POSES[skill],preview=preview)
def verified(r):
    return r is not None and r['status']=='成功' and r['goal']<=15

