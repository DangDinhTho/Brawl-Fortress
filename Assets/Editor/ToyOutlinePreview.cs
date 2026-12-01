using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;

/// <summary>Editor previews of the toy silhouette outline (ToyOutline / Easy Performant Outline). EPO only draws targets
/// it has seen become visible (OnBecameVisible, Play mode); a preview rendered by hand outside Play mode never gets
/// that, so this marks the active body renderers visible and registers the Outlinable directly.</summary>
public static class ToyOutlinePreview
{
    const BindingFlags Any = BindingFlags.Instance | BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;

    public static void ForceVisible(GameObject character, bool on = true)
    {
        var outl = character.GetComponent<EPOOutline.Outlinable>();
        if (outl == null) return;
        var t = typeof(EPOOutline.Outlinable);
        var targets = (IEnumerable)t.GetField("outlineTargets", Any).GetValue(outl);
        foreach (var tgt in targets)
        {
            var tt = tgt.GetType();
            var r = (Renderer)tt.GetField("renderer", Any).GetValue(tgt);
            tt.GetField("IsVisible", Any).SetValue(tgt, on && r != null && r.gameObject.activeInHierarchy);
        }
        var set = t.GetField("outlinables", Any).GetValue(null);
        set.GetType().GetMethod(on ? "Add" : "Remove").Invoke(set, new object[] { outl });
    }
}
