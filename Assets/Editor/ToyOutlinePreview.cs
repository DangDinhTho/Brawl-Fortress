using UnityEditor;
using UnityEngine;

/// <summary>Editor previews of the toy silhouette outline. The line is the silhouette-only hull pass of
/// BrawlFortress/ToyCharacter (ToyOutline, Dec 2026; it was Easy Performant Outline before), which needs the global
/// width / colour that ToyOutline sets in Play mode: set them in the editor too, so previews rendered by hand outside
/// Play mode show the line.</summary>
[InitializeOnLoad]
public static class ToyOutlinePreview
{
    static ToyOutlinePreview()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        ToyOutline.ApplyGlobals();
    }

    /// <summary>Kept for old preview scripts: the line no longer needs a per-character switch.</summary>
    public static void ForceVisible(GameObject character, bool on = true)
    {
        ToyOutline.ApplyGlobals();
    }
}
