"""Shared display acceptance checks. The forced branch is emulator-only."""
import struct
from PIL import Image
from fusion_screen_checks import centered_frame


def scale_events(enlarged, offset):
    # Initialization is complete by this point in all four acceptance scripts.
    return [dict(frame=900, region='main', offset=offset, hex='01000000')] if enlarged else []


def verify_display(root, link_map, enlarged, check):
    from test_lid_sleep import symbol
    mode = symbol(link_map, 'gDisplayScaleMode')
    debug = symbol(link_map, 'gDisplayScaleDebug')
    audio = symbol(link_map, 'gDisplayAudioDebug')
    captures = sorted(root.glob('ram-*.bin'))
    reached_edges = False
    for path in captures:
        frame = int(path.stem.split('-')[1])
        if frame <= 900:
            continue
        ram = path.read_bytes()
        state = struct.unpack_from('<5I', ram, debug)
        check(f'display_mode_{frame}', struct.unpack_from('<I', ram, mode)[0] == int(enlarged))
        check(f'display_audio_stack_{frame}', struct.unpack_from('<4I', ram, audio)[3] == 0)
        top = Image.open(root/f'top-{frame:06d}.png').convert('RGB')
        check(f'display_borders_{frame}', centered_frame(top, enlarged))
        if enlarged:
            check(f'scaler_active_{frame}', state[0] > 0)
            check(f'scaler_finishes_in_vblank_{frame}', state[4] == 0 and state[3] < 71
                  and 192 <= state[1] <= state[2] < 263)
            reached_edges |= all(top.crop(box).getbbox() is not None for box in
                                 ((0,10,8,181),(248,10,256,181)))
        else:
            check(f'native_copy_{frame}', state[0] == 0)
    if enlarged:
        check('expanded_picture_reaches_both_sides', reached_edges)
