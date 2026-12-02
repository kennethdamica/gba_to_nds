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
PROFILES = {p.key: p for p in (FUSION, ALTTP, EMERALD)}
