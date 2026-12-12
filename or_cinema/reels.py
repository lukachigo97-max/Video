"""Shot lists for the three OR reels.

Coordinates are normalised to the source frame (after rotation):
  c0/c1  camera-window centre at the start/end of the shot
  w0/w1  window width as a fraction of the source width (height follows the layout)
  t      in-point (s), speed = playback speed (0.5 = half speed via frame interpolation)
  dolly  depth-parallax push for stills (near objects grow by this much more than far)
  blur   graphic areas to obscure: {'kf': [(tau, cx, cy, rx, ry), ...]}
  stab   stabilisation strength (Gaussian sigma in frames), 0 = off
  exp    exposure trim in stops on top of the automatic key
  xin    dissolve frames from the previous shot; the shot is lengthened by the same
         amount so every cut stays on the whole-second grid
"""

V = {
    '5492': 'IMG_5492.mov',
    '5557': 'IMG_5557.mov',
    '6612': 'IMG_6612.mov',
    '7279': 'IMG_7279.mov',
    '8097': 'IMG_8097.mov',
    '3306': 'copy_3306215F-DB60-499F-92A5-B02A8E980E5D.mov',
    'dam': 'dam 2026-04-15 1542426618625A53D2.mov',
    'vc': 'vclassic 2026-04-15 154351460631A62AEB.mov',
    '2294': 'IMG_2294.mov',
}


def P(name):
    return f'photo_{name}.jpg'


# Graphic or private areas in source coordinates ('kft' keys on clip seconds).
BLUR = {
    'profile_cautery': [{'kf': [(0, 0.16, 0.75, 0.22, 0.09)]}],
    'profile_lookup': [{'kf': [(0, 0.12, 0.75, 0.17, 0.08)]}],
    'team_lamp': [{'kf': [(0, 0.24, 0.74, 0.28, 0.09)]}],
    '5492': [{'kf': [(0, 0.50, 0.905, 0.33, 0.08)]}],
    # open field under the lamp
    'dam': [{'kft': [(11.0, 0.35, 0.60, 0.16, 0.085), (12.5, 0.38, 0.61, 0.16, 0.085),
                     (13.9, 0.38, 0.65, 0.16, 0.085)]}],
    # wall monitor showing a person's photo (drifts down as the camera tilts up)
    '5557': [{'kft': [(0.5, 0.15, 0.035, 0.18, 0.05), (3.0, 0.14, 0.095, 0.18, 0.05),
                      (6.0, 0.17, 0.16, 0.18, 0.05), (9.0, 0.12, 0.23, 0.18, 0.05),
                      (12.5, 0.11, 0.245, 0.18, 0.05)], 'dim': 0.3},
             # small text screen in the top-left corner
             {'kft': [(5.0, 0.03, 0.02, 0.08, 0.035), (12.5, 0.03, 0.04, 0.08, 0.04)], 'dim': 0.3}],
}

REEL1 = dict(  # widescreen band, teal
    name='reel1_widescreen_teal', layout='band', look='teal', seed=101,
    shots=[
        dict(src=P('glove_close'), dur=3, c0=(0.55, 0.45), w0=1.0, c1=(0.55, 0.46), w1=0.88, dolly=0.04, wb=0.9),
        dict(src=P('gloves_on'), dur=2, c0=(0.55, 0.21), w0=1.0, c1=(0.60, 0.20), w1=0.90, dolly=0.03,
             focus=(0.85, 0.20), wb=0.9),
        dict(src=V['5557'], t=1.0, speed=0.75, dur=3, c0=(0.50, 0.42), w0=1.0, c1=(0.52, 0.42), w1=0.90,
             stab=8, blur=BLUR['5557']),
        dict(src=P('handoff'), dur=2, c0=(0.50, 0.66), w0=1.0, c1=(0.48, 0.66), w1=0.88, dolly=0.04,
             wb=0.9, exp=0.3),
        dict(src='ai_needleholder.png', dur=2, c0=(0.50, 0.50), w0=0.95, w1=0.85, dolly=0.04),
        dict(src=V['8097'], t=4.0, speed=0.6, dur=3, c0=(0.50, 0.31), w0=1.0, c1=(0.45, 0.32), w1=0.92,
             stab=10),
        dict(src=V['5492'], t=0.0, speed=0.5, dur=3, c0=(0.50, 0.60), w0=1.0, w1=0.94, stab=8,
             blur=BLUR['5492']),
        dict(src=V['7279'], t=5.25, speed=0.8, dur=3 + 10 / 30, c0=(0.45, 0.52), w0=1.0, c1=(0.55, 0.60),
             w1=0.88, xin=10),
        dict(src=V['dam'], t=11.0, dur=3, c0=(0.50, 0.33), w0=1.0, c1=(0.50, 0.38), w1=0.93, stab=10,
             blur=BLUR['dam']),
        dict(src=P('lamp_hero'), dur=3, c0=(0.50, 0.17), w0=1.0, w1=0.90, dolly=0.05, wb=0.9, exp=0.5),
    ])

REEL2 = dict(  # widescreen band, black & white: a portrait study, close and wide shots alternating
    name='reel2_widescreen_bw', layout='band', look='bw', seed=202,
    shots=[
        dict(src=P('bw_front'), dur=3, c0=(0.45, 0.47), w0=1.0, w1=0.90, dolly=0.04),
        dict(src=V['6612'], t=2.2, speed=0.5, dur=2, c0=(0.45, 0.40), w0=1.0, c1=(0.43, 0.40), w1=0.92, stab=8),
        dict(src=P('clasped'), dur=2, c0=(0.62, 0.52), w0=1.0, w1=0.88, dolly=0.04),
        dict(src=P('team_lamp'), dur=3, c0=(0.55, 0.38), w0=1.0, w1=0.90, blur=BLUR['team_lamp'],
             win=[(0.55, 0.50, 0.35, 0.60, 1.0)]),
        dict(src=V['2294'], t=1.6, speed=0.6, dur=3, c0=(0.50, 0.17), w0=1.0, w1=0.94, stab=8),
        dict(src=V['vc'], t=1.0, dur=2, c0=(0.56, 0.33), w0=1.0, c1=(0.56, 0.35), w1=0.93,
             win=[(0.68, 0.55, 0.38, 0.75, 1.3)]),
        dict(src=P('profile_lookup'), dur=2, c0=(0.60, 0.35), w0=1.0, w1=0.90, blur=BLUR['profile_lookup'],
             win=[(0.62, 0.45, 0.30, 0.60, 1.2)]),
        dict(src=V['3306'], t=4.35, speed=0.35, dur=2, c0=(0.60, 0.62), w0=1.0, w1=0.93),
        dict(src=V['5557'], t=4.0, speed=0.75, dur=3, c0=(0.50, 0.42), w0=1.0, w1=0.92, stab=8,
             blur=BLUR['5557']),
        dict(src=V['5557'], t=9.0, dur=3 + 12 / 30, c0=(0.55, 0.14), w0=1.0, w1=0.90, stab=8, blur=BLUR['5557'],
             xin=12),
    ])

REEL3 = dict(  # full-screen 9:16, teal
    name='reel3_fullscreen_teal', layout='full', look='teal', seed=303,
    shots=[
        dict(src=P('lamp_hero'), dur=3, c0=(0.50, 0.50), w0=0.84, c1=(0.50, 0.47), w1=0.75, dolly=0.05,
             focus=(0.50, 0.60), wb=0.9, exp=0.4),
        dict(src=V['5557'], t=6.0, dur=3, c0=(0.50, 0.50), w0=1.0, w1=0.92, stab=10, blur=BLUR['5557']),
        dict(src=P('glove_close'), dur=2, c0=(0.50, 0.50), w0=0.84, w1=0.76, dolly=0.04, wb=0.9),
        dict(src=V['2294'], t=1.5, dur=3, c0=(0.50, 0.50), w0=1.0, w1=0.92, stab=10, exp=-0.3,
             win=[(0.45, 0.40, 0.45, 0.55, 1.0)]),
        dict(src=P('handoff'), dur=2, c0=(0.50, 0.50), w0=0.84, c1=(0.50, 0.60), w1=0.78, dolly=0.04,
             wb=0.9, exp=-0.5),
        dict(src=V['5492'], t=0.0, speed=0.5, dur=3, c0=(0.50, 0.50), w0=1.0, w1=0.94, stab=8,
             blur=BLUR['5492']),
        dict(src=P('lamp_down'), dur=2, c0=(0.50, 0.50), w0=0.84, c1=(0.45, 0.55), w1=0.78, dolly=0.04, wb=0.9),
        dict(src=V['7279'], t=5.25, speed=0.8, dur=3 + 10 / 30, c0=(0.50, 0.50), w0=1.0, c1=(0.50, 0.45),
             w1=0.90, xin=10),
        dict(src=V['dam'], t=11.0, dur=3, c0=(0.50, 0.50), w0=1.0, w1=0.93, stab=10, blur=BLUR['dam']),
        dict(src=P('gloves_on'), dur=3, c0=(0.58, 0.50), w0=0.84, c1=(0.60, 0.45), w1=0.76, dolly=0.03,
             wb=0.9),
    ])

REELS = {'1': REEL1, '2': REEL2, '3': REEL3}
