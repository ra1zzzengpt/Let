"""Brief local emblem animation; Hyprland animates the window on the GPU."""
import math

DURATION = .32


def frame(progress):
    p = max(0., min(1., progress))
    eased = 1-(1-p)**3
    return {'emblem_alpha':min(1.,p/.15)*max(0.,1-p)**2,
            'emblem_scale':.76+.24*eased,
            'angle':(1-eased)*math.pi/2}
