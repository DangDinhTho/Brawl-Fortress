using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Brawl-Stars-style team ring under a character's feet (added to every TF2Player / TF2Bot / TF2Robot in CreateCharacter,
/// next to FakeShadow and BushStealth). Colours are relative to the local viewer (ArenaManager.mainPlayer):
/// local player green, allies blue, enemies red. Drawn after FakeShadow.
/// Size (Nov 2026, Tho): the radius of the collider that takes the hits (players: CharacterController 0.30 m; bots,
/// robots, zombies: CapsuleCollider 0.35 m) times RadiusScale, so every character's circle is about the same size and
/// shows where it can be hit (the model's bounds made a Heavy's circle twice a Scout's). Bosses keep the old measure:
/// the larger side of the ground projection of the model's bounds (LOD0 skinned renderers, weapons excluded;
/// UseRendererBounds = false uses the posed mesh vertices instead), clamped to Min/MaxRadius, measured a few times after
/// spawn (MeasureTimes), the largest value kept.
///  - The disc is a child of the character, so BushStealth hides it together with an enemy hidden in a bush.
///  - Spy: enemies see the ring in the team colour the model is drawn with (TF2Player.MeshTeam, set by SetMeshTeam
///    = a disguise), and do not see it while the Spy is cloaked (TF2Player.MeshInvisible).
///  - Local player only: glow while a Medic beam is on him or Ubercharged is set, dashed ring while hidden in a bush
///    (BushStealth.InBush). The reload arc around the ring is off (ShowReloadArc): the ammo bar under the health bar
///    shows the reload now (OverheadBarView).
///  - Look (Nov 2026, like Brawl Stars): a translucent team-coloured disc, strongest at its edge and fading towards the
///    centre, with a thin light rim; no dark outline. The team colours are the overhead bar's (OverheadBarStyle mine /
///    ally / enemy) so circle and bar match.
/// Material: Resources/Materials/FootRing.mat (shader BrawlFortress/FootRing). Tuning values are the static fields below.
/// </summary>
public class FootRing : MonoBehaviour
{
    /// <summary>Circle edge position in the shader's uv space (the quad is larger for the glow halo).</summary>
    public const float RingUv = 0.72f;
    /// <summary>Rim width (m), overall alpha, fill alpha at the edge, fill at the centre (share of the edge), falloff power, rim alpha.</summary>
    public static float Width = 0.05f, Alpha = 1f, FillAlpha = 0.6f, CenterFill = 0.15f, Falloff = 1.4f, RimAlpha = 0.95f;
    /// <summary>Reload arc around the local player's ring (off: the ammo bar shows it).</summary>
    public static bool ShowReloadArc = false;
    /// <summary>Resupply-locker channel progress of the local player (0..1; -1 none). Set every frame by
    /// ResupplyLocker while he stands at a locker of his team; drawn as a thick gold arc around his ring
    /// (ResupplyColor, ResupplyArcScale x the rim width) with a gold glow while it fills.</summary>
    public static float ResupplyProgress = -1f;
    /// <summary>Resupply arc colour and its width as a multiple of the rim width (the white reload arc was too thin;
    /// Tho then asked for green instead of gold).</summary>
    public static Color ResupplyColor = new Color(0.35f, 1f, 0.5f, 0.95f);
    public static float ResupplyArcScale = 3f;
    /// <summary>Circle radius = hit collider radius x RadiusScale (m). Boss measure limits, and the radius used until measured.</summary>
    public static float RadiusScale = 1.9f, BossRadiusScale = 1f, MinRadius = 0.35f, MaxRadius = 2f, DefaultRadius = 0.5f;
    static readonly int CenterFillId = Shader.PropertyToID("_CenterFill");
    static readonly int FalloffId = Shader.PropertyToID("_Falloff");
    static readonly int RimAlphaId = Shader.PropertyToID("_RimAlpha");
    public static readonly int DepthPullId = Shader.PropertyToID("_DepthPull");

    /// <summary>World radius (m) of the collider that takes the hits: the CharacterController (players) or the root
    /// CapsuleCollider (bots); -1 when there is none.</summary>
    public static float HitRadius(Component c)
    {
        if (c == null) return -1f;
        var cc = c.GetComponent<CharacterController>();
        Vector3 s = c.transform.lossyScale;
        float k = Mathf.Max(Mathf.Abs(s.x), Mathf.Abs(s.z));
        if (cc != null) return cc.radius * k;
        var cap = c.GetComponent<CapsuleCollider>();
        if (cap != null) return cap.radius * k;
        return -1f;
    }
    /// <summary>true (default) = ground projection of the renderers' bounds (SkinnedMeshRenderer.bounds, Tho's choice, roomier);
    /// false = tight projection of the posed mesh vertices.</summary>
    public static bool UseRendererBounds = true;
    /// <summary>Number of measurements after spawn and the delay before the first / between them (s).</summary>
    public static int MeasureTimes = 4;
    public static float FirstMeasureDelay = 0.3f, MeasureInterval = 0.5f;
    public static Color SelfColor = new Color(0.30f, 1f, 0.35f);
    public static Color AllyColor = new Color(0.25f, 0.6f, 1f);
    public static Color EnemyColor = new Color(1f, 0.25f, 0.25f);
    public static Color ReloadColor = new Color(1f, 1f, 1f, 0.95f);
    public static Color HealGlowColor = new Color(0.45f, 1f, 0.55f);
    public static Color UberGlowColor = new Color(1f, 0.85f, 0.3f);
    /// <summary>Height above the feet (m); FakeShadow uses 0.03. Low so the disc lies on the floor (at 0.07 it sliced
    /// through the boots). The bog / pond surfaces (0.048), torii slabs and rail sleepers do not hide it: the shader pulls
    /// its depth DepthPull m towards the camera, and skips the pixels of characters / buildings (stencil 64 written by
    /// the FlatKit outline shader), so it never paints over legs.</summary>
    public static float HeightOffset = 0.02f;
    /// <summary>Shader _DepthPull (m): how far the ring's depth is moved towards the camera along each eye ray.</summary>
    public static float DepthPull = 0.1f;
    public static int DashCount = 14;
    /// <summary>Boss (Boss Battle): a fiery, thick, spinning dashed ring that always glows, whatever the viewer's team.</summary>
    public static Color BossColor = new Color(1f, 0.42f, 0.1f);
    public static Color BossGlowColor = new Color(1f, 0.62f, 0.15f);
    public static float BossWidthScale = 2.2f, BossSpinSpeed = 35f;
    public static int BossDashCount = 20;

    /// <summary>Set by an Übercharge feature (the game has none yet): strong pulsing glow on the local player's ring.</summary>
    public bool Ubercharged { get; set; }

    /// <summary>Current ring radius (m).</summary>
    public float Radius => radius;

    static Mesh quad;
    static Material material;
    /// <summary>The shared flat quad + material, for other ground circles drawn in this style (ResupplyLocker).</summary>
    public static Mesh SharedQuad { get { if (quad == null) quad = BuildQuad(); return quad; } }
    public static Material SharedMaterial
    {
        get { if (material == null) material = Resources.Load<Material>("Materials/FootRing"); return material; }
    }
    static Mesh bakeMesh;
    static readonly List<SkinnedMeshRenderer> skins = new List<SkinnedMeshRenderer>();
    static readonly List<Vector3> verts = new List<Vector3>();
    static readonly HashSet<Renderer> lodSkip = new HashSet<Renderer>();
    static readonly int ColorId = Shader.PropertyToID("_Color");
    static readonly int FillId = Shader.PropertyToID("_FillAlpha");
    static readonly int RingRId = Shader.PropertyToID("_RingR");
    static readonly int WidthId = Shader.PropertyToID("_Width");
    static readonly int DashedId = Shader.PropertyToID("_Dashed");
    static readonly int DashCountId = Shader.PropertyToID("_DashCount");
    static readonly int ProgressId = Shader.PropertyToID("_Progress");
    static readonly int ArcColorId = Shader.PropertyToID("_ArcColor");
    static readonly int ArcWidthId = Shader.PropertyToID("_ArcWidth");
    static readonly int GlowId = Shader.PropertyToID("_Glow");
    static readonly int GlowColorId = Shader.PropertyToID("_GlowColor");
    static readonly int OutlineId = Shader.PropertyToID("_Outline");
    static readonly int OutlineColorId = Shader.PropertyToID("_OutlineColor");

    static Medicgun[] medics = new Medicgun[0];
    static float nextMedicScan;

    TF2Player player;
    BushStealth stealth;
    Transform disc;
    MeshRenderer rend;
    MaterialPropertyBlock mpb;
    float visible = 1f, glow;
    float radius;
    int measures;
    bool measured;
    float nextMeasure;

    void Awake() { player = GetComponent<TF2Player>(); radius = DefaultRadius; }

    void Start()
    {
        stealth = GetComponent<BushStealth>();
        if (material == null) material = Resources.Load<Material>("Materials/FootRing");
        if (material == null) { enabled = false; return; }
        if (quad == null) quad = BuildQuad();
        var go = new GameObject("FootRing");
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
        mpb = new MaterialPropertyBlock();
        nextMeasure = Time.time + FirstMeasureDelay; // let the animator pose the body first
    }

    Vector3 Feet => player != null && player.remotePlayer != null ? player.remotePlayer.transform.position : transform.position;
    bool Dead => player == null || player.healthManager == null || player.healthManager.death;

    static TF2Player Viewer => ArenaManager.Instance != null ? ArenaManager.Instance.mainPlayer : null;

    /// <summary>Half of the larger side of the model's ground projection (m), in the character's facing frame. -1 if nothing to measure.</summary>
    float MeasureRadius()
    {
        if (player == null || player.remotePlayer == null) return -1f;
        Transform root = player.remotePlayer.transform;
        Quaternion inv = Quaternion.Inverse(Quaternion.Euler(0f, root.eulerAngles.y, 0f));
        Vector3 o = root.position;
        float minX = float.MaxValue, maxX = float.MinValue, minZ = float.MaxValue, maxZ = float.MinValue;
        bool any = false;
        if (bakeMesh == null) bakeMesh = new Mesh { name = "FootRingBake" };
        skins.Clear();
        lodSkip.Clear();
        var groups = root.GetComponentsInChildren<LODGroup>(false);
        for (int g = 0; g < groups.Length; g++)
        {
            var lods = groups[g].GetLODs();
            for (int l = 1; l < lods.Length; l++)
                foreach (var r in lods[l].renderers) if (r != null) lodSkip.Add(r);
        }
        root.GetComponentsInChildren(false, skins);
        for (int s = 0; s < skins.Count; s++)
        {
            var skin = skins[s];
            if (skin == null || !skin.enabled || skin.sharedMesh == null) continue;
            if (skin.GetComponentInParent<Weapon>() != null || lodSkip.Contains(skin)) continue; // weapons stick out; LOD1+ duplicate LOD0
            if (UseRendererBounds)
            {
                Bounds b = skin.bounds; // world AABB Unity keeps for the skinned renderer
                Vector3 bmin = b.min - o, bmax = b.max - o;
                if (bmin.x < minX) minX = bmin.x; if (bmax.x > maxX) maxX = bmax.x;
                if (bmin.z < minZ) minZ = bmin.z; if (bmax.z > maxZ) maxZ = bmax.z;
                any = true;
                continue;
            }
            skin.BakeMesh(bakeMesh, false); // posed vertices in world units relative to the renderer (its scale already applied: the FBX parts have scale 100), so only position + rotation below
            bakeMesh.GetVertices(verts);
            Transform t = skin.transform;
            Vector3 tp = t.position; Quaternion tr = t.rotation;
            for (int i = 0; i < verts.Count; i++)
            {
                Vector3 p = inv * (tp + tr * verts[i] - o);
                if (p.x < minX) minX = p.x; if (p.x > maxX) maxX = p.x;
                if (p.z < minZ) minZ = p.z; if (p.z > maxZ) maxZ = p.z;
                any = true;
            }
        }
        if (!any) return -1f;
        return 0.5f * Mathf.Max(maxX - minX, maxZ - minZ);
    }

    void LateUpdate()
    {
        if (disc == null || player == null) return;

        bool boss = player is TF2Boss;
        if (!boss)
        {
            float hr = HitRadius(this);
            radius = hr > 0f ? hr * RadiusScale : DefaultRadius;
        }
        else if (measures < MeasureTimes && Time.time >= nextMeasure && !Dead)
        {
            measures++;
            nextMeasure = Time.time + MeasureInterval;
            float r = MeasureRadius();
            if (r > 0f)
            {
                r = Mathf.Clamp(r * BossRadiusScale, MinRadius, MaxRadius);
                radius = measured ? Mathf.Max(radius, r) : r;
                measured = true;
            }
        }

        var viewer = Viewer;
        bool self = viewer != null ? viewer == player : player.isMainPlayer;
        bool enemy = !self && viewer != null && player.team != viewer.team;

        bool show = !Dead && !(enemy && player.MeshInvisible);
        visible = Mathf.MoveTowards(visible, show ? 1f : 0f, Time.deltaTime * 6f);
        if (visible <= 0f) { if (rend.enabled) rend.enabled = false; return; }
        if (!rend.enabled) rend.enabled = true;

        float half = radius / RingUv; // quad half-size so the ring centre-line sits at 'radius'
        Vector3 feet = Feet;
        disc.position = new Vector3(feet.x, feet.y + HeightOffset, feet.z);
        disc.rotation = boss ? Quaternion.Euler(0f, Time.time * BossSpinSpeed, 0f) : Quaternion.identity;   // the boss's dashes turn slowly
        var ps = transform.lossyScale;
        disc.localScale = new Vector3(2f * half / Mathf.Max(ps.x, 1e-4f), 1f / Mathf.Max(ps.y, 1e-4f), 2f * half / Mathf.Max(ps.z, 1e-4f));

        var style = OverheadBarStyle.Get();
        Color selfC = style != null ? style.mine : SelfColor, allyC = style != null ? style.ally : AllyColor, enemyC = style != null ? style.enemy : EnemyColor;
        Color c;
        if (self) c = selfC;
        else if (viewer == null) c = allyC;
        else
        {
            Team shown = player.team;
            if (enemy && player.MeshTeam != Team.None) shown = player.MeshTeam; // disguise
            c = shown == viewer.team ? allyC : enemyC;
        }
        c.a = Alpha * visible;

        float progress = -1f, glowTarget = 0f;
        bool dashed = false, uber = false, resupply = false;
        if (self)
        {
            var gun = player.FPSPlayer != null ? player.FPSPlayer.currWeapon as Gun : null;
            if (gun != null && ShowReloadArc) progress = gun.ReloadProgress;
            if (ResupplyProgress >= 0f) { progress = ResupplyProgress; resupply = true; }   // the locker's channel wins over the reload
            dashed = stealth != null && stealth.InBush;
            uber = Ubercharged;
            if (uber || resupply || IsHealed(player)) glowTarget = 1f;
        }
        if (boss) { c = BossColor; c.a = Alpha * visible; dashed = true; glowTarget = 1f; }
        glow = Mathf.MoveTowards(glow, glowTarget, Time.deltaTime * 4f);
        float pulse = 0.75f + 0.25f * Mathf.Sin(Time.time * (uber ? 9f : 5f));

        mpb.SetColor(ColorId, c);
        mpb.SetFloat(FillId, FillAlpha);
        mpb.SetFloat(CenterFillId, CenterFill);
        mpb.SetFloat(FalloffId, Falloff);
        mpb.SetFloat(RimAlphaId, RimAlpha);
        mpb.SetFloat(DepthPullId, DepthPull);
        mpb.SetFloat(RingRId, RingUv);
        mpb.SetFloat(WidthId, Width * (boss ? BossWidthScale : 1f) / half);
        mpb.SetFloat(OutlineId, 0f);
        mpb.SetFloat(DashedId, dashed ? 1f : 0f);
        mpb.SetFloat(DashCountId, boss ? BossDashCount : DashCount);
        mpb.SetFloat(ProgressId, progress);
        var rc = resupply ? ResupplyColor : ReloadColor; rc.a *= visible;
        mpb.SetColor(ArcColorId, rc);
        mpb.SetFloat(ArcWidthId, Width * (resupply ? ResupplyArcScale : 1.5f) / half);
        mpb.SetFloat(GlowId, glow * pulse * visible);
        mpb.SetColor(GlowColorId, boss ? BossGlowColor : uber ? UberGlowColor : resupply ? ResupplyColor : HealGlowColor);
        rend.SetPropertyBlock(mpb);
    }

    /// <summary>True when another character's Medigun beam is on p (local, bot and remote medics).</summary>
    static bool IsHealed(TF2Player p)
    {
        if (Time.unscaledTime >= nextMedicScan)
        {
            nextMedicScan = Time.unscaledTime + 0.5f;
            medics = FindObjectsOfType<Medicgun>();
        }
        for (int i = 0; i < medics.Length; i++)
        {
            var m = medics[i];
            if (m == null || m.playerOwner == p || m.target == null || m.shotPoints == null || m.shotPoints.Length == 0 || m.shotPoints[0] == null) continue;
            if (m.target.parent == p.transform && m.shotPoints[0].gameObject.activeInHierarchy) return true;
        }
        return false;
    }

    static Mesh BuildQuad()
    {
        var m = new Mesh { name = "FootRingQuad" };
        m.vertices = new[] { new Vector3(-0.5f, 0, -0.5f), new Vector3(0.5f, 0, -0.5f), new Vector3(0.5f, 0, 0.5f), new Vector3(-0.5f, 0, 0.5f) };
        m.uv = new[] { new Vector2(0, 0), new Vector2(1, 0), new Vector2(1, 1), new Vector2(0, 1) };
        m.triangles = new[] { 0, 2, 1, 0, 3, 2 };
        m.RecalculateNormals();
        m.RecalculateBounds();
        return m;
    }

    void OnDestroy() { if (disc != null) Destroy(disc.gameObject); }
}
