using UnityEngine;

/// <summary>
/// One place that picks the third-person character prefab: the OLD model (Resources/Characters/TPS/TPS_&lt;class&gt;,
/// Boss_&lt;class&gt;) or the NEW toy (chibi) model of Resources/ToyCharacterSet.
/// Since 5 Dec 2026 this is a remote switch, key "new_character_model" (bool, default false = old models):
/// PlayFab Title Data first; when Title Data has no such key (or it is not true / false), Firebase Remote Config;
/// else old. The choice is latched (see Latched) so every character of one match uses the same model; Home unlatches it
/// (HomeManager.CreateCharacter) and rebuilds its character when a late Firebase value changes it.
/// On an old model the workshop items / weapons get their pre-toy FlatKit materials back (OldItemMaterials).
/// Editor only: Tools/Characters/Use Old (or New) Characters In Play Mode force one side.
/// </summary>
public static class ToyCharacters
{
    public const string RemoteKey = "new_character_model";
    public const string OldCharactersSwitch = "BrawlFortress.OldCharacters";
    public const string NewCharactersSwitch = "BrawlFortress.NewCharacters";

    static bool? latched;

    /// <summary>The model the game uses now (latched at the first character made after Unlatch).</summary>
    public static bool UseToy
    {
        get
        {
            if (latched == null)
            {
                latched = Resolve();
                Debug.Log($"[ToyCharacters] {(latched.Value ? "new (toy)" : "old")} character models ({Source()})");
            }
            return latched.Value;
        }
    }

    public static bool Latched => latched != null;

    /// <summary>Lets the next character re-read the remote value (Home only, never during a match).</summary>
    public static void Unlatch() { latched = null; }

    /// <summary>The value the remote config asks for right now: PlayFab first, then Firebase, else old (false).</summary>
    public static bool Resolve()
    {
#if UNITY_EDITOR
        if (UnityEditor.EditorPrefs.GetBool(OldCharactersSwitch, false)) return false;
        if (UnityEditor.EditorPrefs.GetBool(NewCharactersSwitch, false)) return true;
#endif
        if (ConfigManager.newCharacterModel.HasValue) return ConfigManager.newCharacterModel.Value;
        var fb = GameManager.instan != null ? GameManager.instan.firebaseController : null;
        if (fb != null && fb.TryGetRemoteBool(RemoteKey, out bool v)) return v;
        return false;
    }

    static string Source()
    {
#if UNITY_EDITOR
        if (UnityEditor.EditorPrefs.GetBool(OldCharactersSwitch, false) || UnityEditor.EditorPrefs.GetBool(NewCharactersSwitch, false))
            return "editor switch";
#endif
        if (ConfigManager.newCharacterModel.HasValue) return "PlayFab Title Data";
        var fb = GameManager.instan != null ? GameManager.instan.firebaseController : null;
        if (fb != null && fb.TryGetRemoteBool(RemoteKey, out _)) return "Firebase Remote Config";
        return "default";
    }

    public static GameObject LoadTps(object tf2Class)
    {
        if (UseToy && tf2Class is TF2Class c && ToyCharacterSet.Instance != null)
        {
            var toy = ToyCharacterSet.Instance.Get(c);
            if (toy != null) return toy;
        }
        return Resources.Load<GameObject>($"Characters/TPS/TPS_{tf2Class}");
    }

    /// <summary>A boss model (TF2Boss): the toy one from the set when the new models are on and the set has one (Hale,
    /// Yeti), else the old Resources/Characters/Boss/Boss_&lt;class&gt;.</summary>
    public static GameObject LoadBoss(TF2Class c)
    {
        if (UseToy && ToyCharacterSet.Instance != null)
        {
            var toy = ToyCharacterSet.Instance.Get(c);
            if (toy != null) return toy;
        }
        return Resources.Load<GameObject>($"Characters/Boss/Boss_{c}");
    }
}
