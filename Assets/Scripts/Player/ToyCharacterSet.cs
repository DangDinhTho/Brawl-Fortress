using UnityEngine;

/// <summary>
/// The toy (chibi) third-person character of each class, kept in Resources/ToyCharacterSet so a player build includes the
/// prefabs (they live in Assets/Art/Characters/ToyDemo, outside Resources, where ToyNightRun.BuildNew writes them).
/// Filled by the editor menu Tools/Characters/Update Toy Character Set (ToyCharacterBuilder.UpdateToyCharacterSet).
/// </summary>
[CreateAssetMenu(fileName = "ToyCharacterSet", menuName = "Brawl Fortress/Toy Character Set")]
public class ToyCharacterSet : ScriptableObject
{
    [System.Serializable]
    public struct Entry
    {
        public TF2Class tf2Class;
        public GameObject prefab;
    }

    public Entry[] characters = new Entry[0];

    static ToyCharacterSet instance;
    static bool loaded;

    public static ToyCharacterSet Instance
    {
        get
        {
            if (!loaded) { instance = Resources.Load<ToyCharacterSet>("ToyCharacterSet"); loaded = true; }
            return instance;
        }
    }

    public GameObject Get(TF2Class c)
    {
        foreach (var e in characters)
            if (e.tf2Class == c && e.prefab != null) return e.prefab;
        return null;
    }
}
