using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Forts maps: the shallow creek across the middle of the map. Wading through it slows whoever is in it (players, bots,
/// robots, zombies, bosses) to <see cref="speedFactor"/>; on the plank footbridges (<see cref="dryAreas"/>, set by the
/// builder; not by height: the NavMesh over the water lies ~0.17 m up, as high as the bridge deck at 0.2 m, so bots in
/// the water would have counted as on a bridge) you are not slowed. Like the Swamp bog puddles: every client only slows
/// what it moves, the local player through <see cref="TerrainSpeed.FactorAt"/> (PlayerFPSController), NavMesh agents
/// through a <see cref="TerrainSpeedAgent"/>. No network message: the creek is part of the map scene.
/// Placed by the map builder (BrawlMapBuilder.PlaceCreek); the prefab is made by FortsThemeSetup (a strip mesh along the
/// local X axis with wobbly banks, BrawlFortress/Creek), not scaled.
/// </summary>
public class CreekWater : MonoBehaviour
{
    [Range(0.1f, 1f)] public float speedFactor = 0.7f;
    [Tooltip("Half the length of the slow area along local X, metres")]
    public float halfLength = 20f;
    [Tooltip("Half the width of the slow area along local Z, metres (a little inside the wobbly banks)")]
    public float halfWidth = 1.7f;
    [Tooltip("Dry areas over the water (the bridges), in local X / Z: x, y = the local x / z of a corner, width / height = size")]
    public Rect[] dryAreas = new Rect[0];

    static readonly List<CreekWater> all = new List<CreekWater>();

    void OnEnable() { all.Add(this); }
    void OnDisable() { all.Remove(this); }

    bool Contains(Vector3 p)
    {
        Vector3 l = transform.InverseTransformPoint(p);
        float dy = p.y - transform.position.y;
        if (dy < -1f || dy > 1.2f || Mathf.Abs(l.x) >= halfLength || Mathf.Abs(l.z) >= halfWidth) return false;   // out of it, or jumping over it
        var q = new Vector2(l.x, l.z);
        for (int i = 0; i < dryAreas.Length; i++) if (dryAreas[i].Contains(q)) return false;
        return true;
    }

    /// <summary>Speed multiplier at a character's feet: 1 out of the water.</summary>
    public static float SpeedFactorAt(Vector3 p)
    {
        float f = 1f;
        for (int i = 0; i < all.Count; i++)
            if (all[i].Contains(p)) f = Mathf.Min(f, all[i].speedFactor);
        return f;
    }

    /// <summary>Feet in the water (splashes).</summary>
    public static bool IsInside(Vector3 p)
    {
        for (int i = 0; i < all.Count; i++) if (all[i].Contains(p)) return true;
        return false;
    }

    void Update()
    {
        // bots spawn and respawn during the match: give them the terrain speed
        if (all.Count > 0 && all[0] == this) TerrainSpeed.EnsureAgents();
    }

#if UNITY_EDITOR
    void OnDrawGizmosSelected()
    {
        Gizmos.color = new Color(0.2f, 0.6f, 1f, 0.7f);
        Gizmos.matrix = transform.localToWorldMatrix;
        Gizmos.DrawWireCube(Vector3.zero, new Vector3(halfLength * 2f, 0.2f, halfWidth * 2f));
    }
#endif
}
