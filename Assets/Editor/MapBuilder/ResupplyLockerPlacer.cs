using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// <summary>
/// Resupply lockers (Tho, 5 Dec 2026): heal / ammo cabinets at the corners of each team's end.
///  - Tools/Maps/Resupply Lockers/Setup Prefab: one-time upgrade of Assets/Prefabs/Props/ResupplyLocker/ResupplyLocker.prefab
///    (FlatKit materials from the Standard ones, body collider on the wall layer, NavMeshObstacle, AudioSource, the
///    ResupplyLocker script with its sounds). Re-runnable.
///  - Tools/Maps/Resupply Lockers/Apply To Sun Temple: places 4 lockers (2 per team, both corners) on Map_Brawl_SunTemple.
///    ApplyResupplyLockers(sceneId, count) works on any generated map: count 2 = one locker per team at point-mirrored
///    diagonal corners, count 4 = all four corners. The locker stands on the outermost spawn's row, LockerWallGap in
///    from the side wall, doors facing the centre line (Tho's hand-placed template). "ResupplyLockers" root is replaced: re-runnable.
/// </summary>
public static partial class BrawlMapBuilder
{
    const string LockerPrefabPath = "Assets/Prefabs/Props/ResupplyLocker/ResupplyLocker.prefab";
    // Scale / lift / spot tuned by Tho by hand on Map_Brawl_SunTemple's red_R (5 Dec 2026): scale 2 (1.4 and 1.8 read
    // too small), raised 0.21 so the base is not sunk into the ground, centre 2.95 m in from the side wall, 0.29 m
    // behind the outermost spawn's row, doors facing the map's centre line (crosswise).
    const float LockerScale = 2.25f;   // 2.0 still too small (Tho)
    /// <summary>The model's base sits below y 0, so the root is lifted; 0.21 was right at scale 2.0.</summary>
    const float LockerLift = 0.105f * LockerScale;
    /// <summary>Locker centre, measured from the corner-most spawn outwards along x (m). A rule tied to the side wall
    /// put red_L inside the corner decoration, whose meshes have no collider, so nothing geometric could catch it.
    /// 3.16 (Tho's first hand spot) was still too near the corner: he asked for further in along x.</summary>
    const float LockerSpawnGap = 1.7f;

    [MenuItem("Tools/Maps/Resupply Lockers/Setup Prefab")]
    public static void SetupResupplyPrefab()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        string dir = System.IO.Path.GetDirectoryName(LockerPrefabPath).Replace('\\', '/');

        // FlatKit copies of the 4 Standard materials (same textures; IceProps carries the project's FlatKit settings)
        string[] names = { "ResupplyLocker", "ResupplyLocker_1", "ResupplyLocker_2", "ResupplyLocker_3" };
        foreach (var n in names)
        {
            string src = dir + "/" + n + ".mat", dst = dir + "/" + n + "_Flat.mat";
            if (AssetDatabase.LoadAssetAtPath<Material>(dst) == null)
                AssetDatabase.CopyAsset("Assets/Art/IceTheme/IceProps.mat", dst);
            var flat = AssetDatabase.LoadAssetAtPath<Material>(dst);
            var std = AssetDatabase.LoadAssetAtPath<Material>(src);
            flat.mainTexture = std != null ? std.mainTexture : null;
            flat.color = Color.white;
            if (flat.HasProperty("_ColorDim")) flat.SetColor("_ColorDim", new Color(0.52f, 0.54f, 0.64f, 1f));
            // Tho, 5 Dec 2026: black 1.2 outline + colour grade like the characters (grade values: old_char_grade.py)
            var outlined = Shader.Find("FlatKit/Stylized Surface With Outline");
            if (outlined != null && flat.shader != outlined) flat.shader = outlined;
            flat.SetFloat("_OutlineWidth", 1.2f);
            flat.SetColor("_OutlineColor", Color.black);
            EditorUtility.SetDirty(flat);
        }
        AssetDatabase.SaveAssets();

        var root = PrefabUtility.LoadPrefabContents(LockerPrefabPath);
        try
        {
            var smr = root.GetComponentInChildren<SkinnedMeshRenderer>(true);
            var mats = smr.sharedMaterials;
            for (int i = 0; i < mats.Length; i++)
            {
                if (mats[i] == null) continue;
                var flat = AssetDatabase.LoadAssetAtPath<Material>(dir + "/" + mats[i].name.Replace("_Flat", "") + "_Flat.mat");
                if (flat != null) mats[i] = flat;
            }
            smr.sharedMaterials = mats;
            smr.updateWhenOffscreen = true;   // the doors swing outside the small baked AABB

            // body collider (blocks movement and bullets, gives AutoAim cover) + NavMeshObstacle so bots walk around
            var colT = root.transform.Find("Collider");
            var colGo = colT != null ? colT.gameObject : null;
            if (colGo == null) { colGo = new GameObject("Collider"); colGo.transform.SetParent(root.transform, false); }
            colGo.layer = WallLayer;
            var box = colGo.GetComponent<BoxCollider>(); if (box == null) box = colGo.AddComponent<BoxCollider>();
            box.center = new Vector3(0f, 0.57f, 0.02f);
            box.size = new Vector3(1.15f, 1.14f, 0.38f);
            var obstacle = root.GetComponent<UnityEngine.AI.NavMeshObstacle>(); if (obstacle == null) obstacle = root.AddComponent<UnityEngine.AI.NavMeshObstacle>();
            obstacle.shape = UnityEngine.AI.NavMeshObstacleShape.Box;
            obstacle.center = box.center;
            obstacle.size = box.size;
            obstacle.carving = true;

            // no back panel (Tho, 5 Dec 2026: "bỏ cái tấm sau lưng tủ"). The model's own back renders pure black
            // (its uvs sit on a black texel); a grey tinted cube covered it until Tho asked it removed.
            var backT = root.transform.Find("BackPanel");
            if (backT != null) Object.DestroyImmediate(backT.gameObject);

            var audio = root.GetComponent<AudioSource>(); if (audio == null) audio = root.AddComponent<AudioSource>();
            audio.playOnAwake = false;
            audio.spatialBlend = 1f;
            audio.minDistance = 2.5f;
            audio.maxDistance = 30f;
            audio.rolloffMode = AudioRolloffMode.Linear;

            var locker = root.GetComponent<ResupplyLocker>(); if (locker == null) locker = root.AddComponent<ResupplyLocker>();
            locker.range = 1.25f;   // Tho, 5 Dec 2026: 2 m too big, 1 m then a touch too small
            locker.requireSeconds = 3f;   // Tho, 5 Dec 2026: 2 s felt too quick
            locker.openClip = AssetDatabase.LoadAssetAtPath<AudioClip>("Assets/Sounds/Common/Open door.mp3");
            locker.closeClip = locker.openClip;   // same clip, the script plays it lower (ClosePitch)
            locker.doneClip = AssetDatabase.LoadAssetAtPath<AudioClip>("Assets/Sounds/Effects/wrench_hit_build_success1.wav");

            PrefabUtility.SaveAsPrefabAsset(root, LockerPrefabPath);
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
        Debug.Log("[ResupplyLocker] prefab set up: FlatKit materials, collider, NavMeshObstacle, audio, script");
    }

    [MenuItem("Tools/Maps/Resupply Lockers/Apply To Sun Temple")]
    public static void ApplyResupplyLockersSunTemple()
    {
        SetupResupplyPrefab();
        Debug.Log(ApplyResupplyLockers("Map_Brawl_SunTemple", 4));
    }

    /// <summary>Places count (2 or 4) lockers at the spawn-end corners of a generated map and rebakes nothing (the
    /// prefab carves the NavMesh at runtime). Red = the z &lt; 0 end. Returns a log line.</summary>
    public static string ApplyResupplyLockers(string sceneId, int count)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        GuardUnsavedScenes();
        scene = EditorSceneManager.OpenScene("Assets/Scenes/" + sceneId + ".unity", OpenSceneMode.Single);
        Physics.SyncTransforms();

        var old = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "ResupplyLockers");
        if (old != null) Object.DestroyImmediate(old);
        var holder = new GameObject("ResupplyLockers");

        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(LockerPrefabPath);
        if (prefab == null) return "prefab missing: " + LockerPrefabPath;
        if (prefab.GetComponent<ResupplyLocker>() == null) return "run Setup Prefab first";

        var spawns = Root("TeamPos").GetComponentsInChildren<Transform>().Where(t => t.childCount == 0).Select(t => t.position).ToList();
        int wallMask = LayerMask.GetMask("Wall", "VitualWall");   // tiles, borders, invisible end walls
        string log = sceneId + ":";
        int placed = 0;

        // red end z < 0, blue end z > 0 (like the builder); count 2 -> red at -x, blue at +x (point-mirrored)
        foreach (var (team, zSign, xSign) in LockerCorners(count))
        {
            // Tho's layout (his hand-placed red_R is the template): the locker stands on the outermost spawn's row,
            // a little behind it, LockerWallGap in from the side wall, doors facing the map's centre line, so the
            // tilted match camera of either team sees it from the side, never its (black) back.
            var teamSpawns = spawns.Where(s => Mathf.Sign(s.z) == zSign).ToList();
            if (teamSpawns.Count == 0) { log += " no spawns at z" + zSign; continue; }
            Vector3 corner = teamSpawns.OrderByDescending(s => s.x * xSign).First();

            float halfW = 0.57f * LockerScale, halfD = 0.19f * LockerScale;
            float zRow = corner.z + zSign * 0.29f;   // a touch behind the spawn row

            Vector3 pos = new Vector3(corner.x + xSign * LockerSpawnGap, 0f, zRow);
            Quaternion rot = Quaternion.Euler(0f, xSign < 0f ? 90f : -90f, 0f);   // doors face the centre line
            Vector3 fwd = rot * Vector3.forward;

            // slide towards the middle along x until the spot is on the flat floor (the corner decorations are not on
            // the wall layer and swallowed red_L), free of every collider (any layer) and clear of the spawns
            int groundMask = ~LayerMask.GetMask("Wall", "VitualWall");
            bool ok = false;
            for (int tries = 0; tries < 8 && !ok; tries++)
            {
                float groundY = corner.y;
                if (Physics.Raycast(new Vector3(pos.x, corner.y + 3f, pos.z), Vector3.down, out var hitG, 10f, groundMask, QueryTriggerInteraction.Ignore))
                    groundY = hitG.point.y;
                pos.y = groundY + LockerLift;
                // box covers the body + the door swing in FRONT only (behind it may be the side wall); it floats
                // above the floor, so any hit is a real obstacle
                bool blocked = Physics.CheckBox(pos + Vector3.up * 0.8f + fwd * 0.5f, new Vector3(halfW + 0.12f, 0.7f, halfD + 0.5f),
                                                rot, ~0, QueryTriggerInteraction.Ignore);
                bool onSpawn = spawns.Any(s => { var d = s - pos; d.y = 0f; return d.magnitude < 1.4f; });
                bool flat = Mathf.Abs(groundY - corner.y) < 0.2f;   // not on a ramp / ledge
                if (!blocked && !onSpawn && flat) { ok = true; break; }
                pos.x -= xSign * 0.75f;
            }

            var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, scene);
            go.transform.SetParent(holder.transform, true);
            go.transform.SetPositionAndRotation(pos, rot);
            go.transform.localScale = Vector3.one * LockerScale;
            go.name = "ResupplyLocker_" + team + "_" + (xSign < 0 ? "L" : "R");
            var rl = go.GetComponent<ResupplyLocker>();
            rl.team = team;
            placed++;
            log += " " + go.name + " (" + pos.x.ToString("F1") + ", " + pos.z.ToString("F1") + ")" + (ok ? "" : " UNVERIFIED-SPOT");
        }

        log += " | " + AddLockerPatrolPoints();
        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        return log + " | placed=" + placed;
    }

    [MenuItem("Tools/Maps/Resupply Lockers/Add Bot Patrol Points")]
    public static void AddLockerPatrolPointsMenu()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        var sc = EditorSceneManager.GetActiveScene();
        Debug.Log("[ResupplyLocker] " + sc.name + ": " + AddLockerPatrolPoints());
        EditorSceneManager.MarkSceneDirty(sc);
        EditorSceneManager.SaveScene(sc);
    }

    /// <summary>One bot patrol point at each locker's StandPoint (in range of the doors), appended to
    /// MapManager.PathPoints so patrolling bots walk by their locker (Tho, 5 Dec 2026). Re-runnable: the old
    /// "LockerPatrolPoints" root is replaced and dead entries are stripped from PathPoints. Works on the OPEN scene
    /// (does not re-place the lockers, so hand nudges survive); also run by ApplyResupplyLockers.</summary>
    public static string AddLockerPatrolPoints()
    {
        var mm = Object.FindFirstObjectByType<MapManager>();
        if (mm == null) return "no MapManager, no patrol points";
        var lockersRoot = GameObject.Find("ResupplyLockers");
        if (lockersRoot == null) return "no ResupplyLockers root";

        var oldRoot = GameObject.Find("LockerPatrolPoints");
        if (oldRoot != null) Object.DestroyImmediate(oldRoot);

        var root = new GameObject("LockerPatrolPoints").transform;
        var pts = new System.Collections.Generic.List<Transform>();
        foreach (Transform t in lockersRoot.transform)
        {
            var rl = t.GetComponent<ResupplyLocker>();
            if (rl == null) continue;
            var p = new GameObject("PatrolPoint_" + t.name).transform;
            p.SetParent(root, false);
            Vector3 sp = rl.StandPoint; sp.y = 0f;   // on the floor; agents sample the NavMesh themselves
            p.position = sp;
            pts.Add(p);
        }

        var list = (mm.PathPoints ?? new Transform[0]).Where(x => x != null).ToList();
        list.AddRange(pts);
        mm.PathPoints = list.ToArray();
        EditorUtility.SetDirty(mm);
        return "locker patrol points " + pts.Count + ", PathPoints now " + mm.PathPoints.Length;
    }

    // ------------------------------------------------------------------ all maps (Tho, 5 Dec 2026)
    // Layout per map: 2-team modes (Competitive, CTF, Koth, Payload) get 4 corner lockers, or 2 diagonal ones when a
    // team's spawn row is narrow (< SmallSpread); Boss / Zombie / MvM get RED lockers only (teamPos[1] spawns the
    // monsters). When a corner locker cannot be validated (blocked, not flat, or its StandPoint is not reachable on
    // the NavMesh from the team's spawns) the whole map falls back to mid-side lockers on the left / right walls at
    // the map's mid z, facing each other. A map where even that fails gets NO lockers and is flagged for a hand pass.
    const float SmallSpread = 14f;

    [MenuItem("Tools/Maps/Resupply Lockers/Apply To All Maps")]
    public static void ApplyResupplyLockersAllMenu()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        ApplyResupplyLockersBatch(0, 999);
    }

    /// <summary>Build-map list (EditorBuildSettings minus FlashScene/Home/Arena/MedalScene).</summary>
    public static System.Collections.Generic.List<string> LockerMapList()
    {
        return EditorBuildSettings.scenes.Where(s => s.enabled)
            .Select(s => System.IO.Path.GetFileNameWithoutExtension(s.path))
            .Where(n => n != "FlashScene" && n != "Home" && n != "Arena" && n != "MedalScene")
            .ToList();
    }

    /// <summary>Runs ApplyResupplyLockersAuto over the build maps [start, start+count). Map_Brawl_SunTemple is
    /// skipped (Tho's hand-tuned layout). Drive ~12-15 maps per MCP call.</summary>
    public static string ApplyResupplyLockersBatch(int start, int count)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        var maps = LockerMapList();
        var sb = new System.Text.StringBuilder();
        for (int i = start; i < Mathf.Min(start + count, maps.Count); i++)
        {
            string line = maps[i] == "Map_Brawl_SunTemple"
                ? maps[i] + ": skipped (hand-tuned)"
                : ApplyResupplyLockersAuto(maps[i]);
            sb.AppendLine(line);
            Debug.Log("[ResupplyLocker] " + line);
        }
        return sb.ToString();
    }

    /// <summary>Places the lockers on one map with the layout rules above and validates every locker. Returns a log
    /// line; "FLAG" in it = no valid layout, check the map by eye.</summary>
    public static string ApplyResupplyLockersAuto(string sceneId)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return "wrong project";
        GuardUnsavedScenes();
        scene = EditorSceneManager.OpenScene("Assets/Scenes/" + sceneId + ".unity", OpenSceneMode.Single);
        Physics.SyncTransforms();

        var old = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "ResupplyLockers");
        if (old != null) Object.DestroyImmediate(old);
        var oldPts = scene.GetRootGameObjects().FirstOrDefault(g => g.name == "LockerPatrolPoints");
        if (oldPts != null) Object.DestroyImmediate(oldPts);

        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(LockerPrefabPath);
        if (prefab == null || prefab.GetComponent<ResupplyLocker>() == null) return sceneId + ": FLAG prefab not set up";

        // spawns per team from MapManager.teamPos (works on hand-made maps too; generated maps match TeamPos)
        var mm = Object.FindFirstObjectByType<MapManager>();
        if (mm == null || mm.teamPos == null || mm.teamPos.Length < 2 || mm.teamPos[0] == null || mm.teamPos[1] == null)
            return sceneId + ": FLAG no MapManager.teamPos";
        var redSpawns = SpawnLeaves(mm.teamPos[0]);
        var blueSpawns = SpawnLeaves(mm.teamPos[1]);
        if (redSpawns.Count == 0) return sceneId + ": FLAG no red spawns";

        GameMode mode = ModeOfMap(sceneId);
        bool redOnly = mode == GameMode.JungleBoss || mode == GameMode.Zombie || mode == GameMode.MannVsMachine;

        var all = new System.Collections.Generic.List<Vector3>(redSpawns);
        all.AddRange(blueSpawns);
        float allMeanZ = all.Average(s => s.z);
        float redSign = Mathf.Sign(redSpawns.Average(s => s.z) - allMeanZ); if (redSign == 0f) redSign = -1f;
        float blueSign = -redSign;
        Bounds bbox = new Bounds(all[0], Vector3.zero);
        foreach (var s in all) bbox.Encapsulate(s);

        var holder = new GameObject("ResupplyLockers");
        string log = sceneId + " (" + mode + (redOnly ? ", red only" : "") + "):";
        bool anyFail = false;
        int placed = 0;

        // corner pass
        var jobs = new System.Collections.Generic.List<(Team team, float zSign, float xSign)>();
        float redSpread = redSpawns.Max(s => s.x) - redSpawns.Min(s => s.x);
        float blueSpread = blueSpawns.Count > 0 ? blueSpawns.Max(s => s.x) - blueSpawns.Min(s => s.x) : 0f;
        if (redOnly)
        {
            jobs.Add((Team.red, redSign, 1f));
            if (redSpread >= SmallSpread) jobs.Add((Team.red, redSign, -1f));
        }
        else if (redSpread < SmallSpread || blueSpread < SmallSpread)
        {
            jobs.Add((Team.red, redSign, -1f)); jobs.Add((Team.blue, blueSign, 1f));   // 2 diagonal
        }
        else
        {
            jobs.Add((Team.red, redSign, -1f)); jobs.Add((Team.red, redSign, 1f));
            jobs.Add((Team.blue, blueSign, -1f)); jobs.Add((Team.blue, blueSign, 1f));
        }

        foreach (var (team, zSign, xSign) in jobs)
        {
            var teamSpawns = team == Team.red ? redSpawns : blueSpawns;
            if (teamSpawns.Count == 0) { anyFail = true; break; }
            if (!PlaceLockerCorner(prefab, holder.transform, team, zSign, xSign, teamSpawns, all, bbox, out string why))
            { log += " " + team + (xSign < 0 ? "_L" : "_R") + " corner failed(" + why + ")"; anyFail = true; break; }
            placed++;
        }

        // mid-side fallback: both lockers at the map's mid z on the side walls, facing each other
        if (anyFail)
        {
            foreach (Transform t in holder.transform.Cast<Transform>().ToList()) Object.DestroyImmediate(t.gameObject);
            placed = 0;
            float midZ = blueSpawns.Count > 0
                ? (redSpawns.Average(s => s.z) + blueSpawns.Average(s => s.z)) * 0.5f
                : redSpawns.Average(s => s.z);
            bool okL = PlaceLockerMidSide(prefab, holder.transform, redOnly ? Team.red : Team.red, -1f, redSign, midZ, redSpawns, all, bbox, out string whyL);
            bool okR = PlaceLockerMidSide(prefab, holder.transform, redOnly ? Team.red : Team.blue, 1f, redOnly ? redSign : blueSign, midZ, redOnly ? redSpawns : blueSpawns, all, bbox, out string whyR);
            if (okL && okR) { placed = 2; log += " -> mid-side"; }
            else
            {
                foreach (Transform t in holder.transform.Cast<Transform>().ToList()) Object.DestroyImmediate(t.gameObject);
                placed = 0;
                log += " FLAG mid-side failed(" + (okL ? "" : "L:" + whyL) + (okR ? "" : " R:" + whyR) + ")";
            }
        }

        if (placed > 0) log += " | " + AddLockerPatrolPoints();
        else Object.DestroyImmediate(holder);
        EditorSceneManager.MarkSceneDirty(scene);
        EditorSceneManager.SaveScene(scene);
        return log + " | placed=" + placed;
    }

    static System.Collections.Generic.List<Vector3> SpawnLeaves(Transform root)
    {
        var list = root.GetComponentsInChildren<Transform>().Where(t => t != root && t.childCount == 0).Select(t => t.position).ToList();
        if (list.Count == 0) list.Add(root.position);
        return list;
    }

    /// <summary>Map -> mode from ConfigManager.DefaultTicketCosts (covers every kept map).</summary>
    public static GameMode ModeOfMap(string sceneId)
    {
        var f = typeof(ConfigManager).GetField("DefaultTicketCosts",
            System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Static);
        if (f != null)
        {
            var arr = ((GameMode mode, Map map, int cost)[])f.GetValue(null);
            foreach (var e in arr) if (e.map.ToString() == sceneId) return e.mode;
        }
        return GameMode.Competitive;
    }

    /// <summary>The corner rule (Tho's SunTemple template) + validation. False = could not place a valid locker.</summary>
    static bool PlaceLockerCorner(GameObject prefab, Transform holder, Team team, float zSign, float xSign,
        System.Collections.Generic.List<Vector3> teamSpawns, System.Collections.Generic.List<Vector3> allSpawns,
        Bounds bbox, out string why)
    {
        Vector3 corner = teamSpawns.OrderByDescending(s => s.x * xSign).First();
        Vector3 pos = new Vector3(corner.x + xSign * LockerSpawnGap, 0f, corner.z + zSign * 0.29f);
        Quaternion rot = Quaternion.Euler(0f, xSign < 0f ? 90f : -90f, 0f);
        return TryPlace(prefab, holder, team, pos, rot, new Vector3(-xSign * 0.75f, 0f, 0f), corner.y,
            teamSpawns, allSpawns, bbox, (xSign < 0 ? "_L" : "_R"), out why);
    }

    /// <summary>A locker on the sx side wall at midZ, doors facing the map's centre; slides toward ownZSign's end.</summary>
    static bool PlaceLockerMidSide(GameObject prefab, Transform holder, Team team, float sx, float ownZSign, float midZ,
        System.Collections.Generic.List<Vector3> teamSpawns, System.Collections.Generic.List<Vector3> allSpawns,
        Bounds bbox, out string why)
    {
        if (teamSpawns.Count == 0) { why = "no spawns"; return false; }
        float meanY = teamSpawns.Average(s => s.y);
        int wallMask = LayerMask.GetMask("Wall", "VitualWall");
        float wallD = RayTo(new Vector3(0f, meanY + 0.8f, midZ), new Vector3(sx, 0f, 0f), wallMask,
                            Mathf.Abs(sx > 0 ? bbox.max.x : bbox.min.x) + 3f);
        Vector3 pos = new Vector3(sx * (wallD - 0.95f), 0f, midZ);
        Quaternion rot = Quaternion.Euler(0f, sx < 0f ? 90f : -90f, 0f);
        return TryPlace(prefab, holder, team, pos, rot, new Vector3(0f, 0f, ownZSign * 0.9f), meanY,
            teamSpawns, allSpawns, bbox, (sx < 0 ? "_mid_L" : "_mid_R"), out why);
    }

    /// <summary>Slide-place one locker and validate it (free, flat, inside the map, StandPoint reachable on the
    /// NavMesh from the team's spawns). On failure the instance is destroyed.</summary>
    static bool TryPlace(GameObject prefab, Transform holder, Team team, Vector3 pos, Quaternion rot, Vector3 slide,
        float refY, System.Collections.Generic.List<Vector3> teamSpawns, System.Collections.Generic.List<Vector3> allSpawns,
        Bounds bbox, string suffix, out string why)
    {
        float halfW = 0.57f * LockerScale, halfD = 0.19f * LockerScale;
        Vector3 fwd = rot * Vector3.forward;
        int groundMask = ~LayerMask.GetMask("Wall", "VitualWall");
        why = "blocked";
        bool ok = false;
        for (int tries = 0; tries < 8 && !ok; tries++)
        {
            float groundY = refY;
            if (Physics.Raycast(new Vector3(pos.x, refY + 3f, pos.z), Vector3.down, out var hitG, 10f, groundMask, QueryTriggerInteraction.Ignore))
                groundY = hitG.point.y;
            pos.y = groundY + LockerLift;
            bool blocked = Physics.CheckBox(pos + Vector3.up * 0.8f + fwd * 0.5f, new Vector3(halfW + 0.12f, 0.7f, halfD + 0.5f),
                                            rot, ~0, QueryTriggerInteraction.Ignore);
            bool onSpawn = allSpawns.Any(s => { var d = s - pos; d.y = 0f; return d.magnitude < 1.4f; });
            bool flat = Mathf.Abs(groundY - refY) < 0.25f;
            bool inside = pos.x > bbox.min.x - 8f && pos.x < bbox.max.x + 8f && pos.z > bbox.min.z - 6f && pos.z < bbox.max.z + 6f;
            Vector3 stand = pos + fwd * 1.25f * 0.6f;
            bool reach = !blocked && !onSpawn && flat && inside && StandReachable(stand, teamSpawns, out why);
            if (!blocked && !onSpawn && flat && inside && reach) { ok = true; break; }
            if (!inside) { why = "outside map"; break; }
            if (blocked) why = "blocked"; else if (onSpawn) why = "on a spawn"; else if (!flat) why = "not flat";
            pos += slide;
        }
        if (!ok) return false;

        var go = (GameObject)PrefabUtility.InstantiatePrefab(prefab, holder.gameObject.scene);
        go.transform.SetParent(holder, true);
        go.transform.SetPositionAndRotation(pos, rot);
        go.transform.localScale = Vector3.one * LockerScale;
        go.name = "ResupplyLocker_" + team + suffix;
        go.GetComponent<ResupplyLocker>().team = team;
        why = "";
        return true;
    }

    /// <summary>StandPoint must sit on the NavMesh and be reachable from the team's spawns (complete path).</summary>
    static bool StandReachable(Vector3 stand, System.Collections.Generic.List<Vector3> teamSpawns, out string why)
    {
        why = "stand off NavMesh";
        if (!UnityEngine.AI.NavMesh.SamplePosition(stand, out var h, 0.9f, UnityEngine.AI.NavMesh.AllAreas)) return false;
        why = "spawn off NavMesh";
        foreach (var s in teamSpawns)
        {
            if (!UnityEngine.AI.NavMesh.SamplePosition(s, out var s0, 2.5f, UnityEngine.AI.NavMesh.AllAreas)) continue;
            var path = new UnityEngine.AI.NavMeshPath();
            why = "no complete path";
            if (UnityEngine.AI.NavMesh.CalculatePath(s0.position, h.position, UnityEngine.AI.NavMesh.AllAreas, path) &&
                path.status == UnityEngine.AI.NavMeshPathStatus.PathComplete) { why = ""; return true; }
        }
        return false;
    }

    static System.Collections.Generic.IEnumerable<(Team, float, float)> LockerCorners(int count)
    {
        if (count >= 4)
        {
            yield return (Team.red, -1f, -1f); yield return (Team.red, -1f, 1f);
            yield return (Team.blue, 1f, -1f); yield return (Team.blue, 1f, 1f);
        }
        else
        {
            yield return (Team.red, -1f, -1f); yield return (Team.blue, 1f, 1f);
        }
    }

    /// <summary>Distance from origin o along dir to the first wall hit (max 32 m), else fallback.</summary>
    static float RayTo(Vector3 o, Vector3 dir, int mask, float fallback)
    {
        return Physics.Raycast(o, dir, out var hit, 32f, mask, QueryTriggerInteraction.Ignore) ? hit.distance : fallback;
    }
}
