import json
import platform
from pathlib import Path

MAC = platform.system() == 'Darwin'
SLICERS = {
    'new': ('PancakeSlicer', '0.6.0', '3mf'),
    'old': ('PancakeSlicer', '0.5.15', '3mf'),
    'orca': ('OrcaSlicer', '2.5.4', '3mf'),
    'prusa': ('PrusaSlicer', '2.8.1', '3mf'),
    'cura': ('CuraEngine', '5.14.1', 'stl'),
    'bambu': ('Bambu Studio', '02.09.02.65', '3mf'),
    'super': ('SuperSlicer', '2.5.59.13', '3mf'),
    'gladius': ('Gladius', '0.3.0a', '3mf'),
    'three': ('Three_Slicer', '0.5.0', 'stl'),
}
PLATE = {'orca', 'bambu'}


def pancake(name, model, output):
    engine = next(p for p in Path(name).rglob('nonplanar_slice_tool') if p.is_file()).parent
    args = [
        engine / 'nonplanar_slice_tool', '--center', '175,175',
        '--profiles', engine / 'resources/profiles',
        '--printer', 'Voron 2.4 350 0.4 nozzle',
        '--process', '0.20mm Standard',
        '--filament', 'Generic PLA',
        '--force-planar',
    ]
    for key, value in json.loads(Path('../process.json').read_text()).items():
        if key not in {'type', 'name', 'compatible_printers', 'from', 'instantiation'}:
            args.extend(['--set', f'{key}={value}'])
    return args + ['-o', output, model]


def cura(model, output, env):
    root = Path('cura/squashfs-root').resolve()
    definitions = root / 'share/cura/resources/definitions'
    env['LD_LIBRARY_PATH'] = str(root)
    env['CURA_ENGINE_SEARCH_PATH'] = str(definitions)
    args = ['/lib64/ld-linux-x86-64.so.2', root / 'CuraEngine', 'slice',
            '-j', definitions / 'fdmprinter.def.json']
    for setting in [
        'machine_width=350', 'machine_depth=350', 'machine_height=350',
        'machine_center_is_zero=false', 'center_object=true',
        'machine_nozzle_size=0.4', 'material_diameter=1.75',
        'layer_height=0.2', 'layer_height_0=0.2', 'wall_line_count=4',
        'top_layers=4', 'bottom_layers=4', 'infill_sparse_density=40',
        'infill_pattern=gyroid', 'infill_line_distance=1.0', 'infill_line_width=0.4',
        'support_enable=false', 'roofing_layer_count=0', 'flooring_layer_count=0',
        'adhesion_type=none',
    ]:
        args.extend(['-s', setting])
    return args + ['-e0', '-s', 'material_diameter=1.75', '-s', 'machine_nozzle_size=0.4',
                   '-o', output, '-l', model]


def command(name, model, output, env):
    if name in ('new', 'old'):
        return pancake(name, model, output)
    if name == 'cura':
        return cura(model, output, env)
    if name == 'gladius':
        identity = [[float(i == j) for j in range(4)] for i in range(4)]
        return ['gladius/target/x86_64-unknown-linux-gnu/release/gladius_slicer',
                '-s', Path('../gladius.json').resolve(), '-o', output,
                json.dumps({'Raw': [str(model), identity]})]
    if name == 'three':
        return ['node', '../three.mjs', model, output]
    if name in PLATE:
        app = 'orca/OrcaSlicer.app/Contents/MacOS/OrcaSlicer' if MAC else f'{name}/squashfs-root/AppRun'
        return [app, '--load-settings', '../machine.json;../process.json',
                '--slice', '0', '--orient', '0', '--arrange', '0',
                '--outputdir', output.parent, model]
    args = [
        'super/superslicer' if name == 'super' else 'prusa/squashfs-root/AppRun',
        '--export-gcode', '--nozzle-diameter', '0.4',
        '--filament-diameter', '1.75', '--layer-height', '0.2',
        '--first-layer-height', '0.2', '--perimeters', '4',
        '--fill-density', '40%', '--fill-pattern', 'gyroid',
        '--top-solid-layers', '4', '--bottom-solid-layers', '4',
        '--skirts', '0', '--bed-shape', '0x0,350x0,350x350,0x350',
        '--center', '175,175', '--output', output, model,
    ]
    return args + ['--dont-arrange'] if name == 'super' else args
