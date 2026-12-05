using UnityEngine;

/// <summary>
/// FootRing look under the Mann vs Machine tank (added by TankBomb.Awake on every MvM map). FootRing itself needs a
/// TF2Player; the tank is a HealthBase on a rail, so this draws the same disc (Resources/Materials/FootRing, shader
/// BrawlFortress/FootRing, the same FootRing tuning and OverheadBarStyle team colours: red viewers see the blue tank
/// as an enemy) as a CIRCLE around the tank's ground footprint: the model's mesh bounds in the tank's own frame
/// (measured once, a few frames after load, active renderers only: the bomb is still hidden), radius = half the longer
/// side x FitScale, centred on the footprint, laid at the bottom of the model (the wheels) + FootRing.HeightOffset. Rim RimScale x thicker
/// than a character's (the tank is several metres long). The disc is a child of the tank, so TankBomb.OnDie (which
/// switches every child off) hides it with the tank; it is also hidden while the tank's HealthBase is dead.
/// </summary>
public class TankFootRing : MonoBehaviour
{
    /// <summary>Ring radius = half the longer side of the model's footprint x FitScale (a little roomier than the body).</summary>
    public static float FitScale = 1.12f;
    /// <summary>Rim width = FootRing.Width x RimScale.</summary>
    public static float RimScale = 2f;
    /// <summary>Frames to wait before measuring (animators pose skinned parts first).</summary>
    public static int MeasureDelayFrames = 3;

    static readonly int ColorId = Shader.PropertyToID("_Color");
    static readonly int FillId = Shader.PropertyToID("_FillAlpha");
    static readonly int CenterFillId = Shader.PropertyToID("_CenterFill");
    static readonly int FalloffId = Shader.PropertyToID("_Falloff");
    static readonly int RimAlphaId = Shader.PropertyToID("_RimAlpha");
    static readonly int RingRId = Shader.PropertyToID("_RingR");
    static readonly int WidthId = Shader.PropertyToID("_Width");
    static readonly int OutlineId = Shader.PropertyToID("_Outline");
    static readonly int DashedId = Shader.PropertyToID("_Dashed");
    static readonly int DashCountId = Shader.PropertyToID("_DashCount");
    static readonly int ProgressId = Shader.PropertyToID("_Progress");
    static readonly int ArcColorId = Shader.PropertyToID("_ArcColor");
    static readonly int GlowId = Shader.PropertyToID("_Glow");
    static readonly int GlowColorId = Shader.PropertyToID("_GlowColor");

    static Mesh quad;
    static Material material;

    public HealthBase health;
    Transform disc;
    MeshRenderer rend;
    MaterialPropertyBlock mpb;
    int frames;
    bool measured;
    float halfMean = 1f;   // mean world half-size of the quad (m), for the rim width in uv

    void Start()
    {
        if (health == null) health = GetComponent<HealthBase>();
        if (material == null) material = Resources.Load<Material>("Materials/FootRing");
        if (material == null) { enabled = false; return; }
        if (quad == null) quad = BuildQuad();
        var go = new GameObject("TankFootRing");
        go.layer = gameObject.layer;
        disc = go.transform;
        disc.SetParent(transform, false);
        go.AddComponent<MeshFilter>().sharedMesh = quad;
        rend = go.AddComponent<MeshRenderer>();
        rend.sharedMaterial = material;
        rend.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
        rend.receiveShadows = false;
        rend.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
        rend.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
        rend.enabled = false;
        mpb = new MaterialPropertyBlock();
    }

    /// <summary>Fits the disc to the active renderers' mesh bounds in the tank's local frame. false = nothing to measure.</summary>
    bool Measure()
    {
        Vector3 min = new Vector3(float.MaxValue, float.MaxValue, float.MaxValue), max = -min;
        bool any = false;
        Matrix4x4 toTank = transform.worldToLocalMatrix;
        foreach (var r in GetComponentsInChildren<Renderer>(false))
        {
            if (r == rend || !r.enabled || r is ParticleSystemRenderer || r is TrailRenderer || r is LineRenderer) continue;
            Bounds b;
            if (r is SkinnedMeshRenderer skin) { if (skin.sharedMesh == null) continue; b = skin.localBounds; }
            else
            {
                var mf = r.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                b = mf.sharedMesh.bounds;
            }
            Matrix4x4 m = toTank * r.transform.localToWorldMatrix;
            Vector3 c = b.center, e = b.extents;
            for (int i = 0; i < 8; i++)
            {
                Vector3 p = m.MultiplyPoint3x4(c + new Vector3((i & 1) == 0 ? -e.x : e.x, (i & 2) == 0 ? -e.y : e.y, (i & 4) == 0 ? -e.z : e.z));
                min = Vector3.Min(min, p); max = Vector3.Max(max, p);
            }
            any = true;
        }
        if (!any) return false;

        Vector3 s = transform.lossyScale;
        float sx = Mathf.Max(Mathf.Abs(s.x), 1e-4f), sy = Mathf.Max(Mathf.Abs(s.y), 1e-4f), sz = Mathf.Max(Mathf.Abs(s.z), 1e-4f);
        // a CIRCLE (Tho, 5 Dec 2026: round like the characters', not an ellipse): world radius = half the longer side
        // of the footprint x FitScale; the quad's half size puts the ring centre-line at RingUv
        float radius = 0.5f * Mathf.Max((max.x - min.x) * sx, (max.z - min.z) * sz) * FitScale;
        float q = radius / FootRing.RingUv;
        disc.localPosition = new Vector3(0.5f * (min.x + max.x), min.y + FootRing.HeightOffset / sy, 0.5f * (min.z + max.z));
        disc.localRotation = Quaternion.identity;
        disc.localScale = new Vector3(2f * q / sx, 1f, 2f * q / sz);
        halfMean = q;
        Debug.Log($"[TankFootRing] ring radius {radius:0.00} m");
        return true;
    }

    void LateUpdate()
    {
        if (disc == null) return;
        if (!measured)
        {
            if (++frames < MeasureDelayFrames) return;
            measured = Measure();
            if (!measured) return;
        }

        bool show = health == null || !health.death;
        if (rend.enabled != show) rend.enabled = show;
        if (!show) return;

        var viewer = ArenaManager.Instance != null ? ArenaManager.Instance.mainPlayer : null;
        Team team = health != null ? health.team : Team.blue;
        var style = OverheadBarStyle.Get();
        Color ally = style != null ? style.ally : FootRing.AllyColor, enemy = style != null ? style.enemy : FootRing.EnemyColor;
        Color c = viewer != null && viewer.team == team ? ally : enemy;
        c.a = FootRing.Alpha;

        mpb.SetColor(ColorId, c);
        mpb.SetFloat(FillId, FootRing.FillAlpha);
        mpb.SetFloat(CenterFillId, FootRing.CenterFill);
        mpb.SetFloat(FalloffId, FootRing.Falloff);
        mpb.SetFloat(RimAlphaId, FootRing.RimAlpha);
        mpb.SetFloat(FootRing.DepthPullId, FootRing.DepthPull);
        mpb.SetFloat(RingRId, FootRing.RingUv);
        mpb.SetFloat(WidthId, FootRing.Width * RimScale / Mathf.Max(halfMean, 1e-3f));
        mpb.SetFloat(OutlineId, 0f);
        mpb.SetFloat(DashedId, 0f);
        mpb.SetFloat(DashCountId, FootRing.DashCount);
        mpb.SetFloat(ProgressId, -1f);
        mpb.SetColor(ArcColorId, FootRing.ReloadColor);
        mpb.SetFloat(GlowId, 0f);
        mpb.SetColor(GlowColorId, FootRing.HealGlowColor);
        rend.SetPropertyBlock(mpb);
    }

    static Mesh BuildQuad()
    {
        var m = new Mesh { name = "TankFootRingQuad" };
        m.vertices = new[] { new Vector3(-0.5f, 0, -0.5f), new Vector3(0.5f, 0, -0.5f), new Vector3(0.5f, 0, 0.5f), new Vector3(-0.5f, 0, 0.5f) };
        m.uv = new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) };
        m.triangles = new[] { 0, 2, 1, 0, 3, 2 };
        m.RecalculateNormals();
        m.RecalculateBounds();
        return m;
    }

    void OnDestroy() { if (disc != null) Destroy(disc.gameObject); }
}
