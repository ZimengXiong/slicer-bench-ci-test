import csv
import json
import math
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from threading import Timer

from slicers import MAC, PLATE, SLICERS, command

NAMES, RUNNER, TRIALS, REFERENCE = sys.argv[1].split(','), sys.argv[2], int(sys.argv[3]), sys.argv[4]
PLATES = [int(p) for p in sys.argv[5].split(',')]
REFERENCE_PLATE = 4


def sysctl(key):
    return subprocess.check_output(['sysctl', '-n', key], text=True).strip()


def hardware():
    if MAC:
        return dict(cpu=sysctl('machdep.cpu.brand_string'), cores=os.cpu_count(), threads_per_core='1',
                    ram_gib=round(int(sysctl('hw.memsize'))/2**30, 1), kernel=platform.release())
    info = dict(line.split(':', 1) for line in subprocess.check_output(['lscpu'], text=True).splitlines() if ':' in line)
    info = {key.strip(): value.strip() for key, value in info.items()}
    ram = int(re.search(r'MemTotal:\s+(\d+)', Path('/proc/meminfo').read_text())[1])
    return dict(cpu=info.get('Model name'), family=info.get('CPU family'), model=info.get('Model'),
                cores=os.cpu_count(), threads_per_core=info.get('Thread(s) per core'),
                l3=info.get('L3 cache'), ram_gib=round(ram/2**20, 1), kernel=platform.release())


def counters():
    if MAC:
        return 0, 1
    values = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return values[7], sum(values)


def invoke(name, plate):
    fmt = SLICERS[name][2]
    folder = Path('nine') / str(plate)
    directory = Path('out') / name / str(plate)
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / ('plate_1.gcode' if name in PLATE else 'p.gcode')
    output.unlink(missing_ok=True)
    env = os.environ.copy()
    args = command(name, folder / ('plate.' + fmt), output, env)
    steal, ticks = counters()
    with (directory / 'log').open('wb') as log:
        start = time.perf_counter_ns()
        proc = subprocess.Popen(args, stdout=log, stderr=log, env=env)
        timer = Timer(900, proc.kill)
        timer.start()
        _, status, usage = os.wait4(proc.pid, 0)
        wall = (time.perf_counter_ns() - start) / 1e9
        timer.cancel()
        proc.returncode = os.waitstatus_to_exitcode(status)
    after = counters()
    return output, dict(plate=plate, wall_s=round(wall, 6), cpu_s=round(usage.ru_utime + usage.ru_stime, 6),
                        peak_rss_kib=usage.ru_maxrss // (1024 if MAC else 1),
                        steal_pct=round(100*(after[0]-steal)/max(1, after[1]-ticks), 3), exit=proc.returncode)


def validate(output, name, plate):
    folder = Path('nine') / str(plate)
    values = subprocess.check_output([Path('check-plate').resolve(), output.resolve()], cwd=folder,
                                     stderr=subprocess.DEVNULL, text=True).split()
    layers, levels, top, volume, moves, parts, outside = values
    with output.open('rb') as f:
        raw = f.read(262144)
        f.seek(max(0, output.stat().st_size - 262144))
        raw += f.read()
    if name == 'cura':
        reported = float(re.search(rb'Filament \(mm\^3\): ([0-9.eE+-]+)', output.with_name('log').read_bytes())[1])
    elif name == 'gladius':
        reported = None
    else:
        found = re.search(rb'; (?:filament used \[mm\] =|total filament length \[mm\] :|filament used:) ([\d.]+)', raw)
        reported = float(found[1]) * math.pi * 0.875**2
    boxes = (folder / 'boxes.txt').read_text().splitlines()
    height = max(float(b.split()[-1]) for b in boxes)
    valid = (layers == levels and abs(int(layers)*0.2-height) <= 0.21
             and abs(float(top)-height) <= 0.21 and int(parts) == len(boxes) and outside == '0'
             and (reported is None or abs(float(volume)/reported - 1) < 0.02))
    return dict(layers=layers, max_z_mm=top, parts=parts, expected_parts=len(boxes), outside=outside,
                filament_mm3=volume, reported_mm3=reported and round(reported, 3), valid=valid)


FIELDS = ['slicer', 'version', 'runner', 'cpu', 'role', 'trial', 'plate', 'wall_s', 'cpu_s', 'peak_rss_kib',
          'steal_pct', 'exit', 'layers', 'max_z_mm', 'parts', 'expected_parts', 'outside', 'filament_mm3',
          'reported_mm3', 'valid']

os.chdir(Path(__file__).resolve().parent / 'work')
home = Path('home').resolve()
home.mkdir(exist_ok=True)
os.environ.update(HOME=str(home), XDG_CONFIG_HOME=str(home), XDG_CACHE_HOME=str(home))
subprocess.run(['c++', '-O3', '-std=c++17', '../plate_check.cpp', '-o', 'check-plate'], check=True)
results = Path('results')
results.mkdir(exist_ok=True)
machine = hardware()
machine.update(runner=RUNNER, slicer=','.join(NAMES))
print(json.dumps(machine, indent=2), flush=True)
(results / 'hardware.json').write_text(json.dumps(machine))
failed = False
with open(results / 'results.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    for trial in range(TRIALS + 1):
        order = NAMES[trial % len(NAMES):] + NAMES[:trial % len(NAMES)]
        jobs = [(name, p, 'slicer') for p in PLATES for name in order]
        if REFERENCE != 'none':
            jobs.append((REFERENCE, REFERENCE_PLATE, 'reference'))
        for name, plate, role in jobs:
            output, row = invoke(name, plate)
            row.update(slicer=SLICERS[name][0], version=SLICERS[name][1], runner=RUNNER,
                       cpu=machine['cpu'], role=role, trial=trial, valid=False)
            try:
                row.update(validate(output, name, plate))
            except Exception as error:
                print(repr(error), flush=True)
            if not row['valid'] or row['exit']:
                failed = True
                print(output.with_name('log').read_bytes()[-3000:].decode(errors='replace'), flush=True)
            print(name, role, trial, plate, row['wall_s'], row['cpu_s'], row['steal_pct'], row['valid'], flush=True)
            writer.writerow(row)
            f.flush()
            output.unlink(missing_ok=True)
        if failed:
            break
sys.exit(failed)
