using System.Collections.Generic;
using EPOOutline;
using UnityEngine;

/// <summary>Silhouette outline of a toy character (Dec 2026, Tho: "outline chỉ bên ngoài thân, giờ nó đang vẽ cả các nếp
/// nhăn trên mặt"). The inverted-hull outline of BrawlFortress/ToyCharacter drew every crease of the face; this uses
/// Easy Performant Outline instead: the character is drawn into a mask and dilated in screen space, so only the outer
/// silhouette gets a line. Added by ToyProportions at run time; every camera that draws the character gets its Outliner
/// here too (match camera; in Home the CameraCharacterPreview render texture), no scene change.
/// - The body AND what it holds / wears (weapons, cosmetics) are one silhouette: outlining the body alone drew its line
///   across a gun held in front of it (RenderStyle Single ignores what covers the target). Re-scanned when the renderers
///   change (weapon switch, cosmetics).
/// - RenderStyle Single: FrontBack (outline only where not covered) drew nothing at all, the cameras have no depth
///   texture. So the line also shows through walls (like a silhouette behind cover).
/// - Off whenever the body itself is not drawn (bush stealth / Spy cloak use forceRenderingOff): EPO draws its targets
///   through a command buffer and would otherwise reveal a hidden enemy.</summary>
[DisallowMultipleComponent]
public class ToyOutline : MonoBehaviour
{
    public static Color Colour = Color.black;   // Tho: black, not grey
    /// <summary>Outline width: EPO dilate passes and shift, at the camera's native resolution (EPO's default buffer is
    /// 800 px wide: on a 2778 px screen that drew a thick blocky halo). 2 passes on screen; 3 on a render texture (Home's
    /// CameraCharacterPreview is 512 px, shown about twice as big). Was 2 / 3: too thick.</summary>
    public static int DilateIterations = 1, DilateIterationsRT = 2;   // Tho: 2 / 3 "dày quá"
    public static float DilateShift = 1f;

    Outlinable outlinable;
    Renderer[] bodies = new Renderer[0];
    readonly List<Renderer> scan = new List<Renderer>();
    readonly HashSet<Renderer> current = new HashSet<Renderer>();
    float nextCheck;

    void OnEnable()
    {
        Setup();
        EnsureCameras();
    }

    /// <summary>Every camera that draws this character gets an Outliner.</summary>
    void EnsureCameras()
    {
        int bit = 1 << gameObject.layer;
        foreach (var cam in Camera.allCameras)
            if ((cam.cullingMask & bit) != 0) EnsureOutliner(cam);
    }

    public void Setup()
    {
        if (outlinable == null)
        {
            outlinable = GetComponent<Outlinable>();
            if (outlinable == null) outlinable = gameObject.AddComponent<Outlinable>();
            outlinable.RenderStyle = RenderStyle.Single;
            outlinable.OutlineParameters.Enabled = true;
            outlinable.OutlineParameters.Color = Colour;
        }
        Rescan();
    }

    /// <summary>Opaque mesh renderers of the character (body, weapons, cosmetics); effects, the foot ring and the
    /// fake shadow (transparent queues) stay out.</summary>
    void Rescan()
    {
        scan.Clear();
        var bodyList = new List<Renderer>();
        foreach (var r in GetComponentsInChildren<Renderer>(true))
        {
            if (!(r is SkinnedMeshRenderer || r is MeshRenderer)) continue;
            var m = r.sharedMaterial;
            if (m == null || m.renderQueue > 2500 || !r.gameObject.activeInHierarchy) continue;
            scan.Add(r);
            if (r is SkinnedMeshRenderer && r.name.StartsWith("Toy")) bodyList.Add(r);
        }
        bodies = bodyList.ToArray();
        bool same = scan.Count == current.Count;
        if (same) foreach (var r in scan) if (!current.Contains(r)) { same = false; break; }
        if (same) return;
        for (int i = outlinable.OutlineTargetsCount - 1; i >= 0; i--)
            if (!scan.Contains(outlinable[i].Renderer)) outlinable.RemoveTarget(outlinable[i]);
        foreach (var r in scan) if (!current.Contains(r)) outlinable.AddRenderer(r);
        current.Clear();
        foreach (var r in scan) current.Add(r);
    }

    /// <summary>The camera that draws the characters gets one Outliner (settings above).</summary>
    public static Outliner EnsureOutliner(Camera cam)
    {
        if (cam == null) return null;
        var o = cam.GetComponent<Outliner>();
        if (o == null)
        {
            o = cam.gameObject.AddComponent<Outliner>();
            // AFTER the transparents: EPO ends with Hidden/ClearStencil over the whole camera buffer; drawn before the
            // transparent queue it wiped the stencil bit 64 the characters write, and the FootRing (Transparent-4, skips
            // bit 64) sliced across the legs again
            o.RenderStage = RenderStage.AfterTransparents;
            o.BlurIterations = 0;
            o.BlurShift = 0f;
            o.DilateQuality = DilateQuality.Base;
            o.PrimaryBufferSizeMode = BufferSizeMode.Native;
        }
        // a render texture needs a stencil (D24S8) or EPO fills the whole silhouette (Home: CharacterPreview.renderTexture)
        o.RenderStage = RenderStage.AfterTransparents;
        o.DilateIterations = cam.targetTexture != null ? DilateIterationsRT : DilateIterations;
        o.DilateShift = DilateShift;
        return o;
    }

    void LateUpdate()
    {
        if (outlinable == null) return;
        if (Time.unscaledTime >= nextCheck)
        {
            nextCheck = Time.unscaledTime + 0.5f;
            EnsureCameras();
            Rescan();
        }
        bool drawn = false;
        foreach (var r in bodies)
            if (r != null && r.enabled && r.gameObject.activeInHierarchy && !r.forceRenderingOff) { drawn = true; break; }
        if (outlinable.enabled != drawn) outlinable.enabled = drawn;
    }
}
