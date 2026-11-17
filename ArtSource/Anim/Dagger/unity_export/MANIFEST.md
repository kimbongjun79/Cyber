# 왼팔 단검 투척 — Unity 반입 원본 (MANIFEST)

- 원본: `Anim/Dagger/Dagger_Throw_v02.blend`. 읽기 전용으로 열어 내보냈고 저장하지 않았다.
- 규약: `Arms/CyberHand_v08b/unity_export_all`과 같다. 그 폴더는 참고만 했고 수정하지 않았다.
- Unity에서 열어 보지는 않았다.

## 1. 파일

| 경로 | 내용 |
|---|---|
| `fbx/LArm_v08b.fbx` | 모델. 왼팔 게임 메시 6개(`LA8_*`, v08b 오른팔의 X 대칭), 리그 `LArm_Rig`(본 67개), 단검(손 슬롯 자식), 슬롯·FX 빈 노드, 1인칭 카메라. rest 자세, 애니메이션 없음 |
| `fbx/LArm_v08b@Dagger_Throw_L.fbx` | 테이크 `Dagger_Throw_L`. 0–21프레임(0.70 s), 정수 프레임마다 모든 본을 베이크. 메시·카메라·단검은 뺐다 |
| `fbx/Dagger_v01.fbx` | 단검 단독(투사체용). 원점 = 손잡이 파지점, 칼끝 +Y(Blender), 4,800 tri |
| `textures/` | 단검: BaseColor(sRGB), Normal, ORM, MetallicSmoothness(R 금속, A = 1 − 거칠기), Occlusion, Emission(sRGB, #2F7BFF). 팔: `CA8_Normal_4096.png`(v08b 반출본 복사) |
| `events.json` | 단검 부모 전환(칼집 → 손 → 비행) 프레임·초, 이탈 시 손 슬롯 변환(Blender 원값 + Unity 축 계산값), 비행 초기 회전·속도·회전, 클립 길이, 투척을 막을 오른팔 테이크 |
| `materials_urp.json` | 왼팔 재질 7종(v08b 값 그대로, 메시 대칭이라 UV 같음) + `M_Dagger_v01` |
| `evidence/` | `export_log.json`, `ref_pose.json`, `fbx_check.json` |
| `tools/` | `dg_export.py`, `dg_fbx_check.py` |

## 2. 규약

v08b와 같다.

| 항목 | 값 |
|---|---|
| 축 | `axis_forward=-Z`, `axis_up=Y` |
| 단위 | 1 = 1 m (`FBX_SCALE_ALL`) |
| 시간 | 30 fps, `bake_anim_step=1`, 단순화 없음 |
| 본 | 본 축 Y/X, leaf 본 없음, armature 노드 Null |
| 리그·메시 | Generic 권장. 정점마다 본 1개, 가중치 1 |
| 늘이기 | 늘이기 본 4개의 자식 10개를 `Shoulder_Root.L` 아래로 옮겼다. Copy Transforms로 원본 변환을 굽는다 |
| 테이크 정적 자세 | rest. v08b와 같은 이유다(Stretch To 헬퍼 크기) |

**계층** (모델·테이크 공통. 메시·카메라·단검은 모델에만 있다)

```
FX_CamBase
└─ FX_CamShake
   ├─ CAM_FP_Anim (모델만)          눈 (0, 0, 1.6) m, 수직 FOV 60°
   └─ FX_BodyBase
      └─ FX_Body
         ├─ LArm_Rig                Shoulder_Root.L … 본 67개
         │  └─ … Hand.L / Dagger_Socket.L / Dagger_Grip.L
         │                 └─ Dagger_HandSlot  (빈 노드 = 손 쪽 단검 원점)
         │                    └─ Dagger_v01   (모델만, 로컬 단위)
         ├─ LA8_Elbow / Fingers / Forearm / Hand / UpperArm / Wrist (모델만)
         └─ Dagger_SheathSlot       (허리 칼집 자리, 칼집 메시 없음)
```

- **본 이름:** `.R` → `.L`로 바꿨다. 좌우 표시가 없던 장치 본에는 `.L`을 붙였다(`Mech_SleeveA.L` 등). 오른팔과 같은 계층에 함께 둬도 이름이 겹치지 않는다.
- **FX:** 오른팔과 같은 이름이다(`FX_*`, `CAM_FP_Anim`). 게임에서는 왼팔 `LArm_Rig`·메시·슬롯만 오른팔과 같은 `FX_Body` 아래에 붙이면 된다. 이 테이크에는 카메라·몸 연출 층이 없다(왼팔 단독 오버레이).

## 3. 이벤트 (`events.json`)

| 프레임 | 시간 (s) | 단검 부모 |
|---|---|---|
| 0 | 0.000 | `Dagger_SheathSlot` |
| 1.643 | 0.0548 | `Dagger_HandSlot` (쥠) |
| **6.9** | **0.230** | 없음: 손의 단검을 숨기고 손 슬롯 위치·회전 그대로 투사체 생성 |
| 21 | 0.700 | 끝(대기 자세 = f0) |

- **이탈:** 게임 이탈값을 0.14 s → **0.23 s**로 바꿔야 한다(사용자 컨펌 v02).
- **비행**
  - 초기 회전 = 이탈 순간 손 슬롯 회전. 손에서 튀지 않는다.
  - 칼끝(+Y)과 비행 방향 차이는 75°다. 앞으로 2.5 rev/s 돌린다. 회전축 = 칼끝 × 속도 방향.
  - 속도 35 m/s, 조준점 방향.
- **막을 오른팔 테이크:** 투척 중 칼·오른팔과 교차가 생기는 테이크다. Attack3, Recover_After1/2, Dash, Draw, GuardSlam, Sheathe.
- **좌표:** Blender 원값은 FX를 쉬게 둔 월드 = 리그 공간이다. Unity 값은 (x, y, z) → (x, z, y), 쿼터니언 (w, −x, −z, −y)로 계산만 했다(Unity 미확인).

## 4. 검증 (`evidence/`)

- **내보내기 리그 vs 원본 리그**
  - rest 행렬 차이 2.2e-6
  - 포즈 차이(모든 정수 프레임) 1.2e-7
  - 손 슬롯 단검 위치 차이 0.0
- **다시 불러오기** (Blender FBX 가져오기, `fbx_check.json`)

  | 대상 | 결과 |
  |---|---|
  | 모델 | 본 67개. 삼각형: LA8_Elbow 2,320 / Fingers 31,272 / Forearm 23,578 / Hand 10,933 / UpperArm 16,568 / Wrist 11,528, 단검 4,800 |
  | 테이크 | 22프레임 × 본 67개. 아마추어 공간 포즈 행렬 최대 차이 **3.1e-5**(`Mech_Ana_PR_0.L`, v08b 반출 3.9e-5와 같은 수준). 머리 위치 5.3e-7 m. 손 슬롯 4.3e-6 |
  | 단검 | 4,800 tri, 원점 (0, 0, 0), 경계 상자 Y −0.053 ~ +0.227 m |

  - 처음 내보낸 테이크는 정적 값이 f0 자세여서 Stretch To 헬퍼 본에서 0.36 오차가 났다. v08b처럼 rest 정적 자세로 바꿔 해결했다.
- **동작 검사:** `Anim/Dagger/evidence/check_v02.json` 등. `DAGGER_REPORT.md` 7절에 정리했다.

## 5. 미확인

- Unity 임포트, 축 변환 결과, 엔진 조명·발광 세기
- 대칭 메시의 접선(노멀맵) 방향을 Unity에서 본 결과
- 휴머노이드 설정은 쓰지 않는다(Generic)

## 6. 다시 만들기

```
blender -b --factory-startup --disable-autoexec ../Dagger_Throw_v02.blend --python tools/dg_export.py -- <abs 이 폴더>
blender -b --factory-startup --python tools/dg_fbx_check.py -- <abs 이 폴더>
```

## 7. 오른팔 동반 테이크 (v03, "투척은 오른팔은 내리고 왼손으로만")

| 파일 | 시작 | 끝 | 길이 |
|---|---|---|---|
| `fbx/CyberArm_v08b@Katana_ThrowLower.fbx` | 대기(`Katana_Attack3` f0) | 대기(키 차이 0.0) | 0–21프레임, 0.70 s |
| `fbx/CyberArm_v08b@Katana_ThrowLower_FromGuard.fbx` | `Katana_GuardHold` f0(키 차이 0.0) | 대기(키 차이 0.0) | 0–21프레임, 0.70 s |

- **규약:** `CyberHand_v08b/unity_export_all`과 같은 노드·본 경로다(`RArm_Rig` 본 66개, 늘이기 자식은 `Shoulder_Root.R` 아래, 정적 값 = rest). 그 폴더의 파일은 수정하지 않았고, 새 파일만 여기에 두었다.
- **동기:** 왼팔 `Dagger_Throw_L`과 같은 0초에 시작한다.

  | 프레임 | 동작 |
  |---|---|
  | ~1.643 | 대기 유지. 가드 변형은 이때까지 대기 자세로 돌아온다 |
  | 4.6 | 내림 완료 |
  | 4.6–10.7 | 내린 상태 유지. 왼손 이탈 6.9가 이 구간에 있다 |
  | 21 | 대기로 복귀 |

- **연출 층:** 카메라·몸·발광 표가 없다. 쉬는 값으로 둔다.
- **원본:** `Anim/Dagger/Dagger_Throw_v03.blend` 새 액션 2개. 승인 키·기존 클립은 바꾸지 않았다.
- **다시 불러오기:** 22프레임 × 본 66개. 포즈 최대 차이 2.9e-05 / 3.2e-05 (`evidence/fbx_check_right.json`). 내보내기 리그와 원본 리그 차이는 1.2e-7이다.
- **칼이 화면에 보이는 비율:** `events.json` `right_arm_companion`에 프레임별로 넣었다. 꼭짓점 1/5 표본 기준으로 f5–12는 0이다. 렌더에서는 칼날 끝 가는 선이 화면 오른쪽 아래 가장자리에 남는다.
- 다시 만들기: `blender -b --factory-startup --disable-autoexec ../Dagger_Throw_v03.blend --python tools/dg_export_right.py -- <abs 이 폴더>`
