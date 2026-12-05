#if UNITY_EDITOR
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

/// <summary>
/// Second half of the workshop item team-tint fix (first half: Tools/ItemTint/bake_team_tint.py over
/// Assets/Models/WorkShopItems and bake_team_tint_bright.py over Assets/Art/BrightPort/ItemTextures - the graded
/// copies most item materials really use - which bake the team colour into the item PNGs over their TF2 alpha tint
/// mask, the regions that rendered white on both teams).
/// The bake writes a "&lt;name&gt;_teamblue.png" next to every tintable texture that had no "_blue" sibling; this menu
/// wires those into the game: a blue copy of each material that used the red texture (and of its pre-toy copy in
/// Resources/OldItemMaterials, so the old-model mode keeps team colours too), then every MeshDynamicColor slot of
/// the item prefabs whose red and blue entry still shared that texture points its blue side at the new material.
/// Re-runnable; it only touches slots that still show the red texture to the blue team.
/// </summary>
public static class ItemTeamTintWiring
{
    const string TexRoot = "Assets/Models/WorkShopItems";
    const string BrightRoot = "Assets/Art/BrightPort/ItemTextures";   // graded copies most item materials really use
    const string ItemsRoot = "Assets/Resources/WorkShop/Items";
    const string OldMats = "Assets/Resources/OldItemMaterials";

    [MenuItem("Tools/Items/Wire Team Tint Blue Materials")]
    public static void Wire()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) { Debug.LogError("[ItemTeamTint] wrong project"); return; }

        // teamblue textures written by the bakes, keyed by their red texture asset path
        var blueOfRed = new Dictionary<string, string>();
        foreach (string root in new[] { TexRoot, BrightRoot })
            foreach (string p in Directory.GetFiles(root, "*_teamblue.png", SearchOption.AllDirectories))
            {
                string bluePath = p.Replace('\\', '/');
                string redPath = bluePath.Replace("_teamblue.png", ".png");
                if (File.Exists(redPath)) blueOfRed[redPath] = bluePath;
                else Debug.LogWarning("[ItemTeamTint] no red texture for " + bluePath);
            }
        if (blueOfRed.Count == 0) { Debug.Log("[ItemTeamTint] no *_teamblue.png textures - run the bake first"); return; }

        // the teamblue textures import like their red original
        foreach (var kv in blueOfRed)
        {
            if (AssetImporter.GetAtPath(kv.Value) is TextureImporter bi && AssetImporter.GetAtPath(kv.Key) is TextureImporter ri)
            {
                EditorUtility.CopySerialized(ri, bi);
                bi.SaveAndReimport();
            }
        }

        // blue copy of every material (toy + old) whose main texture is one of those red textures
        var blueMatOfRedMat = new Dictionary<Material, Material>();   // toy-shaded mats, by reference
        int newMats = 0;
        foreach (string guid in AssetDatabase.FindAssets("t:Material", new[] { TexRoot, OldMats }))
        {
            string matPath = AssetDatabase.GUIDToAssetPath(guid);
            if (matPath.EndsWith("_teamblue.mat")) continue;
            var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
            if (mat == null || mat.mainTexture == null) continue;
            string texPath = AssetDatabase.GetAssetPath(mat.mainTexture);
            if (!blueOfRed.TryGetValue(texPath, out string bluePath)) continue;

            string blueMatPath = matPath.Substring(0, matPath.Length - 4) + "_teamblue.mat";
            var blueMat = AssetDatabase.LoadAssetAtPath<Material>(blueMatPath);
            if (blueMat == null)
            {
                if (!AssetDatabase.CopyAsset(matPath, blueMatPath)) { Debug.LogError("[ItemTeamTint] copy failed " + matPath); continue; }
                blueMat = AssetDatabase.LoadAssetAtPath<Material>(blueMatPath);
                newMats++;
            }
            blueMat.mainTexture = AssetDatabase.LoadAssetAtPath<Texture2D>(bluePath);
            EditorUtility.SetDirty(blueMat);
            if (!matPath.StartsWith(OldMats)) blueMatOfRedMat[mat] = blueMat;
        }
        AssetDatabase.SaveAssets();

        // every baked texture (backup copies exist for each), keyed by asset path; value = its blue texture's path
        // (its "_blue" sibling when that was baked too, else its "_teamblue" copy, else null = it IS a blue texture)
        var bakedBlueOf = new Dictionary<string, string>();
        foreach (var (backupRoot, texRoot) in new[] { ("Tools/ItemTint/backup", TexRoot), ("Tools/ItemTint/backup_bright", BrightRoot) })
        {
            if (!Directory.Exists(backupRoot)) continue;
            var backed = new HashSet<string>(Directory.GetFiles(backupRoot, "*.png", SearchOption.AllDirectories)
                .Select(p => p.Replace('\\', '/').Substring(backupRoot.Length + 1)));
            foreach (string rel in backed)
            {
                string noExt = rel.Substring(0, rel.Length - 4);
                string asRed = noExt.Contains("_blue") ? noExt.Replace("_blue", "") + ".png" : null;
                if (asRed != null && backed.Contains(asRed)) { bakedBlueOf[texRoot + "/" + rel] = null; continue; }
                string blueSib = null;
                foreach (string cand in backed)
                {
                    if (cand == rel || !cand.Contains("_blue")) continue;
                    if (cand.Replace("_blue", "") == rel.Replace("_blue", "")) { blueSib = cand; break; }
                }
                bakedBlueOf[texRoot + "/" + rel] = texRoot + "/" + (blueSib ?? noExt + "_teamblue.png");
            }
        }

        // pre-pass: materials used by any red slot (those must never be repointed to a blue texture)
        var usedAsRed = new HashSet<Material>();
        string[] prefabGuids = AssetDatabase.FindAssets("t:Prefab", new[] { ItemsRoot });
        foreach (string guid in prefabGuids)
        {
            var root = PrefabUtility.LoadPrefabContents(AssetDatabase.GUIDToAssetPath(guid));
            foreach (var d in root.GetComponentsInChildren<MeshDynamicColor>(true))
                if (d.redMats != null)
                    foreach (var m in d.redMats)
                        if (m != null) usedAsRed.Add(m);
            PrefabUtility.UnloadPrefabContents(root);
        }

        // every item prefab whose MeshDynamicColor still shows a red-baked texture to the blue team
        int prefabs = 0, slots = 0, repointed = 0;
        foreach (string guid in prefabGuids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            var root = PrefabUtility.LoadPrefabContents(path);
            bool changed = false;
            foreach (var d in root.GetComponentsInChildren<MeshDynamicColor>(true))
            {
                if (d.redMats == null || d.blueMats == null) continue;
                for (int i = 0; i < d.redMats.Length && i < d.blueMats.Length; i++)
                {
                    var rm = d.redMats[i];
                    var bm = d.blueMats[i];
                    if (rm == null) continue;
                    if ((bm == rm || bm == null) && blueMatOfRedMat.TryGetValue(rm, out var copy))
                    {
                        d.blueMats[i] = copy;
                        changed = true; slots++;
                        continue;
                    }
                    // distinct blue material that still shows the baked RED texture
                    if (bm == null || rm.mainTexture == null || bm.mainTexture == null) continue;
                    string rt = AssetDatabase.GetAssetPath(rm.mainTexture);
                    if (AssetDatabase.GetAssetPath(bm.mainTexture) != rt) continue;
                    if (!bakedBlueOf.TryGetValue(rt, out string bluePath) || bluePath == null) continue;
                    var blueTex = AssetDatabase.LoadAssetAtPath<Texture2D>(bluePath);
                    if (blueTex == null) { Debug.LogWarning("[ItemTeamTint] missing blue texture " + bluePath); continue; }
                    if (!usedAsRed.Contains(bm))
                    {
                        bm.mainTexture = blueTex;   // a dedicated blue material: just point it at the blue texture
                        EditorUtility.SetDirty(bm);
                        repointed++;
                    }
                    else if (blueMatOfRedMat.TryGetValue(rm, out var copy2))
                    {
                        d.blueMats[i] = copy2;      // shared material: swap the slot to the blue copy instead
                        changed = true; slots++;
                    }
                }
            }
            if (changed)
            {
                PrefabUtility.SaveAsPrefabAsset(root, path);
                prefabs++;
            }
            PrefabUtility.UnloadPrefabContents(root);
        }
        AssetDatabase.SaveAssets();
        Debug.Log($"[ItemTeamTint] teamblue textures {blueOfRed.Count}, new blue materials {newMats}, prefabs changed {prefabs} (slots {slots}), blue materials repointed {repointed}");
    }
}
#endif
