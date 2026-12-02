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
    /// <summary>Line width in screen pixels (about the EPO line of 1 dilate pass at native resolution).</summary>
    public static float Width = 1.5f;

    static readonly int WidthId = Shader.PropertyToID("_ToyOutlinePx");
    static readonly int ColourId = Shader.PropertyToID("_ToyOutlineColor");

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    public static void ApplyGlobals()
    {
        Shader.SetGlobalFloat(WidthId, Width);
        Shader.SetGlobalColor(ColourId, Colour);
    }

    void OnEnable() { ApplyGlobals(); }
}
