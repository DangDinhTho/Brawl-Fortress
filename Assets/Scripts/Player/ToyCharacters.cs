using UnityEngine;

/// <summary>
/// One place that picks the third-person character prefab. Since 29 Nov 2026 the toy (chibi) characters are final: the
/// game (editor and builds) loads the toy prefab of the class from Resources/ToyCharacterSet, and falls back to the old
/// Resources/Characters/TPS/TPS_&lt;class&gt; prefab when the set has none. In the editor the old characters can still be
/// seen with Tools/Characters/Use Old Characters In Play Mode (off by default).
/// </summary>
public static class ToyCharacters
{
    public const string OldCharactersSwitch = "BrawlFortress.OldCharacters";

    public static GameObject LoadTps(object tf2Class)
    {
        bool useToy = true;
#if UNITY_EDITOR
        useToy = !UnityEditor.EditorPrefs.GetBool(OldCharactersSwitch, false);
#endif
        if (useToy && tf2Class is TF2Class c && ToyCharacterSet.Instance != null)
        {
            var toy = ToyCharacterSet.Instance.Get(c);
            if (toy != null) return toy;
        }
        return Resources.Load<GameObject>($"Characters/TPS/TPS_{tf2Class}");
    }

    /// <summary>A boss model (TF2Boss): the toy one from the set when there is one (Hale, 30 Nov 2026), else the old
    /// Resources/Characters/Boss/Boss_&lt;class&gt;.</summary>
    public static GameObject LoadBoss(TF2Class c)
    {
        bool useToy = true;
#if UNITY_EDITOR
        useToy = !UnityEditor.EditorPrefs.GetBool(OldCharactersSwitch, false);
#endif
        if (useToy && ToyCharacterSet.Instance != null)
        {
            var toy = ToyCharacterSet.Instance.Get(c);
            if (toy != null) return toy;
        }
        return Resources.Load<GameObject>($"Characters/Boss/Boss_{c}");
    }
}
