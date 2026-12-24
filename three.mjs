import fs from 'node:fs'
import {createSlicer} from './work/three/package/engine/index.js'

const slicer = await createSlicer()
const result = slicer.slice(new Uint8Array(fs.readFileSync(process.argv[2])), {
  layer_height: 0.2, first_layer_height: 0.2, nozzle_diameter: 0.4, filament_diameter: 1.75,
  wall_loops: 4, top_shell_layers: 4, bottom_shell_layers: 4, enable_support: false,
  infill_density: 0.4, sparse_infill_pattern: 'gyroid', bed_width: 350, bed_depth: 350,
  auto_center: true, skirt_loops: 0
})
if (result.error) throw new Error(result.error)
fs.writeFileSync(process.argv[3], result.gcode)
