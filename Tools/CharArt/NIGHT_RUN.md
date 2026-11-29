# Chạy đêm 29 Nov 2026 — làm lại 9 nhân vật toy

Tho (29 Nov 2026): ảnh concept mới ở `E:\Brawl Fortress Art\Ref\Characters\Models Meshy\New Character\` (thân tương
đồng hơn với bản gốc). Làm lại TẤT CẢ 9 nhân vật theo cách bake anim của Demoman (guide mục 13: khớp theo tỉ lệ
xương, bake chuẩn, không hook theo khung). Meshy: tự tiêu credit, 15 / model, Smart Topology + Meshy 7 + 30.000 đa
giác, không cần hỏi. Medic và Pyro: bỏ bình sau lưng khi gen, dùng bình của model GỐC. Mỗi nhân vật tự kiểm kĩ dáng
cầm súng và xem có chu mông không (chân ngắn hơn). Những gì cần Tho xem lại: ghi vào báo cáo cuối phiên (cuối file này).
Tho đi ngủ: chạy tới khi xong cả 9, không hỏi.

## Ảnh concept → nhân vật

| File (Gemini_Generated_Image_…) | Nhân vật |
|---|---|
| 38pma938pma938pm | Pyro |
| 5dfyk05dfyk05dfy | Heavy |
| dnxol3dnxol3dnxo | Soldier |
| ixrf22ixrf22ixrf | Spy |
| nxjmrknxjmrknxjm | Scout |
| p5kjtvp5kjtvp5kj | Demoman |
| s6qvrys6qvrys6qv | Engineer |
| scqat7scqat7scqa | Medic |
| tpoh5ltpoh5ltpoh | Sniper |

## Quy ước của lượt chạy này

- Ảnh đầu vào Meshy: `Tools/CharArt/meshy_api/new_<class>.png`. GLB tải về: thư mục `Models Meshy`.
- Blender: `Tools/CharArt/blend/ToyN<Class>.blend`; module tự động `Tools/CharArt/toy_auto.py`.
- Xuất: `Tools/CharArt/export/ToyN<Class>Rig.*`; texture `ToyN<Class>_red/blue.png`.
- Prefab: `Assets/Art/Characters/ToyDemo/TPS_<Class>_Toy.prefab` (bản cũ, nếu có, được chép sang
  `TPS_<Class>_Toy_prev.prefab` trước khi ghi đè).
- Ảnh kiểm tra: `Tools/CharArt/preview/new/<class>_*.png`.


## GLB đã tải (29 Nov 2026, 02:12–02:15; 9 x 15 credit; số dư Meshy hiển thị sau khi tạo: 1.321)

| Nhân vật | File trong `E:\Brawl Fortress Art\Ref\Characters\Models Meshy\` |
|---|---|
| Scout | Meshy_AI_Headset_Hero_20261128_texture.glb |
| Soldier | Meshy_AI_Helmeted_Red_Soldier_20261128_texture.glb |
| Pyro | Meshy_AI_Masked_Firestarter_20261128_texture.glb |
| Demoman | Meshy_AI_One_Eyed_Demolitionist_20261128_texture.glb |
| Heavy | Meshy_AI_Laughing_Heavy_20261128_texture.glb |
| Engineer | Meshy_AI_Hardhat_Hero_20261128_texture.glb |
| Medic | Meshy_AI_The_Mad_Medic_20261128_texture.glb |
| Ranger = Sniper | Meshy_AI_Ranger_Riley_20261128_texture.glb |
| Spy | Meshy_AI_Masked_Maroon_Spy_20261128_texture.glb |

Ảnh Pyro và Medic đã được xoá phần bình khí đỏ / cam ló sau vai trước khi gửi (`meshy_api/new_pyro.png`,
`new_medic.png`); nếu lưới vẫn có bình thì xoá mảnh đó trong Blender.

## Tiến độ

(cập nhật sau mỗi bước; xem bảng ở cuối)

| Nhân vật | Meshy | GLB | Rig + weight | Bake | Unity | Kiểm tra | Ghi chú |
|---|---|---|---|---|---|---|---|
| Scout | xong | xong | xong (f 1,66, spine 2,23, K 172,5) | xong 107 take | xong, clip check 0,00 | ảnh `preview/new/scout_unity.png` đẹp: cầm scattergun / pistol / gậy tự nhiên, không chu mông | súng trong thân khi chạy tới 1.500 đỉnh / 14 cm (đứng: 0); răng có đốm đen trong texture; gun_scale 2,3 |
| Soldier | xong | xong | xong (f 1,46, spine 2,16, K 143,4, neck_h 0,734) | xong 110 take | xong, clip check 0,00, 50 clip | ảnh `preview/new/soldier_unity.png` đẹp: vác rocket trên vai, shotgun, xẻng tự nhiên; không chu mông | súng trong thân: rocket đứng ≤ 2,2 cm, chạy ≤ 4,7 cm, shotgun ≤ 5,2 cm; `selectionMenu_Anim01` không có clip cho Soldier; gun_scale 2,0 |
| Pyro | xong | xong | xong (f 1,86, spine 2,68, K 173,6); ba lô đen Meshy dính liền lưng đã cắt (`cut_back`, mặt cắt phẳng tô màu áo), bình khí model gốc `ToyTank` | xong 102 take | xong, clip check 0,00, 52 clip | ảnh `preview/new/pyro_unity.png` ổn: cầm súng phun lửa / shotgun / rìu tự nhiên, không chu mông (pelvis sau chân 3% chiều cao) | bình xăng của súng phun lửa lấn vào bụng ~11 cm khi đứng, 13-15 cm khi chạy và ở Home (thân tròn hơn bản gốc); mặt cắt sau lưng phẳng, bình khí che một phần; gun_scale 2,6; root_scale 0,51 |
| Demoman | xong | xong | xong (f 1,53, spine 2,09, K 143,7) | xong 142 take | xong, clip check 0,00, 58 clip | ảnh `preview/new/demoman_unity.png` đẹp: hai tay trên súng (sticky = clip PRIMARY, phóng lựu = clip SECONDARY), chai, không chu mông (2,7%) | trống đạn của súng sticky lấn vào bụng 14 cm khi đứng, 17-21 cm khi chạy; phóng lựu 4,8 cm đứng, 11-18 cm chạy; gun_scale 2,1; `BuildRig` giờ bỏ scale xương lưu trong prefab cũ khi kiểm clip |
| Heavy | xong | xong | xong (f 1,35, spine 1,87, K 132,4, neck_h 0,81); weight tay dùng `rig(..., tube=True)` (cẳng tay to áp hông: bụng và dây đạn bị kéo theo tay nếu không có) | xong 99 take | xong, clip check 0,00, 62 clip | ảnh `preview/new/heavy_unity.png` đẹp: minigun, shotgun, nắm đấm; đứng thẳng (lean 0,6°), không chu mông (1,8%) | minigun lấn vào thân 8-10 cm đứng, tới 14,6 cm chạy; gun_scale 1,9; texture xanh: da tay từng bị đổi xanh → `textures` giờ đọc màu da ở đầu và chừa ra (đã áp lại cho Scout, Soldier, Demoman) |
| Engineer | xong | xong | xong (f 1,67, spine 2,11, K 153,0; tube=True) | xong 198 take | xong, clip check 0,00, 77 clip | ảnh `preview/new/engineer_unity.png` đẹp: shotgun hai tay, pistol, cờ lê; không chu mông (2,3%) | shotgun lấn thân 5 cm đứng, tới 12,7 cm chạy; left_miss 23,8 (một clip, chưa soi: tay trái không với tới điểm cầm); đầu ngón tay trần hơi xám trong texture; gun_scale 2,3 |
| Medic | xong | xong | xong (f 1,45, spine 1,81, K 133,2; tube=True); ba lô Meshy (26 mảnh rời) đã bỏ, ba lô model gốc `ToyTank` (z0 64, không canh giữa) | xong 85 take; `bake(..., left_gun_tags=('SECONDARY',), hose_attach=(3,12,66))`: medigun đi theo `weapon_bone_L` nên phải đặt xương đó theo súng (trước đây, cả ở bản Medic toy cũ, tay phải không nằm trên cần súng) + ống dẫn vòng về ba lô | xong, clip check 0,00, 49 clip; 2 clip taunt loop (`layer_taunt_surgeons_squeezebox_loop`, `layer_taunt_time_out_therapy_loop`) không có take | ảnh `medic_unity.png`, `medic_gun_a/b.png`: súng kim, medigun (hai tay đúng chỗ như bản gốc), cưa; chu mông nhẹ: pelvis sau chân 5% chiều cao ở stand_PRIMARY (gốc cũng khom) | medigun lấn thân 8 cm đứng; súng kim ở Home 12,9 cm; gun_scale 2,0; vạt áo dài weight theo chân (xem khi chạy) |
| Sniper | xong | xong | xong (f 1,25, spine 1,72, K 144,3; tube=True); quần là mảnh rời: luật mới weight theo vị trí cho mảnh trùm xuống chân | xong 93 take | xong, clip check 0,00, 61 clip (nhân vật toy đầu tiên của Sniper, không có bản `_prev`) | ảnh `preview/new/sniper_unity.png` đẹp: súng ngắm tì vai hai tay, SMG, kukri; không chu mông (1,6%) | súng ngắm lấn thân 5 cm đứng, tới 10 cm chạy (báng tì vào vai); gun_scale 1,7 (tay gần tỉ lệ gốc nhất) |
| Spy | xong | xong | xong (f 1,82, spine 2,12, K 153,4; tube=True) | xong 92 take (không có bộ PRIMARY; súng lục = clip SECONDARY, một tay) | xong, clip check 0,00, 37 clip (nhân vật toy đầu tiên của Spy) | ảnh `preview/new/spy_unity4.png` (bảng `spy_unity.png` ghép nhầm súng với bộ clip, bỏ qua): súng lục, dao, Home; đứng thẳng (lean -3,9°), không chu mông (1,8%) | súng không lấn thân; gun_scale 2,5 (súng lục khá to); texture xanh: mặt nạ đổi màu, da quanh mắt giữ (`textures(keep_bones=(), hue=(0.88,0.012), sat=0.35, keep_rigid=False)`) |

## Cách chạy một nhân vật (đã chạy được với Scout)

Blender (MCP), mỗi dòng một lần gọi:
1. `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)` (phải là lần gọi riêng).
2. nạp module: `ta={}; exec(compile(open(r'...\Tools\CharArt	oy_auto.py',encoding='utf-8').read(),'toy_auto.py','exec'),ta); bpy.app.driver_namespace['ta']=ta`
   rồi `ta['setup'](cls, glb)`, `ta['rig'](cls)` → xem `preview/new/<cls>_rest.png`, `<cls>_pose.png`.
   (`rig(cls, pelvis_h=…, neck_h=…)` nếu tự đo sai; đơn vị model, tính từ đế giày.)
3. `ta['bake'](cls)` → chờ `export/ToyN<Cls>Rig.bake.log` có DONE.
4. `ta['finish'](cls, body_elements=[...])`, `ta['blue_preview'](cls)`.
Unity (RunCommand): `AssetDatabase.Refresh(); ToyNightRun.BuildNew(cls); ToyNightRun.CheckNew(cls)` → xem
`preview/new/<cls>_unity.png` và `<cls>_check.txt`.
Bình khí gốc (Pyro, Medic): sau bước rig gọi `ta['add_original_part']('backpack_bodygroup')`, rồi
`finish(cls, body_elements=[None,'ToyTank'])` (Pyro: ba lô là bodyElements[1]) / `['ToyTank']` (Medic: [0]).

## Báo cáo cuối phiên — những gì cần Tho xem lại

Xong cả 9 nhân vật (29 Nov 2026, khoảng 03:15). Ảnh tổng: `preview/new/all9.png` (hàng trên đứng, hàng dưới chạy);
mỗi nhân vật: `preview/new/<class>_unity.png` (8 ô: đứng 3 vũ khí, Home, chạy, đội xanh từ sau, từ trên xuống),
`<class>_blue.png`, `<class>_rest.png` (khớp), `<class>_check.txt` (súng trong thân). Chưa commit gì.

**Cách xem trong game**: menu `Tools/Characters/Use Toy Characters In Play Mode` (`ToyCharacters` nạp
`TPS_<Class>_Toy.prefab`). Bản toy cũ của Scout, Soldier, Pyro, Demoman, Heavy, Engineer, Medic nằm ở
`TPS_<Class>_Toy_prev.prefab` (Sniper, Spy chưa từng có). Pyro concept 2 vẫn ở `TPS_Pyro_Toy_v2.prefab`.

**Đã tự kiểm (bằng ảnh và số, trong editor, KHÔNG chạy Play mode / trận nào)**
- Clip check 0,00u / 0,0° cho cả 9; độ mượt (gia tốc `bip_pelvis` so với clip gốc) trung vị 1,0 cho cả 9: không
  hook theo khung, POSTURE mặc định, đúng cách Demoman (guide mục 13).
- Chu mông: pelvis lùi sau bàn chân 1,6-3% chiều cao (Medic 5% ở stand_PRIMARY, Soldier 5%, Scout 4,3%: clip gốc
  của ba nhân vật này vốn khom). Nhìn ảnh không thấy ai chu mông.
- Dáng cầm súng: hai tay nằm trên súng ở mọi ô đã chụp.

**Cần Tho xem lại**
1. Chạy thử trong Play mode / một trận solo cho từng nhân vật: chưa làm (FlashScene đang có thay đổi chưa lưu không
   phải của tôi nên không đụng). Đặc biệt: bắn, nạp đạn (clip additive), nhảy, chết (ragdoll tự khớp), Home.
2. Súng lấn vào thân (thân tròn hơn bản gốc, không sửa bằng hook vì sẽ giật): Pyro bình xăng súng phun lửa 11 cm
   đứng / 13-15 cm chạy và Home; Demoman sticky 14 cm đứng / 17-21 chạy, phóng lựu 5 / 11-18; Heavy minigun 8-10 /
   tới 14,6; Scout scattergun 0 đứng / tới 14 chạy; Engineer shotgun 5 / tới 12,7; Sniper 5 / tới 10; Medic medigun 8,
   súng kim ở Home 12,9; Soldier <= 5; Spy 0. Nếu cái nào chướng mắt: báo, hướng sửa là đổi `hold` / `gun_scale`.
3. Cỡ vũ khí = 1,38 x hệ số tay (cùng luật cho cả 9): Scout 2,3; Soldier 2,0; Pyro 2,6; Demoman 2,1; Heavy 1,9;
   Engineer 2,3; Medic 2,0; Sniper 1,7; Spy 2,5 (súng lục của Spy trông khá to).
4. Pyro: Meshy vẫn sinh ba lô đen dính liền lưng (ảnh đã xoá bình): tôi cắt phẳng và tô màu áo, gắn bình khí model
   gốc. Mặt cắt phẳng lộ quanh bình: xem từ sau có chấp nhận không.
5. Medic: ba lô Meshy bỏ, ba lô model gốc đặt lệch như bản gốc, cao z 64-92 (tự chọn). Medigun: sửa lỗi tay phải
   không nằm trên cần súng (lỗi có cả ở bản Medic toy cũ) + ống dẫn về ba lô. Vạt áo dài weight theo chân: xem khi
   chạy. Hai clip `layer_taunt_surgeons_squeezebox_loop`, `layer_taunt_time_out_therapy_loop` không có take (taunt).
6. Bàn tay: cả 9 đều có xương ngón (weight theo chuỗi ngón gần nhất). Luật "ngón ngắn mập thì để bàn tay cứng"
   chưa xét riêng từng nhân vật: Heavy, Pyro, Engineer (găng) là ứng viên, xem ngón có nhăn không.
7. `bodyElements` không tách part (mũ, lựu đạn, giày, tay Heavy, găng Engineer...): chỉ Pyro / Medic có `ToyTank`.
   Tính năng nào ẩn / hiện các phần đó sẽ không có gì để ẩn.
8. Chưa làm cho model mới: chớp mắt / miệng (`toy_face_shapes.py`), hitbox đầu (đầu to hơn bản gốc).
9. Texture: răng Scout có đốm đen; đầu ngón tay trần Engineer hơi xám; đội xanh đã soát cả 9 (`<class>_blue.png`),
   da tay không còn bị đổi màu.
10. Lẻ: Soldier không có clip `selectionMenu_Anim01`; Engineer `PRIMARY_death_headshot` tay trái hụt súng 23,8 đơn vị
    (clip chết); Heavy dùng luật weight mới `tube=True` (cẳng tay to áp hông), xem nách / hông khi vung tay.

**Mã đã đổi trong lượt này (chưa commit)**: `Tools/CharArt/toy_auto.py` (mới: `cut_back`, `make_hose`, `tube`,
luật quần rời, `textures` chừa màu da / `keep_rigid`), `toy_retarget.py` (`bake_clip(left_gun=...)`),
`Assets/Editor/ToyNightRun.cs` (mới), `ToyCharacterBuilder.cs` (kiểm clip bỏ scale xương của prefab cũ).
