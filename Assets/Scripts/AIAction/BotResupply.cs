using UnityEngine;

/// <summary>
/// Bot retreat-to-resupply (Tho, 5 Dec 2026): when a bot falls under LowFraction of health OR of a gun's total ammo
/// (clip + reserve), it rolls ONCE per low episode and with RetreatChance runs to its team's nearest ResupplyLocker
/// (StandPoint, in front of the doors) and stands there until the locker has refilled it (Needs false), it dies, or
/// GiveUpSeconds pass. Not 100% on purpose; a failed roll holds until the bot is back above the threshold (a heal,
/// a resupply or a respawn starts a new episode). Added at runtime by FindRandomTarget, so it only steers the normal
/// patrol: an enemy in sight still takes priority (the tree's hasEnemy branch), and mode tasks (flag, cart, Koth)
/// are untouched. Runs only on the client that owns the bot (the master), like the rest of the behaviour tree.
/// </summary>
public class BotResupply : MonoBehaviour
{
    /// <summary>Below this share of max health / max ammo the bot counts as low.</summary>
    public static float LowFraction = 0.2f;
    /// <summary>Chance to actually retreat, rolled once per low episode.</summary>
    public static float RetreatChance = 0.4f;
    /// <summary>A retreat that has not finished after this long is abandoned (locker blocked, path broken...).</summary>
    public static float GiveUpSeconds = 20f;

    BotController bc;
    bool rolled;        // this low episode has had its roll
    bool retreating;
    float retreatSince;
    ResupplyLocker target;

    void Awake()
    {
        bc = GetComponentInParent<BotController>();
        if (bc == null) bc = GetComponentInChildren<BotController>();
    }

    /// <summary>The point to walk to instead of a patrol point, while a retreat is on.</summary>
    public bool TryGetRetreatPoint(out Vector3 point)
    {
        point = default;
        var p = bc != null ? bc.bot : null;
        if (p == null || !MapMechanics.Running || !MapMechanics.Alive(p))
        {
            retreating = false;
            rolled = false;   // death / match end starts a fresh episode
            return false;
        }

        if (retreating)
        {
            if (target == null || !ResupplyLocker.Needs(p) || Time.time - retreatSince > GiveUpSeconds)
            {
                retreating = false;   // rolled stays true: no second roll until back above the threshold
                return false;
            }
            point = target.StandPoint;
            return true;
        }

        if (!Low(p)) { rolled = false; return false; }
        if (rolled) return false;
        rolled = true;
        if (Random.value > RetreatChance) return false;
        target = ResupplyLocker.Nearest(p.team, transform.position);
        if (target == null) return false;
        retreating = true;
        retreatSince = Time.time;
        point = target.StandPoint;
        return true;
    }

    static bool Low(TF2Player p)
    {
        var hm = p.healthManager;
        if (hm != null && hm.maxHealth > 0 && hm.currentHealth / (float)hm.maxHealth < LowFraction) return true;
        var weapons = ResupplyLocker.Weapons(p);
        if (weapons != null)
            foreach (var wp in weapons)
                if (wp is Gun g && g.weaponConfig != null)
                {
                    var st = g.weaponConfig.weaponStats;
                    if (st.inventorySize > 0 &&
                        (g.bulletInClip + g.inventory) / (float)(st.clipSize + st.inventorySize) < LowFraction)
                        return true;
                }
        return false;
    }
}
