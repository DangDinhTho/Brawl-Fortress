using System.IO;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

/// <summary>Tools/UI/Restyle Score Board (Dec 2026, re-runnable): PopupScoreBoard in the GUI PRO Kit look.
/// Every text becomes TextMeshPro Lilita One with ONE shared material (dark outline + drop shadow, like the match HUD's
/// BrawlHudKit.HudMaterial) saved as an asset; board = Frame_ListFrame13_n_Blue (like the other popups), each team's
/// list = dark navy Frame_BasicFrame_Square08, team headers = ScoreBar_Red / Blue, player rows =
/// ScoreBar_White (a 4-side sliced copy of Btn_MainButton_White) tinted in the team colour at run time
/// (UIPlayerScoreItem.RowColors) with the class emblem and its drop shadow, all texts white.</summary>
public static class ScoreBoardRestyle
{
    const string PrefabPath = "Assets/Resources/Popups/PopupScoreBoard.prefab";
    const string Kit = "Assets/GUI PRO Kit - Casual Game/ResourcesData/Sprite/Component/";
    const string FontPath = "Assets/GUI PRO Kit - Casual Game/ResourcesData/Fonts/LilitaOne-Regular Outline_Extended ASCII_72 SDF.asset";
    const string MatPath = "Assets/UI/ScoreBoard/LilitaOne Score Outline.mat";

    public const float Outline = 0.22f;
    public const float RowHeight = 56f;
    const float IconSize = 50f, IconX = 33f, ContentY = 2f;

    // Btn_MainButton_* (55 x 145) are sliced only left / right in the kit (border top / bottom 0), so a 56-64 px bar
    // squashed their 26 px round corners into flat ellipses. The scoreboard uses its own copies (Assets/UI/ScoreBoard/
    // ScoreBar_*.png) sliced on all 4 sides: top 28 (corner), bottom 35 (corner + dark lip + outline + drop shadow),
    // left 27, right 28; drawn at Pixels Per Unit Multiplier RowPpu / HeaderPpu so the corners shrink evenly
    // (radius ~14 px on a row, ~16 px on a header) instead of being squashed. The kit sprites are left untouched
    // (the game's buttons use them).
    static readonly Vector4 BarBorder = new Vector4(27, 35, 28, 28);   // left, bottom, right, top
    const float RowPpu = 1.85f, HeaderPpu = 1.6f;
    // corner radii measured on the sprites (px of the sprite): ScoreBar 17, Frame_BasicFrame_Square08 18
    const float RowSpriteRadius = 17f, ListSpriteRadius = 18f;
    const int ListPad = 6;          // rows to the dark list, all sides
    const string BarDir = "Assets/UI/ScoreBoard/";
    static readonly Color TitleColor = new Color(0.80f, 0.89f, 1f);

    static TMP_FontAsset font;
    static Material mat;

    [MenuItem("Tools/UI/Restyle Score Board")]
    public static void Run()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(FontPath);
        if (font == null) { Debug.LogError("[ScoreBoardRestyle] font missing: " + FontPath); return; }
        mat = MakeMaterial();

        var root = PrefabUtility.LoadPrefabContents(PrefabPath);
        try
        {
            Restyle(root);
            PrefabUtility.SaveAsPrefabAsset(root, PrefabPath);
            Debug.Log("[ScoreBoardRestyle] done");
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
    }

    static Material MakeMaterial()
    {
        var m = new Material(font.material) { name = "LilitaOne Score Outline" };
        m.SetFloat(ShaderUtilities.ID_OutlineWidth, Outline);
        m.SetColor(ShaderUtilities.ID_OutlineColor, BrawlHudKit.OutlineColor);
        m.SetFloat(ShaderUtilities.ID_FaceDilate, 0.05f);
        m.EnableKeyword(ShaderUtilities.Keyword_Underlay);
        m.SetColor(ShaderUtilities.ID_UnderlayColor, new Color(0f, 0f, 0f, 0.65f));
        m.SetFloat(ShaderUtilities.ID_UnderlayOffsetX, 0.1f);
        m.SetFloat(ShaderUtilities.ID_UnderlayOffsetY, -0.75f);
        m.SetFloat(ShaderUtilities.ID_UnderlaySoftness, 0.2f);
        m.SetFloat(ShaderUtilities.ID_UnderlayDilate, Outline);

        var existing = AssetDatabase.LoadAssetAtPath<Material>(MatPath);
        if (existing != null)
        {
            existing.shader = m.shader;
            existing.CopyPropertiesFromMaterial(m);
            existing.shaderKeywords = m.shaderKeywords;
            EditorUtility.SetDirty(existing);
            Object.DestroyImmediate(m);
            AssetDatabase.SaveAssets();
            return existing;
        }
        Directory.CreateDirectory(Path.GetDirectoryName(MatPath));
        AssetDatabase.CreateAsset(m, MatPath);
        return m;
    }

    static Sprite KitSprite(string rel)
    {
        var s = AssetDatabase.LoadAssetAtPath<Sprite>(Kit + rel);
        if (s == null) Debug.LogError("[ScoreBoardRestyle] sprite missing: " + rel);
        return s;
    }

    static void SetImage(Transform t, string sprite, Color color, float ppu = 1f)
    {
        var im = t.GetComponent<Image>();
        im.sprite = KitSprite(sprite);
        im.type = Image.Type.Sliced;
        im.pixelsPerUnitMultiplier = ppu;
        im.color = color;
        im.enabled = true;   // the scroll views' backgrounds were switched off
    }

    /// <summary>Copy of a kit main button sprite (White / Red / Blue) with 4-side 9-slice borders.</summary>
    static Sprite BarSprite(string name)
    {
        string colour = name.Substring(name.IndexOf('_') + 1);
        string src = Kit + "Button/Btn_MainButton_" + colour + ".Png";
        string dst = BarDir + name + ".png";
        if (!File.Exists(dst))
        {
            Directory.CreateDirectory(BarDir);
            File.Copy(src, dst);
            AssetDatabase.ImportAsset(dst, ImportAssetOptions.ForceSynchronousImport);
        }
        var imp = (TextureImporter)AssetImporter.GetAtPath(dst);
        if (imp.textureType != TextureImporterType.Sprite || imp.spriteBorder != BarBorder || imp.mipmapEnabled)
        {
            imp.textureType = TextureImporterType.Sprite;
            imp.spriteImportMode = SpriteImportMode.Single;
            imp.spriteBorder = BarBorder;
            imp.spritePixelsPerUnit = 100;
            imp.mipmapEnabled = false;
            imp.alphaIsTransparency = true;
            imp.wrapMode = TextureWrapMode.Clamp;
            imp.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Sprite>(dst);
    }

    static void SetBar(Transform t, string sprite, Color color, float ppu)
    {
        var im = t.GetComponent<Image>();
        im.sprite = BarSprite(sprite);
        im.type = Image.Type.Sliced;
        im.pixelsPerUnitMultiplier = ppu;
        im.color = color;
        im.enabled = true;
    }

    static TextAlignmentOptions Align(TextAnchor a)
    {
        switch (a)
        {
            case TextAnchor.UpperLeft: return TextAlignmentOptions.TopLeft;
            case TextAnchor.UpperCenter: return TextAlignmentOptions.Top;
            case TextAnchor.UpperRight: return TextAlignmentOptions.TopRight;
            case TextAnchor.MiddleLeft: return TextAlignmentOptions.Left;
            case TextAnchor.MiddleRight: return TextAlignmentOptions.Right;
            case TextAnchor.LowerLeft: return TextAlignmentOptions.BottomLeft;
            case TextAnchor.LowerCenter: return TextAlignmentOptions.Bottom;
            case TextAnchor.LowerRight: return TextAlignmentOptions.BottomRight;
            default: return TextAlignmentOptions.Center;
        }
    }

    /// <summary>Legacy Text -> TextMeshProUGUI (keeps text + alignment; LocalizedText handles both), or restyles a TMP.</summary>
    static TMP_Text Tmp(Transform t, float size, Color color, bool ellipsis = false)
    {
        var tmp = t.GetComponent<TextMeshProUGUI>();
        if (tmp == null)
        {
            var old = t.GetComponent<Text>();
            string s = old != null ? old.text : "";
            var align = old != null ? Align(old.alignment) : TextAlignmentOptions.Center;
            if (old != null) Object.DestroyImmediate(old);
            tmp = t.gameObject.AddComponent<TextMeshProUGUI>();
            tmp.text = s;
            tmp.alignment = align;
        }
        tmp.font = font;
        tmp.fontSharedMaterial = mat;
        tmp.fontSize = size;
        tmp.fontStyle = FontStyles.Normal;
        tmp.color = color;
        tmp.enableAutoSizing = false;
        tmp.enableWordWrapping = false;
        tmp.overflowMode = ellipsis ? TextOverflowModes.Ellipsis : TextOverflowModes.Overflow;
        tmp.raycastTarget = false;
        return tmp;
    }

    static Transform Find(Transform root, string path)
    {
        var t = root.Find(path);
        if (t == null) throw new System.Exception("[ScoreBoardRestyle] not found: " + path);
        return t;
    }

    static void Restyle(GameObject go)
    {
        var root = go.transform;
        var board = Find(root, "Board");
        // The rows and the dark list behind them keep ONE even gap all round, corners included (Tho, 2 Dec 2026):
        // list corner radius = row corner radius + ListPad, by Pixels Per Unit Multiplier (drawn radius = sprite
        // radius / multiplier). The board around the lists stays as it was (Tho: that one was fine).
        float rowR = RowSpriteRadius / RowPpu;                 // ~9.2 px
        float listR = rowR + ListPad;                          // row corner and list corner share their centre
        float listPpu = ListSpriteRadius / listR;
        SetImage(board, "Frame/Frame_ListFrame13_n_Blue.png", Color.white);
        var brt = (RectTransform)board;

        foreach (var view in new[] { "ScrollViewRed", "ScrollViewBlue" })
        {
            var v = Find(board, view);
            SetImage(v, "Frame/Frame_BasicFrame_Square08.png", Color.white, listPpu);
            // keep its top and its original x; end 20 px above the board's bottom (it ran ~10 px past it)
            var vr = (RectTransform)v;
            float top = vr.anchoredPosition.y + vr.sizeDelta.y * 0.5f;   // anchored to the board's top, pivot centre
            float h = brt.rect.height + top - 20f;
            float x = view == "ScrollViewRed" ? 259f : -256.95f;
            vr.sizeDelta = new Vector2(vr.sizeDelta.x, h);
            vr.anchoredPosition = new Vector2(x, top - h * 0.5f);
            var content = Find(v, "Viewport/Content");
            var vlg = content.GetComponent<VerticalLayoutGroup>();
            if (vlg != null)
            {
                vlg.spacing = 6;
                vlg.padding = new RectOffset(ListPad, ListPad, ListPad, ListPad);
                // rows were as wide as the list (461 px) and the group did not size them, so the left / right
                // padding was ignored: rows touched the list's sides. Now the group sets their width.
                vlg.childControlWidth = true;
                vlg.childForceExpandWidth = true;
                vlg.childControlHeight = false;
                vlg.childForceExpandHeight = false;
            }
            var titles = Find(v, "Titles");
            var tr = (RectTransform)titles;   // anchored to the list's middle: keep it 16.2 px above the list's top
            tr.anchoredPosition = new Vector2(tr.anchoredPosition.x, h * 0.5f + 16.2f);
            foreach (Transform tt in titles) Tmp(tt, 19, TitleColor);
        }

        // header bars
        var red = Find(board, "RedTeamHeader");
        var blu = Find(board, "BluTeamHeader");
        SetBar(red, "ScoreBar_Red", Color.white, HeaderPpu);
        SetBar(blu, "ScoreBar_Blue", Color.white, HeaderPpu);
        var scores = new TMP_Text[2];
        var counts = new TMP_Text[2];
        scores[0] = Tmp(Find(red, "Score"), 54, Color.white);
        scores[1] = Tmp(Find(blu, "Score"), 54, Color.white);
        counts[0] = Tmp(Find(red, "PlayerCount"), 21, Color.white);
        counts[1] = Tmp(Find(blu, "PlayerCount"), 21, Color.white);

        // player row template
        var row = Find(board, "ScrollViewRed/Viewport/Content/PlayerScoreItem");
        SetBar(row, "ScoreBar_White", UIPlayerScoreItem.RowColors[0], RowPpu);
        var rrt = (RectTransform)row;
        float listW = ((RectTransform)Find(board, "ScrollViewRed")).sizeDelta.x;
        rrt.sizeDelta = new Vector2(listW - 2 * ListPad, RowHeight);   // what the layout group gives it
        var le = row.GetComponent<LayoutElement>();
        if (le == null) le = row.gameObject.AddComponent<LayoutElement>();
        le.minHeight = le.preferredHeight = RowHeight;

        // class emblem: big, fully inside the row (it sat on the row's left edge), with a drop shadow of its own
        // shape (a dark round socket / backing under it looked smudged, Tho: "icon character để chưa đẹp")
        var icon = (RectTransform)Find(row, "ClassIcon");
        icon.anchorMin = icon.anchorMax = new Vector2(0f, 0.5f);
        icon.pivot = new Vector2(0.5f, 0.5f);
        icon.anchoredPosition = new Vector2(IconX, ContentY + 1f);
        icon.sizeDelta = new Vector2(IconSize, IconSize);
        var old = row.Find("IconBack");
        if (old != null) Object.DestroyImmediate(old.gameObject);
        var shadow = row.Find("IconShadow") as RectTransform;
        if (shadow == null)
        {
            shadow = new GameObject("IconShadow", typeof(RectTransform), typeof(CanvasRenderer), typeof(Image)).GetComponent<RectTransform>();
            shadow.SetParent(row, false);
        }
        shadow.anchorMin = shadow.anchorMax = icon.anchorMin; shadow.pivot = icon.pivot;
        shadow.anchoredPosition = icon.anchoredPosition + new Vector2(0f, -3f);
        shadow.sizeDelta = icon.sizeDelta;
        icon.SetAsFirstSibling();
        shadow.SetAsFirstSibling();   // shadow first, emblem drawn over it (safe on a re-run)
        var sim = shadow.GetComponent<Image>();
        sim.sprite = icon.GetComponent<Image>().sprite;
        sim.type = Image.Type.Simple; sim.preserveAspect = true; sim.raycastTarget = false;
        sim.color = new Color(0.02f, 0.03f, 0.10f, 0.45f);
        icon.GetComponent<Image>().raycastTarget = false;

        var name = Tmp(Find(row, "PlayerName"), 25, Color.white, true);
        var kill = Tmp(Find(row, "Kill"), 25, Color.white);
        var death = Tmp(Find(row, "Death"), 25, Color.white);
        var dmg = Tmp(Find(row, "Damage"), 25, Color.white);
        // name starts 8 px right of the emblem; every text on the row body's visual middle (the lip + shadow at the
        // bottom of the bar make it sit ~2 px above the rect's centre)
        var nrt = name.rectTransform;
        float nameLeft = IconX + IconSize * 0.5f + 8f - rrt.sizeDelta.x * 0.5f;   // in the row's centre space
        float nameRight = ((RectTransform)kill.transform).anchoredPosition.x - ((RectTransform)kill.transform).sizeDelta.x * 0.5f - 4f;
        nrt.sizeDelta = new Vector2(nameRight - nameLeft, nrt.sizeDelta.y);
        nrt.anchoredPosition = new Vector2((nameLeft + nameRight) * 0.5f, ContentY);
        foreach (var t in new[] { kill, death, dmg })
        {
            var r = t.rectTransform;
            r.anchoredPosition = new Vector2(r.anchoredPosition.x, ContentY);
        }

        var item = row.GetComponent<UIPlayerScoreItem>();
        var so = new SerializedObject(item);
        so.FindProperty("background").objectReferenceValue = row.GetComponent<Image>();
        so.FindProperty("classIconShadow").objectReferenceValue = sim;
        so.FindProperty("txtPlayerName").objectReferenceValue = name;
        so.FindProperty("txtKill").objectReferenceValue = kill;
        so.FindProperty("txtDeath").objectReferenceValue = death;
        so.FindProperty("txtDamage").objectReferenceValue = dmg;
        so.ApplyModifiedPropertiesWithoutUndo();

        var popup = go.GetComponent<PopupScoreBoard>();
        var ps = new SerializedObject(popup);
        var sp = ps.FindProperty("txtTeamScores"); sp.arraySize = 2;
        var cp = ps.FindProperty("txtPlayerCounts"); cp.arraySize = 2;
        ps.FindProperty("closeBtn").objectReferenceValue = Find(root, "Close").gameObject;
        for (int i = 0; i < 2; i++)
        {
            sp.GetArrayElementAtIndex(i).objectReferenceValue = scores[i];
            cp.GetArrayElementAtIndex(i).objectReferenceValue = counts[i];
        }
        ps.ApplyModifiedPropertiesWithoutUndo();

        // Home button label: same font + material
        var home = root.Find("GoHomeBtn");
        if (home != null)
            foreach (var t in home.GetComponentsInChildren<TextMeshProUGUI>(true))
            {
                t.font = font; t.fontSharedMaterial = mat;
            }

        // anything left on the legacy Text component
        foreach (var t in go.GetComponentsInChildren<Text>(true))
            Debug.LogWarning("[ScoreBoardRestyle] legacy Text left: " + t.name);
    }
}
