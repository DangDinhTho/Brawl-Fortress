using System.Collections;
using System.Collections.Generic;
using Photon.Pun;
using UnityEngine;

public class TankBomb : MonoBehaviour
{
    public Team team = Team.blue;
    public CoasterfollowerAdv coasterfollowerAdv;
    public TankBombNetwork tankBombNetwork;
    public HealthBase tankHealth;
    public GameObject explosion;
    
    public Animator[] animators;
    public GameObject bomb;
    private bool deployed;
    public AudioClip explosionSound;
    public AudioClip deploySound;
    public AudioSource audioSource;
 
    
    // TankBomb is disabled in the scenes until the tank wave (no Start before it), Awake still runs at map load.
    void Awake()
    {
        ApplyConfigHealth();
        // Brawl-Stars-style team ellipse under the tank (FootRing needs a TF2Player)
        if (tankHealth != null && tankHealth.GetComponent<TankFootRing>() == null)
            tankHealth.gameObject.AddComponent<TankFootRing>().health = tankHealth;
    }

    // Start is called before the first frame update
    void Start()
    {
        //InitOnNonMaster();
    }

    /// <summary>Tank ride (s) the Title Data value is given for: ConfigManager.mvmTankHp is the health of a tank that
    /// needs RefRideSeconds to reach the bomb hole; each map scales it by its own ride time.</summary>
    public const float RefRideSeconds = 120f;

    /// <summary>Tank health = ConfigManager.mvmTankHp (Title Data "mvm_tank_hp", default 20000) x this map's ride time
    /// / RefRideSeconds, clamped to x0.5..2. The tracks run ~37-62 m at 0.4 m/s (93-155 s), so a fixed health made the
    /// short tracks hopeless and the long ones easy: per second of ride the red team needs the same damage on every map.
    /// Done at map load (TankBomb itself is disabled until the wave, Awake still runs) so the tank starts full; HealthBase
    /// .Init on the same object sets currentHealth = maxHealth too, whichever Awake runs first. Every client computes
    /// the same value from the same scene and Title Data; an old build in the same room keeps the scene's 30000.</summary>
    void ApplyConfigHealth()
    {
        if (tankHealth == null) return;
        float hp = ConfigManager.mvmTankHp;
        float ride = RideSeconds();
        if (ride > 0f) hp *= Mathf.Clamp(ride / RefRideSeconds, 0.5f, 2f);
        int value = Mathf.RoundToInt(Mathf.Clamp(hp, 1f, 1e8f));
        Debug.Log($"[TankBomb] ride {ride:0.0} s -> tank health {value} (mvm_tank_hp {ConfigManager.mvmTankHp})");
        if (value == tankHealth.maxHealth) return;
        tankHealth.maxHealth = value;
        tankHealth.currentHealth = value;
    }

    /// <summary>Seconds the tank needs from where it stands to the ManvsMachineManager target, along the Bezier sample
    /// points it follows, at CoasterfollowerAdv's pace (speedFactor m per physics step, x (maxHeight - y)^powFactor).
    /// 0 when it cannot be measured.</summary>
    float RideSeconds()
    {
        var mgr = ManvsMachineManager.instan != null ? ManvsMachineManager.instan
            : FindFirstObjectByType<ManvsMachineManager>(FindObjectsInactive.Include);
        if (mgr == null || mgr.target == null || coasterfollowerAdv == null || coasterfollowerAdv.fragments == null) return 0f;
        var pts = new List<Vector3>();
        foreach (var f in coasterfollowerAdv.fragments)
        {
            var bf = f ? f.GetComponent<BezierFragment>() : null;
            if (bf != null && bf.positions != null) pts.AddRange(bf.positions);
        }
        if (pts.Count < 2) return 0f;
        int Nearest(Vector3 p, int from)
        {
            int best = from; float bd = float.MaxValue;
            for (int i = from; i < pts.Count; i++) { float d = (pts[i] - p).sqrMagnitude; if (d < bd) { bd = d; best = i; } }
            return best;
        }
        Transform seat = coasterfollowerAdv.seatObject != null ? coasterfollowerAdv.seatObject : transform;
        int start = Nearest(seat.position, 0), end = Nearest(mgr.target.position, start);
        float length = 0f;
        for (int i = start; i < end; i++) length += Vector3.Distance(pts[i], pts[i + 1]);
        length = Mathf.Max(0f, length - 2f); // ManvsMachineManager deploys within 2 m of the target
        float step = coasterfollowerAdv.speedFactor * Mathf.Pow(Mathf.Max(0.01f, coasterfollowerAdv.maxHeight - seat.position.y), coasterfollowerAdv.powFactor);
        if (step <= 0f || Time.fixedDeltaTime <= 0f) return 0f;
        return length / (step / Time.fixedDeltaTime);
    }



    public void InitOnMaster()
    {
        coasterfollowerAdv.enabled = true;
        this.enabled = true;
        coasterfollowerAdv.canMove = true;
    }

    public void InitOnNonMaster()
    {
        coasterfollowerAdv.enabled = false;
        this.enabled = false;
        coasterfollowerAdv.canMove = false;
        
    }

    public void StartRun()
    {
        bomb.SetActive(false);
        for (int i = 0; i < animators.Length; i++)
        {
            animators[i].SetTrigger("Move");
        }
        audioSource.Play();
        tankHealth.OnDeath += OnDie;
    }

    public void Deploy()
    {
        coasterfollowerAdv.canMove = false;
        deployed = true;
        
        for (int i = 0; i < animators.Length; i++)
        {
            animators[i].SetTrigger("Deploy");
        }
        bomb.SetActive(true);
        audioSource.Stop();
        audioSource.PlayOneShot(deploySound);
        tankHealth.OnDeath -= OnDie;
    }

    public void OnDie()
    {
        ArenaManager.Instance.delayShowScoreBoardEndGame = 3;
        if (PhotonNetwork.IsMasterClient)
            ArenaNetworkManager.instan.EndGame(1, 0);
        audioSource.PlayOneShot(explosionSound, 0.75f);
        Instantiate(explosion, transform.position, Quaternion.identity);
        for(int i = 0; i < transform.childCount; i++)
        {
            transform.GetChild(i).gameObject.SetActive(false);
        }
        Debug.Log("Tank Destroyed");
    }
}
