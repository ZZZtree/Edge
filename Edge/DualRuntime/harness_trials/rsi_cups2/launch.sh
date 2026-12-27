set -e
for i in {1..150};do
 if [ "$(wc -l < "$C/answers.jsonl")" = 209 ]; then exec python3 "$C/check.py";fi
 sleep 1
done
exit 1
