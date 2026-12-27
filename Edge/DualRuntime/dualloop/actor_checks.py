"""Simulation-only training and preview labels, never part of model features."""
def held(r):
    return bool(r['ok'] and all(any(s.startswith('l_') for s in r.get(k+'_links',())) for k in ('lift','carry')))
def two(r):
    return held(r) and all({s[2:4] for s in r[k+'_links'] if s.startswith('l_')}=={'tf','if'} for k in ('lift','carry'))
def accepted(r):
    return two(r) if r['a']['pinch'] else held(r)
