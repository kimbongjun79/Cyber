# CyberArm v08b — 모든 승인 모션 Unity 반입 원본 (MANIFEST)

v08b 메시·리그·재질·헬퍼 본은 그대로다(근육형 상판·트러스·유압 실린더·회색 금속 + 푸른 발광, 형태 변경 없음). 여기에 combo3 3동작과 moves6 v05 13동작을 적용했다. v06 `unity_export_all`과 같은 방식·같은 테이크 이름·같은 계층으로 만들었다. 이 폴더만 보고 반입할 수 있도록 정리했다. Unity에서는 열어 보지 않았다(미확인 항목은 10절).

## 1. 파일

| 경로 | 내용 |
|---|---|
| `CyberArm_v08b_allmotions.blend` | 작업 파일. `CyberArm_v08b.blend`를 읽기 전용으로 열고 칼집 층 액션 4개와 칼집·칼 소켓을 더해 새 이름으로 저장했다. 원본 v08b `.blend`는 바뀌지 않았다(9절 해시). |
| `fbx/CyberArm_v08b.fbx` | 모델: 게임 메시 6개(`CA8_*`), 리그 `RArm_Rig`(본 66개), 칼 `Katana_Cyber_v01`, 소켓·FX 빈 노드, 1인칭 카메라. 애니메이션 없음. 5.39 MB |
| `fbx/CyberArm_v08b@<테이크>.fbx` × 16 | 테이크 하나씩. 같은 계층에서 메시·칼·카메라만 뺐다. 모든 본(헬퍼 본 포함)을 매 프레임 베이크했다. 0.51–0.69 MB |
| `fx/` | 연출 층 표 96개(5절)와 `fx_tables_combo3.json`, `fx_tables_moves6.json`(원본 설명·축 변환). |
| `textures/` | 텍스처 7장(6절). |
| `events.json` | 칼 부모 전환 프레임, 루프 구간, 테이크↔원본 액션 이름, **Attack3 3타 분할**, 복귀 이음, GuardSlam 임팩트, 가드 피격 3종 길이(4절). |
| `materials_urp.json` | 재질 8종의 URP Lit 값(v08b 재질 7종 + 칼). |
| `tools/` | 이 결과를 만든 스크립트(8절 명령). |
| `evidence/` | 검사 결과 JSON, 로그, 해시. |

## 2. FBX 구조

**구성: 모델 FBX 1개 + 테이크별 애니메이션 FBX 16개** (v06과 같음)

Unity의 `model@take` 이름 규칙을 따른다. 고른 이유는 v06과 같다.
- Blender FBX 내보내기는 파일 하나에 테이크 하나를 둘 때 결과가 확실하다. 리그 제약·드라이버 결과(헬퍼 본 포함)와 칼집 입구 움직임을 테이크마다 그대로 굽는다.
- `bake_anim_use_all_actions`는 파일 안의 모든 액션을 모든 물체에 붙이므로 쓰지 않았다.
- 다시 불러온 FBX가 Blender 평가와 같은지 테이크마다 확인했다(9절).

**규약**

| 항목 | 값 |
|---|---|
| 축 | Blender 내보내기 `axis_forward=-Z`, `axis_up=Y` (Unity 기본 Y-up). 본 축 primary Y / secondary X, leaf 본 없음, armature 노드 = Null |
| 단위 | 1 = 1 m (`apply_unit_scale`, `FBX_SCALE_ALL`). Unity Scale Factor 1 기준(미확인) |
| 프레임레이트 | 30 fps. 테이크마다 정수 프레임에 키(`bake_anim_step=1`). 단순화 없음 |
| 테이크 이름 | FBX AnimStack 이름이 `Katana_<동작>`이다(v06과 16개 모두 같음, `evidence/path_compare_v06_v08b.json`). Blender로 다시 불러온 액션 이름은 `RArm_Rig|Katana_<동작>`이다 |
| 리그 | Generic 권장. 손가락·장치·헬퍼 본은 휴머노이드 매핑 대상이 아니다 |
| 메시 | 단단한 부품. 정점마다 본 1개, 가중치 1.0(6개 메시 모두 최대 영향 본 1개). 블렌드셰이프 없음 |
| 연출 층 | FX 빈 노드는 모든 FBX에서 정지 상태다. 카메라 흔들림·몸 반동·발광 세기는 `fx/` 표로 적용한다(5절) |

**계층** (두 FBX 공통. 모델에만 메시·칼·카메라가 있다. v06과 같은 모양, 메시 이름만 `CA8_*`)

```
FX_CamBase
└─ FX_CamShake                 ← CamFX 표 적용 (카메라 루트)
   ├─ CAM_FP_Anim              (모델만) 수직 FOV 60°, near 0.01 m, 16:9
   └─ FX_BodyBase              ← 몸 피벗
      └─ FX_Body               ← BodyFX 표 적용
         ├─ RArm_Rig           (armature 노드)
         │  └─ Shoulder_Root.R … 본 66개
         │     └─ … Hand.R / Katana_Socket.R
         │        └─ Katana_HandSlot        (빈 노드, 손 쪽 칼 자리)
         │           └─ Katana_Cyber_v01    (모델만, 로컬 = 단위 행렬)
         ├─ CA8_Elbow / CA8_Fingers / CA8_Forearm / CA8_Hand / CA8_UpperArm / CA8_Wrist (모델만, 스킨 메시)
         └─ M6_ScabbardProxy_Mouth          (칼집 입구, Draw·Sheathe에서 움직임)
            └─ M6_ScabbardSocket
               └─ Katana_ScabbardSlot       (빈 노드, 칼집 쪽 칼 자리)
```

**v06과 같은 경로:** 모델 FBX를 둘 다 다시 불러와 노드·본 경로를 비교했다. 공통 57개(빈 노드·카메라·칼·본 46개)의 경로 차이 0. v08b에만 메시 6개(`CA8_*`)와 헬퍼 본 20개가 있다. v06에만 있는 것은 메시 `CA6_*` 6개다.

**내보내기용 리그 계층 (원본과 다른 점)** — v06 MANIFEST 2절과 같은 방식
- 원본 리그는 `ARM_STRETCH`로 `UpperArm.R`·`Forearm.R`·`ForearmTwist_Mid.R`·`ForearmTwist_Wrist.R`를 Y축으로 늘인다(16동작 최대 1.38). 그 자식들은 크기를 물려받지 않는다(Blender `inherit_scale = NONE`).
- FBX와 Unity는 부모 크기를 늘 물려받는다. 그래서 FBX의 리그에서는 크기가 바뀌는 본의 자식을 `Shoulder_Root.R` 아래로 옮겼다.
  - 크기가 바뀌는 본은 16동작 0.25 프레임 전수에서 쟀다(`export_log.json`의 `scaled_bones_max_dev`): 늘이기 4개 + Stretch To 헬퍼 4개(`Mech_Ana_Bic` 0.40, `Mech_Ana_TriS` 0.28, `Mech_Ana_H_0`·`H_1` 0.67).
  - 옮긴 본(10개, v06과 같은 목록): `Forearm.R`, `ForearmTwist_Mid.R`, `ForearmTwist_Wrist.R`, `Hand.R`, `MCH_WristAim.R`, `Mech_SleeveA/B/C`, `Mech_ElbowHubF`, `Mech_ElbowHubU`
  - Stretch To 헬퍼 4개는 자식이 없어 옮길 것이 없다(옮긴 뒤 "크기가 바뀌면서 자식이 있는 본" 0개).
  - 각 본은 원본 본의 변환을 그대로 복사해 굽는다(Copy Transforms). 내보내기 리그와 원본 리그의 차이: 16테이크 모든 정수 프레임 최대 1.2e-7.
- 본 이름·rest 행렬(차이 2.3e-6)·나머지 계층은 같다. 원본 `.blend`의 리그는 바꾸지 않았다.

**테이크 FBX의 기본(정적) 자세 — v06과 다른 점 1개**
- FBX 내보내기는 내보낼 때의 현재 프레임으로 노드 기본값을 쓴다. v06은 테이크에서 팔이 늘어나지 않은 첫 프레임을 썼다.
- v08b는 Stretch To 헬퍼 본이 테이크 안에서 크기 1이 되는 프레임이 없다(예: GuardExit f0 `Mech_Ana_Bic` Y 0.816). 처음 내보낸 FBX를 다시 불러오니 크기 키가 그 기본값으로 나눠져 포즈 오차가 최대 0.21이었다.
- 그래서 기본 자세를 **rest 자세**로 했다. 내보내기 리그의 Copy Transforms 영향값을 f0−1에 0, f0부터 1(CONSTANT)로 키를 넣고 f0−1에서 내보냈다. 굽는 구간 f0–f1은 영향값 1이라 차이가 없다(같은 1.2e-7). 키는 내보낸 뒤 지웠다.
- 결과: 다시 불러온 포즈 오차 최대 3.9e-5(9절).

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

- 프레임·키 수·길이·루프는 v06과 같다. 루프 구간은 끝 프레임을 포함한다(moves6 v05 `events.json`).
- **승인 키 그대로:** v08b 파일에 이미 들어 있던 moves6 액션 39개(팔 13 + `_CamFX`/`_BodyFX` 26)를 moves6 v05 원본과 키 하나하나 비교했다. 값 차이 0.0, 보간·핸들 차이 0(`build_allmotions.json`의 `v08b_vs_moves6_keys`). combo3 액션은 v08b에 있던 그대로 썼다(포즈 재생 차이는 9절).
- combo3 테이크에서는 통풍구 본(`Mech_VentB/C`)이 `FX_Cyber` 값대로 열린다. moves6 테이크에서는 `FX_Cyber`가 쉬는 상태다(통풍구 닫힘). v06 내보내기와 같다.
- **헬퍼 본 베이크:** 다시 불러온 테이크에서 키가 움직이는 `Mech_*` 본 수 — Attack3·Recover 33개, GuardSlam 31개, 나머지 19–22개. 유압 실린더(`Mech_Ana_PA_0/PB_0/PM_0/PR_0/PC_0`), 호스(`Mech_Ana_H_0/H_1`), 이두·삼두(`Mech_Ana_Bic/TriS/TriD/TriP`), 팔꿈치 피스톤, 슬리브 A/B/C는 16테이크 모두에서 움직인다(`fbx_check.json`의 `mech_changing`).

## 4. 이벤트 (`events.json`)

### 4.1 Attack3 3타 분할 (`attack3_split`)

근거: `CyberArm_v08b.blend` 장면 마커(= `Combo3_anim_v04.blend` 마커, 승인 키포즈 P번호). 마커는 정수 프레임에 있고 정확한 키 시각은 마커 이름에 있다(예: `P03_f7.272`). 실행 구간은 combo3 `ANIM_REPORT_v04.md` 표 1-1, 포즈 이름은 `KEYPOSES_REPORT_v10.md` 3절이다. 칼끝 속도는 이 파일에서 잰 값이다(리그 공간, 0.25 f, 칼끝 = 칼 원점에서 가장 먼 정점).

| 타 | 구간 (Attack3 프레임) | 준비·정지 | 베기 실행 | **임팩트 (베기 판정)** | 접촉 구간 | 측정 칼끝 최고 속도 | 구간 끝 → 콤보 중단 시 |
|---|---|---|---|---|---|---|---|
| 1타 | **f0 (P00 대기) – f9 (P05 1타 끝)** | 예비 P01 f3, 거상 P02 f5 | P02 f5 → P05 f9 | **P03 f7.272** (이벤트 f7, 0.242 s) — "1타 베기 (접촉 무렵)" | P03 f7.272 → P04 f8.191 ("1타 베기 통과") | f7.875, 1517 mm/f (접촉 구간 안) | 마커 `BRANCH_1hit_to_Recover_After1` f9 → `Katana_Recover_After1` f0 |
| 2타 | **f9 (P05) – f19 (P10 2타 끝)** | H05 f9–14 정지 | H05 f14 → P10 f19 | **P09 f18.294** (이벤트 f18, 0.610 s) — "2타 베기 (접촉 무렵)" | P08 f17.559 ("2타 베기 시작") → P09 f18.294 | f16.625, 1752 mm/f (P06b f16.506–P07 f16.832 사이, 베기 시작 P08 전) | 마커 `BRANCH_2hit_to_Recover_After2` f19 → `Katana_Recover_After2` f0 |
| 3타 | **f19 (P10) – f45 (H19)** | H10 f19–23 정지, 연결 P11 f23.958 · P11b f25.415 | P12 f28 → P15 f31 | **P13 f29.897** (이벤트 f30, 0.997 s) — "3타 베기 (칼날 전방 통과)" | P13 f29.897 → P14 f30.026 | f29.875, 1595 mm/f (= 임팩트) | H15 f38 → 복귀 P16–P18 → 대기 P19 f43, 끝 H19 f45 |

- **3타 임팩트를 P13으로 둔 근거:** 3타 접촉 포즈는 P13(f29)·P14(f30)이다(combo3 `KEYPOSES_REPORT_v07.md`: "접촉 포즈 P03(f7)·P09(f17)·P13(f29)·P14(f30)"). 그중 첫 접촉 포즈 P13이 측정 칼끝 최고 속도 시점(f29.875)과 겹친다.
- **2타:** 임팩트는 이름 기준 P09다. 측정 최고 속도는 그보다 앞(f16.6, 1→2 연결과 2타 준비 사이)에 있다. 판정 프레임을 속도로 정하고 싶으면 이 값을 쓴다. 임팩트 시 칼끝 속도는 640 mm/f다.
- **이벤트 프레임**은 키 시각을 반올림한 정수 프레임이다(AnimationEvent용).

**복귀 이음 (`recover_joins`)** — 이 파일에서 모든 본의 포즈를 비교했다.

| 복귀 테이크 | 이어 붙는 Attack3 프레임 | 포즈 | 이음 차이 (손 소켓 / 손 회전 / 칼끝 / 전 본 행렬) | 이음 뒤 1.5 f 안 최대 |
|---|---|---|---|---|
| `Katana_Recover_After1` f0 | **f9** (`BRANCH_1hit…`, P05) | 1타 끝 | 0 mm / 0° / 0 mm / 0.0 | 0.72 mm / 0.60° |
| `Katana_Recover_After2` f0 | **f19** (`BRANCH_2hit…`, P10) | 2타 끝 | 0 mm / 0° / 0 mm / 0.0 | 3.32 mm / 2.32° |

- 이음 뒤 차이는 두 클립이 각자의 오버슈트를 갖기 때문이다(combo3 v04: 복귀는 "1타/2타와 같은 크기·시점"의 오버슈트로 시작).
- **대기 자세:** Attack3 f0 = Attack3 f45 = Recover_After1 f12 = Recover_After2 f12. 모든 본 행렬 차이 0.0(`idle_pose_checks`).

### 4.2 가드·강공격

| 항목 | 값 | 근거 |
|---|---|---|
| `Katana_GuardSlam` 임팩트 | **S4 f8** (0.267 s). 시작 GHOLD f0(= GuardHold f0, 차이 0.0), 예비 SA f5, 끝 S5 f10, 대기 IDLE f21 | moves6 `ANIM_REPORT_v01.md` 3절 "임팩트 S4 f8 → 제동 → 오버슈트·반동 f10.4–12.2", 오버슈트 기준 키 `Kp = S4`(`m6a_design.json`). v02–v05에서 S4는 f8 그대로(v02는 S3만 f7 → f6.5) |
| GuardSlam 측정 칼끝 속도 | S2–S4 최고 f7.375 817 mm/f, 전체 최고 SA→S2 f5.625 1781 mm/f | 이 파일 측정 |
| `Katana_GuardHit` (A) | 0–12, 13키, **0.400 s** | 마커 GHOLD 0 · Hh1 2 · Hh2 5 · Hh3 9 · GHOLD 12 |
| `Katana_GuardHitHeavy` (B) | 0–20, 21키, **0.667 s** | GHOLD 0 · B1 2 · B2 4 · B3 8 · B4 12 · B5 16 · GHOLD 20 |
| `Katana_GuardHitLeft` (C) | 0–14, 15키, **0.467 s** | GHOLD 0 · C1 2 · C2 5 · C3 9 · GHOLD 14 |

- 피격 3종 모두 시작·끝 포즈 = GuardHold f0 (모든 본 차이 0.0). GuardEnter 끝·GuardExit 시작·GuardSlam 시작도 GuardHold f0과 같다(`guard_hits.links`).

### 4.3 칼 부모 전환·루프 (v06과 같음)

- 손 소켓 `Katana_HandSlot`과 칼집 소켓 `Katana_ScabbardSlot` 모두 칼 원점 자리에 놓았다. 전환은 `Katana_Cyber_v01`를 대상 슬롯의 자식으로 옮긴다(`worldPositionStays=false`, 로컬 위치 0·회전 단위·크기 1).
- `Katana_Draw` f0: 칼집 → 손. `Katana_Sheathe` f19: 손 → 칼집.
- 손 소켓 위치: v08b `Katana_Socket.R` 기준 칼 위치와 moves6 Child Of 손 위치 차이 1.2e-7. 칼집 소켓 쉬는 위치 차이 1.2e-7.
- 루프: Dash f10–22, GuardHold f0–30, JumpAir f0–20.
- 칼집 메시는 없다(사용자 결정).

## 5. 본·연출 층

**본 66개**
- 원래 손 리그 본 27개, v01 장치 본 19개: v06과 같다(v06 MANIFEST 4절).
- v07/v08b 헬퍼 본 20개: `Mech_Ana_HT_I/M/R/P`(손 힘줄), `Mech_Ana_PA_0`·`PB_0`·`PM_0`·`PR_0`·`PC_0`(유압 실린더 캐리지·배럴·중간단·로드), `Mech_Ana_H_0/H_1`·`HT0/HT1`(호스·대상), `Mech_Ana_Bic`, `Mech_Ana_PistonMid`, `Mech_Ana_TriUT/TriFT/TriP/TriD/TriS`(이두·삼두·팔꿈치 3단).
- Blender에서는 제약(Copy Rotation / Transformation / Damped Track / Copy Location / Stretch To)과 드라이버(통풍구·발광, 단순식)로 움직인다. FBX에는 평범한 키로 구워져 있으므로 Unity에 제약이나 드라이버가 필요 없다.

**연출 층 표** (`fx/`, 96개 + 설명 JSON 2개)

| 파일 | 열 | 적용 대상 | 출처 |
|---|---|---|---|
| `<액션>_CamFX(_q).csv` × 32 | combo3: `frame, pitch_deg, yaw_deg, roll_deg, blender_rx_rad, blender_ry_rad, blender_rz_rad`<br>moves6: `frame, pitch_deg, yaw_deg, roll_deg, z_m` | `FX_CamShake` | 원본 그대로 복사 (combo3 `anim_v04/unity_export`, moves6 `anim_v05/unity_export`) |
| `<액션>_BodyFX(_q).csv` × 32 | `frame, rx_deg, ry_deg, rz_deg, x_m, y_m, z_m` (Blender 축) | `FX_Body`, 피벗 `FX_BodyBase` | 원본 그대로 복사 |
| `<액션>_CyberFX(_q).csv` × 32 | `frame, CF_VentOpen, CF_Glow, emission_strength, ARM_STRETCH, katana_emission_strength` | 팔 발광 `M_CA8_GlowBlue` = `emission_strength`, 칼 발광 = `katana_emission_strength` | **이 파일에서 16테이크 모두 새로 씀** |

- 축 변환은 원본 설명 그대로다(v06 MANIFEST 4절, `fx_tables_*.json`).
- **v06과 다른 점:** `emission_strength`는 v08b 팔 발광 드라이버 `CF_GlowBase·2.5 + CF_Glow·6`이다(쉬는 값 **2.5**, Attack3 최대 8.49). v06의 1.5 기준이 아니다. 칼 발광은 v06 식 `CF_GlowBase·1.5 + CF_Glow·6`(쉬는 값 1.5, Attack3 최대 7.49)을 새 열 `katana_emission_strength`에 넣었다. **Unity `CyberArmFxPlayer`의 "쉬는 색 × (세기 / 1.5)"는 팔 재질에서 "/ 2.5"로 바꿔야 한다.**
- combo3 CyberFX 표의 `CF_VentOpen`·`CF_Glow`·`ARM_STRETCH`는 v06 표와 차이 0.0이다.
- CamFX·BodyFX 표 32개와 `.blend` 안 연출 층 비교: 차이 5e-7 이하(`export_log.json`의 `fx_tables_vs_file`).

## 6. 재질 (`materials_urp.json`) · 텍스처 (`textures/`)

**URP Lit 값** (색은 선형 값, Smoothness = 1 − 거칠기)

| 재질 | 기본색 | Metallic | Smoothness | 노멀 | 발광 |
|---|---|---|---|---|---|
| `M_CA8_SatinLight` | 0.30, 0.30, 0.31 | 1 | 0.64 | `CA8_Normal_4096` | – |
| `M_CA8_Gunmetal` | 0.11, 0.113, 0.12 | 1 | 0.70 | 〃 | – |
| `M_CA8_CoreBlack` | 0.03, 0.03, 0.033 | 1 | 0.50 | 〃 | – |
| `M_CA8_GlowBlue` | 0.012, 0.045, 0.22 | 0 | 0.75 | 〃 | **색 0.028, 0.198, 1.0 (sRGB #2F7BFF) × 세기 `CF_GlowBase·2.5 + CF_Glow·6` (쉴 때 2.5 → HDR 0.07, 0.495, 2.5)** |
| `M_CA8_Cavity` | 0.012, 0.012, 0.013 | 1 | 0.38 | 〃 | – |
| `M_CA8_EdgeLight` | 0.50, 0.50, 0.51 | 1 | 0.72 | 〃 | – |
| `M_CA8_BrightMetal` | 0.80, 0.80, 0.81 | 1 | 0.82 | 〃 | – (크롬, 반사 프로브 필요) |
| `M_Katana_Cyber_v01_CA` (칼) | `Katana_Cyber_v01_BaseColor_4K` | `MetallicSmoothness_4K` | 〃 (A) | `Katana_Cyber_v01_Normal_4K` | `EmissionMask_2K` × 세기 `CF_GlowBase·1.5 + CF_Glow·6` (v06과 같음) |

- v08b 재질 7종은 `CA8_*` 메시 6개가 모두 쓴다(메시마다 재질 슬롯 7개, 같은 순서).
- `CA8_Normal_4096.png`: v08b `textures/`에서 복사(바이트 같음). 접선 공간, OpenGL +Y, Non-Color. Normal map으로 가져온다.
- 칼 텍스처 6장(`BaseColor`, `Normal`, `ORM`, `MetallicSmoothness`, `Occlusion`, `EmissionMask_2K`)은 v06과 같은 방법으로 만들었고 v06 파일과 바이트가 같다. `EmissionMask_2K` 밝은 텍셀 17,221개(v06과 같음).
- 세기: Blender 세기 1 ≈ Unity 강도 0 EV로 잡았다. 눈으로 맞출 것(미확인).

## 7. 리그 호환 (moves6 → v08b)

v08b `RArm_Rig`와 moves6 v05의 `RArm_Rig`를 비교했다(`evidence/build_allmotions.json`의 `rig_compat`).

| 항목 | 결과 |
|---|---|
| 본 이름 | moves6 27개가 v08b에 모두 있다. v08b에만 39개(장치 19 + 헬퍼 20) |
| rest 행렬 | 최대 차이 0.0 |
| 부모·크기 상속·연결 | 차이 없음 |
| 본 제약 | 공통 본 27개 모두 같다 |
| 물체 제약 | 같다 (ACTION 5개) |
| 드라이버 | v08b에만 2개 더 있다(`Mech_VentB/C` 회전, 단순식). 나머지는 같다 |
| 커스텀 속성 | moves6에만 있는 것 없음 |
| 포즈 재생 | moves6 13동작 925샘플(0.25 프레임)에서 공통 본 포즈 행렬 차이 최대 0.0 (`check_allmotions.json` `pose_diff_max`) |
| FX·카메라 쉬는 위치 | `RArm_Rig`, `FX_*`, `CAM_FP_Anim` 월드 행렬 차이 0.0. 칼집 입구·소켓 1.2e-7 |
| 칼 손 위치 | `Katana_Socket.R` 기준 칼과 moves6 Child Of 손 위치 차이 1.2e-7 |

**결론:** 리타깃이 필요 없다.

## 8. 다시 만들기

`B="blender -b --factory-startup --disable-autoexec"` (Blender 5.2.3 LTS). 모든 경로는 절대 경로로 준다. `<D>` = 이 폴더.

```
$B <ArtSource>/Anim/Katana/moves6/Moves6_anim_v05.blend --python tools/ua_m6_sample.py -- <D>/evidence/m6_samples.json
cp ../evidence/build_log_v08b.json evidence/          (ua_check.py가 부품 이름·관절 표로 읽음)
$B ../CyberArm_v08b.blend --python tools/ua_build.py -- <moves6 blend> <D>/evidence/m6_samples.json <D>/CyberArm_v08b_allmotions.blend <D>/evidence/build_allmotions.json
$B CyberArm_v08b_allmotions.blend --python tools/ua_check.py -- <D>/evidence/check_allmotions.json 0.25 <D>/evidence/m6_samples.json
$B CyberArm_v08b_allmotions.blend --python tools/ua_export.py -- <D>
$B CyberArm_v08b_allmotions.blend --python tools/ua_katana_textures.py -- <D>/textures
$B CyberArm_v08b_allmotions.blend --python tools/ua_reopen.py -- <D>/evidence/reopen_autoexec_off.json   (--enable-autoexec 로 _on.json; python tools/ua_reopen.py --compare A B)
blender -b --factory-startup --python tools/ua_fbx_check.py -- <D>/evidence/fbx_check.json --ref <D>/evidence/reopen_autoexec_off.json <D>/events.json <D>/fbx/*.fbx
blender -b --factory-startup --python tools/ua_fbx_pair.py -- OUT.json <D>/fbx <두 번째 내보내기>/fbx
blender -b --factory-startup --python tools/ua_path_compare.py -- OUT.json <v06 unity_export_all>/fbx <D>/fbx
```

- `ua_check.py`는 v08b 보고서 검사 `CyberHand_v08b/tools/c8b_check.py`와 코드가 같다(설명 문구만 다름).
- `ua_m6_sample.py`·`ua_reopen.py`·`ua_katana_textures.py`·`ua_fbx_check.py`는 v06 도구 그대로다(설명 문구, `ua_fbx_check.py`의 본별 최대 오차 기록만 추가).
- `ua_build.py`·`ua_export.py`는 v06 도구를 v08b에 맞게 고쳤다(v08b에 이미 있는 액션은 덧붙이지 않고 키 비교, 헬퍼 본 크기 측정, rest 정적 자세, CyberFX 16개, 이벤트 분할).

## 9. 검사 결과

**칼 교차·관통** (`evidence/check_allmotions.json`, 0.25 프레임, 16동작 1,204샘플, v08b 보고 검사와 같은 판정)

| 동작 | 샘플 | 칼 교차 | 관통 위반 | 칼–장치 최소 (mm) |
|---|---|---|---|---|
| Attack3 / Recover_After1 / Recover_After2 | 181 / 49 / 49 | 0 | **0** | 0.6 |
| Dash / GuardEnter / GuardHold / GuardHit / GuardHitHeavy / GuardHitLeft / GuardExit / GuardSlam | 121 / 45 / 121 / 49 / 81 / 57 / 53 / 85 | 0 | **0** | 0.6 |
| JumpStart / JumpAir / JumpLand / Draw / Sheathe | 37 / 81 / 37 / 81 / 77 | 0 | **0** | 0.6 |
| **합계** | **1,204** | **0** | **0** | 0.6 |

- 허용 접촉(관절 허용 반경 안)만 있다: 캐리지–레일, 캐리지–배럴/로드, 삼두 레버–로드, 손가락 핀–마디 등(v08b 보고 7절과 같은 종류).
- 쥠 접촉: Attack3 f0 1 mm 이내 184.9 mm², 3 mm 이내 3,050.8 mm² / f15 6.9 / 580.6 mm² (v08b 보고와 같음).
- moves6 포즈 재생 차이 0.0.
- v08b 보고 검사(`CyberHand_v08b/evidence/check_v08b.json`)와 1,204샘플 모두 원래 본 포즈 요약값 차이 0, 칼 교차·위반 결과 같음.
- 칼은 moves6 위치에 두고 검사했다(Sheathe f19부터는 칼집).

**FBX 다시 불러오기** (`evidence/fbx_check.json`, Blender FBX 가져오기)
- 파일 17개 모두 불러왔다. 모든 파일 30 fps, 본 66개.
  - 테이크 FBX마다 AnimStack 1개, 66개 본 모두 키 있음, 키 수 = 3절 키 수, 프레임 범위 1–(키 수)(Blender 가져오기는 1프레임부터 놓는다).
  - 헬퍼·장치 본 키가 움직인다(3절).
  - Draw·Sheathe는 칼집 입구 키가 움직인다(최대 0.247). 나머지 테이크에서는 정지다.
- **Blender 평가와 비교:** 매 정수 프레임에서 모든 본의 아마추어 공간 포즈 행렬 차이를 쟀다.
  - 16개 테이크 최대 **3.9e-5** (가장 큰 본 `Mech_Ana_PR_0`, v06은 3.2e-5)
  - 칼집 소켓(리그 기준) 최대 9.9e-7
- **반복성:** 같은 내보내기를 한 번 더 돌려(임시 폴더, 비교 뒤 삭제) 16개 테이크를 다시 불러와 비교했다. 차이 **0.0**(`fbx_repeat_compare.json`).
- 모델 FBX의 계층(2절)과 칼 부모 `Katana_HandSlot`를 확인했다.
  - 다시 불러온 삼각형: 메시 6개 합 96,199개, 칼 22,116개.
  - Blender 원본은 메시 6개 합 96,210개다(Fingers −5, Hand −3, UpperArm −3). 원인은 확인하지 않았다(v06의 12개 감소와 같은 종류로 추정, 퇴화 면 추정).

**다시 열기** (`evidence/reopen_compare.json`)
- `--disable-autoexec`와 `--enable-autoexec`로 각각 열어 16동작의 모든 정수 프레임을 평가했다.
  - 모든 본 행렬·칼집 소켓·FX 값 21,597개 차이 0.0
  - autoexec 실패 없음, Python이 필요한 드라이버 0개, 30 fps

**기존 파일 해시** (`evidence/hashes_before.txt` / `hashes_after.txt` / `hashes_compare.json`)
- 대상: `ArtSource/Arms/CyberHand_*` 전부, `ArtSource/Anim/Katana/combo3`, `ArtSource/Anim/Katana/moves6`, `Assets/CyberArm` (이 폴더 제외) 19,368개.
- **보호 대상 18,694개 모두 같다.** CyberHand_build·gen·plan, v02–v08, v08_cancelled_muscle, v08b(원본 `.blend`·보고서·도구·증거), v06 `unity_export_all` 전체, combo3, moves6.
  - `CyberArm_v08b.blend` `1b038bc4…41e1`, `Moves6_anim_v05.blend` `ba5f5767…36e5`, `Combo3_anim_v04.blend` `9f265fd5…6542`.
- 이번 작업 중 **다른 작업이 바꾼 파일**(이 내보내기는 쓰지 않음, 수정 시각 21:05–21:18): `CyberHand_v09/` 작업 폴더(도구 3, work 파일), `CyberHand_v08b/unity_check/`(새 폴더 10개 파일), `Assets/CyberArm/Editor/*.cs`·`Scripts/CyberArmFxPlayer.cs`. 목록은 `hashes_compare.json`.
- Unity는 건드리지 않았다.

## 10. 미확인·남은 문제

1. **Unity 반입·재생은 하지 않았다.** 다음은 모두 미확인이다.
   - Unity 클립 이름·축·크기, Generic 아바타, `@` 규칙에 따른 클립 연결
   - 연출 표의 Unity 축 대응(원본 설명 그대로 옮김), 발광 세기 환산
2. **컨트롤러 재사용:** 테이크 이름 16개와 공통 노드·본 57개의 경로는 v06과 같다(2절). 다만 모델이 다르므로 Generic 아바타는 v08b 모델에서 새로 만들어야 하고, 컨트롤러의 클립 참조는 v08b 테이크 FBX로 바꿔야 한다(Unity 쪽 작업, 미확인). 메시 이름(`CA6_*` → `CA8_*`)·재질 이름(`M_CA6_*` → `M_CA8_*`, `M_CA6_Teal` → `M_CA8_GlowBlue`)·노멀 맵 이름이 바뀌었다.
3. **발광 세기 기준이 2.5다**(5절). v06 기준 1.5로 나누면 팔 발광이 1.67배 밝아진다.
4. **내보내기용 리그 계층이 원본과 다르다**(v06과 같은 10개 이동). 손을 찾을 때 이름으로 찾을 것.
5. **테이크 FBX의 기본 자세가 rest 자세다**(v06은 팔이 늘어나지 않은 첫 프레임). 클립 커브는 절대값이라 재생에는 영향이 없을 것으로 본다(Unity 미확인).
6. **GuardHitHeavy f4에서 검 정점이 카메라에서 0.084 m까지 온다**(moves6 v05 보고). Unity near clip이 이보다 크면 잘린다.
7. 3타 접촉 구간 P13→P14는 0.13 f로 짧다. 판정 구간을 정수 프레임으로 잡을 때는 넓혀야 한다(게임 설계 판단).
8. `CyberArm_v08b_allmotions.blend`는 압축하지 않고 저장해서 95 MB다.
9. 다시 불러온 메시 삼각형이 11개 적다. 원인은 확인하지 않았다(9절).
