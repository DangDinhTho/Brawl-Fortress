using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditorInternal;
using UnityEngine;

/// <summary>
/// Toy (chibi) bosses (the Hale, 30 Nov 2026). A boss is a Humanoid character: its clips come from several rigs and Unity
/// retargets them through the avatar, so nothing is baked (unlike the nine classes, ToyNightRun / BuildRig). The toy body
/// is exported from Blender as an FBX (mesh skinned to ToyRig, the old bone names, toy proportions: Tools/CharArt,
/// guide "Toy Hale"), imported as Humanoid with the OLD avatar's bone mapping, then put into a copy of the old boss
/// prefab in place of the old body and skeleton: every reference to an old bone is moved to the bone of the same name,
/// the ragdoll pieces are copied over and refitted to the toy body. One mesh (30k triangles), no LOD: a boss is only
/// seen in matches.
/// </summary>
public static class ToyBossBuilder
{
    const string OutDir = "Assets/Art/Characters/ToyDemo";

    [MenuItem("Tools/Characters/Build Toy Hale Boss")]
    public static void BuildHaleMenu() => Debug.Log(BuildHale());

    public static string BuildHale() =>
        Build(OutDir + "/Hale/ToyHale.fbx", "Assets/Resources/Characters/Boss/Boss_Hale.prefab", OutDir + "/Boss_Hale_Toy.prefab", "ToyNHale");

    [MenuItem("Tools/Characters/Build Toy Yeti Boss")]
    public static void BuildYetiMenu() => Debug.Log(BuildYeti());

    public static string BuildYeti() =>
        Build(OutDir + "/Yeti/ToyYeti.fbx", "Assets/Resources/Characters/Boss/Boss_Yeti.prefab", OutDir + "/Boss_Yeti_Toy.prefab", "ToyNYeti");

    /// <summary>The boss's materials (red / blue: the same Meshy texture, a boss has no team colour), made the first
    /// time from the Hale's (FlatKit outline), the textures imported with the Hale texture's settings.</summary>
    static Material BossMaterial(string textureName, string team)
    {
        string matPath = OutDir + "/" + textureName + "_" + team + ".mat";
        var mat = AssetDatabase.LoadAssetAtPath<Material>(matPath);
        if (mat != null) return mat;
        string texPath = OutDir + "/" + textureName + "_" + team + ".png";
        var imp = (TextureImporter)AssetImporter.GetAtPath(texPath);
        var tmplImp = (TextureImporter)AssetImporter.GetAtPath(OutDir + "/ToyNHale_red.png");
        if (imp == null) return null;
        if (tmplImp != null)
        {
            var s = new TextureImporterSettings(); tmplImp.ReadTextureSettings(s); imp.SetTextureSettings(s);
            imp.maxTextureSize = tmplImp.maxTextureSize;
            foreach (string p in new[] { "Android", "iPhone", "Standalone" })
                imp.SetPlatformTextureSettings(tmplImp.GetPlatformTextureSettings(p));
            imp.SaveAndReimport();
        }
        var template = AssetDatabase.LoadAssetAtPath<Material>(OutDir + "/ToyNHale_red.mat");
        mat = new Material(template) { name = textureName + "_" + team };
        mat.SetTexture("_MainTex", AssetDatabase.LoadAssetAtPath<Texture2D>(texPath));
        AssetDatabase.CreateAsset(mat, matPath);
        return mat;
    }

    /// <summary>Generic import of the toy FBX (no avatar): mesh, bind poses and skeleton as Blender made them. A Humanoid
    /// IMPORT was tried: the importer rescales the avatar's skeleton by the FBX's units (x45) and the hips flew 28 m up;
    /// the avatar is built in Build from the saved prefab instead.</summary>
    public static string SetupImport(string fbxPath)
    {
        var imp = (ModelImporter)AssetImporter.GetAtPath(fbxPath);
        imp.materialImportMode = ModelImporterMaterialImportMode.None;
        imp.importAnimation = false;
        imp.isReadable = false;
        imp.animationType = ModelImporterAnimationType.Generic;
        imp.avatarSetup = ModelImporterAvatarSetup.NoAvatar;
        imp.humanDescription = new HumanDescription();
        imp.SaveAndReimport();
        return "generic import";
    }

    /// <summary>A Humanoid avatar on the prefab's skeleton as it stands (the source avatar's bone mapping and limits; the
    /// root entry identity). Built on the SAVED prefab: one built in the prefab contents being assembled stood the
    /// character on his back once loaded.</summary>
    static string BuildAvatar(GameObject root, Avatar source, string assetPath)
    {
        HumanDescription hd = source.humanDescription;
        // the avatar's reference pose must be the source's T-pose: the toy stands in an A-pose (arms 50 deg down), and
        // taken as is every clip played the arms 50 deg too low (no guard, punches at the belt). The limbs are turned
        // into the source avatar's directions for the skeleton entries, then put back (the prefab keeps its rest pose).
        var rest = root.GetComponentsInChildren<Transform>(true).ToDictionary(t => t, t => t.localRotation);
        string posed = PoseLikeSource(root, source);
        var skeleton = new List<SkeletonBone>();
        foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
        {
            bool isRoot = t == root.transform;
            skeleton.Add(new SkeletonBone { name = t.name, position = isRoot ? Vector3.zero : t.localPosition, rotation = isRoot ? Quaternion.identity : t.localRotation, scale = isRoot ? Vector3.one : t.localScale });
        }
        var names = new HashSet<string>(skeleton.Select(x => x.name));
        hd.human = hd.human.Where(h => names.Contains(h.boneName)).ToArray();
        hd.skeleton = skeleton.ToArray();
        var avatar = AvatarBuilder.BuildHumanAvatar(root, hd);
        foreach (var kv in rest) kv.Key.localRotation = kv.Value;
        if (avatar == null || !avatar.isValid || !avatar.isHuman) return "avatar NOT valid";
        string path = AssetDatabase.GenerateUniqueAssetPath(assetPath);
        avatar.name = Path.GetFileNameWithoutExtension(path);
        AssetDatabase.CreateAsset(avatar, path);
        root.GetComponent<Animator>().avatar = avatar;
        return "avatar " + avatar.name + ", " + hd.human.Length + " human bones, " + posed;
    }

    static readonly string[][] LimbChains =
    {
        new[] { "LeftShoulder", "LeftUpperArm", "LeftLowerArm", "LeftHand", "Left Middle Proximal" },
        new[] { "RightShoulder", "RightUpperArm", "RightLowerArm", "RightHand", "Right Middle Proximal" },
        new[] { "LeftUpperLeg", "LeftLowerLeg", "LeftFoot", "LeftToes" },
        new[] { "RightUpperLeg", "RightLowerLeg", "RightFoot", "RightToes" },
    };

    /// <summary>Turns the toy's limb bones (parents first) so each points where the source avatar's T-pose points it
    /// (the source FBX with the avatar's skeleton entries applied); directions compared in a body frame (hips -> head up,
    /// left -> right leg across), so the two roots may face any way.</summary>
    static string PoseLikeSource(GameObject root, Avatar source)
    {
        HumanDescription hd = source.humanDescription;
        var map = new Dictionary<string, string>();
        foreach (var h in hd.human) map[h.humanName] = h.boneName;
        var toy = root.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
        var srcModel = (GameObject)Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GetAssetPath(source)));
        srcModel.hideFlags = HideFlags.HideAndDontSave;
        try
        {
            var src = srcModel.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            foreach (var sb in hd.skeleton.Skip(1))
                if (src.TryGetValue(sb.name, out Transform t)) { t.localPosition = sb.position; t.localRotation = sb.rotation; t.localScale = sb.scale; }
            Transform S(string human) => map.TryGetValue(human, out string b) && src.TryGetValue(b, out Transform t) ? t : null;
            Transform T(string human) => map.TryGetValue(human, out string b) && toy.TryGetValue(b, out Transform t) ? t : null;

            Quaternion Frame(System.Func<string, Transform> f)
            {
                Vector3 across = f("RightUpperLeg").position - f("LeftUpperLeg").position;
                Vector3 up = f("Head").position - f("Hips").position;
                Vector3 fwd = Vector3.Cross(across, up);
                return Quaternion.LookRotation(fwd, up);
            }
            int turned = 0; float maxAngle = 0;
            foreach (var chain in LimbChains)
                for (int i = 0; i + 1 < chain.Length; i++)
                {
                    Transform ta = T(chain[i]), tb = T(chain[i + 1]), sa = S(chain[i]), sb = S(chain[i + 1]);
                    if (ta == null || tb == null || sa == null || sb == null) continue;
                    // frames re-read every step: turning a leg bone does not move the hips / head
                    Quaternion toSrc = Frame(T) * Quaternion.Inverse(Frame(S));
                    Vector3 want = toSrc * (sb.position - sa.position);
                    Vector3 have = tb.position - ta.position;
                    var q = Quaternion.FromToRotation(have, want);
                    maxAngle = Mathf.Max(maxAngle, Quaternion.Angle(Quaternion.identity, q));
                    ta.rotation = q * ta.rotation;
                    turned++;
                }
            return $"T-pose: {turned} bones turned (max {maxAngle:F0} deg)";
        }
        finally { Object.DestroyImmediate(srcModel); }
    }

    public static string Build(string fbxPath, string sourcePrefab, string outPrefab, string textureName)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        if (EditorApplication.isPlaying) return "playing";
        var sourceAvatar = AssetDatabase.LoadAssetAtPath<GameObject>(sourcePrefab).GetComponent<Animator>().avatar;
        string log = SetupImport(fbxPath);
        var fbx = AssetDatabase.LoadAssetAtPath<GameObject>(fbxPath);

        var root = PrefabUtility.LoadPrefabContents(sourcePrefab);
        var model = (GameObject)Object.Instantiate(fbx);
        try
        {
            var oldRenderers = root.GetComponentsInChildren<SkinnedMeshRenderer>(true).ToList();
            Transform oldSkeleton = oldRenderers[0].rootBone;
            while (oldSkeleton.parent != root.transform) oldSkeleton = oldSkeleton.parent;
            var oldBones = oldSkeleton.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());

            // the model's armature and body go under the boss root, as they sit under the model's root
            var newChildren = model.transform.Cast<Transform>().ToList();
            foreach (var c in newChildren) c.SetParent(root.transform, false);
            var body = root.GetComponentsInChildren<SkinnedMeshRenderer>(true).First(r => !oldRenderers.Contains(r));
            Transform newSkeleton = body.rootBone;
            while (newSkeleton.parent != root.transform) newSkeleton = newSkeleton.parent;
            var newBones = newSkeleton.GetComponentsInChildren<Transform>(true).GroupBy(t => t.name).ToDictionary(g => g.Key, g => g.First());
            // the skeleton roots have different names (saxton_body_skeleton / ToyRig): RemotePlayer.remoteBone points at it
            newBones[oldSkeleton.name] = newSkeleton;
            body.gameObject.name = "ToyBody";

            // ragdoll pieces: copied to the bone of the same name, joints connected again by name
            int copied = 0;
            foreach (var ob in oldBones.Values)
            {
                if (!newBones.TryGetValue(ob.name, out Transform nb)) continue;
                foreach (var comp in ob.GetComponents<Component>())
                {
                    if (!(comp is Collider || comp is Rigidbody)) continue;
                    ComponentUtility.CopyComponent(comp); ComponentUtility.PasteComponentAsNew(nb.gameObject); copied++;
                }
            }
            foreach (var ob in oldBones.Values)
            {
                if (!newBones.TryGetValue(ob.name, out Transform nb)) continue;
                foreach (var j in ob.GetComponents<CharacterJoint>())
                {
                    ComponentUtility.CopyComponent(j); ComponentUtility.PasteComponentAsNew(nb.gameObject);
                    var nj = nb.GetComponents<CharacterJoint>().Last();
                    nj.connectedBody = j.connectedBody != null && newBones.TryGetValue(j.connectedBody.name, out Transform cb) ? cb.GetComponent<Rigidbody>() : null;
                    copied++;
                }
            }

            // every serialized reference to an old bone (or a component on one) -> the new bone of the same name
            int remapped = 0;
            var oldSet = new HashSet<Transform>(oldBones.Values);
            foreach (var comp in root.GetComponentsInChildren<Component>(true))
            {
                if (comp == null || comp is Transform || oldSet.Contains(comp.transform)) continue;
                var so = new SerializedObject(comp); var it = so.GetIterator(); bool changed = false;
                while (it.Next(true))
                {
                    if (it.propertyType != SerializedPropertyType.ObjectReference || it.objectReferenceValue == null) continue;
                    Object o = it.objectReferenceValue;
                    Transform ot = o is Transform tt ? tt : o is GameObject g ? g.transform : o is Component cc ? cc.transform : null;
                    if (ot == null || !oldSet.Contains(ot) || !newBones.TryGetValue(ot.name, out Transform nt)) continue;
                    Object repl = o is Transform ? (Object)nt : o is GameObject ? nt.gameObject : (Object)nt.GetComponent(o.GetType());
                    if (repl == null) continue;
                    it.objectReferenceValue = repl; changed = true; remapped++;
                }
                if (changed) so.ApplyModifiedPropertiesWithoutUndo();
            }

            // the old body and skeleton go
            foreach (var r in oldRenderers) Object.DestroyImmediate(r.gameObject);
            Object.DestroyImmediate(oldSkeleton.gameObject);

            // materials (one texture: a boss has no team colours) and team colour component
            var red = BossMaterial(textureName, "red");
            var blue = BossMaterial(textureName, "blue");
            body.sharedMaterials = new[] { red };
            body.updateWhenOffscreen = true;
            var mdc = body.GetComponent<MeshDynamicColor>() ?? body.gameObject.AddComponent<MeshDynamicColor>();
            mdc.skinMesh = body; mdc.redMats = new[] { red }; mdc.blueMats = new[] { blue ?? red };
            var rp = root.GetComponent<RemotePlayer>();
            if (rp != null && rp.bodyElements != null) for (int i = 0; i < rp.bodyElements.Length; i++) rp.bodyElements[i].lods = new GameObject[0];

            string ragdoll = ToyCharacterBuilder.FitRagdoll(root, new List<SkinnedMeshRenderer> { body });
            PrefabUtility.SaveAsPrefabAsset(root, outPrefab);
            AssetDatabase.SaveAssets();
            int verts = body.sharedMesh.vertexCount;
            // the avatar, on the saved prefab; older avatars of this boss are deleted
            string avatarPath = Path.Combine(Path.GetDirectoryName(outPrefab), Path.GetFileNameWithoutExtension(outPrefab) + "_Avatar.asset").Replace("\\", "/");
            var saved = PrefabUtility.LoadPrefabContents(outPrefab);
            string avatarLog;
            try
            {
                avatarLog = BuildAvatar(saved, sourceAvatar, avatarPath);
                PrefabUtility.SaveAsPrefabAsset(saved, outPrefab);
                AssetDatabase.SaveAssets();
            }
            finally { PrefabUtility.UnloadPrefabContents(saved); }
            var keepAvatar = AssetDatabase.LoadAssetAtPath<GameObject>(outPrefab).GetComponent<Animator>().avatar;
            string keep = keepAvatar != null ? AssetDatabase.GetAssetPath(keepAvatar) : "";
            string stem = Path.GetFileNameWithoutExtension(outPrefab) + "_Avatar";
            foreach (string guid in AssetDatabase.FindAssets(stem, new[] { Path.GetDirectoryName(outPrefab).Replace("\\", "/") }))
            {
                string ap = AssetDatabase.GUIDToAssetPath(guid);
                if (ap != keep && Path.GetFileName(ap).StartsWith(stem)) AssetDatabase.DeleteAsset(ap);
            }
            return $"{log} | built {outPrefab}: {verts} verts, ragdoll parts copied {copied}, references moved {remapped}, {avatarLog} | {ragdoll}";
        }
        finally
        {
            Object.DestroyImmediate(model);
            PrefabUtility.UnloadPrefabContents(root);
        }
    }
}
