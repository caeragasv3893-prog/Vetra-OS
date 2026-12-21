#!/usr/bin/env python3
"""Exercise simultaneous preference changes without touching the actual HOME."""
import os,subprocess,sys,tempfile,json,stat
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root if (root/'data.py').is_file() else root/'live/root/usr/local/share/vetra'
with tempfile.TemporaryDirectory(prefix='vetra-prefs-') as home:
    env={**os.environ,'HOME':home,'PYTHONPATH':str(src)+os.pathsep+os.environ.get('PYTHONPATH','')}
    script='from data import modify; import sys; k=int(sys.argv[1]); [modify(**{f"qa_{k}":i}) for i in range(50)]'
    children=[subprocess.Popen([sys.executable,'-c',script,str(i)],env=env) for i in range(8)]
    assert all(c.wait(timeout=20)==0 for c in children)
    config=Path(home)/'.local/share/vetra/desktop.json'
    assert json.loads(config.read_text())=={f'qa_{i}':49 for i in range(8)}
    assert stat.S_IMODE(config.stat().st_mode)==0o600
    config.write_text('[]')
    subprocess.check_call([sys.executable,'-c','from data import modify,prefs; assert prefs()=={}; modify(theme="Noite"); assert prefs()=={"theme":"Noite"}'],env=env)
    assert not list(config.parent.glob('*.tmp'))
    print('VETRA_PREFS_OK 400 writes across eight processes; private state, recovery from malformed preferences')
