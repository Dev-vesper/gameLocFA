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

[BepInPlugin("ir.test.persianfont", "PersianFont", "0.9.0")]
public class PersianFont : BaseUnityPlugin
{
    static TMP_FontAsset persian;
    static BepInEx.Logging.ManualLogSource log;
    static string fontFile, osName;
    static Font osFont;
    static bool osFontResolved;
    static HashSet<string> keepAlignment, forceRight, forceLeft;
    static int autoRightAlignMinLength;
    static bool logTexts;
    static readonly Dictionary<int, AlignmentState> alignmentStates =
        new Dictionary<int, AlignmentState>();

    class AlignmentState
    {
        public HorizontalAlignmentOptions original;
        public HorizontalAlignmentOptions applied;
    }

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
            "Installed font family used for Unity UI, TextMeshPro, and Adventure Creator menus").Value;
        keepAlignment = ParsePaths(Config.Bind("Alignment", "KeepAlignment", "",
            "Semicolon-separated object paths whose alignment must not be changed").Value);
        forceRight = ParsePaths(Config.Bind("Alignment", "ForceRight", "",
            "Semicolon-separated object paths to align right").Value);
        forceLeft = ParsePaths(Config.Bind("Alignment", "ForceLeft", "",
            "Semicolon-separated object paths to align left").Value);
        autoRightAlignMinLength = Math.Max(0, Config.Bind("Alignment", "AutoRightAlignMinLength", 30,
            "Automatically align Persian text right above this character count").Value);
        logTexts = Config.Bind("Alignment", "LogTexts", false,
            "Log full object paths for Persian text objects").Value;
        SceneManager.sceneLoaded += OnScene;
        Canvas.willRenderCanvases += FixDirection;
        Scene activeScene = SceneManager.GetActiveScene();
        if (activeScene.IsValid())
            OnScene(activeScene, LoadSceneMode.Single);
    }

    static HashSet<string> ParsePaths(string value)
    {
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        if (string.IsNullOrEmpty(value)) return paths;
        foreach (string path in value.Split(';'))
            if (!string.IsNullOrWhiteSpace(path))
                paths.Add(path.Trim().Replace('\\', '/'));
        return paths;
    }

    static string TransformPath(Transform transform)
    {
        var parts = new List<string>();
        while (transform != null)
        {
            parts.Add(transform.name);
            transform = transform.parent;
        }
        parts.Reverse();
        return string.Join("/", parts.ToArray());
    }

    static void OnScene(Scene scene, LoadSceneMode mode)
    {
        if (persian == null)
        {
            Font sourceFont = ResolveFont();
            if (sourceFont == null) return;
            persian = TMP_FontAsset.CreateFontAsset(sourceFont);
            if (persian == null) { log.LogError("CreateFontAsset failed"); return; }
            persian.name = "PersianRuntime";
            persian.hideFlags = HideFlags.HideAndDontSave;
            persian.atlasPopulationMode = AtlasPopulationMode.Dynamic;
            log.LogInfo("TMP font asset created: " + persian.name
                + "; dynamic atlas enabled; test glyphs available="
                + persian.TryAddCharacters("پچژگ"));
        }

        int assetsSeen = 0;
        int fallbacksAdded = 0;
        foreach (TMP_FontAsset f in Resources.FindObjectsOfTypeAll<TMP_FontAsset>())
        {
            if (f == persian) continue;
            assetsSeen++;
            if (f.fallbackFontAssetTable == null)
                f.fallbackFontAssetTable = new List<TMP_FontAsset>();
            if (!f.fallbackFontAssetTable.Contains(persian))
            {
                f.fallbackFontAssetTable.Add(persian);
                fallbacksAdded++;
            }
        }
        log.LogInfo("TMP fallback registration for scene " + scene.name + ": added "
            + fallbacksAdded + " fallback(s) across " + assetsSeen + " font asset(s).");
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

    static Font ResolveFont()
    {
        if (osFontResolved) return osFont;
        osFontResolved = true;

        string installedName = null;
        if (!string.IsNullOrEmpty(osName))
            foreach (string name in Font.GetOSInstalledFontNames())
                if (name.IndexOf(osName, StringComparison.OrdinalIgnoreCase) >= 0
                    && (installedName == null || name.Length < installedName.Length))
                    installedName = name;

        if (installedName != null)
        {
            osFont = Font.CreateDynamicFontFromOSFont(installedName, 36);
            if (osFont != null)
            {
                log.LogInfo("Using installed font: " + installedName);
                return osFont;
            }
            log.LogWarning("Could not create a dynamic font from installed font: " + installedName);
        }

        string path = FontPath();
        if (File.Exists(path))
        {
            log.LogWarning("Font family '" + osName + "' is not available as an installed font; "
                + "trying the plugin font file: " + path);
            osFont = new Font(path);
            return osFont;
        }

        log.LogError("No usable Persian font found. Install '" + osName
            + "' or place the configured font file at: " + path);
        return null;
    }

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

        Font menuFont = ResolveFont();
        if (menuFont == null) return;

        foreach (object menu in list)
        {
            IEnumerable elements = Field(menu, "elements") as IEnumerable;
            if (elements == null) continue;
            foreach (object e in elements)
            {
                FieldInfo font = e.GetType().GetField("font");
                if (font == null || font.FieldType != typeof(Font)) continue;
                if ((Font)font.GetValue(e) == menuFont) continue;
                font.SetValue(e, menuFont);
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

        // Legacy UI text needs a regular Unity Font; TMP fallback assets do not apply to it.
        foreach (UnityEngine.UI.Text u in Object.FindObjectsOfType<UnityEngine.UI.Text>())
        {
            if (!IsPersian(u.text)) continue;
            Font legacyFont = ResolveFont();
            if (legacyFont != null && u.font != legacyFont) u.font = legacyFont;
            if (logTexts && seen.Add(u.GetInstanceID()))
                log.LogInfo("Persian text: " + u.text + " | component=UnityEngine.UI.Text"
                    + " | font=" + (u.font == null ? "<null>" : u.font.name)
                    + " | pluginFontApplied=" + (legacyFont != null && u.font == legacyFont)
                    + " | path: " + TransformPath(u.transform));
        }

        foreach (TMP_Text t in Object.FindObjectsOfType<TMP_Text>())
        {
            bool rtl = IsPersian(t.text);
            if (t.isRightToLeftText != rtl) t.isRightToLeftText = rtl;

            string path = null;
            bool needsPath = keepAlignment.Count > 0 || forceRight.Count > 0 || forceLeft.Count > 0
                || (rtl && (t.text.Length > autoRightAlignMinLength
                    || t.text.IndexOf('\n') >= 0 || t.text.IndexOf('\r') >= 0))
                || alignmentStates.ContainsKey(t.GetInstanceID());
            if (needsPath) path = TransformPath(t.transform);
            if (logTexts && rtl && seen.Add(t.GetInstanceID()))
            {
                TMP_FontAsset currentFont = t.font;
                bool fallbackApplied = persian != null && currentFont != null
                    && currentFont.fallbackFontAssetTable != null
                    && currentFont.fallbackFontAssetTable.Contains(persian);
                log.LogInfo("Persian text: " + t.text
                    + " | component=" + t.GetType().FullName
                    + " | fontAsset=" + (currentFont == null ? "<null>" : currentFont.name)
                    + " | persianFallbackApplied=" + fallbackApplied
                    + " | RTL=" + t.isRightToLeftText
                    + " | path: " + (path ?? TransformPath(t.transform)));
            }

            bool shouldAlign = false;
            HorizontalAlignmentOptions target = t.horizontalAlignment;
            if (path != null && !keepAlignment.Contains(path))
            {
                if (forceRight.Contains(path))
                {
                    target = HorizontalAlignmentOptions.Right;
                    shouldAlign = true;
                }
                else if (forceLeft.Contains(path))
                {
                    target = HorizontalAlignmentOptions.Left;
                    shouldAlign = true;
                }
                else if (rtl && (t.text.Length > autoRightAlignMinLength
                    || t.text.IndexOf('\n') >= 0 || t.text.IndexOf('\r') >= 0))
                {
                    target = HorizontalAlignmentOptions.Right;
                    shouldAlign = true;
                }
            }

            int id = t.GetInstanceID();
            AlignmentState state;
            if (shouldAlign)
            {
                if (!alignmentStates.TryGetValue(id, out state))
                {
                    state = new AlignmentState { original = t.horizontalAlignment };
                    alignmentStates[id] = state;
                }
                else if (t.horizontalAlignment != state.applied)
                {
                    state.original = t.horizontalAlignment;
                }
                if (t.horizontalAlignment != target) t.horizontalAlignment = target;
                state.applied = target;
            }
            else if (alignmentStates.TryGetValue(id, out state))
            {
                if (t.horizontalAlignment == state.applied
                    && t.horizontalAlignment != state.original)
                    t.horizontalAlignment = state.original;
                alignmentStates.Remove(id);
            }
        }
    }
}
