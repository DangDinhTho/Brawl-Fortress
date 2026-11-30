using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Square item cards (30 Nov 2026, Tho: the item icons are now square tiles with their own background; lay the workshop,
/// crafting and inventory lists out as square cards). Restyles the card template of each popup prefab:
/// dark rounded backing (a thick border round the tile) + soft drop shadow, the tile filling the card inside a rounded
/// mask, the name on a dark band across the bottom of the tile (clipped by the mask), the key price top-left, the
/// status / quantity top-right; grid cells square, the selection highlight resized to the card. Also replaces the old
/// Mann Co. key picture (GUIComplete/backpack/GK.png, sprite "GK" used for every Gold Key price) with the resource
/// bar's key (GUI PRO Kit Icon_Key_Gold); the old one is kept in Tools/IconSheet/key_backup.
/// Menu: Tools/UI/Square Item Cards.
/// </summary>
public static class SquareItemCards
{
    const string Dir = "Assets/UI/ItemCard";
    const string RoundPath = Dir + "/RoundRect.png";
    static readonly Color Backing = new Color(0.06f, 0.09f, 0.18f, 1f);
    static readonly Color Band = new Color(0.02f, 0.03f, 0.08f, 0.62f);

    [MenuItem("Tools/UI/Square Item Cards")]
    public static void Menu() => Debug.Log(Apply());

    public static string Apply()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        if (EditorApplication.isPlaying) return "playing";
        var round = RoundSprite();
        string log = ReplaceKey() + "\n";
        log += Popup("Assets/Resources/Popups/PopupWorkShop.prefab", round, 156f) + "\n";
        log += Popup("Assets/Resources/Popups/PopupCrafting.prefab", round, 150f) + "\n";
        log += Popup("Assets/Resources/Popups/PopupInventory.prefab", round, 150f) + "\n";
        log += Slots("Assets/Resources/Popups/PopupLoadout.prefab", round, 108f);
        AssetDatabase.SaveAssets();
        return log;
    }

    /// <summary>A white rounded square, 64 px, corner radius 18, 9-sliced: tinted for the backing, shadow, band, mask.</summary>
    static Sprite RoundSprite()
    {
        Directory.CreateDirectory(Dir);
        if (!File.Exists(RoundPath))
        {
            const int n = 64; const float r = 18f;
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, false);
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float px = x + 0.5f, py = y + 0.5f;
                    float qx = Mathf.Max(Mathf.Abs(px - n / 2f) - (n / 2f - r), 0), qy = Mathf.Max(Mathf.Abs(py - n / 2f) - (n / 2f - r), 0);
                    float d = Mathf.Sqrt(qx * qx + qy * qy) - r;
                    tex.SetPixel(x, y, new Color(1, 1, 1, Mathf.Clamp01(0.5f - d)));
                }
            File.WriteAllBytes(RoundPath, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(RoundPath);
        }
        var imp = (TextureImporter)AssetImporter.GetAtPath(RoundPath);
        if (imp.textureType != TextureImporterType.Sprite || imp.spriteBorder != new Vector4(20, 20, 20, 20))
        {
            imp.textureType = TextureImporterType.Sprite;
            imp.spriteImportMode = SpriteImportMode.Single;
            imp.spriteBorder = new Vector4(20, 20, 20, 20);
            imp.mipmapEnabled = false;
            imp.alphaIsTransparency = true;
            imp.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Sprite>(RoundPath);
    }

    /// <summary>A white rounded ring (outer radius 24, 7 px thick), 9-sliced: the selection highlight.</summary>
    static Sprite RingSprite()
    {
        const string path = Dir + "/RoundRing.png";
        if (!File.Exists(path))
        {
            const int n = 64; const float r = 24f, th = 7f;
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, false);
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float px = x + 0.5f, py = y + 0.5f;
                    float qx = Mathf.Abs(px - n / 2f) - (n / 2f - r), qy = Mathf.Abs(py - n / 2f) - (n / 2f - r);
                    float d = Mathf.Sqrt(Mathf.Max(qx, 0) * Mathf.Max(qx, 0) + Mathf.Max(qy, 0) * Mathf.Max(qy, 0)) + Mathf.Min(Mathf.Max(qx, qy), 0) - r;
                    float a = Mathf.Clamp01(0.5f - d) * Mathf.Clamp01(0.5f + d + th);
                    tex.SetPixel(x, y, new Color(1, 1, 1, a));
                }
            File.WriteAllBytes(path, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
            AssetDatabase.ImportAsset(path);
        }
        var imp = (TextureImporter)AssetImporter.GetAtPath(path);
        if (imp.textureType != TextureImporterType.Sprite || imp.spriteBorder != new Vector4(26, 26, 26, 26))
        {
            imp.textureType = TextureImporterType.Sprite; imp.spriteImportMode = SpriteImportMode.Single;
            imp.spriteBorder = new Vector4(26, 26, 26, 26); imp.mipmapEnabled = false; imp.alphaIsTransparency = true;
            imp.SaveAndReimport();
        }
        return AssetDatabase.LoadAssetAtPath<Sprite>(path);
    }

    /// <summary>The GK picture becomes Icon_Key_Gold, fitted into the old file's size (keeps its GUID, import settings and
    /// every reference: prefab images and iconAtlas.GetSprite("GK")).</summary>
    static string ReplaceKey()
    {
        const string gk = "Assets/GUIComplete/backpack/GK.png";
        const string gold = "Assets/GUI PRO Kit - Casual Game/ResourcesData/Sprite/Demo/Demo_Icon_ItemIcons(Original)/Icon_Key_Gold.Png";
        string backup = Path.Combine(Application.dataPath, "..", "Tools", "IconSheet", "key_backup");
        Directory.CreateDirectory(backup);
        string bk = Path.Combine(backup, "GK.png");
        if (!File.Exists(bk)) File.Copy(gk, bk);
        var src = new Texture2D(2, 2); src.LoadImage(File.ReadAllBytes(gold));
        var old = new Texture2D(2, 2); old.LoadImage(File.ReadAllBytes(bk));
        int W = old.width, H = old.height;
        var dst = new Texture2D(W, H, TextureFormat.RGBA32, false);
        var clear = new Color[W * H]; dst.SetPixels(clear);
        float k = Mathf.Min(W * 0.92f / src.width, H * 0.92f / src.height);
        int w = Mathf.RoundToInt(src.width * k), h = Mathf.RoundToInt(src.height * k);
        int ox = (W - w) / 2, oy = (H - h) / 2;
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
                dst.SetPixel(ox + x, oy + y, src.GetPixelBilinear((x + 0.5f) / w, (y + 0.5f) / h));
        File.WriteAllBytes(gk, dst.EncodeToPNG());
        Object.DestroyImmediate(src); Object.DestroyImmediate(old); Object.DestroyImmediate(dst);
        AssetDatabase.ImportAsset(gk, ImportAssetOptions.ForceUpdate);
        return "key: GK.png <- Icon_Key_Gold (" + W + "x" + H + ")";
    }

    static string Popup(string path, Sprite round, float size)
    {
        var root = PrefabUtility.LoadPrefabContents(path);
        int cards = 0; string grid = "";
        try
        {
            foreach (var g in root.GetComponentsInChildren<GridLayoutGroup>(true))
            {
                bool hasCards = false;
                foreach (Transform c in g.transform)
                    if (c.GetComponent<UIWorkShopItem>() || c.GetComponent<UICraftingItem>() || c.GetComponent<UILoadoutItem>()) hasCards = true;
                if (!hasCards) continue;
                g.cellSize = new Vector2(size, size);
                g.spacing = new Vector2(16, 18);
                g.padding = new RectOffset(12, 12, 12, 16);
                grid += g.name + " ";
            }
            foreach (var w in root.GetComponentsInChildren<UIWorkShopItem>(true)) { Card(w.gameObject, w.icon, w.txtName, w.txtPrice, w.statusIcon, null, round, size); cards++; }
            foreach (var c in root.GetComponentsInChildren<UICraftingItem>(true)) { Card(c.gameObject, c.icon, c.txtName, null, null, null, round, size); cards++; }
            foreach (var l in root.GetComponentsInChildren<UILoadoutItem>(true)) { Card(l.gameObject, l.icon, l.txtName, null, null, l.txtQuantity, round, size); cards++; }
            // the selection highlight is moved onto the clicked card: a little bigger than the card
            // the selection highlight is put on top of the clicked card (UIWorkShopItem / UICraftingItem.OnClickItem):
            // a bright yellow rounded ring just outside the card (the old Frame_ListFrame_Square04_f laid a white veil
            // over the card and sat inside it)
            var ring = RingSprite();
            var ws = root.GetComponent<PopupWorkShop>(); var cr = root.GetComponent<PopupCrafting>();
            foreach (var h0 in new[] { ws ? ws.highlight : null, cr ? cr.highlight : null })
            {
                var h = h0 as RectTransform;
                if (h == null) continue;
                h.anchorMin = h.anchorMax = h.pivot = new Vector2(0.5f, 0.5f);
                h.sizeDelta = new Vector2(size + 12, size + 12);
                h.localScale = Vector3.one;
                var hi = h.GetComponent<Image>();
                if (hi) { hi.sprite = ring; hi.type = Image.Type.Sliced; hi.color = new Color(1f, 0.86f, 0.18f, 1f); hi.raycastTarget = false; }
                grid += "| highlight " + h.name + " ";
            }
            PrefabUtility.SaveAsPrefabAsset(root, path);
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
        return Path.GetFileNameWithoutExtension(path) + ": " + cards + " card(s), grids " + grid;
    }

    /// <summary>The character's loadout slots (two columns of four either side of the character): square cards of the
    /// same style; the grid keeps each column's centre (the gap for the character in the middle stays).</summary>
    static string Slots(string path, Sprite round, float size)
    {
        var root = PrefabUtility.LoadPrefabContents(path);
        int n = 0; string grid = "";
        try
        {
            var slots = root.GetComponentsInChildren<UILoadoutSlot>(true);
            if (slots.Length == 0) return Path.GetFileNameWithoutExtension(path) + ": no slots";
            var g = slots[0].transform.parent.GetComponent<GridLayoutGroup>();
            if (g != null && g.cellSize.x > size + 0.5f)
            {
                float dx = g.cellSize.x - size, dy = g.cellSize.y - size;
                g.spacing = new Vector2(g.spacing.x + dx, Mathf.Max(8f, g.spacing.y));
                g.padding = new RectOffset(g.padding.left + Mathf.RoundToInt(dx / 2), g.padding.right + Mathf.RoundToInt(dx / 2), g.padding.top, g.padding.bottom);
                g.cellSize = new Vector2(size, size);
                grid = "grid " + g.cellSize + " spacing " + g.spacing;
            }
            foreach (var s in slots)
            {
                Card(s.gameObject, s.icon, s.txtName, null, null, null, round, size);
                n++;
            }
            // the panel's flat brown-grey TF2 background -> the blue Background_06 of the other popups (Tho, 30 Nov 2026);
            // the class name and the dotted line go white
            var panel = root.GetComponentInChildren<LoadoutSlotsPanel>(true);
            var blue = AssetDatabase.LoadAssetAtPath<Sprite>("Assets/GUI PRO Kit - Casual Game/ResourcesData/Sprite/Demo/Demo_Background/Background_06.png");
            if (panel != null && blue != null)
            {
                foreach (var img in new[] { panel.GetComponent<Image>(), panel.transform.Find(panel.name + "_SafeAreaBleed")?.GetComponent<Image>() })
                {
                    if (img == null) continue;
                    img.sprite = blue; img.type = Image.Type.Sliced; img.color = Color.white;
                }
                var line = panel.transform.Find("Line");
                if (line)
                {
                    var li = line.GetComponent<Image>(); if (li) li.color = new Color(1, 1, 1, 0.55f);
                    foreach (var t in line.GetComponentsInChildren<Text>(true)) t.color = Color.white;
                }
                grid += ", panel blue";
            }
            PrefabUtility.SaveAsPrefabAsset(root, path);
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
        return Path.GetFileNameWithoutExtension(path) + ": " + n + " slot(s), " + grid;
    }

    static Transform FindDeep(Transform t, string name)
    {
        foreach (Transform c in t.GetComponentsInChildren<Transform>(true)) if (c.name == name) return c;
        return null;
    }

    static RectTransform Child(Transform parent, string name)
    {
        var t = parent.Find(name);
        if (t == null) { var go = new GameObject(name, typeof(RectTransform)); go.transform.SetParent(parent, false); t = go.transform; }
        return (RectTransform)t;
    }

    static void Stretch(RectTransform r, float l, float b, float rgt, float t)
    {
        r.anchorMin = Vector2.zero; r.anchorMax = Vector2.one; r.pivot = new Vector2(0.5f, 0.5f);
        r.offsetMin = new Vector2(l, b); r.offsetMax = new Vector2(-rgt, -t);
        r.localScale = Vector3.one; r.localRotation = Quaternion.identity;
    }

    static T Get<T>(GameObject go) where T : Component => go.GetComponent<T>() ?? go.AddComponent<T>();

    static void TextStyle(Text t, int max, TextAnchor align)
    {
        t.color = Color.white;
        t.alignment = align;
        t.resizeTextForBestFit = true; t.resizeTextMinSize = 10; t.resizeTextMaxSize = max;
        t.horizontalOverflow = HorizontalWrapMode.Wrap; t.verticalOverflow = VerticalWrapMode.Truncate;
        t.raycastTarget = false;
        var o = Get<Outline>(t.gameObject); o.effectColor = new Color(0, 0, 0, 0.9f); o.effectDistance = new Vector2(1.6f, -1.6f);
        var s = t.gameObject.GetComponents<Shadow>();
        Shadow drop = null; foreach (var x in s) if (x.GetType() == typeof(Shadow)) drop = x;
        if (drop == null) drop = t.gameObject.AddComponent<Shadow>();
        drop.effectColor = new Color(0, 0, 0, 0.55f); drop.effectDistance = new Vector2(0, -2.5f);
    }

    static void Card(GameObject card, Image icon, Text name, Text price, Image status, Text quantity, Sprite round, float S)
    {
        var rt = (RectTransform)card.transform;
        rt.sizeDelta = new Vector2(S, S);
        // backing: the card's own image, a dark rounded square = the thick border round the tile
        var bg = card.GetComponent<Image>();
        if (bg) { bg.sprite = round; bg.type = Image.Type.Sliced; bg.color = Backing; bg.pixelsPerUnitMultiplier = 1f; }
        // shadow under the card (first child, drawn before everything else)
        var sh = Child(card.transform, "Shadow");
        sh.SetAsFirstSibling();
        Stretch(sh, 1, -6, 1, 4);
        var shImg = Get<Image>(sh.gameObject); shImg.sprite = round; shImg.type = Image.Type.Sliced; shImg.color = new Color(0, 0, 0, 0.45f); shImg.raycastTarget = false;
        // (a child draws over its parent's image: over the dark backing it only darkens it; below the card it is the shadow)
        // clip: rounded mask holding the tile and the name band
        var clip = Child(card.transform, "Clip");
        clip.SetSiblingIndex(1);
        Stretch(clip, 4, 4, 4, 4);
        var clipImg = Get<Image>(clip.gameObject); clipImg.sprite = round; clipImg.type = Image.Type.Sliced; clipImg.color = Color.white; clipImg.raycastTarget = false;
        var mask = Get<Mask>(clip.gameObject); mask.showMaskGraphic = false;
        if (icon)
        {
            icon.transform.SetParent(clip, false);
            icon.transform.SetAsFirstSibling();
            Stretch((RectTransform)icon.transform, 0, 0, 0, 0);
            icon.preserveAspect = false;
            icon.raycastTarget = false;
            foreach (var e in icon.GetComponents<Shadow>()) e.enabled = false;
        }
        if (name)
        {
            var band = Child(clip, "NameBand");
            band.anchorMin = new Vector2(0, 0); band.anchorMax = new Vector2(1, 0); band.pivot = new Vector2(0.5f, 0);
            band.sizeDelta = new Vector2(0, Mathf.Round(S * 0.27f)); band.anchoredPosition = Vector2.zero;
            var bImg = Get<Image>(band.gameObject); bImg.sprite = null; bImg.color = Band; bImg.raycastTarget = false;
            name.transform.SetParent(band, false);
            Stretch((RectTransform)name.transform, 5, 2, 5, 2);
            TextStyle(name, 18, TextAnchor.MiddleCenter);
        }
        if (price)
        {
            var pr = (RectTransform)price.transform;
            pr.SetParent(card.transform, false); pr.SetAsLastSibling();
            pr.anchorMin = pr.anchorMax = new Vector2(0, 1); pr.pivot = new Vector2(0, 1);
            pr.sizeDelta = new Vector2(S * 0.62f, 30); pr.anchoredPosition = new Vector2(40, -6);
            TextStyle(price, 22, TextAnchor.MiddleLeft);
            price.resizeTextForBestFit = false; price.fontSize = 22; price.horizontalOverflow = HorizontalWrapMode.Overflow;
            foreach (var img in price.GetComponentsInChildren<Image>(true))
            {
                var ir = (RectTransform)img.transform;
                ir.anchorMin = ir.anchorMax = new Vector2(0, 0.5f); ir.pivot = new Vector2(1, 0.5f);
                ir.sizeDelta = new Vector2(34, 34); ir.anchoredPosition = new Vector2(-3, 1);
                img.preserveAspect = true;
            }
        }
        if (status)
        {
            var sr = (RectTransform)status.transform;
            sr.SetParent(card.transform, false); sr.SetAsLastSibling();
            sr.anchorMin = sr.anchorMax = new Vector2(1, 1); sr.pivot = new Vector2(1, 1);
            sr.sizeDelta = new Vector2(S * 0.26f, S * 0.26f); sr.anchoredPosition = new Vector2(-4, -4);
            status.preserveAspect = true;
        }
        if (quantity)
        {
            var qr = (RectTransform)quantity.transform;
            qr.SetParent(card.transform, false); qr.SetAsLastSibling();
            qr.anchorMin = qr.anchorMax = new Vector2(1, 1); qr.pivot = new Vector2(1, 1);
            qr.sizeDelta = new Vector2(S * 0.5f, 30); qr.anchoredPosition = new Vector2(-8, -5);
            TextStyle(quantity, 22, TextAnchor.MiddleRight);
            quantity.resizeTextForBestFit = false; quantity.fontSize = 22;
        }
    }
}
