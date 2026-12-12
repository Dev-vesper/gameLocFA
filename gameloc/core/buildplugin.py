"""Detect a Unity game and prepare the BepInEx font/RTL plugin build."""
import configparser
import shutil
import stat
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

RESOURCE_CS = Path(__file__).resolve().parent.parent / "resources" / "PersianFont.cs"
CSC = r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
BEPINEX_ARCHIVE_NAME = "BepInEx_win_x64_5.4.23.6.zip"
DEFAULT_FONT_NAME = "Vazirmatn-Regular.ttf"
DEFAULT_FONT_FAMILY = "Vazirmatn"


def _bundled_asset_path(name):
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return root / "assets" / name


BEPINEX_ARCHIVE = _bundled_asset_path(BEPINEX_ARCHIVE_NAME)
DEFAULT_FONT_PATH = _bundled_asset_path(DEFAULT_FONT_NAME)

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
    """Install bundled BepInEx/font assets and prepare the plugin build."""
    if not info.data_dir:
        raise ValueError("no *_Data folder found")
    if info.backend == "il2cpp":
        raise ValueError("The bundled BepInEx 5 plugin requires a Mono Unity game.")
    install_bepinex(info)
    install_default_font(info)
    shutil.copy(RESOURCE_CS, info.folder / "PersianFont.cs")
    (info.folder / "build_plugin.bat").write_text(make_bat(info), encoding="utf-8")
    return info.folder / "build_plugin.bat"


def _archive_target(root, member_name):
    normalized = member_name.replace("\\", "/")
    relative = PurePosixPath(normalized)
    if ("\x00" in normalized or not relative.parts or relative.is_absolute()
            or PureWindowsPath(normalized).drive or ".." in relative.parts):
        raise ValueError("unsafe path in bundled BepInEx archive: %s" % member_name)
    target = root.joinpath(*relative.parts)
    if not target.resolve().is_relative_to(root.resolve()):
        raise ValueError("unsafe path in bundled BepInEx archive: %s" % member_name)
    return target


def install_bepinex(info: GameInfo):
    """Merge bundled BepInEx files into the game without overwriting existing files."""
    root = info.folder.resolve()
    runtime_loader = root / "winhttp.dll"
    plugin_loader = root / "BepInEx" / "core" / "BepInEx.dll"
    if plugin_loader.is_file():
        info.bepinex = True
        return 0, 0
    if runtime_loader.exists():
        raise ValueError(
            "A BepInEx loader already exists without its core files; repair or remove it before installing the bundled package.")

    archive_path = BEPINEX_ARCHIVE
    if not archive_path.is_file():
        raise ValueError("bundled BepInEx archive not found: %s" % archive_path)

    copied = 0
    preserved = 0
    try:
        with zipfile.ZipFile(archive_path) as archive:
            members = archive.infolist()
            unpacked_size = sum(member.file_size for member in members if not member.is_dir())
            if unpacked_size > 128 * 1024 * 1024:
                raise ValueError("bundled BepInEx archive exceeds the 128 MB extraction limit")

            for member in members:
                target = _archive_target(root, member.filename)
                mode = member.external_attr >> 16
                if stat.S_ISLNK(mode):
                    raise ValueError("symbolic links are not allowed in the BepInEx archive")
                if member.is_dir():
                    if target.exists() and not target.is_dir():
                        raise ValueError("cannot create BepInEx directory over a file: %s" % target)
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                if target.exists():
                    if target.is_dir():
                        raise ValueError("cannot install BepInEx file over a directory: %s" % target)
                    preserved += 1
                    continue

                target.parent.mkdir(parents=True, exist_ok=True)
                try:
                    with archive.open(member) as source, target.open("xb") as destination:
                        shutil.copyfileobj(source, destination)
                except FileExistsError:
                    preserved += 1
                else:
                    copied += 1
    except zipfile.BadZipFile as e:
        raise ValueError("bundled BepInEx archive is invalid: %s" % archive_path) from e

    required = (root / "winhttp.dll", root / "BepInEx" / "core" / "BepInEx.dll")
    missing = [str(path.relative_to(root)) for path in required if not path.is_file()]
    if missing:
        raise ValueError("BepInEx installation is incomplete; missing: %s" % ", ".join(missing))

    info.bepinex = True
    return copied, preserved


def install_default_font(info: GameInfo):
    """Install the bundled default font without replacing a user's selected font."""
    if not DEFAULT_FONT_PATH.is_file():
        raise ValueError("bundled default font not found: %s" % DEFAULT_FONT_PATH)

    plugins = info.folder / "BepInEx" / "plugins"
    plugins.mkdir(parents=True, exist_ok=True)
    installed_font = plugins / DEFAULT_FONT_NAME
    if installed_font.exists() and not installed_font.is_file():
        raise ValueError("cannot install the default font over a directory: %s" % installed_font)
    if not installed_font.exists():
        shutil.copy2(DEFAULT_FONT_PATH, installed_font)

    config = info.folder / "BepInEx" / "config"
    config.mkdir(parents=True, exist_ok=True)
    path = config / CONFIG_NAME
    parser = _read_config(path)
    if not parser.has_section("Font"):
        parser.add_section("Font")
    configured_file = parser.get("Font", "File", fallback="").strip()
    if not configured_file:
        configured_file = DEFAULT_FONT_NAME
        parser.set("Font", "File", configured_file)
    if (Path(configured_file).name.casefold() == DEFAULT_FONT_NAME.casefold()
            and not parser.get("Font", "OsName", fallback="").strip()):
        parser.set("Font", "OsName", DEFAULT_FONT_FAMILY)
    _write_config(path, parser)
    return installed_font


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


def get_font_settings(info):
    """Return saved font settings, defaulting to the bundled Vazirmatn font."""
    path = info.folder / "BepInEx" / "config" / CONFIG_NAME
    parser = _read_config(path)
    values = {"File": DEFAULT_FONT_NAME, "OsName": DEFAULT_FONT_FAMILY}
    if parser.has_section("Font"):
        values.update(parser["Font"])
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
