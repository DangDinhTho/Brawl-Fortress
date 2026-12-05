using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Workshop items and weapons on an OLD (non-toy) character get back the FlatKit materials they had before the toy
/// shader (commit e287ff512, 1 Dec 2026, rewrote 999 item / weapon .mat files to BrawlFortress/ToyCharacter and changed
/// _Color / _ColorDim / outline values). The pre-toy files are copies in Resources/OldItemMaterials/&lt;name&gt;.mat (same
/// file name as the toy material; names are unique, the two phy.mat were identical), loaded one by one when first needed.
/// Called by RemotePlayer for every item / weapon it instantiates on a character without ToyProportions.
/// </summary>
public static class OldItemMaterials
{
    const string ToyShaderName = "BrawlFortress/ToyCharacter";
    const string Folder = "OldItemMaterials/";
    static readonly Dictionary<string, Material> cache = new Dictionary<string, Material>();

    /// <summary>The old FlatKit material of a toy-shaded item material, or the material itself.</summary>
    public static Material Get(Material m)
    {
        if (m == null || m.shader == null || m.shader.name != ToyShaderName) return m;
        string name = m.name;
        int i = name.IndexOf(" (Instance)");
        if (i >= 0) name = name.Substring(0, i);
        if (!cache.TryGetValue(name, out var old))
        {
            old = Resources.Load<Material>(Folder + name);
            cache[name] = old;
        }
        return old != null ? old : m;
    }

    static Material[] Swap(Material[] mats, out bool changed)
    {
        changed = false;
        if (mats == null) return null;
        var res = (Material[])mats.Clone();
        for (int i = 0; i < res.Length; i++)
        {
            var o = Get(res[i]);
            if (o != res[i]) { res[i] = o; changed = true; }
        }
        return res;
    }

    /// <summary>Swaps the materials of every renderer under root and the team lists of its MeshDynamicColors.</summary>
    public static void Apply(GameObject root)
    {
        if (root == null) return;
        foreach (var r in root.GetComponentsInChildren<Renderer>(true))
        {
            var mats = Swap(r.sharedMaterials, out bool changed);
            if (changed) r.sharedMaterials = mats;
        }
        foreach (var d in root.GetComponentsInChildren<MeshDynamicColor>(true))
        {
            var red = Swap(d.redMats, out bool c1);
            if (c1) d.redMats = red;
            var blue = Swap(d.blueMats, out bool c2);
            if (c2) d.blueMats = blue;
        }
    }
}
