# CyberArm v08b — 1인칭 카타나 뷰모델(근육형 기계팔) · 승인 모션 16개

3D 부서의 `CyberArm_v08b`(근육형 상판·트러스·유압 실린더, 회색 금속 + 푸른 발광. 형태 변경 없음)와 승인 모션 16개(combo3 3개 + moves6 v05 13개)를 Unity 6000.3.24f1 / URP 17.3으로 반입한 폴더입니다. 반입 방식·임포트 설정·컨트롤러 구조·프리팹 구성은 v06(`Assets/CyberArm/README.md`)과 같고, **반입 코드와 런타임 스크립트를 v06과 함께 씁니다**. v06 폴더(`Assets/CyberArm`)의 에셋은 그대로 두었습니다.

- 사용처: `Factory_Map.unity`, `Tutorial_Blockout.unity`의 `Player/…/ArmAnchor/Arm_Right`(카타나·카메라). 왼팔(`Arm_Left`)은 단검 투척 팔 `Assets/DaggerThrow`입니다.
- 프리팹: `Assets/CyberArm_v08b/Prefabs/CyberArm_v08b_Viewmodel.prefab`
- 검사 결과·스크린샷(프로젝트 밖): `C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/unity_check/`
- 전용 테스트 씬은 만들지 않았습니다(게임 씬 Factory_Map에서 확인). 테이크를 하나씩 보려면 v06 테스트 씬의 방식(`CyberArmClipTester`)을 쓰면 됩니다.

## 1. 원본·버전

| 항목 | 값 |
|---|---|
| 원본 폴더 (읽기 전용) | `C:/dev/Cyber/ArtSource/Arms/CyberHand_v08b/unity_export_all/` (`MANIFEST.md`가 기준 문서) |
| 메시·리그·재질 | CyberArm **v08b** 그대로 (`CyberArm_v08b.blend` sha256 `1b038bc4…1e41`, 반입 전후 같음) |
| 모션 | combo3 (`Combo3_anim_v04`) + moves6 v05 — v06 반입과 같은 테이크 이름 16개 |
| 규약 | 30 fps, Blender 내보내기 `-Z forward / Y up`, 1 unit = 1 m, Generic, 본 **66개**(v06 46 + 헬퍼 20) |

## 2. 폴더 구조

```
Assets/CyberArm_v08b/
├─ Models/      CyberArm_v08b.fbx (모델) + CyberArm_v08b@Katana_<동작>.fbx × 16   ← 원본 fbx/ 그대로 복사
├─ Textures/    CA8_Normal_4096, Katana_Cyber_v01_{BaseColor,MetallicSmoothness,Normal,Occlusion}_4K, _EmissionMask_2K  ← 원본 textures/ (ORM 제외)
├─ Materials/   M_CA8_* 7종 + M_Katana_Cyber_v01_CA (URP Lit, materials_urp.json 값)
├─ Animation/   CyberArm_v08b_Viewmodel.controller
├─ Prefabs/     CyberArm_v08b_Viewmodel.prefab (모델 FBX의 Prefab Variant)
├─ Data/        events.json, materials_urp.json (원본 복사) / FX/ 연출 층 표 CSV 96개 (원본 fx/*.csv 복사)
└─ README.md
```

공유 코드(위치는 v06 폴더):
- `Assets/CyberArm/Editor/CyberArmProfile.cs` — 버전별 경로·재질 목록·발광 규칙. `CyberArmProfile.V06` / `CyberArmProfile.V08b`.
- `Assets/CyberArm/Editor/CyberArmAssetBuilder.cs` — 반입·재질·임포트 설정·컨트롤러·프리팹 생성(프로필을 인자로 받음).
- `Assets/CyberArm/Editor/CyberArmChecks.cs` — Import Report / Check Poses(프로필별).
- `Assets/CyberArm/Scripts/CyberArmKatanaSockets.cs`, `CyberArmFxPlayer.cs` — 런타임(칼 소켓 전환, 연출 층 표 재생).

## 3. 반입 결과 (v06과 같은 설정)

- 임포트 설정·축·Preserve Hierarchy·압축 Off·스케일 커브 유지는 v06 README 3절과 같습니다. 아바타는 v08b 모델에서 새로 만들고(`CyberArm_v08bAvatar`) 테이크 16개가 그것을 복사해 씁니다.
- 클립 19개(테이크 16 + `Katana_Dash_In/Loop/Out`), 모두 30 fps, 프레임·길이·루프는 v06과 같습니다. 클립마다 위치·회전·스케일 커브 각 225개(75노드), **모델에 바인딩되지 않는 커브 0** → `unity_check/import_report.csv`.
- 이벤트: `Katana_Draw` f0 `KatanaToHand`, `Katana_Sheathe` f19 `KatanaToScabbard`(v06과 같음).
- 컨트롤러: 상태 21개(테이크 16 + Dash 분할 3 + 투척 중 오른팔 내리기 `Katana_ThrowLower`·`Katana_ThrowLower_FromGuard`), 기본 상태 `Katana_GuardHold`, 파라미터 `DashHold`. 전환은 Dash 체인만 있고 나머지는 게임 코드가 `Play/CrossFade`로 고릅니다. 내리기 2개는 `ArtSource/Anim/Dagger/unity_export/fbx`에서 오는 추가 테이크입니다(`CyberArmProfile.V08b.ExtraTakes`, 연출 표 없음 → 쉬는 값, `Assets/DaggerThrow/README.md` 4절).
- 프리팹: Viewmodel 레이어, 그림자 끔, 스킨 메시 `Update When Offscreen` 켬, Animator(루트 모션 끔, AlwaysAnimate), `CyberArmKatanaSockets`, `CyberArmFxPlayer`.

## 4. 발광 (v06과 다른 점)

materials_urp.json·MANIFEST 5절 기준. `CyberArmFxPlayer`의 **glowChannels**(재질별 CyberFX 열과 쉬는 세기)로 적용합니다.

| 재질 | CyberFX 열 | 쉬는 세기 | 재질에 구운 HDR 색(선형) |
|---|---|---|---|
| `M_CA8_GlowBlue` (팔) | `emission_strength` (`CF_GlowBase·2.5 + CF_Glow·6`) | **2.5** | (0.028, 0.198, 1.0) × 2.5 = (0.07, 0.495, 2.5) |
| `M_Katana_Cyber_v01_CA` (칼) | `katana_emission_strength` (v06 식) | 1.5 | 흰색 × 1.5 × `EmissionMask_2K` |

- 재생 중 색 = 쉬는 색 × (표 값 / 쉬는 세기). v06 프리팹은 이전 필드 `glowMaterials`(= `emission_strength`, 쉬는 세기 1.5)를 그대로 씁니다.
- Blender 세기 1 ≈ Unity 0 EV 환산과 엔진 조명 아래 밝기는 눈으로 맞추지 않았습니다(미확인).

## 5. 검사 (`Tools/CyberArm/v08b/…`, 결과 `unity_check/`, 2026-11-17)

| 메뉴 | 결과 |
|---|---|
| `Import Report` | FBX 17개 설정 같음, 클립 19개, 바인딩 안 되는 커브 0 → `import_report.csv` |
| `Check Poses (vs Blender reference)` | 16테이크 전 정수 프레임, 표 없음/표 적용 두 모드: 본 66개 최대 **0.003 mm**, 칼끝 0.006 mm, 카메라 위치 0.001 mm, 카메라 축 0.020°(GuardSlam 표 적용), 손·손가락·소켓·칼 크기 편차 3e-6(늘이기 1.38 포함) → `pose_check_summary.csv`, `pose_check_frames.csv` |

- 기준값: `unity_check/tools/uc_reference.py`(v06 도구 그대로)로 `unity_export_all/CyberArm_v08b_allmotions.blend`를 읽기 전용으로 열어 만든 `unity_check/reference/blender_reference.csv`(45,698행). 실행 전후 `.blend` MD5 같음(`reference/md5_before.txt`, `md5_after.txt`).
  `blender -b --factory-startup --disable-autoexec unity_export_all/CyberArm_v08b_allmotions.blend --python unity_check/tools/uc_reference.py -- <abs>/unity_check/reference/blender_reference.csv`
- 칼이 카메라에 가장 가까운 화면 안 깊이: **0.0844 m (GuardHitHeavy f4, 표 적용)** — v06과 같습니다. 뷰모델 카메라 near 0.01 m 유지 필요.
- 게임 씬 재생 검사(Factory_Map 자동 입력 스모크)는 `docs/Player_Spec.md` 8절.

## 6. 재반입 (개정본 교체)

1. 3D 부서가 `unity_export_all/`을 갱신(같은 파일·본·테이크·재질 이름, events.json 구조).
2. 메뉴 `Tools/CyberArm/v08b/Import From Source` 또는 `CyberArm.EditorTools.CyberArmAssetBuilder.ImportFromSource(CyberArmProfile.V08b, "<폴더 절대경로>")`.
   - 같은 경로에 덮어써 GUID 유지 → 텍스처·재질·임포트 설정·컨트롤러(같은 에셋 재구성)·프리팹을 다시 적용합니다. 씬은 건드리지 않습니다(프리팹 인스턴스라 Factory_Map에 바로 반영).
3. `uc_reference.py`로 기준값을 다시 만들고 `Tools/CyberArm/v08b/Check Poses`.

다른 버전의 팔을 게임 플레이어에 붙이는 방법: `Tutorial/Editor/GameplayRigBuilder.cs`의 `ArmPrefabPath`를 바꾼 뒤 메뉴 `Tools/Tutorial/Replace Player Arms (active scene, keeps everything else)` — 열린 씬의 두 팔만 바꾸고 카메라(컴포넌트 포함)는 새 `CAM_FP_Anim`으로 옮깁니다. 씬의 다른 오브젝트·참조는 바꾸지 않습니다.

## 7. 게임 코드와의 계약

- 상태 이름 = 클립 이름. `PlayerViewmodel`/`PlayerWeapons`가 쓰는 상태: `Katana_Attack3`(3연타·대기 자세), `Katana_Recover_After1/2`, `Katana_GuardEnter/Hold/Exit`, `Katana_GuardHit/HitHeavy/HitLeft`, `Katana_GuardSlam`, `Katana_Dash_In/Loop/Out` + `DashHold`, `Katana_JumpStart/Air/Land`. `Katana_Draw`·`Katana_Sheathe`·전체 `Katana_Dash`는 게임에서 쓰지 않습니다.
- 3연타 분할·판정 프레임은 `Data/events.json`의 `attack3_split`(1타 f0–9 판정 f7.272, 2타 f9–19 판정 f18.294, 3타 f19–45 판정 f29.897, 대기 도착 f43)과 `guard_slam`(판정 f8)을 `PlayerWeapons`의 인스펙터 기본값으로 옮겨 적었습니다. events.json이 바뀌면 `Factory_Map`의 `Player > PlayerWeapons` 값도 같이 고쳐야 합니다(런타임에 읽지 않음).

## 8. 알려진 문제·미확인

1. 발광 세기 환산(Blender 1 ≈ 0 EV)과 재질 밝기를 Blender 렌더와 나란히 비교하지 않았습니다. `M_CA8_BrightMetal`(크롬)은 반사 프로브가 있어야 제대로 보입니다(공장 맵에는 반사 프로브 5개).
2. 대시 운반 자세(`Katana_Dash_Loop`)에서는 팔과 칼이 화면 아래 가장자리에 조금만 보입니다(`unity_check/06_dash.png`). 원본 자세 그대로입니다.
3. 모델 삼각형이 Blender보다 11개 적습니다(3D 부서 보고, 원인 미확인).
4. 테이크 FBX의 정적 기본 자세가 rest 자세입니다(MANIFEST 2절). 클립 커브가 절대값이라 포즈 검사에서 차이 없음(0.003 mm)을 확인했습니다.
5. 사운드: 효과음·재생 이벤트·오디오 버스가 없습니다. 연동 지점 후보는 `docs/Player_Spec.md` 9절.
