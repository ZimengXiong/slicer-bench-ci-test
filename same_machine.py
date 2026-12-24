import csv
import json
import sys
from math import prod
from pathlib import Path
from statistics import median

rows = []
print('| Plate | CPU |\n| --- | --- |')
for folder in sorted(Path(sys.argv[1]).iterdir()):
    print(f"| {folder.name[-1]} | {json.loads((folder / 'hardware.json').read_text())['cpu']} |")
    rows += list(csv.DictReader(open(folder / 'results.csv')))
with open('all.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)

times = {}
spreads = {}
valid = {}
for row in rows:
    name = f"{row['slicer']} {row['version']}"
    valid.setdefault(name, []).append(row['valid'] == 'True')
    if row['trial'] != '0':
        times.setdefault(name, {}).setdefault(row['plate'], []).append(float(row['wall_s']))
fastest = min(times, key=lambda n: sum(map(median, times[n].values())))
print(f'\n| Slicer | Sum of plate medians | Geometric mean vs {fastest} | Median plate spread | Valid |\n| --- | ---: | ---: | ---: | ---: |')
for name in sorted(times, key=lambda n: sum(map(median, times[n].values()))):
    plates = times[name]
    ratios = [median(plates[p]) / median(times[fastest][p]) for p in plates]
    spread = median(100 * (max(v) - min(v)) / median(v) for v in plates.values())
    print(f"| {name} | {sum(map(median, plates.values())):.2f} s | {prod(ratios) ** (1 / len(ratios)):.2f}x | {spread:.1f}% | {sum(valid[name])}/{len(valid[name])} |")
