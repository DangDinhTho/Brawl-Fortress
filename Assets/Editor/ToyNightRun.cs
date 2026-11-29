using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;

/// <summary>
/// Helpers for building all nine toy characters the same way (29 Nov 2026, see Tools/CharArt/NIGHT_RUN.md and section
/// 13 of TOY_CHARACTER_GUIDE.md): what Blender needs to know about each controller, one build call per class driven by
/// Tools/CharArt/export/ToyN&lt;Class&gt;Rig.build.json, and one check call (gun inside the torso + a sheet of views).
/// </summary>
public static class ToyNightRun
{
    public static readonly string[] Classes = { "Scout", "Soldier", "Pyro", "Demoman", "Heavy", "Engineer", "Medic", "Sniper", "Spy" };

    // weapons used for the checks: primary, secondary, melee
    static readonly Dictionary<string, string[]> Weapons = new Dictionary<string, string[]>
    {
        { "Scout", new[] { "Scattergun", "Pistol", "Bat" } }, { "Soldier", new[] { "RocketLauncher", "Shotgun", "Shovel" } },
        { "Pyro", new[] { "Flamethrower", "Shotgun", "FireAxe" } }, { "Demoman", new[] { "StickybombLauncher", "GrenadeLauncher", "Bottle" }   /* the grenade launcher plays the SECONDARY clips */ },
        { "Heavy", new[] { "Minigun", "Shotgun", "Fists" } }, { "Engineer", new[] { "Shotgun", "Pistol", "Wrench" } },
        { "Medic", new[] { "SyringeGun", "MedicGun", "BoneSaw" } }, { "Sniper", new[] { "Sniperrifle", "Smg", "Kukri" } },
        { "Spy", new[] { "Revolver", "Knife", "Knife" } },
    };

    static string ExportDir => Path.Combine(Directory.GetParent(Application.dataPath).FullName, "Tools/CharArt/export");
    static string ShotDir => Path.Combine(Directory.GetParent(Application.dataPath).FullName, "Tools/CharArt/preview/new");

    static string Take(string clipName)
    {
        int bar = clipName.LastIndexOf('|');
        if (bar >= 0) return clipName.Substring(bar + 1);
        int at = clipName.IndexOf("qc_skeleton_", StringComparison.Ordinal);
        return at >= 0 ? clipName.Substring(at + "qc_skeleton_".Length) : clipName;
    }

    static void Clips(Motion m, List<string> into)
    {
        if (m is AnimationClip c) into.Add(Take(c.name));
        else if (m is BlendTree bt) foreach (var ch in bt.children) Clips(ch.motion, into);
    }

    static void Walk(AnimatorStateMachine sm, List<string> into)
    {
        foreach (var s in sm.states) Clips(s.state.motion, into);
        foreach (var c in sm.stateMachines) Walk(c.stateMachine, into);
    }

    public static string MainRenderer(GameObject prefab)
    {
        return prefab.GetComponentsInChildren<SkinnedMeshRenderer>(true)
            .Where(r => r.sharedMesh != null && r.name.IndexOf("lod", StringComparison.OrdinalIgnoreCase) < 0)
            .OrderByDescending(r => r.bones.Length).ThenByDescending(r => r.sharedMesh.vertexCount).First().name;
    }

    /// <summary>Writes Tools/CharArt/export/controllers.json: per class the takes on Additive layers, all takes used,
    /// the body elements and the main renderer.</summary>
    public static string DumpControllers()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        var root = new JObject();
        var sb = new StringBuilder();
        foreach (string cls in Classes)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Resources/Characters/TPS/TPS_" + cls + ".prefab");
            if (prefab == null) { sb.AppendLine(cls + ": no prefab"); continue; }
            var rc = prefab.GetComponent<Animator>().runtimeAnimatorController;
            while (rc is AnimatorOverrideController oc) rc = oc.runtimeAnimatorController;
            var ctrl = rc as AnimatorController;
            var add = new List<string>(); var used = new List<string>();
            foreach (var l in ctrl.layers)
            {
                var here = new List<string>(); Walk(l.stateMachine, here);
                used.AddRange(here);
                if (l.blendingMode == AnimatorLayerBlendingMode.Additive) add.AddRange(here);
            }
            var rp = prefab.GetComponent<RemotePlayer>();
            var o = new JObject
            {
                ["controller"] = AssetDatabase.GetAssetPath(ctrl),
                ["additive"] = new JArray(add.Distinct().ToArray()),
                ["used"] = new JArray(used.Distinct().ToArray()),
                ["bodyElements"] = new JArray(rp.bodyElements.Select(b => b.lods != null && b.lods.Length > 0 && b.lods[0] != null ? b.lods[0].name : "").ToArray()),
                ["refRenderer"] = MainRenderer(prefab),
            };
            root[cls] = o;
            sb.AppendLine($"{cls}: ref {o["refRenderer"]}, {used.Distinct().Count()} takes, additive [{string.Join(", ", add.Distinct())}], bodyElements [{string.Join(", ", rp.bodyElements.Select(b => b.lods != null && b.lods.Length > 0 && b.lods[0] != null ? b.lods[0].name : "-"))}]");
        }
        File.WriteAllText(Path.Combine(ExportDir, "controllers.json"), root.ToString());
        return sb.ToString();
    }

    /// <summary>Builds TPS_&lt;Class&gt;_Toy from ToyN&lt;Class&gt;Rig.*; an existing prefab is first copied to ..._prev once.</summary>
    public static string BuildNew(string cls)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        if (EditorApplication.isPlaying || EditorApplication.isCompiling) return "busy";
        string rig = "ToyN" + cls + "Rig";
        var build = JObject.Parse(File.ReadAllText(Path.Combine(ExportDir, rig + ".build.json")));
        string live = "Assets/Art/Characters/ToyDemo/TPS_" + cls + "_Toy.prefab";
        string prev = "Assets/Art/Characters/ToyDemo/TPS_" + cls + "_Toy_prev.prefab";
        string note = "";
        if (AssetDatabase.LoadAssetAtPath<GameObject>(live) != null && AssetDatabase.LoadAssetAtPath<GameObject>(prev) == null)
        {
            var cur = AssetDatabase.LoadAssetAtPath<GameObject>(live);
            bool isNew = cur.GetComponentsInChildren<SkinnedMeshRenderer>(true).Any(r => r.sharedMesh != null && r.sharedMesh.name.StartsWith("ToyN"));
            if (!isNew) note = "old prefab kept as " + prev + ": " + AssetDatabase.CopyAsset(live, prev) + ". ";
        }
        string source = "Assets/Resources/Characters/TPS/TPS_" + cls + ".prefab";
        string refRenderer = MainRenderer(AssetDatabase.LoadAssetAtPath<GameObject>(source));
        var parts = ((JArray)build["bodyElementParts"]).Select(x => x.Type == JTokenType.Null ? null : (string)x).ToArray();
        var from = new Dictionary<string, string>();
        foreach (var kv in (JObject)build["materialsFrom"]) from[kv.Key] = (string)kv.Value;
        string r;
        try { r = ToyCharacterBuilder.BuildRig(rig, (string)build["texture"], source, refRenderer, "TPS_" + cls + "_Toy", parts, from.Count > 0 ? from : null); }
        catch (Exception e) { r = "EXCEPTION " + e; }
        File.WriteAllText(Path.Combine(ExportDir, rig + ".build.log"), note + r);
        int ci = r.IndexOf("clip check", StringComparison.Ordinal);
        int nr = r.IndexOf("NOT retargeted", StringComparison.Ordinal);
        string head = r.Length > 110 ? r.Substring(0, 110) : r;
        string miss = nr >= 0 ? r.Substring(nr, Math.Min(260, r.IndexOf("], keys", nr) > 0 ? r.IndexOf("], keys", nr) - nr + 1 : 160)) : "";
        return note + head + " | " + miss + " | " + (ci >= 0 ? r.Substring(ci, Math.Min(260, r.Length - ci)) : "");
    }

    static string GunLine(string prefab, string clip, string item, float t)
    {
        string r = ToyCharacterBuilder.Preview(prefab, clip, t, false, item, Path.Combine(Path.GetTempPath(), "toy_gun_check.png"), 180f, 64, 4f);
        if (r.StartsWith("no clip") || r.Contains("no clip '")) return "no clip";
        int i = r.IndexOf("gun in torso: ", StringComparison.Ordinal); int j = r.IndexOf(" ->", StringComparison.Ordinal);
        if (i < 0) return "?";
        string s = r.Substring(i + 14, j - i - 14);
        int at = s.IndexOf(" at ", StringComparison.Ordinal); if (at > 0) s = s.Substring(0, at);
        return s.Replace(" verts, deepest", ",");
    }

    /// <summary>Gun-in-torso numbers over the stand / run / menu clips with the class' weapons, and one sheet of eight
    /// views (Tools/CharArt/preview/new/&lt;class&gt;_unity.png). Also written to &lt;class&gt;_check.txt.</summary>
    public static string CheckNew(string cls)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        if (EditorApplication.isPlaying || EditorApplication.isCompiling) return "busy";
        Directory.CreateDirectory(ShotDir);
        string p = "Assets/Art/Characters/ToyDemo/TPS_" + cls + "_Toy.prefab";
        string[] w = Weapons[cls];
        var sb = new StringBuilder();
        ToyCharacterBuilder.PreviewShowcase = true;
        try
        {
            string[][] rows =
            {
                new[] { "stand_PRIMARY", w[0] }, new[] { "a_runN_PRIMARY", w[0] }, new[] { "a_runS_PRIMARY", w[0] }, new[] { "a_runW_PRIMARY", w[0] }, new[] { "a_runE_PRIMARY", w[0] },
                new[] { "stand_SECONDARY", w[1] }, new[] { "a_runN_SECONDARY", w[1] }, new[] { "a_runS_SECONDARY", w[1] },
                new[] { "stand_MELEE", w[2] }, new[] { "a_runN_MELEE", w[2] }, new[] { "selectionMenu_Idle", w[0] }, new[] { "selectionMenu_Anim01", w[0] },
            };
            foreach (var row in rows)
                sb.AppendLine($"{row[0]} + {row[1]}: [0.1] {GunLine(p, row[0], row[1], 0.1f)}  [0.5] {GunLine(p, row[0], row[1], 0.5f)}  [0.8] {GunLine(p, row[0], row[1], 0.8f)}");
            // sheet: 4 x 2 views of 450 px
            const int S = 450;
            var views = new (string clip, float t, bool blue, string item, float yaw, float pitch, bool detail)[]
            {
                ("stand_PRIMARY", 0.2f, false, w[0], 205f, 8f, true), ("stand_PRIMARY", 0.2f, false, w[0], 270f, 4f, true),
                ("stand_SECONDARY", 0.2f, false, w[1], 205f, 8f, true), ("stand_MELEE", 0.2f, false, w[2], 190f, 6f, true),
                ("selectionMenu_Idle", 0.3f, false, w[0], 180f, 4f, true), ("a_runN_PRIMARY", 0.3f, false, w[0], 270f, 4f, true),
                ("stand_PRIMARY", 0.2f, true, w[0], 20f, 10f, true), ("a_runN_PRIMARY", 0.3f, true, w[0], 180f, 58f, false),
            };
            var sheet = new Texture2D(S * 4, S * 2, TextureFormat.RGB24, false);
            string tmp = Path.Combine(Path.GetTempPath(), "toy_tile_check.png");
            for (int i = 0; i < views.Length; i++)
            {
                var v = views[i];
                ToyCharacterBuilder.PreviewShowcase = v.detail;
                ToyCharacterBuilder.Preview(p, v.clip, v.t, v.blue, v.item, tmp, v.yaw, S, v.pitch);
                var tile = new Texture2D(2, 2); tile.LoadImage(File.ReadAllBytes(tmp));
                sheet.SetPixels((i % 4) * S, (1 - i / 4) * S, S, S, tile.GetPixels(0, 0, S, S));
                UnityEngine.Object.DestroyImmediate(tile);
            }
            sheet.Apply();
            File.WriteAllBytes(Path.Combine(ShotDir, cls.ToLower() + "_unity.png"), sheet.EncodeToPNG());
            UnityEngine.Object.DestroyImmediate(sheet);
        }
        finally { ToyCharacterBuilder.PreviewShowcase = false; }
        var toy = AssetDatabase.LoadAssetAtPath<GameObject>(p).GetComponent<ToyProportions>();
        sb.AppendLine($"weaponScale {toy.weaponScale}, detail mesh {(toy.detailMesh != null)}, match mesh {(toy.matchMesh != null)}, home controller {(toy.showcaseController != null)}");
        File.WriteAllText(Path.Combine(ShotDir, cls.ToLower() + "_check.txt"), sb.ToString());
        return sb.ToString();
    }
}
