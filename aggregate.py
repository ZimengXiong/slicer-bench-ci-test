import csv
import json
import sys
from pathlib import Path
from statistics import median

lines = ['| Slicer | Runner | CPU | Median 9 plates | Trial spread | CPU time | Peak RSS | Reference plate | Steal | Valid |',
         '| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
table = []
everything = []
for folder in sorted(Path(sys.argv[1]).iterdir()):
    if not (folder / 'results.csv').exists():
        continue
    rows = list(csv.DictReader(open(folder / 'results.csv')))
    everything += rows
    machine = json.loads((folder / 'hardware.json').read_text())
    own = [r for r in rows if r['role'] == 'slicer']
    timed = [r for r in own if r['trial'] != '0']
    reference = [float(r['wall_s']) for r in rows if r['role'] == 'reference' and r['trial'] != '0']
    good = sum(r['valid'] == 'True' for r in own)
    if not timed:
        table.append((1e9, f"| {folder.name} | {machine['runner']} | {machine['cpu']} | failed | | | | | | {good}/{len(own)} |"))
        continue
    groups = [[r for r in timed if r['trial'] == t] for t in sorted({r['trial'] for r in timed})]
    walls = [sum(float(r['wall_s']) for r in g) for g in groups]
    cpu = median(sum(float(r['cpu_s']) for r in g) for g in groups)
    rss = max(int(r['peak_rss_kib']) for r in timed) / 2**20
    steal = max(float(r['steal_pct']) for r in timed)
    wall = median(walls)
    spread = 100 * (max(walls) - min(walls)) / wall
    ref = f'{median(reference):.2f} s' if reference else ''
    table.append((wall, f"| {own[0]['slicer']} {own[0]['version']} | {machine['runner']} | {machine['cpu']}, {machine['cores']} cores, {machine['ram_gib']} GiB | {wall:.2f} s | {spread:.1f}% | {cpu:.1f} s | {rss:.2f} GiB | {ref} | {steal:.2f}% | {good}/{len(own)} |"))
print('\n'.join(lines + [line for _, line in sorted(table)]))
with open('ci-slicer-matrix.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=everything[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(everything)
