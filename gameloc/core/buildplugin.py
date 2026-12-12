"""Detect a Unity game and prepare the BepInEx font/RTL plugin build."""
import configparser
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
ALIGNMENT_DEFAULTS = {
    "KeepAlignment": "",
    "ForceRight": "",
    "ForceLeft": "",
    "AutoRightAlignMinLength": "30",
    "LogTexts": "false",
}


def _read_config(path):
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    if path.exists():
        try:
            parser.read(path, encoding="utf-8")
        except configparser.Error as e:
            raise ValueError("could not read plugin config: %s" % e) from e
    return parser


def _write_config(path, parser):
    try:
        with path.open("w", encoding="utf-8") as f:
            parser.write(f)
    except configparser.Error as e:
        raise ValueError("could not write plugin config: %s" % e) from e


def get_alignment_settings(info):
    """Return saved alignment settings, using plugin defaults when not configured."""
    path = info.folder / "BepInEx" / "config" / CONFIG_NAME
    parser = _read_config(path)
    values = dict(ALIGNMENT_DEFAULTS)
    if parser.has_section("Alignment"):
        values.update(parser["Alignment"])
    try:
        values["AutoRightAlignMinLength"] = int(values["AutoRightAlignMinLength"])
    except ValueError as e:
        raise ValueError("AutoRightAlignMinLength must be an integer") from e
    values["KeepAlignment"] = values["KeepAlignment"].replace(";", "\n")
    values["ForceRight"] = values["ForceRight"].replace(";", "\n")
    values["ForceLeft"] = values["ForceLeft"].replace(";", "\n")
    values["LogTexts"] = values["LogTexts"].strip().lower() in ("true", "1", "yes", "on")
    return values


def _path_list(value):
    paths = []
    for item in value.replace("\r\n", "\n").replace("\r", "\n").replace(";", "\n").split("\n"):
        item = item.strip().replace("\\", "/")
        if item and item not in paths:
            paths.append(item)
    return paths


def set_alignment(info, keep_alignment="", force_right="", force_left="",
                  min_length=30, log_texts=False):
    """Save automatic and per-object alignment preferences to the BepInEx config."""
    if min_length < 0:
        raise ValueError("minimum text length cannot be negative")
    keep = _path_list(keep_alignment)
    right = _path_list(force_right)
    left = _path_list(force_left)
    conflicts = {p.casefold() for p in right} & {p.casefold() for p in left}
    if conflicts:
        raise ValueError("an object cannot be in both ForceRight and ForceLeft")

    config = info.folder / "BepInEx" / "config"
    config.mkdir(parents=True, exist_ok=True)
    path = config / CONFIG_NAME
    parser = _read_config(path)
    if not parser.has_section("Alignment"):
        parser.add_section("Alignment")
    values = {
        "KeepAlignment": ";".join(keep),
        "ForceRight": ";".join(right),
        "ForceLeft": ";".join(left),
        "AutoRightAlignMinLength": str(min_length),
        "LogTexts": str(bool(log_texts)).lower(),
    }
    for key, value in values.items():
        parser.set("Alignment", key, value)
    _write_config(path, parser)
    return path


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
    path = config / CONFIG_NAME
    parser = _read_config(path)
    if not parser.has_section("Font"):
        parser.add_section("Font")
    parser.set("Font", "File", font.name)
    parser.set("Font", "OsName", os_name.strip())
    _write_config(path, parser)
    return plugins / font.name, path
