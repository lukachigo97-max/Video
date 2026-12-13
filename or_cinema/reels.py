"""Shot lists for the three OR reels (full-screen 9:16 action edits).

Coordinates are normalised to the source frame (after rotation):
  path    camera keyframes [(tau, cx, cy, w), ...]: window centre and width as a fraction
          of the source width (height follows 9:16); tau runs 0..1 over the shot
  c0/c1, w0/w1   a simple straight move instead of a path
  rot     roll keyframes [(tau, degrees), ...]
  shake   impacts [(seconds, amplitude_px, decay_s), ...]; hand = handheld drift (px)
  t       in-point (s); speed = playback speed, or a ramp [(tau, speed), ...]
          (frame interpolation fills the slow parts)
  dolly / dolly_kf   depth-parallax push for stills (constant rate, or [(tau, amount), ...])
  ev      exposure keyframes [(tau, stops), ...] on top of the automatic key
  blur    graphic or private areas to obscure ('kf' keys on tau, 'kft' on clip seconds)
  stab    stabilisation strength (Gaussian sigma in frames), 0 = off
  exp     exposure trim in stops; wb = white-balance strength
  tin     transition from the previous shot: zoom, whip, flash or dip

Cuts sit on a 0.5 s grid (120 BPM) so a 120 BPM track lines up when it starts at 0.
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
    # dam, earlier: the lit field while he leans over the table
    'dam_early': [{'kft': [(4.5, 0.57, 0.67, 0.14, 0.065), (5.0, 0.55, 0.675, 0.14, 0.065),
                           (6.0, 0.50, 0.68, 0.15, 0.065), (7.0, 0.43, 0.68, 0.15, 0.065)]}],
    # 3306 (5.13-6.0 s): hands and instruments at the bottom, monitor behind
    '3306_team': [{'kf': [(0, 0.50, 0.93, 0.36, 0.09)], 'dim': 0.8},
                  {'kf': [(0, 0.45, 0.705, 0.21, 0.05)], 'dim': 0.85}],
}

ZOOM = {'kind': 'zoom'}
WHIP_UP = {'kind': 'whip', 'dir': (0, 1)}        # camera tilts up: picture moves down
WHIP_RIGHT = {'kind': 'whip', 'dir': (-1, 0)}    # camera pans right: picture moves left
WHIP_LEFT = {'kind': 'whip', 'dir': (1, 0)}
FLASH = {'kind': 'flash'}

# Surgical lamp switching on: dark, a flicker, full on with a slight overshoot, settle.
LIGHTS_ON = [(0, -5.0), (0.12, -5.0), (0.135, -1.0), (0.155, -3.2), (0.19, 0.6), (0.30, 0.0), (1, 0.0)]
LIGHTS_ON_FAST = [(0, -5.0), (0.20, -5.0), (0.23, -0.8), (0.27, -3.0), (0.34, 0.6), (0.50, 0.0), (1, 0.0)]
# ... and switching off at the end
LIGHTS_OFF = [(0, 0.0), (0.62, 0.0), (0.66, -2.5), (0.69, -0.3), (0.74, -5.0), (1, -5.0)]

REEL1 = dict(  # 9:16 teal: gloves on -> reveal -> fast cuts -> lights on
    name='reel1_action_teal', layout='full', look='teal', seed=101, fade_in=0.4, fade_out=1.0,
    shots=[
        # 1 the glove goes on: slow push and roll, then a zoom-through into the glove
        dict(src=P('glove_close'), dur=2.0,
             path=[(0, 0.43, 0.52, 0.70), (0.5, 0.425, 0.51, 0.62), (1, 0.42, 0.50, 0.48)],
             rot=[(0, -3.0), (1, 1.0)], dolly=0.06, focus=(0.35, 0.55), wb=0.9, exp=0.3),
        # 2 lands tight on the hands pulling the glove, pulls back and tilts up to his face
        dict(src=P('gloves_on'), dur=3.5,
             path=[(0, 0.55, 0.62, 0.38), (0.15, 0.54, 0.60, 0.41), (0.60, 0.58, 0.47, 0.84),
                   (1, 0.69, 0.37, 0.62)],
             rot=[(0, 2.5), (0.6, 0.0), (1, -1.0)], dolly_kf=[(0, 0.10), (0.6, 0.0), (1, 0.06)],
             focus=(0.88, 0.20), wb=0.9, exp=0.6,
             tin=dict(ZOOM, c_out=(0.46, 0.43), s_out=1.9, n_out=7, n_in=8)),
        # 3 profile in cautery smoke: fast, then ramps into slow motion
        dict(src=V['5557'], t=0.2, dur=2.5, speed=[(0, 1.8), (0.28, 1.8), (0.48, 0.32), (1, 0.32)],
             path=[(0, 0.47, 0.45, 0.80), (1, 0.50, 0.42, 0.70)], stab=8, blur=BLUR['5557'], tin=FLASH),
        # 4 instrument handoff: punch-in on the beat
        dict(src=P('handoff'), dur=1.0,
             path=[(0, 0.50, 0.63, 0.56), (0.45, 0.50, 0.64, 0.52), (0.52, 0.50, 0.64, 0.42),
                   (1, 0.50, 0.645, 0.40)],
             shake=[(0.5, 10, 0.15)], dolly=0.05, wb=0.9, exp=0.3),
        # 5 looks up
        dict(src=V['2294'], t=1.2, speed=0.7, dur=1.5, path=[(0, 0.42, 0.40, 0.84), (1, 0.40, 0.40, 0.74)],
             stab=8, tin=WHIP_UP),
        # 6 under the lamp, looking down
        dict(src=P('lamp_down'), dur=1.5, path=[(0, 0.48, 0.50, 0.84), (1, 0.45, 0.62, 0.62)], dolly=0.05,
             wb=0.9, tin=ZOOM),
        # 7 the team under the lamps, slow motion through the smoke
        dict(src=V['5492'], t=0.0, speed=0.5, dur=2.0, path=[(0, 0.50, 0.50, 1.0), (1, 0.55, 0.52, 0.90)],
             stab=8, blur=BLUR['5492'], tin=WHIP_RIGHT),
        # 8 at the table (left surgeon), punch-in
        dict(src=V['8097'], t=4.0, speed=0.6, dur=1.5,
             path=[(0, 0.35, 0.40, 0.64), (0.48, 0.35, 0.40, 0.62), (0.53, 0.35, 0.38, 0.50),
                   (1, 0.36, 0.38, 0.48)],
             shake=[(0.75, 10, 0.15)], stab=10, tin=FLASH),
        # 9 face under the lamp
        dict(src=V['7279'], t=5.2, speed=0.6, dur=2.0, path=[(0, 0.47, 0.50, 0.94), (1, 0.43, 0.52, 0.84)],
             exp=0.3, tin=ZOOM),
        # 10 wide: looks up at the lamp
        dict(src=V['dam'], t=11.3, speed=0.8, dur=2.5, path=[(0, 0.55, 0.42, 0.84), (1, 0.60, 0.40, 0.74)],
             stab=10, blur=BLUR['dam']),
        # 11 lights on: the lamp flickers on, slow pull back, fade out
        dict(src=P('lamp_hero'), dur=3.0, path=[(0, 0.50, 0.45, 0.66), (1, 0.50, 0.50, 0.84)],
             ev=LIGHTS_ON, shake=[(0.57, 6, 0.2)], dolly_kf=[(0, 0.06), (1, 0.0)], focus=(0.50, 0.55),
             wb=0.9, exp=0.4, tin={'kind': 'dip', 'n_out': 9, 'n_in': 0}),
    ])

REEL2 = dict(  # 9:16 black & white: portrait study, close and wide shots alternating
    name='reel2_action_bw', layout='full', look='bw', seed=202, fade_in=0.4, fade_out=1.0,
    shots=[
        # 1 front portrait: slow push to the eyes
        dict(src=P('bw_front'), dur=2.5, path=[(0, 0.47, 0.50, 0.75), (1, 0.46, 0.47, 0.48)],
             rot=[(0, -1.5), (1, 0.5)], dolly=0.06, focus=(0.45, 0.47)),
        # 2 from below, slow motion (60 fps source)
        dict(src=V['6612'], t=2.2, speed=0.5, dur=2.0, path=[(0, 0.50, 0.45, 0.94), (1, 0.50, 0.42, 0.84)],
             stab=8, tin=ZOOM),
        # 3 clasped hands
        dict(src=P('clasped'), dur=1.5, path=[(0, 0.62, 0.50, 0.62), (1, 0.64, 0.50, 0.48)],
             rot=[(0, -2.0), (1, 0.5)], dolly=0.05, tin=WHIP_RIGHT),
        # 4 under the lamp with the team
        dict(src=P('team_lamp'), dur=2.0, path=[(0, 0.56, 0.42, 0.84), (1, 0.60, 0.42, 0.62)],
             blur=BLUR['team_lamp'], win=[(0.57, 0.52, 0.40, 0.55, 1.0)], tin=FLASH),
        # 5 dark room, looking down
        dict(src=V['7279'], t=1.2, speed=0.4, dur=1.5, path=[(0, 0.55, 0.45, 0.94), (1, 0.57, 0.42, 0.84)],
             exp=-0.3),
        # 6 front, under the lamp
        dict(src=V['vc'], t=1.0, speed=1.25, dur=1.5, path=[(0, 0.55, 0.45, 0.94), (1, 0.57, 0.40, 0.80)],
             tin=ZOOM),
        # 7 profile, looking up
        dict(src=P('profile_lookup'), dur=1.5, path=[(0, 0.58, 0.45, 0.72), (1, 0.55, 0.40, 0.56)],
             blur=BLUR['profile_lookup'], win=[(0.50, 0.42, 0.32, 0.55, 1.2)], tin=WHIP_UP),
        # 8 low angle with the lamp and the nurse
        dict(src=V['3306'], t=4.35, speed=0.5, dur=1.5, path=[(0, 0.55, 0.50, 0.94), (1, 0.60, 0.55, 0.84)]),
        # 9 at the table, punch-in
        dict(src=V['8097'], t=0.0, speed=0.5, dur=1.5,
             path=[(0, 0.28, 0.38, 0.58), (0.45, 0.28, 0.38, 0.56), (0.52, 0.27, 0.36, 0.46),
                   (1, 0.27, 0.36, 0.44)],
             shake=[(0.75, 10, 0.15)], stab=10, tin=FLASH),
        # 10 the team under the lamps, slow motion
        dict(src=V['5492'], t=4.0, speed=0.5, dur=2.0, path=[(0, 0.50, 0.50, 1.0), (1, 0.62, 0.55, 0.85)],
             stab=8, blur=BLUR['5492'], tin=ZOOM),
        # 11 profile: fast, then slow
        dict(src=V['5557'], t=6.0, dur=2.0, speed=[(0, 1.6), (0.3, 1.6), (0.5, 0.4), (1, 0.4)],
             path=[(0, 0.47, 0.42, 0.80), (1, 0.50, 0.40, 0.70)], stab=8, blur=BLUR['5557'], tin=WHIP_LEFT),
        # 12 looks up into the light, fade out
        dict(src=V['2294'], t=2.4, speed=0.5, dur=2.5, path=[(0, 0.42, 0.40, 0.84), (1, 0.40, 0.38, 0.66)],
             stab=8, tin={'kind': 'dip', 'n_out': 6, 'n_in': 6}),
    ])

REEL3 = dict(  # 9:16 teal: lights on -> the team at work -> lights off
    name='reel3_action_teal', layout='full', look='teal', seed=303, fade_in=0.0, fade_out=0.8,
    shots=[
        # 1 lamp close-up switching on, slow motion
        dict(src=V['3306'], t=0.70, speed=0.25, dur=1.5, path=[(0, 0.45, 0.50, 0.92), (1, 0.45, 0.50, 0.78)],
             ev=LIGHTS_ON_FAST, shake=[(0.5, 7, 0.2)]),
        # 2 face under the lamp
        dict(src=V['7279'], t=6.4, speed=0.5, dur=2.0, path=[(0, 0.45, 0.52, 0.92), (1, 0.52, 0.55, 0.84)],
             exp=0.3, tin=FLASH),
        # 3 operating, cautery in hand
        dict(src=P('profile_cautery'), dur=1.5, path=[(0, 0.55, 0.45, 0.70), (1, 0.55, 0.42, 0.56)],
             rot=[(0, 1.5), (1, -0.5)], blur=BLUR['profile_cautery'], win=[(0.50, 0.45, 0.35, 0.55, 1.0)],
             tin=WHIP_LEFT),
        # 4 with the nurse under the lamp
        dict(src=V['3306'], t=5.15, speed=0.5, dur=1.5, path=[(0, 0.55, 0.42, 0.84), (1, 0.62, 0.48, 0.74)],
             blur=BLUR['3306_team']),
        # 5 the gloved hand, then his face
        dict(src=P('gloves_on'), dur=2.0, path=[(0, 0.25, 0.38, 0.40), (0.5, 0.47, 0.42, 0.55), (1, 0.70, 0.30, 0.60)],
             rot=[(0, -2.0), (1, 0.5)], dolly=0.04, focus=(0.90, 0.20), wb=0.9, exp=0.6, tin=ZOOM),
        # 6 the team under the lamps
        dict(src=V['5492'], t=6.0, speed=0.5, dur=2.0, path=[(0, 0.62, 0.52, 0.80), (1, 0.66, 0.55, 0.70)],
             stab=8, blur=BLUR['5492'], tin=WHIP_RIGHT),
        # 7 instrument handoff, snap out on the beat
        dict(src=P('handoff'), dur=1.0,
             path=[(0, 0.49, 0.66, 0.34), (0.45, 0.49, 0.66, 0.36), (0.52, 0.50, 0.64, 0.50), (1, 0.50, 0.64, 0.52)],
             shake=[(0.5, 10, 0.15)], dolly=0.05, wb=0.9, exp=0.3, tin=FLASH),
        # 8 turns to the light
        dict(src=V['8097'], t=2.0, speed=0.5, dur=1.5, path=[(0, 0.38, 0.38, 0.62), (1, 0.38, 0.36, 0.52)],
             stab=10),
        # 9 wide, leaning over the table under the lamp
        dict(src=V['dam'], t=4.5, speed=1.0, dur=2.0, path=[(0, 0.55, 0.42, 0.84), (1, 0.58, 0.45, 0.72)],
             stab=10, blur=BLUR['dam_early'], tin=ZOOM),
        # 10 looks down at the work
        dict(src=V['2294'], t=4.4, speed=1.0, dur=1.5, path=[(0, 0.42, 0.40, 0.84), (1, 0.40, 0.42, 0.74)],
             stab=8, tin=WHIP_UP),
        # 11 headlights under the lamps
        dict(src=V['7279'], t=2.3, speed=0.5, dur=1.5, path=[(0, 0.50, 0.48, 0.94), (1, 0.55, 0.52, 0.82)]),
        # 12 clasped hands
        dict(src=P('clasped'), dur=1.5, path=[(0, 0.65, 0.50, 0.50), (1, 0.62, 0.50, 0.40)],
             rot=[(0, 1.5), (1, -1.0)], dolly=0.05, wb=0.9, tin=FLASH),
        # 13 the lamp above him, then lights off
        dict(src=V['5557'], t=10.0, speed=0.5, dur=2.5, path=[(0, 0.50, 0.42, 0.84), (1, 0.50, 0.40, 0.70)],
             stab=8, blur=BLUR['5557'], ev=LIGHTS_OFF, tin=ZOOM),
    ])

_REEL4_SHOTS = [
    # 1 cold open: the lamp switches on (slow motion)
    dict(src=V['3306'], t=0.70, speed=0.25, dur=1.5, path=[(0, 0.45, 0.50, 0.92), (1, 0.45, 0.50, 0.78)],
         ev=LIGHTS_ON_FAST, shake=[(0.5, 7, 0.2)]),
    # 2 his face under the lamp
    dict(src=V['7279'], t=6.4, speed=0.5, dur=2.0, path=[(0, 0.45, 0.52, 0.92), (1, 0.52, 0.55, 0.84)],
         exp=0.3, tin=FLASH),
    # 3 profile in cautery smoke: fast, then ramps into slow motion
    dict(src=V['5557'], t=0.2, dur=2.5, speed=[(0, 1.8), (0.28, 1.8), (0.48, 0.32), (1, 0.32)],
         path=[(0, 0.47, 0.45, 0.80), (1, 0.50, 0.42, 0.70)], stab=8, blur=BLUR['5557'], tin=WHIP_LEFT),
    # 4 looks up
    dict(src=V['2294'], t=1.2, speed=0.5, dur=1.5, path=[(0, 0.42, 0.40, 0.84), (1, 0.40, 0.40, 0.74)],
         stab=8, streak=0),
    # 5 the team under the lamps, slow motion through the smoke
    dict(src=V['5492'], t=0.0, speed=0.5, dur=2.0, path=[(0, 0.50, 0.50, 1.0), (1, 0.55, 0.52, 0.90)],
         stab=8, blur=BLUR['5492'], tin=ZOOM),
    # 6-8 a burst of one-second cuts: punch-in, head turn, headlights
    dict(src=V['8097'], t=4.0, speed=0.5, dur=1.0,
         path=[(0, 0.35, 0.40, 0.64), (0.45, 0.35, 0.40, 0.62), (0.52, 0.35, 0.38, 0.50), (1, 0.36, 0.38, 0.48)],
         shake=[(0.5, 10, 0.15)], stab=10, streak=0.35, tin=WHIP_RIGHT),
    dict(src=V['2294'], t=4.8, speed=1.0, dur=1.0, path=[(0, 0.42, 0.40, 0.84), (1, 0.40, 0.42, 0.78)],
         stab=8, streak=0),
    dict(src=V['7279'], t=2.3, speed=0.5, dur=1.0, path=[(0, 0.50, 0.48, 0.94), (1, 0.55, 0.52, 0.86)]),
    # 9 from below, slow motion (60 fps source)
    dict(src=V['6612'], t=2.2, speed=0.5, dur=2.0, path=[(0, 0.50, 0.45, 0.94), (1, 0.50, 0.42, 0.84)],
         stab=8, tin=FLASH),
    # 10 front, under the lamp
    dict(src=V['vc'], t=1.0, speed=1.25, dur=1.5, path=[(0, 0.55, 0.45, 0.94), (1, 0.57, 0.40, 0.80)],
         tin=ZOOM),
    # 11 low angle with the lamp and the nurse
    dict(src=V['3306'], t=4.35, speed=0.5, dur=1.5, path=[(0, 0.55, 0.50, 0.94), (1, 0.60, 0.55, 0.84)],
         tin=WHIP_UP),
    # 12 wide at the table: looks up at the lamp
    dict(src=V['dam'], t=11.3, speed=1.0, dur=2.0, path=[(0, 0.55, 0.42, 0.84), (1, 0.60, 0.40, 0.74)],
         stab=10, blur=BLUR['dam'], spec_win=[(0.2, 0.1, 0.45, 0.35)]),
    # 13 at the table, punch-in
    dict(src=V['8097'], t=0.0, speed=0.5, dur=1.5,
         path=[(0, 0.28, 0.38, 0.58), (0.45, 0.28, 0.38, 0.56), (0.52, 0.27, 0.36, 0.46), (1, 0.27, 0.36, 0.44)],
         shake=[(0.75, 10, 0.15)], stab=10, streak=0.35, tin=FLASH),
    # 14 dark room, looking down
    dict(src=V['7279'], t=1.2, speed=0.5, dur=1.0, path=[(0, 0.55, 0.45, 0.94), (1, 0.57, 0.42, 0.86)],
         tin=ZOOM),
    # 15 the team again, slow motion
    dict(src=V['5492'], t=4.0, speed=0.5, dur=1.5, path=[(0, 0.50, 0.50, 1.0), (1, 0.62, 0.55, 0.85)],
         stab=8, blur=BLUR['5492'], tin=WHIP_LEFT),
    # 16 profile: fast, then slow
    dict(src=V['5557'], t=6.0, dur=2.0, speed=[(0, 1.6), (0.3, 1.6), (0.5, 0.4), (1, 0.4)],
         path=[(0, 0.47, 0.42, 0.80), (1, 0.50, 0.40, 0.70)], stab=8, blur=BLUR['5557']),
    # 17 looks up into the light
    dict(src=V['2294'], t=2.4, speed=0.5, dur=2.0, path=[(0, 0.42, 0.40, 0.84), (1, 0.40, 0.38, 0.70)],
         stab=8, streak=0, tin=WHIP_UP),
    # 18 the lamp above him, then lights off
    dict(src=V['5557'], t=10.0, speed=0.5, dur=2.5, path=[(0, 0.50, 0.42, 0.84), (1, 0.50, 0.40, 0.70)],
         stab=8, blur=BLUR['5557'], ev=LIGHTS_OFF, tin=ZOOM),
]

REEL4 = dict(  # 9:16, video clips only, one darker cool grade: lights on -> fast cuts -> lights off
    name='reel4_mix_cool', layout='full', look='cool', seed=404, fade_in=0.0, fade_out=0.8,
    shots=[dict(s, key_level=0.60) for s in _REEL4_SHOTS])

REELS = {'1': REEL1, '2': REEL2, '3': REEL3, '4': REEL4}
