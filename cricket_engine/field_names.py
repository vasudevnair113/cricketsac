"""Approximate cricket position names for the displayed field coordinates.

The batter is at the origin, the bowler is toward +y, and a right-handed
batter's off side is +x, matching the reference diagram. Names describe
regions, not fixed coordinates; naming never moves a recommended fielder.
"""
import math


def field_position_name(x, y, boundary, batting_hand='right'):
    off_x = -x if str(batting_hand).strip().casefold() == 'left' else x
    angle = math.degrees(math.atan2(abs(off_x), y))
    depth = math.hypot(x, y) / boundary
    deep = depth >= .55
    short = depth < .28
    if off_x >= 0:
        if angle < 25:
            return 'Long-off' if deep else ('Short mid-off' if short else 'Mid-off')
        if angle < 55:
            name = 'Extra cover'
        elif angle < 80:
            name = 'Cover'
        elif angle < 100:
            name = 'Point'
        elif angle < 125:
            name = 'Backward point'
        else:
            return 'Third man' if deep else ('Slip' if short and angle >= 150 else
                                             'Gully' if short else 'Short third man')
    else:
        if angle < 25:
            return 'Long-on' if deep else ('Short mid-on' if short else 'Mid-on')
        if angle < 80:
            name = 'Midwicket'
        elif angle < 100:
            name = 'Square leg'
        elif angle < 125:
            name = 'Backward square leg'
        else:
            return 'Fine leg' if deep else 'Short fine leg'
    return ('Deep ' + name.lower()) if deep else ('Short ' + name.lower()) if short else name
