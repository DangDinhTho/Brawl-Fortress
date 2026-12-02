using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Tools/UI/Setup Event Pack Popup: makes Resources/Popups/PopupEventPack.prefab from PopupMapInfo's prefab (dim
/// background, Panel, CloseBtn; the content is built at runtime by PopupEventPack) and sets the import settings of
/// the event artwork in Resources/Events. Re-runnable.
/// </summary>
public static class EventPackPopupSetup
{
    const string Source = "Assets/Resources/Popups/PopupMapInfo.prefab";
    const string Target = "Assets/Resources/Popups/PopupEventPack.prefab";
    const string Kit = "Assets/GUI PRO Kit - Casual Game/ResourcesData/Sprite/Component/";

    [MenuItem("Tools/UI/Setup Event Pack Popup")]
    public static void Setup()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        ImportArt();

        if (AssetDatabase.LoadAssetAtPath<GameObject>(Target) == null && !AssetDatabase.CopyAsset(Source, Target))
        {
            Debug.LogError("[EventPack] could not copy " + Source);
            return;
        }
        var root = PrefabUtility.LoadPrefabContents(Target);
        try
        {
            var old = root.GetComponent<PopupMapInfo>();
            var font = old != null ? old.font : null;
            if (old != null) Object.DestroyImmediate(old);
            var popup = root.GetComponent<PopupEventPack>() ?? root.AddComponent<PopupEventPack>();
            popup.panel = root.transform.Find("Panel") as RectTransform;
            popup.closeBtn = root.transform.Find("Panel/CloseBtn")?.GetComponent<Button>();
            if (font != null) popup.font = font;
            popup.buyButtonSprite = BuyButtonSprite();
            popup.ribbonSprite = AssetDatabase.LoadAssetAtPath<Sprite>(Kit + "Label/Label_TitleRibbon_Yellow.png");
            if (popup.panel != null) popup.panel.sizeDelta = popup.panelSize;
            if (popup.closeBtn != null)
            {
                var cr = popup.closeBtn.transform as RectTransform;
                cr.anchoredPosition = new Vector2(-6f, -6f);
                cr.sizeDelta = new Vector2(76f, 76f);
            }
            PrefabUtility.SaveAsPrefabAsset(root, Target);
            Debug.Log($"[EventPack] {Target}: font={popup.font} buy={popup.buyButtonSprite} ribbon={popup.ribbonSprite}");
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
    }

    const string BuyButton = "Assets/UI/EventPack/Btn_Buy_Green.png";

    /// <summary>A copy of the kit's green button sliced on 4 sides (L27 B35 R28 T28, like ScoreBar_*): the kit sprite is
    /// sliced left / right only, so a button lower than its 145 px art squashed the round corners.</summary>
    static Sprite BuyButtonSprite()
    {
        if (!System.IO.File.Exists(BuyButton))
        {
            System.IO.Directory.CreateDirectory("Assets/UI/EventPack");
            System.IO.File.Copy(Kit + "Button/Btn_MainButton_Green.Png", BuyButton);
            AssetDatabase.ImportAsset(BuyButton);
        }
        var ti = (TextureImporter)AssetImporter.GetAtPath(BuyButton);
        var border = new Vector4(27, 35, 28, 28);
        if (ti.textureType != TextureImporterType.Sprite || ti.spriteBorder != border || ti.mipmapEnabled)
        {
            ti.textureType = TextureImporterType.Sprite;
            ti.spriteImportMode = SpriteImportMode.Single;
            ti.mipmapEnabled = false;
            ti.alphaIsTransparency = true;
            ti.spriteBorder = border;
            ti.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Sprite>(BuyButton);
    }

    static void ImportArt()
    {
        foreach (var guid in AssetDatabase.FindAssets("t:Texture2D", new[] { "Assets/Resources/Events" }))
        {
            var path = AssetDatabase.GUIDToAssetPath(guid);
            var ti = AssetImporter.GetAtPath(path) as TextureImporter;
            if (ti == null) continue;
            bool changed = ti.textureType != TextureImporterType.Sprite || ti.maxTextureSize != 2048 || ti.mipmapEnabled
                           || ti.alphaSource != TextureImporterAlphaSource.None;
            ti.textureType = TextureImporterType.Sprite;
            ti.spriteImportMode = SpriteImportMode.Single;
            ti.mipmapEnabled = false;
            ti.alphaSource = TextureImporterAlphaSource.None; // the pictures are opaque
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.Compressed;
            foreach (var platform in new[] { "Android", "iPhone" })
            {
                var s = ti.GetPlatformTextureSettings(platform);
                if (!s.overridden || s.format != TextureImporterFormat.ASTC_6x6 || s.maxTextureSize != 2048) changed = true;
                s.overridden = true; s.maxTextureSize = 2048; s.format = TextureImporterFormat.ASTC_6x6;
                ti.SetPlatformTextureSettings(s);
            }
            if (changed) ti.SaveAndReimport();
        }
    }
}
