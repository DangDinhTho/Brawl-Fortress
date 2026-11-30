using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;

public class AlignBones : MonoBehaviour
{
    public Transform m_bone;
    //[SerializeField]
    Transform[] bones;
    Transform[] ownBones;
    
   // public SkinnedMeshRenderer mesh;
    public bool needTurnOff;
    public List<string> ignorBones = new List<string>() { "Shotpoint", "ShotPoint" };
    [Tooltip("Toy characters only: this item's size on top of ToyProportions.weaponScale (which fits the guns). The Engineer's tool box carried on the shoulder is 0.62: at the guns' 2.3 it was bigger than his head.")]
    public float toyScale = 1f;

    Dictionary<Transform, Transform> equalBones = new Dictionary<Transform, Transform>();
    // Start is called before the first frame update

    //private void Awake()
    //{
    //    if (mesh != null)
    //        reds = mesh.materials;
    //}

    //public void SetTeam(int team)
    //{
    //    if (mesh == null) return;
    //    if (team == 1 && mesh != null && blues != null && blues.Length > 0)
    //    {
    //        mesh.materials = blues;
    //    }
    //    else if (team == 0 && mesh != null && reds != null && reds.Length > 0)
    //    {
    //        mesh.materials = reds;
    //    }
    //}

    /// <param name="fitToToy">a workshop cosmetic (not a weapon): on a toy character its bones are moved / scaled from the
    /// old body's shape onto the toy body's (ToyCharacterSet.itemFit), else it sinks inside the toy's big head and limbs</param>
    public void Setup(Transform copyFromRootBone, bool fitToToy = false)
    {
        //SetTeam(team);

        bones = copyFromRootBone.GetComponentsInChildren<Transform>();
        ownBones = m_bone.transform.GetComponentsInChildren<Transform>();
        // toy characters scale their bones every frame (ToyProportions): an item bone only inherits that scale,
        // copying it as well would apply it twice (and only when the item is equipped after the first frame)
        bool toy = copyFromRootBone.GetComponentInParent<ToyProportions>() != null;
        ToyCharacterSet.Entry toyEntry = default;
        bool fitItem = toy && fitToToy && ToyCharacterSet.Instance != null && ToyCharacterSet.Instance.TryGetBySkeleton(copyFromRootBone.name, out toyEntry);
        ToyCharacterSet.BoneFit[] fit = fitItem ? toyEntry.itemFit : null;
        Dictionary<string, string> bindParents = null;
        if (fitItem)
        {
            bindParents = new Dictionary<string, string>();
            foreach (Transform t in ownBones) bindParents[t.name] = t.parent != null ? t.parent.name : null;
        }
        foreach (Transform t in ownBones)
        {
            Transform found = FindInArray(t.gameObject.name);
            if (found)
            {
                //equalBones.Add(t, found);
                //t.transform.position = found.position;
                //t.transform.rotation = found.rotation;
                //ownBonesHasControl.Add(t);
                t.parent = found;
                t.localPosition = Vector3.zero;
                t.localRotation = Quaternion.Euler(0, 0, 0);
                t.localScale = toy ? Vector3.one * toyScale : found.transform.localScale;
                if (fit != null)
                    foreach (var f in fit)
                        if (f.bone == found.name) { t.localPosition = f.offset; t.localScale = f.scale * toyScale; break; }
            }
        }
        if (fitItem)
            ToyItemFitter.Fit(GetComponentsInChildren<SkinnedMeshRenderer>(true), copyFromRootBone, toyEntry, toyScale, bindParents);
        //gameObject.SetActive(true);

    }
    void Start()
    {

    }

    Transform FindInArray(string name)
    {
        foreach (Transform t in bones)
        {
            if (ignorBones.Contains(name)) continue;
            if (t.gameObject.name == name)
                return t;
        }
        return null;
    }

    // Update is called once per frame
    //void LateUpdate()
    //{
    //    //if (character != null && character.tPSLookAt.enabled && !character.death) return;

    //    FollowBone();
    //}

    //public void FollowBone()
    //{
    //    foreach (Transform t in ownBonesHasControl)
    //    {
    //        t.position = equalBones[t].position;
    //        t.rotation = equalBones[t].rotation;
    //    }
    //}

    private void OnDestroy()
    {
        foreach (var bone in ownBones)
        {
            Destroy(bone.gameObject);
        }
    }
}
