"""Detect a Unity game and prepare the BepInEx font/RTL plugin build."""
import shutil
from dataclasses import dataclass
from pathlib import Path

RESOURCE_CS = Path(__file__).resolve().parent.parent / "resources" / "PersianFont.cs"
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
MODULES = [
    "UnityEngine", "UnityEngine.CoreModule", "netstandard", "Unity.TextMeshPro",
    "UnityEngine.UI", "UnityEngine.UIModule", "UnityEngine.TextRenderingModule",
    "UnityEngine.TextCoreFontEngineModule",
]


@dataclass
class GameInfo:
    folder: Path
    data_dir: str = ""        # e.g. TheChildrenOfClay_Data
    backend: str = "unknown"  # mono | il2cpp | unknown
    bepinex: bool = False
    missing: list = None


def detect(game_dir) -> GameInfo:
    root = Path(game_dir)
    info = GameInfo(root, missing=[])
    datas = [p for p in root.glob("*_Data") if p.is_dir()]
    if datas:
        info.data_dir = datas[0].name
        if (datas[0] / "Managed" / "Assembly-CSharp.dll").exists():
            info.backend = "mono"
        elif (root / "GameAssembly.dll").exists():
            info.backend = "il2cpp"
    info.bepinex = (root / "BepInEx" / "core" / "BepInEx.dll").exists()
    if info.data_dir:
        for m in MODULES:
            if not (datas[0] / "Managed" / (m + ".dll")).exists():
                info.missing.append(m)
    return info


def make_bat(info: GameInfo, source="PersianFont.cs", out="PersianFont.dll") -> str:
    """Every path is quoted: game folders often contain spaces."""
    refs = [r"BepInEx\core\BepInEx.dll"]
    refs += [r"%s\Managed\%s.dll" % (info.data_dir, m) for m in MODULES if m not in info.missing]
    flags = " ".join('/r:"%s"' % r for r in refs)
    return '@echo off\r\n"%s" /target:library /out:"BepInEx\\plugins\\%s" %s "%s"\r\npause\r\n' % (
        CSC, out, flags, source)


def install(info: GameInfo):
    """Copy the plugin source and a build script into the game folder."""
    if not info.data_dir:
        raise ValueError("no *_Data folder found")
    shutil.copy(RESOURCE_CS, info.folder / "PersianFont.cs")
    (info.folder / "build_plugin.bat").write_text(make_bat(info), encoding="utf-8")
    return info.folder / "build_plugin.bat"


CONFIG_NAME = "ir.test.persianfont.cfg"


def set_font(info: GameInfo, font_path, os_name=""):
    """Copy a font file into BepInEx\\plugins and point the plugin's config at it."""
    font = Path(font_path)
    if not font.is_file():
        raise ValueError("font file not found")
    plugins = info.folder / "BepInEx" / "plugins"
    config = info.folder / "BepInEx" / "config"
    plugins.mkdir(parents=True, exist_ok=True)
    config.mkdir(parents=True, exist_ok=True)
    shutil.copy(font, plugins / font.name)
    (config / CONFIG_NAME).write_text(
        "[Font]\n\nFile = %s\n\nOsName = %s\n" % (font.name, os_name.strip()), encoding="utf-8")
    return plugins / font.name, config / CONFIG_NAME
