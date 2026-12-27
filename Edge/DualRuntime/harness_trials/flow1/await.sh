for i in $(seq 1 180);do
 if [ -s "$F/critic.npz" ];then
  python3 -u "$F/test7.py" ppo >"$F/ppo.log" 2>&1 &
  for j in $(seq 1 120);do
   if grep -q 8411 "$F/general.log";then python3 -u "$F/eval7.py" >"$F/heldout" 2>"$F/evalerr";break;fi
   sleep 2
  done
  wait;exit
 fi
 sleep 2
done
