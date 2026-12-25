from pathlib import Path
p=Path('perf')
s=(p/'perf_stream.py').read_text()
s=s.replace('    start = clock()', '''    import subprocess
    mode=os.environ['STREAM']
    if mode!='solo':
        side=subprocess.Popen([os.environ.get('SENSOR_EXE','sensors/joint'),mode,'12','4','60','44'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        assert side.stdout.readline().strip()=='READY'
    if os.getenv('PARTITION'):os.sched_setaffinity(0,{11})
    start=clock()+0.12
    if mode!='solo':
        side.stdin.write(str(round(start*1e9))+chr(10))
        side.stdin.flush()
''').replace('    result = a.result()', '''    if mode!='solo':
        raw=side.communicate(timeout=5)[0]
        (root/(trial+'.load')).write_text(raw)
        if side.returncode not in (0,3):raise RuntimeError('sensor worker failed')
    result = a.result()''')
Path('sensors/jstream.py').write_text(s)
s=(p/'run.py').read_text().replace('from perf_stream import','from jstream import')
Path('sensors/jrun.py').write_text(s)
s=(p/'monitor.py').read_text().replace("out=Path('perf')/name","out=Path('sensors')/name").replace("os.getcwd()+':'","os.getcwd()+'/perf:'+os.getcwd()+':'").replace("'perf/run.py'","'sensors/jrun.py'").replace("if name.startswith(\"cache\"):env[\"KEEP_PREFIX\"]=\"1\"","").replace("env['BASE']=str(int(name.startswith('base')))","""env['BASE']='0'
env['FAST_TOUCH']='1'
mode=sys.argv[2]
if mode not in ('solo','copy','share','pin','cache','aligned','paced','repeat'):raise ValueError(mode)
for key in ('PARTITION','SPLIT64','KEEP_PREFIX','FIX32','SENSOR_EXE'):env.pop(key,None)
if mode in ('aligned','paced'):env['SENSOR_EXE']='sensors/aligned'
env['STREAM']=mode if mode in ('copy','solo') else 'share'
if mode in ('pin','cache','paced'):env['PARTITION']='1'
if mode=='cache':env['KEEP_PREFIX']='1'
if out.exists():raise FileExistsError(out)""").replace("  p=sp.Popen", """  if env.get('PARTITION'):os.sched_setaffinity(0,set(range(4,11)))
  p=sp.Popen""").replace("    try:\n     stats", """    try:
     if i and (d/'comm').read_text().strip() in ('joint','aligned'):
      row['stream_rss']=int((d/'statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')/1048576
      continue
     stats""")
Path('sensors/jmonitor.py').write_text(s)
