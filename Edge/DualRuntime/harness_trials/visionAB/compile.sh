set -e
python3 scoreab.py >results.txt
python3 details.py >>results.txt
python3 joint.py >>results.txt
cat results.txt
