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
   **Nếu có thể, xin model có miệng khép hoặc hé nhẹ**: miệng há rộng (Heavy) không ngậm lại được bằng blend
   shape.
2. Nhập vào Blender, scale sao cho **chiều cao xương hông khớp bộ xương cũ** (hệ số `K`), chân chạm z = 0.
3. Hàn đỉnh, giảm xuống khoảng 20k tam giác, chuyển normal từ lưới gốc (`DATA_TRANSFER`, custom normal).
4. Tách các phần tháo rời được thành object riêng (`bodyElements`: tay Heavy, lựu đạn và giày Demoman).
5. Làm texture đỏ và xanh.
6. Kiểm tra lưới ngay từ đây, sửa trước khi làm weight:
   - Lỗ nhỏ trên da (cạnh hở): lộ ra thành tam giác đen do viền outline của mặt sau.
   - Tam giác vá lỗ bị ngược chiều, hoặc có UV vắt qua hai mảng texture.
   - Mặt nằm phẳng trùng nhau.

### Bước 2 — Bộ xương mới (`ToyRig`)

1. Đặt từng xương cũ vào đúng chỗ trên model (ma trận tư thế `P`), **không scale**.
2. **Khớp vai phải nằm bên trong thân**, theo tỉ lệ tay/vai của nhân vật gốc (khoảng 1,1). Đặt khớp vai trên
   bề mặt thân rộng cho tỉ lệ 0,5 và tay không cầm nổi súng. Cả Heavy lẫn Demoman đều mắc lỗi này lần đầu.
3. Hông: nếu chân model đứng lùi sau so với xương cũ thì dời khớp hông, đừng để khớp nằm trên mặt trước đùi.
4. Ngón tay:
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
