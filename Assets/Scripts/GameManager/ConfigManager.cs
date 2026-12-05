using PlayFab.ClientModels;
using System;
using System.Collections;
using System.Collections.Generic;
using Unity.VisualScripting;
using UnityEngine;
using Random = UnityEngine.Random;

public class ConfigManager
{
    public static int ver = 1;
    public static int maxPlayerPerRoom = 10;
    public static int timeToSwitchCamOnDeath = 6;
    /// <summary>Respawn wait (s): base_death_time at the start of a match, growing to max_death_time at the end, never
    /// above it (Title Data keys "base_death_time" / "max_death_time", whole seconds).</summary>
    public static int baseDeathTime = 8;
    public static int maxDeathTime = 12;
    /// <summary>Multiplies the Payload cart's speed on every map, after it is fitted to the track length and the match
    /// time (BombCartController): 1 = as fitted, 1.2 = 20% faster, 0.8 = 20% slower. Title Data key
    /// "cart_payload_speed_scale" (a number, e.g. 1.15); missing, malformed or not above 0 keeps 1.</summary>
    public static float cartPayloadSpeedScale = 1f;
    /// <summary>Health of one grass clump of a bush (BushDamage.ClumpHp): explosions and fire wear it down, at 0 the
    /// clump is torn (rocket 80-100 per shot in Nov 2026: 250 = 3 rockets). Title Data key "bush_hp" (a number, e.g. 300);
    /// missing, malformed or not above 0 keeps 250.</summary>
    public static float bushHp = 250f;
    /// <summary>Title Data "new_character_model" (true = new toy models, false = old models); null = the key is missing,
    /// then Firebase Remote Config's key of the same name decides, else old (ToyCharacters.Resolve).</summary>
    public static bool? newCharacterModel;
    /// <summary>Health of the Mann vs Machine tank (wave 2, TankBomb.tankHealth) for a 120 s ride to the bomb hole;
    /// each map scales it by its own ride time (TankBomb.ApplyConfigHealth, x0.5..2). Title Data key "mvm_tank_hp" (a
    /// number, e.g. 24000); missing, malformed or not above 0 keeps 20000 (Dec 2026: the scenes' 30000 on every map,
    /// red almost never won; 20000 = ~170 HP per second of ride, aimed at red winning ~30%, strong teams more).</summary>
    public static float mvmTankHp = 20000f;
    public static int timeFlagBackHome = 30;
    public static int pricePerCrate = 5;

    public static string landingPage;
    public static string landingCharacter;

    public static List<string> reciptCodeAccept;
    public static string discordLink;
    public static int minKeyForAdsBase = 3;
    public static int maxKeyForAdsBase = 10;
    public static bool iap = true;
    public static int maxVideoPerDay = 5;

    public static bool canGetTicketByAds = true;
    /// <summary>Title Data "ticket_offer_packs": IAP packs offered by the banner under PopupTicketNotEnough, in order;
    /// the banner shows the first one still available (PackOffer.FirstAvailable). Default: the Gold Pack.</summary>
    public static List<ItemId> ticketOfferPacks = new List<ItemId> { ItemId.brawl_valley_pack_1 };
    public static bool showBanner = false;
    public static bool showInterBackHome = true;
    public static bool showInterDie = false;
    /// <summary>MREC (300x250 native banner) switches, Title Data "show_mrec_scoreboard" / "show_mrec_medal" / "show_mrec_die".</summary>
    public static bool showMrecScoreboard = false; // off unless Title Data show_mrec_scoreboard = true
    public static bool showMrecMedal = false;      // off unless Title Data show_mrec_medal = true
    public static bool showMrecDie = true;
    public static bool showMrecMatching = true; // MREC on the "matching" wait before a solo match (Title Data show_mrec_matching)

    public static bool multiplay = false;


    public static Dictionary<WeaponType, float> stopDistances = new Dictionary<WeaponType, float>()
        { { WeaponType.Primary, 7.5f }, { WeaponType.Secondary, 7.5f }, { WeaponType.Mele, 0.65f } };

    public static Dictionary<ItemId, ItemConfig> itemConfigs = new Dictionary<ItemId, ItemConfig>();
    public static Dictionary<TF2Class, CharacterConfig> characterConfigs = new Dictionary<TF2Class, CharacterConfig>();
    public static Dictionary<Taunt, TauntConfig> tauntConfigs = new Dictionary<Taunt, TauntConfig>();

    public static Dictionary<TF2Class, CharacterStats> characterStats = new Dictionary<TF2Class, CharacterStats>();
    public static Dictionary<WeaponId, WeaponStats> weaponStats = new Dictionary<WeaponId, WeaponStats>();

    public static Dictionary<Medal, MedalExp> medals = new Dictionary<Medal, MedalExp>();
    public static TradingData tradingData;

    public static Dictionary<TF2Class, ItemType> classMenuWeapon = new Dictionary<TF2Class, ItemType>() {
        { TF2Class.demoman, ItemType.Primary} ,
        { TF2Class.engineer, ItemType.Mele} ,
        { TF2Class.heavy, ItemType.Primary} ,
        { TF2Class.medic, ItemType.Secondary} ,
        { TF2Class.pyro, ItemType.Primary} ,
        { TF2Class.scout, ItemType.Primary} ,
        { TF2Class.sniper, ItemType.Primary} ,
        { TF2Class.soldier, ItemType.Primary} ,
        { TF2Class.spy, ItemType.Mele}
    };

    public static Dictionary<Map, int> battleTimes;
    /// <summary>Match length (s) for a map missing from Title Data "battle_map_times"; Title Data "default_battle_time" overrides it.</summary>
    public static int defaultBattleTime = 180;

    /// <summary>Match length (s) of maps not listed in Title Data battle_map_times. Payload: 3.5 min, 4 min on the
    /// long-track original map; Mann vs Machine: 6 min; other modes: default_battle_time.</summary>
    public static readonly Dictionary<Map, int> defaultMapBattleTimes = new Dictionary<Map, int>
    {
        { Map.Map_Brawl_Payload, 240 },          // ~106 m of track
        { Map.Map_Brawl_MineExpress, 210 },      // ~34 m
        { Map.Map_Brawl_MoonRail, 210 },
        { Map.Map_Brawl_BambooLine, 210 },
        { Map.Map_Brawl_DynamiteTrail, 210 },
        { Map.Map_Brawl_FrontierConvoy, 210 },
    };
    public static readonly Dictionary<GameMode, int> defaultModeBattleTimes = new Dictionary<GameMode, int>
    {
        { GameMode.Payload, 210 },
        { GameMode.MannVsMachine, 360 },
    };

    /// <summary>Match length for a map: Title Data battle_map_times first, then the defaults above.</summary>
    public static int BattleTimeOf(Map map, GameMode mode)
    {
        if (battleTimes != null && battleTimes.TryGetValue(map, out var t) && t > 0) return t;
        if (defaultMapBattleTimes.TryGetValue(map, out t)) return t;
        if (defaultModeBattleTimes.TryGetValue(mode, out t)) return t;
        return defaultBattleTime;
    }
    public static Dictionary<Map, MapConfig> mapConfigs = new Dictionary<Map, MapConfig>();
    public static List<DailyReward> dailyRewards;
    public static List<TF2Class> robotCanHoldBomb = new List<TF2Class>() { TF2Class.demoman, TF2Class.heavy, TF2Class.pyro, TF2Class.scout, TF2Class.sniper, TF2Class.soldier };
    public static List<QCData> QcDatas;
    public static List<string> randomBotName = new List<string> {"Hello", "Titi_VIP", "My_Love", "fist_player", "Perter179", "ha_phuong", "alex128",
        "prefer110", "RichHunter", "botbot", "NoName", "hahahaha", "vclNhan", "athur", "dragon", "noname", "ImWinner",
        "BuonCuaAnh", "Hunter", "KingMan", "Nhan0804", "LetGo", "hao3", "LoveYou", "KingDragon", "KingHorse", "LionKing",
        "NoBody", "WanaCry", "HiGuy", "NotProblem", "Wolf", "Horse", "Deer", "Tiger", "Dragon", "BoxGaming", "MixiGaming",
        "Beast", "ImBot", "DontKillMe", "Im_nood", "IronMan", "Hurt", "SpiderMan", "BatMan", "SuperMan", "nhabao", "DontShoot",
        "KKK_K", "VaiNoi", "DontAskMe", "KillNow", "Killer", "nobody", "please", "new_player", "doggy", "Kiril", "Greg", "Tadic",
        "Perter", "Liverpool", "Arsenal", "ManC", "Violet", "Vanhel", "LeeJHon", "vltrym", "last_player", "nonono", "bomman",
        "DucThang", "KhanhHuyen", "TramTram", "Haizz", "okBabe", "manasd", "ndndnd", "doitoicodon", "emra", "wolfman", "noproblem",
        "byebye", "good_bye", "noname", "foxx", "noman", "please", "ricky", "star", "katy", "trang", "huyen", "hihi", "dont", "fire",
        "slower", "theflash", "GoHome", "manofUSA", "Ineeddola", "hensome", "wibu", "Doraemon", "Nobita", "Xuka", "Xizuka", "Chaien",
        "Suneo", "Conan", "smasam", "sony", "sonic", "RioMan", "stop", "let_go", "Thoia", "Thiago", "Messi", "Ronaldo", "PickQue", "Congvinh", "HuyenTrang", "Lookso", "FFFF", "OMG141", "Simon72", "Napoleon10", "Misisi", "lalalall", "khnsu", "muoscy", "nanci", "Exo99", "BTS1975", "1977Vlog", "Botbotoo", "Frienfly", "Hehehe", "hoho", "hahah", "vclMl", "Lobanhmy", "traxanh", "vloggly", "huhu", "Tramy", "TraMy99", "Antmannn", "Summer", "Spring", "Auth", "realMan", "Winter", "SoHot", "ItMe", "Vclll",
        "Haizz", "Loki1441", "Tankkkk", "meoMeomao", "LmaoLmao"
    };

    public static TauntConfig GetTauntConfig(Taunt taunt)
    {
        if (tauntConfigs.TryGetValue(taunt, out var tauntConfig))
        {
            return tauntConfig;
        }
        else
        {
            tauntConfig = Resources.Load<TauntConfig>($"Config/Taunts/{taunt}");
            tauntConfigs.Add(taunt, tauntConfig);
            return tauntConfig;
        }
    }
    
    /// <summary>Stats for the boss / zombie attacks until Title Data weapon_stats has them (do not add them before the
    /// build with lenient title-data parsing is on the store). Cloned from Fists so every field is set like a normal melee.</summary>
    public static WeaponStats DefaultAiWeaponStats(WeaponId id)
    {
        WeaponStats s = null;
        if (weaponStats != null && weaponStats.TryGetValue(WeaponId.Fists, out var fists))
            s = Newtonsoft.Json.JsonConvert.DeserializeObject<WeaponStats>(Newtonsoft.Json.JsonConvert.SerializeObject(fists));
        if (s == null) s = new WeaponStats { interval = 1f };
        switch (id)
        {
            case WeaponId.HalePunch: s.minDamage = 50; s.maxDamage = 80; s.interval = 0.9f; break;
            case WeaponId.YetiPunch: s.minDamage = 60; s.maxDamage = 90; s.interval = 1.0f; break;
            case WeaponId.Zombie_Attack: s.minDamage = 20; s.maxDamage = 30; s.interval = 1f; break;
        }
        s.damage = (s.minDamage + s.maxDamage) / 2f;
        return s;
    }

    /// <summary>Boss stats used until Title Data character_stats has an entry for the boss (do not add one before
    /// the build with lenient title-data parsing is on the store). Speed: Heavy's + 25%, already converted like the others.</summary>
    public static CharacterStats DefaultBossStats(TF2Class tf2Class)
    {
        float heavySpeed = characterStats != null && characterStats.TryGetValue(TF2Class.heavy, out var h) ? h.speed / 1.75f : 3f;
        return new CharacterStats
        {
            characterClass = tf2Class,
            // red team wins ~20% (Tho, 5 Dec 2026). Calibrated on Tho's matches at 10000/12000: red almost never
            // won, the boss kept 1/3-1/2 of its health, so a team of 5 really deals only ~5000-6700 over the 180 s
            // (a weapon-stats estimate gave ~28k: bots fight the melee boss far below their paper DPS).
            // 20% win = HP at the 80th percentile of damage dealt (+-25% between teams) = ~1.2x the median ~5800.
            maxHealth = tf2Class == TF2Class.yeti ? 7500 : 7000,
            speed = heavySpeed * 1.25f, // aggressive: clearly faster than a Heavy
        };
    }

    public static CharacterConfig GetCharacterConfig(TF2Class tf2Class)
    {
        if (characterConfigs.TryGetValue(tf2Class, out var characterConfig))
        {
            return characterConfig;
        }
        else
        {
            characterConfig = Resources.Load<CharacterConfig>($"Config/Characters/{tf2Class}");
            // bosses (hale, yeti) are not in Title Data character_stats: keep the stats of their config asset
            if (characterStats != null && characterStats.TryGetValue(tf2Class, out var stats))
            {
                characterConfig.characterStats = stats;
                characterConfig.characterStats.speed = stats.speed / 1.75f;
            }
            else if (characterConfig.characterStats == null)
            {
                // stats are not serialized in the config asset: bosses without Title Data entry get code defaults
                characterConfig.characterStats = DefaultBossStats(tf2Class);
            }
            characterConfigs.Add(tf2Class, characterConfig);
            return characterConfig;
        }
    }

    public static Team GetEnemyTeam(Team team)
    {
        Team refTeam;
        refTeam = team == Team.red ? Team.blue : Team.red;
        return refTeam;
    }

    public static ItemConfig GetItemConfig(ItemId itemId)
    {
        if (itemConfigs.TryGetValue(itemId, out var itemConfig))
        {
            return itemConfig;
        }
        else
        {
            return null;
        }
    }
    
    public static List<ItemConfig> GetItemConfigs(ItemType itemType)
    {
        List<ItemConfig> listItems = new List<ItemConfig>();
        foreach (var itemConfig in itemConfigs)
        {
            if(itemConfig.Value.slot == itemType) listItems.Add(itemConfig.Value);
        }

        return listItems;
    }
    
    public static List<ItemConfig> GetItemConfigsByClassAndType(ItemType itemType, TF2Class tf2Class)
    {
        List<ItemConfig> listItems = new List<ItemConfig>();
        foreach (var itemConfig in itemConfigs)
        {
            if(itemConfig.Value.slot == itemType && itemConfig.Value.tf2Classes.Contains(tf2Class)) listItems.Add(itemConfig.Value);
        }
        return listItems;
    }

    public static UserItem CreateUserItem(ItemInstance itemInstance)
    {
        UserItem item = new UserItem()
        {
            itemId = (ItemId)Enum.Parse(typeof(ItemId), itemInstance.ItemId),
            itemInstance = itemInstance
        };

        return item;
    }

    public static Taunt GetTauntFromItemId(ItemId itemId)
    {
        if (!itemId.ToString().StartsWith("taunt")) return Taunt.None;
        string s = itemId.ToString().Remove(0, 6);
        Taunt taunt = (Taunt)Enum.Parse(typeof(Taunt), s);
        return taunt;
    }

    public static CharacterPref GetBotPref(TF2Class tf2Class)
    {

        CharacterConfig characterConfig = GetCharacterConfig(tf2Class);
        Dictionary<ItemType, ItemId> items = new Dictionary<ItemType, ItemId>();
        for (int i = 0; i < characterConfig.defaultWeapons.Length; i++)
        {
            if (characterConfig.defaultWeapons[i] != WeaponId.None)
            {
                ItemType itemType = (ItemType)Enum.Parse(typeof(ItemType), ((WeaponType)(i + 1)).ToString());
                ItemId itemId = (ItemId)Enum.Parse(typeof(ItemId), characterConfig.defaultWeapons[i].ToString());
                items.Add(itemType, itemId);
            }
        }

        return new CharacterPref()
        {
            tF2Class = tf2Class,
            itemLoadOut = items
        };

    }

    /// <summary>Co-op modes against AI (robots, boss, zombies): every player is on the red team, no bots fill the
    /// enemy team from the room size, and only half the room size can join.</summary>
    public static bool IsCoopMode(GameMode m) => m == GameMode.MannVsMachine || m == GameMode.JungleBoss || m == GameMode.Zombie;

    public static bool CheckSelectMap(Map map)
    {
        int cost = GetTicketCost(map);
        if (cost <= 0) return true;
        var user = GameManager.instan != null ? GameManager.instan.userData : null;
        return user != null && user.GetAnyStickerWithMap(map, cost) != null;
    }

    /// <summary>Maps made free by Title Data "free_map" (a list of map names, e.g. every Xmas map at Christmas), on top
    /// of the maps that are free by default. Empty when the key is missing. Free maps come first in PopupSelectMap.</summary>
    public static HashSet<Map> freeMaps = new HashSet<Map>();

    /// <summary>Free through Title Data "free_map" (not one of the maps that are free anyway).</summary>
    public static bool IsFreeByEvent(Map map) => freeMaps.Contains(map);

    /// <summary>Maps hidden by Title Data "hidden_map" (same format as "free_map": a JSON array or names separated by
    /// commas; unknown names are skipped), e.g. a map that crashes until a fixed build is out. Their cards are taken out
    /// of PopupSelectMap, they are never a fallback map (FirstMapOf), rooms on them cannot be joined, and a solo match
    /// that still asks for one plays the mode's first map. Empty when the key is missing.</summary>
    public static HashSet<Map> hiddenMaps = new HashSet<Map>();

    public static bool IsHidden(Map map) => hiddenMaps.Contains(map);

    /// <summary>This build has the map's scene and Title Data does not hide it.</summary>
    public static bool IsPlayable(Map map) => !hiddenMaps.Contains(map) && Application.CanStreamedLevelBeLoaded(map.ToString());

    /// <summary>Tickets needed to play a map (0 = free): 0 for the maps in Title Data "free_map", else from mapConfigs
    /// (Title Data "map_config" or the defaults below).</summary>
    public static int GetTicketCost(Map map)
    {
        if (freeMaps.Contains(map)) return 0;
        if (mapConfigs.TryGetValue(map, out var cfg) && cfg != null)
            return cfg.requireStick ? Mathf.Max(1, cfg.stickPerPlay) : 0;
        foreach (var d in DefaultTicketCosts) if (d.map == map) return d.cost;
        return 0;
    }

    /// <summary>The first map of a game mode (card order) that is in this build and not hidden ("hidden_map"); a room's
    /// map that cannot be loaded falls back to it (rooms made with the old default Map_ARN_Tumble, no longer in the build,
    /// hung on "Waiting for other players").</summary>
    public static Map FirstMapOf(GameMode mode)
    {
        foreach (var e in DefaultTicketCosts) if (e.mode == mode && IsPlayable(e.map)) return e.map;
        foreach (var e in DefaultTicketCosts) if (IsPlayable(e.map)) return e.map;
        return Map.BrawlScene;
    }

    /// <summary>Default ticket price per map, in the order of the cards in PopupSelectMap: in each game mode the first
    /// 3 maps are free, the next 3 cost 1, 2 and 3 tickets, all the others 5. Boss Battle and Zombie have no free map:
    /// 1, 2, 3, then 5.
    /// Title Data "map_config" overrides a map; maps it does not list keep these defaults (ApplyMapTicketDefaults).
    /// Title Data "free_map" makes more maps free on top of these (freeMaps).</summary>
    static readonly (GameMode mode, Map map, int cost)[] DefaultTicketCosts =
    {
        (GameMode.Competitive, Map.BrawlScene, 0),
        (GameMode.Competitive, Map.BrawlScene_2, 0),
        (GameMode.Competitive, Map.Map_Brawl_ShowDown, 0),
        (GameMode.Competitive, Map.Map_Brawl_Cavern, 1),
        (GameMode.Competitive, Map.Map_Brawl_FrostPeak, 2),
        (GameMode.Competitive, Map.Map_Brawl_JingleSquare, 3),
        (GameMode.Competitive, Map.Map_Brawl_LanternEve, 5),
        (GameMode.Competitive, Map.Map_Brawl_SunTemple, 5),
        (GameMode.Competitive, Map.Map_Brawl_MagmaRift, 5),
        (GameMode.Competitive, Map.Map_Brawl_SteelYard, 5),
        (GameMode.Competitive, Map.Map_Brawl_CircusRing, 5),
        (GameMode.Competitive, Map.Map_Brawl_CraterBase, 5),
        (GameMode.Competitive, Map.Map_Brawl_GlowshroomBog, 5),
        (GameMode.Competitive, Map.Map_Brawl_MarbleAgora, 5),
        (GameMode.Competitive, Map.Map_Brawl_CandyPlaza, 5),
        (GameMode.Competitive, Map.Map_Brawl_CoralKingdom, 5),
        (GameMode.Competitive, Map.Map_Brawl_BaobabGrove, 5),
        (GameMode.Competitive, Map.Map_Brawl_SakuraShrine, 5),
        (GameMode.Competitive, Map.Map_Brawl_CreeksideForts, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_CTF, 0),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_GemHeist, 0),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_BambooRaid, 0),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_GoldRush, 1),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_FrostVault, 2),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_PresentHeist, 3),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_MidnightGifts, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_ScarabVault, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_ObsidianKeep, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_BigTopRaid, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_MoonRockRaid, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_ToadstoolRaid, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_AmphoraHeist, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_CookieHeist, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_PearlHeist, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_SafariRaid, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_ShrineHeist, 5),
        (GameMode.CaptureTheFlag, Map.Map_Brawl_FortRaid, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_Koth, 0),
        (GameMode.KingOfTheHill, Map.Map_Brawl_CrystalCrown, 0),
        (GameMode.KingOfTheHill, Map.Map_Brawl_MoonAltar, 0),
        (GameMode.KingOfTheHill, Map.Map_Brawl_SheriffSquare, 1),
        (GameMode.KingOfTheHill, Map.Map_Brawl_GlacierThrone, 2),
        (GameMode.KingOfTheHill, Map.Map_Brawl_TreeTopHill, 3),
        (GameMode.KingOfTheHill, Map.Map_Brawl_StarlightHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_ObeliskHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_CalderaCrown, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_RingmasterHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_TranquilityHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_MireCrown, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_OracleHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_FrostingHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_TridentCrown, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_TermiteHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_PagodaHill, 5),
        (GameMode.KingOfTheHill, Map.Map_Brawl_CreekCrown, 5),
        (GameMode.Payload, Map.Map_Brawl_CrystalRail, 0),   // replaces the hand-made Map_Brawl_Payload (retired Nov 2026)
        (GameMode.Payload, Map.Map_Brawl_MoonRail, 0),
        (GameMode.Payload, Map.Map_Brawl_BambooLine, 0),
        (GameMode.Payload, Map.Map_Brawl_DynamiteTrail, 1),
        (GameMode.Payload, Map.Map_Brawl_FrozenRail, 2),
        (GameMode.Payload, Map.Map_Brawl_SleighRide, 3),
        (GameMode.Payload, Map.Map_Brawl_NightExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_NileExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_LavaLine, 5),
        (GameMode.Payload, Map.Map_Brawl_CircusTrain, 5),
        (GameMode.Payload, Map.Map_Brawl_LunarExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_BayouExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_HarborLine, 5),
        (GameMode.Payload, Map.Map_Brawl_CaramelExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_TidalExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_SavannaExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_SakuraExpress, 5),
        (GameMode.Payload, Map.Map_Brawl_TimberExpress, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_MvM, 0),
        (GameMode.MannVsMachine, Map.Map_Brawl_IronGrove, 0),
        (GameMode.MannVsMachine, Map.Map_Brawl_CrystalFactory, 0),
        (GameMode.MannVsMachine, Map.Map_Brawl_MoonbaseSiege, 1),
        (GameMode.MannVsMachine, Map.Map_Brawl_IcebreakerPass, 2),
        (GameMode.MannVsMachine, Map.Map_Brawl_ToyWorkshop, 3),
        (GameMode.MannVsMachine, Map.Map_Brawl_CandleWorks, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_DuneFoundry, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_CinderWorks, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_ClockworkFair, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_OrbitalWorks, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_SwampMill, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_BronzeForge, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_ToffeeFactory, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_AbyssWorks, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_RangerStation, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_LanternWorks, 5),
        (GameMode.MannVsMachine, Map.Map_Brawl_OutpostWorks, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_HaleJungle, 1),
        (GameMode.JungleBoss, Map.Map_Brawl_RedRockPit, 2),
        (GameMode.JungleBoss, Map.Map_Brawl_LunarColossus, 3),
        (GameMode.JungleBoss, Map.Map_Brawl_YetiGlacier, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_SnowGlobe, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_YetiEve, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_PharaohsCourt, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_EmberThrone, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_StrongmanArena, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_StardustArena, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_RotwoodArena, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_TitanTerrace, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_GumdropArena, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_AtlantisArena, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_LionsDen, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_KomainuCourt, 5),
        (GameMode.JungleBoss, Map.Map_Brawl_StockadeArena, 5),
        (GameMode.Zombie, Map.Map_Brawl_ZombieYard, 1),
        (GameMode.Zombie, Map.Map_Brawl_MoonGraveyard, 2),
        (GameMode.Zombie, Map.Map_Brawl_FrostbiteHollow, 3),
        (GameMode.Zombie, Map.Map_Brawl_CandyCaneAlley, 5),
        (GameMode.Zombie, Map.Map_Brawl_SilentNight, 5),
        (GameMode.Zombie, Map.Map_Brawl_MummyValley, 5),
        (GameMode.Zombie, Map.Map_Brawl_AshenHollow, 5),
        (GameMode.Zombie, Map.Map_Brawl_HauntedFair, 5),
        (GameMode.Zombie, Map.Map_Brawl_DarkSideCrater, 5),
        (GameMode.Zombie, Map.Map_Brawl_GhoulBayou, 5),
        (GameMode.Zombie, Map.Map_Brawl_NecropolisSteps, 5),
        (GameMode.Zombie, Map.Map_Brawl_RottenSweets, 5),
        (GameMode.Zombie, Map.Map_Brawl_GhostReef, 5),
        (GameMode.Zombie, Map.Map_Brawl_BonePlains, 5),
        (GameMode.Zombie, Map.Map_Brawl_HauntedTemple, 5),
        (GameMode.Zombie, Map.Map_Brawl_GhostFort, 5),
        // retired from the map selection (Nov 2026, one map per art theme per mode; scenes still in the build so rooms
        // made by older clients load): Oasis, DustyCanyon, BambooTemple, MoonMaze, LunarVault, BambooShrine, MineExpress,
        // RobotRidge, HaleMesa, DustDevil, FrontierOutpost, BigfootGulch, StompingGrounds, YetiHollow, MoonlitDen,
        // GhoulMine, CryptTunnels, LastLight, DeadCrater, and the Mix-theme desert maps FrontierRuins, BorderSiege,
        // CrossroadRuins, FrontierConvoy, LastStand, and the hand-made Map_Brawl_Payload (see BrawlMapBuilder.Retired)
    };

    /// <summary>The boss each Boss Battle (JungleBoss) map is played against: 5 Hale maps, 5 Yeti maps.</summary>
    public static readonly Dictionary<Map, TF2Class> bossOfMap = new Dictionary<Map, TF2Class>
    {
        { Map.Map_Brawl_HaleJungle, TF2Class.hale },
        { Map.Map_Brawl_HaleMesa, TF2Class.hale },
        { Map.Map_Brawl_DustDevil, TF2Class.hale },
        { Map.Map_Brawl_RedRockPit, TF2Class.hale },
        { Map.Map_Brawl_FrontierOutpost, TF2Class.hale },
        { Map.Map_Brawl_LunarColossus, TF2Class.yeti },
        { Map.Map_Brawl_YetiHollow, TF2Class.yeti },
        { Map.Map_Brawl_BigfootGulch, TF2Class.yeti },
        { Map.Map_Brawl_MoonlitDen, TF2Class.yeti },
        { Map.Map_Brawl_StompingGrounds, TF2Class.yeti },
        { Map.Map_Brawl_YetiGlacier, TF2Class.yeti },
        { Map.Map_Brawl_SnowGlobe, TF2Class.yeti },
        { Map.Map_Brawl_YetiEve, TF2Class.yeti },
        { Map.Map_Brawl_PharaohsCourt, TF2Class.hale },
        { Map.Map_Brawl_EmberThrone, TF2Class.hale },
        { Map.Map_Brawl_StrongmanArena, TF2Class.hale },
        { Map.Map_Brawl_StardustArena, TF2Class.hale },
        { Map.Map_Brawl_RotwoodArena, TF2Class.hale },
        { Map.Map_Brawl_TitanTerrace, TF2Class.hale },
        { Map.Map_Brawl_GumdropArena, TF2Class.hale },
        { Map.Map_Brawl_AtlantisArena, TF2Class.hale },
        { Map.Map_Brawl_LionsDen, TF2Class.hale },
        { Map.Map_Brawl_KomainuCourt, TF2Class.hale },
    };

    public static TF2Class BossOfMap(Map map) => bossOfMap.TryGetValue(map, out var b) ? b : TF2Class.hale;

    /// <summary>Adds the default ticket config for every map mapConfigs does not have yet (called after Title Data is read).</summary>
    public static void ApplyMapTicketDefaults()
    {
        foreach (var d in DefaultTicketCosts)
        {
            if (mapConfigs.ContainsKey(d.map)) continue;
            mapConfigs[d.map] = new MapConfig { gameMode = d.mode, map = d.map, requireStick = d.cost > 0, stickPerPlay = d.cost };
        }
    }
    
    // public static ItemConfig GetStickerWithMap(Map map)
    // {
    //     foreach (var itConfig in itemConfigs.Values)
    //     {
    //         if (itConfig != null && itConfig.slot == ItemType.sticker && itConfig.catalogItem.Tags != null && itConfig.catalogItem.Tags.Contains(map.ToString()))
    //         {
    //             return itConfig;
    //         }
    //     }
    //     return null;
    // }

    public static Medal GetMedal(int score)
    {
        Medal medal = Medal.Newbie;
        int best = int.MinValue;
        foreach (var md in medals)
        {
            if (score >= md.Value.exp && md.Value.exp >= best)
            {
                best = md.Value.exp;
                medal = md.Key;
            }
        }
        return medal;
    }

    /// <summary>Player level: every scorePerLevel points of the rank score (userData.score, the same score as medals) = 1 level.
    /// 50 = about 2 matches: a match gives (win 3 / draw 2 / lose 1) x maxPlayer (10) + (kills + damage/100)/2 - deaths, about 20-30 points on average.
    /// Overridable from PlayFab Title Data key "score_per_level".</summary>
    public static int scorePerLevel = 50;

    /// <summary>Level at which each game mode unlocks (ModeUnlock). Competitive is always open.
    /// Defaults (Nov 2026, Tho) with scorePerLevel 50 (about 20-25 points a match for a new player, 1 level = ~2 matches):
    /// CTF Lv 2, KOTH Lv 3, Payload Lv 5, MvM Lv 8, Boss Battle Lv 15, Zombie Lv 20.
    /// Overridable from PlayFab Title Data key "mode_unlock_level", e.g. {"CaptureTheFlag":2,"KingOfTheHill":3,"Payload":5,"MannVsMachine":8,"JungleBoss":15,"Zombie":20}.</summary>
    public static Dictionary<GameMode, int> modeUnlockLevels = new Dictionary<GameMode, int>
    {
        { GameMode.Competitive, 1 },
        { GameMode.CaptureTheFlag, 2 },
        { GameMode.KingOfTheHill, 3 },
        { GameMode.Payload, 5 },
        { GameMode.MannVsMachine, 8 },
        { GameMode.JungleBoss, 15 },
        { GameMode.Zombie, 20 },
    };

    /// <summary>Level from a rank score; level 1 at 0 points.</summary>
    public static int GetLevel(int score) => Mathf.Max(0, score) / Mathf.Max(1, scorePerLevel) + 1;

    /// <summary>Points needed to reach a level (level 1 = 0).</summary>
    public static int GetLevelScore(int level) => Mathf.Max(0, level - 1) * Mathf.Max(1, scorePerLevel);

    /// <summary>Progress 0..1 inside the current level.</summary>
    public static float GetLevelProgress(int score)
    {
        int per = Mathf.Max(1, scorePerLevel);
        return (Mathf.Max(0, score) % per) / (float)per;
    }

    public static string GetRandomBotName()
    {
        return randomBotName[Random.Range(0, randomBotName.Count)];
    }

}


public class MedalExp
{
    public Medal medal;
    public int exp;
}

public enum Medal: int
{
    Newbie = 0,
    iron_ugc,
    iron_1,
    iron_2,
    iron_3,

    steel_ugc,
    steel_1,
    steel_2,
    steel_3,

    silver_ugc,
    silver_1,
    silver_2,
    silver_3,

    gold_ugc,
    gold_1,
    gold_2,
    gold_3,

    platinum_ugc,
    platinum_1,
    platinum_2,
    platinum_3,
}

public class MapConfig
{
    public GameMode gameMode;
    public Map map;
    public int maxPerDay;
    public bool requireStick;
    public int stickPerPlay;
}


public class QCData
{
    public TF2Class tf2Class;
    public string imageUrl;
    public string content;
    public string direction;
}
