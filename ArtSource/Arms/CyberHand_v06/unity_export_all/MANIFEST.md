# CyberArm v06 — 모든 승인 모션 Unity 반입 원본 (MANIFEST)

v06 메시·리그·재질은 그대로다(각인·줄무늬 포함, 형태 변경 없음). 여기에 combo3 3동작과 moves6 v05 13동작을 적용했다. 이 폴더만 보고 반입할 수 있도록 정리했다. Unity에서는 열어 보지 않았다(미확인 항목은 9절).

## 1. 파일

| 경로 | 내용 |
|---|---|
| `CyberArm_v06_allmotions.blend` | 작업 파일. `CyberArm_v06.blend`를 읽기 전용으로 열고 moves6 액션과 칼집 소켓을 더해 새 이름으로 저장했다. 원본 v06 `.blend`는 바뀌지 않았다(8절 해시). |
| `fbx/CyberArm_v06.fbx` | 모델: 게임 메시 6개, 리그 `RArm_Rig`(본 46개), 칼 `Katana_Cyber_v01`, 소켓·FX 빈 노드, 1인칭 카메라. 애니메이션 없음. 6.46 MB |
| `fbx/CyberArm_v06@<테이크>.fbx` × 16 | 테이크 하나씩. 같은 계층에서 메시·칼·카메라만 뺐다. 모든 본을 매 프레임 베이크했다. 0.38–0.51 MB |
| `fx/` | 연출 층 표 98개(4절)와 `fx_tables_combo3.json`, `fx_tables_moves6.json`(원본 설명·축 변환). |
| `textures/` | 텍스처 8장(5절). |
| `events.json` | 칼 부모 전환 프레임, 루프 구간, 테이크↔원본 액션 이름. |
| `materials_urp.json` | 재질 8종의 URP Lit 값. |
| `tools/` | 이 결과를 만든 스크립트(7절 명령). |
| `evidence/` | 검사 결과 JSON, 해시. |

## 2. FBX 구조

**구성: 모델 FBX 1개 + 테이크별 애니메이션 FBX 16개**

Unity의 `model@take` 이름 규칙을 따른다. 고른 이유는 다음과 같다.
- Blender FBX 내보내기는 파일 하나에 테이크 하나를 둘 때 결과가 확실하다. 리그 제약·드라이버 결과와 칼집 입구 움직임을 테이크마다 그대로 굽는다.
- 여러 테이크를 한 파일에 넣는 옵션(`bake_anim_use_all_actions`)은 파일 안의 모든 액션(연출 층·프리셋 포함)을 모든 물체에 붙인다. 그러면 칼집 입구처럼 다른 물체의 움직임이 같은 테이크로 묶이지 않는다.
- 다시 불러온 FBX가 Blender 평가와 같은지 테이크마다 확인했다(8절).

**규약**

| 항목 | 값 |
|---|---|
| 축 | Blender 내보내기 `axis_forward=-Z`, `axis_up=Y` (Unity 기본 Y-up). 본 축 primary Y / secondary X, leaf 본 없음, armature 노드 = Null |
| 단위 | 1 = 1 m (`apply_unit_scale`, `FBX_SCALE_ALL`). Unity Scale Factor 1 기준(미확인) |
| 프레임레이트 | 30 fps. 테이크마다 정수 프레임에 키(`bake_anim_step=1`). 단순화 없음 |
| 테이크 이름 | FBX AnimStack 이름이 `Katana_<동작>`이다. Blender로 다시 불러온 액션 이름은 `RArm_Rig|Katana_<동작>`이다 |
| 리그 | Generic 권장. 손가락·장치 본은 휴머노이드 매핑 대상이 아니다 |
| 메시 | 단단한 부품. 정점마다 본 1개, 가중치 1.0. 블렌드셰이프 없음 |
| 연출 층 | FX 빈 노드는 모든 FBX에서 정지 상태다. 카메라 흔들림·몸 반동은 `fx/` 표로 적용한다(4절) |

**계층** (두 FBX 공통. 모델에만 메시·칼·카메라가 있다)

```
FX_CamBase
└─ FX_CamShake                 ← CamFX 표 적용 (카메라 루트)
   ├─ CAM_FP_Anim              (모델만) 수직 FOV 60°, near 0.01 m, 16:9
   └─ FX_BodyBase              ← 몸 피벗
      └─ FX_Body               ← BodyFX 표 적용
         ├─ RArm_Rig           (armature 노드)
         │  └─ Shoulder_Root.R … 본 46개
         │     └─ … Hand.R / Katana_Socket.R
         │        └─ Katana_HandSlot        (빈 노드, 손 쪽 칼 자리)
         │           └─ Katana_Cyber_v01    (모델만, 로컬 = 단위 행렬)
         ├─ CA6_Elbow / CA6_Fingers / CA6_Forearm / CA6_Hand / CA6_UpperArm / CA6_Wrist (모델만, 스킨 메시)
         └─ M6_ScabbardProxy_Mouth          (칼집 입구, Draw·Sheathe에서 움직임)
            └─ M6_ScabbardSocket
               └─ Katana_ScabbardSlot       (빈 노드, 칼집 쪽 칼 자리)
```

**내보내기용 리그 계층 (원본과 다른 점)**
- 원본 리그는 `ARM_STRETCH`로 `UpperArm.R`·`Forearm.R`·`ForearmTwist_Mid.R`·`ForearmTwist_Wrist.R`를 Y축으로 늘인다. 그 자식들은 크기를 물려받지 않는다(Blender `inherit_scale = NONE`).
- FBX와 Unity는 부모 크기를 늘 물려받는다. 그래서 처음 내보낸 FBX는 늘어난 프레임에서 손·손가락이 찌그러졌다. 다시 불러온 행렬 오차가 최대 0.21이었다(Attack3 f39, 늘이기 1.34).
- 그래서 FBX의 리그에서는 늘어나는 본의 자식 10개를 `Shoulder_Root.R` 아래로 옮겼다.
  - 옮긴 본: `Forearm.R`, `ForearmTwist_Mid.R`, `ForearmTwist_Wrist.R`, `Hand.R`, `MCH_WristAim.R`, `Mech_SleeveA/B/C`, `Mech_ElbowHubF`, `Mech_ElbowHubU`
  - 각 본은 원본 본의 변환을 그대로 복사해 굽는다.
- 본 이름·rest 행렬(차이 1.8e-6)·나머지 계층은 같다. 원본 `.blend`의 리그는 바꾸지 않았다.

## 3. 테이크

| 테이크 (FBX) | 원본 액션 | 프레임 | 키 수 | 길이 (s) | 루프 | 칼 | 칼집 입구 |
|---|---|---|---|---|---|---|---|
| `Katana_Attack3` | `Combo3_Attack3` | 0–45 | 46 | 1.500 | – | 손 | 정지 |
| `Katana_Recover_After1` | `Combo3_Recover_After1` | 0–12 | 13 | 0.400 | – | 손 | 정지 |
| `Katana_Recover_After2` | `Combo3_Recover_After2` | 0–12 | 13 | 0.400 | – | 손 | 정지 |
| `Katana_Dash` | `Katana_Dash` | 0–30 | 31 | 1.000 | **f10–22** | 손 | 정지 |
| `Katana_GuardEnter` | 같음 | 0–11 | 12 | 0.367 | – | 손 | 정지 |
| `Katana_GuardHold` | 같음 | 0–30 | 31 | 1.000 | **f0–30** | 손 | 정지 |
| `Katana_GuardHit` | 같음 | 0–12 | 13 | 0.400 | – | 손 | 정지 |
| `Katana_GuardHitHeavy` | 같음 | 0–20 | 21 | 0.667 | – | 손 | 정지 |
| `Katana_GuardHitLeft` | 같음 | 0–14 | 15 | 0.467 | – | 손 | 정지 |
| `Katana_GuardExit` | 같음 | 0–13 | 14 | 0.433 | – | 손 | 정지 |
| `Katana_GuardSlam` | 같음 | 0–21 | 22 | 0.700 | – | 손 | 정지 |
| `Katana_JumpStart` | 같음 | 0–9 | 10 | 0.300 | – | 손 | 정지 |
| `Katana_JumpAir` | 같음 | 0–20 | 21 | 0.667 | **f0–20** | 손 | 정지 |
| `Katana_JumpLand` | 같음 | 0–9 | 10 | 0.300 | – | 손 | 정지 |
| `Katana_Draw` | 같음 | 0–20 | 21 | 0.667 | – | f0부터 손 (이벤트) | 움직임 (f0–13) |
| `Katana_Sheathe` | 같음 | 0–19 | 20 | 0.633 | – | f19부터 칼집 (이벤트) | 움직임 |

- 루프 구간은 끝 프레임을 포함한다. 출처는 moves6 v05 `events.json`이다.
- combo3 테이크에서는 통풍구 본(`Mech_VentB/C`)이 `FX_Cyber` 값대로 열린다. v06 내보내기와 같다.
- moves6 테이크에서는 `FX_Cyber`가 쉬는 상태다(통풍구 닫힘, 발광 기본값).

## 4. 본·소켓·이벤트·연출 층

**본 46개**
- 원래 손 리그 본 27개: `Shoulder_Root.R`, `UpperArm.R`, `Forearm.R`, `ForearmTwist_Mid.R`, `ForearmTwist_Wrist.R`, `Hand.R`, 손가락 15개(`Index/Middle/Ring/Pinky_1_MCP/2_PIP/3_DIP.R`, `Thumb_1_CMC/2_MCP/3_IP.R`), `Katana_Socket.R`, `MCH_WristAim.R`, `PRESET_Hand.R`, `IK_Hand.R`, `PRESET_ElbowPole.R`, `IK_ElbowPole.R`
- v01 장치 본 19개: `Mech_SleeveA/B/C`, `Mech_VentB/C`, `Mech_Knuckle_I/M/R/P`, `Mech_Tendon_I/M/R/P`, `Mech_ElbowHubU/F`, `Mech_PistonAnchorU/F`, `Mech_PistonBarrel`, `Mech_PistonRod`

Blender에서는 장치 본이 제약(Copy Rotation / Transformation / Damped Track)과 드라이버(통풍구, 단순식)로 움직인다. FBX에는 평범한 키로 구워져 있으므로 Unity에 제약이나 드라이버가 필요 없다.

**칼 부모 전환** (`events.json`)
- 손 소켓 `Katana_HandSlot`과 칼집 소켓 `Katana_ScabbardSlot` 모두 칼 원점 자리에 놓았다.
  - 전환 방법: `Katana_Cyber_v01`를 대상 슬롯의 자식으로 옮긴다(`worldPositionStays=false`, 로컬 위치 0·회전 단위·크기 1).
- `Katana_Draw` f0: 칼집 → 손. 테이크는 이미 손에 든 상태로 시작한다. moves6에서는 f<0에서만 칼집에 있다.
- `Katana_Sheathe` f19: 손 → 칼집. moves6의 Child Of 영향값이 f18에서 f19 사이에 바뀐다.
- 칼집 메시는 없다(사용자 결정). 칼집 위치는 `M6_ScabbardSocket`이 준다.

**연출 층 표** (`fx/`)
- 정수 프레임 표와 0.25 프레임 표(`_q`)가 있다. 형식은 원본 그대로 복사했다.

| 파일 | 열 | 적용 대상 |
|---|---|---|
| `<액션>_CamFX(_q).csv` | combo3: `frame, pitch_deg, yaw_deg, roll_deg, blender_rx_rad, blender_ry_rad, blender_rz_rad`<br>moves6: `frame, pitch_deg, yaw_deg, roll_deg, z_m` | `FX_CamShake` (카메라 루트). 원본 설명: Unity 카메라 루트 `localEulerAngles = (-pitch, yaw, -roll)`, `localPosition.y = z_m` |
| `<액션>_BodyFX(_q).csv` | `frame, rx_deg, ry_deg, rz_deg, x_m, y_m, z_m` (Blender 축) | `FX_Body`, 피벗 `FX_BodyBase`. Unity 위치 = (x, z, y), Blender X/Y/Z 회전 → Unity X/Z/Y 회전, 부호 반대 |
| `<액션>_CyberFX(_q).csv` | `frame, CF_VentOpen, CF_Glow, emission_strength, ARM_STRETCH` | 발광 세기 = `emission_strength`. combo3는 v06 `unity_export`에서 복사했다. moves6는 이번에 같은 열로 썼다(쉬는 값 1.5, 늘이기는 키 값) |

- 파일 이름의 액션은 원본 액션 이름이다(combo3는 `Combo3_*`). 테이크 이름과의 대응은 `events.json`의 `take_names`에 있다.
- 표와 `.blend` 안 연출 층을 비교했다. 32개 표 모두 차이가 5e-7 이하다(`evidence/export_log.json`의 `fx_tables_vs_file`).

## 5. 재질 (`materials_urp.json`) · 텍스처 (`textures/`)

**URP Lit 값** (색은 선형 값)

| 재질 | 기본색 | Metallic | Smoothness | 노멀 | 발광 |
|---|---|---|---|---|---|
| `M_CA6_SatinLight` | 0.13, 0.13, 0.1351 | 1 | 0.65 | `CA6_Normal_4096` | – |
| `M_CA6_Gunmetal` | 0.05, 0.0517, 0.0558 | 1 | 0.72 | 〃 | – |
| `M_CA6_CoreBlack` | 0.018, 0.018, 0.0196 | 1 | 0.48 | 〃 | – |
| `M_CA6_Teal` | 0.02, 0.35, 0.33 | 0 | 0.75 | 〃 | 색 0.05, 0.95, 0.85 × 세기 `CF_GlowBase·1.5 + CF_Glow·6` (쉴 때 1.5) |
| `M_CA6_Cavity` | 0.008, 0.0082, 0.009 | 1 | 0.38 | 〃 | – |
| `M_CA6_EdgeLight` | 0.3, 0.3, 0.31 | 1 | 0.70 | 〃 | – |
| `M_CA6_BrightMetal` | 0.55, 0.55, 0.56 | 1 | 0.78 | 〃 | – |
| `M_Katana_Cyber_v01_CA` (칼) | `Katana_Cyber_v01_BaseColor_4K` | `MetallicSmoothness_4K` | 〃 (A) | `Katana_Cyber_v01_Normal_4K` | `EmissionMask_2K` × 같은 세기 식 |

- v06 재질 7종은 `CA6_*` 메시 6개가 모두 쓴다(메시마다 재질 슬롯 7개).
- `CA6_Normal_4096.png`: 접선 공간, OpenGL +Y. Normal map으로 가져온다.
- 칼 원본 텍스처는 `.blend`에 묶여 있었다. 여기서 PNG로 꺼냈다.
  - `Katana_Cyber_v01_ORM_4K`: R 차폐, G 거칠기, B 금속.
  - URP용으로 두 장을 새로 만들었다: `Katana_Cyber_v01_MetallicSmoothness_4K`(R 금속, A = 1 − 거칠기), `Katana_Cyber_v01_Occlusion_4K`.
- 칼 발광은 Blender에서 텍스처가 아니라 칼 물체 공간 Z의 두 띠다(0.0466–0.0490 m, −0.1815 – −0.1790 m, 색 0, 0.85, 0.72).
  - 이를 UV0에 구워 `Katana_Cyber_v01_EmissionMask_2K.png`(sRGB)로 만들었다. 밝은 텍셀 17,221개.
- 세기: Blender 세기 1 ≈ Unity 강도 0 EV로 잡았다. 눈으로 맞출 것(미확인).

## 6. 리그 호환 (moves6 → v06)

v06 `RArm_Rig`와 moves6 v05의 `RArm_Rig`를 비교했다(`evidence/build_allmotions.json`의 `rig_compat`).

| 항목 | 결과 |
|---|---|
| 본 이름 | moves6 27개가 v06에 모두 있다. v06에만 장치 본 19개가 더 있다 |
| rest 행렬 | 최대 차이 0.0 |
| 부모·크기 상속·연결 | 차이 없음 |
| 본 제약 | 공통 본 27개 모두 같다 |
| 물체 제약 | 같다 (ACTION 5개) |
| 드라이버 | v06에만 2개 더 있다(`Mech_VentB/C` 회전, 단순식). 나머지는 같다 |
| 커스텀 속성 | moves6에만 있는 것 없음 |
| 포즈 재생 | moves6 13동작 925샘플(0.25 프레임)에서 v06 리그 공통 본의 포즈 행렬 차이 최대 0.0 |
| FX·카메라 쉬는 위치 | `RArm_Rig`, `FX_*`, `CAM_FP_Anim` 월드 행렬 차이 0.0. 칼집 입구·소켓 1.2e-7 |
| 칼 손 위치 | v06의 `Katana_Socket.R` 부모 위치와 moves6 Child Of 손 위치의 차이 1.1e-7 |

**결론:** 리타깃이 필요 없다. moves6 액션을 v06 리그에 그대로 붙였다.

## 7. 다시 만들기

```
B="blender -b --factory-startup --disable-autoexec"
$B <ArtSource>/Anim/Katana/moves6/Moves6_anim_v05.blend --python tools/ua_m6_sample.py -- <abs>/evidence/m6_samples.json
$B ../CyberArm_v06.blend --python tools/ua_build.py -- <moves6 blend> <abs>/evidence/m6_samples.json <abs>/CyberArm_v06_allmotions.blend <abs>/evidence/build_allmotions.json
$B CyberArm_v06_allmotions.blend --python tools/ua_check.py -- <abs>/evidence/check_allmotions.json 0.25 <abs>/evidence/m6_samples.json
$B CyberArm_v06_allmotions.blend --python tools/ua_export.py -- <abs 이 폴더>
$B CyberArm_v06_allmotions.blend --python tools/ua_katana_textures.py -- <abs>/textures
$B CyberArm_v06_allmotions.blend --python tools/ua_reopen.py -- A.json   (--enable-autoexec 로 B.json; python tools/ua_reopen.py --compare A.json B.json)
blender -b --factory-startup --python tools/ua_fbx_check.py -- <abs>/evidence/fbx_check.json --ref A.json events.json fbx/*.fbx
```

## 8. 검사 결과

**칼 교차·관통** (`evidence/check_allmotions.json`, 0.25 프레임, 16동작 1,204샘플, v06 검사와 같은 판정)

| 동작 | 샘플 | 칼 교차 | 관통 위반 샘플 | 위반 부품 쌍 |
|---|---|---|---|---|
| combo3 3동작 | 279 | 0 | **0** | – |
| Dash | 121 | 0 | **15** | f1.5–2, f23.5–26: `PL_ShellA`·`FA_A` ↔ `PL_UpperLames`, `FA_A` ↔ `UpperArm`, `Piston_Barrel` ↔ `Piston_Rod` |
| GuardHitHeavy | 81 | 0 | **53** | f0.75–: 같은 팔꿈치 쌍 + `PL_ShellA` ↔ `UpperArm` |
| GuardHitLeft | 57 | 0 | **8** | f3.75–5.25: `PL_ShellA`·`FA_A` ↔ `PL_UpperLames` |
| GuardSlam | 85 | 0 | **6** | f1.75–5.5: `PL_Thumb_3` ↔ `Pin_Middle_DIP`·`PinCap_Middle_DIP`. f18.75–19.5: `PL_Index_3` ↔ `Thumb_3` |
| 나머지 9동작 | 581 | 0 | 0 | – |

- 칼 교차는 전체 0이다. 칼은 moves6 위치에 두고 검사했다(Sheathe f19부터는 칼집).
- 칼–장치 최소 거리:
  - 0.6 mm (대부분 동작)
  - 0.55 mm (GuardSlam, `PL_Index_1`)
- 쥠 접촉(Attack3 f0, combo3 검사):
  - 1 mm 이내 184.9 mm², 3 mm 이내 3,050.9 mm²
  - f15: 6.9 / 580.6 mm²
  - v06 원본 검사와 같다.
- **위반 원인:** 팔꿈치 쪽 위반은 moves6이 팔꿈치를 combo3보다 더 깊게 굽혀서 생긴다.
  - 위반 프레임의 위팔–아래팔 각: Dash 100°, GuardHitLeft 94.5°, GuardHitHeavy 최대 115.6°
  - 팔꿈치 피스톤 길이: 최소 69.8 mm (combo3 최소 90.6 mm)
  - 손가락 쪽 위반(GuardSlam)은 엄지 판과 중지 끝마디 핀이 겹치는 것이다.
- v06 형태를 바꾸지 말라는 결정에 따라 고치지 않았다. 반입 전 판단이 필요하다(9절).

**FBX 다시 불러오기** (`evidence/fbx_check.json`, Blender FBX 가져오기)
- 파일 17개 모두 불러왔다.
  - 테이크 FBX마다 AnimStack 1개, 본 46개, 46개 본 모두 키 있음.
  - 키 수는 3절 키 수와 같다. Blender 가져오기는 1프레임부터 놓는다.
  - 장치 본 키가 움직인다(예: Attack3 15개, GuardSlam 15개, GuardHold 2개).
  - Draw·Sheathe는 칼집 입구 키가 움직인다(최대 0.247). 나머지 테이크에서는 정지다.
- **Blender 평가와 비교:** 매 정수 프레임에서 모든 본의 아마추어 공간 포즈 행렬 차이를 쟀다.
  - 16개 테이크 최대 3.2e-5
  - 칼집 소켓(리그 기준) 최대 9.9e-7
- 같은 내보내기를 두 번 돌려도 결과가 같았다(최대 3.18e-5).
- 처음 시도에서는 Recover_After1에서 0.11의 오차가 났다. 내보낼 때 현재 프레임이 늘어난 포즈(늘이기 1.15)여서 정적 노드 변환이 찌그러졌기 때문이다. 이제는 각 테이크를 늘어나지 않은 첫 프레임에서 내보낸다(`export_log.json`의 `static_frame`).
- 모델 FBX의 계층(2절)과 칼 부모 `Katana_HandSlot`를 확인했다.
  - 다시 불러온 삼각형 수는 메시 6개 합 109,111개, 칼 22,116개다.
  - Blender 원본은 메시 6개 합 109,123개다. 가져오기에서 12개가 줄었다. 원인은 확인하지 않았다(퇴화 면으로 추정).

**다시 열기**
- `--disable-autoexec`와 `--enable-autoexec`로 각각 열어 16동작의 모든 정수 프레임을 평가했다(`evidence/reopen_compare.json`).
  - 모든 본 행렬·칼집 소켓·FX 값 차이 0.0
  - autoexec 실패 없음
  - Python이 필요한 드라이버 0개
  - 30 fps

**기존 파일 해시** (`evidence/hashes_before.txt` / `hashes_after.txt`)
- 대상: `CyberHand_v06` 폴더의 기존 파일 235개 + `Moves6_anim_v05.blend`, 합 236개.
- 236개 모두 같다.
- combo3·moves6 연출 표는 읽어서 복사만 했다.

## 9. 미확인·남은 문제

1. **Unity 반입·재생은 하지 않았다.** 다음은 모두 미확인이다.
   - Unity 클립 이름·축·크기
   - Generic 아바타 공유
   - `@` 규칙에 따른 클립 연결
   - 연출 표의 Unity 축 대응(원본 설명 그대로 옮김)
   - 발광 세기 환산
2. **moves6 4동작의 관통 82샘플**(8절).
   - Dash·GuardHitHeavy·GuardHitLeft는 팔꿈치 깊은 굽힘, GuardSlam은 엄지–중지 핀이다.
   - 1인칭 화면에 보이는지는 확인하지 않았다.
   - 고치려면 v06 형태(팔꿈치 판·피스톤 길이, 엄지 판)를 바꾸거나 동작의 팔꿈치 굽힘을 줄여야 한다.
3. **내보내기용 리그 계층이 원본과 다르다.** 늘어나는 본의 자식 10개를 `Shoulder_Root.R` 아래로 옮겼다(2절). 원본 계층을 그대로 쓰면 늘이기 프레임에서 손이 찌그러진다.
4. **GuardHitHeavy f4에서 검 정점이 카메라에서 0.084 m까지 온다**(moves6 v05 보고). Unity near clip이 이보다 크면 잘린다.
5. `CyberArm_v06_allmotions.blend`는 압축하지 않고 저장해서 101 MB다.
6. 다시 불러온 메시 삼각형이 12개 적다. 원인은 확인하지 않았다(8절).
