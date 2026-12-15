import json
import os
import random
import randomcolor
import svgwrite

random.seed(42)
rand_color = randomcolor.RandomColor(seed=42)

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(OUT_DIR, 'segments.json')) as f:
    data = json.load(f)

layer_names = {'49': 'metal1', '51': 'metal2', '62': 'metal3', '31': 'metal4'}

for layer, segments in data.items():
    print('Rendering layer {} ({}) - {} segments...'.format(layer, layer_names.get(layer, layer), len(segments)))
    svg_path = os.path.join(OUT_DIR, 'layer-{}.svg'.format(layer))
    dwg = svgwrite.Drawing(svg_path, size=('1200px', '1000px'), viewBox='0 0 1200 1000', profile='tiny')
    dwg.add(dwg.rect(insert=(0, 0), size=('1200', '1000'), fill='rgb(10,10,10)'))
    for segment in segments:
        r, g, b = rand_color.generate(format_='Array,rgb')[0]
        color = svgwrite.rgb(r, g, b)
        for x, y, w, h in segment['e']:
            x /= 500.0
            y /= 500.0
            w /= 500.0
            h /= 500.0
            dwg.add(dwg.rect((100 + x, 100 + (400000 / 500.0) - y - h), (max(w, 0.4), max(h, 0.4)), fill=color))
    dwg.save()
    print('Saved:', svg_path)
