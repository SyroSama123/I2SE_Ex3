"""Experiment provenance and tie-aware reporting."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone

from shared.common import ROOT
from allocation_algorithm.discovery import native_executable


def git(*args):
    try:
        return subprocess.check_output(
            ['git', *args], cwd=ROOT, stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def metadata(config, names, rate, duration, platform, traffic_pattern='mixed'):
    directories = (
        'allocation_algorithm', 'simulator', 'request_generator', 'shared',
        'esp32/src', 'esp32/include',
    )
    paths = [
        path
        for directory in directories
        for path in (ROOT / directory).rglob('*')
        if path.is_file()
        and path.suffix in ('.py', '.cpp', '.h', '.json')
        and 'build' not in path.parts
        and path.name != 'wifi_credentials.h'
    ]
    paths.append(ROOT / 'main.py')
    dirty = git('status', '--porcelain', '--untracked-files=no')
    executable = native_executable() if platform == 'PC' else None
    return dict(
        created_utc=datetime.now(timezone.utc).isoformat(),
        config=config,
        algorithms=names,
        arrival_rate_per_s=rate,
        traffic_pattern=traffic_pattern,
        native_allocator_sha256=(
            hashlib.sha256(executable.read_bytes()).hexdigest()
            if executable is not None else None
        ),
        requested_generation_duration_s=duration,
        platform=platform,
        git_commit=git('rev-parse', 'HEAD'),
        git_dirty=None if dirty is None else bool(dirty),
        source_sha256={
            str(path.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(paths)
        },
        completed=False,
        actual_generation_stop_s=None,
    )


def write_json(path, data):
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def tied_groups(results, rankings):
    groups = {}
    for metric, names in rankings.items():
        tied = []
        for name in names:
            if tied and results[name][metric] == results[tied[-1][0]][metric]:
                tied[-1].append(name)
            else:
                tied.append([name])
        groups[metric] = tied
    return groups
