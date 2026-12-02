using System.Linq;
using UnityEditor;
using UnityEngine;
using Random = System.Random;

/// <summary>
/// Forts theme ("Rival Forts", 2 Dec 2026, Tho: a map in the spirit of the classic two-forts setting, original design):
/// two rival 1960s-70s outposts face each other across a shallow creek in a meadow canyon. The RED half (z &lt; 0) is a
/// frontier timber stockade, the BLUE half (z &gt; 0) a poured-concrete post; the layout stays point-mirrored like every
/// map, only the props change with the side (FortsTile picks by p.z: timber on the red half, concrete / steel on the
/// blue half). No team colours on the props in the arena (Tho, 2 Dec 2026: bare wood, grey concrete and steel, green
/// machine enamel); only the fort walls round the arena (border pieces, gates, blockhouse / watch tower) are red / blue.
/// Props from Tools/IceArt/props22.py (same folder and palette as the other themes, set up by IceThemeSetup +
/// FortsThemeSetup).
/// Red half: StockadeWall / WoodCrates / LogPile walls, WoodBarrels / WoodCrate, RailFence, TimberLamp / FirTree.
/// Blue half: BunkerBlock / WoodCrates / DrumRack walls, SteelDrums / Generator, GuardRail, SteelLamp / Searchlight / FirTree.
/// Both: MeadowGrass bushes, PebblePatch / Wildflowers decor.
/// Middle: the creek (CreekWater.cs: wading slows you to x0.7), two bare-wood plank footbridges and
/// stepping stones; bank rocks and reeds. Border: StockadeBorder (red end) / BunkerBorder (blue end) / CanyonRock (by
/// the creek). Gates: RedFortGate / BlueFortGate. Backdrop: Blockhouse, WatchTower, firs, canyon rocks.
/// Lighting: the soft Greek daylight under a clear summer sky.
/// </summary>
public static partial class BrawlMapBuilder
{
    public static readonly Def[] FortsMaps =
    {
        new Def {   // a new layout: a palisade "gatehouse" in front of each fort, lanes to the two bridges at x = +-6
            mapEnum = "Map_Brawl_CreeksideForts", displayName = "Creekside Forts", icon = "map_creeksideforts", mode = GameMode.Competitive, theme = Theme.Forts, seed = 2601,
            names = new[] { "Creekside Forts", "Форты у ручья", "ป้อมริมลำธาร", "Fuertes del Arroyo", "Pháo Đài Bên Suối" },
            half = new[] {
                ".....................",
                ".....................",
                ".....................",
                "..##....t...t....##..",
                "..#...............#..",
                ".......x.....x.......",
                ".bbb....##.##....bbb.",
                ".bbb.....#.#.....bbb.",
                "....x...........x....",
                "..t....ff...ff....t..",
                ".bb......bbb......bb.",
                ".bb.x...........x.bb.",
                ".....................",   // the creek (rows 12-14) and its banks: keep open
            },
            center = ".....................",
        },
        new Def {   // a new layout: flags behind the spawns, lanes to the two bridges
            mapEnum = "Map_Brawl_FortRaid", displayName = "Fort Raid", icon = "map_fortraid", mode = GameMode.CaptureTheFlag, theme = Theme.Forts, seed = 2602,
            names = new[] { "Fort Raid", "Налёт на форт", "บุกป้อม", "Asalto al Fuerte", "Đột Kích Pháo Đài" },
            half = new[] {
                ".....................",
                ".....................",
                "...##...........##...",
                "...#....x...x....#...",
                ".bb.....bbbbb.....bb.",
                ".bb...............bb.",
                "......##.....##......",
                "..t.......x.......t..",
                ".....bb.......bb.....",
                ".##..bb..f.f..bb..##.",
                "........bbbbb........",
                "...x.............x...",
                ".....................",
            },
            center = ".....................",
        },
        new Def {   // a new layout: the hill is a landing stage in the middle of the creek (CreekDeck)
            mapEnum = "Map_Brawl_CreekCrown", displayName = "Creek Crown", icon = "map_creekcrown", mode = GameMode.KingOfTheHill, theme = Theme.Forts, seed = 2603,
            names = new[] { "Creek Crown", "Корона ручья", "มงกุฎลำธาร", "Corona del Arroyo", "Vương Miện Bên Suối" },
            half = new[] {
                ".....................",
                ".....................",
                ".....................",
                "..##....t...t....##..",
                "..#...............#..",
                ".....bbb.....bbb.....",
                ".x...bbb.....bbb...x.",
                "........#...#........",
                "..##....#...#....##..",
                "..........x..........",
                ".bbb.............bbb.",
                ".bbb.f.........f.bbb.",
                ".....................",
            },
            center = ".....................",
        },
        new Def {   // a new layout: the track fords the creek at x = 0
            mapEnum = "Map_Brawl_TimberExpress", displayName = "Timber Express", icon = "map_timberexpress", mode = GameMode.Payload, theme = Theme.Forts, seed = 2604,
            pathHalf = new[] { new Vector2(4, 16.5f), new Vector2(4, 7), new Vector2(0, 3) },
            names = new[] { "Timber Express", "Лесной экспресс", "รถด่วนขนไม้", "Expreso Maderero", "Tàu Chở Gỗ Tốc Hành" },
            half = new[] {
                ".....................",
                ".....................",
                ".....................",
                "..##.............##..",
                "..#...........x...#..",
                ".bbb.............bbb.",
                ".bbb...........#.....",
                "....x.....##...#.....",
                ".....................",
                "..t.bb........bb..t..",
                "....bb.......x.bb....",
                ".bb..............bb..",
                ".....................",
            },
            center = ".....................",
        },
        new Def {   // a new layout: the robots ford the creek at x = 0
            mapEnum = "Map_Brawl_OutpostWorks", displayName = "Outpost Works", icon = "map_outpostworks", mode = GameMode.MannVsMachine, theme = Theme.Forts, seed = 2605,
            pathHalf = new[] { new Vector2(-5, 16.5f), new Vector2(-5, 9), new Vector2(0, 4) },
            names = new[] { "Outpost Works", "Мастерские заставы", "โรงงานฐานหน้า", "Taller del Puesto", "Xưởng Tiền Đồn" },
            half = new[] {
                ".....................",
                ".....................",
                ".....................",
                "..##..x..........##..",
                "..#...............#..",
                ".........bbb.........",
                ".bb......bbb......##.",
                ".bb..##...........#..",
                "....x................",
                "..t....##........t...",
                ".bbb.............bbb.",
                ".bbb.............bbb.",
                ".....................",
            },
            center = ".....................",
        },
        new Def {   // a new layout (Hale)
            mapEnum = "Map_Brawl_StockadeArena", displayName = "Stockade Arena", icon = "map_stockadearena", mode = GameMode.JungleBoss, theme = Theme.Forts, seed = 2606,
            names = new[] { "Stockade Arena", "Арена частокола", "ลานประลองป้อมไม้", "Arena de la Empalizada", "Đấu Trường Pháo Đài Gỗ" },
            half = new[] {
                ".....................",
                ".....................",
                ".....................",
                "..bb.............bb..",
                "..bb...##...##...bb..",
                ".....................",
                "..t......bbb......t..",
                "....##.........##....",
                ".......x.....x.......",
                ".bbb.............bbb.",
                ".bbb....f...f....bbb.",
                "....x...........x....",
                ".....................",
            },
            center = ".....................",
        },
        new Def {   // a new layout
            mapEnum = "Map_Brawl_GhostFort", displayName = "Ghost Fort", icon = "map_ghostfort", mode = GameMode.Zombie, theme = Theme.Forts, seed = 2607,
            names = new[] { "Ghost Fort", "Форт-призрак", "ป้อมผีสิง", "Fuerte Fantasma", "Pháo Đài Ma" },
            half = new[] {
                ".....................",
                ".....................",
                ".....................",
                ".##..x.........x..##.",
                ".#.................#.",
                "..bb......t......bb..",
                "..bb.............bb..",
                ".......##...##.......",
                "....x...#...#...x....",
                ".bb...............bb.",
                ".bb.##.........##.bb.",
                "........x...x........",
                ".....................",
            },
            center = ".....................",
        },
    };

    /// <summary>Half size (x, z) of the King of the Hill landing stage (CreekDeck, deck top DeckTop).</summary>
    static readonly Vector2 DeckHalf = new Vector2(3.0f, 2.8f);
    const float DeckTop = 0.2f;

    /// <summary>After SetupMode: on King of the Hill the point stands on the landing stage, so it goes up by the deck's
    /// height (its trigger and its ring / beam with it).</summary>
    static void FortsAfterMode(Def d)
    {
        if (d.mode != GameMode.KingOfTheHill) return;
        foreach (var n in new[] { "Point", "PointBase" })
        {
            var go = scene.GetRootGameObjects().FirstOrDefault(g => g.name == n);
            if (go) go.transform.position += Vector3.up * DeckTop;
        }
        log += " kothOnDeck";
    }

    /// <summary>x of the two footbridges (one per lane); the stepping stones cross at x = 0.</summary>
    static readonly float[] BridgeX = { -6f, 6f };
    /// <summary>Half the creek's width plus its bank: no tile decor or floor scatter inside.</summary>
    static float CreekBand => FortsThemeSetup.CreekHalfWidth + 0.5f;

    [MenuItem("Tools/Maps/Build Forts Maps")]
    static void BuildFortsMapsMenu()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        Debug.Log("[Forts] " + IceThemeSetup.Setup());
        if (!IceThemeSetup.Ready) { Debug.LogError("[Forts] assets missing in " + IceThemeSetup.Root); return; }
        foreach (var d in FortsMaps) Debug.Log(Build(d));
    }

    static bool IsFortsBorder(string n) => n.StartsWith("StockadeBorder") || n.StartsWith("BunkerBorder") || n.StartsWith("CanyonRock");

    /// <summary>The border piece of the Forts theme for an old cliff at p: canyon rocks by the creek, the stockade along
    /// the red half, the concrete wall along the blue half (letters cycle per family).</summary>
    static readonly int[] fortsBorderCount = new int[3];
    static string FortsBorder(Vector3 p)
    {
        int fam = Mathf.Abs(p.z) < 6.5f ? 2 : p.z < 0f ? 0 : 1;
        string n = (fam == 0 ? "StockadeBorder" : fam == 1 ? "BunkerBorder" : "CanyonRock") + "ABC"[fortsBorderCount[fam] % 3];
        fortsBorderCount[fam]++;
        return n;
    }

    static readonly int[] FortsWallKind = { 0, 1, 0, 2, 0 };

    static void FortsTile(char ch, Vector3 p, float baseRot, float fenceRot, Random rnd)
    {
        bool red = p.z < 0f;
        double v = MixRnd(rnd).NextDouble();
        switch (ch)
        {
            case '#':
                {
                    // one family per wall (PrepareVolcanoWalls, 5 families); a wall and its mirror share the family: red
                    // 0 stockade / 1 wooden crates / 2 log pile, blue 0 concrete / 1 wooden crates / 2 drum rack (the palisade and
                    // the concrete twice as often: they are the forts' own walls)
                    int fam = FortsWallKind[wallFamily.TryGetValue(TileOf(p), out var f) ? f % 5 : 0];
                    var jit = p + new Vector3(Jit(rnd, 0.02f), 0, Jit(rnd, 0.02f));
                    if (red)
                    {
                        if (fam == 1) Prefab("WoodCrates", jit, Rot90(rnd) + Jit(rnd, 4), 1f, true);
                        else if (fam == 2) Prefab("LogPile", jit, fenceRot + rnd.Next(2) * 180f + Jit(rnd, 2), 1f, true);
                        else Prefab("StockadeWall", jit, fenceRot + rnd.Next(2) * 180f + Jit(rnd, 1.5f), 1f, true);
                    }
                    else
                    {
                        if (fam == 1) Prefab("WoodCrates", jit, Rot90(rnd) + Jit(rnd, 3), 1f, true);
                        else if (fam == 2) Prefab("DrumRack", jit, fenceRot + rnd.Next(2) * 180f, 1f, true);
                        else Prefab("BunkerBlock", p, fenceRot + rnd.Next(2) * 180f, 1f, true);
                    }
                }
                break;
            case 'x':
                if (red) { if (v < 0.55) Prefab("WoodBarrels", p, rnd.Next(360), 1f, true); else Prefab("WoodCrate", p, Rot90(rnd) + Jit(rnd, 10), 1f, true); }
                else { if (v < 0.55) Prefab("SteelDrums", p, rnd.Next(360), 1f, true); else Prefab("Generator", p, Rot90(rnd) + Jit(rnd, 5), 1f, true); }
                break;
            case 'f': Prefab(red ? "RailFence" : "GuardRail", p, fenceRot + Jit(rnd, red ? 3 : 0), 1f, true); break;
            case 't':
                // the lamps hang their shade towards the creek (front +Z: baseRot turns it to the middle on both halves)
                if (red) { if (v < 0.45) Prefab("TimberLamp", p, baseRot + Jit(rnd, 25), 1f, true); else Prefab("FirTree", p, rnd.Next(360), 0.92f + (float)rnd.NextDouble() * 0.12f, true); }
                else if (v < 0.45) Prefab("SteelLamp", p, baseRot + Jit(rnd, 25), 1f, true);
                else if (v < 0.75) Prefab("Searchlight", p, baseRot + Jit(rnd, 30), 1f, true);
                else Prefab("FirTree", p, rnd.Next(360), 0.92f + (float)rnd.NextDouble() * 0.12f, true);
                break;
            case 'b': Grass("MeadowGrass", p, 1.3f, rnd); break;   // ~1.95 m, like the other bushes
        }
    }

    static void FortsDecor(Vector3 o, float rot, Random rnd)
    {
        if (Mathf.Abs(o.z) < CreekBand) return;   // nothing on the floor of the creek
        rnd = MixRnd(rnd);
        var k = Pick(rnd, "PebblePatch", "Wildflowers", "Wildflowers", "PebblePatch", "Wildflowers");
        Prefab(k, o, rot + rnd.Next(360), 1f, false);
    }

    static readonly Color FortsHaze = new Color(0.86f, 0.92f, 0.94f);

    /// <summary>A clear summer sky (the soft daylight comes from GreekLook / GreekSun).</summary>
    static void FortsSky()
    {
        var sky = AssetDatabase.LoadAssetAtPath<Material>(FortsThemeSetup.SkyMat);
        if (sky) RenderSettings.skybox = sky;
        RenderSettings.fogColor = FortsHaze;
        foreach (var cam in scene.GetRootGameObjects().SelectMany(g => g.GetComponentsInChildren<Camera>(true)))
        { cam.clearFlags = CameraClearFlags.Skybox; cam.backgroundColor = FortsHaze; }
    }

    /// <summary>Each team's own gate behind its spawn (the red stockade gate at the red end, z &lt; 0), each at the scale
    /// GateScale finds for it.</summary>
    static void PlaceFortsGates()
    {
        foreach (var (name, z, rot) in new[] { ("RedFortGate", -GateZ, 0f), ("BlueFortGate", GateZ, 180f) })
        {
            if (!prefabs.ContainsKey(name)) { log += " [missing " + name + "]"; continue; }
            float s = GateScale(AssetDatabase.LoadAssetAtPath<GameObject>(prefabs[name]), GateZ);
            Prefab(name, new Vector3(-0.3f, 0f, z), rot, s, true);   // front (+Z) turned to the arena
            log += " gate=" + name + "x" + s.ToString("F2");
        }
    }

    /// <summary>Beyond the border: the red blockhouses behind the red end, the blue watchtowers behind the blue end, firs
    /// and canyon rocks all round. Also each team's gate.</summary>
    static void PlaceFortsBackdrop(int seed)
    {
        PlaceFortsGates();
        FortsSky();
        var rnd = new Random(seed);
        Prefab("Blockhouse", new Vector3(-13f, 0f, -34f), 8f, 1f, false);
        Prefab("Blockhouse", new Vector3(15f, 0f, -38f), -12f, 0.85f, false);
        Prefab("WatchTower", new Vector3(13f, 0f, 34f), 0f, 1f, false);
        Prefab("WatchTower", new Vector3(-15f, 0f, 38f), 20f, 0.85f, false);
        for (int i = 0; i < 40; i++)
        {
            float a = i / 40f * Mathf.PI * 2f + Jit(rnd, 0.07f);
            float rad = 30f + (float)rnd.NextDouble() * 14f;
            var p = new Vector3(Mathf.Cos(a) * rad * 0.9f, 0f, Mathf.Sin(a) * rad);
            if (Mathf.Abs(p.x) < 22f && Mathf.Abs(p.z) < 28f) continue;
            if (Mathf.Abs(p.x) < 19f && Mathf.Abs(Mathf.Abs(p.z) - 36f) < 6f) continue;   // the blockhouses / towers
            var k = Pick(rnd, "FirTree", "FirTree", "CanyonRockA", "FirTree", "CanyonRockC", "FirTree");
            float sc = k == "FirTree" ? 1.3f + (float)rnd.NextDouble() * 0.6f : 1.1f + (float)rnd.NextDouble() * 0.4f;
            Prefab(k, p, k == "FirTree" ? rnd.Next(360) : FaceCentre(p) + Jit(rnd, 20), sc, false);
        }
    }

    /// <summary>The creek across the middle (CreekWater: the speed box + its water strip), a plank footbridge on each
    /// lane (BridgeX), stepping stones at
    /// x = 0, rocks and reeds along both banks (point-mirrored, clear of the bridges, the stones and the tiles).</summary>
    static void PlaceCreek(Def d)
    {
        if (!prefabs.ContainsKey("Creek")) { log += " [missing Creek]"; return; }
        var creek = Prefab("Creek", Vector3.zero, 0f, 1f, false);
        if (creek) NotStatic(creek);
        int bridges = 0;
        foreach (float x in BridgeX) if (Prefab("PlankBridge", new Vector3(x, 0f, 0f), 0f, 1f, true)) bridges++;
        var dry = BridgeX.Select(x => new Rect(x - 1.15f, -2.5f, 2.3f, 5f)).ToList();   // no slowing on the bridges (deck 2.3 m wide)
        bool koth = d.mode == GameMode.KingOfTheHill;
        if (koth && Prefab("CreekDeck", Vector3.zero, 0f, 1f, true))   // the hill: a landing stage in the middle of the creek
            dry.Add(new Rect(-DeckHalf.x, -DeckHalf.y, DeckHalf.x * 2f, DeckHalf.y * 2f));
        if (d.mode == GameMode.Payload && pathSamples != null)
        {   // the rail track crosses the creek on its ballast bed (it reads as a dry causeway): no slowing on it
            var cross = pathSamples.Where(sp => Mathf.Abs(sp.z) < FortsThemeSetup.CreekHalfWidth + 0.3f).ToList();
            if (cross.Count > 0)
            {
                float x0 = cross.Min(sp => sp.x) - 1.1f, x1 = cross.Max(sp => sp.x) + 1.1f;
                dry.Add(new Rect(x0, -FortsThemeSetup.CreekHalfWidth - 0.3f, x1 - x0, (FortsThemeSetup.CreekHalfWidth + 0.3f) * 2f));
            }
        }
        var cw = creek ? creek.GetComponent<CreekWater>() : null;
        if (cw) { cw.dryAreas = dry.ToArray(); EditorUtility.SetDirty(cw); }
        // stepping stones at x = 0, unless the hill deck or a payload / robot track crosses there (the track fords the creek)
        if (!koth && pathSamples == null) Prefab("CreekStones", Vector3.zero, 0f, 1f, false);
        Physics.SyncTransforms();
        var rnd = new Random(d.seed + 41);
        int bank = 0;
        float zb = FortsThemeSetup.CreekHalfWidth + 0.15f;
        for (float x = -15f; x <= 15f; x += 1.6f + (float)rnd.NextDouble() * 1.4f)
        {
            if (BridgeX.Any(bx => Mathf.Abs(x - bx) < 2.0f) || Mathf.Abs(x) < 1.3f) continue;
            var p = new Vector3(x + Jit(rnd, 0.3f), 0f, -zb - (float)rnd.NextDouble() * 0.25f);
            if (Physics.CheckSphere(p + Vector3.up * 0.7f, 0.55f, 1 << WallLayer, QueryTriggerInteraction.Ignore)) continue;
            if (BridgeX.Any(bx => Mathf.Abs(-p.x - bx) < 2.0f)) continue;
            if (koth && Mathf.Abs(p.x) < DeckHalf.x + 0.6f) continue;
            if (pathSamples != null && (DistToPath(p) < 2.2f || DistToPath(-p) < 2.2f)) continue;
            double v = rnd.NextDouble();
            string k = v < 0.5 ? "BankRocks" : v < 0.85 && prefabs.ContainsKey("PondReeds") ? "PondReeds" : null;
            if (k == null) continue;
            float s = k == "BankRocks" ? 0.8f + (float)rnd.NextDouble() * 0.4f : 0.42f + (float)rnd.NextDouble() * 0.1f;
            float rot = rnd.Next(360);
            Prefab(k, p, rot, s, false); Prefab(k, -p, rot + 180f, s, false);   // and its mirror on the blue bank
            bank += 2;
        }
        log += " creek=1 bridges=" + bridges + " bank=" + bank;
    }

    /// <summary>Pebbles and wildflowers on the open meadow (no colliders), clear of walls, spawns and the creek.</summary>
    static void ScatterFortsFloor(int seed)
    {
        var rnd = new Random(seed + 17);
        int placed = 0;
        Physics.SyncTransforms();
        for (int i = 0; i < 180 && placed < 18; i++)
        {
            var p = new Vector3(Jit(rnd, 14f), 0f, Jit(rnd, 19f));
            if (Mathf.Abs(p.z) < CreekBand) continue;
            if (pathSamples != null && DistToPath(p) < 1.8f) continue;
            if (Physics.CheckSphere(p + Vector3.up * 1.3f, 1.0f, ~0, QueryTriggerInteraction.Ignore)) continue;
            if (spawnPoints != null && spawnPoints.Any(sp => (sp - p).sqrMagnitude < 9f)) continue;
            Prefab(Pick(rnd, "PebblePatch", "Wildflowers", "Wildflowers"), p, rnd.Next(360), 1f, false);
            placed++;
        }
        log += " fortsScatter=" + placed;
    }
}
