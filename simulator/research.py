"""Experiment provenance and tie-aware reporting."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from shared.common import ROOT


def git(*args):
    try:
        return subprocess.check_output(['git', *args], cwd=ROOT, stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def metadata(config, names, rate, duration, platform):
    paths = [p for d in ('allocation_algorithm', 'simulator', 'request_generator', 'shared', 'esp32/src', 'esp32/include')
             for p in (ROOT/d).rglob('*') if p.is_file() and p.suffix in ('.py','.cpp','.h','.json')
             and 'build' not in p.parts and p.name != 'wifi_credentials.h']
    paths.append(ROOT/'main.py')
    return dict(created_utc=datetime.now(timezone.utc).isoformat(), config=config, algorithms=names,
                arrival_rate_per_s=rate, requested_generation_duration_s=duration, platform=platform,
                git_commit=git('rev-parse','HEAD'), git_dirty=(lambda s: None if s is None else bool(s))(git('status','--porcelain','--untracked-files=no')),
                source_sha256={str(p.relative_to(ROOT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)},
                completed=False, actual_generation_stop_s=None)


def write_json(path, data):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8'); tmp.replace(path)


def tied_groups(results, rankings):
    groups={}
    for metric,names in rankings.items():
        g=[]
        for name in names:
            if g and results[name][metric] == results[g[-1][0]][metric]: g[-1].append(name)
            else: g.append([name])
        groups[metric]=g
    return groups
