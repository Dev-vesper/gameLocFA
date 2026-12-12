# GameLoc Studio

GameLoc Studio is a Windows desktop app for localizing Unity game text in JSON dumps. It recursively scans nested JSON for `m_Text` string fields without case-sensitive key matching, and includes translation editing, RTL rendering, dump building, JSON search/editing, and a BepInEx plugin helper.

Plugin setup installs bundled BepInEx 5.4.23.6 (Windows x64) and Vazirmatn by default; custom TTF/OTF fonts remain supported.

## Requirements

- Windows
- Python 3.11+

## Run

```powershell
python -m pip install -r requirements.txt
python run.py
```

## Test

```powershell
python -m pip install pytest
python -m pytest -q tests/test_core.py
$env:QT_QPA_PLATFORM = "offscreen"
python tests/smoke_gui.py
```

## Build a Windows executable

```powershell
python -m pip install -r requirements.txt pyinstaller==6.19.0 pillow==12.1.0
python tools/build_icon.py
python -m PyInstaller --noconfirm --clean --onefile --windowed --name GameLocStudio --icon assets\GameLocStudio.ico --add-data "assets/GameLocStudio.ico;assets" --add-data "assets/BepInEx_win_x64_5.4.23.6.zip;assets" --add-data "assets/Vazirmatn-Regular.ttf;assets" --add-data "gameloc/profiles;gameloc/profiles" --add-data "gameloc/resources/PersianFont.cs;gameloc/resources" run.py
```

The source logo is `assets\GameLocStudio.svg`; `tools\build_icon.py` generates the multi-size Windows icon used by PyInstaller. The executable is created at `dist\GameLocStudio.exe`. GitHub Actions also builds and attaches it to a release when a `v*` tag is pushed. To publish manually, run the **Build and publish Windows release** workflow with an existing pushed tag.
