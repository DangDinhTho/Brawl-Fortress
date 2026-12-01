using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

/// <summary>Toy characters' look (Dec 2026, Tho: "mịn, mượt bóng nhẹ như Brawl Stars"): their body materials (red / blue,
/// Home and match meshes, the Hale / Yeti toy bosses) use BrawlFortress/ToyCharacter (Assets/Shaders/ToyCharacter.shader:
/// soft light ramp, tinted shadow, soft sheen, top rim, outline; key light fixed to the camera) instead of the FlatKit
/// cel shader. The FlatKit values stay saved in the material files, so Revert brings the old look back exactly.
/// ToyCharacterBuilder.BuildRig calls Apply on the materials it makes.</summary>
public static class ToyShaderSetup
{
    public const string ShaderName = "BrawlFortress/ToyCharacter";
    const string FlatKitName = "FlatKit/Stylized Surface With Outline";
    const string Dir = "Assets/Art/Characters/ToyDemo";

    public static void Apply(Material m)
    {
        if (m == null) return;
        var sh = Shader.Find(ShaderName);
        if (sh == null) { Debug.LogError("[ToyShaderSetup] shader " + ShaderName + " not found"); return; }
        var tex = m.mainTexture;
        if (m.shader != sh) { m.shader = sh; m.mainTexture = tex; }
        m.SetColor("_OutlineColor", Color.black);
        // no hull outline: it drew every crease of the face; the silhouette comes from ToyOutline (Easy Performant Outline)
        // bosses (Hale / Yeti toys) have no ToyProportions, so no ToyOutline: they keep the hull
        bool boss = m.name.Contains("Hale") || m.name.Contains("Yeti");
        m.SetFloat("_OutlineWidth", boss ? 2f : 0f);
        Toon(m, ToonSoftness);
        m.renderQueue = -1;
        EditorUtility.SetDirty(m);
    }

    /// <summary>Toon preset (1 Dec 2026). History: soft glossy -> "bóng quá" -> flat (shade 0.35, then 0.5 and brighter) ->
    /// "hơi phẳng quá, tôi muốn style kiểu mảng sáng tối rõ ràng" (a stylised stone golem reference: two clear tones, lit
    /// side warm and bright, shadow side cool and darker, a soft but defined edge). Full light-to-shadow change, a narrow
    /// soft terminator, cool shadow tint, a faint top rim, no sheen.</summary>
    public const float ToonSoftness = 0.16f;
    public static void Toon(Material m, float softness)
    {
        m.SetColor("_Color", Color.white);
        m.SetColor("_ColorDim", new Color(0.58f, 0.56f, 0.76f, 1f));
        m.SetFloat("_ShadeStrength", 1f);
        m.SetFloat("_SpecStrength", 0f);
        m.SetFloat("_RimStrength", 0.1f);
        m.SetFloat("_Wrap", 0.25f);
        m.SetFloat("_RampCenter", 0.38f);
        m.SetFloat("_RampSoftness", softness);
        m.SetFloat("_Brightness", 1.12f);
        m.SetFloat("_Saturation", 1.08f);
    }

    static void Revert(Material m)
    {
        var fk = Shader.Find(FlatKitName);
        if (m == null || fk == null || m.shader == fk) return;
        var tex = m.mainTexture;
        m.shader = fk;          // FlatKit's own values are still in the material file
        m.mainTexture = tex;
        m.SetColor("_Color", Color.white);
        m.SetColor("_ColorDim", new Color(0.48f, 0.5f, 0.62f, 1f));
        m.SetColor("_OutlineColor", Color.black);
        m.SetFloat("_OutlineWidth", 1.2f);
        EditorUtility.SetDirty(m);
    }

    /// <summary>The body materials of the live toy prefabs (characters + bosses): ToyN* materials on their renderers and
    /// in their MeshDynamicColor team lists.</summary>
    public static List<Material> ToyMaterials()
    {
        var mats = new HashSet<Material>();
        foreach (string path in Directory())
        {
            var pf = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (pf == null) continue;
            foreach (var r in pf.GetComponentsInChildren<Renderer>(true))
                foreach (var m in r.sharedMaterials) if (m != null && m.name.StartsWith("ToyN")) mats.Add(m);
            foreach (var mdc in pf.GetComponentsInChildren<MeshDynamicColor>(true))
            {
                if (mdc.redMats != null) foreach (var m in mdc.redMats) if (m != null && m.name.StartsWith("ToyN")) mats.Add(m);
                if (mdc.blueMats != null) foreach (var m in mdc.blueMats) if (m != null && m.name.StartsWith("ToyN")) mats.Add(m);
            }
        }
        return mats.ToList();
    }

    static IEnumerable<string> Directory()
    {
        foreach (var f in System.IO.Directory.GetFiles(Dir, "*.prefab"))
        {
            string n = System.IO.Path.GetFileNameWithoutExtension(f);
            // the live prefabs only: TPS_<Class>_Toy and Boss_<Name>_Toy (not _prev / _v1 / _v2 copies)
            if ((n.StartsWith("TPS_") || n.StartsWith("Boss_")) && n.EndsWith("_Toy")) yield return f.Replace('\\', '/');
        }
    }

    [MenuItem("Tools/Characters/Toy Shader/Apply Soft Toy Shader")]
    public static string ApplyAll()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        var mats = ToyMaterials();
        foreach (var m in mats) Apply(m);
        AssetDatabase.SaveAssets();
        string r = "soft toy shader on " + mats.Count + " materials: " + string.Join(", ", mats.Select(m => m.name));
        Debug.Log("[ToyShaderSetup] " + r);
        return r;
    }

    [MenuItem("Tools/Characters/Toy Shader/Revert To FlatKit")]
    public static string RevertAll()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        var mats = ToyMaterials();
        foreach (var m in mats) Revert(m);
        AssetDatabase.SaveAssets();
        return "FlatKit on " + mats.Count + " materials";
    }

    // ---- Workshop items (Dec 2026, Tho: "áp dụng style material/shader/outline này cho các item trong workshop") ----
    // Cosmetics, taunt props and weapons (Resources/WorkShop/Items + the stock weapons in Resources/Weapons, which share
    // most of their materials) get the same toon look as the toy bodies, hull outline off: on a toy character the
    // silhouette line comes from ToyOutline, which already takes the worn / held items into the same target set.
    // Side effect: an item on a character without ToyOutline (MvM robots, the old TPS fallback prefabs) has no outline.
    const string ItemsDir = "Assets/Resources/WorkShop/Items", WeaponsDir = "Assets/Resources/Weapons";

    /// <summary>The FlatKit (or already converted) materials of the workshop item and weapon prefabs: on their renderers
    /// and in their MeshDynamicColor team lists.</summary>
    public static List<Material> ItemMaterials()
    {
        var sh = Shader.Find(ShaderName);
        var mats = new HashSet<Material>();
        foreach (string dir in new[] { ItemsDir, WeaponsDir })
            foreach (string g in AssetDatabase.FindAssets("t:Prefab", new[] { dir }))
            {
                var pf = AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(g));
                if (pf == null) continue;
                var list = new List<Material>();
                foreach (var r in pf.GetComponentsInChildren<Renderer>(true))
                    if (r is SkinnedMeshRenderer || r is MeshRenderer) list.AddRange(r.sharedMaterials);
                foreach (var mdc in pf.GetComponentsInChildren<MeshDynamicColor>(true))
                {
                    if (mdc.redMats != null) list.AddRange(mdc.redMats);
                    if (mdc.blueMats != null) list.AddRange(mdc.blueMats);
                }
                foreach (var m in list)
                    if (m != null && (m.shader.name == FlatKitName || m.shader == sh) && !m.name.StartsWith("ToyN"))
                        mats.Add(m);
            }
        return mats.ToList();
    }

    public static void ApplyItem(Material m)
    {
        if (m == null) return;
        var sh = Shader.Find(ShaderName);
        if (sh == null) { Debug.LogError("[ToyShaderSetup] shader " + ShaderName + " not found"); return; }
        var tex = m.mainTexture;
        if (m.shader != sh) { m.shader = sh; m.mainTexture = tex; }
        m.SetColor("_OutlineColor", Color.black);
        m.SetFloat("_OutlineWidth", 0f);
        Toon(m, ToonSoftness);
        m.renderQueue = -1;
        EditorUtility.SetDirty(m);
    }

    [MenuItem("Tools/Characters/Toy Shader/Apply Toy Shader To Workshop Items")]
    public static string ApplyItems()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        var mats = ItemMaterials();
        foreach (var m in mats) ApplyItem(m);
        AssetDatabase.SaveAssets();
        string r = "toy shader on " + mats.Count + " workshop item / weapon materials";
        Debug.Log("[ToyShaderSetup] " + r);
        return r;
    }

    [MenuItem("Tools/Characters/Toy Shader/Revert Workshop Items To FlatKit")]
    public static string RevertItems()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        var mats = ItemMaterials();
        foreach (var m in mats) Revert(m);
        AssetDatabase.SaveAssets();
        return "FlatKit on " + mats.Count + " workshop item / weapon materials";
    }
}
