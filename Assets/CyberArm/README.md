# CyberArm v06 — 1인칭 카타나 뷰모델(사이버웨어 기계팔) · 승인 모션 16개

3D 부서의 `CyberArm_v06`(형태·각인 변경 없음)과 승인된 모든 모션 16개(combo3 3개 + moves6 v05 13개)를 Unity 6000.3.24f1 / URP 17.3으로 반입한 폴더입니다. 기존 `Assets/FPKatana`(구 손 리그 Idle/Walk), Factory, Tutorial 폴더와 기존 씬은 건드리지 않았습니다.

- 테스트 씬: `Assets/Scenes/CyberArm_Test.unity` (Build Settings에는 추가하지 않음. 전용 빌드는 아래 메뉴)
- 프리팹: `Assets/CyberArm/Prefabs/CyberArm_Viewmodel.prefab`
- 검사 결과·스크린샷(프로젝트 밖): `C:/dev/Cyber/ArtSource/Arms/CyberHand_v06/unity_check/`
- QA 빌드: `Tools/CyberArm/Build Windows Player (test scene only)` → `Builds/CyberArm_Test/CyberArm_Test.exe` (결과는 같은 폴더 `build_report.txt`)

## 1. 원본·버전

| 항목 | 값 |
|---|---|
| 원본 폴더 (읽기 전용) | `C:/dev/Cyber/ArtSource/Arms/CyberHand_v06/unity_export_all/` (`MANIFEST.md`가 기준 문서) |
| 메시·리그·재질 | CyberArm **v06** 그대로 (`CyberArm_v06.blend` 해시 불변, MANIFEST 8절) |
| 모션 | combo3 (`Combo3_anim_v04`: Attack3, Recover_After1/2) + **moves6 v05** (`Moves6_anim_v05.blend`: 나머지 13개) |
| 규약 | 30 fps, Blender 내보내기 `-Z forward / Y up`, 1 unit = 1 m, Generic, 본 46개 |

## 2. 폴더 구조

```
Assets/CyberArm/
├─ Models/      CyberArm_v06.fbx (모델) + CyberArm_v06@Katana_<동작>.fbx × 16 (테이크)   ← 원본 fbx/ 그대로 복사
├─ Textures/    CA6_Normal_4096, Katana_Cyber_v01_{BaseColor,MetallicSmoothness,Normal,Occlusion}_4K, _EmissionMask_2K  ← 원본 textures/
│               Env_CA_Grid.png (테스트 바닥용, 생성)
├─ Materials/   M_CA6_* 7종 + M_Katana_Cyber_v01_CA (URP Lit, materials_urp.json 값) / Env_CA_* (테스트 씬)
├─ Animation/   CyberArm_Viewmodel.controller
├─ Prefabs/     CyberArm_Viewmodel.prefab (모델 FBX의 Prefab Variant)
├─ Data/        events.json, materials_urp.json (원본 복사) / FX/ 연출 층 표 CSV 96개 (원본 fx/*.csv 복사)
├─ Scripts/     CyberArmKatanaSockets.cs, CyberArmFxPlayer.cs, CyberArmClipTester.cs (namespace CyberArm)
├─ Editor/      CyberArmProfile.cs (버전별 경로·재질·발광 규칙), CyberArmAssetBuilder.cs (반입·생성), CyberArmChecks.cs (검사) — v08b(`Assets/CyberArm_v08b`)와 공유
└─ README.md
```

원본 중 `Katana_Cyber_v01_ORM_4K.png`(URP용 2장으로 이미 분리됨), `fx_tables_*.json`(CSV와 같은 표 + 설명), `.blend`, `tools/`, `evidence/`는 복사하지 않았습니다.

## 3. 임포트 설정 (`Tools/CyberArm/Steps/Configure Model Imports`)

| 항목 | 모델 `CyberArm_v06.fbx` | 테이크 FBX 16개 |
|---|---|---|
| Rig | Generic, Avatar **Create From This Model** | Generic, Avatar **Copy From Other** = 모델 아바타 |
| Bake Axis Conversion | 켬 | 켬 |
| Scale Factor / Use File Scale | 1 / 켬 | 1 / 켬 |
| **Preserve Hierarchy** | 켬 | **켬 (필수)** — 테이크 FBX는 최상위 노드가 `FX_CamBase` 하나뿐이라, 끄면 Unity가 그 노드를 클립 루트로 삼아 커브 경로에서 `FX_CamBase/`가 빠지고 본이 하나도 바인딩되지 않습니다 |
| Optimize Game Objects | 끔 | 끔 |
| Import Cameras / Lights | 끔 (`CAM_FP_Anim`은 빈 노드로 남음) | 끔 |
| Animation | 가져오지 않음 | 가져옴, **Anim. Compression Off**, Resample Curves 끔, **Remove Constant Scale Curves 끔** |
| Material | Import via Material Description + 8종 리맵 | None (메시 없음) |

- 축: Blender 월드 (x, y, z) → Unity 모델 루트 (x, **z**, **y**). 플레이어 정면(Blender +Y)이 Unity +Z입니다. 실측: `Hand.R` 휴지 위치 Blender (0.2669, 0.4250, 1.4111) → Unity (0.2669, 1.4111, 0.4250).
- 스케일 커브: 클립마다 위치·회전·스케일 커브 각 165개(55노드 × xyz)를 유지합니다. 늘이기(ARM_STRETCH) 동작은 `UpperArm.R`·`Forearm.R`·`ForearmTwist_Mid/Wrist.R`의 Y 스케일 커브 4개가 실제로 변합니다(Attack3, Recover_After1, GuardSlam, Draw, Sheathe).
- 압축 Off 근거: 기존 FPKatana와 같은 규약이며, 손가락 끝·칼끝이 0.01 mm 이하로 Blender와 일치해야 접촉/관통 검사 결과가 유지됩니다.
- 모델 계층에서 `CA6_*` 스킨 메시 6개는 FBX 루트 바로 아래에 있습니다(MANIFEST 2절 그림과 달리). 스킨 메시라 위치는 본을 따릅니다.

## 4. 클립 (`Tools/CyberArm/Checks/Import Report` → `unity_check/import_report.csv`)

모든 클립 30 fps, 루프 클립은 Loop Time 켬 / Loop Pose 끔(시작·끝 프레임 포즈가 같아 Blender 값 그대로 루프됨: 끝-시작 본 위치 차이 0.00000 m).

| 클립 (= 테이크 = 상태 이름) | 원본 액션 | 프레임 | 길이 (s) | 루프 | 이벤트 | 용도 |
|---|---|---|---|---|---|---|
| `Katana_Attack3` | `Combo3_Attack3` | 0–45 | 1.5000 | – | – | 3타 베기 (늘이기 최대 1.38) |
| `Katana_Recover_After1` | `Combo3_Recover_After1` | 0–12 | 0.4000 | – | – | 1타 후 회수 |
| `Katana_Recover_After2` | `Combo3_Recover_After2` | 0–12 | 0.4000 | – | – | 2타 후 회수 |
| `Katana_Dash` | `Katana_Dash` | 0–30 | 1.0000 | – (구간 f10–22, 아래) | – | 대시 (한 번 재생) |
| `Katana_Dash_In` | 〃 | 0–10 | 0.3333 | – | – | 대시 진입 |
| `Katana_Dash_Loop` | 〃 | 10–22 | 0.4000 | **루프** | – | 대시 유지 |
| `Katana_Dash_Out` | 〃 | 22–30 | 0.2667 | – | – | 대시 종료 |
| `Katana_GuardEnter` | 같음 | 0–11 | 0.3667 | – | – | 가드 진입 |
| `Katana_GuardHold` | 같음 | 0–30 | 1.0000 | **루프** | – | 가드 유지 (**기본 상태**) |
| `Katana_GuardHit` | 같음 | 0–12 | 0.4000 | – | – | 가드 피격 |
| `Katana_GuardHitHeavy` | 같음 | 0–20 | 0.6667 | – | – | 가드 강피격 |
| `Katana_GuardHitLeft` | 같음 | 0–14 | 0.4667 | – | – | 가드 왼쪽 피격 |
| `Katana_GuardExit` | 같음 | 0–13 | 0.4333 | – | – | 가드 해제 |
| `Katana_GuardSlam` | 같음 | 0–21 | 0.7000 | – | – | 가드 내려찍기 (늘이기 1.25) |
| `Katana_JumpStart` | 같음 | 0–9 | 0.3000 | – | – | 점프 시작 |
| `Katana_JumpAir` | 같음 | 0–20 | 0.6667 | **루프** | – | 체공 |
| `Katana_JumpLand` | 같음 | 0–9 | 0.3000 | – | – | 착지 |
| `Katana_Draw` | 같음 | 0–20 | 0.6667 | – | `KatanaToHand` f0 (0.0000 s) | 발도 |
| `Katana_Sheathe` | 같음 | 0–19 | 0.6333 | – | `KatanaToScabbard` f19 (0.6333 s, 마지막 프레임) | 납도 |

**Dash 루프 구간 처리 방식: 클립 분할.** 같은 테이크에서 `_In`(0–10) / `_Loop`(10–22, 루프) / `_Out`(22–30) 3개 클립을 추가로 잘랐습니다(f10과 f22 포즈 동일). 컨트롤러에서 `Katana_Dash_In` →(끝에서) `Katana_Dash_Loop` →(`DashHold` bool이 false가 된 뒤 루프 한 주기 끝에서) `Katana_Dash_Out`으로 이어집니다. 전체 `Katana_Dash`는 한 번 재생용으로 남겨 16개 테이크가 모두 같은 이름의 상태를 가집니다.

## 5. 컨트롤러 `Animation/CyberArm_Viewmodel.controller`

- 레이어 1개(Base). 상태 19개: 테이크 16개 + `Katana_Dash_In/Loop/Out`. 기본 상태 `Katana_GuardHold`.
- 파라미터: `DashHold` (bool). 16개 상태 사이의 전환은 넣지 않았습니다(게임 로직이 `Animator.Play/CrossFade`로 고름). 테스트 스크립트는 크로스페이드 없이 `Play(state, 0, 0)`으로 f0부터 재생합니다.
- 재생성: `Tools/CyberArm/Steps/Build Controller` (같은 에셋을 비우고 다시 채워 GUID 유지).

## 6. 프리팹·본·소켓·이벤트

`Prefabs/CyberArm_Viewmodel.prefab` (모델 FBX의 Variant):
- 모든 하위 오브젝트 **Viewmodel 레이어(8)**, 모든 렌더러 **Cast Shadows Off**, Light Probes Blend.
- 스킨 메시 6개 `Update When Offscreen` 켬 — 발도·납도처럼 팔이 임포트 bounds 밖으로 크게 움직여도 컬링되지 않게 함.
- Animator: 위 컨트롤러, **Apply Root Motion 끔**, Culling Always Animate.
- `CyberArmKatanaSockets`: 칼 `Katana_Cyber_v01`, 손 소켓 `Katana_HandSlot`, 칼집 소켓 `Katana_ScabbardSlot`. `KatanaToHand()` / `KatanaToScabbard()`는 `SetParent(slot, false)` 후 로컬 위치 0·회전 단위·크기 1 (events.json `reparent_rule`).
- `CyberArmFxPlayer`: 연출 층 표 재생(9절).

주요 경로(프리팹 루트 기준):

| 노드 | 경로 |
|---|---|
| 카메라 노드 | `FX_CamBase/FX_CamShake/CAM_FP_Anim` (눈 높이 1.6 m. 노드 자체 축은 -X 정면이므로 카메라는 자식으로 따로 둠) |
| 몸 피벗 / 몸 FX | `FX_CamBase/FX_CamShake/FX_BodyBase` / `…/FX_Body` |
| 손 소켓 | `…/FX_Body/RArm_Rig/Shoulder_Root.R/Hand.R/Katana_Socket.R/Katana_HandSlot` (칼 `Katana_Cyber_v01`가 기본 자식) |
| 칼집 소켓 | `…/FX_Body/M6_ScabbardProxy_Mouth/M6_ScabbardSocket/Katana_ScabbardSlot` (칼집 입구는 Draw·Sheathe에서 움직임) |

- 본 46개(원래 손 리그 27 + 장치 19). 장치 본·통풍구·늘이기는 모두 키로 구워져 있어 Unity에 제약·드라이버가 없습니다.
- FBX 리그는 늘어나는 본의 자식 10개(`Forearm.R`, `ForearmTwist_Mid.R`, `ForearmTwist_Wrist.R`, `Hand.R`, `MCH_WristAim.R`, `Mech_SleeveA/B/C`, `Mech_ElbowHubF/U`)가 `Shoulder_Root.R` 바로 아래에 있습니다(MANIFEST 2절). 손을 찾을 때 이름으로 찾고 원본 계층 경로를 가정하지 마세요.
- **이벤트 계약**: `Katana_Draw` f0에서 칼집→손, `Katana_Sheathe` f19에서 손→칼집. 수신자는 Animator와 같은 오브젝트(프리팹 루트)의 `CyberArmKatanaSockets`입니다. 다른 테이크는 칼이 손에 있다고 가정하므로, 게임 로직은 칼집 상태에서 Draw 외 동작을 재생하지 않거나 재생 전에 `KatanaToHand()`를 호출해야 합니다. 테스트 스크립트는 테이크 시작 전에 칼을 그 테이크의 시작 위치(Draw: 칼집, 나머지: 손)에 둡니다.
- 칼집 메시는 없습니다(사용자 결정). 칼집 위치는 `M6_ScabbardSocket`이 줍니다.

## 7. 카메라·레이어 (테스트 씬 기준)

```
CyberArm_Player (원점, 바닥 높이)
└─ CyberArm_Viewmodel (프리팹 인스턴스, 로컬 0)
   └─ FX_CamBase/FX_CamShake/CAM_FP_Anim
      └─ PlayerCamera     Base,    vFOV 60, near 0.1 m, far 300 m, 컬링 = Viewmodel 제외, AudioListener, MainCamera 태그
         └─ ViewmodelCamera  Overlay, vFOV 60, near **0.01 m**, far 5 m, 컬링 = Viewmodel(8)만, URP 스택에 등록
```

- 카메라를 `CAM_FP_Anim` 아래에 두어 CamFX(`FX_CamShake`)가 화면과 팔을 함께 흔듭니다(Blender와 같은 구조). 카메라 회전은 Blender 시선(+Y) = Unity +Z로 맞춤.
- **near clip 주의**: 칼 정점이 화면 안에서 카메라에 가장 가까운 깊이는 **0.0844 m (GuardHitHeavy f4, FX 적용)**, 가장 가까운 거리는 0.1131 m입니다(`pose_check_summary.csv`). 뷰모델 카메라 near는 원본 `CAM_FP_Anim`과 같은 0.01 m로 두었습니다. 0.08 m 이상으로 올리면 GuardHitHeavy에서 칼이 잘립니다. 기존 FPKatana 규약 0.05 m도 여유는 있습니다.
- 다른 플레이어 리그에 붙일 때: 프리팹을 플레이어 발 원점(눈 1.6 m 아래)에 두거나, 카메라를 `CAM_FP_Anim`의 자식으로 같은 방식으로 붙입니다.

## 8. 재질 (`Tools/CyberArm/Steps/Build Materials`, 값 출처 `Data/materials_urp.json`)

URP Lit. 색은 JSON의 선형 값(아래 표)이 셰이더에 그대로 들어가도록 설정했습니다(Linear 프로젝트, 읽어 확인함). 노멀은 모두 접선 공간 OpenGL +Y, Normal map 임포트.

| 재질 | 기본색 (선형) | Metallic | Smoothness | 노멀 | 발광 (HDR 선형) |
|---|---|---|---|---|---|
| `M_CA6_SatinLight` | 0.13, 0.13, 0.1351 | 1 | 0.65 | `CA6_Normal_4096` | – |
| `M_CA6_Gunmetal` | 0.05, 0.0517, 0.0558 | 1 | 0.72 | 〃 | – |
| `M_CA6_CoreBlack` | 0.018, 0.018, 0.0196 | 1 | 0.48 | 〃 | – |
| `M_CA6_Teal` | 0.02, 0.35, 0.33 | 0 | 0.75 | 〃 | (0.05, 0.95, 0.85) × 1.5 = (0.075, 1.425, 1.275) |
| `M_CA6_Cavity` | 0.008, 0.0082, 0.009 | 1 | 0.38 | 〃 | – |
| `M_CA6_EdgeLight` | 0.3, 0.3, 0.31 | 1 | 0.70 | 〃 | – |
| `M_CA6_BrightMetal` | 0.55, 0.55, 0.56 | 1 | 0.78 | 〃 | – |
| `M_Katana_Cyber_v01_CA` | `BaseColor_4K` (흰색 곱) | `MetallicSmoothness_4K` R (×1) | 같은 텍스처 A (×1) | `Katana_Cyber_v01_Normal_4K` | `EmissionMask_2K`(띠 색이 들어 있음) × 1.5 + Occlusion `Occlusion_4K` |

- 발광 세기 환산: Blender 세기 1 ≈ Unity 강도 0 EV, 즉 HDR 색 = 선형 색 × 세기. 쉬는 세기 1.5로 재질에 굽고, 재생 중에는 CyberFX 표가 바꿉니다(9절).
- 텍스처: 4K 유지(Max Size 4096), High Quality 압축. 칼 BaseColor·EmissionMask는 sRGB, MetallicSmoothness·Occlusion은 선형, MetallicSmoothness 알파 사용.
- 반사 프로브는 넣지 않았습니다(materials_urp.json note: 크롬은 반사 프로브 필요). 테스트 씬은 스카이박스 반사만 씁니다.

## 9. 연출 층 표 (FX) — **적용까지 구현함**

`CyberArmFxPlayer`가 현재 Animator 상태(레이어 0, 현재 상태 기준)의 클립 이름·프레임으로 `Data/FX/<원본 액션>_<종류>_q.csv`(0.25프레임 표, 선형 보간)를 읽어 `LateUpdate`에서 적용합니다. Dash 분할 클립은 시작 프레임(0/10/22)을 더해 같은 표를 씁니다.

| 표 | 열 | 대상 | 적용 |
|---|---|---|---|
| `_CamFX` | pitch/yaw/roll (deg), moves6는 `z_m` | `FX_CamShake` (카메라+팔) | Blender 로컬 Euler XYZ = (pitch, −yaw, −roll), 위치 (0, 0, z_m) |
| `_BodyFX` | rx/ry/rz (deg), x/y/z (m), Blender 축 | `FX_Body` (피벗 `FX_BodyBase`) | Blender 로컬 Euler XYZ = (rx, ry, rz), 위치 (x, y, z) |
| `_CyberFX` | `emission_strength` 등 | `M_CA6_Teal` 슬롯, 칼 재질 | MaterialPropertyBlock `_EmissionColor` = 쉬는 색 × (세기 / 1.5). 통풍구·늘이기는 이미 FBX 키에 있음. v06 프리팹은 `glowMaterials` 필드(= `emission_strength`, 쉬는 세기 1.5)를 쓴다. v08b부터는 재질별 열·쉬는 세기를 지정하는 `glowChannels`(`Assets/CyberArm_v08b/README.md` 4절) |

- 축 변환: Blender 부모 공간의 회전 R·위치 l을 A·R·Aᵀ, A·l로 옮깁니다. A = (Unity 부모 회전)ᵀ × (Blender→Unity 기저 (x,z,y)) × (Blender 부모 월드 회전; `FX_CamBase` = Rx 90°, `FX_BodyBase` = 단위). 즉 "Unity 위치 = (x, z, y), Blender X/Y/Z 회전 → Unity X/Z/Y 회전, 부호 반대" 규칙을 각 노드의 실제 부모 축까지 포함해 적용한 것입니다.
- 검증: 16개 테이크 전 정수 프레임에서 Blender(`CyberArm_v06_allmotions.blend`)에 표를 적용해 평가한 값과 비교해 본 위치 최대 0.003 mm, 칼끝 0.007 mm, 카메라 위치 0.001 mm, 카메라 시선·위 축 0.000°(10절).
- **CamFX `z_m` 주의(원본 설명과 실제 평가 차이)**: 원본 설명은 "카메라 루트 `localPosition.y = z_m` (+ 위, 점프 눌림)"이지만 Blender에서 이 값은 `FX_CamShake`의 로컬 Z 위치이고, 부모 `FX_CamBase`가 카메라 공간(로컬 Z = 뒤쪽)이라 실제로는 **카메라가 앞뒤로** 움직입니다(JumpLand f2 `z_m` −0.05 → 카메라 월드 +0.05 m 전방). Unity는 승인된 Blender 결과를 따라 앞뒤로 적용합니다. 의도가 위아래였다면 애니메이션 부서 확인이 필요합니다(JumpStart −0.03, JumpLand −0.05~+0.01 m만 해당).
- 테스트 씬에서 F 키로 FX 전체 켜기/끄기. 크로스페이드 중에는 현재(이전) 상태의 표를 씁니다.
- 발광은 렌더러 슬롯별 MaterialPropertyBlock이라 그 렌더러는 SRP Batcher에서 빠집니다(뷰모델 7개뿐).

## 10. 검사 메뉴와 결과 (`Tools/CyberArm/Checks/…`, 결과는 `unity_check/`)

| 메뉴 | 내용 | 결과 (2026-11-17) |
|---|---|---|
| `Import Report` | 17 FBX 설정, 클립 프레임·길이·루프·이벤트·커브 수, 모델에 바인딩 안 되는 커브 수 | 17개 임포트, 클립 19개(16 + Dash 분할 3), 바인딩 안 되는 커브 0 → `import_report.csv` |
| `Check Poses (vs Blender reference)` | 각 테이크 전 정수 프레임을 `AnimationClip.SampleAnimation`으로 샘플링해 Blender 평가값과 비교 (raw = 표 없이, fx = 표 적용) | 본 46개 최대 0.003 mm, 칼끝 0.007 mm, 카메라 0.001 mm / 0.000°, 손·손가락 끝·소켓·칼 lossyScale 편차 최대 3e-6(늘이기 1.38 프레임 포함, 찌그러짐 없음), Sheathe f19 칼집 소켓 일치 → `pose_check_summary.csv`, `pose_check_frames.csv` |
| `Play Check (keys, katana events, captures)` | 테스트 씬 Play + 가상 Input System 키보드: 키 선택, Draw/Sheathe 이벤트 부모 전환(실시간 재생), G 유지 Dash 루프, Game 뷰 캡처 | 전 항목 PASS → `play_check.txt`, `01_…05_*.png` |

- 기준값 `unity_check/reference/blender_reference.csv`는 `unity_check/tools/uc_reference.py`로 원본 `.blend`를 읽기 전용으로 열어 만듭니다(저장 안 함, 실행 전후 MD5 동일):
  `blender -b --factory-startup --disable-autoexec unity_export_all/CyberArm_v06_allmotions.blend --python unity_check/tools/uc_reference.py -- <abs>/unity_check/reference/blender_reference.csv`
- Play Check는 활성 씬이 `CyberArm_Test`일 때만 실행됩니다. 실행 중 실제 키보드·마우스·게임패드를 잠시 끄고 끝나면 복원하며, 캡처가 셰이더 컴파일 중 하늘색 대체 화면이 되지 않도록 비동기 셰이더 컴파일을 잠시 끕니다.

## 11. 테스트 씬 조작 (`Assets/Scenes/CyberArm_Test.unity`)

저장된 계층: `Directional Light`, `Environment`(20 m 격자 바닥, 1 m 상자, 3 m 벽), `CyberArm_Player`(뷰모델 + 두 카메라), `CyberArm_Tester`. Play 없이도 Scene/Game 뷰에서 팔·칼·카메라가 보입니다(휴지 포즈).

| 키 | 동작 |
|---|---|
| `1`–`9`, `0`, `Q`, `W`, `E`, `R`, `T`, `Y` | 테이크 1–16 (4절 표 순서: 1 Attack3 … 6 GuardHold … 8 GuardHitHeavy … T Draw, Y Sheathe) |
| `←` / `→` | 이전 / 다음 테이크 |
| `Space` | 현재 테이크 다시 재생 |
| `G` 누르고 있기 | Dash_In → Dash_Loop(누르는 동안) → 떼면 Dash_Out |
| `P` | 일시정지 |
| `.` / `,` | 일시정지 상태로 +1 / −1 프레임 (+1은 Animator를 진행시켜 이벤트 발생, −1은 이벤트 없음) |
| `F` | 연출 층 표(카메라·몸·발광) 켜기/끄기 |
| `H` | 화면 도움말 켜기/끄기 |

화면 왼쪽 위에 현재 클립 이름, 프레임/끝 프레임, 길이·루프, 칼 위치(손/칼집), FX 상태와 발광 세기가 표시됩니다. 비루프 테이크는 끝 프레임에서 멈춰 있습니다. 입력은 프로젝트 설정(Active Input Handling = Input System)대로 `Keyboard.current`를 씁니다.

## 12. 재반입 (개정본 교체)

같은 규약(파일 이름·본 이름·테이크 이름·재질 이름·events.json 구조)의 개정본:
1. 3D 부서가 `unity_export_all/`을 갱신(또는 같은 구조의 새 폴더).
2. 에디터/MCP에서 `CyberArm.EditorTools.CyberArmAssetBuilder.ImportFromSource(CyberArmProfile.V06, "<폴더 절대경로>")` (경로 생략 시 위 원본 경로).
   - fbx 17개, 사용 중인 텍스처 6장, fx CSV, events.json, materials_urp.json을 같은 경로에 덮어써 **GUID 유지** → 텍스처·재질·임포트 설정·컨트롤러(같은 에셋에 재구성)·프리팹을 다시 적용합니다. 씬은 다시 만들지 않습니다(프리팹 참조 유지).
3. `uc_reference.py`로 기준값을 다시 만들고 `Check Poses` → 테스트 씬을 열고 `Play Check`.

테이크 추가·이름 변경, 재질 추가, 루프 구간 추가는 코드 계약 변경입니다: `CyberArmAssetBuilder.TakeNames` / `MaterialSet` / `LoopRanges` 클래스, `CyberArmClipTester.Takes`, Dash 외 구간 루프면 분할 클립·상태 추가가 필요합니다. 씬 재생성은 `Tools/CyberArm/Steps/Build Test Scene`(열린 씬에 저장 안 된 변경이 있으면 중단) — 씬에 직접 손댄 내용은 사라집니다.

## 13. 알려진 문제 (3D 부서 보고, 형태 변경 없이 반입함)

1. **moves6 4동작 부품 관통** (0.25프레임 샘플, MANIFEST 8절): Dash 15샘플(f1.5–2, f23.5–26 팔꿈치 판·피스톤), GuardHitHeavy 53샘플(f0.75– 팔꿈치 쌍 + `PL_ShellA`↔`UpperArm`), GuardHitLeft 8샘플(f3.75–5.25), GuardSlam 6샘플(엄지 판↔중지 끝마디 핀 f1.75–5.5, 검지↔엄지 f18.75–19.5). 1인칭 화면에서 보이는지는 미확인(14절).
2. **FBX용 본 계층이 원본과 다름**: 늘이기 본의 자식 10개를 `Shoulder_Root.R` 아래로 옮겼습니다(6절). 원본 계층을 쓰면 늘이기 프레임에서 손이 찌그러집니다. Unity 검사에서 찌그러짐 없음(lossyScale 편차 3e-6) 확인.
3. **칼집 메시 없음**: Sheathe 끝에서 칼이 칼집 소켓으로 옮겨지기만 합니다(05 캡처에서는 칼·팔이 화면에 보이지 않음).
4. CamFX `z_m` 방향이 원본 설명(위아래)과 Blender 실제 결과(앞뒤)가 다릅니다(9절).
5. 모델 삼각형이 Blender보다 12개 적음(3D 부서 보고, 원인 미확인).

## 14. 미확인

- 발광 세기 환산(Blender 1 ≈ 0 EV)과 재질 전반의 눈 맞춤 — 재질 값은 JSON대로 들어갔지만 Blender 렌더와 나란히 비교하지 않았습니다. 반사 프로브 없음.
- 관통 82샘플이 1인칭 화면(vFOV 60, 16:9)에 실제로 보이는지 — 스크린샷 5장만 확인.
- 크로스페이드 사이의 포즈·FX 연속성(게임 상태 전환 설계는 범위 밖, 테스트는 컷 전환만).
- 다른 해상도·화면비·프레임레이트에서의 표시와 이벤트 타이밍(에디터 Play 1920×1080 Game 뷰와 Windows 빌드 15초 실행 로그 오류 0만 확인).
- 사운드: 발도·납도·피격 효과음과 재생 이벤트/오디오 버스는 제공되지 않았고 만들지 않았습니다. 연동 지점 후보는 Draw f0, Sheathe f19(기존 이벤트), 피격 테이크 f0입니다. 사운드팀 명세 필요.
