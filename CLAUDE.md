# Brawl Fortress — notes for Claude Code

Handoff from a long claude.ai session (Nov 2026). Unity 6000.3.10f1 mobile TPS, a third-person remake of Tho's FPS
project TF2_AI (E:\UnityProjects\TF2_AI). Photon PUN 2, PlayFab (title F08BD), AdMob, Cinemachine, Behavior Designer,
FlatKit (toon shading), DOTween. Windows, Rider.

## Working with Tho
- **Always answer in Vietnamese.** He is technical and direct.
- When asking him to change a setting, give its **exact label or config key** (e.g. Title Data key `max_death_time`,
  WeaponConfig field `Bullet Speed Scale`), never a paraphrase.
- Game setting is the **1960s-70s** (TF2-like): wood, painted/enamelled metal, canvas, incandescent lamps. Nothing modern.
  Tho removed props that looked modern: triangular hazard / warning signs, black-yellow hazard stripes. Check every new
  prop against the era before building it (no road signs, plastic, safety markings, modern equipment).
- Art direction: Brawl Stars-like — chunky, bright, readable; square blocky UI (GUI PRO Kit frames), not glossy.
- Safe area: everything readable/usable stays inside the notch-safe area (landscape: left/right only); only decoration
  may reach the screen edges.

## Safety rules learned the hard way
- **Check you are in this project before any write.** Another Unity project (`E:\UnityProjects\Fish Sort`) is often open
  and MCP tools have jumped to it several times. Guard every editor command with
  `if (!Application.dataPath.Contains("Brawl Fortress")) return;`.
- **FlashScene** (`Assets/Scenes/FlashScene.unity`): Tho never leaves his own edits there unsaved. If it shows unsaved
  changes you did not make, close it without saving. To test in Play mode start from FlashScene via
  `EditorSceneManager.playModeStartScene` instead of opening it (opening it marks it dirty); reset it to null afterwards.
  3 Dec 2026: the "anim home" commit (1 Dec) had FlashScene rewritten by a non-Unity serializer (runtime fields such as
  `m_CallsDirty`, button calls as one-line `{m_Target: ..., m_TargetAssemblyTypeName: LoginManager, Assembly-CSharp, ...}`:
  the comma breaks the YAML, Unity lost every method name) -> no login / sign-up button did anything. Restored from
  8cce9ec3e. Never write a scene / prefab with a YAML tool; after any scene save, check `m_MethodName:` is not empty.
- Never save or discard another unsaved scene without asking.
- `Assets/SimpleLocalization/Resources/Localization/Main.csv` must keep **CRLF** line endings (the parser splits on
  `Environment.NewLine`; LF broke every string in the editor once). Columns: Key, English, Russian, Thai, Spanish, Vietnamese.
  No commas inside values.
- Write files with a retry (Unity locks them while compiling); normalise CRLF before matching text anchors.

## Live config (PlayFab Title Data) — players reopen the game to get new values
Balance and switches live in Title Data; the code has fallbacks. Keys in use (non-exhaustive):
`weapon_stats` (player weapon stats; interval etc. are ONLY here, no code fallback), `battle_map_times`,
`default_battle_time`, `base_death_time` / `max_death_time` (respawn wait, default 8 / 12 s), `mode_unlock_level`,
`multiplay`, `max_ticket_ads_per_day`, `admob_ids` (per platform: inter, rewarded, app_open, mrec, banner),
`show_mrec_matching`, `show_inter_back_home` (bool, default true; name kept for old builds: since Nov 2026 it switches the
  end-of-match interstitial shown when the player closes the reward popup (`PopupReward`, Claim) with a plain claim; no
  interstitial after the x2 rewarded ad, none on the Home buttons of the scoreboard / MedalScene any more; the
  scoreboard no longer leaves on its own: the 30 s auto-quit `PopupScoreBoard.WaitAutoQuickGame` was removed, Nov 2026,
  the player taps Home),
  `show_inter_die`, `cart_payload_speed_scale` (number, default 1:
  multiplies the Payload cart speed on every map after it is fitted to the track), `bush_hp` (number, default 250:
  health of one grass clump; explosions / fire tear it at 0; rockets deal 80-100), `mvm_tank_hp` (number, default
  **20000**: health of the Mann vs Machine tank for a 120 s ride to the bomb hole; `TankBomb.ApplyConfigHealth` (in
  Awake: TankBomb is disabled until the wave) scales it by the map's own ride time, track length along the Bezier
  samples / (CoasterfollowerAdv `speedFactor` 0.008 m per 0.02 s step = 0.4 m/s), clamped x0.5..2, logs `[TankBomb]
  ride ... -> tank health ...`. Generated MvM tracks ~37-62 m = 93-155 s -> ~15.5k-26k. Dec 2026: the scenes' fixed
  30000 = red almost never won; Tho wants red to win ~30%, strong teams more. 20000 (~170 HP per s of ride for a red
  team of 5 players / bots) is an estimate (weapon_stats are only on PlayFab), tune it with the key. Old builds keep
  30000. Not yet compiled in Unity (MCP was on Fish Sort) nor seen in a match), `free_map` (default missing / null:
  a list of map enum names that become free on top of the default free maps, e.g. `["Map_Brawl_JingleSquare",
  "Map_Brawl_LanternEve"]` for Christmas; a JSON array or names separated by commas; unknown names are skipped; old
  builds do not read this key, so it may list new map ids; free maps show first in PopupSelectMap), `hidden_map` (same
  format as `free_map`, default missing: maps taken out of the game, e.g. one that crashes until a fixed build is out;
  `ConfigManager.hiddenMaps` / `IsHidden` / `IsPlayable`: PopupSelectMap drops their cards (and a selection on one moves
  to the mode's first visible map), `FirstMapOf` skips them, a room on one cannot be joined and a guest leaves when the
  host picks one (`UIRoomItem.UnavailableReason`, message `room_map_hidden`), a solo match that still asks for one plays
  the mode's first map (`ArenaManager.WaitLoadMap`, OfflineMode only). Old builds do not read it. Checked in Play mode
  with Map_Brawl_Payload + Map_Brawl_MoonRail hidden), `ticket_offer_packs` (2 Dec 2026; list of pack ItemIds, same
  format as `free_map`, default `["brawl_valley_pack_1"]` = Gold Pack: the IAP pack banner (`UIPackBanner`) under
  `PopupTicketNotEnough` shows the FIRST available one; `PackOffer.IsAvailable` = in the catalog with packData, not
  expired, and not a once-only pack the player owns. Every bought pack lands in the inventory, so a pack is once-only
  only through catalog CustomData `"once": true` in packData (first purchase pack always). Bought from the banner and the
  map now affordable -> the popup closes and goes on (`onGranted`). Prefab parts built by `Tools/UI/Setup Ticket Popups`
  (also the "xN" on the ticket icon of PopupTicketNotEnough and of PopupConfirm via `TicketPrice.Confirm`). Checked in
  Play mode (Home); a real purchase not tried).
- **Event pack offer** (2 Dec 2026): `PopupEventPack` (Resources/Popups, made by `Tools/UI/Setup Event Pack Popup` from
  PopupMapInfo's prefab, content built at runtime) sells ONE pack (default `brawl_valley_pack_season`) at most once per
  event. Title Data `event_pack` = one object or a list: `{"id","name","start","end"}` + optional `pack`, `discount`
  (tag %, default 50), `art`. Dates ISO with a zone (none = UTC; a date-only `end` = to the end of that day) or unix s.
  `name` may be a Main.csv key (`event_xmas`, `event_newyear`, `event_summer`, `event_halloween`, `event_thanksgiving`).
  Code default: Xmas, 2 Dec 2026 -> end of 26 Dec 2026 (+07). Art = `Resources/Events/<Xmas|NewYear|Summer|Halloween|
  Thanksgiving>` picked by the id (case / `_` / spaces ignored, "christmas", "xmas_2027" work). `event_pack_every_matches`
  (default 3): Home opens it when the game opens and every N returns from a match (`EventPack.ShouldShowOnHome`).
  Bought = an inventory instance of the pack with PurchaseDate in [start, end) or the device record (PlayerPrefs
  `event_pack_bought`, key id|start): same id next year = new dates = can buy again. The pack is shown in the store /
  ticket banner only while its event runs and it is not bought (`PackOffer.IsAvailable`), with the event countdown.
  Struck-out price = store price / (1 - discount), written like the store string (`UIPackItem.PriceTextScaled`).
  Checked in Play mode (Home, fake store prices); a real purchase not tried. The panel has `SafeAreaIgnore` (Tho: centred
  on the screen; `Fit` shrinks it to clear a notch on both sides; in the editor `Screen.safeArea` is wrong, 2048x1536,
  and SafeAreaInset shifted it left). Buy button = `Assets/UI/EventPack/Btn_Buy_Green.png`, a 4-side sliced copy of the
  kit's green button (the kit one squashed its corners at 92 px), Pixels Per Unit Multiplier 1.55.
- **Do not add new mode / weapon / map ids to Title Data until a store build that parses Title Data leniently is out**
  (old builds choke on unknown enum names). This includes `Map_Brawl_FrostPeak` and the Yeti boss maps.
- Changes Tho still has to make on PlayFab: `battle_map_times`: Payload maps 210 (Map_Brawl_Payload 240), MvM maps 360
  (`weapon_stats` Sniperrifle `interval` 1.75 and Minigun `interval` 0.083 are live since Nov 2026).
- **Reload** (28 Nov 2026): the times are ONLY in `weapon_stats` (`delayReload`, `timeReload` per bullet, `delayFinishReload`;
  no code fallback; bots and MvM robots read the same stats). A reload starts when the clip is empty and locks the gun for
  `delayReload` + clip x `timeReload` (when > 0) + `delayFinishReload`; the reload pose (animator `UpperState` 2) lasts the
  first two terms. Guns with `inventorySize` 0 (Sniperrifle, Minigun, Flamethrower, MedicGun) never reload. Proposed to
  Tho (delayReload / timeReload / delayFinishReload, fitted to the TPS reload clips; not yet on PlayFab when written):
  GrenadeLauncher 0.3 / 0.35 / 0.2 (5.15 -> 2.6 s, clip 2.41 s), StickybombLauncher 0.3 / 0.4 / 0.3 (6.45 -> 3.8),
  Shotgun 0.3 / 0.38 / 0.2 (5.45 -> 2.78), Scattergun 0.3 / 0.33 / 0.2 (5.45 -> 2.48), Pistol 0.85 / 0 / 0.3 (1.55 ->
  1.15), Revolver and Smg 1.25 / 0 / 0.2 (1.55 -> 1.45, their 1.67 s clip was cut at 0.75 s), BlackBox 0.5 / 0.5 / 0.3;
  RocketLauncher (2.8 s) and SyringeGun (0.8 s) unchanged. Controllers changed for it: Engineer Primary reload state speed
  1.2 (3.125 s clip -> 2.6 s), Scout Primary reload uses the per-shell loop clip (the start clip froze on its last frame),
  Pyro Secondary reload leaves on `UpperState` != 2 (was `BodyState` != 2: it restarted all the time). Not seen in a match.
- **Shooting during a reload** (2 Dec 2026, Tho: like Brawl Stars): a gun reloaded bullet by bullet (`timeReload` > 0:
  GrenadeLauncher, StickybombLauncher, Shotgun, Scattergun, RocketLauncher, BlackBox) fires as soon as one bullet is in
  (`Gun.CanInterruptReload`, `ReadyToFire`; the shot stops the reload: `InterruptReload`). The reload then restarts by
  itself after the shot (`resumeReload`, until the clip is full) but only once the shot's cooldown is over: start delay
  = max(`delayReload`, `interval`). Do not drop that wait: a bullet comes back faster than the gun fires (0.35-0.65 s vs
  0.6-1.0 s), so spamming would never run dry; with it one shot per `interval` + `timeReload`, about the same sustained
  rate as the old full lock-out. Magazine reloads (`timeReload` 0: Pistol, Revolver, Smg, SyringeGun) still lock the gun.
  Bots do not use it (`Attack` waits while `fpsState` is Reloading). `Gun.ReloadProgress` now counts the bullets really
  in (0 during the start delay) so the ammo bar never shows a bullet that cannot be fired. Checked in a solo match
  (BrawlScene, Demoman, taps by script, live stats 0.75 / 0.65 / 0.5): shot with 2 of 6 in, next bullet 1.47 s later,
  full again 4.6 s later. Not tried: on a phone, hold weapons, multiplayer.

## Networking notes
- Connect only through `LobbyManager.ConnectTo(region)` (ConnectUsingSettings with a copied AppSettings +
  FixedRegion). `PhotonNetwork.ConnectToRegion` does not set the AppId -> InvalidAuthentication after every launch.
- Solo matches use Photon **OfflineMode**; while offline Photon reports IsConnected = true. `LobbyManager.LeaveOfflineMode()`
  drops it in Home (never while a solo match is starting).
- The Find a game button is always shown; when offline it offers Retry (PopupConfirm + PopupWaitingFocus spinner).

## In-match HUD (Brawl Stars style, Nov 2026)
- Overhead bar = `OverheadBarView` (Assets/Scripts/UI), built at runtime by `HeaderUIForFun` over each character
  prefab's old bar on its world canvas (scale 0.002: 1 unit = 2 mm). Look in `Resources/UI/OverheadBarStyle`:
  chunky rounded bar (drop shadow, thick near-black border, dark back), saturated team fill (mine green / ally blue /
  enemy red) with a darker lower half and a light band, cut straight at the health ratio by a RectMask2D; ruler ticks
  every `BrawlHudKit.TickStep(max)` HP (25 for 125-200 HP, 50 for 300, 500 for a 5000 HP boss); white damage trail +
  white hit flash; fill pulses below 25%; big bold HP number on the bar; bold name above in a light team tint; the
  local player's orange ammo bar under it (one segment per bullet up to 8, else one bar with quarter ticks; the
  segment being reloaded fills in pale orange; frame blinks red when empty). The whole group is scaled by `scale`
  (1.3; at 1.0 the HP number was unreadable from the match camera, Tho found 1.55 a little too big).
- `BrawlHudKit`: runtime rounded-rect sprites (drawn at 4x, `pixelsPerUnitMultiplier` 4), HUD text style (Lilita One,
  thick dark outline + drop shadow) through ONE shared material per font + outline (`HudMaterial`; do not use TMP's
  `outlineWidth` setter or `fontMaterial` for HUD text: they make a material per text, and a material instanced from
  another font keeps that font's atlas = garbled glyphs).
- Damage numbers (UltimateTextDamage, `TextDamageItem_default_stack_TMP`): restyled per pooled item in
  `UltimateTextDamageManager.AllocateOneInstance` -> `BrawlHudKit.StyleDamageNumber` (Lilita One, red vertical
  gradient, thick outline, 1.55x size).
- FootRing (Nov 2026, Tho: like Brawl Stars): a translucent team disc, strongest at its edge and fading towards the
  centre (`FillAlpha` 0.6 at the edge, `CenterFill` 0.15, `Falloff` 1.4) with a thin light rim (`Width` 0.05 m); NO dark
  outline. Radius = the hit collider's radius (players: CharacterController 0.30, bots / robots / zombies: CapsuleCollider
  0.35) x `RadiusScale` 1.9 (1.45 = Soldier 0.44 m was too small), so every character's circle is about the same size (the model's bounds made them very
  different); bosses keep the model measure. Drawn 0.02 m above the feet (`FootRing.HeightOffset`; was 0.07, which
  sliced through the boots) in queue Transparent-4 (after the Ocean currents). Nothing on the ground hides it although
  it lies lower than the bog / pond surfaces (0.048), torii slabs and rail sleepers (0.08): the vertex shader slides each
  vertex `_DepthPull` m (`FootRing.DepthPull` 0.1) towards the camera along its eye ray (same pixel, nearer depth). It
  never paints over legs: `FlatKit/Stylized Surface With Outline` (characters, weapons, cosmetics, buildings, zombies,
  robots) writes stencil bit 64 (block added at the top of its built-in SubShader: keep it if FlatKit is updated) and
  the ring skips those pixels (`Stencil Ref 64 ReadMask 64 Comp NotEqual`). Side effect: the ring may tint the lowest
  ~8 cm of a wall / prop (FlatKit Stylized Surface, no stencil) right next to it. Checked in the editor (SunTemple, solo):
  boots clean, ring on the floor; compiles for Metal / GLES3 / Vulkan; bog / water hole not seen in a match (Tho tests).
  The Engineer buildings' circle and the sentry's range ring (BuildableMarker) use the same shader. The **MvM tank**
  (5 Dec 2026) has `TankFootRing` (Assets/Scripts/GameManager, added by `TankBomb.Awake`; FootRing needs a TF2Player):
  same material / tuning / team colours (blue tank = enemy red for the red team), a CIRCLE (Tho: round, not the first
  ellipse) of radius = half the longer side of the tank's mesh bounds in its own frame x `FitScale` 1.12 (measured once
  3 frames after load, the hidden bomb excluded), a child of the tank so it moves with it and `TankBomb.OnDie` hides
  it, rim x2 (`RimScale`); logs `[TankFootRing] ring radius R m`.
  Not compiled (MCP was on Fish Sort) nor seen in a match. Colours come from OverheadBarStyle so ring and bar match; the reload
  arc is off (`ShowReloadArc`): the ammo bar shows the reload.
- **Character effects** (Nov 2026): `CharacterFx` on every character (added next to FootRing) + `BrawlFx` (one shared
  world-space ParticleSystem per kind, fed with Emit; shapes drawn by the shader BrawlFortress/FxParticle through
  Resources/Materials/FxPuff / FxPlus / FxSpark): a dust puff behind the feet every 1.05 m walked on the ground (none in a
  bush or in the air); in a Swamp bog puddle mud drops + bubbles; in a Savanna water hole water drops and green "+" when
  it heals; speed lines on a Japan torii path or with an Ocean current, bubbles against it; on a hit (HealthBase.
  OnTakeDamage, every client) the model flashes white (MaterialPropertyBlock `_Color` / `_ColorDim` x2.6 for 0.12 s,
  renderers that already have a block are left alone: the Spy cloak) and sparks fly. The movement is read from the
  position, so bots and remote players get it too, with no network message. Nothing shows for a character hidden from
  the viewer (`BushStealth.Hidden`, cloaked Spy) or dead. Checked in a solo match on GlowshroomBog (dust, mud, bubbles,
  flash, "+"; speed lines and sparks triggered by hand); torii paths, currents and water holes not walked in a match.
- Checked in a solo match (camera renders, Wild West): bars / names / ammo readable at 1280x720. The overlay damage numbers could not be screenshotted from the editor (styling checked on the live
  items: Lilita One, HUD material, gradient). Preview image: Assets/Screenshots/hud_brawl_style.png.

## Match camera (Brawl Stars style, Nov 2026)
- `TopDownCam` in Arena.unity (CinemachineVirtualCamera + FramingTransposer, Follow = the character), set up by
  `CameraController.InitCam`: `pitch` 58 (was 45), `fieldOfView` 28, `cameraDistance` 27.06, `screenY` 0.532
  (FramingTransposer Screen Y, 0 top / 1 bottom; tracked offset y 1). Tho asked for FOV 28 with the same view as FOV 38 at
  19 m: distance and screen Y were solved so the ground in view is unchanged along the screen's centre line (11.06 m
  ahead of the character, 6.12 m behind, same ground area); the width at the character is 30.8 m instead of 30.1 at
  19.5:9 (the near edge a little wider, the far edge a little narrower: less perspective). Blue team: yaw 180.
  The camera is ~28 m from the character (was ~20), so `PlaceListener` moves the AudioListener off FreeCamera onto a child
  on the view line, `listenerDistance` 19 m from the character: the 3D sounds fade linearly to 0 at 35-60 m (custom
  rolloff), at 28 m they were ~27% quieter. Shadow distance on quality High is 40 m: the far top corners are now ~39 m
  from the camera (were ~33), so shadows fade out a little there on High (mobile default Medium has no shadows).
- `ArenaCameraClamp` (a CinemachineExtension added to it at runtime; Assets/Scripts/GameManager/ArenaCameraClamp.cs) stops
  the camera at the arena's edges instead of always centring the character: after the Body stage it shifts the camera so
  the view's ground footprint stays inside the arena + `endMargin` 3 m (bottom of the screen, own base), `topMargin` 8 m
  (top, enemy base: the view reaches ~11 m ahead and ~6 m behind, with 2 m a character at the enemy base sat under the
  top HUD; Tho then widened all margins) and `sideMargin` 5 m. A keep zone wins over the edges (2 Dec 2026, Tho: running
  to the edge the camera stopped too deep inside): a clamp never puts the character farther from the screen centre than
  `maxSideOffset` 0.45 of the half width, nor leaves less than `minBehind` 4.5 m / `minAhead` 8.5 m of ground behind /
  ahead of it (default framing ~6.1 / ~11 m); it only limits a shift, never adds one. The editor logs the measured
  rectangle once per match (`[ArenaBounds]`) to find maps measured too small. Not yet seen in a match. `Follow` stays the character (death / respawn / spectate code compares it).
- `ArenaBounds`: the arena rectangle, measured once per match: end VitualWalls when present, else the farthest first hit
  of rays at 1 m from the spawns' centre (up to 32 m), never narrower than the spawns + a margin. Generated maps measure
  about x -18.5..17.8, z -22.2..22.1. (A percentile of the hits picked the inside obstacles: 11 m.)
- The steeper camera looks at the spawns / bomb holes from higher up, so the end-gate check in BrawlMapBuilderGates
  (built for the old 45 deg camera, CamUp 10.4 / CamBack 10.6) is on the safe side.
- Checked in a solo match on SunTemple: spawn, middle, side edge, enemy end. Not tried on a phone or in multiplayer.

## Destructible bushes (Brawl Stars style, Nov 2026)
- Each box of a `BushArea` is one grass clump. Its health `BushDamage.ClumpHp` = `ConfigManager.bushHp`, Title Data key
  `bush_hp` (number, default **250**; Tho: at 80 HP one rocket tore a bush, he wants at least 3). Rockets deal 80-100
  (`weapon_stats` RocketLauncher): 250 = 3 rockets (4 when three low rolls sum under 250, ~2%). A rocket blast deals the
  shot's damage (no falloff) to every clump within 1.8 + 0.45 m. With 250: grenades (70-85) take 3-4, sticky bombs
  (103-138) 2-3. Explosions (every `ExplosionDamage`:
  grenades, sticky bombs, sentry rockets...; rockets where they blow up: `BulletNormal.BushBlastRadius`, Rocket 1.8 m)
  and fire (`FlameDamage`, `FireFactor` 0.6 x ClumpHp / 80 of the flame's damage every 0.2 s over its trigger's bounds:
  fire burns as fast as at 80 HP) wear the clumps they reach down. At 0: `BushArea.Shatter` = leaves burst out (`BrawlFx.Leaves`, leaf shape 3 of FxParticle,
  Resources/Materials/FxLeaf), the clump renderer is hidden, `BushStubble` leaves 2-3 tufts of stalks cut off low (8-11
  stalks packed in an 11 cm radius per tuft, taller in the middle, leaning a little outwards; 5-sided prisms 8-22 cm,
  lighter flat cut tops, drawn with the clump's own material at the palette uvs of its leaf roots. Tho rejected the clump
  mesh squashed flat (a cabbage) and single stalks spread evenly over the clump: he wants tufts),
  and `BushArea.Contains` skips the clump (no more hiding there: BushStealth, bots' FieldOfView, the grass fade).
- Any hit on a bush shakes leaves out (local only): a blast too weak to tear it, a bullet flying into it
  (`BulletNormal.Move`), someone hiding in it being hit (`CharacterFx.OnHit`).
- Sync: projectiles fly on every client but only the shot's owner (`DamageObject.isOwner`: the shooter, the master for
  bots) counts the damage, tears the clumps down at once and sends them to the others: Photon event 41 (`BushEventCode`),
  int[] {bush sibling index under "Bushes", clump index, ...}, Receivers Others (not sent offline). A player who joins
  later does not get the bushes already torn.
- The map grass is statically batched at runtime (its MeshFilter holds the scene's combined mesh): the stubble uvs and
  the leaf colour come from `Resources/BushLeafColors.asset` by the clump's object name (`BushLeafColors.GrassName`:
  "PapyrusGrass", "Grass02 (52)" -> "Grass02"), baked by `Tools/Bush/Bake Leaf Colours` (Assets/Editor/BushLeafColorBaker.cs:
  the palette colour of the upper leaves; old themes read the World atlas). Run it after adding a grass model. The leaf
  colour is tinted by the clump material's `_Color` at runtime (night / desert / Egypt materials).
- Checked in a solo match on SunTemple: a scripted blast, a real rocket from the pool and the bots' own rockets / grenades
  tore clumps, leaves burst, stubble stayed. Fire and multiplayer sync not tried. At 240 HP real rockets from the pool
  (97, 81, 85 damage) left the bush whole after 2 and tore 8 clumps with the 3rd; 250 (now) not re-run in a match.

## Bush stealth (who sees whom in a bush; 2 Dec 2026)
- `BushStealth` (Assets/Scripts/Bush, on every player / bot / robot / zombie) decides per viewer (the local
  `ArenaManager.mainPlayer`), no network message. "In a bush" = 80% of a 0.5 m disc inside one `BushArea`
  (`EnterCoverage` / `ExitCoverage` / `BodyRadius`, Tho's rule of 13 Nov). An enemy in a bush is hidden from me
  (`forceRenderingOff` on every renderer under the character: body, weapon, cosmetics with their outline pass,
  FakeShadow, FootRing; header CanvasGroup alpha 0) unless: it attacked in the last `AttackRevealTime` 1 s, it is
  within `RevealRadius` 2.4 m of a character of my team that is itself in a bush (me or a teammate), or it stands in a
  `LightPool` (Xmas night). Bots / sentries / AutoAim use the same `IsHiddenFrom`.
- Checked in a solo match on SunTemple (bots frozen in bushes, camera renders): a still enemy in a bush is fully
  invisible (no outline, bar, ring). Measured while bots played: an enemy whose centre is in a bush is visible only for
  the rules above, mostly attack (bots hold the trigger while they shoot) and the edge of a bush (< 80% inside). No
  rendering leak was found offline: if Tho still sees an enemy in a bush, find out which of those rules shows it.
- Online fix: a remote copy's `weapon.fire` is not set by single shots (`RPC_RemoteFire`) nor by the Flamethrower /
  Medicgun loop, so a remote player / bot firing from a bush stayed hidden on the other clients. `PlayerNetwork` now calls
  `BushStealth.RevealAttack()` on `RPC_RemoteFire` and sets `BushStealth.RemoteFiring` between the loop / deployed start
  and finish / empty RPCs. Checked by calling the RPCs in a solo match (revealed, hidden again 1 s after); not in a real
  multiplayer match.
- Grass fade only around ME (Tho, 2 Dec 2026): `BushGrassFade` fades the grass within `RevealRadius` of the local
  player in a bush, no longer around teammates. A teammate in a bush is drawn as it is, NO tint (Tho rejected a
  see-through blue ally fill over the grass: "không cần đổi màu gì, cứ để nguyên tự nhiên"), and no outline through
  the grass either (see the toy outline below: the line is now depth tested); only its bar shows over the grass. Checked in the solo match: me in a bush = grass around me faded; the
  teammate's bush unchanged; enemy hidden. Not seen on a phone.

## Resupply lockers (5 Dec 2026, Tho's ask; compiles, prefab set up, 4 lockers placed + saved on Map_Brawl_SunTemple,
renders checked. NOT play-tested: Tho tests himself (his call, 5 Dec). Watch for: the prefab's rest pose shows the
doors OPEN - the Animator's Idle state must hold them closed; scripted solo starts from RunCommand kept falling back
to Home (room dropped), so test from the normal Home flow)
- `ResupplyLocker` (Assets/Scripts/Map) on `Assets/Prefabs/Props/ResupplyLocker/ResupplyLocker.prefab` (Tho's model,
  animator triggers `Open` / `Close`, states Idle -> Open -> Close): a team cabinet at the corners of a team's end.
  Closed; opens (anim + door sound, every client) while a living character of ITS team is within `range` + `DoorRange`
  (1.25 + 1 m; Tho: resupply range 2 m too big, 1 m then a touch too small -> `range` 1.25 m, prefab value set by
  Setup Prefab). A character that
  stands in `range` `requireSeconds` 3 s (2 felt too quick, Tho; prefab value set by Setup Prefab) and is missing
  something gets 100%: health (`HealthBase.Buff(1)`),
  every gun's clip + reserve (`Gun.Buff(1, true)`), Engineer metal (`Wrench.OnBuff` exactly to 200), Spy cloak
  (`UISpyHUD.BuffWatch(1)` / bot `InvisWatch.Buff(1)`). Players + bots only (`MapMechanics.Characters`), only while the
  match runs, each client buffs the characters it owns (like WaterHole) - no network message, the doors follow the
  synced positions on every client. Channel FX: team motes, finish burst at the character AND at the locker doors +
  `wrench_hit_build_success1` sound, the locker's ground ring flashes (glow, 0.9 s, `fxUntil`); the
  local player's progress = thick GREEN arc on his FootRing (`FootRing.ResupplyProgress` -1 when none, `ResupplyColor`
  0.35/1/0.5 - Tho asked gold changed to green -, width x`ResupplyArcScale` 3 via the shader's own `_ArcWidth` +
  bright tip + green glow; Tho: the thin white reload arc was ugly) and a green arc on the locker's ground ring.
  The ground ring (reworked 5 Dec 2026, Tho: on many maps it sank metres underground) = ONE FootRing-shader quad
  "LockerRing" under RingRoot (`FootRing.SharedQuad` + `SharedMaterial`): translucent team disc
  (FillAlpha/CenterFill/Falloff from FootRing) + light rim (`ResupplyLocker.RimWidth` 0.09 m, breathes while the
  doors are open) + the local player's channel arc (`_Progress`, ResupplyColor, `ArcWorldWidth` 0.2 m) + glow on
  the finish flash. It is anchored at the locker BODY's renderer-bounds base + 0.02 - NOT ground-snapped: the old
  down-ray skipped the Wall layer, which most generated floors ARE on, so on maps whose floor is not at y 0 the
  y-0 fallback sank the MechDecal ring underground (Map_Brawl_MvM: floor y 5.13). The shader's `_DepthPull` keeps
  it drawn on top of the ground and its stencil (NotEqual 64) off the body: the 4 locker mats are
  `FlatKit/Stylized Surface With Outline` = they write bit 64. The old MechDecal ring is gone.
  Renders eye-checked (emulated MPB, editor): Map_Brawl_MvM (ring at y 5.14, arc visible, hidden by crates
  correctly) and SunTemple; red/blue also tints the body via MPB `_Color`/`_ColorDim`, `ResupplyLocker.BodyTint` 0.2:
  Tho, 5 Dec 2026: 0.45 was too strong, the team reads mainly from the ground ring, the body only hints. The grey
  "BackPanel" cube that covered the model's pure-black back (its uvs sit on a black texel) was REMOVED on Tho's ask
  the same day - Setup Prefab now deletes one if present; the back shows black where a camera sees it).
  Full = `Needs()` false = no re-channel while standing there.
- Placement: `Tools/Maps/Resupply Lockers/Setup Prefab` (one-time, re-runnable: FlatKit copies `*_Flat.mat` of the 4
  Standard mats (template IceProps; since 5 Dec 2026 on `Stylized Surface With Outline`: black 1.2 outline and the
  `_BFGrade` colour grade like the old characters, values written by `old_char_grade.py apply`), body BoxCollider child "Collider" on the wall layer, carving NavMeshObstacle (the
  NavMesh bake only collects MeshRenderers, so no rebake), AudioSource, script + sounds, range 1.25, requireSeconds 3,
  removes the old BackPanel) then
  `Tools/Maps/Resupply Lockers/Apply To Sun Temple` (4 lockers) or `BrawlMapBuilder.ApplyResupplyLockers(sceneId, 2|4)`:
  2 = one per team at point-mirrored diagonal corners (red -x / blue +x), 4 = all four corners. Tho's hand-placed
  red_R is the template (he rejected two earlier schemes: back against the end wall facing the spawns, and the
  corner-hugging crosswise one): scale `LockerScale` 2.25 (2.0 still too small), root raised `LockerLift` =
  0.105 x scale (the base sank into the ground; 0.21 was right at 2.0), centre `LockerSpawnGap` 1.7 m outwards
  along x from the corner-most spawn (3.16 = Tho's hand spot was still too near the corner, he asked further in;
  a side-wall-ray rule put red_L inside the corner decoration: those meshes have NO collider, nothing geometric
  catches them), 0.29 m behind the spawn row, doors facing the map's centre line (exact yaw 90 / 270). Slides inward
  along x when the spot is blocked (CheckBox all layers), on a spawn, or the floor ray (skips Wall) is not flat
  ("UNVERIFIED-SPOT" in the log = check by eye; collider-less decor still needs an eye check). Root
  "ResupplyLockers" is replaced on re-run (hand nudges are lost). Red end = z < 0.
- **Bots** (5 Dec 2026, Tho): `Tools/Maps/Resupply Lockers/Add Bot Patrol Points` (also run by Apply; works on the
  OPEN scene so hand nudges survive) puts one patrol point at each locker's `StandPoint` (in front of the doors, in
  range) under root "LockerPatrolPoints" and appends them to `MapManager.PathPoints` (re-runnable, dead entries
  stripped; SunTemple: 17 -> 21, all on the NavMesh with complete paths). And `BotResupply`
  (Assets/Scripts/AIAction, added at runtime by `FindRandomTarget` - no new field to wire in the behaviour tree
  assets): under `LowFraction` 0.2 of max health OR of a gun's total ammo ((clip+reserve)/(clipSize+inventorySize),
  only guns with inventorySize > 0) the bot rolls ONCE per low episode and with `RetreatChance` 0.4 walks to
  `ResupplyLocker.Nearest(team, pos)` and stands at its StandPoint until `Needs` is false, death or `GiveUpSeconds`
  20 (a failed roll holds until it is back above the threshold). Only steers the patrol branch: an enemy in sight
  (hasEnemy) still wins, mode tasks (flag / cart / Koth / MvM) untouched, runs on the bot's owner (master) only,
  no network message. `Needs` / `Weapons` are public now; NOT seen in Play mode.
- SunTemple final spots (top renders checked, ring circles all complete): red_L -10.90 / red_R 10.57 / blue_R 9.05 (slid 3 steps off the corner rock at 12.8),
  z +-19.25..19.90; blue_L hand-nudged AGAIN to (-12.30, 17.45) - at the rule spot (-12.89, 18.56) the ring's back
  quarter ran under the collider-less corner bank (every re-run of Apply needs this eye check; its spawn gap is
  1.38 m, just under the placer's own 1.4 margin, fine by eye).
- **All maps** (5 Dec 2026, Tho's ask): menu `Tools/Maps/Resupply Lockers/Apply To All Maps` /
  `BrawlMapBuilder.ApplyResupplyLockersBatch(start, count)` (~14 maps per MCP call; skips SunTemple = hand-tuned)
  placed lockers on all 124 build maps. Rules (`ApplyResupplyLockersAuto`): spawns = `MapManager.teamPos[0]/[1]`
  leaves; mode via reflection on `ConfigManager.DefaultTicketCosts`; **JungleBoss / Zombie / MvM maps get RED
  lockers only** (teamPos[1] spawns the monsters there); a team spread under `SmallSpread` 14 m = 2 diagonal
  lockers (red L / blue R), else 4 corners; any corner failure -> mid-side pair on the side walls facing each
  other (Tho allowed both); every locker must pass: CheckBox not blocked, >= 1.4 m off every spawn, flat floor,
  inside the spawn bbox + margin, StandPoint on the NavMesh with a complete path from a team spawn — else all
  removed + "FLAG" in the log. Result: 121 auto + SunTemple; **BrawlScene_2 + Map_Brawl_Koth** (same Bamboo
  layout) FLAGged (spawns every ~2.4 m keep every corner slide within 1.4 m of one; the rule's mid-side ray spots
  blocked) -> placed by grid scan as a mid-side pair facing each other: red (-10.0, -0.5) yaw 90 / blue
  (10.8, 0.5) yaw 270, ~10 m from the Koth point. Gotcha: the Bamboo water troughs are DECOR with no collider —
  the first diagonal spots stood in the water; the hand pass rejects spots within 1.6 m of a renderer named
  water/pond/pool/river. Patrol points added on every map with lockers. Renders eye-checked only on SunTemple,
  Map_Brawl_MvM, BrawlScene_2, Map_Brawl_Koth; no map play-tested.
- The right-hand stick in a match (`Arena.unity`, Canvas/PlayerControllerGroup/Attack Joystick) is an `AttackJoystick`
  (Assets/Scripts/Player, subclass of the Joystick Pack's `Joystick`, whose `OnDrag` / `input` / `handle` / `canvas`
  were opened up for it). The drag is measured from the touch point, so a tap anywhere on the button is a tap.
  - Tap weapons (rocket, shotgun, sniper, grenades...): tap = auto-aim (`AutoAim.FindTarget`: nearest enemy
    within `range` + 0.5 m, not hidden in a bush, not a cloaked Spy or a Spy disguised as our team, characters before
    buildings, targets in the open before targets behind a wall; no lead, like Brawl Stars; none = straight ahead);
    drag + release = that way; drag back to the centre (< 0.2, where the indicator hides) + release = cancel. A tap up
    to `tapBuffer` 0.15 s before the cooldown ends still fires; on an empty clip the indicator flashes red instead.
  - Hold weapons (melee, minigun, flamethrower, SMG, syringe gun, medigun): fire from the moment the stick is pressed;
    not dragged = at the auto target, followed as it moves; dragged = the stick's way; back in the centre = pause. The
    Medigun auto-aims at the most hurt teammate in range.
  - The split is the WeaponConfig field `Fire Mode` (`fireMode`, Tap / Hold) in Assets/ScriptableObjects; bots ignore it
    (they call BeginFire), the legacy stick reads it too. Since 29 Nov 2026 (Tho) the pistols are Hold: `Pistol.asset`
    (Engineer + Scout Pistol, PrettyBoyPocketPistol) and `RevolverConfig.asset` (Spy): they fire every `interval` of
    Title Data `weapon_stats` while held (Pistol 0.6 s, Revolver 0.7 s when checked), go on after the reload while still
    held, a quick tap = 1 shot. Checked in solo matches (editor, stick pressed by script) for all three; not on a phone.
  - The player snaps to the shot's direction (no turning delay). `AimIndicator` flashes toward an auto-aimed shot and
    draws a pulsing ring (red enemy / green teammate) under the target; its shader's stencil ref is `_StencilRef`
    (fan 77, ring 78). `PlayerFPSController.UpdateFireLegacy` keeps the old logic for a UI without AttackJoystick.
  - Tested in Play mode (solo, Soldier): auto-aimed rocket turned 90 deg onto the bot, shovel held = 8 swings tracking the
    bot until it died, cancel / manual aim / rim tap behave as above. Not yet tried on a phone.

## Old / new character models: remote switch (5 Dec 2026)
- Key `new_character_model` (bool, default **false = OLD models**): PlayFab Title Data first; when Title Data has no such
  key (or it is not true / false), Firebase Remote Config's key of the same name (only a value from the console counts,
  "true"/"false"/"1"/"0"); else old. `ConfigManager.newCharacterModel` (bool?, read in LoginManager),
  `FirebaseController.TryGetRemoteBool`, `ToyCharacters.Resolve / UseToy`. The choice is LATCHED at the first character
  made so a whole match uses one model; `HomeManager.CreateCharacter` unlatches it, and Home rebuilds its character when
  a late Firebase value (`OnRemoteConfigUpdated`) changes it. Logs `[ToyCharacters] old|new (toy) character models (source)`.
- Old model -> workshop items and weapons get their pre-toy FlatKit materials back: `OldItemMaterials.Apply` (called by
  `RemotePlayer.Init` for weapons and `RemotePlayer.Equipt` for items when the character has no ToyProportions) swaps
  every material on the toy shader for `Resources/OldItemMaterials/<same name>.mat` (998 files = the .mat files of commit
  e287ff512^, the toy conversion also overwrote _Color / _ColorDim / outline values, so the shader alone could not be
  switched back; loaded one by one, cached; MeshDynamicColor team lists too). Toy fitting (ToyItemFitter, itemFit) and
  weapon toy scale already only run on toy characters. An item material made AFTER the conversion has no old copy and
  stays toy-shaded. With old models ToyCharacterSet is never loaded (it references all toy prefabs).
- Editor: `Tools/Characters/Use Old Characters In Play Mode` / `Use New Characters In Play Mode` force one side (both off
  = the remote value). Compiled; NOT yet seen in Play mode (MCP was on Fish Sort) nor on a phone.
- **Items equipped late ballooned x1.5 on the old models** (5 Dec 2026, Tho's screenshot: Sky Scourge in the workshop
  popup, chest plate and collar puffed): `RemotePlayer.LateUpdate` widens `spine1` (bip_spine_1) by the hard-coded
  `bodyScale` 1.5 every frame (Tho's broad-shoulder look, first commit), and `AlignBones.Setup` copies each character
  bone's CURRENT localScale into the item bone it parents UNDER that bone - an item equipped after the first frame
  (workshop / loadout popup preview, a taunt prop mid-match) read 1.5 and got it twice: 1.5 x 1.5 = x2.25 at the chest.
  Equips in the character's first frame (Home loadout, match spawn) ran before LateUpdate and were fine, which is why
  it only showed in the popups. Fix in `RemotePlayer.Equipt`: spine1 is snapped back to its prefab rest scale
  (`spine1Rest`, taken in Awake; Demoman's rest is 1.5) around `EquipmentItem.Init`, so a late equip matches a
  first-frame equip; LateUpdate widens it again the same frame. Toys unaffected (AlignBones ignores bone scales on
  toys). Shown by A/B editor renders (scratchpad menu_pose/bug_vs_fixed_side.png); Tho confirmed B. Not play-tested in
  the real popup.
- **Old characters' colours like Tho's Demoman** (5 Dec 2026): `FlatKit/Stylized Surface With Outline` has an opt-in
  texture grade, `_BFGrade` 1 (toggle "Brawl Colour Grade"; a uniform branch, NOT a keyword: a keyword doubled the
  surface shader's variants and the import took > 15 min), `BFGrade` in DustyroomStylizedLighting.cginc (keep it if FlatKit
  is updated; only the Outline shader `#define BF_GRADE`). In sRGB: warm hues (peak 35 deg, 0-80) turned `_BFHueShift`
  4 deg towards red, saturation x `_BFSaturation` 1.25 AROUND THE LUMA (an HSV saturation kept V and darkened every
  colour), dark greyish parts tinted navy of the same luma by `_BFCool` 0.35, then `_BFGamma` 0.95 / `_BFBrightness`
  1.03. Second try 12 deg / HSV 1.3 / navy 0.6 / no brightening = "hơi tối và bị ám đỏ quá". Values measured on Tho's hand-edited red Demoman textures
  (TextureCompled/player/demo/"demoman_red 1.png", "demoman_head 1.png" vs the originals): warm hues -10..-16 deg (no
  yellow), S x1.5-2, hair / beard brown -> navy. On for the 9 classes' body materials (Assets/Models/Classes) except
  the red Demoman body / head (his textures = the target) AND Resources/OldItemMaterials (items keep matching the body
  at the seams). Rejected first try: saturation 1.25 + gamma 0.85 + x1.04 + lighter `_ColorDim` = "chói và ám vàng";
  `_ColorDim` is back to each material's own value. Re-tune: `python Tools/CharArt/old_char_grade.py apply` (values at
  the top; `preview <png>` writes texture before / after, mirror of the shader: Tools/CharArt/old_char_grade_preview.png).
  Also on (same values, own `_ColorDim` kept; Tho, 5 Dec 2026): old bosses Hale / Yeti (Art/BrightPort/Boss; moved from
  `FlatKit/Stylized Surface` to the Outline shader for a black 1.2 outline like the classes, Tho; eyeballs / tongue
  width 0; `Stylized Surface` also `#define BF_GRADE` with the same properties), MvM robots (Resources/Characters/Robot), zombies
  (Resources/Characters/Zombies) and the MvM tank (Models/train/tank*.mat + Models/Flag/tankbody2.mat, which the
  Payload cart shares: the cart changes too), Engineer buildings (Resources/Buildables: sentry 1-3, dispenser,
  teleporters, toolbox; 14 materials, already black 1.2 outlines), the Resupply Locker (4 `*_Flat.mat`, moved from
  `Stylized Surface` to the Outline shader, outline red -> black 1.2; the team MPB tint still on top); buildings and
  locker are the same in old and toy mode, so the toy mode
  gets the grade on them too). Robot textures are darker than the classes' (no BrightPort pass); the
  grade barely brightens them. Toy bosses (ToyCharacter shader) unchanged. Seen by Tho in Unity (classes, ok); the
  bosses / robots / zombies / tank not yet; mobile compile not checked.

## Toy characters are final (29 Nov 2026)
- Tho signed off the 9 toy (chibi) characters. `ToyCharacters.LoadTps(class)` (Home, players, bots) now returns the toy
  prefab from `Resources/ToyCharacterSet.asset` (`ToyCharacterSet`: class -> `Assets/Art/Characters/ToyDemo/TPS_<Class>_Toy.prefab`)
  in the editor AND in builds; the old `Resources/Characters/TPS/TPS_<class>` prefab is only the fallback when the set has
  no entry. The set is the build reference (the prefabs stay outside Resources, where `ToyNightRun.BuildNew` writes them);
  refresh it with menu `Tools/Characters/Update Toy Character Set` after adding a character (rebuilding a prefab in place
  keeps its GUID, nothing to do). Editor-only comparison switch: `Tools/Characters/Use Old Characters In Play Mode`
  (EditorPrefs `BrawlFortress.OldCharacters`, off; the old "Use Toy Characters" switch is gone).
- Checked: all 9 entries load (ToyProportions + RemotePlayer present), no missing scripts, no Editor-folder assets in their
  dependencies; 18 toy textures (red / blue per class, 2048, compressed on Android / iOS). The old TPS prefabs and their
  textures are still in Resources (fallback), so they still ship. Work notes for each character: Tools/CharArt/TOY_CHARACTER_GUIDE.md.
- `MeshDynamicColor.cs` and `RewardData.cs` had an unguarded `using UnityEditor;`: now inside `#if UNITY_EDITOR`.
- **Workshop cosmetics on toys** (29 Nov 2026): the items (`Resources/WorkShop/Items/<id>`, skinned to the old body's
  shape) sank inside the toy body (big head, wider limbs): hats, boots invisible. Now each `ToyCharacterSet` entry holds
  `skeleton` (the remoteBone name) + `itemFit` (per bone: offset + scale mapping the old body part onto the toy body part,
  3-97 % vertex bounds in the bone's rest space, ratio clamped 0.6-5, x1.06 so the item sits just outside), computed by
  `Tools/Characters/Update Toy Character Set` from the old body renderers still inside each toy prefab (switched off) vs
  `ToyBody`. `AlignBones.Setup(bone, fitToToy)` applies it; `RemotePlayer.Equipt` passes `slot < ItemType.WEAPON`
  (cosmetics only; weapons keep `toyScale`). Re-run the menu after rebuilding a toy body.
  Then `ToyItemFitter` (Assets/Scripts/Equipment, called from `AlignBones.Setup`) reshapes the item mesh in the toy body's
  rest space (bind poses, pose-independent; one fitted copy per (class, item mesh), cached for the session; the character
  is not touched): (1) each vertex is carried with its nearest OLD body surface point, projected along that point's
  normal onto the TOY surface (keeps the item's distance to the body: coats stay thick), moves smoothed over the item;
  (2) faces turned outwards that are still inside / closer than `Margin` (0.008 x body height) go out along the toy
  normal; (3) toy vertices poking through between item vertices push the nearest item vertex out; (4) rigid HEAD items
  (bones under `bip_head`) skip (1) (it bent hats, dark inside faces showed) and instead grow evenly about the toy head
  centre (60th percentile of what they need, at most x1.25). "Height" = the toy body mesh's LONGEST bounds side (the mesh
  lies along any axis; using y made everything tiny and slow). Lookups: a coarse nearest-point field (0.035 h cells,
  0.2 h padding) + fine buckets (0.02 h) for exact near answers. Needs readable meshes: all item meshes are; the old
  Demoman body FBX (`Assets/Models/Classes/Demoman/TPS/Demoman.fbx`) was switched to Read/Write for it; old body renderer
  names per class are in the set (`oldBody`). Editor: `ToyItemFitter.ClearCache()`, `LastReport`.
  **v2 real-gap clamp** (5 Dec 2026, Tho: coats bulge at the belly): the itemFit torso scales (1.6-5.1) inflated the
  item-to-body gap, and Smooth() bled big chest carries over the whole coat. Step 1 now descales the outward gap
  (stretch along the normal = 1/|M^-1 * n|) and remembers the REAL gap per vertex (`maxGap` = old gap + margin); after
  the smooth a clamp pulls every vertex back to at most that gap off the toy surface. LastReport appends
  "clamped N (max/mean ...)": coats now sit within ~1.3% of height off the body (Spy coat mean d 0.005 h). Effect is
  modest by eye (Heavy lower torso -11% width; parka/juggernaut already surface-hugging - most remaining belly IS the
  chunky toy body + the coat's own thickness). Debug renders: `Tools/Characters/Render Item Fit Preview`
  (Assets/Editor/ItemFitPreview.cs, 10 coat jobs, toy + old model + bodies, front = seen from the BACK (yaw 0) + side,
  writes PNGs to the scratchpad path in OutDir). Gotcha found with it: demoman_gaelic_garb was ALREADY mangled by the
  fitter before v2 (jagged chest/back), unchanged by the clamp - a separate fix if Tho asks. Old-model mode never fits
  (verified: old Spy + overcoat renders clean). Cost (editor, Mono):
  first item of a class ~100-250 ms (fields), others 30-400 ms (3 LODs); a build (IL2CPP) is faster.
  Checked in editor renders of 27 items on all 9 toys (Home detail mesh, front + back): parka, kilt, jackets, boots,
  bandolier, belts show over the toy's painted clothes; hats cover the toy's own hat (a few look big: ushanka, bucket);
  left: Medic colonel coat hidden at the back, messenger bag hangs long, Pyro camper backpack stays inside the toy's
  baked tank (it replaced the tank on the old body). Not seen in Play mode / on a phone.

- **Soft toy shader** (1 Dec 2026, Tho: "mịn, mượt bóng nhẹ như Brawl Stars"): the toy body materials (9 classes red / blue,
  Hale / Yeti toys) use `BrawlFortress/ToyCharacter` (Assets/Shaders/ToyCharacter.shader) instead of FlatKit. Tho found the
  first glossy version "bóng quá", then a flat one (to hide the Meshy dents) "hơi phẳng quá"; he wants clear light /
  shadow blocks (a stylised stone-golem picture). Preset now `ToyShaderSetup.Toon`: `_ShadeStrength` 1, narrow soft
  terminator FLAT since 2 Dec 2026 (`_RampSoftness` 0, was 0.16: Tho "blur quá"; the shader anti-aliases it over ~1 px with fwidth), `_RampCenter` 0.38, `_Wrap` 0.25), cool shadow `_ColorDim` (0.58, 0.56, 0.76),
  `_Brightness` 1.12, `_RimStrength` 0.1, no sheen. Old flat / glossy values are in the history comment of ToyShaderSetup.
- **Toy outline = silhouette only, hidden by walls / grass** (2 Dec 2026). History: the shader's hull outline drew every
  crease of the face, then Easy Performant Outline (EPO, one target set per character) drew the silhouette but only
  with RenderStyle Single (FrontBack drew nothing, re-tested 2 Dec: no line at all), which ignores depth: the line showed
  through walls and through the grass around a teammate in a bush. Tho: no line through walls / grass, natural. Now the
  **hull pass of BrawlFortress/ToyCharacter, silhouette only**: `Stencil { Ref 64 ReadMask 64 WriteMask 64 Comp NotEqual
  Pass Replace }` = it skips every pixel a character part already covers (bit 64, written by the FORWARD pass that runs
  just before), so no face creases; depth tested like the body, so a wall / bush hides the line with the body; it writes
  bit 64 so the FootRing does not paint over it. Materials with `_OutlineWidth` 0 (toy bodies, workshop items, weapons)
  use the globals `_ToyOutlinePx` / `_ToyOutlineColor` = `ToyOutline.HomeWidth` 2.6 / `MatchWidth` 1.2 (match = Arena scene loaded) = px at a 720 px short side, scaled with the resolution by the shader (Tho, 2 Dec 2026: not plain pixels, thicker in Home, thinner in a match; was 1.5 plain px) / `ToyOutline.Colour` pure black (Tho:
  "màu đen, không phải màu xám"), set by `ToyOutline.ApplyGlobals` (RuntimeInitializeOnLoadMethod, ToyOutline.OnEnable,
  and in the editor by `ToyOutlinePreview` [InitializeOnLoad]); the bosses Hale / Yeti keep their own 2 px black hull.
  ToyOutline no longer touches EPO (no Outlinable / Outliner anywhere now). Side effects: items on MvM robots / old
  fallback prefabs get the line again; where two characters overlap, the front one has no line over the other one's
  pixels. Off with the body (forceRenderingOff: bush stealth, Spy cloak). Render textures need a stencil (Home's
  `CharacterPreview` / `SelectClassBgr` are D24S8). Compiles for Metal / GLES3 / Vulkan. Checked in Play mode: Home
  (Demoman, silhouette only, clean face) and a solo match on SunTemple (player outlined; a teammate half behind a
  sandstone block outlined only on its visible half; a teammate in a bush: no line through the grass). Not checked:
  phone, select-class popup, Spy cloak. Key light FIXED to the
  camera (`_LightDirView`, view space; `_UseSceneLight` 1 = map sun), so Home / popup / every map look the same. Keeps
  stencil bit 64 (FootRing), `_Color` / `_ColorDim` (CharacterFx hit flash), `_MainTex` (SpyCloakFx). Menus
  `Tools/Characters/Toy Shader/Apply Soft Toy Shader` / `Revert To FlatKit` (`ToyShaderSetup`; FlatKit values stay in
  the .mat files); `ToyCharacterBuilder.BuildRig` applies it to the materials it makes. **Workshop items** (1 Dec 2026,
  Tho: same style for the workshop items): the 999 FlatKit materials of `Resources/WorkShop/Items` + `Resources/Weapons`
  (cosmetics, taunt props, weapons, their MeshDynamicColor team lists) use it too, same Toon values, `_OutlineWidth` 0:
  the global silhouette line of ToyOutline covers them. Menus `.../Apply Toy Shader To Workshop
  Items` / `Revert Workshop Items To FlatKit` (`ToyShaderSetup.ApplyItems`); done the first time by editing the .mat
  files on disk (`Tools/CharArt/toy_clean/items_toy_shader.py apply`, Unity MCP was down). Checked: editor renders of 3
  items on each of the 9 toys (`Tools/CharArt/preview/items1201/items_cmp.png`) and Play mode Home (Engineer + 3
  cosmetics + shotgun: EPO targets = body, gun, items, one black silhouette). Weapons in a match, phone not checked. Not changed: the Pyro tank / Medic pack (old shared FlatKit materials). Compiles for Metal / GLES3 / Vulkan; seen in editor
  previews only. Gotcha met: 4 red toy textures (Pyro8, Engineer9, Sniper6, Spy15) were BLACK in the Library import
  cache (blit mean 0) after files were overwritten before import: force-reimport fixed them; check a texture with a
  Graphics.Blit mean when a character renders black.
- **Toy Hale boss** (30 Nov 2026, guide §17): `Assets/Art/Characters/ToyDemo/Boss_Hale_Toy.prefab`, one 30k Meshy mesh,
  no LOD (bosses are not in Home). Humanoid: the Hale clips are retargeted, nothing baked. Built by `Tools/Characters/
  Build Toy Hale Boss` (`ToyBossBuilder`): toy FBX (`ToyDemo/Hale/ToyHale.fbx`, Generic import) swapped into a copy of
  `Resources/Characters/Boss/Boss_Hale.prefab` (bone references and ragdoll moved by name), then an avatar built on the saved
  prefab with the old avatar's mapping and its T-pose (`PoseLikeSource`: the toy stands in an A-pose). `TF2Boss` loads it
  through `ToyCharacters.LoadBoss` (ToyCharacterSet entry, added by Update Toy Character Set). Checked: clips side by side
  with the old Hale in the editor. Smaller than the old Hale (head 2.04 m vs 2.46 m): Tho keeps that size. Not yet seen in
  a Boss Battle match.
- **Toy Yeti boss** (30 Nov 2026, guide §17.1): `ToyDemo/Boss_Yeti_Toy.prefab` the same way (`Tools/Characters/Build Toy Yeti
  Boss`, FBX `ToyDemo/Yeti/ToyYeti.fbx`, rig from `Assets/Models/Hale/Yeti/Yeti.fbx`). The Yeti's sunk head and long arms
  needed a hand-set neck and arm joints in Blender (guide). Checked: 12 clips side by side with the old Yeti in the editor.
  Not yet seen in a Boss Battle match.

## Item icons and square item cards (30 Nov 2026)
- Workshop item icons (`Resources/WorkShop/ItemIcon`, ItemIconAtlas) are Tho's redrawn TILES: each item on its own
  rounded square with a coloured background (cut from his 6 pages by `Tools/IconSheet/icon_sheet.py cut_tiles`; old
  icons in `Tools/IconSheet/backup_*`). Class avatars (`GUIComplete/class_portraits` + `GUIComplete/hud_org/class_*red|blue`)
  come from his 3 sheets (`Tools/IconSheet/avatar_cut.py`).
- `Tools/UI/Square Item Cards` (Assets/Editor/SquareItemCards.cs, re-runnable) restyles the card templates of
  PopupWorkShop (156), PopupCrafting (150), PopupInventory (150) and the 8 loadout slots of PopupLoadout (108): dark
  rounded backing (`Assets/UI/ItemCard/RoundRect.png`), drop shadow, the tile filling a rounded Mask, the name on a dark
  band at the bottom, key price top-left, status / quantity top-right, square grid cells; the selection highlight is a
  yellow ring (`RoundRing.png`) put on top of the clicked card (`UIWorkShopItem` / `UICraftingItem.OnClickItem` use
  `SetParent(transform, false)`; `parent =` kept the old world scale). It also replaced the old Mann Co. key picture
  `GUIComplete/backpack/GK.png` (every Gold Key price) with the resource bar's `Icon_Key_Gold` (old one in
  `Tools/IconSheet/key_backup`). Checked in Play mode (Home -> workshop, crafting, backpack, loadout). Not changed: the
  trading list, reward / crate popups. The loadout panel's brown TF2 background is now the blue Background_06 of the
  other popups (class name and dotted line white), also done by the same menu.

## Character names (2 Dec 2026)
- Display names were renamed away from TF2 (Tho may still say the old name; ids / enum `TF2Class`, prefabs, Title
  Data keys are UNCHANGED): Scout = **Dash**, Soldier = **Sarge**, Pyro = **Scorch**, Demoman = **Kaboom**, Heavy =
  **Brick**, Engineer = **Rivet**, Medic = **Doc**, Sniper = **Hawk**, Spy = **Shade**, boss Saxton Hale = **Brutus**
  (maps "Brutus' Jungle" / "Brutus' Mesa"); Yeti stays Yeti. Same Latin name in all 5 languages (Main.csv keys
  `scout`...`spy`, `Boss_hale`, `boss_name_hale`); `<class>_desc` rewritten with the new names, no TF2 lore.
- Where shown: Main.csv everywhere; PopupSelectClass cards through `UIClassItem.txtName` (the prefab text is a
  placeholder), its header = `Localize(class).ToUpper()` (it used to look up a missing "DEMOMAN" key); the boss's
  in-match name is the string in `JungleModeManager.CreateBoss` ("Brutus" / "Yeti").
- **Workshop item names** (2 Dec 2026): 582 items (cosmetics, taunts, weapons; not packs / crate / tickets) renamed in
  the client, the PlayFab catalog DisplayName (TF2 names, generated from the ids) is NOT changed. Table
  `Assets/Resources/ItemNames.csv` = `ItemId,OldName,NewName` (CRLF, no commas in values; the old -> new mapping:
  look a name up there when Tho says an old item name). `ItemNames.Of(id, fallback)`; `ItemConfig.DisplayName` = table
  name, else catalog name: used by workshop / crafting / craft result / loadout cards and slots / buy confirm / taunt
  buttons / the in-match weapon dropdown. Old builds still show the catalog names. Names: English, <= 20 chars,
  same in every language; generic weapons keep plain names (Shotgun, Minigun...). Not seen in Play mode yet.

## Team tint on workshop items (5 Dec 2026)
- Many TF2 item textures leave the team region WHITE and tint it at run time over the base texture's ALPHA channel
  ($blendtintbybasealpha: alpha 255 = tinted by the team colour, 0 = as drawn). Never implemented here (the red and
  blue texture variants were identical copies), so those regions rendered white/grey on both teams. Fixed by BAKING
  the tint into the PNGs: `Tools/ItemTint/bake_team_tint.py apply` (Assets/Models/WorkShopItems: 309 tintable of 860,
  618 files baked) and `bake_team_tint_bright.py apply` (Assets/Art/BrightPort/ItemTextures, the graded `_bright`
  copies most Demoman/Pyro/Sniper/Soldier/Spy item materials REALLY use - ItemTextureGrade.cs keeps alpha: 258 baked,
  82 teamblue copies). Tints TF2 Team Spirit: red B8383B, blue 5885A2. "Tintable" = alpha is a real mask (<100 and
  >200 present, area >3%) and the region under it is grey-ish (mean sat <0.25); `SKIP` / `FORCE` sets in the script =
  eye-check overrides, originals in Tools/ItemTint/backup[_bright] and every bake reads FROM the backup (idempotent:
  edit SKIP, re-run apply). A tintable texture without a `_blue` sibling gets `<name>_teamblue.png`; menu
  `Tools/Items/Wire Team Tint Blue Materials` (Assets/Editor/ItemTeamTintWiring.cs, re-runnable) copies importer
  settings, makes `_teamblue.mat` copies (incl. Resources/OldItemMaterials for the old-model mode) and points the
  blue side of every MeshDynamicColor slot that still showed the red texture at them (runs 5 Dec: 143+82=225
  textures, 140+173 new mats, 59+76 prefabs / 167+224 slots, 4 repointed). Old builds get the red/blue pair fix free
  (same texture GUIDs); the 225 new teamblue textures/materials ship only in a new build. Weapons (Resources/Weapons)
  NOT scanned. Borderline full-tint organics for Tho's eye (skulls, beards/hair, deer fur: hwn2021_death_stare,
  skullmask, sept2014_unshaved_bear, sf14_hw2014_engi_gnome_beard, hwn2022_victorian_villainy,
  short2014_engineer_nerd_hair, sf14_vampire_makeover, hwn2021_poopy_doe) - if wrong, add to SKIP and re-run both
  applies + the menu. Checked at file level (mask region: white -> B8383B / 5885A2; prefab blue slots -> teamblue
  mats -> teamblue bright textures); NOT seen in Play mode / on a phone.
- **Old Soldier's chest medal** (5 Dec 2026, Tho: the ribbon was white): same TF2 run-time tint, but
  medals.png / medals_blue.png (TextureCompled/player/soldier) have NO alpha mask (alpha 255 everywhere), so
  `Tools/ItemTint/bake_medal_ribbon.py apply` selects the ribbon by COLOUR (near-white: min channel > ~170, channel
  spread < ~50, soft ramp) and bakes Team Spirit red / blue; gold discs / grey background untouched. The prefab's
  medals_red/blue.mat really point at **Assets/Art/BrightPort/ClassTextures/medals_bright.png /
  medals_blue_bright.png** - the script bakes those too (originals in Tools/ItemTint/backup_medals, reads FROM the
  backup). It writes through a python `write_png` that pads with a `paDd` chunk when Unity has the file
  memory-mapped (the WriteMapped trick). Eye-checked in an editor render of the old Soldier (red ribbon); blue
  checked at pixel level only; not seen in a match.

## Class emblems (2 Dec 2026)
- Tho's round class emblems (red / blue per class) = `Assets/GUIComplete/class_icons/class_emblem_<class>_<red|blue>.png`
  (256 px, in ClassIconAtlas through its folder packable), cut from his sheet by `Tools/IconSheet/class_emblems/cut_emblems.py`
  (sheet_fixed.png = the sheet with the generator's sparkle mark removed from the blue Spy rim). Used by the scoreboard
  (`UIPlayerScoreItem`: by the row's team; old white `leaderboard_class_*` as fallback; icon 48 px, was 40). The only
  place the game showed a class icon; the avatars (`class_<class><team>`, portraits) and the role icons on the
  PopupSelectClass cards (`Icon_RoleIcon_*`) are separate and unchanged.

## Team logos (2 Dec 2026)
- RED / BLU logos = `Assets/GUIComplete/hud_org/team_red.png` / `team_blue.png` (same GUIDs, files replaced: Tho's new winged-shield
  emblems, 1024 square, default max size 512). Used only by PopupScoreBoard (`Logo` x2, both 129.7 px) and Home.unity (`TeamLogo` x2,
  both 77.2 px; BLU was smaller for the old wide sign). His sheet had a baked checkerboard: `Tools/IconSheet/team_logo/cut_team_logo.py`
  keeps everything inside the black outline + saturated flames, drops the soft halo and draws a new team-colour glow. Old files in
  `Tools/IconSheet/team_logo/backup`.

## Scoreboard look (2 Dec 2026)
- `PopupScoreBoard` restyled by `Tools/UI/Restyle Score Board` (Assets/Editor/ScoreBoardRestyle.cs, re-runnable): every text is
  TMP Lilita One (`LilitaOne-Regular Outline_Extended ASCII_72 SDF`) with ONE material asset `Assets/UI/ScoreBoard/LilitaOne
  Score Outline.mat` (dark outline 0.22 + drop shadow, same values as `BrawlHudKit.HudMaterial`); GUI PRO Kit sprites: board
  `Frame_ListFrame13_n_Blue`, each team list `Frame_BasicFrame_Square08` (navy; its Image had been switched off), headers
  `ScoreBar_Red/Blue`, rows `ScoreBar_White` tinted by `UIPlayerScoreItem.RowColors` in `SetColor` (texts white).
  `Assets/UI/ScoreBoard/ScoreBar_*.png` = copies of the kit's `Btn_MainButton_*` sliced on 4 sides (L27 B35 R28 T28), drawn
  at Pixels Per Unit Multiplier 1.85 (rows, 56 px) / 1.6 (headers): the kit sprites are sliced left / right only, so a
  56-64 px bar squashed their round corners flat (Tho: "các góc ui đang bị méo"); the kit files stay untouched (buttons
  use them). Class emblem 50 px inside the row with a dark copy of itself 3 px lower as drop shadow (`classIconShadow`;
  a navy socket / backing behind it looked smudged).
  Rows and the dark list behind them have CONCENTRIC corners (Tho: an even padding all round, corners included):
  list radius = row radius + `ListPad` 6, through Pixels Per Unit Multiplier (drawn radius = sprite radius /
  multiplier; measured sprite radii ScoreBar 17, Square08 18 px): row ~9.2 px (x1.85), list ~15.2 px (x1.185). The
  rows used to be as wide as the list with the group not sizing them, so the left / right padding was ignored (rows
  touched the list's sides): Content's VerticalLayoutGroup now has Control Child Size Width + Force Expand Width.
  Measured on a 4x render: 6.0 px gap left, top and at 45 deg. The board around the lists is unchanged (Tho: fine).
  `UIPlayerScoreItem` / `PopupScoreBoard.txtTeamScores`
  are `TMP_Text` now; `txtPlayerCounts` fills the "N players" line (was a fixed "1 player"). Lilita One has Latin only:
  Russian / Thai titles and names show as boxes (same as the other TMP Lilita texts). Checked by editor renders with 6
  rows per team (`ScoreBoardPreview.Render(path, scale, crop)`, Assets/Editor); not seen in a match / on a phone.
- End-of-match board (`ArenaManager` opens it with `CreatePopup<PopupScoreBoard>(true)` = `cantDismiss`): the X
  (`PopupScoreBoard.closeBtn`, object `Close`) is hidden in `OnCreate`, Home is the only way out; opened mid-match it
  shows. Not seen in a match.

## Engineer sentry aim (Nov 2026)
- Tho: the sentry turns only about the world Y axis (top-down camera). `SentryLookAt.yawOnly` (default true; all 3
  levels in Resources/Buildables/Sentry.prefab) aims the pitch bone at the target's point at the barrel's own height,
  so the barrel stays level (level 1's fork_base and arms too); `false` = the old up / down aim. The shots still take
  the pitch to the tracked target: `SentryLevelController.ShotRotation` (yaw of the barrel, pitch towards
  `SentryController.target` = target + 1 m, clamped to `maxShotPitch` 45). Nothing networked changed: `Target` is
  synced by its PhotonTransformView and every client runs SentryLookAt itself. The range ring (BuildableMarker) does not
  use the bones. Checked in a preview scene: barrel pitch 0 for targets 3.5 m above / 1.5 m below, yaw on target, shots
  0.1 deg (level 1) / ~4.5 deg (levels 2-3, side barrels, as before) off the target. Solo match on SunTemple: a level 1
  sentry tracked a bot over 170 deg of yaw with the barrel within 1.1 deg of level, no errors; levels 2-3 and height
  differences in a match left for Tho to test.

## Map selection
- One map per art theme per mode. The old themes are Western (orange canyon), Bamboo (green), Cave (blue rock,
  crystals), Moon (purple) and Mix (orange desert floor with mixed cliffs = reads as a second desert). Hand-made old
  maps: BrawlScene "Wild West" / Map_Brawl_MvM = Western, BrawlScene_2 / Map_Brawl_Koth = Bamboo, ShowDown /
  Map_Brawl_CTF = Moon, ZombieYard = Cave. The hand-made Cave Payload map `Map_Brawl_Payload` crashed on a phone (cause
  not found, no device log) and is retired since 27 Nov 2026; `Map_Brawl_CrystalRail` "Crystal Rail" (generated, Cave,
  `PathF` S-bend track of 54 m along the left side, across, back across the middle; new layout, seed 3606) replaces it:
  first Payload card, free, first in `DefaultTicketCosts`; checked in a solo match (loads, bots pushed the cart past the
  middle, no errors), not on a phone. 24 older maps that repeated a theme are **retired** too
  (the 5 Mix maps FrontierRuins, BorderSiege, CrossroadRuins, FrontierConvoy, LastStand since Nov 2026): listed in
  `BrawlMapBuilder.Retired`, cards removed from `PopupSelectMap` (menu `Tools/Maps/Remove Retired Map Cards`; AddCard
  never re-adds them). Their `Map` enum values stay (the enum is sent as a byte; all clients share Photon AppVersion
  1.0). Since Nov 2026 their scenes are **out of the build** too (Tho: the build had grown a lot; menu `Tools/Maps/Remove
  Retired Maps From Build`, `AddBuildSettings` skips them; the scene files stay in the project): a room an older version
  opens on one cannot be joined (`UIRoomItem.JoinRoomClick` / `PopupInsideRoom.OnChangeMap` check
  `UIRoomItem.MapInBuild`, message `room_map_unavailable`, the guest leaves); anything else that still asks for one
  plays the mode's first map (`ArenaManager.WaitLoadMap`). Build list: 117 maps + FlashScene, Home, Arena, MedalScene.

## Build size: static batching at map load (Nov 2026)
- Every prop of the generated maps is Batching Static (`SetStaticEditorFlags(int.MaxValue)`). Build-time static batching
  stored a combined copy of every prop instance per map: 5-36 MB per map uncompressed (Japan maps ~33 MB, old themes
  5-15), ~1.9 GB for 139 maps, while the props' own meshes are shared by a theme's maps. That was the bulk of the build
  growth. Now: Player Settings static batching is **off for Android and iPhone** (Standalone keeps it), and
  `RuntimeStaticBatchProcessor` (Assets/Editor, IProcessSceneWithReport, also runs for scenes loaded in Play mode)
  clears Batching Static on each processed scene's static MeshRenderers and lists them on a new `RuntimeStaticBatch`
  object (Assets/Scripts/Map), which runs `StaticBatchingUtility.Combine` in Start and drops the combined meshes' CPU
  copy (`UploadMeshData(true)`). Same batches as before. PagodaHill (the heaviest, 646k static verts): 393 of 412
  renderers in 11 combined meshes, 11 ms in the editor (more on a phone, during the map load).
- Runtime combining needs **Read/Write enabled** meshes: the 328 prop FBX used by static renderers were switched on
  (Assets/Art/IceTheme + 8 in Brawl Arena/Models; the old Battle Arena models and the generated .asset meshes already
  were); `IceThemeSetup` sets `isReadable` on the theme FBX. In a player build the processor logs a
  `[RuntimeStaticBatch]` warning listing static meshes that are not readable (those props are drawn unbatched).
- Not measured with a real build yet (the editor log had no Brawl Fortress build report). Textures in the build are
  ~220 MB (estimate, ASTC 4x4), nothing unusual. Map_Brawl_Cavern's lightmaps (139 MB EXR) and Map_Brawl_Payload's
  LightingData (48 MB) are not referenced by their scenes: not in the build, only in the repo.
- `DefaultTicketCosts` lists only the kept maps, priced in card order: in each mode the first 3 maps are free, the
  next 3 cost 1, 2, 3 tickets, all others 5. **Boss Battle and Zombie have no free map**: 1, 2, 3, then 5.
  Title Data `map_config` overrides a map; `free_map` makes more maps free. A tab switch selects the mode's first
  card even when it costs tickets (Boss / Zombie): `autoPicked`, so Done asks the price (`using_ticket_confirm`) or
  offers tickets (`TicketAds.Offer`) like tapping the card does.
- `PopupSelectMap`: no "All" tab (removed); it opens on the tab of the selected map's mode (`RevealTab` scrolls the
  tab bar to it). `SortCards`: free maps first (the `free_map` ones, then the default free ones), then the paid ones
  in card order. `FitCards` zooms the card grid (content `localScale`, content anchored top-left at viewport width /
  zoom) so `columns` (3) fill the list's width, clamped to `maxCardScale` 1.3, one column less below `minCardScale`
  0.85: 300 px cards at 16:9, ~343 px at 19.5:9 (were 286 px with an empty strip on the right; on 4:3 they ran off).

## Map icons and map info (Nov 2026)
- New-theme icons (Ice and later, 92 maps) come from `MapIconStudio` (Assets/Editor/MapBuilder), not the old fixed
  grading (that made desert / savanna yellow and dusk / lava / night maps dark): a "hero" shot from behind one end
  (camera height 19, back 23, looking at z 3.5, fov 46: the far gate and its landmark show at the top: torii, temple
  gate, big top, lava lake, Atlantis temple; little grey sky), cached raw in `Library/MapIconRaw/<icon>.png`, then
  graded per image, GENTLY (Tho: the first strong grading had heavy contrast and black spots, worst on ice / snow):
  white-point stretch only (`blackStretch` 0: a black-point stretch crushed shadows into black specks), gamma to a
  bright target (0.6+ for day maps), shadow lift + `floor` 0.05 (no pure black), contrast ~0.04, NO clarity (local
  contrast drew dark halos), mild saturation / vibrance, yellow-orange band control (desert, savanna), highlight
  shoulder (snow), bloom only on night / lava / glowing maps, vignette 0.05. The raw shot is the reference: a grade
  should only brighten and freshen it. Settings: `Assets/Editor/MapBuilder/MapIconGrades.json` = one
  entry per theme (`XmasNight` for night maps) + per-map overrides (`"set": "bloomThreshold=0.85 shoulder=0.6"`,
  `cam.height=18` for the camera). Edit the JSON and run `MapIconStudio.RegradeAll(theme)` / menu `Tools/Maps/Icons/
  Regrade New Theme Icons` (no scene opened, ~3.5 s per icon: one theme per MCP call); camera changes need
  `RenderRawBatch(start, count)` (opens the maps; ~25 per call). `BrawlMapBuilder.RenderIcon` uses the studio for new
  themes; the old themes keep the old formula. Preview grades into a scratch folder first (`GradeIcon(icon, g, path)`).
  Once Unity has loaded an icon its file stays memory-mapped and a normal write fails (1224); `WriteMapped` then
  overwrites it in place without truncating, the new PNG padded to the old length with an ancillary `paDd` chunk
  (decoders skip it; checked: Unity imports and shows them, pixels identical to the previews). Write with
  `RegradeAll(theme, null, false)` (one or two themes per MCP call: locked files are slow) + one `AssetDatabase.Refresh()`.
  (`EditorApplication.OpenProject` from a delayCall did not restart the editor.)
- Map info: each card in PopupSelectMap gets an "i" button (UIMapIcon.CreateInfoButton, top-left of the picture under
  the mode label, opposite the ticket badge; the Boss Battle boss badge sits under it; on top of the lock overlay; sprite `PopupSelectMap.infoIcon` = GUI PRO Kit Icon_ImageIcon_Info) opening
  `PopupMapInfo` (Resources/Popups, made from the ticket popup's frame; content built at runtime): picture in a frame
  of the theme colour, price badge (FREE / FREE TODAY for `free_map` / xN), name, mode, theme name + description, mode
  objective, features (Volcano vents, Swamp bog, Ocean currents, Savanna water holes, Japan torii paths, Xmas night,
  boss name, track for Payload / MvM, tall grass). Data: `MapInfo.cs` + generated `MapInfoTable.cs` (map -> theme;
  regenerate with `Tools/Maps/Generate Map Info Table` after adding maps; hand-made maps are listed in
  MapInfoTableGen; the Boss / Zombie maps of the old themes (`BrawlMapBuilder.BossZombie`) are not in `AllDefs()`, the
  generator adds them itself: without that a regenerate dropped ZombieYard, HaleJungle, RedRockPit...). Texts: Main.csv keys `theme_*`, `theme_desc_*`, `mode_title_*`, `mode_desc_*`, `feat_*`,
  `map_info_*`, `boss_name_*` (5 languages). A new theme needs its row in MapIconGrades.json, `theme_<Theme>` /
  `theme_desc_<Theme>` strings, a colour in `MapInfo.ThemeColor` and, if it has special terrain, a `feat_` line.

## Themed map mechanics of the newer themes (Nov 2026)
- Before: Volcano vents, Swamp bogs, Ocean currents, Savanna water holes, Japan torii paths. Added for the themes that
  had none (Tho picked 6 of 8 proposals, then a healing sanctuary for Greek; Factory conveyor belts not made):
  - **Xmas: gifts** (`GiftDrop`): 3-4 per map (middle + mirrored), bobbing / spinning GiftBox x0.8 with gold sparkles
    over a gold ring; first to touch it: below 75% HP heal 40% (`HealthBase.Buff`), else speed x1.3 for 6 s
    (`SpeedBuff`, PlayerFPSController + TerrainSpeedAgent; gold speed lines in CharacterFx); back after 25 s (the ring
    fills). The master decides (Photon event 42 `MapMechanics.GiftEvent` {id, view id, kind, clock time back}), the
    owner heals. Bots only take a gift they walk over (no AI for it). The pickup gift looked like the decorative parcels
    at x0.55: hence bigger, higher, sparkling.
  - **Xmas night: light pools** (`LightPool` on the WarmPool quads in the arena, radius 0.36 x pool size): a hidden
    character inside one is seen (`BushStealth.IsHiddenFrom`, also bots' FieldOfView). LanternEve: 8 of 208 clumps lit.
  - **Circus: human cannons** (`HumanCannon`): 2 per half, mirrored; walk-through CircusCannon (model fires along local
    -X) on an open tile of the back rows, landing target (red / white rings) 9-16 m ahead in the mid rows, preferring
    walls in between; fuse 0.45 s, arc (peak 3.8 m + 8% of the distance) at 13 m/s, rest 0.8 s; players and bots
    (state Teleport + CharacterController off; bots: agent.updatePosition off, Warp at the end); arc drawn near it.
  - **Lunar: meteor shower** (`MeteorShower`, one per map): every 18 s 2 mirrored pairs of meteors on open floor (spots
    baked by the builder, picked per wave from a seed of the clock: no network), VentWarn disc 1.8 s (MeteorWarn.mat),
    rock (MoonBoulderA x0.3) with a TrailRenderer (MeteorTrail.mat, Legacy Particles/Additive) in the last 0.5 s,
    30% max HP within 1.6 m (`MapMechanics.HurtArea`, like the vents; not bosses), tears bushes (master), crater glow.
  - **Ice: slick ice** (`SlickIce`): 2 mirrored pairs (+1 middle on Competitive), r 1.4-2.3 m, mesh built at runtime
    (`MechMesh.Patch`, BrawlFortress/SlickIce); on it the horizontal speed follows the input at 0.28 of the acceleration
    (stops in ~0.9 s instead of ~0.25) and top speed x1.12; agents get 0.28 of their acceleration; ice-chip steps.
  - **Candy: jelly walls** (`JellyWall` on the GumdropStack wall tiles, not static so they wobble): bullets and rockets
    bounce off once (`BulletNormal.TryBounce` / Rocket: reflection off the hit face, range continues); grenades,
    stickies, melee, flames not. Maps with < 4 gumdrop walls get the wall group nearest the middle (and its mirror)
    turned into gumdrops (CookieHeist, FrostingHill, RottenSweets).
  - **Egypt: dart traps** (`DartTrap`): 2 per half, mirrored; carved stele set in a '#' wall, pressure plate 2-3 tiles
    out along an open run of >= 4 tiles; standing on it arms it (0.6 s: plate sinks and glows, red stripe fills along
    the path), then 3 darts fly at 15 m/s: 25% max HP to everyone in the path (0.65 m half width), rest 5 s. Master
    decides (Photon event 43 `MapMechanics.TrapEvent` {id, clock time of the volley}); owners take the damage. Plate,
    stele, darts are runtime meshes on the map's palette material (`props`).
  - **Greek: sanctuary** (`Sanctuary`, Tho's ask; then "more ancient Greek": rebuilt as a small ruined tholos): heals
    whoever stands on its platform like the Savanna water holes (0.06 x max HP per s, ticks of 0.5 s, owner heals, not
    bosses / robots). In the middle (AmphoraHeist, TitanTerrace, NecropolisSteps: r 2.2 m); where the middle is taken
    two mirrored ones on the centre row, the second turned 180 deg: MarbleAgora (central columns) x +-4.5, OracleHill
    (the KOTH point) x +-6, HarborLine (track zigzags through the middle, bushes) x +-6 r 1.6; BronzeForge (track)
    (-6, -3) / (6, 3). Stone parts are scene objects `SanctuaryStructure<i>` (wall layer, static, in the NavMesh; meshes
    made by `SanctuaryArt` into Assets/Art/Mechanics): a krepidoma of two 7 cm steps (MeshCollider; its top is submesh 1
    with BrawlFortress/Sanctuary: laurel wreath on a pebble mosaic around the altar, two rings of marble slabs with
    joints, black band with a terracotta key like a red-figure vase, firelight flicker, soft gold healing rings),
    fluted Doric column stumps with broken tops on the rim (6 at r >= 2.1: the 1.75 m ones at +-x, left / right of the
    camera's view; 4 at r >= 1.8; 2 below; capsule colliders: cover), the altar (bomos, 0.8 m, plinth, terracotta frieze
    with a black key band, cornice, corner horns, bronze fire bowl; box collider below the bullets' height) and the
    sacred flame (crossed tongues on lava_grad, VolcanoGlow, flickers and sways in `Sanctuary`, embers and gold motes
    via `BrawlFx.Mote`, gold "+" on a healed character). The first version (flat decal + light column) was dropped.
    Applying it rebakes the NavMesh (`RebakeOpenScene`): red-to-blue paths complete on all 7. Map info `feat_sanctuary`.
- Shared: `MapMechanics` (clock, `Running`, `Authority`, `Characters()` = players + bots, not robots / bosses, `Hurt` /
  `HurtArea`, event channel 42 / 43), `MechMesh` (runtime ground marks), shader BrawlFortress/MechDecal (rings,
  targets, stripes, craters; `_Fill` over uv.x, `_Pulse`), materials in Resources/Materials (MechDecal, SlickIce,
  MeteorWarn, MeteorTrail; `Tools/Maps/Mechanics/Setup Materials`). A MonoBehaviour must live in a file of its own
  name: LightPool first sat in MapMechanics.cs and was saved as a missing script (fixed, `RemoveMechanics` cleans it).
- Builder: `BrawlMapBuilderMechanics.cs`. `Build()` calls `PlaceMechanics(d)` after the theme's material swaps; the
  NavMesh bake ignores "Mech_" objects. Existing scenes: `ApplyMechanicsBatch(start, count, theme)` / menu
  `Tools/Maps/Mechanics/Apply To All Maps` (removes the old "Mech_" objects first; ~2 s per map; one or two themes per
  MCP call). All 56 maps of the 7 themes have them. Map info lines `feat_gifts`, `feat_night` (rewritten: lamps light
  the grass), `feat_cannon`, `feat_meteor`, `feat_slickice`, `feat_jelly`, `feat_darts`.
- Mobile shader check passed for MechDecal and SlickIce (Metal, GLES3, Vulkan).
- Tested in solo matches (editor): JingleSquare gifts (taken by walking in; heal 100 -> 168 with bots shooting; the speed
  event gives x1.3); CircusRing cannon (flew 12 m, landed on the target, CharacterController / state restored); in the
  same match test objects: slick ice (traction 0.28, x1.12), dart trap (armed, 50 HP per volley, re-armed after the
  rest), meteor shower (warning discs, 60 HP impact), jelly reflection (0.58 / 0.82 -> 0.58 / -0.82 off the wall face,
  flies on, a second hit stops it). In an unfocused editor the frames are long and a bullet can tunnel through a test
  wall: the bounce was checked by calling OnTriggerEnter. Not tested: multiplayer (events 42 / 43, remote flights),
  bots using cannons on purpose (they do not), on a phone. Placement checked on top views of SunTemple, FrostPeak,
  CircusRing, JingleSquare.

## Map builder (Assets/Editor/MapBuilder)
- `BrawlMapBuilder.cs`: maps defined as ASCII half-layouts (`Def`: half rows + center, mirrored for the other team).
  Tiles: `#` wall, `x` small obstacle, `f` fence, `t` tall prop, `b` bush (4 clumps per tile), `.` floor/decor.
  Tile size 1.5 m. `Theme`: Western, Bamboo, Cave, Moon, Mix, **Ice**. `Build(def)` places tiles, border, ground,
  lighting, bushes (Tools/Bush/Build Bush Areas logic), patrol points, NavMesh, map card, icon; it refuses to run with
  unsaved scenes open.
- Bush detection: renderer/object names must contain **"grass" or "bush"**. `GrassHeight` stretches bushes to ~1.95 m.
- **Ice theme = ice age / wild arctic** (natural pieces only). Defined in `BrawlMapBuilder.IceMaps` (now in `AllDefs`):
  `Map_Brawl_FrostPeak` (Competitive), `FrostVault` (CTF), `GlacierThrone` (KOTH), `FrozenRail` (Payload, PathE),
  `IcebreakerPass` (MvM, PathB), `YetiGlacier` (Boss Battle, **Yeti** via `ConfigManager.bossOfMap`),
  `FrostbiteHollow` (Zombie). Ticket costs in `DefaultTicketCosts`. Menus: `Tools/Maps/Build Frost Peak (Ice)`,
  `Tools/Maps/Build All Ice Maps` (one map per call if driven over MCP: a 7-map run times out).
  None of these ids may go into Title Data yet (see Live config).
  - border: `GlacierWallA/B/C` replace the old cliff pieces (scaled to their length, detailed face turned to the arena)
  - `#` GlacierBlockA-D (split / block / stack / icicles: rounded boxes with a pale `ice_grad` ramp (lighter at the foot =
    fake clear ice; real transparency was avoided: see-through walls, sorting, mobile cost), white zigzag cracks, thick rounded
    snow slab with flat drips; collider clamped to 1.45 m; builder: random pick, 90° turns +-3°, height x0.96-1.04;
    old GlacierBlock = fallback). IcePalette is **Bilinear** (flat cells sampled at their centre, gradient cells smooth).
    bmesh gotcha: `create_icosphere` invalidates every python BMVert reference; `v.tag` is used by ops (track with a layer), `x` IceBoulder / SnowRock, `f` PressureRidge, `t` IceSpire / IceCrystals,
    `b` FrostGrass (1.5 m clump of 11 broad almond leaves in 2 rings around a core, each leaf a smooth deep-blue ->
    lavender -> white ramp from the `frost_grad` gradient cell of IcePalette (`GRADIENTS` / `grad_uv` in common.py),
    **dome custom normals** for soft cel shading; builder scale 1.3 = ~1.95 m so GrassHeight does not stretch it),
  - More props (Tools/IceArt/props7.py): `x` also IceChunkA/B (small blocks, GlacierBlock style) and FrozenLog,
    `t` also IceShardCluster; walk-through decor BonePile, IceHole (decor + floor scatter), RibCage / BeastSkull (up to 4
    on open ground away from walls, spawns and bushes; RibCage also in the backdrop).
    Per-tile `Random`s have consecutive seeds -> correlated picks (some list entries never came up): choices go through
    `MixRnd(rnd)` (murmur finalizer), still per tile so both halves stay mirrored.
  - In-editor look check: render a `HideAndDontSave` temp camera to PNG (does not dirty the scene) and read the image.
    decor IceSlab / IceShards / SnowDrift / SnowRock / IceCrystals / MammothBones, floor `IceFloor` (tiling `IceGround.png`),
    backdrop glaciers / spires / boulders, `ScatterIceFloor` adds ice plates on the open floor.
  - GlacierWall front (detailed face, Blender -Y) is local **+Z** in Unity; border and backdrop turn +Z to the arena.
  - Snow / man-made props (Snowman, WoodFence, LampPost, Tent, Sled, Flag, SnowCrate, Igloo, IcePine, FrostBush,
    SnowTuft, SnowMound, IceBlock, IceWall, IceCliffA/B/C) stay in the project for a **coming Xmas theme**.
- `IceThemeSetup.cs` (`Tools/Maps/Ice Theme/Setup Assets`): import settings, materials (`IceProps` FlatKit copied from
  the matte character material, `IceGround`, `IceCliff`), one prefab per FBX in `Assets/Art/IceTheme/Prefabs` with
  colliders, and the `IceFloor` mesh/prefab. Run it after any new/changed FBX.

- **Xmas theme** (`Theme.Xmas`, Assets/Editor/MapBuilder/BrawlMapBuilderXmas.cs, props in Tools/IceArt/props8.py, same
  folder/palette as Ice): `#` GiftStackA/B (+ GlacierBlockB), `x` GiftBox / Sleigh / IceChunkA, `f` LightFence, `t`
  XmasTree / XmasLamp / CandyCane / Snowman2, `b` PineGrass, decor BigBauble / small GiftBox, floor `SnowFloor`
  (`snow_tex.py` -> SnowGround.png). Glacier border and Ice lighting. C9 bulbs, lamp glass and the star are a second
  material slot -> `XmasGlow.mat` (unlit). Menu `Tools/Maps/Build Xmas Maps` (drive one or two maps per MCP call).
  Day maps: JingleSquare (Comp), PresentHeist (CTF), TreeTopHill (KOTH), SleighRide (Payload), ToyWorkshop (MvM),
  SnowGlobe (Boss, Yeti), CandyCaneAlley (Zombie). Night maps (`Def.night`): LanternEve, MidnightGifts, StarlightHill,
  NightExpress, CandleWorks, YetiEve (Yeti), SilentNight. Layouts reuse retired maps' layouts or mirrored ones.
  **Night**: FlatKit has `_LightContribution 0` (scene light barely matters, Built-in RP), so `XmasNight()` swaps
  materials: IcePropsNight / SnowGroundNight (dark blue `_Color` / `_ColorDim`), XmasGlowNight (IcePaletteWarm.png =
  amber glow), adds additive `WarmPool` quads under lamps / trees / light fences, navy fog + camera background. Night
  `t` tiles favour lamps; `NightLamp` adds up to 6 lamps per half on free tiles next to walls, >= 4.5 m apart.
  The old faceted SnowDrift looks like a white log on the snow: not used in Xmas.

- **Egypt theme** (`Theme.Egypt`, BrawlMapBuilderEgypt.cs, props in Tools/IceArt/props9.py, same folder/palette): a 1960s
  dig in painted sandstone ruins. `#` SandBlockA/B/C (sand_grad ramp + painted glyph band), `x` DigCrates / Amphorae /
  Sarcophagus, `f` RuinLow, `t` Obelisk / PalmTree / CatStatue / LotusColumn, `b` PapyrusGrass, decor BrokenColumn /
  small Amphorae / DigCrates, backdrop Pyramid / palms / DigTent, floor `SandFloor` (`sand_tex.py`). Border:
  `SandCliffA/B/C` (layered sandstone, B with a carved temple front in a recess) replace the desert cliffs; they stand on
  the ground and are stretched to the old cliff's top (the old cliffs are sunk 0.3-3 m, which buried the temple front);
  collider = rock body only (not the rubble in front). `TempleGate` closes the gap behind each spawn where
  the base scene's Gate arch stood (Western keeps that Gate; the gap is walled by the invisible VitualWall; see End gates).
  **Lighting** (Tho: sunny, NOT yellow): Western scene lighting + `EgyptLook` (the Western ambient is dark grey and FlatKit adds it:
  bright near-neutral trilight ambient, light haze, sun) + `EgyptSun(true)` after the mode objects. FlatKit ignores the
  light colour (`_LightContribution 0`): the colour is the material's. **White sun** (Nov 2026: Tho still found Egypt too
  yellow): props get `IcePropsEgypt` (palette `IcePaletteEgypt.png` = IcePalette with the sand family (khaki, bone,
  sandstone, sand_grad cells) toned 30-40% towards grey, `_Color` 1.07/1.03/1.00), the floor `SandGroundDesert`
  (`_Color` 1.00/1.02/1.18: golden yellow -> warm cream; Egypt only). Tho then found the neutral white (props
  1.04/1.04/1.07, floor 0.97/1.03/1.28) too white and asked for a little orange: keep it subtle (1.09/1.03/0.96 with floor
  1.02/1.02/1.12 already reads golden again). Icon grade Egypt: `wb` 0.14, `yellowSat` 0.86 (stronger values cancel the warmth). Made by `IceThemeSetup.EgyptWhiteSun` (menu
  `Tools/Maps/Egypt/Make White Sun Materials`, also run by Setup Assets); existing scenes: `Tools/Maps/Egypt/Apply White
  Sun To Egypt Maps`. Factory / Circus / Lunar / Savanna keep `IcePropsDesert` (`EgyptSun()`).
  Ice and Xmas close that gap the same way (`BrawlMapBuilder.PlaceGates`): `IceGate` (glacier arch, natural ice) and
  `XmasGate` (timber arch, pine garland, C9 bulbs, wreath, lanterns), both in Tools/IceArt/props10.py. Maps: SunTemple, ScarabVault, ObeliskHill, NileExpress, DuneFoundry, PharaohsCourt (Hale), MummyValley.
- Unity keeps a scene / texture file memory-mapped after it was open or imported (IOException "user-mapped section",
  Win32 1224). `Build` falls back to saving the base scene over the map through Unity; a locked map icon is kept
  (`WriteMapped`, warning in the build log; `AssetDatabase.ReleaseCachedFileHandles` does not free it): restart Unity
  and rebuild that map, or run `Tools/Maps/Refresh Recent Map Icons` (icons only: Payload, Egypt, Factory, Circus).
- **End gates and the match camera** (Nov 2026, BrawlMapBuilderGates.cs). The match camera (`FreeCamera`, fov 40) hangs
  11.6 m up and 10.6 m behind the player, towards the player's own end. The themed gates (IceGate ... ToriiGate) stood at
  |z| 22.5, right behind the back spawn row (19.6) and 8-9.7 m tall: they hid the players at their spawn and, on Payload /
  MvM, the bomb hole (16.5). Now `PlaceGates` puts them at |z| `GateZ` 27 (in the alcove between the end border pieces)
  scaled by `GateScale` (largest scale <= 0.98 that stays 30 cm under the camera's line of sight to a player 1 m behind
  the back spawns: Ice 0.73, Xmas 0.76, Temple 0.77, Greek 0.80, Volcano / Torii 0.84, Candy 0.87, Swamp 0.91, Atlantis
  0.94, Circus 0.97, Factory / Airlock / Safari 0.98). The end lakes (`EndLakes`: Volcano, Swamp, Greek, Candy) leave a
  floor inlet under the gate (|x| < 6.5 up to |z| 30.5). `ClearEndCamera` (in Build, after the lighting) casts the
  camera's lines of sight to every spawn (and 1 m behind it) and to the bomb hole: a backdrop piece beyond the end wall
  that cuts one is pushed outwards, a border piece becomes a variant of its family that does not (the Savanna ridge B with
  its 9.9 m baobab -> A / C at the ends); CircusWallA has no lower variant (2 of 72 lines, a corner spawn). Old themes
  keep the base scene's open Gate arch (it never blocked). Existing scenes: menu `Tools/Maps/Fix End Gates (all maps)` /
  `FixEndGatesBatch(start, count)` (~1 s per map, ~30 per MCP call; also splits the end lakes, lifts the decals below and
  rebakes the NavMesh: the gates' old footprint was cut out of it). Checked: no gate in the way on all 92 new-theme maps;
  a solo match on NileExpress shows the whole team at the spawn. The new-theme icons (except Egypt, re-shot) still show
  the gates at the old spot.
- **Z-fighting**: the grass clumps (`grass.build_frostgrass`: FrostGrass, PineGrass, PapyrusGrass, ScorchGrass, YardGrass,
  FairGrass, StarGrass, BogGrass, MaquisGrass, SugarGrass, KelpGrass, SavannaGrass, StrawTuft, EmberTuft, PondReeds) had a
  cap at the root of each leaf facing up at y = 0, flush with the floor: the foot of every bush flickered. The caps are gone
  (634 tris). Floor decals with faces flush with the floor (`FlushDecals`: LavaCrack, CooledFlow) are lifted 1.2 cm.
  Faces of a new prop must never lie flush with the floor facing up.
- **Payload cart & pace** (Nov 2026): `BombCartController` raises its `speeds` (metres per physics step, now a floor)
  so a whole uncontested push from the cart to the target takes `pushShare` of the match time (0.40 / 0.30 / 0.24 with
  1 / 2 / 3+ pushers; match time = `ConfigManager.BattleTimeOf`, like the timer; length measured along the coaster's
  Bezier samples). Then x Title Data `cart_payload_speed_scale` (default 1, read with a dot decimal, must be > 0). Before, one fixed speed (0.4 / 0.6 / 0.75 m/s) made the 65 m tracks take 77% of a match with one
  pusher: blue lost. Tracks run 22.6-65 m. The cart is 1.25 x (`CartScale`, still on the 0.95 m gauge) with a 2.5 m
  push zone (`CartPushRadius`, EntryFieldOfView.radius): `SizeCart` in Build(), menu `Tools/Maps/Apply Payload Cart
  Size` for the existing scenes.
- **Map_Brawl_Payload** (hand-made; retired from the build 27 Nov 2026, but the scene stays: the generated Payload maps
  clone its cart systems and the Cave maps take its lighting) had its `NavMeshSurface` switched off
  since the first commit (no NavMesh: bots stood still) and a cart path up to 2.4 m off its hand-laid rail pieces. Menu
  `Tools/Maps/Fix Payload Source Map` rebuilds the fragments through the rail pieces (under `rail`), switches the
  surface on and rebakes. `BakeNavMesh` accepts both `NavmeshSurface` (generated) and `NavMeshSurface` (hand-made).
  A scan of all 139 build maps (NavMesh, spawns on it, red-to-blue path, rail vs cart path) found no other broken map.
- **Rail track** (Payload, `PlaceRails` in BrawlMapBuilderObjective.cs): one procedural mesh on the shared palette
  material (IceProps; Xmas night: IcePropsNight; Egypt: swapped to the desert one): rails with a head / web / foot
  profile (dark worn head, rust below), uneven rough-sawn sleepers (length, width, a few degrees askew, chamfered; 85%
  wood_dark, 15% wood, no light planks: Tho found the contrast too strong),
  tie plates and spikes, fishplates every 9 sleepers, a lumpy neutral grey (`metal`) ballast bed with ragged edges
  (basalt on the volcano).
  Palette cells are hard-coded (`PWood` etc. = index in `PALETTE` of common.py). Quads: clockwise = front in Unity.
  Write meshes into an existing asset with the Mesh API (`Clear` + `Set*`): `EditorUtility.CopySerialized` left the
  editor drawing the old vertex data (no UVs: the track rendered flat green).
- **Lunar theme** (`Theme.Lunar`, NOT the old asset-pack `Theme.Moon`; BrawlMapBuilderLunar.cs, props in
  Tools/IceArt/props15.py, floor `lunar_tex.py` -> RegolithGround.png): a 1960s-70s Space Age moon base, original
  retro designs (no copies of real or fictional craft). `#` one family per wall: MoonBoulderA/B, CargoStack (canister
  rack), FuelTanks; `x` MoonBuggy / SupplyPods / RockSampler, `f` RockRidge, `t` RadioDish / MiniRocket / FloodMast /
  Beacon, `b` StarGrass (alien fronds, frost ramp), decor SmallCrater / MoonPebbles / Footprints, floor `MoonFloor`.
  Border CraterWallA/B/C (crater rim; B with an outpost dome, C with a landing pad; grounded, not stretched),
  `AirlockGate`; backdrop MoonDome, Lander, LaunchRocket, `Earth` (one, high on the left side). Sky: `StarSky.mat`
  (BrawlFortress/StarSky, procedural stars), dark-blue fog; ambient cool neutral (`LunarLook`), desert materials.
  Moon rock uses `ash` / `metal` / `stone` (the stone_* cells read bluish). Maps, one per mode: CraterBase (Comp, new layout), MoonRockRaid (CTF), TranquilityHill
  (KOTH), LunarExpress (Payload), OrbitalWorks (MvM), StardustArena (Boss, Hale), DarkSideCrater (Zombie). Menu
  `Tools/Maps/Build Lunar Maps` (2 maps per MCP call).
- **Ocean theme** (`Theme.Ocean`, BrawlMapBuilderOcean.cs + OceanThemeSetup.cs, props in Tools/IceArt/props19.py,
  floor `ocean_tex.py` -> SeabedGround.png): the sea floor and a sunken city (original Atlantis-like ruins of pale jade
  stone, gold bands, glowing runes / orbs / crystals), an old wooden wreck. `#` one family per wall: CoralReefA/B,
  AtlantisWall, ShipHull, BarnacleRock; `x` GiantClam / TreasureChest / AnchorRock / DivingHelmet (brass) / CannonWreck,
  `f` CoralRidge, `t` AtlantisColumn / SeaFan / TridentStatue (original sea-king merman) / GlowCrystal / BrokenMast,
  `b` KelpGrass (papyrus ramp) swaying (`KelpSway.cs`, one driver object; kelp clumps made not static), decor Starfish
  / SeaShells / SeaUrchins / CoralBits. Border ReefWallA/B/C (low reef banks, B with a wreck's bow, C with a ruined
  arch; collider 6 m), `AtlantisGate`; the 100 m sea floor goes on beyond (no lake), backdrop AtlantisTemple (domed
  rotunda, off each end), SunkenShip, GiantScallop. Glow slot = `OceanGlow.mat`. `Caustics` quad (BrawlFortress/Caustics,
  procedural additive light web) over the arena. Lighting `OceanLook` / `OceanWater` (IceProps -> IcePropsOcean) /
  `OceanSky`, blue-green fog. **Currents** (`Assets/Scripts/Map/OceanCurrent.cs`, placed by `PlaceCurrents`): per half
  the 2 best straight runs of open tiles along z (2 tiles wide, >= 5 long, rows 3-12, >= 5 m apart, clear of a path),
  mirrored, all flowing to the middle; x(1 + 0.35 cos) of the angle between the move and the flow (BrawlFortress/Current:
  chevrons; the quad's local Y is the flow). **Not yet tested in a real match.** Maps, one per mode, all new layouts (each with
  4 lanes, checked before building with a copy of the lane picker): CoralKingdom (Comp), PearlHeist (CTF), TridentCrown
  (KOTH), TidalExpress (Payload, own path (0,16.5)/(0,10)/(3,4)), AbyssWorks (MvM, path E), AtlantisArena (Boss, Hale),
  GhostReef (Zombie). Menu `Tools/Maps/Build Ocean Maps` (2 maps per MCP call). The MvM base scene has a red spawn at
  (0, -15.4): keep tile (row 3, col 10) free on MvM layouts.
- **Savanna theme** (`Theme.Savanna`, BrawlMapBuilderSavanna.cs + SavannaThemeSetup.cs, props in Tools/IceArt/props20.py,
  floor `savanna_tex.py` -> SavannaGround.png): wild Africa, a 1960s-70s game reserve with a safari camp (original designs).
  `#` one family per wall: KopjeRockA (balanced granite boulders) / KopjeRockB (split boulder), ThornBoma (palisade of
  stakes, thorn brush heaped against it), TermiteMound (red earth, fused spires), SafariStack (expedition crates, tarp,
  jerry cans, hurricane lantern); `x` SavannaBoulder / DeadLog / ElephantSkull / WaterBarrels / SafariCrate (pith
  helmet), `f` ThornHedge, `t` BaobabTree / AcaciaTree (umbrella) / TermiteSpire / Euphorbia (candelabra; the first
  try read as an American saguaro), `b` SavannaGrass (sand ramp, golden), decor StrawTuft (grass clump at 0.32 x) /
  AloePlant / HornSkull / SavannaStones, PondReeds at the water. Border SavannaRidgeA/B/C (low red-earth banks crowned
  with boulders; B with a baobab, C with an acacia and a ranger's lookout; grounded, collider 6 m), `SafariGate`
  (granite pillars, log lintel, carved elephant board, lanterns); the 100 m floor goes on beyond, backdrop BaobabGiant,
  Giraffe (Voronoi coat), Elephant, SafariCamp (ridge tents, an original boxy expedition truck), acacias / kopjes.
  **Baobab** (the theme's landmark; Tho wanted it like the Avenue of the Baobabs, pinkish-brown bark, not low-poly):
  `baobab()` in props20.py: a smooth 28-sided column (shallow grooves, flared foot), a crown of curved Bezier branches
  forking at the ends, lumpy foliage clumps on the twig ends (branches show between them), flat top. Bark faces go to
  slot 1 on the sand ramp and slot 1 is `BaobabBark.mat` (props material tinted, `SavannaThemeSetup.Bark`, like the
  candy pink) for BaobabTree, BaobabGiant, SavannaRidgeB (`SavannaThemeSetup.BarkProps`); Blender preview: `bark_preview`.
  Smooth look lessons: colour organic shapes per vertex on a ramp (the foliage clumps: papyrus ramp by height), not per
  face by facing (that gave a triangle mosaic that read as low-poly); noise lumps, not per-vertex random jitter; a tube
  needs >= 8 sides or its edges pass the 50 deg smoothing angle (`SMOOTH_ANGLE`) and show as facets. BaobabTree ~6.6k tris.
  Lighting = Egypt's (`EgyptLook` + `EgyptSun`) + `SavannaSky` (SkyGradient, warm pale horizon).
  **Water holes** (`Assets/Scripts/Map/WaterHole.cs`, placed by `PlaceWaterHoles`, BrawlFortress/Pond: depth from vertex
  alpha, drop rings, wet mud edge, twinkling pale-green "+" glints = heals): 2 per half on open floor (+1 in the middle on
  Competitive), mirrored, radius 1.35-2 m; heal `healPerSecond` 0.06 x max HP (ticks of 0.5 s through
  `HealthBase.Buff`, by the character's owner, only while `gameState == Started`); not bosses, not MvM robots.
  **Not yet tested in a real match.** Holes stay 4 m off a payload / robot path (a hole is up to 2 m wide). Maps, one per
  mode, all new layouts (checked before building with a copy of the hole picker: two clear 3x3 pockets per half):
  BaobabGrove (Comp), SafariRaid (CTF), TermiteHill (KOTH), SavannaExpress (Payload, path B), RangerStation (MvM,
  path A), LionsDen (Boss, Hale), BonePlains (Zombie). Menu `Tools/Maps/Build Savanna Maps` (2 maps per MCP call).
- **Japan theme** (`Theme.Japan`, NOT the old asset-pack `Theme.Bamboo`; BrawlMapBuilderJapan.cs + JapanThemeSetup.cs,
  props in Tools/IceArt/props21.py, floor `japan_tex.py` -> ShrineGround.png): a 1960s-70s Shinto shrine and temple
  garden in spring. **The landmark is the torii** (Tho's ask): `ToriiGate` (myojin torii: smooth vermilion pillars on
  black sleeves and stone footings, nuki with wedges, vermilion shimaki and black kasagi curving up at the ends
  (`sweep_box` along `curved()`), strut and a black plaque in a gold frame (no lettering), a shimenawa rope with shide,
  big stone lanterns) behind each spawn, and a smaller detailed `ToriiSmall` at the start of each `PathSlab` stone
  path in the arena: one per path end, **never in rows** (Tho rejected a senbon-torii tunnel: clutter from the top-down
  camera). `#` one family per wall: IshigakiStones, BambooFenceWall, SakeBarrels,
  PlasterWall (namako tiles, grey tile roof: `hip_roof`), MossRock; `x` StoneLanternLow / WaterBasin / OfferingBox /
  TaruStack, `f` BambooFence, `t` SakuraTree / BlackPine / KasugaLantern / Komainu (original chunky guardian), `b`
  BambooGrass, decor SteppingStones / MossTuft / PetalScatter / ZenStones. Border ShrineWallA/B/C (earthen walls
  under tile roofs on a stone base; B with a cherry tree, C with a belfry; grounded, collider 6 m); backdrop Pagoda,
  ShrineHall (with a torii before it), SnowPeak far off each end, cherry trees and pines around.
  **Pink**: blossom faces sit on the sand ramp in slot 1 = `SakuraPink.mat` (`JapanThemeSetup.Pink`, like the baobab
  bark) for SakuraTree, PetalScatter, ShrineWallB (`JapanThemeSetup.PinkProps`); Blender preview `props21.pink_preview`.
  Lighting: `GreekLook` + `GreekSun` + `JapanSky` (soft blue, pale pink-gold horizon).
  **Torii paths** (`Assets/Scripts/Map/ToriiPath.cs`, placed by `PlaceToriiPaths`): per half the 2 best straight open
  runs along z (2 tiles wide, >= 5 long, rows 3-12, no bushes, >= 5 m apart, clear of a path), mirrored; a run that
  reaches the middle row over open tiles goes on to z = 0, so mirrored runs join into one path (slabs every 0.66 m, nearly
  touching: wider gaps read as a ladder from above; laid out from the middle outwards so they line up; a torii at the outer end, and at the inner end when a run does not join). Speed x1.3 both ways through
  `TerrainSpeed.FactorAt` (player and NavMesh agents); `ToriiSmall` collides on its two pillars only.
  A path joins the other half's only when its mirror partner (a path at -x in the same half) exists, the middle
  tiles are open and the longer box clears a payload / robot path; otherwise it ends before the middle with a torii
  at both ends. **Not yet tested in a real match.** Maps, one per mode, all new layouts (checked before building with
  a copy of the path picker): SakuraShrine (Comp), ShrineHeist (CTF), PagodaHill (KOTH), SakuraExpress (Payload,
  path C), LanternWorks (MvM, path D, half paths), KomainuCourt (Boss, Hale), HauntedTemple (Zombie, half paths).
  Menu `Tools/Maps/Build Japan Maps` (2-3 maps per MCP call).
  Builder gotcha: tiles are moved after they are made, so their colliders sit at the origin until
  `Physics.SyncTransforms()`: a placement pass that tests the physics scene (CheckBox / CheckSphere) must sync first
  (PlaceBogPuddles never got its middle puddle for this reason).
- **Forts theme** (`Theme.Forts`, 2 Dec 2026; BrawlMapBuilderForts.cs + FortsThemeSetup.cs, props in Tools/IceArt/props22.py,
  floor `forts_tex.py` -> FortGround.png): Tho asked for a map "in the 2Fort setting"; it is an ORIGINAL two-forts map
  (not a copy of 2Fort's layout, buildings, bridge or names): two rival 1960s-70s outposts across a creek in a meadow
  canyon. One map per mode, all new layouts, all 5 tickets, last in the `Map` enum: `Map_Brawl_CreeksideForts` "Creekside
  Forts" (Competitive, seed 2601), `FortRaid` (CTF), `CreekCrown` (KOTH), `TimberExpress` (Payload, path (4,16.5)/(4,7)/
  (0,3)), `OutpostWorks` (MvM, path (-5,16.5)/(-5,9)/(0,4)), `StockadeArena` (Boss, Hale), `GhostFort` (Zombie). Both
  paths cross the creek at x = 0 (clear of the bridges at +-6). **KOTH**: the point (always at the centre) stands on
  `CreekDeck`, a 6.2 x 5.8 m timber landing stage in the creek (deck top 0.2, no rails; dry area), `FortsAfterMode` lifts
  Point / PointBase by 0.2 after SetupMode (KothPoint's radius 2.2 fits on it; its line-of-sight ray starts 1 m up, the
  deck does not block it). **Payload**: the track's ballast bed crosses the creek like a causeway, so its crossing is a
  dry area too (pushers not slowed on it); MvM has no rails, the robots wade. No stepping stones on KOTH / path maps.
  **Props change with the half** (`FortsTile` picks by p.z; the layout stays
  point-mirrored): RED half (z < 0) = timber: `#` StockadeWall / WoodCrates / LogPile, `x` WoodBarrels / WoodCrate, `f`
  RailFence, `t` TimberLamp / FirTree; BLUE half (z > 0) = concrete and steel: `#` BunkerBlock / WoodCrates / DrumRack,
  `x` SteelDrums / Generator, `f` GuardRail, `t` SteelLamp / Searchlight / FirTree. **No team colours on the props in
  the arena** (Tho, 2 Dec 2026: first "thay các thùng đỏ thành các thùng gỗ", then "các thùng xanh cũng đổi thành gỗ,
  bỏ việc tô màu cho từng đội ở các prop đi (trừ tường pháo đài xung quanh)"): bare wood, grey concrete, dark steel
  (`steelp`), grey drums (`drump`), machine-green enamel (`enamelp`, generator, lamp shades); the bridges are bare wood.
  Red / blue paint stays ONLY on the fort walls round the arena: the border pieces, the two gates and the backdrop
  blockhouse / watch tower. (The props were renamed then: RedCrateStack / SteelCrates -> WoodCrates, RedCrate ->
  WoodCrate, RedBarrels -> WoodBarrels, BlueDrums -> SteelDrums; the old files are deleted.) Wall families:
  `FortsWallKind` {0,1,0,2,0} (palisade / concrete twice as often). Bush MeadowGrass, decor PebblePatch / Wildflowers. Border:
  StockadeBorderA/B/C (red end; B blockhouse, C lookout with pennant), BunkerBorderA/B/C (blue end; B watch tower, C
  fuel tank), CanyonRockA/B/C (|z| < 6.5, by the creek), chosen by `FortsBorder(p)`; gates RedFortGate (red end) /
  BlueFortGate (blue end) via `PlaceFortsGates`; backdrop Blockhouse / WatchTower / firs / canyon rocks. Lighting
  GreekLook + GreekSun + FortsSky. FirTree crown kept ~2 m wide (top-down readability).
  **Creek** (`Assets/Scripts/Map/CreekWater.cs`, BrawlFortress/Creek, placed by `PlaceCreek`): a 40 m strip along X at
  z 0 (half width 1.95, slow box 1.7), wading x0.7 through `TerrainSpeed.FactorAt` (player + NavMesh agents), splashes
  in CharacterFx. Two PlankBridges at x = +-6 (deck top 0.2 m, side rails = low cover) are dry through `CreekWater.dryAreas` (rects), NOT by height:
  the NavMesh over the water lies ~0.17 m up, as high as the deck. CreekStones at x 0 (decor, still slow), BankRocks /
  PondReeds along the banks. Rows 12-14 of a Forts layout must stay open. Map info `feat_creek`, strings `theme_Forts`,
  `theme_desc_Forts`. Menu `Tools/Maps/Build Forts Maps`.
  Checked: Blender previews of all 35 props, editor renders (top view, match camera at both ends), icon, creek speed
  (0.7 in water incl. agent height, 1.0 on the decks), NavMesh path across a bridge, red-to-blue path, Creek shader
  compiles for Metal / GLES3 / Vulkan. NOT played: the editor's PlayFab login failed ("Unable to complete SSL
  connection") on 2 Dec 2026, so no solo match yet; not seen on a phone. Do not put the new map ids into Title Data yet.
  The 6 mode maps (2 Dec 2026): built with red-to-blue paths complete, no spawn off the NavMesh, flag / cart PhotonView
  scene ids as on the Japan maps, top views + icons checked, causeway / deck speeds checked; none played yet.
- **Candy theme** (`Theme.Candy`, BrawlMapBuilderCandy.cs + CandyThemeSetup.cs, props in Tools/IceArt/props18.py,
  textures `candy_tex.py` -> CandyGround.png / ChocoFlow.png): a candy kingdom (1960s-70s sweet shop spirit). `#` one
  family per wall: WaferBlock, CakeBlock, ChocoBlock, GumdropStack, MarshmallowStack; `x` Cupcake / GumballMachine /
  WrappedSweets / DonutStack, `f` StickFence (peppermint sticks), `t` LollipopA (pink) / LollipopB (rainbow) /
  IceCreamCone / GumdropTree / GummyBear, `b` SugarGrass, decor Sprinkles / WrappedCandy / ChocoChips. Border
  CandyWallA/B/C (low layer-cake banks, B with a gingerbread cottage, C with lollipops; collider 6 m) with `ChocoLake`
  quads behind (BrawlFortress/Lava + ChocoFlow), `CandyGate`; backdrop CandyCastle, GingerbreadHouse, LayerCake.
  **Pink**: the palette is full and has no pink, so candy props put pink faces in material slot 1 (`CKit`: colours may
  be `(cell, True)`; `PINK` = snow) and that slot is `CandyPink.mat` = the lit props material tinted (_Color 0.92 / 0.48
  / 0.68), not a glow (`CandyThemeSetup.IsCandy`). SugarGrass = frost ramp leaves in the pink slot (purple -> pink).
  Lighting: `GreekLook` + `GreekSun` + `CandySky` (pastel SkyGradient). Maps, one per mode, all new layouts:
  CandyPlaza (Comp), CookieHeist (CTF), FrostingHill (KOTH), CaramelExpress (Payload, path A), ToffeeFactory (MvM,
  path D), GumdropArena (Boss, Hale), RottenSweets (Zombie). Menu `Tools/Maps/Build Candy Maps` (2 maps per MCP call).
- **Submesh order gotcha**: Unity numbers an FBX's submeshes in the order their materials first appear in the face
  list, not by Blender slot. A prop whose first face was a glow face got its two materials swapped (Volcano
  BasaltBouldersA/B, CooledFlow, LavaBombs, LavaRock had rock and lava swapped until Nov 2026; the candy cake banks).
  `Kit.obj` (props8.py) now sorts glow faces last; check with a Blender re-import (first polygon's material_index == 0).
- **Greek theme** (`Theme.Greek`, BrawlMapBuilderGreek.cs + GreekThemeSetup.cs, props in Tools/IceArt/props17.py,
  textures `greek_tex.py` -> GreekGround.png / SeaFlow.png): a Mediterranean acropolis by the sea. `#` one family per
  wall: MarbleBlocksA/B, BrokenColumns, WhiteWall (whitewashed house, blue door), StoneWall (dry stone, vine); `x`
  FallenDrums / ColumnCapital / Pithoi / OlivePress, `f` MarbleLow, `t` DoricColumn / MarbleStatue (original headless
  robed figure) / OliveTree / GreekCypress / BronzeBrazier, `b` MaquisGrass (papyrus ramp: the palette has no purple ramp,
  frost_grad lavender read as ice), decor MarbleRubble / PotteryShards / GeraniumPot. Border GreekCliffA/B/C (low
  limestone cliffs: ruined colonnade / blue-domed chapel / olives and cypress; grounded, collider 6 m) with `SeaWater`
  quads behind (BrawlFortress/Lava + SeaFlow), `GreekGate` (propylon); backdrop GreekTemple (original Doric temple on its
  rock, off each end), WhiteVillage, Windmill (on islets), Caique boats. Marble colour by facing + height (darker
  weathered foot), never by the light. Lighting: `GreekLook` (softer than EgyptLook: Tho found the desert light
  glaring on marble / whitewash) + `GreekSun` swapping IceProps -> `IcePropsGreek` (_Color 0.98, dim 0.68: 0.86 was too dark, the softer ambient did most of it) + `GreekSky`
  (SkyGradient, warm horizon); GreekGround _Color 0.98, sea _Boost 0.9. Maps, one per mode, all new layouts: MarbleAgora (Comp), AmphoraHeist
  (CTF), OracleHill (KOTH), HarborLine (Payload, path E), BronzeForge (MvM, path B), TitanTerrace (Boss, Hale),
  NecropolisSteps (Zombie). Menu `Tools/Maps/Build Greek Maps` (2 maps per MCP call). New Payload/MvM layouts: check
  the build log's `skipped=` (tiles cut by the path); BronzeForge was redrawn around its path (Catmull-Rom of
  pathHalf + its point mirror, 1.7 m clear) until skipped=0.
- **Swamp theme** (`Theme.Swamp`, BrawlMapBuilderSwamp.cs + SwampThemeSetup.cs, props in Tools/IceArt/props16.py,
  textures `swamp_tex.py` -> SwampGround.png / AcidFlow.png / BogMud.png): a toxic bog and glowing mushroom wood at dusk,
  1960s-70s backwoods. `#` one family per wall: MossBoulderA/B, ShroomCluster, RootTangle, LogStack; `x` Stump / RowBoat /
  RustyDrums / MoonshineStill, `f` FallenLog, `t` GiantShroomA (blue) / GiantShroomB (purple) / SwampCypress /
  SwampLantern, `b` BogGrass (reeds, papyrus ramp), decor ShroomPatch / MossClump / Cattails / SwampStones. Border
  SwampBankA/B/C (low mossy banks, B with a stilt shack, C with a cypress; grounded, not stretched, collider 6 m) with
  `AcidLake` quads behind (BrawlFortress/Lava + AcidFlow), `SwampGate`; backdrop BigCypress, StiltShack, giant mushrooms.
  Props kit `SKit` (per-vertex gradient faces: glowing frost_grad / ice_grad caps). Swamp props' glow slot =
  `SwampGlow.mat` (LavaGlow shader, slow breathing). After the mode objects, `SwampTwilight` swaps IceProps ->
  `IcePropsSwamp` and adds GlowPool (cyan) / WarmPool (lanterns) quads; sky `SwampSky.mat` (SkyGradient), green fog.
  **Bog puddles** (`Assets/Scripts/Map/BogPuddle.cs` + `MudSlowAgent.cs`, placed by `PlaceBogPuddles`): 2 per half on
  open floor (+1 in the middle on Competitive when free), mirrored, radius 1.35-2.1 m, slow x0.6. Applied through
  `TerrainSpeed.FactorAt(pos, moveDir)` (TerrainSpeedAgent.cs; also the Ocean currents): the local player in
  PlayerFPSController, NavMesh agents via a runtime `TerrainSpeedAgent` (keeps other scripts' agent.speed as the base). No network message. Mesh made in SwampThemeSetup (vertex alpha = wet edge band, BrawlFortress/Bog shader).
  **Not yet tested in a real match.** Maps, one per mode, all new layouts: GlowshroomBog (Comp),
  ToadstoolRaid (CTF), MireCrown (KOTH), BayouExpress (Payload, path D), SwampMill (MvM, path C), RotwoodArena (Boss,
  Hale), GhoulBayou (Zombie). Menu `Tools/Maps/Build Swamp Maps` (2 maps per MCP call).
- **Circus theme** (`Theme.Circus`, BrawlMapBuilderCircus.cs, props in Tools/IceArt/props14.py, floor `circus_tex.py`
  -> FairGround.png): a 1960s-70s travelling circus and funfair on a summer field. `#` one family per wall: show wagons
  CircusWagonA (red/gold) / B (blue/yellow) along the wall, TrunkStack, HayStack; `x` StarTubs / PopcornCart /
  CircusCannon, `f` RopeBarrier, `t` HighStriker / TicketBooth / CarnivalLamp / BalloonPost, `b` FairGrass (papyrus
  ramp), decor HayPile / JugglingPins / PopcornSpill, floor `FairFloor`. Border CircusWallA/B/C (striped canvas sidewall
  of the big top with poles, pennants, C9 bulb string; B with sideshow banners, C with a wagon; grounded, not stretched),
  `CircusGate` (striped towers, arched board with glowing bulbs, star); backdrop BigTop, FerrisWheel, Carousel.
  Lighting = Egypt's. Maps, one per mode: CircusRing (Comp, new layout), BigTopRaid (CTF), RingmasterHill (KOTH),
  CircusTrain (Payload), ClockworkFair (MvM), StrongmanArena (Boss, Hale), HauntedFair (Zombie). Factory: one map only
  (Tho's call).
  Blender previews draw back faces, Unity culls them: a flat sheet facing away showed fine in the preview and was
  invisible in the game (the striped sidewall). Check winding / give thin sheets their own back faces.
- **Factory theme** (`Theme.Factory`, BrawlMapBuilderFactory.cs, props in Tools/IceArt/props13.py, floor `factory_tex.py`
  -> YardGround.png, same folder/palette): a 1960s-70s engineering works / building site. `#` one family per wall
  (`PrepareVolcanoWalls`): BrickWallA/B (0.6 m thick, stretched 2.1 x in depth, long face along the wall), CrateStack,
  GirderStack (red-oxide), PipeStack (concrete); `x` OilDrums / CableReel / CementMixer / BrickPallet, `f` IronFence
  (corrugated iron), `t` GirderColumn / Scaffold / FactoryLamp / Boiler, `b` YardGrass (papyrus ramp), decor
  BrickRubble / ScrapPile / Cogwheel / PlankBundle / Wheelbarrow, floor `YardFloor` (packed earth, cart ruts, broken
  patches of granite setts; the first try, clean concrete slabs, read as modern paving: Tho rejected it). Border FactoryWallA/B/C (brick
  workshop with windows / corrugated shed / brick wall with pipes and a tank; grounded and stretched like SandCliff),
  `FactoryGate` (brick piers, riveted girder, open iron gates); backdrop TowerCrane, Chimney (no smoke), WaterTower,
  FactoryShed. Lighting = Egypt's (`EgyptLook` + `EgyptSun` desert materials). Test map: `Map_Brawl_SteelYard` (Comp,
  new layout). Brick and large single-colour surfaces must not bake a dark "back" colour (`brick()`: same red on every
  side): pieces get turned any way and the dark side showed as a brown block.
- **Volcano theme** (`Theme.Volcano`, BrawlMapBuilderVolcano.cs, props in Tools/IceArt/props11.py + props12.py,
  textures `volcano_tex.py` -> BasaltGround.png / LavaFlow.png, same folder/palette): a 1960s lava island.
  `#` one rock family per wall (`PrepareVolcanoWalls`: touching '#' tiles share it, mirrored walls too): basalt columns
  BasaltBlockA/B/C, BasaltBouldersA/B, platy BasaltSlabsA/B (glowing seams), ObsidianWall, red TuffRockA/B.
  `x` LavaRock / ObsidianChunk / SurveyCrates / LavaBombs / MineCart, `f` BasaltLow, `t` ObsidianSpire / FireCrystal /
  CharredTree / MagmaPillar / BurntPine, `b` ScorchGrassA/B (burnt grass, palette ramp `char_grad`: black leaves, ember
  tips), decor LavaCrack / PumiceRocks / EmberTuft (the grass clump at 0.33 x, no "grass" in its name so not a bush) /
  CooledFlow, floor `BasaltFloor`. SurveyCrates = crate, drum seismograph, olive army-surplus oil drum.
  **Tho: no smoke / cloud / dust-cloud objects** (the sulfur-smoke bush and the volcano's smoke plume were removed).
  Border: low `BasaltRimA/B/C` (~4 m, grounded, not stretched; collider 6 m tall) with `LavaLake` quads all round
  (they start at the outermost rim's centre line, ends behind the gates at |z| > 24.2), `VolcanoGate`, far `Volcano`
  cones at z +-80, gradient sky `VolcanoSky.mat` (BrawlFortress/SkyGradient: the map scenes have no camera, the sky
  must be the skybox). Glowing faces (palette `lava_grad`) use `VolcanoGlow.mat` (BrawlFortress/LavaGlow, unlit,
  two-sided, shimmer) instead of XmasGlow; lava uses BrawlFortress/Lava (world-UV, two scrolling layers).
  `VolcanoThemeSetup` (called from IceThemeSetup.Setup) makes those materials, the floor, LavaLake and EruptionVent prefabs.
  Maps: MagmaRift (Comp), ObsidianKeep (CTF), CalderaCrown (KOTH), LavaLine (Payload), CinderWorks (MvM), EmberThrone
  (Boss, Hale), AshenHollow (Zombie). Menu `Tools/Maps/Build Volcano Maps` (2-3 maps per MCP call).
  - **Eruption vents** (`Assets/Scripts/Map/EruptionVent.cs`, placed by `PlaceVents`): 2 per half on open floor (no bush
    neighbour, <= 2 solid neighbours, >= 5 m from spawns, 4.5 m from the middle, 3 m from a payload path), mirrored with
    the same phase; the two pairs alternate (period 10 s, warning 2.2 s: cracks brighten + red disc fills; eruption
    1.3 s: lava fountain + embers). Clock = PhotonNetwork.Time (no RPC). Damage 35% max HP once per eruption, dealt by
    the owner of each character (photonView.IsMine), only while `gameState == Started`, bosses immune, ownerId -1 like
    the DeathWall. Vents are not static, not on the wall layer, and ignored by the NavMesh bake (as are the lava lakes).
    **Not yet tested in a real match** (damage, kill feed for ownerId -1, bots walking into vents: bots do not avoid them).
    The warning disc (BrawlFortress/VentWarn) was pink on phones until Nov 2026: written with `half`, its `step()`
    comparisons did not compile for Metal / GLES3 / Vulkan (fine in the D3D11 editor); now `float`. The disc renders in
    the editor (solo match on MagmaRift); not yet seen on a phone.
- **Mobile shader check**: the Windows editor compiles D3D11 only, so a shader can be fine there and pink on a phone.
  After writing / changing a custom shader, compile it for the phones: `ShaderUtil.GetShaderData(shader).GetSubshader(0)
  .GetPass(p).CompileVariant(ShaderType.Fragment, new string[0], ShaderCompilerPlatform.Metal, BuildTarget.iOS)` (also
  GLES3x / Vulkan with BuildTarget.Android) and read `Success` / `Messages`. Avoid `half` with `step()` / comparisons.
  Nov 2026: all 13 BrawlFortress/* shaders pass (FlatKit surface shaders cannot be checked this way: "did not find
  kernel", a false alarm).
- MCP gotcha: `AssetDatabase.Refresh()` does not report compile errors; if a builder change "does nothing", check the
  console for CS errors (Unity keeps running the last good assembly). Generated textures are written only when changed
  (`IceThemeSetup.WriteIfChanged`, `common.write_palette`): Unity maps imported textures and rewriting them fails (1224).

## Blender pipeline (Tools/IceArt) — see Tools/IceArt/README.md
Props are generated by Python (bmesh) and exported as FBX straight into `Assets/Art/IceTheme`:
`blender --background --python Tools/IceArt/build_all.py -- [--preview] [Name ...]`. Blender 5.2 is installed
(C:\Program Files\Blender Foundation\Blender 5.2\blender.exe). Then run Setup Assets and rebuild the map in Unity.

## State at handoff
- `Assets/Art/IceTheme` must contain the ice-age pieces (GlacierWall*, GlacierBlock, IceSpire, PressureRidge,
  IceBoulder, MammothBones) and the new pale IceGround.png / IcePalette.png — shipped in this handoff zip.
- Next: Setup Assets -> Build Frost Peak (Ice) -> check the glaciers face the arena, grass ~1.9 m, bushes work, then
  a solo match on Frost Peak. Tho reviews visuals himself (editor screenshots could not be read by the assistant).
- Then: an **Xmas theme** using the snow props.
- Not yet verified in play / on device: iOS Photon connection fix, solo-room bot fill on device, end-of-match freeze +
  ad on the Home button, bot weapon reach changes, Pyro flamethrower look, Spy cloak foot ring, Yeti boss combat.
- Open: Spy Revolver `ShotPoint` is ~0.86 m off the barrel in its prefab (the bone above it has scale 150 — check by eye).
