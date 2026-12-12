import json
from pathlib import Path

from gameloc.core import ai, buildplugin, extractors, search
from gameloc.core.profiles import Profile, load_profiles
from gameloc.core.rtl import for_tmp, for_visual, render
from gameloc.core.store import Store
from gameloc.core.validate import check


def write(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def test_rtl_modes():
    assert for_tmp("سلام [wait:1]دنیا ۱۲").endswith("۲۱")
    assert "[wait:1]" in for_tmp("سلام [wait:1]دنیا")
    v = for_visual("سلام [wait:1]دنیا", 55, r"\[wait:[^\]]*\]")
    assert "wait" not in v
    long = "کلمه " * 30
    assert for_visual(long, 20).count("\n") >= 5
    assert render("abc", "raw") == "abc"


def test_validate():
    assert check("Hi {0} [wait:1]", "سلام {0} [wait:1]") == []
    assert any("missing" in i for i in check("Hi {0}", "سلام"))
    assert any("shaped" in i for i in check("a", for_tmp("سلام")))


def test_field_profile(tmp_path):
    d = tmp_path / "d"; d.mkdir()
    write(d / "a-1.json", {"m_text": "Play", "x": [{"m_text": "Options"}, {"m_text": "Play"}]})
    p = load_profiles()["TextMeshPro m_text"]
    found = extractors.scan(p, d)
    assert set(found) == {"Play", "Options"} and found["Play"].count == 2
    rep = extractors.apply(p, d, tmp_path / "o", {"Play": "شروع"})
    out = json.loads((tmp_path / "o" / "a-1.json").read_text(encoding="utf-8"))
    assert out["m_text"] == for_tmp("شروع") and out["x"][0]["m_text"] == "Options"
    assert rep.files_written == 1 and rep.entries_written == 2


def test_field_profile_matches_nested_m_text_case_insensitively(tmp_path):
    d = tmp_path / "d"; d.mkdir()
    write(d / "a.json", {
        "m_Text": "Play",
        "components": [
            {"m_text": "Options"},
            {"nested": {"m_Text": "Play", "m_text": 42}},
        ],
    })
    p = load_profiles()["TextMeshPro m_text"]
    found = extractors.scan(p, d)
    assert set(found) == {"Play", "Options"}
    assert found["Play"].count == 2
    assert found["Play"].type == "m_Text"
    assert p.mode_for(found["Play"].id or None, found["Play"].type) == "visual"
    assert p.mode_for(found["Options"].id or None, found["Options"].type) == "tmp"

    report = extractors.apply(p, d, tmp_path / "out", {"Play": "شروع", "Options": "تنظیمات"})
    out = json.loads((tmp_path / "out" / "a.json").read_text(encoding="utf-8"))
    assert out["m_Text"] == for_visual("شروع")
    assert out["components"][0]["m_text"] == for_tmp("تنظیمات")
    assert out["components"][1]["nested"]["m_Text"] == for_visual("شروع")
    assert out["components"][1]["nested"]["m_text"] == 42
    assert report.entries_written == 3


def sample_table():
    def rec(i, t, ty, tr):
        return {"lineID": i, "owner": "Narrator", "text": t, "textType": ty,
                "translationText": {"Array": tr}}
    return {"lines": {"Array": [rec(1, "Hello", 0, ["pt", "ja"]), rec(320, "Play", 5, []),
                                rec(381, "Iron", 9, ["pt"])]}}


def test_table_profile(tmp_path):
    d = tmp_path / "d"; d.mkdir()
    write(d / "s.json", sample_table())
    p = load_profiles()["Adventure Creator SpeechManager"]
    found = extractors.scan(p, d)
    assert set(found) == {"1", "320"}            # keyword type 9 skipped
    assert found["1"].ctx == "Narrator"
    extractors.apply(p, d, tmp_path / "o", {"1": "سلام [wait:1]", "320": "شروع", "381": "آهن"})
    out = json.loads((tmp_path / "o" / "s.json").read_text(encoding="utf-8"))["lines"]["Array"]
    assert out[0]["translationText"]["Array"][1] == "ja"            # other slots intact
    assert out[0]["translationText"]["Array"][0] == for_visual("سلام [wait:1]", 55, p.strip_pattern)
    assert out[1]["translationText"]["Array"] == [render("شروع", "visual", 55)]   # id 320 -> visual
    assert out[2]["translationText"]["Array"] == ["pt"]               # skipped type untouched


def test_profile_modes():
    p = Profile(name="x", mode_by_type={"0": "visual"}, mode_by_id=[{"from": 5, "to": 6, "mode": "raw"}])
    assert p.mode_for("5", 0) == "raw" and p.mode_for("1", 0) == "visual" and p.mode_for("1", 3) == "tmp"


def test_store_and_ai(tmp_path):
    p = load_profiles()["Adventure Creator SpeechManager"]
    d = tmp_path / "d"; d.mkdir(); write(d / "s.json", sample_table())
    s = Store(); added, _ = s.sync(extractors.scan(p, d))
    assert added == 2
    batch = s.batch(10)
    assert batch[0]["speaker"] == "Narrator"
    prompt = ai.build_prompt(batch, "Iron = آهن")
    assert "Iron" in prompt and "Hello" in prompt
    pairs = ai.parse_result('```json\n[{"key":"1","fa":"سلام"},{"key":"zz","fa":"x"}]\n```')
    updated, unknown = s.import_pairs(pairs)
    assert updated == 1 and unknown == ["zz"] and s.translations() == {"1": "سلام"}
    s.save(tmp_path / "t.json"); s2 = Store(); s2.load(tmp_path / "t.json")
    assert s2.entries["1"]["fa"] == "سلام"
    s.export_csv(tmp_path / "t.csv"); s.set_fa("1", ""); s.import_csv(tmp_path / "t.csv")
    assert s.entries["1"]["fa"] == "سلام"
    assert ai.parse_result('{"1": "الف"}') == {"1": "الف"}


def test_search_replace(tmp_path):
    write(tmp_path / "a.json", {"m_text": "Play", "n": {"t": ["Play", "Quit"]}})
    hits, bad = search.search(tmp_path, "play", exact=True)
    assert len(hits) == 2 and bad == 0
    search.replace_value(hits[1], "شروع")
    data = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert data["n"]["t"][0] == "شروع" and (tmp_path / "a.json.bak").exists()


def test_buildplugin(tmp_path):
    data = tmp_path / "Game_Data" / "Managed"; data.mkdir(parents=True)
    (data / "Assembly-CSharp.dll").write_bytes(b"")
    (data / "UnityEngine.dll").write_bytes(b"")
    (tmp_path / "BepInEx" / "core").mkdir(parents=True)
    (tmp_path / "BepInEx" / "core" / "BepInEx.dll").write_bytes(b"")
    info = buildplugin.detect(tmp_path)
    assert info.backend == "mono" and info.bepinex and "Unity.TextMeshPro" in info.missing
    bat = buildplugin.make_bat(info)
    assert '/r:"Game_Data\\Managed\\UnityEngine.dll"' in bat and "TextMeshPro" not in bat
    buildplugin.install(info)
    assert (tmp_path / "PersianFont.cs").exists() and (tmp_path / "build_plugin.bat").exists()
    assert not (tmp_path / "winhttp.dll").exists()
    assert (tmp_path / "BepInEx" / "core" / "BepInEx.dll").read_bytes() == b""
    assert (tmp_path / "BepInEx" / "plugins" / buildplugin.DEFAULT_FONT_NAME).is_file()
    assert buildplugin.get_font_settings(info) == {
        "File": buildplugin.DEFAULT_FONT_NAME,
        "OsName": buildplugin.DEFAULT_FONT_FAMILY,
    }


def test_install_bundled_bepinex_when_not_present(tmp_path):
    managed = tmp_path / "Game_Data" / "Managed"; managed.mkdir(parents=True)
    (managed / "Assembly-CSharp.dll").write_bytes(b"")
    info = buildplugin.detect(tmp_path)

    buildplugin.install(info)

    assert info.bepinex
    assert (tmp_path / "winhttp.dll").is_file()
    assert (tmp_path / "BepInEx" / "core" / "BepInEx.dll").is_file()
    assert (tmp_path / "BepInEx" / "plugins" / buildplugin.DEFAULT_FONT_NAME).is_file()


def test_install_bundled_bepinex_refuses_partial_loader(tmp_path):
    root = tmp_path / "game"; root.mkdir()
    loader = root / "winhttp.dll"; loader.write_bytes(b"existing")
    info = buildplugin.GameInfo(root, data_dir="Game_Data", backend="mono")

    try:
        buildplugin.install_bepinex(info)
    except ValueError as error:
        assert "already exists without its core files" in str(error)
    else:
        raise AssertionError("an existing loader must not be overwritten")
    assert loader.read_bytes() == b"existing"


def test_install_bundled_setup_preserves_custom_font(tmp_path):
    managed = tmp_path / "Game_Data" / "Managed"; managed.mkdir(parents=True)
    (managed / "Assembly-CSharp.dll").write_bytes(b"")
    info = buildplugin.detect(tmp_path)
    buildplugin.install(info)

    custom_font = tmp_path / "Custom Font.otf"; custom_font.write_bytes(b"custom")
    buildplugin.set_font(info, custom_font, "Custom Family")
    buildplugin.install(info)

    assert buildplugin.get_font_settings(info) == {
        "File": "Custom Font.otf",
        "OsName": "Custom Family",
    }
    assert (tmp_path / "BepInEx" / "plugins" / "Custom Font.otf").read_bytes() == b"custom"
    assert (tmp_path / "BepInEx" / "plugins" / buildplugin.DEFAULT_FONT_NAME).is_file()


def test_bepinex_archive_rejects_paths_outside_game_folder(tmp_path, monkeypatch):
    import zipfile

    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../escaped.txt", "not allowed")
    game = tmp_path / "game"; game.mkdir()
    info = buildplugin.GameInfo(game, data_dir="Game_Data", backend="mono")
    monkeypatch.setattr(buildplugin, "BEPINEX_ARCHIVE", archive_path)

    try:
        buildplugin.install_bepinex(info)
    except ValueError as error:
        assert "unsafe path" in str(error)
    else:
        raise AssertionError("archive paths must stay inside the game folder")
    assert not (tmp_path / "escaped.txt").exists()


def test_buildplugin_path_with_spaces(tmp_path):
    managed = tmp_path / "The Cursed Hotel_Data" / "Managed"; managed.mkdir(parents=True)
    (managed / "Assembly-CSharp.dll").write_bytes(b"")
    bat = buildplugin.make_bat(buildplugin.detect(tmp_path))
    assert '/r:"The Cursed Hotel_Data\\Managed\\UnityEngine.dll"' not in bat   # missing modules are skipped
    (managed / "UnityEngine.dll").write_bytes(b"")
    bat = buildplugin.make_bat(buildplugin.detect(tmp_path))
    assert '/r:"The Cursed Hotel_Data\\Managed\\UnityEngine.dll"' in bat
    assert '"PersianFont.cs"' in bat and '/out:"BepInEx\\plugins\\PersianFont.dll"' in bat


def test_set_font(tmp_path):
    game = tmp_path / "g"; (game / "G_Data").mkdir(parents=True)
    font = tmp_path / "My Font.ttf"; font.write_bytes(b"x")
    info = buildplugin.detect(game)
    f, cfg = buildplugin.set_font(info, font, "My Font")
    assert f.read_bytes() == b"x" and f.parent.name == "plugins"
    text = cfg.read_text(encoding="utf-8")
    assert "File = My Font.ttf" in text and "OsName = My Font" in text and text.startswith("[Font]")


def test_alignment_config_round_trip_and_preserves_font(tmp_path):
    game = tmp_path / "g"; (game / "G_Data").mkdir(parents=True)
    info = buildplugin.detect(game)
    assert buildplugin.get_alignment_settings(info)["AutoRightAlignMinLength"] == 30

    cfg = buildplugin.set_alignment(
        info, "PauseMenu\\Back\\Label", "PauseMenu/Title/Label",
        "PauseMenu/Cancel/Label", 42, True)
    settings = buildplugin.get_alignment_settings(info)
    assert settings == {
        "KeepAlignment": "PauseMenu/Back/Label",
        "ForceRight": "PauseMenu/Title/Label",
        "ForceLeft": "PauseMenu/Cancel/Label",
        "AutoRightAlignMinLength": 42,
        "LogTexts": True,
    }

    font = tmp_path / "My Font.ttf"; font.write_bytes(b"x")
    _, same_cfg = buildplugin.set_font(info, font, "My Font")
    assert same_cfg == cfg
    text = cfg.read_text(encoding="utf-8")
    assert "[Font]" in text and "[Alignment]" in text
    assert "File = My Font.ttf" in text and "AutoRightAlignMinLength = 42" in text


def test_alignment_config_rejects_conflicting_overrides(tmp_path):
    game = tmp_path / "g"; (game / "G_Data").mkdir(parents=True)
    info = buildplugin.detect(game)
    try:
        buildplugin.set_alignment(info, force_right="Menu/Label", force_left="menu/label")
    except ValueError as e:
        assert "both ForceRight and ForceLeft" in str(e)
    else:
        raise AssertionError("overlapping alignment overrides must be rejected")
