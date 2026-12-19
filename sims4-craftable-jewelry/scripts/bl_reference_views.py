import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blender_lib as L
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L.clear_scene(); L.setup_render()
head, _ = L.geom_to_object(ROOT + '/extracted/body/yfHead_lod0.geom', 'head', (0.85, 0.7, 0.6, 1))
ear, g = L.geom_to_object(ROOT + '/extracted/casp/5C236/01_015A1849.bin', 'delicate', (0.6, 0.3, 0.9, 1))
# left ear of the Sim is +x. Sims y-up -> Blender z-up.
target = L.s2b((0.075, 1.67, 0.0))
L.ortho_camera(target, (1, 0, 0), 0.16); L.render(ROOT + '/previews/ref_delicate_side.png')
L.ortho_camera(target, (0, -1, 0), 0.16); L.render(ROOT + '/previews/ref_delicate_front.png')
