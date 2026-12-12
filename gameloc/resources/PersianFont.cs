using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using System.IO;
using BepInEx;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using Object = UnityEngine.Object;

[BepInPlugin("ir.test.persianfont", "PersianFont", "0.7.0")]
public class PersianFont : BaseUnityPlugin
{
    static TMP_FontAsset persian;
    static BepInEx.Logging.ManualLogSource log;
    static string fontFile, osName;

    static string FontPath()
    {
        return Path.Combine(Paths.PluginPath, fontFile);   // an absolute path also works
    }

    void Awake()
    {
        log = Logger;
        // BepInEx\config\ir.test.persianfont.cfg  (GameLoc Studio writes it for you)
        fontFile = Config.Bind("Font", "File", "Vazirmatn-Regular.ttf",
            "Font file (.ttf/.otf) inside BepInEx\\plugins").Value;
        osName = Config.Bind("Font", "OsName", "Vazirmatn",
            "Family name of the same font if installed in Windows (used for Adventure Creator menus)").Value;
        SceneManager.sceneLoaded += OnScene;
        Canvas.willRenderCanvases += FixDirection;
    }

    static void OnScene(Scene scene, LoadSceneMode mode)
    {
        if (persian == null)
        {
            string path = FontPath();
            if (!File.Exists(path)) { log.LogError("Font file not found: " + path); return; }
            persian = TMP_FontAsset.CreateFontAsset(new Font(path));
            if (persian == null) { log.LogError("CreateFontAsset failed"); return; }
            persian.name = "PersianRuntime";
            persian.hideFlags = HideFlags.HideAndDontSave;
            log.LogInfo("Font OK, test glyphs: " + persian.TryAddCharacters("پچژگ"));
        }

        foreach (TMP_FontAsset f in Resources.FindObjectsOfTypeAll<TMP_FontAsset>())
        {
            if (f == persian) continue;
            if (f.fallbackFontAssetTable == null)
                f.fallbackFontAssetTable = new List<TMP_FontAsset>();
            if (!f.fallbackFontAssetTable.Contains(persian))
                f.fallbackFontAssetTable.Add(persian);
        }
    }

    static bool IsPersian(string s)
    {
        if (string.IsNullOrEmpty(s)) return false;
        foreach (char c in s)
            if ((c >= '\u0600' && c <= '\u06FF') || (c >= '\uFB50' && c <= '\uFEFC'))
                return true;
        return false;
    }

    static readonly HashSet<int> seen = new HashSet<int>();

    static Font osFont;

    // Adventure Creator draws some menus itself: replace the font of every element
    static void FixAcFonts()
    {
        Type menus = null;
        foreach (Assembly a in AppDomain.CurrentDomain.GetAssemblies())
            if ((menus = a.GetType("AC.PlayerMenus")) != null) break;
        if (menus == null) return;

        MethodInfo get = menus.GetMethod("GetMenus", Type.EmptyTypes)
            ?? menus.GetMethod("GetMenus", new[] { typeof(bool) });
        if (get == null) { if (seen.Add(0)) log.LogWarning("GetMenus not found"); return; }

        object[] args = get.GetParameters().Length == 0 ? null : new object[] { true };
        IEnumerable list;
        try { list = get.Invoke(null, args) as IEnumerable; }
        catch (TargetInvocationException) { return; }  // AC not ready yet
        if (list == null) return;

        if (osFont == null)
        {
            string pick = null;
            if (!string.IsNullOrEmpty(osName))
                foreach (string n in Font.GetOSInstalledFontNames())
                    if (n.IndexOf(osName, StringComparison.OrdinalIgnoreCase) >= 0)
                    {
                        if (pick == null || n.Length < pick.Length) pick = n;
                    }
            if (pick != null)
            {
                log.LogInfo("Using installed font: " + pick);
                osFont = Font.CreateDynamicFontFromOSFont(pick, 36);
            }
            else
            {
                log.LogWarning("'" + osName + "' is not installed in Windows; trying the font file for "
                    + "Adventure Creator menus. If those stay unstyled, install the font for all users.");
                osFont = new Font(FontPath());
            }
        }

        foreach (object menu in list)
        {
            IEnumerable elements = Field(menu, "elements") as IEnumerable;
            if (elements == null) continue;
            foreach (object e in elements)
            {
                FieldInfo font = e.GetType().GetField("font");
                if (font == null || font.FieldType != typeof(Font)) continue;
                if ((Font)font.GetValue(e) == osFont) continue;
                font.SetValue(e, osFont);
                log.LogInfo("AC font set: " + Field(menu, "title") + " / " + Field(e, "title")
                    + " / source=" + Field(menu, "menuSource"));
            }
        }
    }

    static object Field(object o, string name)
    {
        FieldInfo f = o.GetType().GetField(name);
        return f == null ? null : f.GetValue(o);
    }

    static void FixDirection()
    {
        if (Time.frameCount % 30 == 0) FixAcFonts();

        // diagnostic: report Persian text that is not TextMeshPro
        foreach (UnityEngine.UI.Text u in Object.FindObjectsOfType<UnityEngine.UI.Text>())
            if (IsPersian(u.text) && seen.Add(u.GetInstanceID()))
                log.LogInfo("Legacy Text: " + u.name);

        foreach (TMP_Text t in Object.FindObjectsOfType<TMP_Text>())
        {
            bool rtl = IsPersian(t.text);
            if (t.isRightToLeftText != rtl) t.isRightToLeftText = rtl;
            if (rtl && t.horizontalAlignment == HorizontalAlignmentOptions.Left)
                t.horizontalAlignment = HorizontalAlignmentOptions.Right;
        }
    }
}
