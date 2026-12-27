from pathlib import Path
text=Path('replay.py').read_text().replace('from event import Event,Pipeline','from event import Pipeline\nfrom robust import Robust as Event').replace("f'ab","f'op")
Path('paired.py').write_text(text)
