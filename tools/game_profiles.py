"""Exact input identities for game-specific extractors; no copyrighted assets."""
from dataclasses import dataclass
from pathlib import Path
from fusion_profile import FUSION_SHA1


@dataclass(frozen=True)
class GameProfile:
    key: str
    title: str
    rom_sha1: str
    magic: bytes
    nds_title: bytes
    template: str
    filename: str
    directory: str
    rom_bytes: int = 8 * 1024 * 1024
    config: bytes = b'{}\n'

    @property
    def data_root(self):
        return Path(self.directory) / self.rom_sha1

    @property
    def data_dir(self):
        return self.data_root / 'v1'


FUSION = GameProfile('fusion', 'Fusion', FUSION_SHA1, b'FUSPKG01', b'FUSION DS   ',
                     'FusionTemplate.nds', 'Fusion.nds', '_fusion')
ALTTP = GameProfile('alttp', 'Zelda ALttP', 'a272055abbbf6c26b0cd54c87395d01699589161',
                    b'ZELPKG01', b'ZELDA DS    ', 'ZeldaTemplate.nds', 'Zelda.nds', '_alttp')
EMERALD = GameProfile('emerald', 'Pokemon Emerald', 'f3ae088181bf583e55daf962a92bb46f4f1d07b7',
                      b'EMRPKG01', b'EMERALD DS  ', 'EmeraldTemplate.nds', 'Emerald.nds',
                      '_emerald', 16 * 1024 * 1024,
                      b'{"runSettings":{"jitPatchAddresses":["0x08000208","0x08000214",'
                      b'"0x08000258","0x0800034C","0x08000358","0x08000378",'
                      b'"0x08000384","0x08000394"]}}\n')
ZEROMISSION = GameProfile('zeromission', 'Zero Mission', '5de8536afe1f0078ee6fe1089f890e8c7aa0a6e8',
                          b'ZMPKG001', b'ZERO MISSION', 'ZeroMissionTemplate.nds',
                          'ZeroMission.nds', '_zeromission', 8 * 1024 * 1024,
                          b'{"runSettings":{"jitPatchAddresses":["0x080000C4","0x080000D0",'
                          b'"0x08000114","0x080001E4","0x080001F0","0x08000210",'
                          b'"0x0800021C","0x0800022C"]}}\n')
COTM = GameProfile('cotm', 'Circle of the Moon', 'd661b01eb94186435723ac03344792c11c20c522',
                   b'COTMPK01', b'CIRCLE MOON ', 'CircleMoonTemplate.nds', 'CircleMoon.nds', '_cotm')
HOD = GameProfile('hod', 'Harmony of Dissonance', 'b90da0d9be0b3a0893cd9e2c399056bcf9579e21',
                  b'HODPKG01', b'HARMONY DS  ', 'HarmonyTemplate.nds', 'Harmony.nds', '_hod',
                  config=b'{"runSettings":{"jitPatchAddresses":["0x080000C4","0x080000D0","0x08000110","0x080001C8","0x080001D4","0x080001F4","0x08000200","0x0800020C"]}}\n')
AOS = GameProfile('aos', 'Aria of Sorrow', 'abd71fe01ebb201bcc133074db1dd8c5253776c7',
                  b'AOSPKG01', b'ARIA DS     ', 'AriaTemplate.nds', 'Aria.nds', '_aos',
                  config=b'{"runSettings":{"jitPatchAddresses":["0x080000C4","0x080000D0","0x08000108","0x0800019C","0x080001A8","0x080001C8","0x080001D4"]}}\n')
CASTLEVANIA = ('cotm', 'hod', 'aos')
PROFILES = {p.key: p for p in (FUSION, ALTTP, EMERALD, ZEROMISSION, COTM, HOD, AOS)}
