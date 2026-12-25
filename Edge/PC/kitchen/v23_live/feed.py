"""Send one horizontal obstacle center observation in metres."""
import socket,sys
from pathlib import Path
root,x,y=sys.argv[1:]
with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as s:
    s.sendto(f'{float(x)} {float(y)}'.encode(),str(Path(root)/'hazard.sock'))
