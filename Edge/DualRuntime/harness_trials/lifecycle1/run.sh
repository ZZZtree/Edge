set -eu
for arg in "linger on 8210" "linger global 8210" "linger off 8210" "depend on 8211" "blind on 8211" "lost on 8211" "full on 8201" "full off 8201";do
 set -- $arg
 python3 -u "$E/trial.py" "$@" >"$E/$1_$2_$3.log" 2>&1 &
 if [ "$2" = off ] || [ "$1" = lost ];then wait;fi
done
wait
