# Quy trình làm nhân vật toy (chibi) — đúc kết từ Demoman và Heavy

Viết ngày 28 Nov 2026 sau khi làm xong Demoman và Heavy. Mục đích: lần sau làm 7 nhân vật còn lại (Pyro, Medic,
Engineer, Soldier, Scout, Sniper, Spy) theo đúng thứ tự, không lặp lại các lỗi đã gặp.

Đọc mục 1 và mục 2 trước khi bắt đầu. Mục 3 là thứ tự công việc. Mục 4 là các bài kiểm tra phải chạy trước khi
đưa cho Tho xem. Mục 5 là những gì Tho đã từ chối, đừng thử lại.

---

## 1. Nguyên tắc (vì sao làm theo cách này)

- **Retarget, không scale xương lúc chạy.** Bộ xương mới = đúng tên và đúng trục của xương cũ nhưng đặt theo tỉ
  lệ thật của model Meshy. Mọi clip của controller được bake lại riêng cho bộ xương đó trong Blender. Cách cũ
  (scale xương cũ mỗi khung bằng `ToyProportions`) làm tay không gặp được nhau trên súng; mọi cách vá lúc chạy
  (IK tay, xoay súng, scale súng) đều bị từ chối.
- **Vũ khí cũ và animation cũ phải chạy được.** Không đổi controller, không đổi tên xương, không đổi clip gốc.
  Prefab toy dùng `AnimatorOverrideController` trỏ sang clip đã bake.
- **Tư thế tự nhiên hơn là chính xác.** Tay trái đặt lên súng bằng cách tự nhiên; khuỷu tay gập ra ngoài; súng
  ở đúng chỗ clip gốc đặt nó.
- **Game nhìn từ trên xuống.** Mọi thứ phải đọc được từ camera trận (pitch 58), không chỉ từ góc ngang.
- **Hitbox chính là collider ragdoll.** `HealthManager.Init` gắn tag/layer `HitBox` cho mọi xương có Rigidbody;
  đạn bỏ qua capsule của Player/Bot. Sai collider = sai hitbox.

## 2. Chuẩn bị và quy ước

| Thứ | Ở đâu |
|---|---|
| Model Meshy tải về | `E:\Brawl Fortress Art\Ref\Characters\Models Meshy\` |
| File Blender mỗi nhân vật (không commit, `.gitignore`) | `Tools/CharArt/blend/Toy<Name>.blend` |
| Script | `Tools/CharArt/toy_pipeline.py`, `toy_retarget.py`, `toy_face_shapes.py` |
| File xuất | `Tools/CharArt/export/Toy<Name>Rig.json`, `.clips.json`, `.clips.bin`, `.tuning.json` |
| Dựng trong Unity | `Assets/Editor/ToyCharacterBuilder.cs` → `BuildRig(...)`, menu `Tools/Characters/Build Toy <Name> (retargeted rig)` |
| Prefab game nạp | `Assets/Art/Characters/ToyDemo/TPS_<Class>_Toy.prefab` |
| Clip đã bake | `Assets/Art/Characters/ToyDemo/Toy<Name>Rig_Clips/` |
| Ảnh kiểm tra | `Tools/CharArt/preview/` |

- Trong Blender: object bộ xương mới tên `ToyRig`, lưới gắn vào nó tên `R<Part>` (`RBody`, `RHands`, ...),
  bộ xương cũ ở tư thế nghỉ tên `ToyArm`, các armature chứa clip là `<class>.qc_skeleton.00N`.
- **Lưu file `.blend` sau mỗi bước lớn**, không cần Tho nhắc. Ghi chú thông số vào text block `Toy<Name>_notes`.
  `bpy.app.driver_namespace` mất sạch khi mở file khác: mọi thứ cần dùng lại phải dựng lại được từ file.
- Việc cần Tho đồng ý trước: tiêu credit Meshy, tải file về. Không tự nhập mật khẩu.
- Game chỉ nạp prefab toy **trong editor**, khi bật công tắc `BrawlFortress.ToyCharacters` (menu trong
  `ToyCharacterBuilder`). Trong bản build `ToyCharacters.LoadTps` vẫn nạp `Resources/Characters/TPS/TPS_<Class>`.
  Việc đưa prefab toy vào build **chưa làm**.

Số liệu hai nhân vật đã xong (để ước lượng cho nhân vật mới):

| | Heavy | Demoman |
|---|---|---|
| `root_scale` (scale bộ xương) | 0.6575 | 0.52 |
| `gun_scale` (`weaponScale`) | 2.1 | 3.0 |
| Khớp vai sau khi dời vào trong (x) | ±22 | ±24 |
| Clip controller dùng / take đã bake | 62 / 84 | 58 / 144 |
| Dung lượng clip `.anim` | ~38 MB | ~59 MB |

## 3. Thứ tự công việc

### Bước 1 — Model và lưới

1. Tạo model trên Meshy từ concept của Tho (hỏi trước khi tiêu credit). Tư thế chữ A, tay mở nếu được.
   - **Dùng tab `Smart Topology`, giới hạn 20.000 đa giác** (Tho đã chốt; 15 credit, lưới sạch, có sẵn số đa
     giác, không phải tự giảm). KHÔNG dùng tab `Chi tiết cao` (35 credit, ~950.000 đa giác, UV vụn). Tab mặc định
     khi mở trang là `Chi tiết cao`: phải bấm sang `Smart Topology` trước khi tải ảnh lên. Ngày 28 Nov 2026 tôi
     quên điều này với Engineer và mất oan 35 credit.
   - Smart Topology chỉ nhận một ảnh (mặt trước); lưng do Meshy đoán.
   **Nếu có thể, xin model có miệng khép hoặc hé nhẹ**: miệng há rộng (Heavy) không ngậm lại được bằng blend
   shape.
2. Nhập vào Blender, scale sao cho **chiều cao xương hông khớp bộ xương cũ** (hệ số `K`), chân chạm z = 0.
3. Hàn đỉnh. **Không còn bước giảm đa giác** (Smart Topology đã cho sẵn ~20k). Thay vào đó (Tho yêu cầu
   28 Nov 2026):
   - **Vá mọi chỗ lưới bị hở**: liệt kê hết cạnh hở (cạnh chỉ thuộc một tam giác) trên toàn thân, không chỉ ở
     đầu. Chỗ hay hở: **miệng ống tay áo, cổ giày / mép giày**, mép găng, gấu quần, dưới các mảnh phụ kiện.
     Vá xong phải còn 0 cạnh hở (trừ chỗ cố ý hở). Tam giác vá lấy màu từ một texel của viền, không để UV vắt
     qua hai mảng texture.
   - **Làm mịn**: làm mịn nhẹ vị trí đỉnh ở chỗ lồi lõm / răng cưa, giữ nguyên các cạnh sắc có chủ ý (vành
     mũ, khoá, mép túi), rồi tính lại normal mịn. Soi lại bằng ảnh cận trước và sau.
   - Giữ normal của Meshy làm chuẩn ở những chỗ không sửa.
   - Thứ tự và số đo đã dùng cho Engineer (làm lại y vậy, mỗi bước đều đếm lại):
     1. Hàn đỉnh, rồi **đồng bộ chiều mặt** (`bmesh.ops.recalc_face_normals` trên toàn bộ, sau đó so từng đảo với
        normal của bản gốc, đảo nào ngược đa số thì lật cả đảo). "Tam giác thủng" trên ống tay áo chủ yếu là
        **mặt bị lật** (render bật backface culling mới thấy), không phải lỗ. Phải ra 0 cạnh mà hai mặt kề đi
        cùng chiều.
     2. Lỗ nhỏ (vòng <= 12 cạnh): nếu vòng phẳng thì chia tam giác kiểu "tai" phẳng nhất; nếu vòng bị gấp (điểm
        > 100 độ) hoặc đường kính < 2,5% chiều cao thì **gộp cả vòng về tâm** (`pointmerge`) rồi
        `dissolve_degenerate`. Vá quạt từ tâm trên vòng gấp sinh mặt chồng, cạnh 3-4 mặt và nếp nhăn (đã bị).
     3. Sau khi vá: 0 cạnh > 2 mặt (xoá mặt "vây" có cạnh kiểu [1,3,3]), 0 mặt trùng đỉnh.
     4. Nếp gấp (góc giữa hai mặt kề > 140 độ): chỉ làm mịn trên **đảo thân chính**, đỉnh nếp + 1 vòng, chặn
        dịch chuyển <= 1,2% chiều cao. **Không** làm trên các đảo phụ kiện mảnh (cuộn dây, khoá, túi): chúng gấp
        tự nhiên, làm mịn lặp lại không hội tụ và bóp méo tới 7% chiều cao (đã bị, phải khôi phục từ file lưu).
     5. Chuyển lại normal của Meshy (Data Transfer, POLYINTERP_NEAREST), loop nào có normal ngược mặt
        (dot < 0,15) thì thay bằng normal hình học.
     6. Render workbench bật backface culling: 4 hướng + trên + dưới, 5 góc mỗi ống tay, 5 góc mỗi giày,
        **8 góc quanh cổ nhìn từ dưới cằm lên**.
     7. **Cổ** (Tho bắt được trên Engineer): vòng hở lớn ở cổ có thể là một **khe hình chữ C** giữa chân cổ và
        mép cổ áo (vòng đi một vòng theo mép ngoài rồi quay lại theo mép trong), không phải một lỗ tròn. Vá quạt
        từ tâm lên vòng đó cho hai lớp mặt chồng nhau và hở một nêm phía trước. Cách đúng: in toạ độ vòng theo thứ
        tự, tìm hai điểm quay đầu, chia thành hai cung và **khâu kiểu khoá kéo** (mỗi bước nối đường chéo ngắn
        hơn). Đếm cạnh hở không bắt được lỗi này (quạt sai vẫn cho 0 cạnh hở): phải cắt tạm phần đầu ra và nhìn
        thẳng vào miệng cổ áo.
     8. Sau khi vá, quét các tam giác có UV bị kéo dãn (tỉ lệ dài UV / dài 3D > 6 lần trung vị) quanh chỗ vá và
        cho cả ba đỉnh về một texel của viền, **lấy đúng chất liệu của chỗ đó** (miếng vá ở cổ là da: lấy texel da
        của đỉnh cổ gần nhất, không lấy màu đỏ của áo — Tho bắt được): Meshy để texture rác (sọc vàng đen) ở các mặt khuất trong cổ áo.
4. Tách các phần tháo rời được thành object riêng (`bodyElements`: tay Heavy, lựu đạn và giày Demoman).
5. Làm texture đỏ và xanh.
6. Kiểm tra lưới ngay từ đây, sửa trước khi làm weight (xem thêm mục vá hở ở bước 3):
   - Lỗ nhỏ trên da (cạnh hở): lộ ra thành tam giác đen do viền outline của mặt sau.
   - Tam giác vá lỗ bị ngược chiều, hoặc có UV vắt qua hai mảng texture.
   - Mặt nằm phẳng trùng nhau.

### Bước 2 — Bộ xương mới (`ToyRig`)

1. Đặt từng xương cũ vào đúng chỗ trên model (ma trận tư thế `P`), **không scale**.
2. **Khớp vai phải nằm bên trong thân**, theo tỉ lệ tay/vai của nhân vật gốc (khoảng 1,1). Đặt khớp vai trên
   bề mặt thân rộng cho tỉ lệ 0,5 và tay không cầm nổi súng. Cả Heavy lẫn Demoman đều mắc lỗi này lần đầu.
3. Hông: nếu chân model đứng lùi sau so với xương cũ thì dời khớp hông, đừng để khớp nằm trên mặt trước đùi.
4. Ngón tay — **bắt buộc xong trước khi bake bất kì clip nào** (Tho nhắc 28 Nov 2026: "tách ngón tay và gắn
   xương bàn tay trước khi bake anim"). Tách các ngón trên lưới (bàn tay Meshy thường dính liền kiểu găng), đặt
   chuỗi xương ngón, weight ngón, thử tư thế nắm đấm thấy từng ngón cử động riêng rồi mới sang bước bake. Làm
   ngón sau khi bake (như Demoman) là phải xuất và bake lại toàn bộ.
   - Bàn tay có ngón rời (Heavy): mỗi ngón một chuỗi xương, đặt khớp gốc ngay sau mép găng.
   - Bàn tay dạng găng liền (Demoman): bốn chuỗi trỏ / giữa / nhẫn / út đặt dọc khối ngón, ngón cái giữ chuỗi cũ.
   - Hướng nghỉ của chuỗi ngón: xoay sao cho trục chuỗi cũ trùng trục ngón của model **và hướng cuộn về lòng bàn
     tay giữ nguyên**. Kiểm tra góc xoay của các ngón gần bằng nhau (Demoman: 32–36°).
   - Cần lưới bàn tay **mở**. Nếu lưới đang dùng đã bị bẻ thành nắm đấm thì lấy lại vị trí từ lưới gốc, khớp
     đỉnh theo UV (khớp theo thứ tự đỉnh không tin được).

### Bước 3 — Weight

1. Tay: phần lưới tay theo tay 100%, chuyển tiếp vào thân trên một dải khoảng 16 đơn vị.
2. **Chuyển tiếp weight không bao giờ vắt qua ranh giới màu** (cổ áo, mép găng, cổ tay áo). Dùng khoảng cách
   đo trên bề mặt (Dijkstra) tính từ vùng màu kia, có lề. Đây là lỗi Tho nhắc hai lần.
3. Ngón tay: phân vùng theo khoảng cách bề mặt từ đầu ngón, không theo dải toạ độ. Với găng liền: trộn giữa
   hai chuỗi kề nhau theo vị trí ngang bàn tay.
   - Vùng ngón cái chỉ lấy các đỉnh gần trục ngón cái. Lần đầu điều kiện quá rộng bắt nhầm đầu ngón trỏ, tạo gai.
4. **Phụ kiện mặc trên người (băng đạn, túi, lựu đạn): mỗi mảnh rời một bộ weight duy nhất, chỉ theo xương thân**
   (hông, 4 đốt sống). Không theo tay, vai hay cổ. Nếu không, tay đưa đi đâu phụ kiện bị kéo theo đó.
   - Sau khi dời khớp vai, kiểm tra lại: mảnh ở vai rất dễ bị gán theo cánh tay.
5. Đầu: cổ áo theo thân, chuyển tiếp nằm trong vùng da cổ.

### Bước 4 — Bake clip (`toy_retarget.py`)

Trước khi bake, **đọc controller của nhân vật** (`Assets/Animators/<Class>.controller`):

- Liệt kê clip theo layer. Layer `ArmLayer` và `LowerLayer` là **Additive**: clip bắn, nạp đạn, vung, tiếp đất.
- Xem tên clip controller dùng. Demoman dùng bản `.anim` chép riêng tên `demo.qc_skeleton_<take>`;
  `ToyCharacterBuilder.ClipKey` xử lý cả hai kiểu tên. Clip không có take thì phải alias (Demoman:
  `a_jumpfloat_PRIMARY`, `a_jumpstart_PRIMARY` dùng bản `SECONDARY`).
- Xem súng nào chạy với bộ clip nào. Demoman: súng phóng lựu dùng clip `SECONDARY`.

Bake:

1. Clip thường: `bake_clip(anim, action, rig, rest, gun_scale, two_handed=..., hold=..., posture=POSTURE,
   torso=torso_profile([RBody]))`.
   - `two_handed` và `hold` theo tag trong tên take (`PRIMARY`, `SECONDARY`, `selectionmenu`), `hold` lấy từ
     `hold_distance` của clip đứng tương ứng.
   - Chỉnh dáng (`POSTURE`) nằm trong bake. File `.tuning.json` để toàn số 0.
2. Clip Additive: `bake_clip(..., additive=True)`. Giữ nguyên góc xoay cục bộ của clip gốc, không chỉnh dáng,
   không IK, không đặt súng. Bake như clip thường làm anim bắn giật loạn.
3. `gun_scale`: chọn sao cho hai tay cầm vừa hai chỗ cầm của súng lớn nhất.
4. Ghi `write_clips`, thêm alias, ghi danh sách `additive` vào `.clips.json`.

Quy tắc đẩy tay khỏi thân (`torso=`), rút ra sau ba lần sửa:

- Thân model toy rộng hơn vai, nên clip gốc thả tay vào trong bụng. Đẩy khuỷu ra trước, rồi mới đến cẳng tay
  và bàn tay.
- **Khi tay trái đang nắm súng thì không dời súng để tránh bụng.** Dời súng làm tay phải chìm vào thân và tay
  trái duỗi thẳng. Chỉ xoay khuỷu trái ra khỏi bụng; súng nhích tối đa `max_gun` 6 và không quá `hold_reach` 0,93.
- Khuỷu luôn gập ra ngoài, theo hướng thoát khỏi bụng gần nhất; không ép cứng "ra ngoài + xuống".
- Lượng đẩy đo ở lượt một, làm mượt theo thời gian, áp ở lượt hai. Đẩy riêng từng khung sẽ giật.

Lỗi kỹ thuật hay gặp:

- FBX đặt bộ xương trong không gian đã xoay của armature: làm việc trong không gian thẳng đứng (`matrix_world`),
  ghi ra ma trận thô.
- Bake toàn bộ một nhân vật mất 40–120 giây, vượt thời gian chờ của công cụ Blender. Chạy bằng
  `bpy.app.timers.register`, ghi file log khi xong, rồi chờ file.
- `numpy.tofile` đôi khi báo `Invalid argument` trên Windows: ghi bằng `open(..., 'wb').write(arr.tobytes())` có
  thử lại.

### Bước 5 — Xuất và khuôn mặt

1. Xuất lưới: `export_toy(ToyArm, P_id, {}, {}, parts, json)` với `P_id` = ma trận nghỉ của `ToyArm`, rồi thêm
   `rig_rest`, `old_rest`, `parents`, `root_scale`, `gun_scale`, `check_old`, `check_clip`.
2. **Chạy `python Tools/CharArt/toy_face_shapes.py` sau MỖI lần xuất lưới**, rồi mới dựng trong Unity.
   - Lần xuất nào cũng đánh số đỉnh lại. Không bao giờ chép `shapes` từ json cũ: làm vậy một lần, chớp mắt xê
     dịch đỉnh ngẫu nhiên khắp thân mà không ai để ý.
   - Nhân vật mới cần một mục trong `CFG` của script: hộp mắt, hộp lông mày, hộp miệng, `socket`, `by_colour`,
     `amount`.
   - `Blink`: mảnh mắt ép thành nét ngang, lông mày hạ 1 đơn vị; `socket=True` nếu dưới mắt có vẽ hốc tối.
   - `MouthClose`: môi dưới và cằm kéo lên, răng/lưỡi dồn về đường khép rồi lùi vào trong. Miệng há rộng thì
     đặt `amount` < 1 (Heavy 0,55).
   - Script cũng vá lỗ nhỏ trên đầu và tô phẳng các tam giác có UV vắt qua vùng tối.
3. Cả chớp mắt lẫn đóng miệng chỉ chạy ở màn Home (`ToyProportions.showcase`, do `HomeManager` bật).

### Bước 6 — Dựng trong Unity (`BuildRig`)

Thêm menu `Build Toy <Name> (retargeted rig)` gọi
`BuildRig("<Rig>", "<Texture>", "Assets/Resources/Characters/TPS/TPS_<Class>.prefab", "<renderer gốc>", "TPS_<Class>_Toy", bodyElementParts)`.

Đọc dòng log, phải thấy đủ:

- `NOT retargeted: []` — không còn clip nào của controller thiếu take.
- `clip check: ... 0.00u/0.0deg` cho cả 6 xương — phép đổi Blender → Unity đúng.
- `ragdoll fitted: ...` — collider ragdoll / hitbox đã đo lại theo lưới toy.
- Số clip bằng số clip của controller.

Kiểm tra thêm trên prefab: không xương `bip_*` nào có scale khác 1. Prefab gốc có thể lưu sẵn scale
(`TPS_Demoman`: `bip_spine_1` = 1.5, mẹo "ngực to" cũ) và nó quay lại trong lúc ghi clip; `BuildRig` đặt lại hai
lần, nhưng vẫn phải nhìn.

## 4. Kiểm tra trước khi đưa cho Tho

Chạy hết, theo thứ tự này. Mỗi mục ghi lỗi nó từng bắt được.

1. **Số đo sau bake** (từ `.clips.bin`): tay trái hụt tay cầm dưới 1 đơn vị ở mọi clip; tầm với tay trái không
   quá 0,93; khuỷu và cổ tay phải nằm ngoài bề mặt thân; khuỷu lệch ra ngoài; chân không dưới sàn.
   *(bắt được: tay phải chìm vào thân, tay trái duỗi thẳng, khuỷu cong vào trong)*
2. **Ảnh tư thế** bằng `ToyCharacterBuilder.Preview`: đứng và chạy với từng súng, cận chiến, Home, nhảy; góc
   trước, góc nghiêng, góc trên xuống (pitch 55–60); cả đỏ và xanh.
3. **Ảnh lúc bắn**: `Preview(..., baseState, armState, armTime)` chạy Animator thật với layer bắn, đặt cạnh
   nhân vật gốc cùng trạng thái. *(bắt được: anim bắn giật, tay duỗi khi bắn)*
4. **Cận cảnh mọi khớp có hai màu gặp nhau** (cổ, cổ tay, mép găng, vai). *(Tho nhắc hai lần)*
5. **Cận cảnh bàn tay**: nắm đấm tay rảnh, tay ôm báng súng, tay cầm vũ khí cận chiến; đo độ giãn cạnh.
   *(bắt được: gai ở đầu ngón)*
6. **Phụ kiện** ở 10+ tư thế: giữ hình, không bị kéo theo tay.
7. **Khuôn mặt**: render từ lưới đã bake (`BakeMesh` vào `MeshFilter`). Camera ngoài Play mode **không** hiển
   thị `SetBlendShapeWeight`; ảnh "không đổi gì" không có nghĩa là shape hỏng hay đúng. Đo thêm vùng đỉnh mà
   mỗi shape làm dịch: phải nằm gọn trong đầu.
8. **Ragdoll**: thả rơi trong preview scene có physics riêng (`EditorSceneManager.NewPreviewScene`,
   `scene.GetPhysicsScene().Simulate`), so với nhân vật gốc: tốc độ xương, độ giãn khớp, phần da lún dưới sàn.
9. **Hitbox**: tỉ lệ bề mặt nằm trong collider, so với nhân vật gốc (gốc: 45% trong, 67% cách dưới 5 cm).
10. **Tỉ lệ thân** nhìn bằng mắt ở Home: thân trên to bất thường = có xương còn scale.
11. Những gì ảnh không kiểm được, nói rõ với Tho: chạy thật ở Home, trong trận, trên điện thoại, multiplayer,
    taunt, mũ và phụ kiện workshop.

## 5. Đã thử và bị từ chối (đừng làm lại)

- Scale xương cũ lúc chạy + chỉnh tay bằng IK lúc chạy: tay "uốn ẹo".
- Xoay hoặc scale súng cho khớp tay: súng quá to, ngắm lệch hướng.
- Đẩy cả khẩu súng ra xa để tay không chạm bụng: tay phải chìm vào thân, tay trái duỗi thẳng.
- Ép khuỷu "ra ngoài + xuống" bất kể tư thế: khuỷu lún sâu hơn vào bụng dưới.
- Gắn phụ kiện theo "phần thân nằm dưới nó" có cả weight tay: lộn xộn ở đa số anim.
- Ngậm hẳn một cái miệng dựng há rộng bằng blend shape: môi gãy thành gờ.
- Ngón tay bóp cò chính xác từng ngón: Tho muốn tự nhiên, không cần chính xác.

## 6. Làm việc với Unity qua MCP

- Mọi lệnh editor bắt đầu bằng `if (!Application.dataPath.Contains("Brawl Fortress")) return;`.
- **Không refresh, biên dịch hay dựng khi `EditorApplication.isPlaying`.** Editor đang đặt "Recompile And
  Continue Playing": sửa file `.cs` lúc Tho đang Play sẽ biên dịch lại giữa phiên chơi. Lúc đó chỉ đọc, hoặc sửa
  thử trên object đang chạy, rồi nhờ Tho dừng Play.
- Sau `AssetDatabase.Refresh()`, lệnh kế tiếp có thể vẫn chạy bằng bản biên dịch cũ, và **lỗi biên dịch không
  tự báo**. Trước khi tin kết quả: kiểm `EditorUtility.scriptCompilationFailed`, và kiểm dấu hiệu của code mới
  trong log (ví dụ `ragdoll fitted`). Tìm lỗi bằng `ReadConsole` với filter `ToyCharacterBuilder.cs(`.
- `RunCommand` không cho dùng: `System.Diagnostics.Stopwatch`, `System.Reflection.BindingFlags`,
  `AssetDatabase.DeleteAsset`. `Mesh` phải viết `UnityEngine.Mesh`. `Debug.Log` trong code editor không hiện
  trong kết quả lệnh: trả chuỗi về hoặc dùng field static.
- Muốn xoá asset: xoá file và `.meta` bằng shell.
- Bash heredoc chứa dấu nháy đơn hay hỏng: ghi script Python ra file trong scratchpad rồi chạy.
- File vừa bị Unity đọc có thể bị khoá: ghi có thử lại.
- Không lưu hay bỏ scene chưa lưu của Tho. `FlashScene` không bao giờ được để dirty.

## 7. Dung lượng và commit

- Clip `.anim` dạng text rất nặng (97 MB cho hai nhân vật) dù đã lược còn 16–19% số key. Báo Tho trước khi
  commit clip của nhân vật mới.
- Chỉ commit khi Tho bảo. Không đụng file của phiên khác đang sửa dở.
- File `.blend` không commit, chỉ nằm trên máy.

## 8. Việc còn dở của Heavy và Demoman

- Chưa xem chạy thật: màn Home, trong trận, ragdoll khi chết, điện thoại, multiplayer.
- Heavy: còn một vệt đen nhỏ ở thái dương; mắt nhắm hơi răng cưa; miệng chỉ khép hẹp; ở `deployed` khuỷu trái
  còn lún 4–6 đơn vị và bàn tay trái sát bụng.
- Demoman: chưa áp phép đẩy tay khỏi thân; nắm đấm có nếp sẫm ở khe ngón; khớp vai chưa soi cận màu.
- Clip taunt (`layer_taunt_*`, nằm ở layer chính) chưa xem.
- Hitbox giờ theo hình toy: đầu to hơn nhân vật gốc (Demoman bán kính 33 cm so với 18). Tho chưa quyết giữ
  hay thu nhỏ.
- Prefab toy chưa được đưa vào bản build (xem mục 2).

## 9. Engineer — đã dựng xong lần đầu (28 Nov 2026)

- Concept: `E:\Brawl Fortress Art\Ref\Characters\Models Meshy\Gemini_Generated_Image_kgd3hwkgd3hwkgd3.png`
  (tư thế chữ A, tay mở, miệng khép; bản cũ hơn ở thư mục cha là chữ T, găng liền — không dùng).
- Controller `Assets/Animators/Engineer.controller`: 77 clip. Ngoài PRIMARY / SECONDARY / MELEE còn hai bộ
  riêng của Engineer: `BOX` (take `*_BUILDING_DEPLOYED`, đang bê hộp đồ nghề) và `PDA`.
- Clip Additive (10): `AttackStand_PRIMARY`, `ReloadStand_PRIMARY`, `armslayer_melee_swing`,
  `AttackStand_SECONDARY`, `layer_reload_standing_arms_SECONDARY`, `jumpland_SECONDARY`, `jumpland_MELEE`,
  `jumpland_PRIMARY`, `jumpland_BUILDING_DEPLOYED`, `jumpland_PDA`.
- Tên clip lẫn hai kiểu: bản `.anim` chép riêng `engineer.qc_skeleton_<take>` và clip FBX `engineer.qc_skeleton|<take>`.
- FBX clip: `Assets/Models/Classes/Engineer/TPS/Animation_Engineer_{PRIMARY,SECONDARY,MELE,MELE_ALLCLASS,BUILDING,PDA,ITEM1,ITEM2,MENU_TAUNT,Taunt}.fbx`.
- `bodyElements` của prefab gốc: `[0]` mũ (`hat_bodygroup`), `[1]` găng (`glove_bodygroup`). Lưới toy phải tách
  **mũ bảo hộ** và **găng tay phải** thành hai phần rời theo đúng thứ tự đó. `robotarm_bodygroup` đang tắt.
- Prefab gốc không lưu scale xương nào; `spine1` có gán (BuildRig tự bỏ).
- Prefab có 4 Rigidbody không phải xương (`DispenserBlueprint`, `SentryBlueprint`, `TeleportEnterBlueprint`,
  `TeleportExitBlueprint`): `FitRagdoll` bỏ qua vì không có đỉnh nào thuộc chúng — kiểm lại trong log.

### Engineer: kết quả và cách đã làm (dùng lại cho nhân vật sau)

Số liệu: `K` 162,2 (model cao 154,2; hông 41,4 = xương hông cũ), `root_scale` 0,575 (= cao cũ 76,15 x 1,164 / cao
lưới; Heavy và Demoman cũng ra hệ số 1,164), `gun_scale` 1,9, khớp vai x ±17,5 (tỉ lệ tay/vai 1,09), 77/77 clip,
198 take đã bake (107 giây), clip `.anim` 54 MB. Phần lưới: `ToyBody` 17.913 tam giác, `ToyHat` 3.498 (mũ có thêm lớp
lót trong), `ToyGlove` 1.310. File Blender có sẵn các text block để chạy lại: `rig_build`, `weights_lib`,
`weights_run`, `bake_all`, `shot_helper`, `pose_helper`, `ToyEngineer_notes`.

Cách làm khác với Heavy / Demoman, nhanh hơn, nên dùng từ nay:

- **Không dùng bảng scale `S` nữa.** Đặt thẳng toạ độ từng khớp trong một bảng (`rig_build`): thân = xương cũ kéo
  giãn theo trục hông–cổ (2,333); chân = xương cũ + độ dời; tay = ba điểm vai / khuỷu / cổ tay đo trên lưới; ngón =
  toạ độ trong hệ trục bàn tay (dọc `A`, ngang `N` từ trỏ tới út, mu `B`). Hướng nghỉ của mỗi xương tay / bàn tay /
  ngón = hướng cũ xoay từ hướng đoạn xương cũ sang hướng đoạn trên model. Xương khác bám theo cha, độ dời nhân hệ số
  vùng (bàn tay 2,0: `weapon_bone` nằm giữa lòng bàn tay).
- **Không gian của FBX mỗi nhân vật có thể khác nhau.** Engineer: xương nghỉ của FBX là y-up, clip lại đứng thẳng
  z-up và armature không xoay (`W` = đơn vị); Heavy thì ngược lại. Quan hệ chung vẫn là `tư thế clip thô = Rx(+90) x
  nghỉ`. Làm việc trong không gian đứng thẳng `U = G x nghỉ` (`G = Rx(+90)`), khi xuất: `export_toy(ToyArm, {b: G @
  matrix_local}, ...)`, `rig_rest = G^-1 @ rest`, `old_rest = matrix_local`. Kiểm bằng `clip check 0.00u/0.0deg`.
- **`gun_scale` chọn theo tầm với của tay**, không lấy theo nhân vật trước: bake thử `stand_PRIMARY` và
  `a_runN_PRIMARY` với vài giá trị, đọc `pull_max` (súng bị kéo về vai trái bao xa). Engineer tay ngắn: 2,5 cho
  `pull_max` 37, 1,9 cho 14 (đứng) / 28 (chạy).
- Take nào cầm hai tay: đo `hold_distance` của clip đứng từng bộ; chỉ bộ nào tay trái gần `weapon_bone` và đúng là
  cầm súng mới bật `two_handed` (Engineer: PRIMARY 21,4 và PDA 9,9; súng lục, mỏ lết, hộp đồ nghề thì không).
- Weight đầu: mép cổ áo tìm bằng "đỉnh không đỏ kề đỉnh đỏ" phải giới hạn chiều cao, nếu không **môi đỏ bị nhận
  là mép cổ áo** và cả vùng miệng dính theo thân. Mọi đỉnh da phía trên mép cổ áo đều theo đầu, dải chuyển tiếp 0,5–5,5
  đơn vị đo trên bề mặt.
- Weight tay: vùng tay lấy theo khoảng cách bề mặt từ đầu ngón (46–64); điều kiện "cách trục tay dưới 12–16" chỉ áp
  gần thân, nếu áp cả ở khuỷu thì vành cổ tay áo dày bị kéo thành gai.
- Ngón dính liền của Meshy: chia theo dải ngang bàn tay, biên giữa hai ngón chỉ trộn ±0,5 đơn vị để từng ngón gập
  riêng; màng giữa các ngón giãn khi gập lệch nhau.
- Texture: Meshy chép màu găng tay phải sang **lòng bàn tay trái** (da trần). Kiểm lòng bàn tay của tay không đeo găng.
  Bản xanh: đổi hue chỉ trong các tam giác áo (theo vị trí trên lưới), trừ đi vùng UV của phần khác (môi bị dính
  xanh nếu chỉ lọc theo màu).
- Render workbench của Blender giữ texture cũ sau khi file PNG đổi: kiểm màu bằng cách đọc pixel, đừng tin ảnh.
- Lệnh Unity dài (BuildRig ~3–7 phút vì ghi 77 clip) vượt thời gian chờ của công cụ: xếp vào
  `EditorApplication.delayCall`, ghi kết quả ra `Tools/CharArt/export/<Rig>.build.log`, rồi chờ file.
- Engineer không có shape `Blink` / `MouthClose` (đeo kính, miệng khép): `ToyProportions` tự bỏ qua.

Sửa sau khi Tho xem ở popup chọn nhân vật (28 Nov 2026) — ba lỗi và bài học:

- **Cổ của nhân vật không có cổ.** Đầu toy ngồi thẳng trong cổ áo. Dải chuyển tiếp weight đầu ↔ thân đặt trên da hàm
  (thử 5,5 rồi 2,2 đơn vị) đều gấp nếp, lật mặt khi đầu nghiêng về vai, và lớp viền (outline) lộ ra thành mảnh đen
  răng cưa trên hàm. Cách đúng: **toàn bộ da đầu cứng theo `bip_head`**, rồi chạy `neck_skirt(RBody)`: các mặt nối mép
  dưới đầu với cổ áo thành một đoạn cổ ngắn thuộc về đầu (nhân đôi đỉnh phía cổ áo, cho weight đầu, hạ 5 đơn vị và
  thu 22% về trục cổ), tô một texel màu cằm, và bịt đáy bên trong cổ áo bằng một mặt quạt theo `bip_spine_3`. Đầu
  xoay trong cổ áo như quả cầu trong ổ, không còn gì bị kéo giãn. Thứ tự dựng lại: `weigh_all` → `neck_skirt` → xuất.
- **Mảnh đen lạ trên lưới trong Unity = lớp viền của FlatKit** (pass `Cull Front`). Nó lộ ra ở đúng chỗ mặt chính
  quay lưng về camera: tam giác lật, nếp gấp, hoặc một phần lưới đâm xuyên phần khác. Cách tìm nhanh: đổi tạm
  `_OutlineColor` sang xanh lá rồi render; trong Blender render cùng tư thế hai lần, bật và tắt backface culling.
  Ánh sáng studio của workbench làm các mặt khác hướng trông khác màu: đừng suy ra màu texture từ ảnh đó, đọc pixel.
- **Tư thế của clip có thể không còn chỗ trên thân toy.** Clip chờ ở màn chọn vác mỏ lết ngang sau gáy; đầu toy rộng
  gấp đôi nên cán đâm qua hàm. Sửa trong bake bằng `hand_fix` của `bake_clip` (xem `menu_fix` trong text
  `bake_all`): cổ tay dời ra cạnh đầu và bàn tay xoay 61° quanh trục đứng để cán chĩa ra sau vai, chỉ khi tay đang
  giơ ở vai. Đo vị trí vũ khí thật bằng một lệnh Unity (dựng prefab + item, đọc toạ độ xương và hai đầu lưới vũ khí).
  Đổi toạ độ Unity → Blender: `x_b = -x_u`, `y_b = -z_u`, `z_b = y_u` (tôi đã nhầm dấu x một lần).
- **Bản xanh**: không chỉ áo. Dây đeo quần, yếm, quần màu nâu đỏ sẫm cũng phải đổi (Tho: "vẫn bị một số chỗ đỏ như
  dây quần"). Lọc theo vùng "đồ mặc trên người" (mọi mảnh trừ da, dây cáp, găng, mũ), thêm nhánh cho màu đỏ sẫm bão hoà
  thấp. Dây cáp cam và đệm gối giữ nguyên.
- Đừng chèn chú thích vào giữa một dòng có nhiều lệnh nối bằng `;` khi vá text script: phần sau bị thành chú thích
  (làm mất weight đầu một lần).

Chưa làm / chưa kiểm cho Engineer: thả ragdoll và đo hitbox (mục 4.8, 4.9); cận cảnh khớp màu trong Unity (mới soi
trong Blender); taunt; clip BOX chỉ xem một tư thế (hộp sát mũ); mũ khi tắt để lộ đỉnh đầu phẳng và lông mày vàng;
chạy thật ở Home / trong trận / điện thoại.

### Engineer: dừng ở đây (28 Nov 2026)

Tho tạm dừng Engineer để thử một hướng làm mới; có thể quay lại. Trạng thái lúc dừng:

- Có đủ để chạy trong editor: `Assets/Art/Characters/ToyDemo/TPS_Engineer_Toy.prefab` (77/77 clip), texture
  `ToyEngineer_red/blue.png`, ba lưới `ToyEngineerRig_ToyBody/ToyHat/ToyGlove.asset`, file xuất
  `Tools/CharArt/export/ToyEngineerRig.*`, file Blender `Tools/CharArt/blend/ToyEngineer.blend` (ghi chú và mọi
  script nằm trong các text block của file). Chưa commit gì của Engineer.
- **Tho chưa duyệt**: "phần cằm đang bị cắt rời ra". Nguyên nhân tôi thấy: lưới đầu của Meshy kết thúc ở giữa cằm,
  phần dưới cằm là miếng vá của tôi; `neck_skirt` treo đoạn cổ từ mép đó nên đường nối nằm ngay trên cằm nhìn thấy
  được. Hướng sửa nếu quay lại: dựng lại mặt dưới cằm cho liền (kéo mép đầu xuống thành một đáy cầu khép kín bên
  trong cổ áo, làm mịn normal qua đường nối, vẽ lại texture vùng đó thay vì một texel phẳng), hoặc xin Meshy một
  model có cổ rõ ràng.

Việc còn thiếu của Engineer, theo thứ tự nên làm:

1. Sửa cằm / cổ (mục trên), rồi xem lại ở popup chọn nhân vật, cả đỏ và xanh.
2. Tho chưa xác nhận hai lỗi kia đã ổn: mỏ lết ở tư thế chờ (đã đưa ra cạnh đầu, nắm tay còn sát má) và màu bản
   xanh (đã đổi dây đeo, yếm, quần; cuộn dây cáp cam và đệm gối còn giữ).
3. Kiểm tra mục 4 chưa chạy: ragdoll (4.8), hitbox (4.9), cận cảnh khớp màu trong Unity (4.4), phụ kiện ở 10+ tư
   thế (4.6), số đo sau bake đầy đủ (4.1).
4. Clip chưa xem: taunt, bộ BOX ngoài tư thế đứng (hộp sát mũ), bộ PDA khi chạy, nạp đạn shotgun cả chu kì.
5. Ngón tay: mới chia bằng weight trên lưới dính liền; màng giữa các ngón giãn khi gập lệch. Chưa cắt rời lưới.
6. Khi tắt mũ (`bodyElements[0]`): đỉnh đầu phẳng, hai mảnh lông mày vàng lộ ra. Khi tắt găng (`[1]`): tay phải cụt
   ở cổ tay áo.
7. Mũi giày trái còn nếp nhăn nhỏ; mép găng răng cưa; vài đốm sáng li ti gần cằm.
8. `gun_scale` 1,9: Tho chưa nhận xét cỡ súng (mỏ lết trông nhỏ so với thân).
9. Chưa xem chạy thật: Home, trong trận, điện thoại, multiplayer. Chưa đưa prefab toy vào build. Chưa commit
   (thư mục clip 54 MB).

## 10. Medic: mesh từ Meshy Agent + remesh, hai bản lưới A / B (28 Nov 2026)

Hướng mới Tho đề xuất sau khi tạm dừng Engineer. Dựng xong, Tho chưa duyệt.

**Lấy model**

- Image-to-3D của Meshy không nhận mô tả hình khối bằng chữ (chỉ có `texture_prompt`): không thể "bảo" nó tách
  ngón tay hay tách phụ kiện. Thứ giúp được là ảnh đầu vào: ảnh trước + ảnh sau cắt từ concept, nền trắng
  (`Tools/CharArt/meshy_api/medic_front.png`, `medic_back.png`), tạo bằng nhiều ảnh (multi-image, 30 credit).
- Smart Topology chỉ nhận một ảnh: mặt sau bị đoán sai (ba lô). Không dùng cho nhân vật có đồ đeo sau lưng.
- Remesh trên web miễn phí: bản nhiều ảnh remesh về 50.000 tam giác là nguồn của bản A. 100.000 không đáng.
- Tool `generate_model` của unityMCP chỉ gửi ảnh + model: không dùng được cho việc này. Làm trên web (chế độ Agent).
- Báo Tho trước mỗi lần tiêu credit.

**Hai bản lưới, một bộ xương** (`Tools/CharArt/blend/ToyMedic.blend`, ghi chú trong text `ToyMedic_notes`)

- Bản A = `RBody` -> part `ToyBody` (50.682 tam giác): chỉ hiện ở Home. Bản B = `RBodyLod` -> part `ToyBodyLod`
  (7.094): hiện trong trận.
- Bản B làm SAU khi weight xong: copy `RBody`, Decimate (Collapse 0,14). Weight, UV, texture đi theo, không phải
  làm lại gì. Mặt (kính) phải được giữ: vertex group `dec` = 0,2 ở vùng mặt, 1 ở chỗ khác; không có nó gọng kính
  gãy ở 7k–10k.
- Unity: `BuildRig` thấy part `ToyBodyLod` thì gán `ToyProportions.detailMesh` / `matchMesh` và lưu prefab ở trạng
  thái trong trận (B bật, A tắt). `ToyProportions.ApplyDetail()` đổi theo `showcase` (HomeManager bật). Xem bản A
  trong `Preview`: đặt `ToyCharacterBuilder.PreviewShowcase = true`.
- Lưới Medic là MỘT khối liền (ba lô, kính, áo dính nhau): weight theo vị trí + màu (`weights_medic`), đầu cứng
  hoàn toàn, ba lô cứng theo cột sống. `bodyElements[0]` (ba lô) của TPS_Medic để rỗng.

**Số liệu**: không gian FBX như Heavy (`G` = đơn vị). `K` 121,175; `root_scale` 0,4209; `gun_scale` 3,2 (2,6 lúc đầu: Tho thấy vũ khí hơi nhỏ; cỡ súng so với nhân vật cũ = `gun_scale` x `root_scale`: Heavy 1,38, Demoman 1,56,
Medic 1,09 -> 1,35). Giữ súng hai tay: PRIMARY (súng kim) `hold` 11,2, SECONDARY (Medigun) `hold` 23,2. 85 take,
`left_miss` 0, `pull_max` 43 (`a_runNE_SECONDARY`).

**Bài học**

- Ống Medigun: `joint_hose01-05` treo dưới `weapon_bone_L`, mà Unity scale mọi `weapon_bone*` theo `gun_scale`:
  ống dài gấp 2,6 lần và chĩa lên trời. Sửa bằng tham số mới `post` của `bake_clip` (`make_hose` trong text
  `bake_all`): ống đi từ chỗ nối trên súng, vòng bên phải, tới điểm (4, 44, 86) dưới ba lô; vị trí ghi ra chia cho
  `gun_scale` quanh `weapon_bone_L`. Vũ khí nào có xương phụ treo dưới `weapon_bone*` cũng cần kiểm tra như vậy.
- Texture Meshy có vết ở chỗ camera trận nhìn thẳng vào (vòng đỏ trên đỉnh tóc): render từ trên xuống (pitch 58)
  trước khi báo xong.
- Texture xanh: đổi hue vùng đỏ ngoài UV của đầu và chân, rồi lấp các chấm đỏ còn sót cạnh vùng đã đổi.
- Armature clip bị ẩn trong viewport thì pose không cập nhật (số liệu bake giống hệt nhau): để hiện.

**Còn thiếu**: chớp mắt / đóng miệng (chưa có mục Medic trong `CFG` của `toy_face_shapes.py`); mảnh viền đen ở cổ
áo khi đầu ngửa; hai clip `..._taunt_surgeons_squeezebox_loop` / `..._time_out_therapy_loop` (file .anim, không có
take trong FBX) chưa retarget; chưa chạy Play mode (Home và trận), chưa thử chuyển A/B lúc chạy thật.

**Idle ở Home, không cầm vũ khí** (Tho, 28 Nov 2026: Home chỉ cần cho thấy nhân vật đang chọn, tạo dáng ngầu, không
lộ khuyết điểm của các clip cầm súng)

- Clip `home_idle` (`ToyCharacterBuilder.HomeIdleClip`) = take `stand_MELEE` đã bake, bỏ vũ khí (thế thủ quyền,
  có sẵn nhịp chuyển động của clip gốc). `bake_all` chép nó vào `.clips.bin` dưới tên `home_idle`.
- **KHÔNG tự dựng dáng bằng code.** Bản đầu (text `home_pose_lib` / `home_pose`: IK tay 2 khúc, hai tay chống hông,
  ngón tay gập bằng code) bị Tho bác: "idle đang méo mó lộn xộn quá". Cổ tay xoắn, găng và ngón tay nhàu, vì code
  không kiểm soát được độ xoắn của cẳng tay / bàn tay. Bàn tay phải lấy từ một take cũ (xoay ngón tay do animator
  gốc làm). Muốn dáng khác: chọn một take cũ khác (taunt, menu...) rồi chỉ sửa nhẹ thân / đầu.
- Khoanh tay hoặc tay lên cằm không với tới được trên model chibi (tay dài 61, đầu rộng 100).
- Unity: `BuildRig` thấy clip `home_idle` thì tạo `<Rig>_Home.controller` (một state lặp; tham số và tên layer chép
  từ controller trận để `SetTrigger("Menu")`, đổi vũ khí không báo lỗi) và gán `ToyProportions.showcaseController`.
  Khi `showcase` bật, `ApplyShowcase()` đổi controller và ẩn vũ khí mỗi khung (`RemotePlayer.HideWeaponItem`).
  Nhân vật không có clip này (Heavy, Demoman) giữ cách cũ.
- Xem trong editor: `Preview(prefab, "", t, ..., baseState: "HomeIdle")` với `PreviewShowcase = true` (chạy qua đúng
  controller Home). Chưa chạy Play mode.

**Medic: tạm dừng (28 Nov 2026).** Sau idle Home thứ hai (thế thủ quyền) Tho trả lời "Không ổn. tạm dừng medic ở đây" và chuyển sang thử Pyro với Smart Topology (model Meshy 7, không phải N1) làm bản A. Tho không nói rõ chỗ nào không ổn. Chưa commit gì của Medic.

## 11. Pyro: Smart Topology + Meshy 7 (28 Nov 2026)

Tho yêu cầu thử sau khi tạm dừng Medic. Dựng xong trong Unity, Tho chưa duyệt. File: `blend/ToyPyro.blend`
(ghi chú trong text `ToyPyro_notes`), prefab `TPS_Pyro_Toy`, menu `Tools/Characters/Build Toy Pyro (retargeted rig)`.

**Tạo model**: tab Smart Topology (Meshy T2.5), một ảnh mặt trước (`meshy_api/pyro_front.png`), 30.000 đa giác,
`Mô hình` = **Meshy 7** (không phải Meshy N1), texture 2K, Tư thế A: 15 credit. Kết quả 31.268 tam giác.

**Khác với bản remesh (Medic)**: lưới Smart Topology gồm **nhiều mảnh rời** (Pyro: 18 mảnh — thân, đầu, phin lọc,
mắt kính, 3 ống đạn, túi, dây đeo, bình khí). Lợi:

- Tách / dời từng bộ phận được ngay. Tho thấy bình khí lệch một bên: dời 5 mảnh của bình về x = 0 rồi đẩy sát lưng
  (đo khe theo từng lát z). Kiểm bằng ảnh nhìn từ sau và từ bên.
- Weight theo mảnh: đầu + mặt nạ cứng theo `bip_head`, bình theo `bip_spine_2`, ống đạn `bip_spine_1`, túi
  `bip_spine_0`; dây đeo chép weight của điểm thân gần nhất; chỉ thân (mảnh 0) phải chia theo vị trí. Đầu là quả cầu
  úp lên cổ: không có đường nối cằm / cổ áo như Engineer, Medic.
- Mã mảnh lưu ở thuộc tính đỉnh `island` (đếm sau khi weld 1e-5).

Hại / lưu ý:

- 799 cạnh hở, 47 vòng: `bmesh.ops.holes_fill` vá hết các lỗ; hai vòng lớn là dây đeo dạng tấm hở mặt sau (để vậy).
  Mặt vá lấy UV của đỉnh biên nên có tam giác UV rất rộng: khi rasterize mặt nạ UV phải bỏ tam giác rộng hơn ~110 px,
  nếu không mặt nạ phủ gần hết texture (texture xanh lần đầu gần như không đổi màu).
- Chỉ một ảnh: mặt sau do Meshy đoán. Pyro đoán gần đúng, bình lệch; Medic đoán sai ba lô.
- Tay rất ngắn, bàn tay chỉ có ngón cái + 3 mẩu ngón đã rời sẵn: xương index / middle / ring, pinky không dùng.

**Không gian toạ độ (bẫy)**: `Pyro.fbx` nghỉ y-up, clip dựng thẳng z-up với `W` = đơn vị (như Engineer), NHƯNG
TPS_Pyro phát clip trong không gian nghỉ (log Unity `prefab pose vs bind 0.0 deg`; Engineer là 90). Xuất như
Engineer (`G` = Rx(+90)) thì `clip check` lệch 90°/hàng chục đơn vị. Sửa: nhân mọi khung clip và `check_old` với
Rx(-90) trước khi ghi (`bake_all` của Pyro làm sẵn). Luôn đọc dòng `clip check` trước khi render.

**Số liệu**: `K` 227,35 (hông cao 0,20 trên bàn chân), model cao 215,8, `root_scale` 0,4298, `gun_scale` 3,2,
`SPINE` 3,38, `LEG_OFF` (14,6; 4,5; 0), vai (21,6; 4,5; 107,9), khuỷu (47,7; 8; 91,9), cổ tay (70,5; 4,5; 79,4).
Giữ hai tay: PRIMARY `hold` 27,3, SECONDARY 19,8. 102 take, `left_miss` 0, `pull_max` 38,3 (`a_runNE_SECONDARY`).
Clip cộng thêm: `jumpland_`, `AttackStand_`, `ReloadStand_`, `SECONDARYAttackStand`, `a_secondary_reload`,
`layer_reload` (KHÔNG gồm `jumplandPose_`). Bản B: Decimate về 7.000. Không có `home_idle`: Home dùng anim cũ.

**Còn thiếu**: `bodyElements` của TPS_Pyro (đầu, ba lô, lựu đạn, tay phải) chưa tách part riêng (item thay đầu / ba
lô sẽ chồng lên); chưa chạy Play mode; chưa có kiểm tra viền (outline) cận cảnh.

**Idle Home không vũ khí: CHỈ là thử nghiệm trên Medic.** Tho, 28 Nov 2026: "anim màn home vẫn giữ như cũ, lúc nãy
chỉ làm với medic để test thôi". Nhân vật mới KHÔNG bake clip `home_idle`; Home phát clip cũ với vũ khí như trước
(`ToyProportions.showcaseController` để trống). Cơ chế trong `BuildRig` / `ToyProportions` vẫn còn nhưng chỉ chạy khi
file clip có `home_idle` (hiện chỉ Medic, đang tạm dừng). Pyro đã bỏ; file `ToyPyroRig_Home.controller` và
`ToyPyroRig_Clips/ToyPyroRig_home_idle.anim` còn lại trong thư mục nhưng không được dùng.

**Pyro sau khi Tho xem (28 Nov 2026)**: "bàn tay có vẻ đang lộn xộn. và dáng đứng hơi bị chu mông ra quá, bàn chân hơi
mở (chữ v) ra quá".

- Bàn tay: mẩu ngón chỉ dài ~12 đơn vị; gập cả 3 khớp thì cuộn thành cục. Giờ mẩu ngón chỉ theo khớp đầu, 60%
  (`weights_pyro`, hằng `FINGER`), ngón cái chỉ theo `bip_thumb_0`. Ngón ngắn = ít khớp.
- Chu mông: clip đứng gốc khuỵu (đùi ngả 28° về trước, cột sống 16°). Thân tròn + chân chỉ bằng 1/4 chiều cao thì cả
  thân bị đẩy ra sau bàn chân. Sửa trong bake: `POSTURE_PYRO` (`pelvis_level` 1, `waist_relax` 1, `upper_back_keep`
  0,15) và hook `make_legs` (text `legs_post`, tham số `post` của `bake_clip`): đùi / ống chân chỉ giữ 40% độ gập so
  với tư thế nghỉ, thân nâng / hạ để bàn chân thấp hơn giữ nguyên độ cao. `POSTURE` mặc định KHÔNG đủ: nó không
  đụng tới chân.
- Chân chữ V: mỗi chân (cả chân, quay quanh trục đứng qua hông) xoay 70% về hướng trung bình của hai bàn chân. Không
  so với hướng xương chậu: thế đứng gốc xoay cả hông ~35° nên một chân trước một chân sau.
- Xem kết quả trong Blender không cần build: text `clip_view` (`apply_clip(tên, khung)` đặt ToyRig theo khung đã bake).
- Sau chỉnh: `pull_max` 51,8 (`a_runN_PRIMARY`), ảnh chạy không thấy lỗi; chưa xem trong Play mode.

**Pyro, lượt xem thứ hai của Tho (28 Nov 2026)**: "đang chân cao chân thấp, tay vẫn chưa được, thử không có anim ngón
tay mà để bàn tay hơi nắm lại (như demoman trước đây)".

- Bàn tay: BỎ anim ngón. Cả bàn tay cứng theo `bip_hand`; mẩu ngón được uốn sẵn trong lưới 50° quanh đường khớp
  (`weights_pyro`: `CURL`, `KNUCKLE`), thành bàn tay nắm hờ. Với ngón ngắn / dính đây là lựa chọn mặc định; chỉ làm
  xương ngón khi model có ngón dài rời hẳn. (Giảm còn một khớp ở lượt trước vẫn bị chê.)
- Chân cao chân thấp: bản `make_legs` đầu chỉ giữ độ cao của bàn chân thấp hơn; clip gốc lại đứng trên bàn chân
  nghiêng (mắt cá hai bên lệch ~2 đơn vị, hợp với bàn chân dài cũ). Giày của toy là khối ngắn nên một đế hở đất 3,4
  đơn vị. Giờ: bàn chân chạm đất (mắt cá cách độ cao nghỉ < 1,5, tắt dần tới 6) được xoay phẳng, giữ hướng, mắt cá về
  độ cao nghỉ; IK 2 khúc đưa từng bàn chân về đúng độ cao; không góc đế giày nào dưới sàn (`SOLES`). Kiểm bằng số:
  đế giày thấp nhất mỗi bên sau khi áp khung đã bake (đứng: 0,32 / 0,00; chạy: không âm).

**Pyro, lượt ba (28 Nov 2026)**: "bàn tay nắm hờ chưa ok lắm tôi thấy vẫn hơi nhăn nheo". Xoay phẳng mẩu ngón quanh đường
khớp làm mặt lòng bàn tay gấp nếp. Đúng cách (đã dùng cho Demoman, `toy_pipeline.bend_fingers`): **cuộn phần đầu bàn
tay quanh một hình trụ** nằm ngang dưới lòng bàn tay (cung tròn, mặt trong co đều), rồi làm mịn nhẹ. Tham số trong
`weights_pyro`: `BEND_T0` 12, `BEND_R` 10, `BEND_MAX` 0,9 rad, `BEND_MID` -1,5, `SMOOTH_IT` 3, `SMOOTH_K` 0,35. Ngón cái
để nguyên. Kiểm bằng ảnh cận từ dưới lòng bàn tay, từ bên và chéo trên, cả hai tay, TRƯỚC khi build. Đổi dáng bàn tay
không cần bake lại clip (bàn tay cứng), chỉ cần weight -> bản B -> xuất -> build.

**Pyro, lượt bốn (28–29 Nov 2026)**: Tho gửi ảnh Home: "dáng này súng đang xuyên vào thân".

- Nguyên nhân 1: `selectionMenu_*` được bake một tay trong khi clip menu của Pyro cầm súng phun lửa bằng hai tay
  (khoảng cách tay trái – `weapon_bone` cố định 25,2 suốt clip). Đo trước khi chọn một tay / hai tay cho clip menu.
- Nguyên nhân 2 (chính, ở mọi clip hai tay): tay trái ngắn không với tới tay cầm trước qua cái bụng tròn, nên
  `bake_clip` kéo cả súng về vai trái (`pull` 40–59 đơn vị) và lôi tay phải + thân súng vào trong bụng. Tham số mới
  `max_pull` của `bake_clip` (Pyro: 8): giới hạn độ kéo, đẩy tay phải ra khỏi thân lại; đổi lại tay trái dừng trước
  tay cầm (`left_miss` tới 40). Tăng `arm_radius` hay `hand_fix` KHÔNG giải quyết (bị bước hai tay ghi đè).
- **Đo bằng số, không nhìn ảnh**: `ToyCharacterBuilder.GunInsideTorso` (in trong log của `Preview` khi có item):
  số đỉnh của vũ khí nằm trong đường bao thân theo từng lát cao 3 cm và độ sâu lớn nhất. Thân = đỉnh skin chủ yếu
  theo xương chậu / cột sống, bỏ các phụ kiện cứng (weight 1 trên `bip_spine_0/1/2`: bình khí, ống đạn, túi).
  Chạy trên các clip đứng / chạy / menu ở vài thời điểm sau MỖI lần bake.
- Kết quả Pyro: menu 2.455 đỉnh / 28 cm -> 0–2 đỉnh; shotgun 0 ở mọi clip đã đo; súng phun lửa còn chạm ở
  `stand_PRIMARY` (~170 đỉnh, 10 cm, chỗ báng sát hông), `a_runW_PRIMARY` (13 cm) và nặng nhất `a_runS_PRIMARY`
  (1.200–1.500 đỉnh, 15–18 cm): CHƯA sửa.
- Thử nhanh thiết lập bake trên vài take: text `rebake_some` (`rebake(takes, **kw)`), khỏi bake cả 102 take.

**Pyro, lượt năm (29 Nov 2026)**: "Bây giờ bị giật cục rồi, thôi cứ để như anim gốc đi".

- Đã bỏ `max_pull` và trả clip menu về bake một tay (trạng thái trước lượt bốn). Hệ quả: súng lại xuyên thân ở Home
  (3.882 đỉnh, 29 cm) — Tho chọn chuyển động gốc thay vì súng không xuyên. `max_pull` vẫn còn trong `bake_clip`
  (mặc định tắt); muốn dùng lại phải làm mượt theo thời gian trước (giới hạn kéo + lần đẩy thứ hai tính theo từng khung).
- Chỗ giật NẶNG HƠN nằm ở hook chân `make_legs` trên các clip chạy (có từ lượt hai, tôi không đo nên không thấy):
  hông nhảy 44 -> 65 đơn vị trong một khung, gia tốc hông 16 so với 2 của clip gốc. Giờ hook chỉ chạy trên clip đứng
  tại chỗ (`STAND_ONLY = ('stand_', 'selectionMenu')` trong `bake_all`); clip chạy / nhảy / taunt giữ chân gốc.
- **Kiểm độ mượt sau MỖI lần bake**: với mỗi clip không cộng thêm, lấy sai phân bậc hai theo khung của vị trí
  `bip_pelvis` (và tay, chân) trong `.clips.bin`, so với clip gốc. Sau khi sửa: trung vị tỉ số 1,0, lớn nhất 2,3
  (`selectionMenu_Anim01`). Ảnh tĩnh không bao giờ cho thấy giật.

## 12. Pyro, model thứ hai theo concept mới của Tho (29 Nov 2026)

Tho gửi concept khác (tay chân dài hơn, thân thon, đầu nhỏ hơn): "Làm lại pyro với concept này, tôi nghĩ nó sẽ dễ dàng
bake lại anim cũ hơn". Đúng như vậy. File `blend/ToyPyro2.blend` (ghi chú `ToyPyro2_notes`), xuất `ToyPyro2Rig.*`,
menu `Tools/Characters/Build Toy Pyro 2 (retargeted rig)`; prefab vẫn là `TPS_Pyro_Toy` (ghi đè bản đầu; bản đầu
dựng lại được bằng menu cũ, hai menu ghi cùng một prefab). Tho chưa duyệt.

- Tạo: Smart Topology + Meshy 7, 30k, 15 credit, ảnh `meshy_api/pyro2_front.png` (Tho đổi sang ảnh nét hơn trước khi
  tạo). 31.515 tam giác. Lần này chỉ 6 mảnh: đầu + thân + dây + tay + chân DÍNH LIỀN, rời chỉ có phin lọc bên, 3 ống
  đạn, túi. Weight đầu theo vị trí (trên cổ z 119–126 + phần mặt nạ thòng trước cổ).
- **Bình khí lấy từ model Pyro GỐC** (`backpack_bodygroup` của `Pyro.fbx`), không phải bản Meshy — Tho yêu cầu. Trong
  Blender: `RTank`, căn giữa, x/y x2,7, z x2,0, áp vào lưng, cứng theo `bip_spine_2`, part `ToyTank`. Trong Unity:
  `BuildRig(..., materialsFrom: {"ToyTank": "backpack_bodygroup"})` cho part dùng material + màu đội của renderer
  cũ (UV của nó là texture cũ); `bodyElementParts = { null, "ToyTank" }` để nó là `bodyElements[1]` (ba lô) — phần tử
  `null` = không có part. Cách này dùng được cho mọi món lấy từ model gốc.
- Bàn tay: model đã có 4 ngón + ngón cái ở dáng nắm hờ tự nhiên: để NGUYÊN, cứng theo `bip_hand`, không uốn (uốn thử
  chỉ làm nhăn), không anim ngón.
- Bake như chuẩn, gần chuyển động gốc nhất: `POSTURE` mặc định, không hook chân, không `max_pull`; clip menu hai tay.
  `K` 189,46, cao 180,1, `root_scale` 0,5149, `gun_scale` 2,7 (tỉ lệ súng 1,39).
- Số đo so với model đầu (cùng anim gốc): súng trong thân ở Home 292 đỉnh / 18,8 cm (model đầu 3.882 / 29 cm), đứng
  51 đỉnh / 7 cm, shotgun đứng 0. Độ mượt: trung vị tỉ số gia tốc hông 1,0; lớn nhất 4,9 (`a_jumpstart_SECONDARY`).
- Lỗi lưới phải soi từ SAU: một khe hở nhỏ + mặt lộn chiều ở sau gáy hiện thành vệt đen (camera trận nhìn từ sau /
  trên). Vá bằng `triangle_fill` trên các cạnh hở trong vùng, lật pháp tuyến ra ngoài.
- Còn thiếu: 3 `bodyElements` còn lại (đầu, lựu đạn, tay phải); súng phun lửa còn lấn thân ở Home và khi chạy
  (10–19 cm); chưa chạy Play mode.

**Pyro 2: CẤT LẠI (29 Nov 2026).** Tho: "lưu pyro này và các phần cần làm tiếp vào 1 chỗ nào đấy rồi quay lại pyro đầu
tròn trước đây". Game đang dùng lại Pyro ĐẦU (mục 11): `TPS_Pyro_Toy.prefab` = build từ `ToyPyroRig`.

Pyro 2 nằm ở:
- Prefab: `Assets/Art/Characters/ToyDemo/TPS_Pyro_Toy_v2.prefab` (bản sao; game không nạp vì tên không phải
  `TPS_Pyro_Toy`). Lưới, clip, controller, texture: `ToyPyro2Rig_*`, `ToyPyro2Rig_Clips/`, `ToyPyro2_red/blue.*`.
- Blender: `Tools/CharArt/blend/ToyPyro2.blend` (text `ToyPyro2_notes`). Xuất: `Tools/CharArt/export/ToyPyro2Rig.*`.
- GLB: `Meshy_AI_Little_Pyro_20261128_texture.glb`; ảnh đầu vào `meshy_api/pyro2_front.png`.
- Dùng lại: menu `Tools/Characters/Build Toy Pyro 2 (retargeted rig)` (ghi đè `TPS_Pyro_Toy`; muốn về bản đầu thì
  chạy `Build Toy Pyro`). Trước khi ghi đè, kiểm bản đang dùng là bản nào: bản 2 có renderer `ToyTank`.

Việc còn lại của Pyro 2, theo thứ tự:
1. Tho xem trong Play mode (Home + một trận) — chưa ai xem nó chạy.
2. Súng phun lửa còn lấn thân: Home 292 đỉnh / 18,8 cm, `a_runN_PRIMARY` tới 14,8 cm, `a_runW_PRIMARY` 12,7 cm,
   `selectionMenu_Anim01` 18,6 cm. Muốn sửa phải làm MƯỢT theo thời gian (`max_pull` từng khung đã gây giật).
3. `a_jumpstart_SECONDARY`: gia tốc hông gấp 4,9 lần clip gốc ở một khung — xem lúc bật nhảy với shotgun.
4. `bodyElements` còn thiếu: [0] đầu, [2] lựu đạn (3 ống đạn là mảnh rời 2 / 4 / 5: tách part dễ), [3] tay phải.
5. Bình khí gốc: kiểm tỉ lệ / vị trí bằng mắt của Tho (x/y x2,7, z x2,0); màu đội xanh lấy từ material cũ.
6. Viền (outline) cận cảnh bản A, nhất là cổ áo đứng và quanh mặt nạ; 97 cạnh hở còn lại (dây đeo, cổ).
7. Chưa có kiểm tra bản B trong trận (7.000 tam giác) ngoài một ảnh nhìn từ trên.

## 13. QUY TẮC: đặt khớp theo TỈ LỆ XƯƠNG so với model gốc (cách của Demoman) — 29 Nov 2026

Tho, 29 Nov 2026: "check lại cách làm anim của demoman ... đặc biệt phần cầm vũ khí, dáng đứng, trước đây tôi đã bảo
dùng cách đo tỉ lệ xương model mới so với model gốc để làm lại anim cho phù hợp cho demoman, có phải vì thế mà nó
chuẩn không, nếu đúng hãy lưu vào quy tắc làm". Trả lời: đúng, phần lớn là vì thế. Đây là quy tắc bắt buộc từ nay.

**Vì sao.** `bake_clip` giữ nguyên góc xoay của clip gốc và chỉ co giãn các đoạn xương theo tỉ lệ mới/cũ. Clip gốc
chỉ "khớp" (hai tay gặp nhau trên súng, chân đứng đúng) khi các tỉ lệ đó gần bằng nhau giữa các bộ phận. Demoman
được dựng bằng cách đo: bộ xương CŨ được co giãn theo từng vùng cho vừa model (bảng `S` trong `ToyDemoman_notes`),
khớp nằm ở chỗ bộ xương cũ rơi vào, không phải ở tâm các khối lưới. Từ Engineer tôi đổi sang "bảng khớp tường minh"
(đo vị trí trên lưới, mục 9 ghi là "nhanh hơn, nên dùng từ nay") — đó là chỗ lệch khỏi cách của Demoman.

Hệ số mới/cũ của từng đoạn (đo từ `rig_rest` / `old_rest` trong các file `.json`):

| Đoạn | Demoman | Heavy | Engineer | Medic | Pyro 1 (trước khi sửa) | Pyro 2 |
|---|---|---|---|---|---|---|
| Cột sống hông–cổ | 2,65 | 2,14 | 2,33 | 3,91 | 3,38 | 3,18 |
| Cánh tay trên | 2,36 | 1,66 | 1,68 | 2,42 | 2,24 | 2,02 |
| Cẳng tay | 1,53 | 1,11 | 1,56 | 2,61 | 2,27 | 2,19 |
| Bàn tay → khớp ngón | 2,02 | 2,32 | 2,41 | 2,35 | **3,39** | 2,34 |
| Đùi / ống chân | 1,13 | 1,26 | 1,00 | 1,00 | 1,00 | 1,00 |
| Rộng vai | 2,39 | 1,55 | 1,83 | **4,18** | 2,29 | 2,00 |
| Rộng hông | 2,38 | 2,15 | 2,72 | 2,29 | **3,69** | **3,48** |
| Tay / nửa vai (gốc → mới) | 2,53 → 2,09 | 2,31 → 2,10 | 2,47 → 2,19 | 2,82 → **1,70** | 2,68 → 2,64 | 2,68 → 2,81 |

Demoman: vai và hông cùng hệ số (2,39 / 2,38), khớp ngón theo hệ số của tay (2,0), các hệ số phần thân trên nằm gọn
trong 1,5–2,7. Các nhân vật sau có chỗ lệch hẳn (in đậm): hông Pyro rộng gấp 3,7 trong khi vai 2,3; khớp ngón Pyro
3,4; vai Medic 4,2 làm tay chỉ còn 1,7 lần nửa vai (cầm súng hụt).

**Cách làm (mỗi nhân vật, TRƯỚC khi weight và bake):**

1. Đo đoạn xương cũ trên `ToyArm` và chỗ tương ứng trên model, lập bảng hệ số như trên, in ra và ghi vào
   `Toy<Name>_notes`.
2. Chọn một hệ số bề ngang chung cho **vai và hông** (lấy theo vai sau khi đã dời khớp vai vào trong để tay / nửa vai
   ≈ tỉ lệ gốc, mục 3 bước 2). Khớp hông đặt theo hệ số đó, KHÔNG đặt vào tâm ống chân của lưới.
3. Khớp gốc ngón (`FJ[0]`), `weapon_bone` và các xương con của bàn tay theo hệ số của cánh tay, không theo chỗ ngón
   bắt đầu trên lưới. Weight ngón vẫn theo hình học của lưới.
4. Cánh tay trên và cẳng tay: giữ tỉ lệ giữa hai đoạn gần gốc nếu lưới cho phép (khuỷu đặt theo tỉ lệ, không theo
   nếp tay áo).
5. Hệ số nào lệch quá ~20% so với các đoạn cùng nhóm mà lưới không cho sửa (thân quá to, tay quá ngắn) thì **báo Tho
   trước khi bake**: đó là vấn đề của concept, không bake nào cứu được (Pyro 1, Medic).
6. Bake bằng thiết lập chuẩn như Demoman: `posture=POSTURE` mặc định, hai tay theo tag (`PRIMARY`, `SECONDARY`,
   `selectionMenu`), clip cộng thêm `additive=True`, không hook riêng cho từng nhân vật. Mọi chỉnh sửa theo từng khung
   thêm vào sau (hook chân, `max_pull`) đều đã gây giật hoặc bị Tho bác.
7. Sau bake vẫn đo: độ mượt so với clip gốc, súng trong thân (`GunInsideTorso`), đế giày.

Chưa kiểm chứng bằng thí nghiệm tách riêng từng yếu tố: kết luận dựa trên bảng hệ số và trên việc Demoman / Heavy
(dựng theo cách đo) là hai bản Tho đã duyệt. Model Demoman cũng có dáng gần nhân vật gốc hơn (chân dài hơn: đùi x1,13).

## 14. Pipeline tự động `toy_auto.py` (chạy đêm 29 Nov 2026, cả 9 nhân vật)

Chi tiết từng nhân vật, số liệu và việc Tho cần xem: `Tools/CharArt/NIGHT_RUN.md`. Cách chạy một nhân vật ở mục "Cách
chạy một nhân vật" của file đó (Blender: `setup` -> `rig` -> `bake` -> `finish`; Unity: `ToyNightRun.BuildNew` /
`CheckNew`). Bài học thêm:

- Sau `read_homefile` phải là lần gọi MCP riêng rồi mới import FBX. `toy_retarget` được giữ trong
  `bpy.app.driver_namespace['rt']`: sửa file đó thì `pop('rt')` trước khi bake.
- `export_toy` chỉ nhận tam giác: sau mọi thao tác cắt lưới (`cut_back`) phải tam giác hoá, nếu không lưới A vỡ gai.
- Meshy vẫn sinh ba lô dù ảnh đã xoá bình: Pyro dính liền lưng (`cut_back`), Medic là các mảnh rời (`drop_islands`).
- Cẳng tay to áp hông (Heavy): khoảng cách bề mặt từ ngón tay tới bụng ngắn, bụng và dây đạn đi theo tay ->
  `rig(cls, tube=True)` (đi trong ống quanh trục tay; bán kính tay đo theo bề dày trước-sau).
- Mảnh rời trùm xuống chân (quần Sniper) phải weight theo vị trí, không gán cứng vào hông.
- Súng đi theo `weapon_bone_L` (medigun): `bake(cls, left_gun_tags=('SECONDARY',), hose_attach=(x, y, z))`.
- Bảng ghép súng với bộ clip: Demoman sticky = PRIMARY, phóng lựu = SECONDARY; Spy súng lục = SECONDARY.
- Texture xanh: màu da đọc ở đầu rồi chừa ra (`skin_guard`); nhân vật có mặt nạ đỏ (Spy) thì `keep_bones=()`,
  `keep_rigid=False` và hue hẹp.
- Prefab cũ lưu scale xương (`TPS_Demoman` `bip_spine_1` 1,5): phép kiểm clip phải bỏ scale đó (đã sửa trong `BuildRig`).

## 15. Tinh chỉnh sau lượt đêm (`toy_fix.py`, 29 Nov 2026) — làm trên Demoman trước

Tho xem 9 nhân vật của lượt đêm: "tất cả đều đang bị kéo mesh biến dạng, móp, mesh bị hở, màu bị lem, chân cao chân
thấp". `toy_auto.py` đã bỏ qua các luật ở bước 1.3 và bước 3 của guide này. `toy_fix.py` làm lại đúng luật, thứ tự:

1. Lưu `M` (`export/ToyN<Class>Rig.M.json`) rồi `tf['repair'](drop=(...))` trên `PA`:
   - Bỏ hẳn mảnh "rách" (Demoman: hai nhãn cầu, mảnh 6 / 7, 655 cạnh hở; mắt vẽ sẵn trên mặt nằm ngay dưới).
   - Vòng hở nhỏ: `holes_fill` bỏ sót các vòng 4–6 cạnh; tự tạo mặt trên vòng đã xếp thứ tự. Phải ra `open_after` 0.
   - Nếp gãy > 100° trong vùng một màu của mảnh chính: làm mịn, chặn 1,2% chiều cao.
2. `tf['reweigh'](cls, M0)` = `ta['rig'](overrides=M0)` (khớp y như cũ nên clip đã bake vẫn dùng được) rồi:
   - `torso_islands`: mảnh rời nằm trong vai (lựu đạn trước ngực) bị weight theo tay -> một xương thân.
   - `widen_knee`: dải gối ±4,5% chiều cao (dải hẹp làm gấu quần phồng gãy thành gai).
   - `refine_weights` -> `joint_cut`: đường cắt giữa cha / con dời về đường khép kín rẻ nhất (min-cut, chỗ đổi màu
     và lõm), dải chuyển tiếp nằm hẳn một bên. Vai: mép tay áo / áo vest, trộn trong tay áo 0,30 x chiều dài tay.
     Cổ tay: mép cổ tay áo. **Cổ**: không dùng màu (râu đen trên áo đen) mà lấy vòng hẹp nhất giữa "trên cổ áo" và
     "dưới cằm"; phần râu là ống riêng dính vào cổ áo được nhận về đầu (`adopt_r`, chỉ nửa trước của đầu: cổ áo ôm
     gáy sẽ bị nhận nhầm), đầu + râu cứng 100%.
   - Kiểm: bản đồ weight (`color="VERTEX"` của `shot_sheet`) và `stretch()` (cạnh dài > 2,5 lần khi vào tư thế).
     Lỗi đã gặp: vòng lặp ghi đè weight rồi đọc lại chính nó -> đỉnh rỗng rơi về `bip_pelvis` (gai sau tai).
3. Chân: `ta['bake'](cls, only=("stand_", "selectionmenu"), stand_post=tf['stand_post'](rest, keep_stagger=0.25))`.
   Clip đứng gốc so le hai bàn chân 25 đơn vị theo hướng nhìn + bàn chân nghiêng: trên chân ngắn thành "chân cao chân
   thấp". Hook chỉ chạy trên clip đứng tại chỗ, không nhớ gì giữa các khung: bàn chân phẳng, mắt cá về độ cao nghỉ,
   giữ 25% độ so le, thân nâng để chân không khuỵu thêm. Sau bake: hai đế 0,00 / 0,00; gia tốc hông / chân / tay
   bằng bản đêm.
4. `tf['finish'](cls)`: LOD bảo vệ mặt rất nhẹ (bảo vệ mạnh làm đỏ tay áo lem sang áo vest), texture
   `ta['textures'](cls, cloth_value=0.28, tex_name="ToyN<Class>3")`: chỉ đổi đỏ -> xanh trên mặt lưới là vải đỏ SÁNG
   (+ bóng đổ đỏ thẫm bão hoà sát vải); da tối và da thuộc nâu đỏ giữ nguyên.
5. Unity giữ PNG đã import (ghi đè lỗi "Could not write image"): xuất texture sang TÊN MỚI. File vừa ghi có thể bị
   máy quét giữ (Win32 1224 = Python `[Errno 22]`): `write_json` ghi qua file tạm + `os.replace`; `Preview` thử lại.

Demoman sau tinh chỉnh: `preview/new/demoman_refined.png`. Còn lại: vài đốm xanh nhỏ ở mép râu / cổ áo (texel đỏ rác
của Meshy), súng vẫn lấn thân như bản đêm (sticky 12–13 cm đứng), file `ToyNDemoman_*.png` / `ToyNDemoman2_*.png` cũ
không còn dùng (chưa xoá).

### 15b. Demoman, lượt hai của Tho (29 Nov 2026): "răng và hàm đang bị lỗi", "texture màu xanh đang bị lem nhiều chỗ (sau mông, các khớp...)", "hãy làm chớp mắt, mấp máy miệng"

Thứ tự đầy đủ bây giờ: `repair` -> `fix_stretched_uv` -> `clean_mouth(<mảnh răng>)` -> `reweigh` -> `face_shapes` ->
`finish(cls, tex_kw={"tex_name": ...})` -> `BuildNew`.

- **Đốm màu ở cằm, mông, khớp = tam giác vá lỗ có UV vắt qua nhiều mảng texture** (279–295 tam giác; khung UV của một
  tam giác rộng tới 1000 px nên nó vẽ mọi thứ nằm giữa các mảng). `fix_stretched_uv`: cả ba góc về MỘT texel của mặt
  kề lành, chọn texel gần màu giữa nhất. Tôi đã đoán sai hai lần trước khi đo: "áo trong đâm qua cằm" (`clear_chin`,
  làm rách cổ áo, đã bỏ) và "texel rác". Muốn biết đốm thuộc mặt nào thì liệt kê mặt theo vùng + khung UV, đừng đoán.
- **Răng**: hàm răng là một mảnh rời sạch (Demoman: mảnh 19). Lỗi là (a) khoang miệng rác của lưới chính nằm sau nó
  và (b) một vạt lưới THÂN từ gáy cổ áo xuyên qua đầu ra trước răng. `clean_mouth` xoá (a) — phải giới hạn độ sâu
  bằng chính mảnh răng, lần đầu không giới hạn đã xoá luôn mảng cổ áo sau gáy (lỗ thủng; khôi phục `PA` từ
  `ToyN<Class>_night.blend`). `sink_neck` (trong `reweigh`) hạ các đỉnh thân đứng trước mặt ở ngang miệng xuống ngực.
- **Texture hai đội** (`team_textures`, thay `ta['textures']`): quyết định theo MẶT lưới chứ không theo từng texel.
  Mỗi texel có "chủ" là mặt vẽ lên nó, texel ở rãnh giữa các mảng UV lấy chủ gần nhất (12 px) — lọc bilinear / mip
  đọc các texel đó dọc mọi đường nối, trước đây chúng không thuộc ai nên để lại viền đỏ hoặc xanh. Mặt vải = đỏ sáng
  hoặc đỏ thẫm bão hoà ở cả ba góc; phụ kiện rời không còn được miễn (viền đỏ nằm trên mép các túi).
- **Blend shape** (`face_shapes(<mảnh răng>, brow_islands=...)`, lưu `export/ToyN<Class>Rig.shapes.json`, `ta['export']`
  tự nạp khi số đỉnh `RBody` khớp): `Blink` ép vùng mắt VẼ trên mặt về đường giữa mắt (mắt không còn là lưới riêng);
  `MouthClose` đưa mảnh răng lên đường khép và lùi sau môi, môi dưới + cằm + râu đi lên. `ToyProportions` chỉ chạy
  hai shape này ở màn Home / chọn nhân vật. Làm lại `face_shapes` sau MỖI lần `reweigh` (thứ tự đỉnh có thể đổi).
- `BuildMesh` cần toàn tam giác: `ta['export']` tự chia các mặt 4 cạnh còn sót (lỗi `IndexOutOfRange` ở dòng lật tam
  giác).

### 15c. Demoman, lượt ba (29 Nov 2026): "răng vẫn đang bị hở (hoặc lem màu, nói chung là không liền mạch)"

- **Kiểm răng / miệng phải bằng ảnh Unity, không phải Blender.** Shader của game (`FlatKit/Stylized Surface With
  Outline`, `_OutlineWidth` 1.2, không chỉnh được theo đỉnh) vẽ viền bằng một lớp vỏ đen. Mảnh răng của Meshy có hàng
  trên nhô ra trước hàng dưới: mặt dưới của cái bậc quay lưng về camera, vỏ đen của nó phủ kín hàng răng dưới, cạnh
  bên của một chiếc răng thành vạch đen dọc. Ảnh workbench của Blender không hề thấy lỗi này (tôi đã báo "răng sạch").
- Sửa, theo thứ tự, sau `reweigh`: `whiten_teeth(<mảnh răng>)` (mặt bậc và các vệt đen giữa hai hàng lấy texel trắng
  gần nhất; đóng vùng trắng trong không gian texture KHÔNG có tác dụng, màu đen nằm trên mặt khác) rồi
  `flatten_teeth(<mảnh răng>)` (mọi đỉnh vùng răng về một mặt cong y = front(x): hết bậc). Cả hai chạy trên `PA` và
  `RBody`. Sau đó `face_shapes` lại, `make_lod`, `team_textures` (tên mới), `export`, `BuildNew`.
- Ảnh kiểm: `Preview(..., size 2000)` rồi cắt vùng miệng, ba góc (thẳng, từ dưới, chéo trên).
- Lượt bốn ("sửa nốt khe tối nhỏ ở khoé miệng bên phải"): khe đó là phần lợi tối ở hai đầu / mép trên của mảnh răng
  cùng lớp viền đen của nó. `flatten_teeth(..., recess=0.5)` giờ lùi mọi đỉnh ngoài vùng răng ra sau nửa độ sâu mảnh
  răng (nằm dưới môi). Việc lùi làm các mặt ở mép nghiêng đi và shader cel tô thành mảng xám tam giác trên răng, nên
  thêm `teeth_normals(<mảnh răng>)` trên `RBody` (một pháp tuyến chung hướng ra trước, hơi ngửa) TRƯỚC `make_lod` /
  `export`. Thứ tự răng đầy đủ sau `reweigh`: `whiten_teeth` -> `flatten_teeth` -> `whiten_teeth` -> `face_shapes` ->
  `teeth_normals` -> `make_lod` -> `export`. Răng lên màu cùng tông với lòng trắng mắt.

### 15d. Heavy tinh chỉnh (29 Nov 2026) — tham số riêng (lưu trong thuộc tính scene `fix_args` của `ToyNHeavy.blend`)

- `repair()` (không bỏ mảnh nào), `fix_stretched_uv()` (283 tam giác). Còn MỘT vòng hở 82 cạnh trên áo vest ngay dưới
  dây băng đạn (bị băng đạn che): chưa vá.
- `reweigh("Heavy", M0, tube=True, neck_band=(98.5, 112.5), neck_colour=True, mirror_arm="R")`:
  - đầu Heavy lún giữa hai vai (xương đầu chỉ cao hơn khớp cổ 6): `neck_band` mặc định chỉ coi chỏm sọ là "đầu";
  - cổ trần to ngang đầu trong cổ áo: vòng hẹp nhất nằm DƯỚI cổ áo nên hai vạt cổ áo đi theo đầu -> `neck_colour`
    (cắt theo ranh da / áo, tương phản 0,74);
  - dây băng đạn vắt qua vai trái làm đường cắt vai trái lạc sang ngực -> `mirror_shoulder`: chép weight vai phải
    sang trái qua đỉnh đối xứng (2.623 đỉnh, 91 đỉnh không có đỉnh đối xứng lấy theo đỉnh kề).
- Mặt: răng trên / dưới là hai mảnh rời (5, 36), khoang miệng đỏ là thật nên KHÔNG chạy `clean_mouth` /
  `flatten_teeth`. Lông mày là hai mảnh rời (14, 49), mắt là hình vẽ đen trên lưới thưa:
  `face_shapes((5, 36), eye_box=[(3.2, 5.8, 113.4, 117.8), (-5.8, -3.2, 113.4, 117.8)], brow_islands=(14, 49),
  close=0.6, blink_reach=1.08, blink_squash=0.92)`. Vùng ép rộng hơn (1,25–1,6) kéo cả nét vẽ dưới lông mày.
- Chân, LOD, texture (`ToyNHeavy2`) như Demoman. Đế giày 0,00 / 0,13; clip check 0,00. Ảnh: `preview/new/heavy_refined.png`.

### 15e. Heavy, lượt hai của Tho (29 Nov 2026): "Phần tay, vai bên phải vẫn bị móp. phần bạn tô màu trắng trong miệng là lưỡi chứ không phải răng. miệng chỉ cần mấp máy đóng hờ thôi, không cần đóng hết, các nhân vật sau cũng thế. làm băng đạn sạch màu và gọn gàng hơn"

- **Miệng chỉ đóng hờ — áp dụng cho MỌI nhân vật từ Heavy trở đi**: `face_shapes(..., jaw_rise=0.022)`: chỉ hàm dưới (môi
  dưới, cằm, lưỡi) nhích lên ~2% chiều cao, răng và môi trên đứng yên. Không dùng kiểu khép hẳn nữa.
- **Lưỡi**: mảnh 5 của Heavy là LƯỠI (hồng, có vệt bóng trắng lớn vẽ sẵn); shader toon làm nó trắng như răng và tôi đã
  coi nó là hàm dưới. `flat_island_colour(5)` thay các texel sáng bằng màu giữa của mảnh (0,68 / 0,23 / 0,25).
  `insert` của `face_shapes` chỉ còn `(36,)` (răng trên). Trước khi gọi một mảnh trong miệng là "răng", xem màu giữa
  của nó (lưỡi: kênh đỏ cao hơn hẳn hai kênh kia).
- **Móp ở tay / vai** có ba nguyên nhân chồng nhau, sửa cả ba:
  1. `joint_cut` ở KHUỶU đã bị bỏ khỏi mặc định: trên tay áo ngắn nó bám vào gấu tay áo.
  2. Khớp khuỷu của bộ xương (đặt theo tỉ lệ xương gốc) rơi đúng gấu tay áo, dải trộn ±0,11 của `toy_auto` gập cánh
     tay ngay đó. `reweigh(..., elbow_band=(-0.06, 0.34))` (`soften_elbow`) trải dải uốn xuống cẳng tay.
  3. Dải trộn vai 0,30 x chiều dài tay dài bằng cả tay áo: tay áo ở lại với thân như cái vạt, tay thò ra dưới nó.
     `shoulder_blend=0.13`. Thêm prior dọc trục cánh tay cho đường cắt vai (qua 30% chiều dài bắp tay là đắt) vì có
     lần nó chọn gấu tay áo thay cho nách áo.
  Xem bản đồ weight riêng `upperArm` / `lowerArm` (đỏ / lục) khi cánh tay "móp": nhìn là thấy khuỷu nằm ở đâu.
- **Băng đạn** (`tidy_bandolier`, chạy trên `PA` trước `reweigh`): 27 vỏ đạn là mảnh rời được nắn về hình trụ quanh
  trục riêng (dịch tối đa 0,73% chiều cao), mọi mặt vỏ đạn lấy MỘT texel (0,24 / 0,19 / 0,19), đầu đạn một texel đồng
  (0,80 / 0,44 / 0,26); đoạn băng đạn thuộc lưới chính nhận theo mặt phẳng của dây băng (1.321 mặt). Chạy lại phải
  `restore_pa` trước (sau khi tô phẳng thì không còn phân biệt được đầu đạn theo màu).
- Tham số cuối: thuộc tính scene `fix_args` trong `ToyNHeavy.blend`; texture `ToyNHeavy3`.

### 15f. Heavy, lượt ba (29 Nov 2026): "vai vẫn đang bị móp nặng thế này mà không thấy à ... và hàm răng dưới bị bạn tô đỏ cùng với lưỡi rồi"

- **Vai "móp" = thiếu weight XƯƠNG ĐÒN** (`bip_collar_L/R`), không phải dải trộn tay / thân. `toy_auto` chỉ weight thân
  theo cột sống. Clip gốc thì nhún vai: ở tư thế Home của Heavy xương đòn phải mang khớp vai lên 6, ra trước 5,6 đơn vị
  so với ngực (trong khi bắp tay chỉ xoay 17°). Tay áo đi theo khớp, vai áo vest đứng yên -> tay áo tách ra thành một
  cục trên một cái khe. Hai lượt trước tôi chỉnh dải trộn vai / khuỷu là chữa sai bệnh (ảnh Unity trước / sau y hệt).
  `collar_weights()` (mặc định trong `reweigh` từ giờ): phần weight cột sống của mọi đỉnh quanh khớp vai chuyển sang
  xương đòn bên đó (100% trong 0,22 x chiều dài tay, hết ở 0,8); mảnh phụ kiện cứng (băng đạn) nhận MỘT tỉ lệ cho cả
  mảnh. **Cách tìm**: đo trong hệ của ngực xem khớp vai dịch bao nhiêu và bắp tay xoay bao nhiêu ở đúng clip Tho chụp.
- `shoulder_top` (dải trộn dài hơn ở chỏm vai) đã thử, không có tác dụng với lỗi này: để 1.0.
- **Miệng Heavy**: mảnh 5 = HÀM RĂNG DƯỚI (vành ngoài, trắng — đúng) + LƯỠI (khối giữa, Meshy cũng tô trắng).
  `flat_island_colour(5)` tô đỏ cả hai là sai. Đúng: `restore_image("Heavy")` rồi `paint_tongue(5)` (chỉ các mặt nằm
  trong 0,78 bán trục của mảnh nhìn từ trên xuống). Xem ảnh mảnh đó NHÌN TỪ TRÊN trước khi tô.
- Khuỷu: Tho bảo để nguyên như lượt hai (`elbow_band`), không cần sửa lại.
- Demoman được làm trước khi có `collar_weights` và `jaw_rise`: chưa chạy lại.

## 16. BẢNG TRA: lỗi Tho đã bắt → nguyên nhân → cách sửa (đọc TRƯỚC khi làm nhân vật kế tiếp)

Tổng hợp từ Demoman và Heavy (29 Nov 2026, chi tiết ở mục 15–15f). Mọi hàm ở `Tools/CharArt/toy_fix.py` (`tf`),
trừ `ta` = `toy_auto.py`. Tham số riêng từng nhân vật lưu ở thuộc tính scene `fix_args` của `blend/ToyN<Class>.blend`.

### 16.1 Thứ tự chạy chuẩn cho một nhân vật

1. Mở `ToyN<Class>.blend` (lệnh riêng), chép `_night.blend` + `export/*.night` nếu chưa có, lưu `M` ra
   `export/ToyN<Class>Rig.M.json`, `ns['rest'] = ta['build_rest'](ToyArm, M)`.
2. Xem trước: bảng các mảnh rời (số đỉnh, hộp bao, màu giữa, số cạnh hở, xương), ảnh nghỉ trước / sau / cận mặt.
   Xác định: mảnh rách cần bỏ, mảnh răng / lưỡi / lông mày / mắt, phụ kiện kiểu băng đạn.
3. `tf['repair'](drop=...)` → `tf['fix_stretched_uv']()` → (nếu có khoang miệng rác sau mảnh răng) `tf['clean_mouth'](<răng>)`
   → (nếu có băng đạn) `tf['tidy_bandolier'](objs=("PA",))`.
4. `tf['reweigh'](cls, M0, ...)` rồi soi bản đồ weight và ảnh ở 3–4 clip (Home, đứng 2 vũ khí, chạy).
5. Răng một mảnh hai hàng (kiểu Demoman), CHỈ MỘT LẦN, trên cả `PA` và `RBody`: `whiten_teeth` → `flatten_teeth` →
   `whiten_teeth`. Lưỡi tô trắng (kiểu Heavy): `paint_tongue`.
6. Bake lại clip đứng: `ta['bake'](cls, only=("stand_", "selectionmenu"), stand_post=tf['stand_post'](rest, keep_stagger=0.25))`
   (giữ nguyên các tham số bake riêng của nhân vật từ lượt đêm, vd `left_gun_tags`, `hose_attach` của Medic).
7. `tf['face_shapes'](<răng>, ..., jaw_rise=...)` → (răng đã làm phẳng) `tf['teeth_normals']` → `tf['make_lod']()` →
   `tf['team_textures'](cls, "<TÊN MỚI>")` → `ta['export'](cls, body_elements)`.
8. Unity: `ImportAsset` hai PNG mới, `ToyNightRun.BuildNew(cls)`, rồi `ToyCharacterBuilder.Preview(..., size 1800–2000)` cả
   hai đội, cắt cận mặt / vai / lưng. **Chỉ ảnh Unity mới được dùng để nói "đã sửa".**

### 16.2 Lỗi → nguyên nhân → sửa → kiểm

| Tho thấy | Nguyên nhân thật | Sửa | Kiểm |
|---|---|---|---|
| Lưới hở | Mảnh "rách" của Meshy (nhãn cầu), lỗ 4–6 cạnh `holes_fill` bỏ sót | `repair(drop=...)` | `open_after` = 0; vòng lớn còn lại phải xem nó nằm đâu |
| Vai áo, phụ kiện bị kéo theo tay | Dải trộn tay/thân vắt qua ranh màu; mảnh rời trước ngực bị coi là tay | `reweigh` (`joint_cut` vai, `torso_islands`) | bản đồ weight tay (đỏ) dừng ở nách áo |
| **Vai "móp", tay áo tách khỏi thân** | **Thân không có weight xương đòn**; clip nhún vai dời khớp vai 6–9 đơn vị | `collar_weights` (mặc định trong `reweigh`) | đo độ dời khớp vai trong hệ ngực ở clip Tho chụp; ảnh Unity trước / sau |
| Tay áo như cái vạt, tay thò ra dưới | Dải trộn vai dài bằng cả tay áo | `shoulder_blend=0.13` (tay áo ngắn) | ảnh 3 clip, nhìn từ trước và sau |
| Tay gập ở gấu tay áo | Khớp khuỷu (theo tỉ lệ xương) rơi đúng gấu áo; KHÔNG được đặt `joint_cut` ở khuỷu | `elbow_band=(-0.06, 0.34)` nếu Tho muốn | bản đồ `upperArm` / `lowerArm` |
| Một bên vai sai, bên kia đúng | Phụ kiện vắt qua một vai làm đường cắt lạc | `mirror_arm="R"` hoặc `"L"` | `rim_x` hai bên đối xứng |
| Mặt / râu rách khi quay đầu | Cằm thấp hơn mép cổ áo: chia đầu/thân theo độ cao là sai | cắt cổ theo vòng hẹp nhất + `adopt` (râu); cổ trần to: `neck_colour=True`, `neck_band` | bản đồ weight đầu; `stretch()` |
| Đốm màu lạ ở cằm, mông, khớp | Tam giác vá lỗ có UV vắt qua nhiều mảng texture | `fix_stretched_uv` | liệt kê mặt trong vùng + khung UV (đừng đoán) |
| Bản xanh lem lên da, áo vest; viền đỏ ở đường nối | Đổi màu theo từng texel theo hue; texel ở rãnh UV không thuộc ai | `team_textures` (theo mặt lưới, lấp rãnh 12 px) | cận mông, nách, cổ tay, mép túi ở bản xanh |
| Vệt đen / "hở" trên răng | Viền đen (outline) của shader bám vào bậc giữa hai hàng răng | `whiten_teeth` + `flatten_teeth` + `teeth_normals` | ảnh Unity 2000 px, 3 góc — Blender KHÔNG thấy lỗi này |
| Khe tối ở khoé miệng | Phần lợi tối ở hai đầu mảnh răng | `flatten_teeth(recess=0.5)` | như trên |
| Vạt lưới cắt ngang răng | Lưới rác của THÂN chui lên trước mặt | `sink_neck` (trong `reweigh`, cần `teeth_island`) | cận miệng ở tư thế nghỉ |
| "Tô trắng là lưỡi" / "răng dưới bị tô đỏ" | Meshy tô trắng cả lưỡi lẫn răng dưới trong một mảnh | `paint_tongue(<mảnh>)`, không tô cả mảnh | ảnh mảnh đó nhìn từ trên |
| Miệng khép quá | Tho chỉ muốn "mấp máy đóng hờ" | `face_shapes(..., jaw_rise=…)`: Heavy 0,022; Demoman 0,009 (miệng hẹp) | ảnh `shape_preview`, hàm nhích ~1/3 khe miệng |
| Chân cao chân thấp | Clip đứng gốc so le 25 đơn vị + bàn chân nghiêng | `stand_post` trên clip đứng | đế giày 0,0 / 0,0; gia tốc bằng bản đêm |
| Băng đạn lởm chởm, sọc | Hàng chục mảnh rời méo + texture sọc | `tidy_bandolier` | cận trước / sau |

### 16.3 Lỗi do CHÍNH công cụ gây ra — đừng lặp lại

- Chạy `whiten_teeth` / `flatten_teeth` lần hai trên `RBody` sau một lần `reweigh`: răng vỡ vụn (Demoman). Chúng đã nằm
  trong `PA`; sau `reweigh` chỉ cần `face_shapes` + `teeth_normals`.
- `clean_mouth` không giới hạn độ sâu xoá cả gáy cổ áo; `sink_neck` nhiều vòng kéo rách vành cổ áo; `clear_chin` làm
  rách cổ áo. Mọi bước "dọn" quanh cổ phải soi lại cổ áo từ SAU.
- `flat_island_colour` trên cả mảnh miệng tô luôn răng. `tidy_bandolier` chạy lại phải `restore_pa` trước.
- Sau `reweigh` thứ tự đỉnh `RBody` có thể đổi: luôn chạy lại `face_shapes`.
- Unity giữ PNG đã import: mỗi lần xuất texture dùng TÊN MỚI (`ToyN<Class>2`, `3`...). Các bản cũ không còn dùng.
- Ghi file: `ta['write_json']` (file tạm + `os.replace`); `Preview` tự thử lại khi gặp 1224.

### 16.4 Cách làm việc với Tho ở phần này

- Sửa đúng lỗi anh nêu, không "cải thiện" chỗ bên cạnh (anh không cần khuỷu tay uốn mượt).
- Trước khi báo "đã sửa": so ảnh Unity trước / sau ở đúng góc và đúng chỗ anh chụp. Hai lần tôi báo xong khi ảnh
  trước / sau y hệt.
- Khi một chỗ "móp": đo xương nào dời nó (độ dời khớp, góc xoay trong hệ của xương cha) trước khi đụng weight.
- Mỗi nhân vật một lượt, gửi ảnh, chờ anh xem.

### 16.5 Bổ sung (29 Nov 2026): "khi khép miệng demoman bị 2 đốm màu trắng bên ngoài miệng"

- Nguyên nhân: mặt răng đã làm phẳng nằm gần như sát môi dưới; khi `MouthClose` nâng môi (môi cong ra sau ở hai khoé)
  thì hai góc dưới của mặt răng thò xuyên qua môi. Tôi đã thấy hai đốm này trong ảnh Blender và bỏ qua vì "nhỏ" —
  không được bỏ qua thứ gì nhìn thấy trong ảnh blend shape.
- Sửa trong `face_shapes` (chế độ `jaw_rise`): mép vùng nâng làm MỀM (tắt dần ngang 6% chiều cao, dọc 1,5%) và mảnh răng
  lùi `teeth_back` = 1,2% chiều cao khi hàm lên. Chỉ làm mềm mép thì đốm vẫn còn; phải có bước lùi răng.
- **Kiểm blend shape bằng Unity**: `ToyCharacterBuilder.PreviewMouth` / `PreviewBlink` (0–100) đặt trước khi gọi
  `Preview(...)`, nhớ trả về 0. Chụp 0 / 50 / 100% khép miệng và 100% chớp mắt, cắt cận mặt. (Tự tạo instance + camera
  riêng thì ra tư thế bind và không thấy shape — đừng làm lại.)

### 16.6 Heavy (29 Nov 2026): "anim trong màn select character có một số frame tay trái bị xuyên qua súng", "anim bắn súng bị giật mạnh quá, giảm giật một chút"

- **Tay trái xuyên súng ở `selectionMenu_Anim01`**: clip gốc tay trái VẪN cầm súng nhưng có nhả / nắm lại (cách chỗ cầm
  28–30, dao động 3,05 > ngưỡng 1,5) nên `ta['bake']` coi là một tay; tay trái tự do trên cánh tay ngắn đi xuyên khẩu
  súng to 1,9 lần. Đã thử nới ngưỡng lên 4,0 để bake hai tay: súng bị kéo và NHẢY 23 đơn vị trong một khung (gia tốc
  tay 31 so với 4,5) → bỏ, ngưỡng trả về 1,5. Cách dùng: giữ bản bake một tay rồi
  `tf['attach_left_hand'](cls, "selectionMenu_Anim01", "selectionMenu_Idle")`: bàn tay trái (cùng các ngón) bám cứng vào
  súng ở đúng vị trí của clip Idle, bắp tay / cẳng tay giải IK lại; thân và súng không đổi. Heavy: tay dời tối đa 13,9,
  có khung với không tới (hụt tối đa 7,7), gia tốc tay 6,35 (gốc 4,5; súng 3,1).
- **Giảm giật clip bắn**: `tf['damp_additive'](cls, {"attackStand_PRIMARY": 0.5, "AttackStand_SECONDARY": 0.6})` nhân phần
  chênh lệch so với khung đầu của clip Additive với k (từng xương, trong hệ xương cha). Heavy: góc lắc lớn nhất 9,0° →
  4,5° (minigun), 16,7° → 10° (shotgun). Bản gốc của clip nằm trong `<rig>.clips.additive0.npz`, đổi k lúc nào cũng tính
  từ bản gốc. Chỉ cần `BuildNew` lại, không phải xuất lưới.
- Hai việc này chỉ đổi `.clips.bin`. **Không `BuildNew` khi Unity đang Play** (`EditorApplication.isPlaying`): chờ Tho
  thoát Play rồi dựng và chụp `Preview` nhiều thời điểm của clip (0,05 … 0,8) có cầm súng.

### 16.7 Bảy nhân vật còn lại (29 Nov 2026, chạy liên tục, CHỜ Tho duyệt): lỗi mới gặp → nguyên nhân → hàm sửa

Thứ tự mỗi nhân vật: `tf['prep']` → `tf['stage_weights']` → (các bước "sau trọng số" bên dưới) → `tf['stretch_check']` +
`tf['head_profile']` → bake lại clip đứng / menu với `stand_post(keep_stagger=0.25)` → `tf['stage_finish']` → Unity
`BuildNew` + `Preview`. Tham số từng nhân vật nằm trong scene prop `fix_args` của `blend/ToyN<Class>.blend`.

| Lỗi thấy được | Nguyên nhân thật | Sửa |
|---|---|---|
| Nửa mặt dưới (cằm, hàm) méo khi quay đầu (Engineer) | đường cắt cổ nằm ngang mũi: da mặt từ cằm lên z đầu không thuộc `bip_head` | `head_profile()` phải ra 1.0 từ da cằm trở lên; nếu không: `stage_weights(neck_band=(z_lo, z_hi), neck_colour=True)` |
| Gai nhọn từ gáy xuống vai (Scout) | đỉnh vòng cổ ăn 85% `bip_collar` | `collar_weights` nay không cho collar phần nào ở |x| < 0,4 x vai phía trên khớp vai |
| Rách / gai chỗ hai phần mesh DÍNH nhau (đầu to chạm quai túi, tay chạm sườn: Scout, Spy) | hai đỉnh cách nhau 0,2 đơn vị, một cái 100% đầu / tay, cái kia 100% thân | `soften_seams(bone=...)` (mặc định `bip_head`; Spy thêm `bip_upperArm_L/R`) |
| Quai túi sau lưng bị xé theo tay (Scout) | đỉnh quai ở giữa lưng 100% `bip_upperArm` | `clamp_arm()` |
| Vệt đen dọc vạt áo blouse (Medic) | KHÔNG phải quần lòi ra (đã thử `tuck_under`: sai, làm hỏng thêm): trọng số vạt áo nhảy từ đùi trái sang đùi phải, vạt tự gập, viền outline lộ ra | `smooth_skirt(iters=7, rings=1)` (gồm `sync_shell`: lớp trong theo lớp ngoài) |
| Tấm lưng Pyro thủng lỗ đen | 1/4 số mặt của tấm cắt lưng bị lật hướng (Unity bỏ mặt sau) | trên PA: `subdivide_long(max_len=0.045)`, `fix_back_plate()`; sau trọng số `relax_plate(iters=25)`, `stage_weights(back_plate=0.07)`. `dome_plate` đã thử: làm nhăn, KHÔNG dùng |
| Răng có vạch đen trong Unity dù Blender trắng (Scout) | (1) mặt tối giữa các răng → `whiten_dark_faces`; (2) MẶT SAU của khối răng nằm trùng tấm răng, viền outline vẽ chúng thành vạch đen | trên PA: `whiten_teeth`, `flatten_teeth` (+ `depth=1.0`), `whiten_dark_faces`, `drop_insert_back`; `teeth_normals` trước khi xuất (`stage_finish(pre=...)`) |
| Chớp mắt bóp méo cả mặt (Medic) | mắt Medic vẽ trên TRÒNG KÍNH (quạt tam giác, vành là gọng): không bóp được | `face_shapes(blink=False)`; miệng vẽ liền mặt: `insert=None, mouth_box=(...)` |
| Chớp mắt kéo mép mặt nạ (Spy) | hộp mắt lấy theo island nhãn cầu rộng hơn lòng trắng | `eye_box` nhập tay sát lòng trắng, `blink_reach=1.1` |
| Cổ áo còn đỏ ở đội xanh (Engineer, Sniper) | cổ áo bám xương đầu nên bị coi là vùng đầu (giữ nguyên màu) | `team_textures(keep_above=z_da_cằm)`; Pyro gấu quần đỏ sẫm: `cloth_value=0.12` |

Còn lại, chưa sửa: Pyro tấm lưng phẳng sáng hơn áo (bình khí che gần hết); Medic gót giày thò qua vạt áo sau khi chạy;
Soldier mép cổ áo cao chạm cằm ở clip menu; Sniper một gai nhỏ ở ống quần phải (có sẵn trong mesh Meshy); các nhân vật
dùng `collar_weights` bản cũ (Demoman, Heavy, Medic, Pyro, Engineer, Soldier) chưa chạy lại với luật vòng cổ mới.

### 16.8 Pyro làm lại (29 Nov 2026, sau khi Tho chê "rất sơ sài... tại sao nó vẫn được báo là đã xong")

Bản 16.7 của Pyro bị báo "xong" khi mới xem ảnh 700 px từ xa / sau lưng. Ở góc màn chọn nhân vật (đội xanh, chéo trước)
ngực, vai, dây đeo rách nát. **Luật: mỗi lần chỉ một nhân vật; trước khi nói "xong" phải chụp Unity `Preview` 2000 px ở
yaw 160 / 200 (góc màn chọn), 270, 0 / 20 (sau lưng), cả hai đội, có và không có súng, rồi cắt sát (`preview/new/crop.py`).**

| Lỗi | Nguyên nhân thật | Sửa |
|---|---|---|
| Mặt nạ bị xé, mảnh đen lởm chởm quanh cổ / vai | đường cắt cổ nằm ở z 127, GIỮA mặt nạ: nửa dưới mặt nạ (z 107–127) bám spine / collar | `stage_weights(neck_band=(104,113), neck_colour=True)`; `head_profile()` phải là 1.0 trên toàn mặt nạ |
| Dây đeo, quai vai, lựu đạn rách khỏi áo | phụ kiện NẰM TRÊN thân nhưng lấy trọng số theo bề mặt riêng của nó | `spatial_weights()`: trọng số vùng thân là hàm của VỊ TRÍ (trung bình Gauss bán kính 0,035 x cao, cùng hướng pháp tuyến); island rời (lựu đạn, khoá) lấy MỘT bộ trọng số → cứng |
| Lưng là tấm bảng vuông nhô ra, mép rách | gốc ba lô sau `cut_back` là một ụ phẳng cao ~5 đơn vị. `relax_plate`, `dome_plate`, `flatten_stump` (đẩy / ép mặt cũ) đều làm nhăn | `recap_back()` trên PA: CẮT BỎ ụ, vá nắp mới, chia nhỏ, làm mượt; dưới nắp: lật 69 mặt ngược hướng, `flat_patch` |
| Bình khí lơ lửng sau lưng | (1) lưng mới thấp hơn ụ cũ; (2) giữa lưng ăn 33% `bip_collar` nên lõm theo tay | `RTank` dời 10,5 về trước, trọng số = trung bình phần lưng dưới nó; `collar_weights` nay chỉ tác động từ 0,4 x vai trở ra ở MỌI độ cao |
| Vệt đỏ ở cổ áo / vai đội xanh | cổ áo thuộc xương đầu nên bị giữ màu | `team_textures(keep_bones=(), cloth_value=0.12)` (đầu Pyro không có gì màu đỏ) |

Bẫy khi xem trước trong Blender: mặt có UV dồn về một texel hiện đốm sáng (tangent hỏng, chỉ là ảo giác của Blender);
`RTank` có Armature modifier không trỏ vào rig nên đứng yên khi tạo dáng. Chỉ tin ảnh Unity.
Tham số: `fix_args` trong `blend/ToyNPyro.blend`, texture `ToyNPyro3`.

**Pyro, vòng 2 (Tho: "vai phải nhô trông khá dị", "dây đeo có cả ở sau lưng", "bình khí to hơn chút"):**
- Vai nhô ở màn chọn: clip gốc NHÚN vai phải 12,7 đơn vị (trong hệ ngực); trên toy đầu to, vai đụng đầu.
  `tf['shoulder_rise'](cls, side)` liệt kê độ nhún từng clip; `tf['lower_shoulder'](cls, {"selectionMenu_Idle": 0.3,
  "selectionMenu_Anim01": 0.3}, "R")` chỉ giữ 30% góc xoay của xương collar (bản gốc trong `.clips.bin.shoulder0`).
  **Bản đầu SAI (Tho: "việc bạn sửa vai đã làm cho tay ... bị lỗi"):** giữ bàn tay tại chỗ rồi giải IK lại cánh tay;
  nhưng tay gốc DUỖI THẲNG, vai thấp 10 đơn vị buộc khuỷu gập gắt, bắp tay xoắn. Tôi chỉ đo gia tốc khuỷu và nhìn vai,
  không so dáng tay trước / sau. **Bản đúng:** cả cánh tay + bàn tay + súng TỊNH TIẾN xuống theo vai (không giải lại),
  tay kia đi theo súng và giải IK (tay kia vốn gập); khi tay kia không với tới thì xoay cụm tay + súng vài độ quanh vai
  đã hạ (Pyro: tối đa 13,6 độ) cho tới khi tay kia không thẳng hơn clip gốc. Sau mọi sửa clip: dựng dáng bản cũ và bản
  mới cạnh nhau (`pose_clip(..., suffix=".shoulder0")`) ở 3 khung, 3 góc, rồi mới dựng Unity. Chỉ sửa clip Tho nêu.
- Dây đeo sau lưng: nắp lưng mới dồn UV về một texel nên không vẽ được; `tf['paint_back'](straps, rim_uv, square)` trải
  phẳng nắp vào một ô TRỐNG của texture (tìm bằng lưới chiếm chỗ 256), tô màu áo rồi vẽ dây (mép mềm). Ô trống của Pyro
  chỉ 196 px.
- Bình khí: phóng 1,22 quanh điểm áp lưng. Texture `ToyNPyro4`.

**Pyro, vòng 3 (Tho: "2 quả đạn trên ngực ... bị đè lên nhau", "khi attack chân bị trượt (tâm không ở chân ...)"):**
- Đạn đè nhau: hai island lựu đạn (1, 4) mỗi cái một bộ trọng số (một cái có 22% collar) nên trượt lên nhau khi vai động.
  Mọi island của CÙNG một cụm phụ kiện phải chung MỘT bộ trọng số (ở đây spine_1 .55 / spine_2 .45, không collar):
  khoảng cách hai island trong mọi dáng = lúc nghỉ (10,6 → 10,4).
- Chân trượt khi chém: `AttackStand_Melee` là clip ADDITIVE ở layer `ArmLayer` chồng lên `MELE.Movement`. Trên toy, góc
  xoay hông / gối của clip không còn khử được dịch chuyển pelvis (tỉ lệ chân khác): đo trong Unity hai bàn chân trượt
  31 cm ra trước, lún 12 cm, hông đứng yên. Sửa: `tf['plant_additive'](cls, "AttackStand_Melee")`: ĐO trong Unity
  (state gốc + state additive, từng khung, ghi `export/<rig>.melee_slide.json`) rồi dịch cả bộ xương của clip ngược lại
  đúng bằng trung bình hai bàn chân: phần dịch rơi vào vị trí local của pelvis, tịnh tiến additive cộng thẳng. Sau sửa:
  chân lệch tối đa ~5 cm (trên nhân vật cao 240 cm ở tỉ lệ preview), hông đi 35 cm. Vòng đo–sửa thứ hai không giảm thêm.
  Quy đổi: Unity (x, y, z) m = clip (−x, z, −y) x 2,2 cm. Bản gốc: `.clips.bin.melee0`. Texture `ToyNPyro5`.
- Cách kiểm trượt chân cho MỌI clip additive: lệnh Unity trong phiên này (Play state gốc + state additive ở từng khung,
  so vị trí `bip_foot_L/R` với lúc chỉ có state gốc). Nên chạy cho clip chém / bắn của các nhân vật khác.

### 16.9 Heavy: "ngón tay cái ... trong anim select character ... đang bị biến dạng" (29 Nov 2026)

- Ngón cái TRÁI (tay đặt trên quai súng). Hai nguyên nhân, cả hai có sẵn từ lúc nghỉ nhưng chỉ lộ khi nắm quai:
  1. trọng số `bip_thumb_0_L` loang dọc mép găng lên tới cổ tay (xa nhất 9,8 đơn vị khỏi trục ngón cái): khi ngón cái
     khép, nó kéo cả mép găng → ngón cái thành một mảng bẹt. `tf['tidy_thumb'](side)`: phần của xương ngón cái tắt dần
     theo khoảng cách tới trục ngón (đủ trong 3, hết ở 5,5 đơn vị), phần lấy đi trả về `bip_hand`. Chạy cho cả hai tay.
  2. Meshy tô đầu ngón cái trái bằng màu CAM của huy hiệu găng. `tf['orange_to_skin'](("bip_hand_L",))`: xét theo CỤM
     mặt cam liền nhau; cụm giáp da nhiều hơn giáp đen là vết bẩn trên da (72 mặt) → lấy texel da gần nhất; huy hiệu
     trên găng (giáp đen) được để yên.
- Đã thử và SAI trước khi ra cách trên: chọn mặt theo độ bão hoà (bắt nhầm mặt đen), theo "toàn bộ đỉnh thuộc ngón cái"
  (bỏ sót mặt cam, rồi tô nhầm da lên găng). Ảnh material của Heavy là `Image_0.001`, không phải `Image_0`.
- Khi chụp bàn tay: ngắm vào trung bình các xương ngón, khung 12–20 đơn vị, 6 góc; trong Unity chụp 2400 px rồi cắt.
- Chỉ đổi trọng số + UV; không chạy lại reweigh. Xuất bằng `stage_finish("Heavy", "ToyNHeavy6", shapes_kw=<face_shapes
  trong fix_args>)` (phải truyền shapes_kw: để None thì `.shapes.json` bị xoá).

### 16.10 Medic làm lại theo cách từng nhân vật (29 Nov 2026, chờ Tho duyệt)

Thứ tự đã chạy: `stage_weights(do_repair=False, tube=True, drop_islands=<26 island ba lô Meshy>)` → `smooth_skirt(iters=7,
rings=1)` → `spatial_weights()` → `soften_seams()` (đầu) → `tidy_thumb` L/R → `soften_seams` cho upperArm / lowerArm L/R →
gắn lại `RTank` → `stage_finish("Medic", "ToyNMedic3", shapes_kw=<fix_args>, tex_kw={"keep_above": 90.6})`.

- **BẪY: `drop_islands`.** `stage_weights` lấy danh sách island phải bỏ từ `ns['dropped']`, chỉ có sau `prep()`. Mở lại
  blend rồi gọi thẳng `stage_weights` thì ba lô Meshy (26 island đã bỏ) được gắn TRỞ LẠI vào RBody, và `prep()` chạy sau đó
  cũng không tìm ra nữa. Danh sách nay nằm trong `fix_args["dropped"]`; nhân vật nào có phần bị bỏ phải truyền lại.
- Cúc áo (island 22, 27, 30 ở x = 2..5) ăn 79–95% `bip_collar_L` theo luật collar cũ → trượt trên ngực. Luật mới + một
  bộ trọng số cho mỗi island: còn tối đa 6% collar.
- Cạnh bị kéo giãn > 3 lần: trước 19–73 cạnh mỗi dáng (tới 11 đơn vị, ở cổ và khuỷu phải), sau 0–11 cạnh (tối đa 5,5).
- Ba lô y tế (`RTank`): trọng số = phần lưng dưới nó, chỉ lấy xương sống (spine_3 .59 / spine_2 .41; lần đầu lấy cả vùng
  lệch một bên nên dính 24% collar_L và ba lô nghiêng), dời 4,0 về trước cho sát lưng.
- Cà vạt đội xanh: nằm trong vùng đầu nên giữ màu đỏ → `keep_above=90.6` (ngay dưới da cằm).
- Clip cộng thêm (đo trong Unity): bắn `MedicGun` 5,1 cm, vung cưa 6,9 cm trượt chân. `plant_additive` nay TỰ KHỚP hệ toạ độ:
  lệnh Unity ghi thêm vị trí 9 xương ở khung đầu của `stand_MELEE` (`"cal"`), Blender khớp affine với cùng khung trong
  `.clips.bin` (sai số 2e-7 m). Hệ số 2,2 cm và phép xoay của Pyro KHÔNG dùng được cho Medic (clip space khác). Sau sửa
  4,9 cm khi lấy mẫu 61 điểm: phần còn lại là sai lệch GIỮA các khung (ở đúng khung thì bằng 0), không khử thêm được.
- Không sửa: không có chớp mắt (mắt vẽ trên tròng kính); gót giày thò qua vạt áo sau khi chạy; trên lưng còn nét viền của
  ba lô Meshy trong texture (ba lô y tế che); một chấm đỏ ở nút cà vạt đội xanh.

**Medic v2 (30 Nov 2026, Tho: "Tôi mới cập nhật lại Medic sửa tỉ lệ cơ thể, hãy làm lại").** Concept `images/42.webp`
-> `meshy_api/new_medic2.png` (the pack behind the shoulders painted out: polygons + a red mask on the right, a grey-blue
mask on the left limited to z above the shoulder strap, padded to 2000 square). Meshy Smart Topology + Meshy 7, 30,000,
15 credits (1,261 -> 1,246); GLB `Models Meshy/Meshy_AI_Grinning_Lab_Genius_20261130_texture.glb` (10 islands, no pack:
nothing to drop; island 1 glasses, 3 / 7 the eyes behind the lenses, 2 upper teeth, 4 lower teeth). v1 backups:
`blend/ToyNMedic_v1.blend`, `export/ToyNMedicRig.*.v1`, `.clips.bin.v1grip0 / .v1melee0`, prefab `TPS_Medic_Toy_v1.prefab`.
- Measure: f 1.43, spine 1.87, height 131.1 (v1 1.45 / 1.81 / 126.5): rebaked, 85 takes, gun_scale 2.0.
- Order: setup -> rig(tube=True) -> `add_original_part('backpack_bodygroup', sx=1.59, sz=1.59, z0=61.1, center_x=False)`
  (one scale on all axes, v1's 1.534 x the height ratio of pelvis top -> under the head) -> bake(left_gun_tags
  SECONDARY, hose_attach (3,12,66), stand_post keep_stagger 0.25) -> M.json -> prep -> stage_weights(tube=True) ->
  smooth_skirt(7, 1) -> spatial_weights -> soften_seams(rings 2, iters 6) -> tidy_thumb L/R -> soften_seams arms ->
  thumb weights -> bip_hand L/R (stretched edges 56 -> 22 on stand_MELEE) -> soften_seams bip_index_1/2 L/R -> RTank
  spine_3 .59 / spine_2 .41 -> `stage_finish("Medic", "ToyNMedic5", shapes_kw={"insert": 2, "blink": False, "jaw_rise":
  0.012}, tex_kw={"keep_above": 88.0})` (tie at z 88.8 stays red on blue) -> `python toy_grip.py` -> `BuildNew("Medic")`.
- Unity: clip check 0.00, 49 clips; popup idle / Anim01 with the medigun, both teams, front and back; syringe gun,
  medigun, bone saw in match; MouthClose 0 / 100 clean. `UpdateToyCharacterSet` rerun (item fit for the new body).
- Left: 22 stretched edges (5.7 units) at the left index finger against the hand on stand_MELEE / menu (fingers fused
  in the glove mesh); neck front 3-3.8 units; `plant_additive` for the bone-saw swing NOT redone (needs the Unity
  calibration of 16.10); no blink (eyes behind the lenses); not seen in Play mode.

### 16.11 Medic: hands on the medigun in the menu clips (29 Nov 2026)

Tho, select-character popup: "Anim medic ... chưa cầm súng đúng chỗ tay cầm". The popup (and Home) shows the weapon of
`CharacterConfig.defaultWeapon`: for the Medic that is 2 = Secondary = **MedicGun**, not the SyringeGun. Check the menu
clips of a character with THAT weapon (Spy: also 2).

| Seen | Cause | Fix |
|---|---|---|
| Left fist on the gun's body, the fore grip hanging free under it; right hand open in the air above / behind the top handle | `bake_clip` takes `weapon_bone` (right hand) as the grip and scales the gun 2 x about it. The medigun's mesh rides `weapon_bone_L` (left hand): scaled from a pivot in the other hand, both grips end up 12-16 cm from the hands | `toy_grip.py` (numpy only, `python toy_grip.py`): on `SelectionMenu_Idle` / `SelectionMenu_Anim01` the gun moves 16 cm up in its own frame (fore grip into the left fist; the left arm is nearly straight, the hand could not go down), the right hand goes to the handle by IK |
| After moving the gun, the top handle hung UNDER the gun | The handle (item bone `vm_weapon_bone_L`, 703 verts) hangs off `joint_lever`, a bone of the character under `weapon_bone_L`. Left in place it dropped 2 x the gun's move (children of the scaled bone) | Every bone under `weapon_bone_L` moves with the gun (`RIGID`; the hose joints with a falloff to the pack) |
| Right hand on the handle at the end of Anim01 but 12 cm off earlier | The clip's hand follows the LEVER (it turns 12 degrees), not the gun's body: 4 cm of play against the lever, 12 cm against the body | The hand is placed in the lever's frame (`anchor()`): Idle = rigid on it (pose of Anim01's last frame), Anim01 = its own motion + a constant nudge |

Measure, do not judge by eye: dump the gun's vertices and the finger vertices in the gun bone's frame from Unity (find
the grip bar and the handle bar), then per frame `knuckles - bar` (now 0.6-5 cm on every frame of both clips).
1 clip unit = 1.596 cm on the Medic, the clip's gun frame has x mirrored against Unity's. The untouched clips are in
`ToyNMedicRig.clips.bin.grip0`; a rebake of the menu clips needs `python toy_grip.py` again before `BuildNew`.
In-match clips (same day, Tho: "Sửa clip trong trận"): `toy_grip.MATCH` = stand / jumpstart / jumpfloat / 8 runs of
`_SECONDARY`, all "attach" (the right hand is rigid on the lever there). The gun sits differently in the left hand on
these clips, so the gun's move is found per clip from the left knuckles (`LEFT_KNUCKLES`): menu (-1, 16, -3.5) cm,
match (0.3, 7, 4.6). The hand's jerk equals the gun's own; the right elbow's peak rises on runS / SW / NW (9.5 -> 14,
12 -> 23, 12 -> 17) at the frames where the gun itself jumps, and falls on SE / W. The additive arm clips
(AttackStand_SECONDARY, _Prefire, _Postfire, jumpland) are deltas and were not touched; not seen in a match.

Attack in a match + the pack (same day, Tho: "tay cầm trong trận khi attack chưa đúng ... bình sau lưng đang bị dẹt
theo chiều dọc"). `python toy_grip.py` now runs all three steps (`run`, `additive_follow`, `right_gun`).

| Seen | Cause | Fix |
|---|---|---|
| Firing the medigun (`ArmLayer.Secondary.AttackStandPre` = `AttackStand_SECONDARY_Prefire`): the top handle swings up, the right hand stays beside it (up to 32 cm off) | An additive clip keeps the OLD arm's local turns; on the short, differently folded toy arm they do not carry the hand as far as the lever goes | `toy_grip.additive_follow`: the animator is worked out as Unity does it (per bone in the parent's space: turn = base * ref^-1 * clip, move = base + clip - ref, ref = the clip's frame 0) on frame 0 of `stand_SECONDARY`, the hand is put on the lever by IK, and the three arm bones' turns in the clip become ref * base^-1 * wanted. Frame 0 is left alone |
| Syringe gun (the Medic's attack weapon, `PRYMARY`): the right hand lay along the lower receiver with the pistol grip sticking out below / behind it; the left palm hovered 4 cm under the fore-end | "handle at the knuckles" put the big rigid hand above the grip | `toy_grip.right_gun`: the gun moves (3, 8.5, 3) cm in its own frame on stand / jump / 8 runs of `_PRIMARY` (grip up into the hand), the left hand follows by IK and comes 4 cm up |
| The pack on the back squashed flat | `add_original_part` scales x / y by 1.3 f and z by 0.63 spine: 1.884 against 1.142 on the Medic | One scale on all axes (1.534: z 59-97, pelvis top to under the head; 33.5 wide instead of 41), front 2-3 cm in the back. An original part must keep its proportions: pick the scale from the height that fits, not per axis |

Preview of an attack: `Preview(prefab, "", 0, blue, item, png, yaw, size, pitch, null, "Meidc.SECONDARY.Movement",
"ArmLayer.Secondary.AttackStandPre", t)` (base state / arm state by full path). Seen in editor renders only.

Hose in the menu clips (same day, Tho: "dây súng medigun ở anim select character ... không nối vào bình"): the menu
clips are not baked as the medigun's (`left_gun_tags=('SECONDARY',)` goes by the FBX a take comes from), so
`make_hose` never ran on them and the raw chain ended 41-49 cm from the pack. `toy_grip.hose_to_pack` builds the same
Bezier on the baked clips (hose start on the gun taken from `stand_SECONDARY`, end at `hose_attach` (3, 12, 66) on
bip_spine_2, which is still inside the re-proportioned pack). It runs right after `run()` in `python toy_grip.py`.
For a new left-hand gun: check the menu clips for everything the bake does by weapon tag.

### 16.12 Scout redone one at a time (29 Nov 2026, waiting for Tho)

Order run: weights in Blender (no reweigh, RBody only) -> `orange_to_skin` for the red blush -> `python toy_grip.py scout`
(clips) -> `stage_finish("Scout", "ToyNScout5", shapes_kw=<fix_args>, tex_kw={"keep_above": 97}, pre=teeth_normals(6))`
-> Unity `BuildNew`. Parameters: `fix_args` in `blend/ToyNScout.blend`; clip data in `export/ToyNScoutRig.head_clear.json`.

| Seen (Unity, select-screen angle, 2000 px) | Real cause | Fix |
|---|---|---|
| A black ragged speck on the hair at the back of the head | NOT the mesh: the scattergun's muzzle. The menu clips rest the gun on the shoulder / swing it past the ear, and the toy's head is twice as wide: the gun went THROUGH the head | `toy_grip.clear_head`: per frame the smallest turn that takes every sample point of the gun out of the head (ellipsoid measured in Unity): the hand about the WRIST (idle: one constant 22 degrees, the gun now lies behind the neck); when the gun sweeps through the head (Anim01, 14 frames) the whole arm out to the side about the SHOULDER, one way for the clip, widened and blurred over time |
| Left thumb torn into shards in the menu idle | the thumb is fused to the index finger in the mesh; the thumb bones pull it off (edges index_0 - thumb_1 stretched 10 units). `tidy_thumb` alone did not help | all thumb-bone weights -> `bip_hand` (no thumb animation for fused thumbs) |
| The bag strap on the back drawn out into a flap; 81 stretched edges on stand_primary | the strap crosses the LEFT shoulder: the left arm's weights ran down the flank to the belt (weight map: one side red to the waist, the other only at the shoulder) | `mirror_shoulder("R")`, then `spatial_weights`, `soften_seams(rings=2, iters=6)`, `clamp_arm` (81 -> 18 edges) |
| Black spikes down the hair on the MATCH mesh when the head turns | the smoothing steps had bled spine_3 20-64 % into head vertices up to z 125 | every vertex above z 104 with any head weight -> `bip_head` 1.0. Check after any `spatial_weights` / `soften_seams`: no vertex well above the neck may carry a body bone |
| Blue blotch on the elbow / wrist skin (blue team), red blush (red team) | Meshy painted a red blush on the skin; `team_textures` takes it for cloth | `orange_to_skin(("bip_lowerArm_R",), is_stain=red, max_faces=400)` and L (new `is_stain`, `max_faces` arguments) |
| Red fleck at the collar on the blue team | collar faces counted as head | `keep_above=97` |
| Melee swing: feet slide 25 cm | the additive clip TURNS the pelvis; the feet go opposite ways (their mean moves 5 cm), so `plant_additive` (a shift) cannot fix it | `toy_grip.freeze_legs_additive("Scout", "layer_melee_swing")`: pelvis + legs take the clip's first frame on every frame (feet 0.0 cm, the turn passes into spine_0) |
| Match mesh: red dot on the dog tag, specks | decimation leaves faces whose UV corners lie in different islands | `fix_stretched_uv(obj="RBodyLod")` after `make_lod` (now inside `stage_finish`) |

Traps met:
- `unfold` (ironing folded faces by smoothing; in toy_fix with `fold_report`): made the left palm WORSE (the fist has
  inner pockets). Not used. `fold_report` is still useful to locate crumples.
- A bat drawn whole OVER the back of the head in a view from behind is BEHIND the head, not through it. I took it for
  a penetration and tried squarer head shapes / the convex hull (arm thrown out 54 degrees). Measure in Unity first
  (item vertices in the head bone's frame against the head shape) and remember occlusion.
- Clip units differ per character: Scout 1 unit = 1.149 cm, bone frames x-mirrored against Unity, world mirrored too.
- The Scout's default weapon is 1 (Scattergun); the menu clip is `selectionMenu_Idle` / `_Anim01` / `_all`.

Left as it is (seen, not fixed): on Anim01 the gun still grazes the left ear for 2-3 frames of the swing down (depth
0.08 of the head's radius); the match mesh has a small skin-coloured streak on the back of the shirt, a black
triangle on the right sleeve and two black slivers on the right forearm (decimation folds); small dark pits on the
palm side of the left wrap; the cap is flat black. Not looked at in a real match or the real popup.

### 16.13 Engineer redone one at a time (29 Nov 2026, waiting for Tho)

Order run: `stage_weights("Engineer", do_repair=False, tube=True, neck_band=(84, 91.5), neck_colour=True)` (new collar
rule) -> `spatial_weights()` -> `soften_seams(rings=2, iters=6)` -> thumb weights to `bip_hand` -> `soften_seams` for
upperArm / lowerArm R, L -> `orange_to_skin` twice (below) -> `stage_finish("Engineer", "ToyNEngineer4",
shapes_kw=None, tex_kw={"keep_above": 96})` -> `flip_folded` -> `ta.export` -> clips with `toy_grip` -> `BuildNew`.
No face shapes on the Engineer (goggles, closed mouth). Parameters: `fix_args` in `blend/ToyNEngineer.blend`.

| Seen | Real cause | Fix |
|---|---|---|
| Menu clips: the shotgun on the shoulder goes up THROUGH the hard hat (deep: 0.6 of the head's radius) | as the Scout: the head is twice as wide | `toy_grip.head_clear_data("Engineer", <dump>, "SelectionMenu_Idle")` then `clear_head(..., gun="Shotgun", power=2)`: the wrist alone cannot (limit 24 degrees), so the arm is lifted out about the shoulder, 32 degrees constant on the idle, 0-34 on Anim01. The gun now stands beside the head |
| Match mesh: black triangular holes in the hard hat (what the top-down camera sees) | single faces folded over by the decimation (one at the very top pointing down); Unity culls them | new `tf.flip_folded(objs=("RBodyLod",), z_min=104, centre=(0, 0, 118))` after `stage_finish` (winding only), then `ta.export` |
| 34 stretched edges on the run clip at the back of the neck, strap buckles sliding | old collar rule (buckle islands 100 % collar) | rerun `stage_weights` + `spatial_weights` (34 -> 9, stand 23 -> 4) |
| Elbow: 12-unit edges after the reweigh | weight step 0.93 -> 0.28 over one edge at the rolled sleeve | `soften_seams(bone=...)` for the four arm bones |
| Right thumb torn (thumb_2 - index_0 edges 8.8) | thumb fused to the index finger | thumb weights -> `bip_hand` |
| Grey smudge on the left finger tips | Meshy's paint | `orange_to_skin(("bip_hand_L",), is_stain=grey, max_faces=300)`; `is_stain` is now tested BEFORE "dark" |
| Right glove: dark grey finger pads read as ragged spikes against the gun | Meshy's paint | `orange_to_skin(<the four finger_0_R bones>, is_stain=grey, is_base=yellow, max_faces=600)` (new `is_base`: what the stain is repainted as). Only the finger bones, or the glove's grey band goes too |

Attack clips measured (base + additive state): shotgun 3.2 cm of foot slide, pistol and wrench 0.0: left alone.

Left as it is: a few grey remnants on the glove's knuckles; two or three pin-point dark dots and one small black
triangle still on the hat of the match mesh; a dark crumb at the base of the left thumb; a sliver of skin showing at
the sharply bent right elbow in the menu pose; the shotgun's texture is nearly black. Not seen in a real match / popup.

**Engineer, round 2 (Tho: "Anim trong popup selector đang hơi dặt dẹo, tay phải cầm cờ lê gập gắt, cờ lê xuyên qua
đầu. trong trận khi build, hộp đồ vác trên vai đang to quá, và sửa lỗi mấy preview đồ build phía trước nhân vật"):**

- **I had tuned the menu clips on the wrong weapon.** The popup shows `ConfigManager.classMenuWeapon[class]`:
  Engineer and Spy = Mele, Medic = Secondary, the rest Primary. `CharacterConfig.defaultWeapon` (Engineer: Shotgun) is
  what HOME equips. The 32-degree shoulder turn made for the shotgun is what looked limp with the wrench. Always read
  `classMenuWeapon` first (memory: menu-weapon-per-class).
- Wrench in the head + arm bent double: the clip folds the hand up beside the ear. `toy_grip.engineer()`:
  `clear_head(..., hand_shift=(0, -14, 0))` lowers the hand 14 cm in the body's frame (arm by IK); the wrench then
  clears the head with no wrist turn. Constant on `SelectionMenu_Idle`, eased in over frames 14-28 of
  `SelectionMenu_Anim01` (`ramp`). Tried and dropped: a 29-degree wrist turn (out of the head, arm still doubled);
  opening the elbow (hand goes UP, deeper into the head); a shoulder "bump" for the 5 frames where the wrench is
  flipped up through the head (carried it into the head on the frames around). Those 5 frames (18-22 of 151) still pass
  through the head, as in the old bake.
- Tool box too big: it is a workshop item on `weapon_bone` / `weapon_bone_1`, scaled with the guns (2.3). New field
  `AlignBones.toyScale` (toy characters only), `ToolBox.prefab` = 0.62. Each of the item's bones shrinks about itself,
  so the handle (weapon_bone_1, 43 units from weapon_bone) floated above the box: `toy_grip.engineer_box()` =
  `shrink_carry("Engineer", <11 BUILDING_DEPLOYED clips>, 0.62)` moves weapon_bone_1 and the left wrist to
  pivot + 0.62 x (their offset from weapon_bone), arm by IK. Original clips: `.clips.bin.carry0`.
- Blueprints not shown: `ToyCharacterBuilder` deactivated EVERY SkinnedMeshRenderer of the old prefab, the four
  blueprints' own meshes under `BluePrints/*` included (the Blueprint object was switched on, its renderer's object was
  off). Both build paths now skip renderers under a `Blueprint`. Checked by switching the Sentry blueprint on in an
  editor render (old prefab: drawn; toy before: nothing; toy after: drawn). Not tried in Play mode.

`python toy_grip.py engineer` runs both clip steps. After any rebake of the Engineer's clips run it before `BuildNew`.


**Engineer v2 (29 Nov 2026 evening, Tho: new concept with a grin and goggles, "làm lại từ bước tạo model").**
Concept `meshy_api/new_engineer2.png`; Meshy Smart Topology + Meshy 7, 30,000, 15 credits (balance 1,306 -> 1,291); GLB
`Models Meshy/Meshy_AI_Sunny_Builder_20261129_texture.glb`. Backups of v1: `blend/ToyNEngineer_v1.blend`,
`export/ToyNEngineerRig.{json,M.json,clips.bin,clips.json,head_clear.json}.v1`, `.clips.bin.v1carry0 / .v1head0`
(toy_grip's old backups, moved away), prefab `TPS_Engineer_Toy_v1.prefab`.
- Measure close to v1 (f 1.62 vs 1.67, spine 2.05 vs 2.11) but not equal: rebaked (198 takes, 220 s, gun_scale 2.2).
- Order: setup -> rig(tube=True) -> bake(stand_post keep_stagger 0.25) -> write M.json -> prep ->
  `stage_weights(tube=True, neck_colour=True, torso_ids=[11, 2, 25, 28, 14, 16, 27, 31, 10])` (rope coil 11 hung on the
  glove's arm; the others were rigid already) -> thumb weights -> `bip_hand` both sides (stretched edges 4-11 -> 0-1)
  -> 13 single flipped faces reversed -> `stage_finish("Engineer", "ToyNEngineer5", tex_kw={"keep_above": 97.5})` ->
  `flip_folded(RBodyLod, z_min 108, centre (0,0,122))`, `flip_folded(RBody, z_min 122)` -> `ta.export` -> Unity
  BuildNew -> head / item dump (`export/engineer2_head_dump.json`, the Unity command is the v1 one) ->
  `toy_grip.head_clear_data("Engineer", <dump>, "SelectionMenu_Idle")` -> `toy_grip.py engineer` -> BuildNew.
- Tried and dropped: `spatial_weights()` (elbow 4-11 -> 13-22 stretched edges, blend reopened);
  `orange_to_skin(("bip_head",), dark/red -> yellow, max 25)` for the specks on the hard hat: it repainted the goggle
  lenses instead (restored from `.blend1`; the export was made before it).
- Unity: clip check 0.00, 77 clips; pistol and wrench never in the body; shotgun 3 cm standing, up to 12.4 on runs.
- Left: 2-3 red / dark specks on the front ridge of the hard hat (Meshy's paint; seen from the top-down camera);
  `SelectionMenu_Anim01` frames 19-21 the wrench still flips through the head (0.86 of its radius, as in v1); in the
  popup idle the wrench handle lies 10.8 cm into the right shoulder; smoothness not measured (the call timed out).

**Engineer v2, round 2 (Tho, screenshot of the popup from behind: "cờ lê đang bị xuyên qua vai. trong trận khi build
đồ thì anim ôm hộp dụng cụ, hộp dụng cụ đang bị to quá xuyên qua đầu nhân vật"):**
- Wrench: the clip lays it from the hand (front of the right shoulder) towards the spine and DOWN, across the back
  of the neck: 10.8-12 cm into the shoulder. Moving the hand did not help (12 cm). `hand_turn` (new `ref`, `ramp`
  arguments) turns hand + wrench about the wrist so it points straight back, a little outwards (Engineer clip world:
  +x left, +y back, +z up; target (-0.2, 0.97, 0.05)): 78 degrees, then 0 cm in the body on the idle and on Anim01 from
  frame 34 (eased in over 22-34). Part of `toy_grip.engineer()`.
- Tool box: **the match loads weapons from `Resources/Weapons/<WeaponId>`, and `Weapons/ToolBox.prefab` still had
  `AlignBones.toyScale` 1** (round 1 of v1 set only `WorkShop/Items/ToolBox.prefab`, which the editor previews use):
  in a match the box was 1.6 x the size the clips were shrunk for. Both prefabs now 0.5, `engineer_box(k=0.5)`. Even
  at 0.5 the clips carry it right behind the neck at head height, 12-19 cm into the twice-as-big head: `engineer_box`
  then moves box + left hand by (18, -2, -14) cm (outwards, up, forward) = onto the left shoulder beside the head, arm
  by IK, every frame (`shift_hand(..., with_bones=("weapon_bone", "weapon_bone_1"), chain=True)`).
  Measured in Unity against the meshes (box vertex behind the nearest body vertex's normal, left hand ignored):
  head 0-1.5 cm on stand / most runs, 4.2 cm on runN / runE; the left forearm that holds it 7-10 cm (the wrist
  against the box). Tried first: back + down (4, -6, -18): head 4-7.5 cm, box into the back.
- Left: Anim01 frames 18-23 the wrench still flips through the head (as before).

**Engineer v2, round 4 (Tho: "cờ lê ở popup select character bị đẩy ra ngoài quá rồi. nó có thể xuyên một chút vào
người cũng được, phải liền mạch với anim trước đó nữa"):** `engineer(wrench_weight=0.45, wrench_ramp=(14, 28))`: 35
degrees of the 78-degree turn (the wrench lies diagonally over the shoulder, as the clip has it), eased in over the
same frames as the hand's lowering, i.e. DURING Anim01's swing up from the hip (it ran after the swing before: a wrist
twist of its own). Anim01's last frame = the idle's frame 0 (checked), so the two join. Preview's torso check: 0 cm on
the idle (3.4 cm for one frame of the swing); idle clear of the head; Anim01 wrench acceleration 3.16 (bake 2.97);
frames 18-22 still through the head as before.

**Engineer v2, round 9 (Tho: "Cho hộp đồ trong trận nhỏ hơn khoảng 10%"):** both ToolBox prefabs `toyScale` 0.9,
`engineer_box(k=0.9, shift=(16, -28, 2))`. The box shrinks about weapon_bone, which lies at its inner end behind the
neck, so its outer end came IN towards the head (head 3.8-6.7 cm at the old shift 12): 4 cm more outwards puts it back
at 0-4.8 cm (left arm reaches, short 0.2 cm). Left forearm against the box 6-8 cm as before.

**Engineer v2, round 8 (Tho: "tay trái đang để thẳng quá, cho nó hơi gập nhẹ cho tự nhiên, miệng cũng chưa có mấp máy
được (nhân vật này không có chớp mắt nên bạn đã quên việc này rồi ư)"):**
- **I had dropped the mouth shape** because the Engineer has no blink (goggles): `stage_finish(..., shapes_kw=None)`
  deletes `.shapes.json`, so NO MouthClose either. Every toy character gets MouthClose ("mấp máy", guide 15c / memory
  mouth-half-close) whether or not it blinks: `shapes_kw={"insert": 20, "blink": False, "jaw_rise": 0.012}` (mouth gap
  4.2 units; island 20 = upper teeth, island 15 = lower teeth, rising with the jaw). Checked in Unity with
  `PreviewMouth` 0 / 50 / 100: the gap narrows, no specks. Texture `ToyNEngineer6`; LOD `flip_folded` redone after.
  (Soldier v2 has the same gap: shapes_kw None. Do its MouthClose when the Soldier is redone.)
- Left arm: `engineer(left_bend=(0, 1.5, 3))`: the free left hand 1.5 cm up and 3 cm forward, elbow behind (pole), on
  the idle and eased in on Anim01 from 30-45 %: elbow 180 -> 150 degrees (4 / 7 cm gave 134: too bent).

**Engineer v2, rounds 6-7 (Tho: "tay bị gập quá rồi, cờ lê cũng kê ra ngoài cánh rồi" -> tried hand forward + wrench
upright: rejected, "Không đúng ý tôi rồi, dùng lại anim cũ đi, cờ lê vẫn để chéo ra phía sau gáy, chỉ cần nhấc lên một
chút cho khỏi đâm xuyên quá sâu vào thân"):** final `engineer()` defaults: hand lowered 14 cm as before,
`wrench_weight` 0.3 (23 of the 78 degrees towards straight back: the clip's diagonal behind the nape stays) +
`wrench_lift` 10 (new: the wrench's far end raised 10 degrees about the wrist in its own vertical plane), both eased
in over Anim01 frames 14-28. Mesh check on the idle: collar 7.0, upper arm 4.6 cm (clip as baked: 10.8-12), clear of
the head. Measured and dropped: lift 16 = collar 9.2 / upper arm 8.0 (turning about the wrist pushes the handle's
butt down into the shoulder); lift 8 with no sideways turn = collar 7.6 and head 5.8; raising the hand 4-6 cm =
collar 8.4. Lesson: when Tho asks for "a little", keep the clip's pose and change one thing by a few degrees.

**Engineer v2, round 5 (Tho: "xuyên hơi nhiều vào vai rồi"):** Preview's torso check said 0 cm at 35 degrees but the
mesh check (wrench vertex behind the nearest body vertex's normal, right hand ignored) gave collar 8.1 / upper arm 6.3
cm: Preview's torso proxy misses the shoulder. 48 degrees: 4.1 / 6.0; **61 degrees (`wrench_weight` 0.78, now the
default): collar 2.3, upper arm 3.0, forearm 3.4 cm** (light contact, as Tho allowed). Judge shoulder contact with the
mesh check, not with Preview's "gun in torso".

**Engineer v2, round 3 (Tho: "Hộp đồ nhỏ quá rồi, cho to gấp đôi, và tay ôm hộp đồ đang bị chếch ra sau quá"):**
- Both ToolBox prefabs `toyScale` 1.0 (2 x 0.5); `engineer_box(k=1.0, shift=(12, -28, 2))`: no shrink, box + left hand
  moved out 12, DOWN 28, forward 2 cm. The left hand is now 8.5 cm behind the shoulder, as in the original clip (round
  2: ~22 cm behind). Head 0-5 cm on all carry clips, left forearm 7-10 cm against the box.
- The box (about 0.9 x 0.7 x 1.0 m at this size) hangs INWARD from the hand (the hand holds its end, the handle is on
  top) and the toy head is wider than the shoulders, so the box can only clear the head below / behind it. Measured:
  hand further forward (10, -30, 18): forearm no longer back but head 4-12 cm; (12, -26, 10): same trend; outwards
  more than ~12 cm: the arm cannot reach (short 4-19 cm). Turning the box lengthwise onto the shoulder was not tried.
  Measuring tool: `/tmp/armang.py`-style script (upper arm / forearm direction in the body frame, hand and box
  relative to the shoulder) + the Unity head / body depth command (in the session transcript).

### 16.14 Sniper redone one at a time (29 Nov 2026, waiting for Tho)

The night-run Sniper's weights were already sound (`stretch_check`: 0 / 2 / 0 / 0 edges, no body bone above the neck,
thumbs not fused), so NO reweigh. Order run: three spot fixes in Blender (below) -> `stage_finish("Sniper",
"ToyNSniper3", shapes_kw=None, tex_kw={"keep_above": 88.6})` -> `python toy_grip.py sniper` -> `BuildNew("Sniper")`.
Popup weapon = Sniperrifle (classMenuWeapon Primary). Notes in `fix_args["round2"]` of `blend/ToyNSniper.blend`.

| Seen (Unity, select-screen angle, 2000 px) | Real cause | Fix |
|---|---|---|
| A black vertical sliver on the left cheek beside the mouth, in every view | ONE face (31144, 1 unit^2, at 5.8 / -14.4 / 97.5) wound the wrong way: culled, the outline pass shows through | list the flipped faces with their area (the `fold_report` test), reverse that face on RBody and PA. The other 230 "flipped" faces are the glasses' rim and the hat's brim: left alone |
| A black spike sticking out of the inside of the left knee | one stray vertex (11193) 3 units off its neighbours | vertex -> mean of its neighbours (RBody and PA). Found by: distance to the neighbours' mean > 1.2 x the mean edge, z 12-45 |
| Right hand on the rifle's grip: a dark purple patch and black triangles between thumb and palm | Meshy painted the inside of the fist dark brown (178 faces) | `orange_to_skin(("bip_hand_R",), is_stain=dark (max < 0.34, r >= g), max_faces=300)` |
| `SelectionMenu_Anim01`: the left hand goes up to the glasses and sinks into the cheek up to the wrist (side view: only the glove's cuff showed) | the head is twice as wide as the old one | new `toy_grip.shift_hand("Sniper", "SelectionMenu_Anim01", "L", (13, 0, 0))`: the hand moved 13 cm outwards in the body's frame, arm by IK, eased in / out over 14-26 % and 56-68 % of the clip. Hand acceleration 3.20 -> 3.14. Original clips: `.clips.bin.hand0` |

Measuring traps met:
- A hand / gun "inside the head" test against a table of head radii by direction, or against the nearest head vertex's
  normal, gives false alarms on this head: the hat's brim, the glasses and the ears are thin sheets (the idle's rifle
  "4-7 cm inside" = beside the brim). A side render at 90 degrees to the hand settled it.
- A Unity command that compares every gun vertex with every head vertex on 120 frames blocks the editor for ten
  minutes ("Hold on..."): subsample, or bin the head once.

Left as it is: the rifle's stock goes 3.3 cm into the chest on `stand_PRIMARY` (4.7 on the shot); small pale scuffs
Meshy painted on the back of the vest and the trouser legs, an orange dot on the glove, a red speck at the right knee;
a tiny dark triangle at the right wrist; the attack clips' foot slide was not measured. Not seen in a real match / popup.

**Sniper, round 2 (Tho, with a screenshot of the popup from behind: "Tay trong popup select character đang bị gập
dị dạng. và kiểm tra effect nòng súng khi bắn smg effect đang bị to sáng cả vùng màn hình"):**

- Right arm on `SelectionMenu_Idle`: the clip folds the elbow to 68 degrees with the hand out beside the shoulder and
  the elbow up and back; from behind (the popup can be turned) the short toy arm reads as a broken stump. I had only
  judged the front. `toy_grip.sniper()` now also runs `shift_hand("Sniper", "SelectionMenu_Idle", "R", (-9, -11.4, 7.4),
  window=None, with_bones=("weapon_bone", "weapon_bone_1"), pole=(0.5, -1, -0.6))`: the hand (with the rifle) goes to
  where `SelectionMenu_Anim01` holds it relative to the shoulder (in front of the hip), the elbow opens to 85 degrees
  and, new `pole` argument, hangs DOWN beside the body instead of out to the side. Check a held-weapon pose from yaw
  0 / 330 as well as 160 / 200.
- SMG "lights up a whole area": NOT a toy problem and not the particles' size (0.3-0.45 m, measured). The MFPS prefab
  `MuzzleFlashEffect` has the ParticleSystem **Lights module** on: every shot = 20 point lights (range 2, intensity 8)
  on the ground. Reproduced in a solo match (Play mode, `Time.timeScale` 0.02, `currWeapon.FireOnce()`, then
  `ScreenCapture`): an orange glow about 10 m wide. Lights module switched off on `Resources/Weapons/Smg.prefab` (the only
  weapon with it; Degreaser / Flamethrower / Phlogistinator carry an ordinary Point light, not touched).
  To catch a 0.1 s effect in a screenshot: slow time to 0.02 BEFORE firing and capture in the next command.
- Starting a solo match from a command (Play mode, scene Home): `LobbyManager.instance.sigleMap / sigleGameMode`, then
  `GUIManager.instan.CreatePopup<PopupSelectClass>(true)`, `.OnSelectClass(TF2Class.sniper)`, `.OnDoneClick()`; the local
  player: `TF2Player.isMainPlayer`, `PlayerFPSController.SwitchWeapon(WeaponType.Secondary)`, `currWeapon.FireOnce()`.

**Sniper, round 3 (Tho: "anim cầm súng ở popup select character đang trông hơi gù"):** on both menu clips the upper
spine leans forward over the lower back and the head hangs 8.9 cm in front of `bip_spine_1` (measured in the clip);
with the toy's big head and hat that reads as a hunch. New `toy_grip.straighten_back("Sniper", (Idle, Anim01),
(("bip_spine_1", 4), ("bip_spine_2", 7), ("bip_spine_3", 7)))`: each bone and everything below it (chest, neck, head,
arms, rifle) is turned backwards about the bone, round the shoulder line; then the head alone is turned forward by the
total (18 degrees) so the face looks where it did. Head now 0.2 cm ahead of spine_1. It runs LAST in `toy_grip.sniper()`
and reads `.clips.bin.back0` (made after the two hand moves: delete it if their numbers change).
Bug met on the way: the helper listing "the bones below X" also returned X, so X was turned twice; the head got twice
its counter-turn and looked at the floor. After any spine change look at the face's pitch from the side, not only at
the back's line.

### 16.15 Soldier redone one at a time (29 Nov 2026, waiting for Tho)

Popup weapon = RocketLauncher (Primary), `weaponScale` 2. The menu clips are named `selectionMenu_Idle` and
`selectionMenu_Anim0l` (letter l, not 01). Order run: Blender spot fixes -> `stage_finish("Soldier", "ToyNSoldier4",
shapes_kw=None, tex_kw={"keep_above": 98.5})` -> `python toy_grip.py soldier` (= `soldier()` + `soldier_launcher()`)
-> `BuildNew("Soldier")`. Notes in `fix_args["round2"]` of `blend/ToyNSoldier.blend`; clip unit 1.519 cm
(`export/ToyNSoldierRig.head_clear.json` holds only the unit).

| Seen | Real cause | Fix |
|---|---|---|
| In EVERY in-match PRIMARY clip (stand, 8 runs, jumps) the launcher on the shoulder lies 11-18 cm inside the helmet (measured; in the pictures the helmet simply overlaps the tube) | head twice as wide, launcher twice as thick | `toy_grip.soldier_launcher(right=24, back=12)`: both hands + the launcher moved 24 cm out over the shoulder and 12 cm towards the body (the left arm is nearly straight in the clip: without "back" it cannot reach), arms by IK, same on every frame. Now 0 cm on stand / S / jumps, up to 1.6 cm on a few run frames. Originals `.clips.bin.gun0` |
| Popup idle: the launcher's bell 22 cm BELOW the floor (Preview log: `min y -0.22`) | the launcher stands on the floor beside him; at scale 2 it is too long for the hand's height | `shift_hand(..., "R", (4, 22, 6), with_bones=<gun>, pole=(0.6, -1, 0))`: the hand holds it 22 cm higher; `min y 0.01` |
| Popup idle: the left arm sticks out stiffly 28 degrees | the clip (wide TF2 body) | `shift_hand(..., "L", (-15, -3, 2), chain=True)`; on `Anim0l` the same at its start and end only (windows), `chain=True` = on top of the clip as it is now |
| `Anim0l`: launcher 4-8 cm in the helmet for the first 25 frames | as above | `shift_hand(..., "R", (12, 0, 0), window=(-2, -1, 0.13, 0.22), chain=True)` |
| Blue team: a red patch inside the back of the collar | 29 faces of the collar's inside weighted to the head = kept | `keep_above=98.5` |
| Black triangles: back of the collar, right hand, sleeve | single faces wound the wrong way | 12 faces (area >= 0.3, not doubled) + 4 on the right hand reversed |
| 16 stretched edges on stand_MELEE at the left thumb | thumb fused to the index finger | left thumb weights -> `bip_hand_L` (16 -> 6) |
| Small black flecks on the coat | Meshy's paint | `orange_to_skin(("bip_spine_0",), is_stain=dark, is_base=red, max_faces=30)`: 36 clusters. Side effect: a repainted cluster is ONE flat colour; one on the back now reads as a slightly darker triangle |

Tried and dropped: `mirror_shoulder("R")` + `spatial_weights` + `soften_seams` + `clamp_arm` (the Scout's sequence) for
the 31 stretched edges at the left armpit / flank on stand_PRIMARY: 31 -> 136 -> 24 -> 35, no gain; the blend was
reopened and the weights left as baked (25 after the thumb fix). They are where the strap crosses the flank.

Left as it is: the strap's top on the right shoulder is only painted (dark dashes) and ends in mid-air on the back;
a black Y-shaped crease on the back of the right hand (not a flipped face, not paint: a deep fold between the
fingers); the darker flat triangle on the back; a red speck on the back of the helmet; `Anim0l` still passes the
launcher through the helmet's edge at two moments (frame 24: 6 cm, frame 116: 13 cm); stand_MELEE / stand_PRIMARY lean
forward as the clips do (not asked); shotgun 5 cm in the belly on stand_SECONDARY; attack clips' foot slide not
measured. Not seen in a real match / popup.

**Soldier v2 (29 Nov 2026 evening, Tho: new concept, only the face changed; "làm lại từ bước tạo model ... các
animation cũ có thể sử dụng được nếu gắn xương đúng").** Concept `meshy_api/new_soldier2.png` (padded square, from
Tho's webp). Meshy: Smart Topology + Meshy 7, 30,000, 2K, Tư thế toggle off, 15 credits (balance 1,321 -> 1,306); GLB
`Models Meshy/Meshy_AI_Red_Helmet_Soldier_20261129_texture.glb`. Backups of v1: `blend/ToyNSoldier_v1.blend`,
`export/ToyNSoldierRig.{json,M.json,clips.bin,clips.json}.v1`, `.clips.bin.v1gun0 / .v1hand0` (toy_grip's old
backups: MUST be moved away before `toy_grip.py soldier`, else it rebuilds the clips from the old model's bake),
prefab `TPS_Soldier_Toy_v1.prefab`.
- **The old clips could NOT be reused**: the same body, but the bigger head moves the measured neck down: shoulders
  5.8 cm lower (z 87.4 vs 93.2), width factor f 1.36 vs 1.46, spine 1.91 vs 2.16. Old bones would sit 6 cm above the
  real shoulders. Rebaked (110 takes, ~2 min, `bake(stand_post=stand_post(rest, keep_stagger=0.25))`, gun_scale by the
  rule = 1.9), then `toy_grip.py soldier` on the new bake. **Before `prep`, write the new M to `.M.json`** (prep reads
  the file if it exists = the old model's measure).
- Order: `new_file` -> `setup` -> `rig` -> bake -> write M.json -> `prep` -> `stage_weights(mirror_arm="R")` ->
  `spatial_weights()` (the strap tore into rags at the left flank when the arms hold the launcher: stretched edges
  84 -> 43) -> 7 single flipped faces reversed on RBody + PA -> `orange_to_skin(("bip_spine_0",), dark -> red, max 30)`
  -> `stage_finish("Soldier", "ToyNSoldier7", tex_kw={"keep_above": 101.5, "cloth_value": 0.1})` (the collar's
  head-weighted inside now reaches z 101; skin starts at 91) -> `toy_grip.py soldier` -> `BuildNew`.
- Unity: clip check 0.00, 50 clips, launcher never in the body, shotgun 5.4-5.7 cm in the belly standing (8-10 running).
  Popup idle bell at the floor (min y 0.00); `Anim0l` at 0.88 bell 8 cm under the floor. Smoothness median 1.0.
- Left: 3 tiny red / dark specks on the back of the blue coat (Meshy paint inside cloth faces; `cloth_value` 0.1 did
  not take them); the shovel raised by the helmet on stand_MELEE (not measured); not seen in Play mode.

**Soldier v4 (29 Nov 2026 night; Tho sent a grinning concept, then replaced it before it was finished with a frowning
one, `images/40.webp` -> `meshy_api/new_soldier4.png`).** GLB `Meshy_AI_Grumpy_Red_Soldier_20261129_texture.glb`
(15 credits; the grinning v3 GLB `Meshy_AI_Grinning_Toy_Soldier_20261129_texture.glb` and `blend/ToyNSoldier_v3grin.blend`
are kept, unused). v2 backups: `blend/ToyNSoldier_v2.blend`, `export/*.v2`, `.clips.bin.v2gun0 / .v2hand0`.
- Measure: f 1.40, spine 1.82, height 128.9 -> rebaked (gun_scale 1.9).
- Weights: `stage_weights(mirror_arm="R")` -> `spatial_weights()` (left flank strap) -> **`soften_seams(bone="bip_head",
  rings=2, iters=6)`** (the throat under the chin tore when the head turns: red collar texture smeared under the chin;
  117 -> 34 stretched edges) -> thumb weights -> `bip_hand` -> head weight 1.0 only for NON-red vertices above z 95
  with y < 6 (forcing every vertex there tore the back of the collar, which rises to z 98) -> 0-1 stretched edges on
  all clips. Dropped: `neck_colour` + `neck_band=(85.5, 91)` (worse: 15.5 at the collar front).
- **MouthClose for a painted closed mouth** (no teeth island, so `face_shapes` cannot: it needs teeth or white paint):
  written by hand into `.shapes.json` (chin + lower lip up 1.3 units, fading to 0 at the lips' line z 104 and from the
  chin bottom z 88, lower lip 0.5 forward round z 102, |x| < 7 fading out to 12; empty Blink), then exported with
  make_lod / fix_stretched_uv(LOD) / team_textures / ta.export by hand: `stage_finish(shapes_kw=None)` would DELETE the
  shapes file. Checked in Unity with `PreviewMouth` 0 / 50 / 100. Texture `ToyNSoldier8` (`keep_above` 91,
  `cloth_value` 0.1).
- Clips: `toy_grip.soldier()` now raises the popup idle's hand 27 cm (was 22: the launcher's bell went 4 cm under the
  floor) and Anim0l's end `anim_raise` 34 cm from 70 % (was 22 cm from 80 %: 5-25 cm under the floor at 0.80-0.92).
- Unity: clip check 0.00, launcher never in the body, shotgun 3.8-4.9 cm standing, 8-9.7 running; popup bell on the
  floor (Anim0l 0.85: -3 cm). Left: Meshy's crumpled folds at the corners of the mouth render as small dark / white
  flecks in close-up; the face paint is pale grey (stubble) under the toon shader.
- Round 2 (Tho, popup screenshot: "Phần thân bên trái đang bị hóp vào"): flank vertices well below the armpit (z ~67,
  shoulder joint z 85) carried 40-50 % upper-arm weight (after spatial_weights / mirror); `soldier()` pulls the popup's
  left hand in, so the flank went 5.2 cm in (measured: posed position against where spine_2 alone would carry it).
  The arm chain's share of torso vertices is cut by (1 - ss((z - 70) / 10)) x (1 - ss((|x| - 15) / 6)) for z < 82,
  both sides, and given to the nearest spine bone: flank 3.1 cm, stretched edges 0-2. A hard x cut (|x| < 18.3) tore a
  seam of 24 units: keep the fade in x. LOD remade, mesh exported (texture unchanged).
- Round 3 (Tho: "Sửa cả tay nữa, tay trái đang gập vào như hóp"): `soldier(left_in=(-7, -4, 1))` (was (-15, -3, 2),
  made for v1's arm that stuck out 28 degrees): on the v4 body the hand was pulled 15 cm in and the elbow folded to 134
  degrees. Now the hand comes 7 cm in and 4 cm down: elbow 157, upper arm 20 / forearm 31 degrees from vertical (clip
  as baked: 152 / 25 / 43). Same values on Anim0l's start and end windows.
- Round 4 (Tho: "Da mặt nhân vật đang bị trắng quá, sửa da mặt như da bàn tay"): Meshy painted the face greyer than
  the hands (skin median 0.643 / 0.549 / 0.478 against the hands' 0.788 / 0.557 / 0.455). In the SOURCE texture
  (Image_0; the original is kept as packed image `Image_0_orig`), every texel of the head skin (faces with head weight
  > 0.9 below z 112, rasterised from their UVs; texel max > 0.36 and r >= b, so the helmet and straps stay) is
  multiplied per channel by hand / face median (1.225, 1.015, 0.952): the stubble and wrinkle detail stays, only the
  tone moves. Then `team_textures("Soldier", "ToyNSoldier10", keep_above=91, cloth_value=0.1)` + `ta.export`
  (shapes kept). The first pass took only the front half (y < 4) and left the nape grey: do the whole head skin.
- Round 5 (Tho: "Cho râu màu đậm, nhìn rõ hơn"): Image_0 rebuilt from `Image_0_orig` (skin gain as round 4), then the
  stubble = head-skin texels below z 106 (fade 103-106) with low saturation (the lower face is sat ~0.2, the skin above
  ~0.4): factor s = clip((0.36 - sat) / 0.12), darkened by 0.40 s + 0.22 s x dots (dots = how much a texel is darker
  than the lower face's median value, up to 0.08): mean 33 %, max 62 %. Lips and nose (sat > 0.36) untouched.
  Texture `ToyNSoldier11`. Reads as a dark short beard: Tho "Đậm quá rồi, nhẹ thôi" -> 0.18 s + 0.12 s x dots (mean
  15 %, max 30 %), texture `ToyNSoldier12` -> "nhạt hơn nữa, khoảng 6-8 % thôi" -> 0.083 s + 0.055 s x dots (mean 7 %
  over the region, 8.8 % on the stubble itself, max 14 %), texture `ToyNSoldier13` (current).

### 16.16 Spy redone one at a time (29 Nov 2026, waiting for Tho)

Popup weapon = Knife (classMenuWeapon Mele); in match Revolver (SECONDARY, default) and Knife (MELE); `weaponScale` 2.5.
Menu clips `SelectionMenu_Idle` / `SelectionMenu_Anim01`. Order run: Blender spot fixes (below) -> `stage_finish("Spy",
"ToyNSpy10", shapes_kw=<fix_args shapes>, tex_kw=<fix_args tex_kw>)` -> `BuildNew("Spy")`. No clip changes (no item in
the head: knife, revolver measured 0). Notes in `fix_args["round2"]` of `blend/ToyNSpy.blend`.

**Preview trap (affects every character):** `ToyCharacterBuilder.PreviewShowcase` is false by default, and then
`Preview` draws the MATCH mesh (ToyBodyLod, no blend shapes). The popup / Home show the SHOWCASE mesh (ToyBody, 4x the
triangles, Blink / MouthClose). Set `PreviewShowcase = true` (and back to false) for every popup / blink picture; I had
judged the popup on the match mesh, and `PreviewBlink` "did nothing" because the match mesh has no shapes.

| Seen | Real cause | Fix |
|---|---|---|
| A grey-blue blotch on the mask's right cheek (both teams), then a few grey scribbles left beside it | Meshy's paint | `orange_to_skin(("bip_head",), is_stain=<grey: max 0.28-0.65, b >= 0.9 r>, is_base=<mask red>, max_faces=80)` (22 faces), then the scribbles by hand in the box x 6..14, z 108..121, y > -16 (16 faces, b > 0.6 r). **The cigar sits in that box**: a looser test (any non-skin colour) painted the cigar mask red; the blend was reopened |
| Blink: the mask's rim under the eyes pulled up into a ragged edge across the nose | squashing the eye onto its MIDDLE line moves the mask's rim (just under the painted eye) | new `face_shapes(blink_line="bottom")`: the upper lid comes down to the eye's lower edge, nothing below it moves; `blink_squash` 0.85 |
| 54-62 stretched edges at the right hand (all clips) | thumbs fused to the index finger | thumb weights -> `bip_hand` both sides (54 -> 16, melee / menu 0) |
| Black slit on the back / sleeves (match mesh) | single flipped faces | 15 faces (area >= 0.3, not doubled) reversed on RBody + PA |

Tried and dropped (blink): `blink_fixed_colour="mask"` (new: mask-coloured vertices never move) with the middle line ->
the skin between eye and rim stretched into streaks; with `blink_reach` 1.4 / 1.7 or the eye box raised to z 130 -> the
mask's TOP rim dragged down in spikes. The option stays in `face_shapes`, unused.

Left as it is: at 100 % blink two faint darker bars above each closed eye (the skin above the eye stretched over the
lash line; at 50 % it is clean); `MouthClose` is empty ("no white found": closed lips round a cigar, nothing to move);
the revolver's ivory grip shows under the fist (it is the item's design); attack clips' foot slide not measured; the
bent run seen from the match camera shows the face more than the top of the head (clip lean, not asked). Not seen in a
real match / popup.

**Spy, round 2 (Tho: "Animation cầm dao cả màn home và trong gameplay đang bị vẹo quá, tay không nắm đúng con dao"):**
the knife's pose in the hand bone's frame is exactly the old character's (measured: same rotation per clip), but the
toy fist is wider and sits elsewhere round the hand bone, and the knife is scaled 2.5 x about `weapon_bone`, which is
in the lower third of the handle: the handle lay along the outside of the fingers, the blade at an odd angle.
New `toy_grip.knife_grip` (`python toy_grip.py spy`): per frame, in the hand's frame, the knife is turned the least
way that lays its blade axis (weapon_bone +y) along the fist's tunnel (little finger's knuckle -> index finger's: the
blade leaves on the thumb side, a forward grip) and moved so the middle of the handle (y -6.4 .. 12, clip units) is at
the mean of the circles through each finger's three joints. Turns: 39 deg on stand / jumps, 34 on runs, 20 on the
menu clips; weapon acceleration unchanged. Only stand / runs / jumps of MELEE and the two `SelectionMenu_*` clips:
the additive arm / body layers must not be touched (their weapon_bone is a difference: trying it threw the knife
about, acceleration 42 -> 145), nor the unused MELEE_ALLCLASS / Melee_*Swing takes of the bake. Originals
`.clips.bin.knife0`. Unit and knife sample points: `export/ToyNSpyRig.head_clear.json` (from `spy_knife_dump.json`).
Home: `HomeManager` equips `defaultWeapon` (the revolver) but the popup switches to the knife on the same character and
the same `SelectionMenu_*` clips, so both are fixed by this. The handle (24 cm at scale 2.5) is still longer than the
fist (9 cm): its end shows below the little finger, as a butterfly knife's does.

**Spy, round 3 (Tho: "làm ngón tay nắm cho cẩn thận, đang méo mó, móp méo quá"):** the right hand of the mesh is an
OPEN hand with separate gloved fingers; the clips curl the toy finger bones only a little (and the toy finger joints,
placed by ratio, do not lie in the mesh fingers: the palm of the mesh faces hand-local (0.91, -0.34, -0.25), the bones
curl elsewhere), so the knife sat in a half-open hand with lumpy, dented fingers. Done as for the Pyro / Demoman:
- the four right fingers ROLLED into a fist round a cylinder in the mesh (per finger: axis from its own vertices (PCA),
  the index takes the middle finger's, roll from 0.8 past its base, radius 1.3 + finger radius, at most 2.8 rad,
  the cross-sections turn rigidly so nothing shears); thumb (its weights taken from `ToyNSpy_night.blend`, they had
  been merged into the hand) turned 48 deg about `bip_thumb_0` onto the curled index finger, faded by distance and
  weight; 3 x `smooth_vert` 0.3 over fingers + thumb; ALL right finger weights -> `bip_hand_R` (rigid fist, no finger
  animation on that hand). Parameters and the fist's cavity (middle, axis index -> little finger, hand frame) in
  `fix_args["fist_R"]` / `["round3"]`. The hand frame of the Blender rest = the clip's hand frame (checked: same joints).
  Palm direction trap: the fingers' tiny rest bow pointed the OTHER way; the right side is the one the clip's finger
  bones curl to (check a top view: the finger tips must come back under the palm).
- `toy_grip.spy()` now puts the knife's handle middle at that cavity and its blade along the cavity axis
  (`knife_grip(fist_centre=, fist_axis=)`), and also the REVOLVER (stand / runs / jumps SECONDARY: grip axis bottom ->
  frame along the cavity, the upper half of the grip in the fist; `handle_point`; turns 20-31 deg). Revolver points
  measured in `export/spy_revolver_pts.json`.
Seen and not fixed: HOME equips the revolver (`defaultWeapon`) on the same `SelectionMenu_*` clips, which are made for
the knife: the revolver hangs upside down beside the fist there (it did before as well).

**Spy, round 4 (Tho: "Cầm dao ở home và sửa anim cầm dao ở popup select character và home cho tay cầm tự nhiên
hơn, sửa cho nhân vật đỡ bị ngả về phía trước, sửa chân bị xuyên vào nhau"):**
- Home: `HomeManager.CreateCharacter` now gives the Spy `ConfigManager.classMenuWeapon[spy]` (the knife) instead of his
  `defaultWeapon` (revolver). Spy only; the other classes keep their defaultWeapon in Home.
- Menu clips (`SelectionMenu_Idle`, `_Anim01`), all inside `toy_grip.spy()` AFTER `knife_grip` (which rewrites its
  takes from `.knife0`), new helpers working on the clip as it is:
  - `tilt_upper(cls, takes, back_deg=7, left_deg=4, head_keep=0.5)`: spine_0 and everything above leaned back / to
    the left about spine_0 (clip world: +x left, -y up, -z forward); head moved 6 back, 3.5 left. The side view of the
    toy leaned forward although the bones were nearly upright: the big head sits in front of its bone.
  - `legs_apart(cls, takes, extra=9)`: feet 4.5 units out each, legs by IK (knees 11.8 -> 19.5 apart, feet 9.5 ->
    16.7): the fat thighs no longer go through each other.
  - right hand (Idle): `shift_hand(..., (-14, 2, 6), pole=(0.3, -1, -0.5))` = arm closer to the body, elbow bent; then
    `hand_turn(..., target=forward and a little down, max_bend=35)`: the blade turned to point forward, split into a
    twist about the forearm (64 deg, hidden by the cuff) and a wrist bend capped at 35 deg (the full 95 deg turn looked
    like a broken wrist; the blade now 30 deg off the target, pointing forward).
- Only the menu clips; in-match stand / run poses unchanged. `Anim01`'s right hand still starts where the clip had it.

**Spy, round 5 (Tho: "tay cầm dao đang bị gập quá, chân hơi bị vòng kiềng"):** the round-4 legs had their knees 3.3 cm
OUTSIDE the hip -> foot line (the IK pole had 0.3 outwards) = bow legs; the arm was folded to 114 deg (clip: 167).
`legs_apart` now bends the knees towards clip-world forward only (`pole_out` 0): knees on the hip -> foot line
sideways (0.0), 3 units forward; feet 8 units further apart. Hand shift reduced to (-7, 1, 3): elbow 131 deg; wrist
bend capped at 18 deg (twist 78 deg about the forearm, hidden by the cuff). Measure after any leg / arm change: the
knee's offset from the hip -> foot line (side and forward) and the elbow angle, against the original clip.

**Spy, round 6 (Tho: "lỗi tay bị gập ở anim spy_qc_skeleton|SelectionMenu_Idle"):** the cause was in the OLD clip:
the right wrist is cocked 72 deg against the forearm on `SelectionMenu_Idle` (38 on `_Anim01`, 72 on stand_MELEE);
the round-4 `hand_turn` (capped bend towards a target) still left it at 64. Measure a wrist as the angle between the
forearm (lowerArm -> hand) and the hand's own y axis (rest = 7 deg for the right hand, 173 for the left, whose axis is
mirrored). New `toy_grip.wrist_pose(cls, takes, side, max_bend=20, target=...)`: per frame the hand (fingers, item) is
swung about the wrist down to 20 deg past the rest offset, then one twist about the forearm per take (from frame 0)
turns the blade as near the target as a twist can. Now 26.9 deg on both menu clips (rest 6.9 + 20); Idle blade 23 deg
off forward-down, Anim01 72 deg off (a twist cannot reach it there: the knife lies across in front of the thigh).
Weapon acceleration 0.04 / 0.18. In-match stand_MELEE / runs keep the clip's 72 deg wrist (not asked).

**Spy, round 7 (Tho: "anim cầm súng trong trận đang chĩa súng chếch lên, không đúng hướng bắn"):** my round-3 revolver
fit turned the GUN 20-31 deg to lay its grip along the rigid fist's tunnel, and that tipped the barrel up. New
`knife_grip(..., turn_hand=True)` (used for the revolver): the gun keeps the clip's turn exactly (aim unchanged: barrel
elevation 1.9 deg on stand, -0.4 on runN, same as the original clip) and the HAND (with its fingers, not the weapon
bones) is turned about the wrist so the tunnel lies along the grip; then the gun is moved so the grip point is in the
moved fist. Side effect: the wrist is straighter (stand 42 -> 28 deg, runN 53 -> 31). Rule: for anything that aims,
never turn the item to fit the hand; turn the hand. Check the barrel direction in the clip after every grip change.

### 16.17 Dọn chấm màu / UV lạc / mặt lật trên cả 9 nhân vật (1 Dec 2026)

Tho: "nhiều chỗ đang bị hở hoặc bị lem màu hoặc bị có các chấm màu lạc lốm đốm". Công cụ: `Tools/CharArt/toy_clean/`
(`run.sh "Cls:TexCũ:TexMới ..."`, cần biến `TOY_CLEAN_WORK` = thư mục tạm có `d/` và `tex/`). Mỗi nhân vật: sao lưu blend
một lần (`ToyN<Class>_preclean.blend`; lượt này: `_pre1201.blend`) -> `clean_faces.py` -> `flip_faces.py` -> `dump.py` ->
`bluefix.py` -> `export_cls.py` (chỉ `ta.export`, giữ clip và `.shapes.json`) -> `install.py` (PNG mới + .meta chép từ
texture cũ với guid mới, sửa `build.json`) -> Unity `ImportAsset` + `ToyNightRun.BuildNew` -> `Preview` trước / sau, so
bằng `dz.py` (cắt quanh các điểm ảnh đổi).

| Thấy | Nguyên nhân thật | Sửa (công cụ) |
|---|---|---|
| Mảng đen / tam giác tối trên vải (Scout: tay áo phải) | mặt vá lỗ có 3 góc UV dồn vào MỘT texel tối ở mép mảng UV (`fix_stretched_uv` chọn texel góc của mặt bên cạnh, nằm sát rìa) | `clean_faces`: mặt có màu khác hẳn vùng 3D quanh nó (cùng mảnh lưới, bán kính 0,014 x cao) -> UV = TÂM của mặt bên cạnh hợp màu nhất (tâm nằm trong mảng, không dính rìa) |
| Chấm đỏ trên thẻ bài, móc dây đeo, vết hồng trên da ở đội xanh | màu đỏ của Meshy mà `team_textures` không coi là vải | `bluefix`: cụm mặt còn đỏ thắm (b >= 0,85 g: không bắt tóc nâu / cam) ở bản xanh -> màu vòng quanh, giữ độ sáng từng texel |
| Khe đen "hở" | mặt quấn ngược (Unity bỏ mặt sau) | `flip_faces`: chỉ mặt NGƯỢC VỚI MỌI mặt kề, pháp tuyến cũ chạm thân ở xa (> 0,03 cao) và pháp tuyến mới thoáng |
| Lỗ nhỏ 3-6 cạnh trong bảng `open_edges` | KHÔNG phải lỗ: tam giác lẻ (vây) của Meshy, `holes_fill` không tạo mặt nào | bỏ qua |

Bẫy đã gặp trong lượt này (mỗi cái đã làm hỏng một nhân vật trước khi có luật chặn):
- So màu với vùng 3D quanh mặt trên CÙNG mảnh lưới: thẻ bài và áo Scout là một mảnh -> mặt áo cạnh thẻ thành xám. Luật:
  cụm "lạc" phải là đảo màu (< 15 % mặt viền quanh nó cùng màu) và vải đội (đỏ ở bản đỏ VÀ xanh ở bản xanh) không bao giờ
  là chấm (Soldier: mặt áo kẹt ở đầu dây đeo thành đen; Medic: cổ găng thành trắng).
- Mặt lót trong (vạt áo Medic, trong tay áo) được tô tối CỐ Ý: tia theo pháp tuyến chạm thân trong 0,08 x cao -> bỏ qua.
- Mặt dưới của dây đeo nằm sát áo cũng "ngược với mọi mặt kề" (dây một mặt rộng): lật nó làm lộ tam giác đen (Soldier).
- Cà vạt Medic đội xanh giữ đỏ như cũ (`bluefix` KEEP): đổi sang màu vòng quanh thì thành trắng.
- Bash: `"$W\\d\\${c}_x.json"` không thay `${c}` (ra file tên `d${c}_x.json`): dùng `/`. Blender thoát không đóng file:
  ghi json bằng `with open`.
- Chênh sáng "trước / sau" khi nhìn ảnh thu nhỏ đặt cạnh nhau là ảo giác: đo trung bình chênh lệch điểm ảnh (~0).
- **`ta.export` ghi lại `build.json` với `texture` = thuộc tính scene `tex_name` của blend**: xuất lại sau `install.py`
  là Unity dựng với texture CŨ (Medic bị một lần). `set_tex.py` lưu tên mới vào blend trước khi xuất (đã có trong
  `run.sh`); sau mỗi `BuildNew` kiểm vật liệu `ToyBody` của prefab.
- Còn vài mặt vạt áo Medic qua được phép thử tia: `revert_uv.py <blend sao lưu> <clean.json>` trả UV cũ cho mọi mặt bị
  đổi từ tối sang sáng (15 mặt Medic). Heavy / Sniper cũng có 4 mặt như thế ở bàn tay (chấm tối -> da): để nguyên.
- Kết quả lượt này: texture `ToyNScout8`, `ToyNSoldier16`, `ToyNPyro8`, `ToyNDemoman9`, `ToyNHeavy9`, `ToyNEngineer9`,
  `ToyNMedic8`, `ToyNSniper6`, `ToyNSpy15`; blend trước khi dọn: `blend/ToyN<Class>_pre1201.blend`; ảnh Unity trước / sau:
  `preview/check1201/before_* / after_*` (màn chọn nhân vật, yaw 160 và 20, hai đội, 1800 px).

Không sửa (là vẽ của Meshy, không phải lỗi lưới / UV): các mảng bóng tối răng cưa trên vải (Pyro vai, Soldier lưng), vết đốm
cam trên chụp tai nghe Scout, mặt trước đầu (mắt, răng, miệng: luôn bỏ qua). Chưa xem trong trận thật / trên điện thoại.

### 16.18 Mũ bảo hộ Engineer: màu + chấm trên mũ (1 Dec 2026)

- Màu (Tho: "sáng hơn, tươi hơn" -> "sáng quá, cho màu cam một tí" -> "tối quá"): texture `ToyNEngineer12` (mũ trung bình
  243/160/2), rồi `ToyNEngineer13` = 12 với các texel vàng sẫm của mũ nâng lên >= 0.93 x độ sáng trung vị của mũ.
- Chấm / vệt tối trên mũ (Tho: "hình như là nó bị hở mesh"): không phải lỗ, mà là (1) mặt gập ngược (cull = thấy nền
  qua mũ), (2) mặt có UV chạm sang texel khác màu (mesh trận, do decimate), (3) texel cam sẫm do Meshy bake, (4) normal
  gồ ghề: với terminator hẹp của shader toon, mỗi mặt hơi nghiêng thành một tam giác tối cứng. Thứ tự trên blend
  (backup `blend/ToyNEngineer_prehat.blend`): `toy_clean/hat_fix.py`, `hat_uv.py`, `hat_folds.py`, `hat_texel.py`,
  `hat_normals.py <tex> 1 4 7` (custom normal của mũ = trung bình mặt mũ trong bán kính 4 / mesh trận 7), rồi
  `export_cls.py -- Engineer` và BuildNew. `hat_smooth.py` (làm mượt vị trí) KHÔNG dùng: làm mất gờ trên đỉnh mũ.
  `hat_poke.py` tìm đầu xuyên qua mũ: không có.
- Đã kiểm: render Home + góc camera trận (`preview/shader1201/hat_fix_cmp.png`, hat8_*). Chưa xem trên điện thoại.


### 16.19 Vết lem / chấm lạc trên quần áo (2 Dec 2026)

Tho: "quần medic, quần scout, áo quần engineer, quần soldier, áo quần spy vẫn đang có một số vết màu lạc, lem".
- Nguyên nhân chính KHÔNG ở texture: render tắt bóng (`_ShadeStrength` 0) thì quần một màu phẳng. Các mảng tối răng cưa là
  terminator hẹp của shader toon (`ToyShaderSetup.Toon`) trên bề mặt lồi lõm của Meshy, giống chấm trên mũ Engineer (16.18).
- Phụ: (1) mặt quần mà tam giác UV lấn sang mảng texel màu khác (vệt đỏ / da trên quần, nhất là mesh trận đã decimate);
  (2) cạnh UV nằm sát mép mảng texel khác màu: lọc bilinear / mipmap kéo màu đó vào (vệt đỏ mảnh trên quần Soldier).
- Công cụ: `toy_clean/cloth_normals.py -- <tex> 1 <r_home> <r_lod> <tol> "<seeds>" [zmax | zmin:zmax] [speck] [texel]`
  (in Blender, trên blend của nhân vật; "-" thay cho 1 = chỉ in vùng). Vùng áo / quần = các mặt nối cạnh từ seed có màu
  (trung bình 10 mẫu) cách màu seed < tol (seed "x,y,z@r,g,b" cho màu luôn). Normal: MỘT normal cho mỗi đỉnh = trung bình
  normal các mặt trong bán kính (cùng hướng, dot > 0.5), ghi custom normal (lấy theo từng góc mặt thì mesh trận lộ mặt
  tam giác). texel: mặt có mẫu (11x11) rơi vào texel cách màu vải > texel (nới thêm 2 texel) lấy UV tâm của mặt vải sạch
  bên cạnh; mặt ở mép vùng cần >= 15 % mẫu sai (mép vải chống răng cưa là bình thường). Rồi `export_cls.py -- <Class>` và
  `ToyNightRun.BuildNew`.
- Lệnh đã chạy (blend sao lưu `blend/ToyN<Class>_prenormals.blend`; Engineer chạy 2 lần: quần + yếm rồi áo):
  Medic `ToyNMedic8 1 6 8 30 "-10,0,32;10,0,32" 1000 0 60`; Scout `ToyNScout8 1 6 8 30 "-12,0,38;12,0,38" 58 4 60` (58: tới
  sát thắt lưng, 54 để lại mảng tối răng cưa dưới thắt lưng ở mesh trận); Engineer quần `ToyNEngineer13 1 6 8 22
  "±10,0,25 / ±10,0,48 / 0,±15,72 @20,5,18" 1000 0 60`, áo `45 "±28,0,82@183,8,36" 1000 0` (không texel: giữ huy hiệu tay
  áo); Soldier `ToyNSoldier16 1 6 8 24 "-9,0,28;9,0,28" 15:40 4 50` (15: ống quần phủ tới z 15, ủng gần cùng màu);
  Spy (cả bộ vest) `ToyNSpy15 1 6 8 40 "-9,0,30;9,0,30;-25,0,80;25,0,80" 1000 0 90`.
- Không phải lỗi: chấm cam trên quần Scout / Soldier ở ảnh tư thế nghỉ = đầu ngón tay chạm đùi (tay buông theo tư thế A),
  không thấy khi có anim. Spy: vài đường viền ve áo vẽ tối mờ đi (texel 90).
- Ảnh trước / sau: `preview/clothes1202/` (`<Class>_*` trước, `after_<Class>_*` sau, `cmp_*` ghép; tư thế nghỉ, yaw 160 /
  20 / 250, hai đội, mesh Home và mesh trận, 1600 px). Chưa xem trong trận thật / trên điện thoại.
- Medic thêm (Tho: "làm luôn"; blend trước bước này `blend/ToyNMedic_precoat.blend`), chạy sau bước quần: áo khoác
  `ToyNMedic8 1 10 12 40 "0,±15,55 / ±22,0,75 / 0,±15,30 / 0,-12,82 / ±25,0,88 @200,170,170" 1000 0` (bán kính 6 / 8 còn
  nếp răng cưa ở vai); găng `1 4 6 40 "±36,0,55@195,5,38" 1000 0` (bán kính nhỏ: ngón tay); áo sơ mi trước ngực là mảnh
  riêng, sáng hơn: `1 8 10 30 "0,-16,80 / ±6,-16,79 @210,188,184" 1000 0` (không speck / texel: giữ cúc áo, huy hiệu).
  Ảnh `preview/clothes1202/coat_Medic_*`, ghép `cmp_Medic_coat.png`. Vai (nhìn nghiêng) còn hơi gợn.
- Da mặt (Tho: "mặt engineer, medic, soldier đang hơi gồ ghề, cho mịn hơn"; blend trước bước này
  `blend/ToyN<Class>_preface.blend`): `cloth_normals.py -- <tex> 1 5 7 40 "<má trái>;<má phải>" 1000 0`, seed không màu (màu
  da lấy quanh seed): Medic `-14,-14,105;14,-14,105;0,-14,118` (seed ở trán cao hơn rơi vào tóc), Engineer
  `-16,-14,100;16,-14,100`, Soldier `-12,-14,100;12,-14,100` (râu lún phún cùng vùng). Bán kính nhỏ (5 / 7) để giữ mũi, cằm.
  Mắt, lông mày, răng, môi, kính khác màu nên không bị đụng; không speck / texel (đè UV quanh miệng làm mất nét môi). Đã
  kiểm khép miệng + nhắm mắt (`PreviewMouth` / `PreviewBlink` 100): không lỗi. Còn lại: đốm râu vẽ trong texture ở cằm
  Soldier trên mesh trận. Ảnh `preview/clothes1202/face_*`, ghép `cmp_face_<Class>.png`, `cmp_mouth.png`.


### 16.20 Làm mượt toàn thân cả 9 nhân vật (2 Dec 2026)

Tho: "làm kiểu mịn như thế này cho tất cả material của tất cả nhân vật luôn".
- Công cụ: `toy_clean/body_normals.py -- <tex> 1 6 8 0 12` (bán kính 6 mesh Home / 8 mesh trận, tol 0 = cả lưới là MỘT
  vùng). Mỗi đỉnh một normal = trung bình normal các mặt trong bán kính, chỉ mặt cùng hướng (dot > 0.5) nên nếp gấp thật
  (gờ mũ, đế giày, mép vạt áo) vẫn giữ. `-` thay cho 1 = chỉ in số liệu.
- Bẫy: thử tách vùng theo màu (tol 40) thì normal bị gãy ở mọi ranh giới màu; ở ranh giới hai màu gần nhau (áo đỏ /
  quần đỏ sẫm của Pyro) mesh trận hiện gai tối dưới thắt lưng. tol 0 thì hết.
- Thứ tự: blend sạch -> `body_normals` -> các bước riêng của 16.19 (chạy lại sau, đè lên vùng của chúng: bán kính lớn
  cho áo khoác / áo sơ mi Medic, dọn vệt UV ở quần Medic / Scout / Engineer / Soldier, bộ vest Spy). Găng tay Medic, áo
  Engineer và mặt (16.19) không chạy lại: bước toàn thân đã phủ. Pyro, Demoman, Heavy, Sniper chỉ chạy bước toàn thân
  (sao lưu `blend/ToyN<Class>_prebody.blend`); 5 nhân vật kia chạy lại từ `blend/ToyN<Class>_prenormals.blend`.
- Đã kiểm: Home + mesh trận, hai đội, yaw 160 / 20 / 250, khép miệng + nhắm mắt (`preview/body1202/`: `before_*` = trạng
  thái sau 16.19, `after_*`, ghép `cmp_<Class>_*`, `mouth_all.png`, tổng hợp `body_cmp.png`). Còn: tay Heavy trên mesh
  trận vẫn góc cạnh (lưới decimate thô), băng đạn Heavy là khối răng cưa do lưới. Chưa xem trong trận / trên điện thoại.

## 17. Boss Hale toy (30 Nov 2026) — Humanoid, không bake clip
- Concept: images/43.webp. Một mesh Meshy (Smart Topology, Meshy 7, 30k), KHÔNG LOD, không bản A/B: boss không có ở Home.
- Blender: `blend/ToyNHale.blend` (rig theo tên xương cũ `bip_*`, skin), `export/ToyNHaleRig.json`. Xuất
  `Assets/Art/Characters/ToyDemo/Hale/ToyHale.fbx`: scale rig + RBody 2.1/184.41, apply scale, export, rồi revert file
  (không lưu blend với scale đó).
- Unity: `Tools/Characters/Build Toy Hale Boss` (`ToyBossBuilder.BuildHale`): FBX import Generic (không avatar), thân + ToyRig
  thay vào bản sao của `Resources/Characters/Boss/Boss_Hale.prefab` (mọi tham chiếu tới xương cũ chuyển sang xương cùng tên:
  322; collider / rigidbody / joint ragdoll chép sang rồi fit lại), lưu `Boss_Hale_Toy.prefab`, RỒI dựng avatar Humanoid trên
  prefab đã lưu (`Boss_Hale_Toy_Avatar*.asset`, mapping + limits của `Hale_hightAvatar`).
- Bẫy đã gặp:
  - Import Humanoid thẳng từ FBX: importer nhân skeleton theo đơn vị FBX (x45), hông bay lên 23-28 m. Đừng dùng; avatar
    dựng bằng `AvatarBuilder` từ prefab.
  - Tư thế tham chiếu của avatar phải là T-pose của avatar gốc: toy đứng chữ A (tay xuống 50°) -> mọi clip tay thấp 50°
    (không thủ thế, đấm ngang thắt lưng). `PoseLikeSource` xoay xương tay / chân theo hướng T-pose gốc (so trong khung thân:
    hông -> đầu, chân trái -> phải) chỉ cho bản skeleton của avatar, prefab giữ tư thế nghỉ.
  - Avatar dựng trong prefab contents đang lắp (trước khi lưu) làm nhân vật nằm ngửa khi load: dựng sau khi lưu.
  - Đường BuildRig humanoid cũ (ToyCharacterBuilder, `humanoid=true`) bỏ, không dùng cho boss.
- Load: `ToyCharacters.LoadBoss(class)` (TF2Boss) đọc entry boss trong `ToyCharacterSet` (Update Toy Character Set thêm
  entry cho mọi enum > END_CHARACTER có `ToyDemo/Boss_<Name>_Toy.prefab`); switch Old Characters cũng áp dụng.
- Đã kiểm (editor, SampleAnimation cạnh Hale cũ): Idle, Jog, Punch1/3, GroundPunch, Victory2, Fall đúng tư thế
  (`preview/hale_toy_clips.png`). Toy thấp hơn: đầu 2.04 m (cũ 2.46 m, cùng root scale 1.25): Tho giữ kích thước này. Nắm đấm khi thủ thế sát / chạm
  mặt (tay chibi ngắn, đầu to). Chưa chạy trong một trận Boss Battle thật.

### 17.1 Boss Yeti toy (30 Nov 2026) — cùng quy trình Hale
- Concept: images/44.webp -> `meshy_api/new_yeti.png` (vuông, nền trắng). Meshy: Smart Topology, Meshy 7, 30000 (15 credit)
  -> `Meshy_AI_Frostfang_Titan_20261130_texture.glb` (31.4k tam giác). Không LOD.
- Blender (`blend/ToyNYeti.blend`): `ta.setup('Yeti', glb, fbx=Assets/Models/Hale/Yeti/Yeti.fbx)` (xương `bip_*` như Hale),
  rồi `ta.rig('Yeti', neck_h=0.655, tube=True, overrides={elbow:[46,8,73], wrist:[47,3,49], tip:[45,0,33]})`,
  `tf.stage_weights('Yeti', tube=True, poses=(), neck_band=(92,114))`, chuyển trọng số đầu ra ngoài elip quanh đầu
  (x/21, (y+9)/19, dưới z 122) sang `bip_spine_3`, `tf.soften_seams(rings=2, iters=6)`.
- Bẫy của Yeti (đầu thụt giữa vai, tay dài):
  - Cổ tự động (0.764) nằm ngang mắt: mặt + râu theo cổ / ngực, mặt bị kéo méo. neck_h 0.655 (ngang cằm) thì đầu lại ăn
    luôn lớp lông vai (vai cao hơn cằm): elip quanh đầu trả phần vai về ngực.
  - `measure` lấy "tip" = điểm xa nhất theo x = mép lông cẳng tay chìa ra, không phải nắm đấm: cổ tay rơi vào giữa cẳng tay,
    cả ống lông cẳng tay theo xương bàn tay (bàn tay phải gập thành tấm dẹt). Đặt elbow / wrist / tip bằng `overrides`
    theo lát cắt của cánh tay (nắm đấm z 32-48).
- Xuất `Assets/Art/Characters/ToyDemo/Yeti/ToyYeti.fbx` như Hale với k = 2.03 / M.height (2.03 = chiều cao Yeti cũ 3.05 m /
  root scale 1.5; Hale: 2.1 = 2.63 / 1.25), apply scale, export, revert. Texture `ToyNYeti_red/blue.png` (cùng một ảnh).
- Unity: `Tools/Characters/Build Toy Yeti Boss` (`ToyBossBuilder.BuildYeti`; vật liệu `ToyNYeti_*.mat` tạo lần đầu từ
  `ToyNHale_red.mat`, texture lấy setting của texture Hale), rồi Update Toy Character Set (entry `yeti`).
- Đã kiểm (editor, SampleAnimation cạnh Yeti cũ, 12 clip: `preview/yeti_toy_clips.png`): tư thế đúng, tham chiếu / ragdoll
  (11 collider, 10 joint) như prefab cũ. Chưa chạy trong trận Boss Battle; chưa xem trên điện thoại.
