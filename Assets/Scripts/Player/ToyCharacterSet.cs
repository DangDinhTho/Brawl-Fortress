using UnityEngine;

/// <summary>
/// The toy (chibi) third-person character of each class, kept in Resources/ToyCharacterSet so a player build includes the
/// prefabs (they live in Assets/Art/Characters/ToyDemo, outside Resources, where ToyNightRun.BuildNew writes them).
/// Filled by the editor menu Tools/Characters/Update Toy Character Set (ToyCharacterBuilder.UpdateToyCharacterSet).
/// Each entry also holds the workshop item fit: the cosmetics are skinned to the old body's shape, and on the toy body
/// (big head, wider limbs) they sank inside it. Per bone, the fit maps the old body part (its vertices in the bone's
/// rest space, 3-97 % bounds) onto the toy body part: an item bone gets that offset and scale (AlignBones.Setup).
/// </summary>
[CreateAssetMenu(fileName = "ToyCharacterSet", menuName = "Brawl Fortress/Toy Character Set")]
public class ToyCharacterSet : ScriptableObject
{
    [System.Serializable]
    public struct BoneFit
    {
        public string bone;
        public Vector3 offset;
        public Vector3 scale;
    }

    [System.Serializable]
    public struct Entry
    {
        public TF2Class tf2Class;
        public GameObject prefab;
        [Tooltip("Name of the character's RemotePlayer.remoteBone (e.g. soldier.qc_skeleton): finds this entry from an item's AlignBones.Setup.")]
        public string skeleton;
        public BoneFit[] itemFit;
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

    /// <summary>The workshop item fit of the toy character whose skeleton root is named so, or null.</summary>
    public BoneFit[] ItemFit(string skeletonName)
    {
        foreach (var e in characters)
            if (e.skeleton == skeletonName) return e.itemFit;
        return null;
    }
}
