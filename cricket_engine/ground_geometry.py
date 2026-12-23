"""Geometry traced from stadium illustrations, in image pixels (not surveyed metres)."""
import numpy as np
from PIL import Image
from scipy import ndimage


def trace_ground(path):
    pixels = np.asarray(Image.open(path).convert('RGBA')).astype(float)
    h, w = pixels.shape[:2]
    r, g, b, alpha = np.moveaxis(pixels, -1, 0)
    grass = (g > r * 1.05) & (g > b * 1.05) & (alpha > 128)
    labels, _ = ndimage.label(grass)
    sizes = np.bincount(labels.ravel()); sizes[0] = 0
    field = ndimage.binary_fill_holes(labels == sizes.argmax())
    # The series depicts the playing strip vertically. Identify its central,
    # narrow light rectangle; alternate diagrams depict several adjacent strips.
    light = (r > 155) & (g > 150) & (b > 100) & (alpha > 128) & (abs(r-g) < 45) & (r >= g-7)
    light[:int(h*.3)] = False; light[int(h*.75):] = False
    light[:, :int(w*.3)] = False; light[:, int(w*.7):] = False
    labels, _ = ndimage.label(light)
    strips = []
    for label, slices in enumerate(ndimage.find_objects(labels), 1):
        if slices is None:
            continue
        y, x = slices
        dy, dx = y.stop-y.start, x.stop-x.start
        area = np.count_nonzero(labels[slices] == label)
        if 50 <= dy <= h*.2 and 5 <= dx <= 32 and dy/dx >= 3 and area/(dx*dy) > .4:
            strips.append((x.start+dx/2, y.start, y.stop-1))
    if not strips:
        raise ValueError(f'Cannot locate pitch in {path}')
    # Multiple parallel strips use their collective midpoint.
    x = float(np.median([s[0] for s in strips]))
    top = float(np.median([s[1] for s in strips]))
    bottom = float(np.median([s[2] for s in strips]))
    batter = np.array([x, bottom-3])
    far_wicket = np.array([x, top+3])
    angles = np.arange(360.)
    theta = np.deg2rad(angles)
    distances = np.arange(0, np.hypot(w,h), .5)
    radii = []
    white = (r > 190) & (g > 190) & (b > 170) & (np.maximum.reduce([r,g,b])-np.minimum.reduce([r,g,b]) < 50) & (alpha>128)
    for angle in theta:
        xx = np.rint(x - np.cos(angle)*distances).astype(int)
        yy = np.rint(batter[1] + np.sin(angle)*distances).astype(int)
        valid = (xx>=0)&(xx<w)&(yy>=0)&(yy<h)
        ids = np.flatnonzero(valid)
        inside = field[yy[ids],xx[ids]]
        # First exit from the connected playing surface.
        exits = ids[(distances[ids]>20) & ~inside]
        edge = distances[exits[0]] if len(exits) else distances[ids[-1]]
        rope = ids[(distances[ids] > edge*.88) & (distances[ids] <= edge) & white[yy[ids],xx[ids]]]
        # Use the outermost white crossing: dimension labels sit just inside
        # the rope and must not create dents in the traced boundary.
        radii.append(float(distances[rope[-1]]) if len(rope) else float(edge))
    # Suppress isolated text/anti-aliasing hits without imposing an ellipse.
    radii = ndimage.median_filter(radii, size=7, mode='wrap')
    if min(radii) <= 20:
        raise ValueError(f'Invalid boundary trace in {path}')
    return dict(batter=batter.tolist(), far_wicket=far_wicket.tolist(),
                radii=radii.tolist(), width=w, height=h,
                method='Playing-surface and boundary-line trace from Wikimedia illustration')
