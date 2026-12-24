import hashlib
import os
import struct
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

os.chdir(Path(__file__).resolve().parent / 'work')
paths = sorted(Path('kit/STLs').rglob('*.[sS][tT][lL]'))
parts = []
for path in paths:
    data = path.read_bytes()
    count = struct.unpack_from('<I', data, 80)[0]
    assert len(data) == 84 + count * 50
    coords = [v for face in struct.iter_unpack('<12x9f2x', data[84:]) for v in zip(*[iter(face)] * 3)]
    low = tuple(map(min, zip(*coords)))
    dims = [max(axis) - a for axis, a in zip(zip(*coords), low)]
    parts.append((path, low, dims))
assert len(parts) == 155


def export(layout, size, folder):
    folder.mkdir(exist_ok=True, parents=True)
    dx = (size - max(x+w for _, _, x, y, w, d, h in layout))/2
    dy = (size - max(y+d for _, _, x, y, w, d, h in layout))/2
    assert min(dx, dy) > 5
    boxes = []
    model = hashlib.sha256()
    with open(folder / 'plate.stl', 'wb') as stl, ZipFile(folder / 'plate.3mf', 'w', ZIP_DEFLATED, compresslevel=1) as archive:
        stl.write(struct.pack('<80xI', sum((p[0].stat().st_size-84)//50 for p in layout)))
        archive.writestr('[Content_Types].xml', '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        archive.writestr('_rels/.rels', '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        with archive.open('3D/3dmodel.model', 'w') as xml:
            def write(data):
                model.update(data)
                xml.write(data)
            write(b'<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources>')
            for i, (path, low, x, y, w, d, h) in enumerate(layout, 1):
                x += dx
                y += dy
                boxes.append([x, y, x+w, y+d, h])
                shift = (x-low[0], y-low[1], -low[2])
                data = bytearray(path.read_bytes()[84:])
                vertices = {}
                faces = []
                for j in range(12, len(data), 50):
                    face = []
                    for k in (j, j+12, j+24):
                        v = struct.unpack_from('<3f', data, k)
                        struct.pack_into('<3f', data, k, *(a+b for a, b in zip(v, shift)))
                        point = struct.unpack_from('<3f', data, k)
                        face.append(vertices.setdefault(point, len(vertices)))
                    faces.append(tuple(face))
                stl.write(data)
                write(f'<object id="{i}" type="model" name="part{i}"><mesh><vertices>'.encode())
                write(''.join('<vertex x="%.9g" y="%.9g" z="%.9g"/>' % v for v in vertices).encode())
                write(b'</vertices><triangles>')
                write(''.join('<triangle v1="%d" v2="%d" v3="%d"/>' % f for f in faces).encode())
                write(b'</triangles></mesh></object>')
            write(b'</resources><build>')
            write(''.join(f'<item objectid="{i}"/>' for i in range(1, len(layout)+1)).encode())
            write(b'</build></model>')
    (folder / 'parts.txt').write_text(''.join(str(p[0].relative_to('kit/STLs'))+'\n' for p in layout))
    (folder / 'boxes.txt').write_text(''.join(' '.join(map(str, b))+'\n' for b in boxes))
    return hashlib.sha256((folder / 'plate.stl').read_bytes()).hexdigest(), model.hexdigest()


plates = [[]]
x = y = row = 0
for path, low, (w, d, h) in sorted(parts, key=lambda p: (-p[2][1], -p[2][0])):
    if x + w > 330:
        y += row + 4.01
        x = row = 0
    if y + d > 330:
        plates.append([])
        x = y = row = 0
    assert max(w, d) <= 330
    plates[-1].append((path, low, x, y, w, d, h))
    row = max(row, d)
    x += w + 4.01
assert len(plates) == 9
lines = []
for i, layout in enumerate(plates, 1):
    lines.append(' '.join((str(i), *export(layout, 350, Path('nine') / str(i)))))
text = '\n'.join(lines) + '\n'
print(text, end='')
if text != Path('../plates.sha256').read_text():
    sys.exit('Plates differ from plates.sha256')
