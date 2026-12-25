set -eu
cd "$(dirname "$0")/../.."
d=$1
test -d "$d" || mkdir -p "$d"
if ! test -f "$d/frames.npy"; then
 bash v23/env.sh -c 'import sys;sys.path.insert(0,"rc365/ab43");from adapter import images,np;np.save(sys.argv[1],images())' "$d/frames.npy"
fi
run43(){
 bash v23/env.sh rc365/ab43/compare.py "$d" "$@" > "$d/$1.log" 2>&1
}
run43 plain1 0 1 2 3 4
run43 harness 0 1 2 3 4 5 6 7 8 9
run43 plain2 5 6 7 8 9

