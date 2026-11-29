using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class SentryLevelController : MonoBehaviour
{
    public int level;
    public float interval = 0.2f;
    public Transform[] shotPoints;
    private bool firing;
    private DamageObject damageObject = new DamageObject();
    // per bullet (minigun 8-12 in Title Data weapon_stats; originally 30-40)
    private float minDamage = 8;
    private float maxDamage = 10;
    private SentryController sentryController;
    private BulletId _bulletId = BulletId.MinigunBullet;
    private int currentShotpoint = 0;
    public Animator animator;
    
    
    public Transform rocketShotpoint;
    public float intervalRocket = 5f;
    private float rocketMinDamage = 80;
    private float rocketMaxDamage = 100;

    public int clipSize = 50;
    public int bulletRemain;

    private void Awake()
    {
        sentryController = GetComponentInParent<SentryController>();
        
    }

    private void Start()
    {
        StartCoroutine(InitLate());
        bulletRemain = clipSize;
        StartCoroutine(WaitBuffBullet());
    }

    public bool CheckCanFire()
    {
        return bulletRemain > 0;
    }

    IEnumerator InitLate()
    {
        yield return new WaitForSeconds(0.2f);
        damageObject = new DamageObject()
        {
            team = sentryController.team,
            ownerId = sentryController.owner.viewID,
            owner = sentryController.owner
        };
    }

    public void Buff(float chance)
    {

    }

    public void StartFire()
    {
        if(firing || bulletRemain <= 0) return;
        firing = true;
        StartCoroutine(Fire());
        //if (level == 3)
        //{
        //    StartCoroutine(RocketFire());
        //}
        animator.SetBool("Fire", true);
    }

    public void FinishFire()
    {
        firing = false;
        animator.SetBool("Fire", false);
    }

    IEnumerator Fire()
    {
        float nextTimeShot = 0;
        while (firing)
        {
            if (Time.time > nextTimeShot)
            {
                if (bulletRemain <= 0)
                {
                    sentryController.SyncFire(false);
                    yield break;
                }
                damageObject.damage = UnityEngine.Random.Range(minDamage, maxDamage);
                damageObject.isOwner = sentryController.photonView.IsMine;
                Transform sp = shotPoints[currentShotpoint];
                Quaternion shotRot = ShotRotation(sp);
                PoolingEntry currentBullet = ObjectPooling.Instance.Instantiate(_bulletId.ToString(),
                    sp.position, shotRot, shotRot * Vector3.forward, damageObject);
                currentShotpoint = currentShotpoint >= shotPoints.Length - 1 ? 0 : currentShotpoint + 1;
                nextTimeShot = Time.time + interval;
                sentryController.audioSource.PlayOneShot(sentryController.sentryShootSound);
                bulletRemain--;
            }

            yield return null;
        }
    }
    

    // The model only turns about Y (SentryLookAt.yawOnly) and keeps its barrel level, so the shot takes the pitch
    // towards the tracked target (SentryController.target, synced by PhotonTransformView) itself: a target standing
    // higher or lower is still hit. Yaw stays the barrel's; pitch clamped to +-maxShotPitch.
    public float maxShotPitch = 45f;

    Quaternion ShotRotation(Transform sp)
    {
        if (sentryController == null || sentryController.target == null) return sp.rotation;
        Vector3 fwd = sp.forward;
        Vector3 flat = new Vector3(fwd.x, 0, fwd.z);
        if (flat.sqrMagnitude < 1e-4f) return sp.rotation;
        flat.Normalize();
        Vector3 toTarget = sentryController.target.position - sp.position;
        float horizontal = new Vector3(toTarget.x, 0, toTarget.z).magnitude;
        if (horizontal < 0.3f) return sp.rotation;
        float pitch = Mathf.Clamp(Mathf.Atan2(toTarget.y, horizontal) * Mathf.Rad2Deg, -maxShotPitch, maxShotPitch);
        Vector3 axis = Vector3.Cross(flat, Vector3.up); // rotating flat about this by +pitch tips it up
        return Quaternion.LookRotation(Quaternion.AngleAxis(pitch, axis) * flat, Vector3.up);
    }

    IEnumerator WaitBuffBullet()
    {
        int buff = (int)(clipSize / 15f);
        while (gameObject.activeInHierarchy)
        {
            yield return new WaitForSeconds(1);
            
            if (!firing && bulletRemain < clipSize)
            {
                if (bulletRemain <= 0)
                {
                    yield return new WaitForSeconds(5);
                }
                bulletRemain += buff;
                if (bulletRemain > clipSize) bulletRemain = clipSize;
            }
        }
    }
    
    IEnumerator RocketFire()
    {
        float nextTimeShot = 0;
        while (firing)
        {
            if (Time.time > nextTimeShot)
            {
                damageObject.damage = UnityEngine.Random.Range(rocketMinDamage, rocketMaxDamage);
                damageObject.isOwner = sentryController.photonView.IsMine;
                Quaternion shotRot = ShotRotation(rocketShotpoint);
                PoolingEntry currentBullet = ObjectPooling.Instance.Instantiate(BulletId.SentryRocket.ToString(),
                    rocketShotpoint.position, shotRot, shotRot * Vector3.forward, damageObject);
                nextTimeShot = Time.time + intervalRocket;
            }

            yield return null;
        }
    }
}
