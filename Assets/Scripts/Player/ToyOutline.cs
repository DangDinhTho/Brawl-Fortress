using UnityEngine;

/// <summary>Silhouette outline of the toy characters and what they hold / wear (Dec 2026).
/// History: the shader's inverted hull drew every crease of the face (Tho: "outline chỉ bên ngoài thân"), so the line
/// came from Easy Performant Outline for a while (one EPO target set per character). EPO in this project can only draw
/// with RenderStyle Single (FrontBack drew nothing), which ignores depth: the line showed through walls and through the
/// grass around a teammate hidden in a bush. Tho (2 Dec 2026): no line through walls / grass, keep it natural.
/// Now the hull pass of BrawlFortress/ToyCharacter is back, SILHOUETTE ONLY: it skips every pixel a character part
/// already covers (stencil bit 64, written by the body pass), so the face creases get no line, and it is depth tested
/// like the body, so whatever hides the character hides its line too. Materials with _OutlineWidth 0 (toy bodies,
/// workshop items, weapons) take the global width / colour set here; the bosses keep their own 2 px.
/// Off with the body: a renderer with forceRenderingOff (bush stealth, Spy cloak) draws neither pass.
/// Added by ToyProportions at run time (it only makes sure the globals are set); the globals are also set when the game
/// starts, so items on characters without ToyProportions (MvM robots, old fallback prefabs) get the line too.</summary>
[DisallowMultipleComponent]
public class ToyOutline : MonoBehaviour
{
    public static Color Colour = Color.black;   // Tho: black, not grey
    /// <summary>Line widths in pixels of a screen whose short side is 720 px; the shader scales them with the resolution
    /// (2 Dec 2026, Tho: not plain pixels, every screen looked different). Two widths (Tho, 2 Dec 2026: "outline ngoài
    /// home dày thêm một tí, outline trong trận mỏng hơn một tí"): `MatchWidth` while the Arena scene is loaded (a match;
    /// 1.8 px at 1080p), `HomeWidth` everywhere else (Home, MedalScene; 3.9 px at 1080p). Was one width: 1.5 plain px,
    /// then 2.</summary>
    public static float HomeWidth = 2.6f;
    public static float MatchWidth = 1.2f;   // 1.6 -> 1.2 (Tho, 2 Dec 2026: "trong trận mỏng nữa")
    /// <summary>The width in use now (HomeWidth or MatchWidth).</summary>
    public static float Width => InMatch() ? MatchWidth : HomeWidth;

    static readonly int WidthId = Shader.PropertyToID("_ToyOutlinePx");
    static readonly int ColourId = Shader.PropertyToID("_ToyOutlineColor");
    static bool hooked;

    static bool InMatch()
    {
        var s = UnityEngine.SceneManagement.SceneManager.GetSceneByName("Arena");
        return s.IsValid() && s.isLoaded;
    }

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    public static void ApplyGlobals()
    {
        Shader.SetGlobalFloat(WidthId, Width);
        Shader.SetGlobalColor(ColourId, Colour);
        if (!hooked && Application.isPlaying)
        {
            // Home <-> Arena are single scene loads: set the width again for the new scene
            hooked = true;
            UnityEngine.SceneManagement.SceneManager.sceneLoaded += (s, m) => ApplyGlobals();
            UnityEngine.SceneManagement.SceneManager.sceneUnloaded += s => ApplyGlobals();
        }
    }

    void OnEnable() { ApplyGlobals(); }
}
