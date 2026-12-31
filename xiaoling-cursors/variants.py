"""构建时显式传递版本，允许同一进程交替渲染两套原画。"""
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Variant:
    version: str
    name: str
    title: str
    assets: Path

    @property
    def package(self):
        return 'Xiaoling-Moonbeam-' + self.version

    @property
    def theme(self):
        return '小零 · 月光信号 · ' + self.title

    @property
    def output(self):
        return ROOT / 'dist' / self.version


MINT = Variant('v4', 'mint', '薄荷回眸', ROOT / 'assets-mint')
SUNSET = Variant('v3', 'sunset', '夕阳回眸', ROOT / 'assets')
VARIANTS = {key: v for v in (MINT, SUNSET) for key in (v.name, v.version)}
