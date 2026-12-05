using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Team resupply locker at a team's spawn corners (Tho, 5 Dec 2026; a Brawl-style take on the TF2 cabinet).
/// Closed by default; while a living character of ITS team stands within range the doors open (Animator triggers
/// Open / Close, controller inside the prefab). A character that stays in range for requireSeconds and is missing
/// something is resupplied 100%: health, every gun's clip + reserve, the Engineer's metal (Wrench exp), the Spy's
/// cloak charge. Only characters of the locker's team, only players and bots (MapMechanics.Characters), only while
/// the match runs.
/// Sync: no network message. Every client runs the same logic from the synced positions: the doors and the ground
/// ring look the same everywhere; each client applies the buffs to the characters it owns (photonView.IsMine), like
/// WaterHole / Sanctuary. The local player's channel progress is drawn as the green arc of his FootRing
/// (FootRing.ResupplyProgress) and as a green arc on the locker's team-coloured ground ring.
/// Placed into map scenes by Tools/Maps/Resupply Lockers (ResupplyLockerPlacer assigns team, sounds, collider).
/// </summary>
public class ResupplyLocker : MonoBehaviour
{
    public Team team = Team.red;
    [Tooltip("Resupply radius (m) from the locker, flat")] public float range = 1.25f;
    [Tooltip("Seconds a character must stay in range to be resupplied")] public float requireSeconds = 3f;
    /// <summary>The doors open this much beyond range (m), so they are open by the time the character arrives.</summary>
    public static float DoorRange = 1f;
    public AudioClip openClip, closeClip, doneClip;

    /// <summary>Ground ring colours (also the body tint below, mixed towards white).</summary>
    public static Color RedColor = new Color(1f, 0.32f, 0.28f, 0.9f);
    public static Color BlueColor = new Color(0.30f, 0.62f, 1f, 0.9f);
    /// <summary>How strongly the locker body is tinted towards its team colour (0 none, 1 full).
    /// Tho, 5 Dec 2026: 0.45 was too strong - the team reads mainly from the ground ring, the body only hints.</summary>
    public static float BodyTint = 0.2f;
    public static float ClosePitch = 0.8f;

    static readonly List<ResupplyLocker> all = new List<ResupplyLocker>();
    static readonly int ColorId = Shader.PropertyToID("_Color"), ColorDimId = Shader.PropertyToID("_ColorDim");
    // FootRing-shader properties of the ground ring quad
    static readonly int FillAlphaId = Shader.PropertyToID("_FillAlpha"), CenterFillId = Shader.PropertyToID("_CenterFill"),
        FalloffId = Shader.PropertyToID("_Falloff"), RimAlphaId = Shader.PropertyToID("_RimAlpha"),
        RingRId = Shader.PropertyToID("_RingR"), WidthId = Shader.PropertyToID("_Width"),
        ProgressId = Shader.PropertyToID("_Progress"), ArcColorId = Shader.PropertyToID("_ArcColor"),
        ArcWidthId = Shader.PropertyToID("_ArcWidth"), DashedId = Shader.PropertyToID("_Dashed"),
        GlowId = Shader.PropertyToID("_Glow"), GlowColorId = Shader.PropertyToID("_GlowColor");
    /// <summary>Rim / channel-arc width of the ground ring, in world metres (a character FootRing rim is 0.05).</summary>
    public static float RimWidth = 0.09f, ArcWorldWidth = 0.2f;

    Animator animator;
    AudioSource audioSrc;
    MeshRenderer ring;   // one FootRing-shader quad: translucent team disc + light rim + channel arc
    MaterialPropertyBlock mpb;
    bool open;
    float openSince;
    /// <summary>viewID -> seconds standing in range (owned characters that miss something; the local player always).</summary>
    readonly Dictionary<int, float> channel = new Dictionary<int, float>();
    static readonly List<int> drop = new List<int>();
    float nextMote;
    float fxUntil;   // the locker's own ring flashes until this time after a finished resupply

    Color TeamColor => team == Team.blue ? BlueColor : RedColor;

    void Awake()
    {
        animator = GetComponent<Animator>();
        audioSrc = GetComponent<AudioSource>();
        mpb = new MaterialPropertyBlock();

        // Ground ring in WORLD units (the placer scales the prefab instance), one FootRing-shader quad:
        // translucent team disc + light rim + channel arc. Anchored at the locker BODY'S visual base (renderer
        // bounds), not ground-snapped: the old down-ray skipped the Wall layer, which many generated floors are
        // on, and its y-0 fallback sank the ring metres underground on maps whose floor is not at y 0 (Tho,
        // 5 Dec 2026). The shader's depth pull + stencil (like a character's FootRing) keep it drawn on top of
        // the ground without ever painting over the locker body.
        float s = Mathf.Max(transform.lossyScale.x, 0.01f);
        var holder = new GameObject("RingRoot").transform;
        holder.SetParent(transform, false);
        holder.localScale = Vector3.one / s;
        Vector3 p = transform.position;
        float baseY = p.y;
        foreach (var r in GetComponentsInChildren<Renderer>())
            if (r.enabled && !r.gameObject.name.StartsWith("Locker"))
                baseY = Mathf.Min(baseY, r.bounds.min.y);
        holder.position = new Vector3(p.x, baseY + FootRing.HeightOffset, p.z);
        Color c = TeamColor;
        if (FootRing.SharedMaterial != null)
        {
            var go = new GameObject("LockerRing");
            go.layer = gameObject.layer;
            go.transform.SetParent(holder, false);
            float halfQ = range / FootRing.RingUv;   // quad half-size so the circle edge sits at range
            go.transform.localScale = new Vector3(halfQ * 2f, 1f, halfQ * 2f);
            go.AddComponent<MeshFilter>().sharedMesh = FootRing.SharedQuad;
            ring = go.AddComponent<MeshRenderer>();
            ring.sharedMaterial = FootRing.SharedMaterial;
            ring.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            ring.receiveShadows = false;
            ring.lightProbeUsage = UnityEngine.Rendering.LightProbeUsage.Off;
            ring.reflectionProbeUsage = UnityEngine.Rendering.ReflectionProbeUsage.Off;
            var fb = new MaterialPropertyBlock();
            fb.SetColor(ColorId, c);
            fb.SetFloat(FillAlphaId, FootRing.FillAlpha);
            fb.SetFloat(CenterFillId, FootRing.CenterFill);
            fb.SetFloat(FalloffId, FootRing.Falloff);
            fb.SetFloat(RimAlphaId, 0.92f);
            fb.SetFloat(RingRId, FootRing.RingUv);
            fb.SetFloat(WidthId, RimWidth / halfQ);
            fb.SetFloat(ProgressId, -1f);             // the local player's channel at THIS locker, -1 = off
            fb.SetColor(ArcColorId, FootRing.ResupplyColor);
            fb.SetFloat(ArcWidthId, ArcWorldWidth / halfQ);
            fb.SetFloat(DashedId, 0f);
            fb.SetFloat(GlowId, 0f);
            fb.SetColor(GlowColorId, Color.Lerp(c, Color.white, 0.35f));
            ring.SetPropertyBlock(fb);
        }

        TintBody();
    }

    /// <summary>Mild team tint on the locker body so red / blue read at a glance (MaterialPropertyBlock: no material instances).</summary>
    void TintBody()
    {
        Color t = Color.Lerp(Color.white, TeamColor, BodyTint); t.a = 1f;
        var block = new MaterialPropertyBlock();
        foreach (var r in GetComponentsInChildren<Renderer>(true))
        {
            if (r.gameObject.name.StartsWith("Locker")) continue;   // the runtime ring / glow quads
            r.GetPropertyBlock(block);
            block.SetColor(ColorId, t);
            block.SetColor(ColorDimId, t * 0.62f);
            r.SetPropertyBlock(block);
        }
    }

    void OnEnable() { all.Add(this); }

    void OnDisable()
    {
        all.Remove(this);
        if (all.Count == 0) FootRing.ResupplyProgress = -1f;   // never leave a stale arc on the next map
    }

    /// <summary>Where a character should stand to be resupplied: just in front of the doors, inside range.</summary>
    public Vector3 StandPoint => transform.position + transform.forward * (range * 0.6f);

    /// <summary>The team's nearest locker to pos, or null (BotResupply retreats to it).</summary>
    public static ResupplyLocker Nearest(Team team, Vector3 pos)
    {
        ResupplyLocker best = null;
        float bestD = float.MaxValue;
        for (int i = 0; i < all.Count; i++)
        {
            if (all[i].team != team) continue;
            Vector3 d = all[i].transform.position - pos; d.y = 0f;
            float m = d.sqrMagnitude;
            if (m < bestD) { bestD = m; best = all[i]; }
        }
        return best;
    }

    /// <summary>Everything the locker refills, so standing at it when complete does not re-channel.</summary>
    public static bool Needs(TF2Player p)
    {
        var hm = p.healthManager;
        if (hm != null && hm.currentHealth < hm.maxHealth) return true;
        var weapons = Weapons(p);
        if (weapons != null)
            foreach (var wp in weapons)
            {
                if (wp is Gun g && g.weaponConfig != null)
                {
                    var st = g.weaponConfig.weaponStats;
                    if (st.inventorySize > 0 && g.inventory < st.inventorySize) return true;
                    if (g.bulletInClip < st.clipSize) return true;
                }
                else if (wp is Wrench w && w.exp < 200) return true;
            }
        if (p.tF2Class == TF2Class.spy)
        {
            var watch = p.GetComponentInChildren<InvisWatch>(true);
            if (watch != null && watch.Charge < watch.maxEXP - 0.5f) return true;
        }
        return false;
    }

    public static Dictionary<WeaponType, Weapon>.ValueCollection Weapons(TF2Player p)
    {
        if (p.isMainPlayer && p.FPSPlayer != null) return p.FPSPlayer.weaponSlots.Values;
        if (p.remotePlayer != null) return p.remotePlayer.weaponSlots.Values;
        return null;
    }

    /// <summary>100% health, ammo (clip + reserve), metal, cloak. Call on the character's owner only.</summary>
    void Resupply(TF2Player p)
    {
        if (p.healthManager != null) p.healthManager.Buff(1f);
        var weapons = Weapons(p);
        if (weapons != null)
            foreach (var wp in weapons)
            {
                if (wp is Gun g) g.Buff(1f, true);                                        // reserve AND clip to full
                else if (wp is Wrench w && w.exp < 200) w.OnBuff((200f - w.exp) / 200f);  // metal exactly to 200
            }
        if (p.tF2Class == TF2Class.spy)
        {
            if (p.isMainPlayer && UISpyHUD.instance != null)
            {
                UISpyHUD.instance.BuffWatch(1f);   // also refreshes the HUD bar
            }
            else
            {
                var watch = p.GetComponentInChildren<InvisWatch>(true);
                if (watch != null) watch.Buff(1f);
            }
        }

        Vector3 at = p.transform.position;
        BrawlFx.Heal(at);
        BrawlFx.Burst(at + Vector3.up * 0.7f, TeamColor, Color.white, 10, 3.5f);
        // the locker celebrates too: burst at the open doors + its ground ring flashes (fxUntil in the ring block)
        BrawlFx.Burst(transform.position + transform.forward * 0.5f + Vector3.up * 0.8f, TeamColor, Color.white, 8, 3f);
        fxUntil = Time.time + 0.9f;
        if (audioSrc != null && doneClip != null) { audioSrc.pitch = 1f; audioSrc.PlayOneShot(doneClip, 0.9f); }
    }

    bool InRange(TF2Player p, float extra = 0f)
    {
        Vector3 d = p.transform.position - transform.position;
        float up = d.y; d.y = 0f;
        float r = range + extra;
        return d.sqrMagnitude <= r * r && up > -1f && up < 2f;
    }

    void Update()
    {
        // doors: open while any living character of this team is in range, on every client
        bool anyIn = false;
        foreach (var p in MapMechanics.Characters())
        {
            if (p.team != team || !MapMechanics.Alive(p)) continue;
            if (InRange(p, DoorRange + (open ? 0.35f : 0f))) { anyIn = true; break; }
        }
        if (anyIn != open && Time.time - openSince > 0.3f)
        {
            open = anyIn;
            openSince = Time.time;
            if (animator != null)
            {
                animator.ResetTrigger(open ? "Close" : "Open");
                animator.SetTrigger(open ? "Open" : "Close");
            }
            var clip = open ? openClip : closeClip;
            if (audioSrc != null && clip != null) { audioSrc.pitch = open ? 1f : ClosePitch; audioSrc.PlayOneShot(clip, 0.8f); }
        }

        // channel + resupply: only characters this client owns, only while the match runs
        bool running = MapMechanics.Running;
        float mainProgress = -1f;
        foreach (var p in MapMechanics.Characters())
        {
            if (p.team != team || p.photonView == null || !p.photonView.IsMine) continue;
            int id = p.photonView.ViewID;
            bool charging = running && MapMechanics.Alive(p) && InRange(p) && Needs(p);
            if (!charging)
            {
                if (channel.ContainsKey(id)) channel.Remove(id);
                continue;
            }
            channel.TryGetValue(id, out float t);
            t += Time.deltaTime;
            if (t >= requireSeconds)
            {
                Resupply(p);
                t = 0f;   // full now, so Needs() turns false; it recharges only when something is missing again
            }
            channel[id] = t;
            if (p.isMainPlayer) mainProgress = Mathf.Clamp01(t / requireSeconds);

            // soft team-coloured motes drifting up at the character while channelling
            if (Time.time >= nextMote)
            {
                nextMote = Time.time + 0.22f;
                Vector3 at = p.transform.position + new Vector3(Random.Range(-0.3f, 0.3f), 0.25f, Random.Range(-0.3f, 0.3f));
                BrawlFx.Mote(at, Color.Lerp(TeamColor, Color.white, 0.4f));
            }
        }
        // entries of characters that despawned
        if (channel.Count > 0)
        {
            drop.Clear();
            foreach (var kv in channel) if (PhotonViewAlive(kv.Key)) continue; else drop.Add(kv.Key);
            for (int i = 0; i < drop.Count; i++) channel.Remove(drop[i]);
        }

        // one locker drives the local player's foot-ring arc (the max over all lockers; -1 when none channels him)
        if (all.Count > 0 && all[0] == this)
        {
            float best = -1f;
            var viewer = ArenaManager.Instance != null ? ArenaManager.Instance.mainPlayer : null;
            if (viewer != null && viewer.photonView != null)
            {
                int vid = viewer.photonView.ViewID;
                for (int i = 0; i < all.Count; i++)
                    if (all[i].channel.TryGetValue(vid, out float t) && all[i].InRange(viewer))
                        best = Mathf.Max(best, Mathf.Clamp01(t / all[i].requireSeconds));
            }
            FootRing.ResupplyProgress = best;
            mainProgress = best;
        }

        // ground ring: the channel arc = the local player's progress at THIS locker, the rim breathes while
        // the doors are open, and the whole ring glows briefly right after a finished resupply (fxUntil)
        if (ring != null)
        {
            float prog = -1f;
            var viewer = ArenaManager.Instance != null ? ArenaManager.Instance.mainPlayer : null;
            if (viewer != null && viewer.photonView != null && viewer.team == team &&
                channel.TryGetValue(viewer.photonView.ViewID, out float vt) && InRange(viewer))
                prog = Mathf.Clamp01(vt / requireSeconds);
            bool flash = Time.time < fxUntil;
            ring.GetPropertyBlock(mpb);
            mpb.SetFloat(ProgressId, flash ? -1f : prog);
            mpb.SetFloat(GlowId, flash ? 1f : 0f);
            mpb.SetFloat(RimAlphaId, flash ? 1f : open ? 0.8f + 0.2f * Mathf.Sin(Time.time * 7f) : 0.92f);
            ring.SetPropertyBlock(mpb);
        }
    }

    static bool PhotonViewAlive(int viewId) => Photon.Pun.PhotonView.Find(viewId) != null;

#if UNITY_EDITOR
    void OnDrawGizmosSelected()
    {
        Gizmos.color = team == Team.blue ? new Color(0.3f, 0.6f, 1f, 0.8f) : new Color(1f, 0.3f, 0.3f, 0.8f);
        Gizmos.DrawWireSphere(transform.position, range);
    }
#endif
}
