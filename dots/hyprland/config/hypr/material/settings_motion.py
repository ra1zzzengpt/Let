"""Opening choreography shared with Let's Caelestia-inspired lock transition."""
import math

DURATION = .72


def frame(progress):
    p = max(0., min(1., progress))
    reveal = max(0., min(1., (p-.22)/.78))
    eased = 1-(1-reveal)**4
    emblem_in = min(1., p/.25)
    emblem_out = max(0., min(1., (.72-p)/.30))
    return {'scale':.76+.24*eased, 'offset':100*(1-eased), 'opacity':eased,
            'emblem_alpha':emblem_in*emblem_out,
            'emblem_scale':.4+.6*emblem_in,
            'angle':(1-min(1.,p/.55))*math.pi}
