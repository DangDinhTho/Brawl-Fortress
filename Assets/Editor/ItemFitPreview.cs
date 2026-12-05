#if UNITY_EDITOR
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

/// <summary>
/// Editor renders of workshop cosmetics on the toy characters, through the live fit path (EquipmentItem.Init ->
/// AlignBones.Setup -> ToyItemFitter), to judge fit problems by eye (Dec 2026: Tho - coats bulge at the belly).
/// Writes front + side PNGs per (class, item) to the folder in OutDir. No scene is dirtied: everything is
/// instantiated HideAndDontSave and destroyed again.
/// </summary>
public static class ItemFitPreview
{
    static readonly string OutDir = @"C:\Users\thoda\AppData\Local\Temp\claude\s\949434417824\scratchpad\fit_preview";

    static readonly (string cls, string item)[] Jobs =
    {
        ("Soldier", "soldier_parka"),
        ("Soldier", "soldier_winter_coat"),
        ("Soldier", "soldier_veterans_attire"),
        ("Demoman", "demoman_juggernaut_jacket"),
        ("Demoman", "demoman_gaelic_garb"),
        ("Medic", "medic_colonel_coat"),
        ("Medic", "medic_wintercoat_s01"),
        ("Medic", "medic_scourge_of_the_sky"),   // Tho, 5 Dec 2026: bulges at the chest on the OLD Medic in Home
        ("Heavy", "heavy_commissars_coat"),
        ("Spy", "spy_chicago_overcoat"),
        ("Sniper", "sniper_down_tundra_coat"),
    };

    [MenuItem("Tools/Characters/Render Item Fit Preview")]
    public static void Render()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) { Debug.LogError("[ItemFitPreview] wrong project"); return; }
        Directory.CreateDirectory(OutDir);
        ToyItemFitter.ClearCache();
        int done = 0;
        var bodiesDone = new HashSet<string>();
        foreach (var (cls, itemId) in Jobs)
        {
            // the toy character with the item, the toy body alone, the OLD character with the item, the old body alone
            if (RenderOne($"Assets/Art/Characters/ToyDemo/TPS_{cls}_Toy.prefab", cls, itemId, true, "toy")) done++;
            if (bodiesDone.Add("toy" + cls)) RenderOne($"Assets/Art/Characters/ToyDemo/TPS_{cls}_Toy.prefab", cls, null, true, "toy");
            RenderOne($"Assets/Resources/Characters/TPS/TPS_{cls}.prefab", cls, itemId, false, "old");
            if (bodiesDone.Add("old" + cls)) RenderOne($"Assets/Resources/Characters/TPS/TPS_{cls}.prefab", cls, null, false, "old");
        }
        Debug.Log($"[ItemFitPreview] rendered {done} of {Jobs.Length} to {OutDir}");
    }

    static bool RenderOne(string prefabPath, string cls, string itemId, bool toy, string tag)
    {
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(prefabPath);
        if (prefab == null)
        {
            foreach (string guid in AssetDatabase.FindAssets($"t:Prefab TPS_{cls}", new[] { "Assets/Resources/Characters/TPS" }))
            { prefab = AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(guid)); break; }
        }
        var itemPrefab = itemId != null ? Resources.Load<GameObject>($"WorkShop/Items/{itemId}") : null;
        if (prefab == null || (itemId != null && itemPrefab == null)) { Debug.LogWarning($"[ItemFitPreview] missing {tag} {cls} / {itemId} ({prefabPath})"); return false; }
        var character = Object.Instantiate(prefab);
        character.hideFlags = HideFlags.HideAndDontSave;
        try
        {
            var rp = character.GetComponent<RemotePlayer>();
            if (rp == null || rp.remoteBone == null) { Debug.LogWarning($"[ItemFitPreview] no RemotePlayer/remoteBone on {tag} {cls}"); return false; }
            if (itemPrefab != null)
            {
                var item = Object.Instantiate(itemPrefab, rp.remoteWeaponContainer != null ? rp.remoteWeaponContainer : character.transform);
                item.transform.localPosition = Vector3.zero;
                item.transform.localRotation = Quaternion.identity;
                item.GetComponent<EquipmentItem>().Init(rp.remoteBone, Team.red, toy);
                if (toy) Debug.Log($"[ItemFitPreview] {cls} {itemId}: {ToyItemFitter.LastReport}");
            }
            string name = itemId != null ? $"{tag}_{cls}_{itemId}" : $"{tag}_{cls}_BODY";
            Shot(character, name + "_front", 0f);
            Shot(character, name + "_side", 90f);
            return true;
        }
        finally { Object.DestroyImmediate(character); }
    }

    static void Shot(GameObject character, string name, float yaw)
    {
        var bounds = new Bounds(character.transform.position, Vector3.zero);
        bool first = true;
        foreach (var r in character.GetComponentsInChildren<Renderer>())
        {
            if (!r.enabled || !r.gameObject.activeInHierarchy) continue;
            if (first) { bounds = r.bounds; first = false; }
            else bounds.Encapsulate(r.bounds);
        }
        var camGo = new GameObject("FitPreviewCam") { hideFlags = HideFlags.HideAndDontSave };
        try
        {
            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.22f, 0.22f, 0.25f, 1f);
            float size = Mathf.Max(bounds.extents.x, bounds.extents.y, bounds.extents.z);
            Quaternion rot = Quaternion.Euler(0f, yaw, 0f);
            cam.transform.position = bounds.center + rot * new Vector3(0f, 0f, -size * 3.2f);
            cam.transform.LookAt(bounds.center);
            cam.orthographic = true;
            cam.orthographicSize = size * 1.15f;
            cam.nearClipPlane = 0.01f;
            cam.farClipPlane = size * 10f;
            var rt = RenderTexture.GetTemporary(900, 1100, 24, RenderTextureFormat.ARGB32);
            cam.targetTexture = rt;
            cam.Render();
            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            var tex = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
            tex.Apply();
            RenderTexture.active = prev;
            cam.targetTexture = null;
            RenderTexture.ReleaseTemporary(rt);
            File.WriteAllBytes(Path.Combine(OutDir, name + ".png"), tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
        }
        finally { Object.DestroyImmediate(camGo); }
    }
}
#endif
