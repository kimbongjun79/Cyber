# 오른손 로우폴리 주먹 리그 — 사용법과 검증 기록

**상태:** 1차 구현(2026-11-10). 범위는 오른손 모델, 손가락 관절, 주먹 슬라이더까지다. 검·공격 모션·Unity 임포트·유료 생성은 포함하지 않았다.
**파일:** `ArtSource/Hands/RHand_FistRig/RHand_FistRig_v01.blend` · 씬 `RHand_FistRig` · 컬렉션 `RHand_Collection`

## 1. 사용법

1. `RHand_FistSlider`를 선택한다. 손 옆의 화살표 Empty이며, Outliner의 `RHand_Collection` 안에 있다.
2. Properties 편집기에서 **Object Constraint Properties** 탭을 연다. `FIST slider: Evaluation Time 0=open 1=fist` 패널의 **Evaluation Time** 슬라이더를 움직인다.
   - 0 = 편 손, 0.5 = 반쯤 쥔 손, 1 = 주먹. 슬라이더를 움직이는 동안 손 모양이 연속으로 바뀐다.
   - 0.85에서 네 손가락이 다 접힌다. 0.85~1 구간에서는 엄지만 손가락 바깥으로 감긴다.
3. 스크립트에서 바꿀 때 쓰는 RNA 경로는 다음과 같다.
   `bpy.data.objects["RHand_FistSlider"].constraints["FIST slider: Evaluation Time 0=open 1=fist"].eval_time`

드라이버와 Python 표현식은 쓰지 않는다. Python 자동 실행을 꺼 둔 상태에서 파일을 다시 열어도 슬라이더가 동작한다. 작업 당시 Blender MCP safe mode가 드라이버 생성을 막았기 때문에, 커스텀 프로퍼티 + 드라이버 대신 아래의 제약 체인을 썼다.

## 2. 구조

- **슬라이더 체인:** `RHand_FistSlider`의 Action 제약(`RHand_FistSlider_Action`, Evaluation Time 0..1)이 이 Empty를 로컬 X축으로 0~90° 회전시킨다. 각 손가락 본의 `Fist curl` Transformation 제약은 이 회전을 읽고, 정해진 구간 안에서 관절 회전으로 바꾼다. 구간 밖에서는 값이 고정된다. 제약은 원래 포즈 앞에 적용되므로(mix `BEFORE`), 본을 손으로 돌린 값은 그 위에 더해진다.
- **메시 `RHand_Mesh`:** 손바닥·손목 토막·다섯 손가락이 이어진 닫힌 단일 메시다. 정점 682, 면 680, 삼각형 1360개. 손가락 단면은 8각이다. 관절마다 직전·관절·직후 3개 루프를 두었다. UV는 Smart UV Project로 자동 전개했고, 재질은 `M_RHand_Skin` 단색이다.
- **아마추어 `RHand_Rig`:** 변형 본 16개이며 Armature 모디파이어에 Preserve Volume을 켰다.

| 본 | 관절 | 주먹 회전 (X, Y, Z °) | 동작하는 Fist 구간 |
| --- | --- | --- | --- |
| `Hand.R` | 손바닥·손목 루트 | — | — |
| `Index/Middle/Ring/Pinky_1_MCP.R` | MCP | X 90 / 90 / 90 / 86 | 0 → 0.75 |
| `…_2_PIP.R` | PIP | X 106 / 107 / 105 / 100 | 0.05 → 0.80 |
| `…_3_DIP.R` | DIP | X 76 / 78 / 75 / 66 | 0.10 → 0.85 |
| `Thumb_1_CMC.R` | CMC (대립) | 23.5, 0.4, −1.7 | 0 → 1 |
| `Thumb_2_MCP.R` | MCP | 37.3, −6.6, 19.3 | 0.6 → 1 |
| `Thumb_3_IP.R` | IP | 8.9, −1.0, 12.9 | 0.7 → 1 |

엄지가 손가락보다 늦게 접히도록 구간을 나눴다. 이렇게 해야 엄지가 접히는 손가락을 뚫고 지나가지 않는다.

## 3. 검증 (실행한 것만)

- **관통 검사:** Fist 0~1을 0.02 간격 51개 지점에서 평가된 메시의 삼각형끼리 교차를 검사했다(BVH).
  - 손가락과 손가락, 손가락과 손바닥, 엄지와 손가락 사이 관통은 0건이다.
  - 엄지 뿌리(thenar) 안쪽 접힘에서 손바닥 면과 3~4개 삼각형이 교차한다(Fist 0.85~1).
- **주먹 상태 간격(Fist=1):**
  - 손끝과 손바닥: 검지 2.1 mm, 중지 2.6 mm, 약지 2.0 mm, 소지 0.4 mm.
  - 엄지와 검지·중지: 2.5 mm.
- **왕복:** 0 → 0.5 → 1 → 0.5 → 0 순서로 평가했다. 오르내릴 때 같은 값의 정점 위치가 일치했다(최대 편차 0 m). Fist=0은 rest 메시와 같다.
- **재열기:** `blender -b --factory-startup --disable-autoexec RHand_FistRig_v01.blend --python tools/verify_reopen.py`를 `ArtSource/Hands/RHand_FistRig`에서 실행했다.
  - 활성 씬은 `RHand_FistRig`이고 드라이버는 0개다.
  - 0 / 0.5 / 1에서 변형이 같았고, 복귀 편차도 0이었다.
- **증거 이미지:** `ArtSource/Hands/RHand_FistRig/evidence/` (Workbench 렌더, 3Q·Palm 두 시점)
  - `RHand_Fist_a_000_open_*`, `b_050_partial_*`, `c_100_fist_*`, `d_050_returning_*`, `e_000_return_*`
  - 한눈에 비교: `RHand_Fist_sequence_contact_sheet.png`

## 4. 한계

- **주먹 품질:** 로우폴리 블로킹 수준이다.
  - 손바닥 아치(중수골 cupping)와 관절 보정 셰이프가 없다.
  - 주먹을 쥐면 손가락 사이에 틈이 보인다.
  - 엄지 IP는 거의 굽지 않고, 엄지는 주로 MCP에서 감긴다.
- **파일 구성:** `.blend`에는 원본 세션의 기존 씬(`VARCO_Compare`, `V3_QA_Grip_200_220`)이 수정 없이 함께 들어 있다(약 38 MB). safe mode가 `libraries.write`를 막아 save copy 방식으로 저장했기 때문이다. 원본 `D_hands_on_keypose_v16.blend`는 덮어쓰지 않았다.
- **확인 못 한 것:** 작업 중 Blender 창이 다시 그려지지 않아, Properties 탭에 슬라이더가 보이는 화면은 캡처하지 못했다. 데이터 상태(활성 오브젝트, Properties 탭이 `CONSTRAINT`)만 확인했다. 엔진 임포트도 확인하지 않았다.

## 5. 검 그립 검수 파일 (RHand_SwordGrips, 2026-11-11)

> 최신 파일은 §6의 단단한 그립 `RHand_SwordGrips_v02.blend`다. 이 절의 v01은 승인된 가벼운 그립 기준본으로 그대로 둔다.

**파일:** `ArtSource/Hands/RHand_SwordGrips/RHand_SwordGrips_v01.blend`. 씬은 `RHand_SwordGrips`이고, 컬렉션은 `RHand_Collection`과 `Katana_Collection`이다.
- 원본 두 개(`RHand_FistRig_v01.blend`, `Katana_Cyber_v01_post_4K.glb`)는 읽기만 했다. 작업 전후 SHA-256이 같다.
- 손은 append한 복사본이다. 원본의 Fist 제약과 `RHand_FistSlider`는 가져오지 않았다. 따라서 주먹 커브가 이중으로 더해지지 않는다.
- 검은 최종 슬림 GLB를 그대로 import했다. 정점 12,779개, 삼각형 22,116개, 4K 텍스처 pack이며 치수와 메시는 변경하지 않았다.

**사용법**
1. `RHand_Rig`를 선택한다. 파일은 이 오브젝트가 선택된 상태로 열린다.
2. Object Constraint Properties 탭을 연다(저장된 탭).
3. 다음 두 패널의 **Evaluation Time**을 0~1로 드래그한다.
   - `GRIP CLOSE  0=open  1=sword grasp`: 0은 손가락을 펴고 엄지를 손잡이에서 뗀 상태, 1은 검을 쥔 상태다. 0~0.7에서 손가락이, 0.7~1에서 엄지가 감긴다.
   - `SWORD POSE  0=normal  1=forward`: 0은 칼을 비스듬히 세운 준비 자세, 1은 칼끝이 카메라 정면을 향한 자세다.
4. 1인칭 화면은 `CAM_FP_Fixed_VFOV60`(세로 FOV 60°, 고정)으로 본다.

스크립트에서 쓰는 RNA 경로는 다음과 같다.
`bpy.data.objects["RHand_Rig"].constraints["GRIP CLOSE  0=open  1=sword grasp"].eval_time`
`bpy.data.objects["RHand_Rig"].constraints["SWORD POSE  0=normal  1=forward"].eval_time`

**구조**
- **다이얼:** 두 다이얼은 `RHand_Rig` 자신의 Action 제약이다. 액션 `SG_Dial_NoMotion`에는 상수 키 하나만 있어 오브젝트를 움직이지 않는다.
- **본 제약:** 본 17개의 `SG close`/`SG pose` Action 제약 eval_time은 AVERAGE 드라이버(Python 식 없음)가 다이얼 값을 읽어 정한다.
- **분담:** Close는 손가락과 엄지 본만, Pose는 `Forearm_Stump.R`와 `Hand.R`만 움직인다. 두 다이얼이 같은 본을 건드리지 않으므로 서로 충돌하지 않는다.
- **복사본에서만 추가한 본:**
  - `Forearm_Stump.R`: 손목 토막용 변형 본이다. 정점 62개를 y −16~+2 mm 구간에서 Hand.R과 섞었다.
  - `Katana_Socket.R`: 변형하지 않는 본이다. 검은 이 본에 bone parent로 붙였고 위치를 잠갔다. 따라서 손을 펴도 검은 제자리에 있다.
- **그립 관절값:** `tools/sg_solve.py`가 평가된(DQ) 손 메시와 실제 검 메시의 양방향 거리를 계산해 최적화했다(`tools/grip_solution.json`).
  - 손잡이는 손바닥을 16° 대각으로 가로지른다.
  - MCP/PIP/DIP(°): 검지 62.8/99.7/18.4, 중지 87.9/92.0/27.4, 약지 96.0/80.2/33.8, 소지 93.1/60.6/40.2.
  - 엄지(°): CMC(대립) 12.0/−17.0/−8.9, MCP 47.1, IP 28.5. 엄지 끝은 감은 손가락 위에 놓인다.
- **손목:** 척측 편위가 normal에서 10°, forward에서 35°다. 아래팔 방향은 가정한 어깨 위치를 기준으로 점수화해 골랐다.
- **재현 순서**(`RHand_SwordGrips` 폴더에서 실행):
  1. `blender -b --factory-startup --python tools/sg_build.py -- assemble save:work/sg_base.blend`
  2. `blender -b --factory-startup work/sg_base.blend --python tools/sg_solve.py -- 16 66 0 write`
  3. `blender -b --factory-startup --python tools/sg_build.py -- assemble rig poses controls scene save`
  4. `blender --factory-startup --disable-autoexec RHand_SwordGrips_v01.blend --python tools/sg_ui_shot.py -- layout`: GUI에서 Properties 폭을 780 px로 늘려 저장한다.

**검증 (실행한 것만, `evidence/SG_verify_log.txt`)**
- **재열기:** `--disable-autoexec`로 다시 열었다.
  - Python 자동 실행 False 상태에서 다이얼이 동작했다.
  - 활성 오브젝트는 `RHand_Rig`, Properties 탭은 `CONSTRAINT`였다.
  - 드라이버는 17개이고 모두 AVERAGE, valid였다.
- **스윕 306개 상태:**
  - Close를 0.02 간격으로 바꾸고 Pose 0/0.5/1에서 평가했다.
  - Pose를 0.02 간격으로 바꾸고 Close 0/0.5/1에서 평가했다.
- **스윕 결과:**
  - 손과 검 사이 삼각형 교차는 0이다.
  - 손 자기교차(엄지 뿌리 접힘 포함)는 0이다.
  - 최소 간격은 손→검 0.21 mm, 검→손 0.31 mm다.
- **접촉 간격:** Close 1 기준 각 마디(MCP/PIP/DIP 순)의 양방향 간격(mm)이다. 값은 `SG_verify_log.txt` 36행(Pose 0)이고, Pose 0.5와 1에서도 같다. 엄지 끝은 손잡이 대신 감은 손가락 위에 놓인다(손가락과 0.55 mm, 손잡이와는 엄지 MCP 마디가 0.71 mm).
  - 검지 0.67/1.03/0.22
  - 중지 0.41/1.13/0.21
  - 약지 0.43/0.74/0.40
  - 소지 0.90/0.31/0.49
  - 엄지 1.44/0.71/7.60
  - 손바닥 0.31
  - 가드와 가장 가까운 손 부위는 엄지 MCP 마디이며 1.51 mm 떨어져 있다(풀이 조건 ≥1.5 mm).
- **손잡이 미끄러짐:** 다이얼을 바꿔도 손바닥 대비 검 행렬의 변화는 1.2e-7이다.
- **왕복:** 0→1→0 왕복의 정점 편차는 0이다.
- **카메라 기준 각도:**
  - Pose 0: 칼자루→칼끝 방향이 카메라 정면과 59.7° 벌어진다(앙각 52°, 왼쪽 35°).
  - Pose 1: 0.00°. 휜 칼날 때문에 손잡이 축 자체는 5.3° 벌어진다.
  - Pose 1에서 칼날 평면은 시선과 평행이라 칼날이 옆면(칼등) 방향으로 보인다.
- **증거 이미지:** `ArtSource/Hands/RHand_SwordGrips/evidence/`
  - `SG_FP_compare_normal_vs_forward.png`
  - `SG_FP_pose_transition_sheet.png`
  - `SG_World_forward_check_sheet.png`
  - `SG_Grip_close_sequence_{normal,forward}_sheet.png`
  - `SG_Closeups_{normal,forward}_sheet.png`
  - 실제 Blender UI 스크린샷 `UI_*_window.png` / `UI_*_properties.png`, 로그 `UI_screenshot_log.txt`
  - 렌더는 Cycles CPU다. EEVEE는 다른 Blender 세션이 GPU를 쓰는 동안 원본 해상도에서 검은 프레임을 냈다.

**한계**
- 팔이 없어 손목 토막이 그대로 보인다. forward에서는 토막 끝이 카메라 쪽으로 약 50° 기울어 보인다.
- 한 손 해머 그립으로 칼끝을 정면에 두려면 팔꿈치가 손목보다 높아야 한다. 가정한 위팔 길이는 0.39 m(normal 0.34 m)로 실제보다 조금 길다. 팔은 모델링하지 않았다.
- 손바닥이 평평한 로우폴리라 손바닥과 손잡이는 선으로만 맞닿는다. 가장 크게 뜬 곳은 검지·중지 가운데 마디로, 각각 1.03 mm와 1.13 mm다.
- 손을 펴도 검은 그대로 있다. 실제로 검을 놓는 물리 동작과 Unity 임포트는 범위 밖이다.

## 6. 단단한 그립 v02 (RHand_SwordGrips_v02, 2026-11-11) — 승인 손 그립 최신본

> 이 손에 오른팔을 연결한 파일은 §7의 `RArm_SwordRig_v01.blend`이다. v02 파일은 읽기만 했고 수정하지 않았다.

**파일:** `ArtSource/Hands/RHand_SwordGrips/RHand_SwordGrips_v02.blend`. 씬·컬렉션·카메라·조명·두 다이얼은 v01과 같다.
- v01(`RHand_SwordGrips_v01.blend`)은 열어서 다른 이름으로 저장만 했고, 수정하지 않았다. 가벼운 그립 비교 기준으로 남겨 둔다.
- 원본 손(`RHand_FistRig_v01.blend`)과 검 GLB도 수정하지 않았다. 작업 전후 SHA-256이 같다.
- 검 메시는 v01과 같다. 정점 좌표 해시, 정점 12,779개, 삼각형 22,116개가 일치한다.

**사용법** (v01과 같다)
1. `RHand_Rig`를 선택한다. 파일은 이 오브젝트가 선택되고 Properties가 Object Constraint 탭인 상태로 열린다.
2. `GRIP CLOSE  0=open  1=sword grasp`의 Evaluation Time을 움직인다.
   - 0은 편 손, 1은 v02의 단단한 그립이다. 중간값은 연속으로 바뀐다.
   - 0~0.70에서 손가락이 감기고, 0.70~1에서 엄지가 감긴다.
3. `SWORD POSE  0=normal  1=forward`의 Evaluation Time을 움직인다. 승인된 두 자세 그대로다.
4. 세 번째 컨트롤은 없다. 셰이프 키 `FG_GripConform`은 GRIP CLOSE 드라이버가 움직이므로 손으로 바꾸지 않는다.

**v01이 '얹힌' 느낌을 준 원인** (v01 파일을 측정하고 클로즈업으로 확인한 결과)
- 평평한 손바닥과 손잡이가 선으로만 닿았다. 손잡이 표면 0.5 mm 안에 든 손바닥 면적은 64 mm²였다. ButtAxial 시점에서는 손잡이가 손바닥 판 옆에 붙어 있다.
- 손가락이 MCP에서 굽기만 하고 모이지 않았다. 중간·끝 마디 사이에 2.9~4.3 mm 틈이 있었다.
- 엄지 IP가 28.5°로 거의 펴져 있었다. 엄지가 검지 위에 수평으로 놓였고, 손잡이와는 4.8 mm 떨어져 있었다.
- 각 마디가 손잡이에서 0.2~1.1 mm 떠 있었다. 닿기만 하고 눌리지 않은 상태다.

**바꾼 것** (파생본에서만 바꿨다)
- **손바닥 메시:**
  - 손잡이가 지나가는 두 띠에 엣지 루프를 2개씩 넣었다. 정점은 682개에서 786개, 면은 784개이며 모두 quad다.
  - 웨이트와 UV는 루프를 넣을 때 보간됐다. 웨이트가 없는 정점은 0개다.
- **손잡이 seat:** `Katana_Socket.R`을 손바닥 쪽으로 1.5 mm 옮겼다.
  - 검의 월드 위치가 v01과 같도록 리그 오브젝트(pose 0)와 `SG_PoseForward`의 forearm 키(pose 1)를 보정했다.
  - pose 0과 1에서 검 위치 차이는 1 µm 이하이고, 회전은 같다. pose 0.5에서는 보간 때문에 0.15 mm 차이가 난다.
  - 검은 항상 손바닥에 있으므로, seat로 생긴 얕은 홈(최대 1.8 mm)은 베이스 메시에 넣었다. 손을 펴도 손바닥 면이 손잡이를 뚫지 않는다.
- **손가락:**
  - MCP 회전 순서를 ZYX로 바꿨다. 손가락을 모으는 z 회전이 먼저 적용되고 굽힘(x)이 그 뒤에 적용된다.
  - `tools/fg_solve.py`가 실제 검 메시를 기준으로 값을 다시 풀었다.
  - 누름 목표는 소지·약지 0.6 mm, 중지 0.45 mm, 검지 0.3 mm다. 일렬로 똑같이 조이지 않도록 손가락마다 다르게 정했다.
  - 이웃 손가락과의 간격은 0.25 mm 이상, 목표 0.4 mm(검지 0.7 mm)로 했다. DIP는 PIP의 약 0.65배로 맞췄다.
  - MCP(z)/PIP/DIP(°): 검지 65.2(+4.1)/101.4/22.8, 중지 90.5(−1.7)/94.2/31.2, 약지 98.3(−5.2)/83.6/36.6, 소지 95.2(−10.0)/64.0/41.7.
- **엄지:** CMC 8.1/−21.0/−8.9, MCP 58.5, IP 41.7(°)이다.
  - 엄지 끝 패드가 검지·중지 가운데 마디를 위에서 누르고, 엄지 첫마디는 손잡이에 닿는다.
  - 과신전은 없다. 스윕 전 구간에서 MCP와 IP는 0° 이상이다.
- **셰이프 키 `FG_GripConform`:** 그립 자세에서 손바닥이 손잡이를 감싸고, 손가락·엄지 패드가 닿는 면만 평평해진다.
  - 평가된 메시의 변형 자코비안으로 rest 공간으로 되돌려 만들었다. 이동량은 손바닥 최대 2.7 mm, 패드 최대 1.4 mm다.
  - 값은 AVERAGE 드라이버와 F-curve가 GRIP CLOSE에서 정한다(Python 식 없음). GRIP CLOSE 0.45 이하에서는 0, 0.70 이상에서는 1이다.
- **재현 순서**(`RHand_SwordGrips` 폴더에서 실행, 로그 `evidence/v02_firm/FG_build_log.txt`):
  1. `blender -b --factory-startup --python tools/fg_build.py -- load refine socket save:work_v02/fg_base.blend`
  2. `blender -b --factory-startup --disable-autoexec work_v02/fg_base.blend --python tools/fg_solve.py -- write`
  3. `blender -b --factory-startup --python tools/fg_build.py -- load:work_v02/fg_base.blend controls conform scene save`
  - 이 세 단계를 v01에서부터 임시 파일로 다시 실행했다. 풀이 JSON은 바이트 단위로 같았다. 평가된 손 메시도 GRIP CLOSE/SWORD POSE (0,0), (0.5,0), (1,0), (1,1)에서 해시가 같았다.
  - 검증: `blender -b --factory-startup --disable-autoexec RHand_SwordGrips_v02.blend --python tools/fg_verify.py`
  - 렌더: `... --python tools/fg_render.py -- evidence/v02_firm/cycles v02_ 100 @evidence/v02_firm/FG_render_jobs_v02.txt`(v01도 같은 방식)
  - UI 스크린샷: `blender --factory-startup --disable-autoexec RHand_SwordGrips_v02.blend --python tools/sg_ui_shot.py -- shots evidence/v02_firm/ui`

**검증** (실행한 것만, `evidence/v02_firm/`)
- **재열기:** `--disable-autoexec`로 다시 열었다(`FG_verify_log_v02.txt`).
  - Python 자동 실행은 False다. 활성·선택 오브젝트는 `RHand_Rig`, Properties 탭은 `CONSTRAINT`다.
  - 드라이버는 리그 17개와 셰이프 키 1개이며, 모두 AVERAGE이고 valid다.
- **실제 UI:** GUI Blender에서 스크린샷을 찍었다(`ui/UI_*_window.png`, `ui/UI_*_properties.png`, `ui/UI_screenshot_log.txt`). 두 패널이 보이고, 0/0.5/1 상태 전환이 화면에 반영됐다.
- **스윕 306개 상태:**
  - Close를 0.02 간격으로 바꾸고 Pose 0/0.5/1에서 평가했다. Pose를 0.02 간격으로 바꾸고 Close 1/0.5/0에서 평가했다.
  - 손과 검 사이 삼각형 교차는 0, 손 자기교차는 0이다.
  - 최소 간격은 손→검 0.12 mm, 검→손 0.08 mm다.
- **왕복과 미끄러짐:** Close·Pose 0→1→0 왕복의 정점 편차는 0이다. 손바닥 대비 검 행렬 변화는 2.8e-7이다.
- **v01 대비 수치** (Close 1, Pose 0. 같은 측정 스크립트 `tools/fg_lib.py`로 두 파일을 쟀다):
  - 검 표면 0.5 mm 안 근접 면적(mm²): 전체 161.8 → 1191.3, 손바닥 64.0 → 697.9, 소지 7.1 → 138.3, 약지 18.8 → 120.0, 중지 25.9 → 120.3, 검지 46.0 → 99.9, 엄지 0 → 15.0.
  - 이 값은 근접 면적이다. 물리적인 압력이나 거리 0의 접촉을 뜻하지 않는다.
  - 이웃 손가락 간격(중간/끝 마디, mm): 검지-중지 4.31/4.34 → 0.88/1.31, 중지-약지 2.86/3.22 → 0.49/0.23, 약지-소지 3.00/3.12 → 0.37/0.65.
  - 마디별 간격(MCP/PIP/DIP, mm): 검지 0.16/1.08/0.17, 중지 0.23/0.14/0.27, 약지 0.21/0.14/0.37, 소지 0.69/0.11/0.25, 손바닥 0.08.
  - 엄지 끝과 검지 사이는 0.12 mm다.
- **비교 이미지:** 같은 카메라·조명·해상도로 렌더했다(Cycles 48spp, `tools/fg_render.py`). 척측 카메라는 소켓 기준으로 만들어 v01과 v02에서 같다.
  - `FG_Compare_v01_vs_v02_close1_pose0.png`, `FG_Compare_v01_vs_v02_close1_pose1.png`: FP 확대, 손바닥쪽, 엄지쪽, 척측 시점.
  - `FG_Close_open_half_full_v01_vs_v02_pose0.png`: GRIP CLOSE 0, 0.5, 1.
  - `FG_v02_close_sequence_pose0.png`: GRIP CLOSE 0, 0.5, 0.7, 0.85, 1.
  - `FG_v02_pose_transition_FP.png`: SWORD POSE 0~1.
  - 원본 프레임은 `cycles/`에 있다.

**한계**
- 검지 가운데 마디는 1.08 mm 떠 있다. 카타나 그립에서 검지가 가장 가볍다는 점을 반영해 누름 목표를 가장 작게 잡았기 때문이다. 엄지 CMC는 손잡이와 1.9 mm 떨어져 있다.
- 로우폴리라 엄지 IP를 42° 굽히면 관절 안쪽이 각지게 접혀 보인다. 자기교차는 없다.
- 근육 긴장, 손등 힘줄, 살이 눌려 옆으로 부푸는 표현은 넣지 않았다. 부피를 과장하지 않으려고 접촉면만 평평하게 했다.
- 손을 펴면 손바닥에 얕은 대각선 홈(seat)이 보인다.
- '단단해 보이는지'는 주관적 판단이다. 수치와 같은 카메라 비교 이미지로는 접촉이 늘고 틈이 줄었다는 것만 확인했고, 최종 판정은 사용자에게 맡긴다.
- 엔진 임포트와 Unity는 확인하지 않았다.

## 7. 오른팔 연결 + IK 리그 (RArm_SwordRig_v01, 2026-11-11)

**상태:** 검수용 1차 구현 + 조작 안정성 수정(2026-11-11 2차, §7.10). 범위는 로우폴리 오른팔 연결, IK·팔꿈치 pole 조작, 네 자세의 가동범위 검수까지다. 공격 타이밍, 애니메이션 제작, Unity, 최종 하이폴리, 유료 생성은 하지 않았다. **forward 프리셋은 잠정값이며 최종 기준이 아니다**(아래 '전방 자세'). 두 전방 후보(16°/0°)는 사용자 결정(board decision-mwbq76ml-ner3i) 전까지 둘 다 남겨 둔다.

**파일:** `ArtSource/Arms/RArm_SwordRig/RArm_SwordRig_v01.blend`
- 씬은 `RArm_SwordRig`, 리그는 `RArm_Rig`, 메시는 `RArm_Mesh`(손과 팔이 이어진 단일 메시)다. 검 `Katana_Cyber_v01`은 v02와 같다.
- v02(§6) 파일을 열어 변환한 뒤 새 이름으로만 저장했다.
- 원본 4개의 작업 전후 SHA-256이 같다(`evidence/source_hashes_before.txt` / `_after.txt`): v02, v01, `RHand_FistRig_v01.blend`, 검 GLB.

### 7.1 사용법

1. **파일 열기.** 파일은 `RArm_Rig`가 **Pose Mode**이고 `IK_Hand.R`이 선택된 상태로 열린다. Properties는 Object Constraint 탭이다.
2. **IK 컨트롤**
   - `IK_Hand.R`: 손목의 노란 원과 축이다. G를 누르면 손과 검이 이동하고, R을 누르면 회전한다. 팔은 IK로 따라온다.
     - 손목 한계를 넘는 회전을 요청하면 손은 한계에서 멈추고, 못 따라간 각도는 `IK turn gap (deg)`에 나온다. 다른 해로 뒤집히지 않는다(§7.4 '손 방향', §7.7 '손목 연속성').
   - `IK_ElbowPole.R`: 팔꿈치 너머의 초록 마름모다. G를 누르면 어깨-손목 선을 축으로 팔꿈치가 돈다.
   - 두 컨트롤에서 Alt+G / Alt+R을 누르면 현재 프리셋 위치로 돌아간다.
3. **다이얼** (Object Constraint 탭, Evaluation Time)
   - `GRIP CLOSE  0=open  1=sword grasp`: v02와 같다.
   - `SWORD POSE  0=normal  1=forward`: IK 타깃과 pole의 프리셋을 normal에서 아래 스위치가 고른 전방까지 옮긴다. 경로 전체가 손목 한계 안이고 팔꿈치가 뒤집히지 않는다.
     - 0.25 / 0.5 / 0.625 / 0.75의 경유점은 두 후보가 같다. 그래서 0~0.75에서는 두 후보의 자세가 똑같다.
     - exact 쪽은 0.75~1에서 자기 경유점 nx1(0.875), nx2(0.9375)를 지나며 팔꿈치를 위로 넘겨 든다(swivel 84°→127°→148°→169°).
   - `FWD SWITCH <.5 view >=.5 exact`: 전방 후보를 고르는 **스위치**다. 섞지 않는다. **두 후보 모두 잠정값이며 사용자 결정을 기다린다**(§7.6).
     - 0.5 미만이면 view다. 칼날이 카메라 축에서 16.1° 벌어진다. 손은 화면 오른쪽 위에 오고 아래팔이 보인다.
     - 0.5 이상이면 exact다. 칼날이 카메라 축과 0.00°다. 팔꿈치가 들리고 아래팔이 화면 위쪽을 덮는다.
     - 값 사이를 보간하지 않는다. 0.5에서 한 번에 바뀐다.
     - SWORD POSE가 0.75 이하이면 바꿔도 자세가 그대로다. 0.75보다 크면 다른 후보 경로의 같은 위치로 한 번에 바뀐다. SWORD POSE 1에서 바꾸면 손이 61.7°, 팔꿈치가 228 mm 옮겨진다. 바꾸는 순간의 이 이동은 의도한 선택 전환이다.
     - 이전 판의 `FORWARD VARIANT 0=view 1=exact`(0.45~0.5에서 두 자세를 섞음)를 대체한다.
   - `SWING CHECK 0=off .5=ready 1=end`: 0.5는 화면 오른쪽 위의 준비 자세, 1은 화면 왼쪽 아래의 종료 자세다.
     - 0은 꺼짐이다. 이때는 SWORD POSE가 자세를 정한다.
     - 0→0.25에서는 SWORD POSE 쪽 자세를 자기 경로를 따라 normal까지 되돌린다. 전방 자세에서 시작하면 팔이 SWORD POSE 경로를 거꾸로 4배 속도로 지나간다. SWORD POSE 0에서는 이 구간에서 아무것도 움직이지 않는다.
     - 0.25→0.5에서 normal을 ready로 섞는다(Action 제약 mix REPLACE). 0.5 이상에서는 SWORD POSE와 FWD SWITCH 값과 상관없이 SWING CHECK가 자세를 정한다.
     - 0.5→1은 ready에서 finish로 가는 진단용 보간이며 애니메이션이 아니다.
     - 네 번째 패널은 Properties를 아래로 스크롤해야 보인다.
   - **0° 후보 재현:** `SWORD POSE`=1, `FWD SWITCH`=1, `SWING CHECK`=0으로 둔다. 16° 후보는 `FWD SWITCH`=0이다.
4. **판독값** (Object Properties > Custom Properties, 접힌 패널을 펼친다. 모두 드라이버로 읽기 전용이다)
   - `IK reach gap (mm)`: 타깃과 실제 손목 사이 거리다. 팔이 닿지 않으면 0보다 커진다. 팔은 늘어나지 않는다.
   - `IK turn gap (deg)`: 손목 굴곡·편위 또는 아래팔 회전 한계에 걸려 손이 타깃 방향을 다 따라가지 못한 각도다.
     - 타깃 위치만 옮겨도 아래팔 방향이 바뀌므로 0보다 커질 수 있다. 예를 들어 normal에서 타깃을 왼쪽 위로 옮기면 척측 편위 한계(35°)에 걸려 5.1°가 나온다.
   - `mech SWORD POSE cap (driven)`: SWING CHECK의 내부 장치다(위 0→0.25 구간). 조작용이 아니다.
5. **소유 관계**
   - 프리셋은 숨긴 `PRESET_Hand.R` / `PRESET_ElbowPole.R`이 가진다. `IK_*` 컨트롤은 그 자식이고 사용자 오프셋만 가진다.
   - 그래서 다이얼과 수동 조작이 서로 다투지 않는다. 오프셋을 준 채 SWORD POSE를 0→1→0으로 바꿔도 손목은 같은 자리로 돌아온다(편차 0.0000 mm).
   - 팔 본은 IK와 제약으로 움직이므로 직접 포즈하지 않는다.
6. **RNA 경로**
   - `bpy.data.objects["RArm_Rig"].constraints["SWORD POSE  0=normal  1=forward"].eval_time`
   - `bpy.data.objects["RArm_Rig"].constraints["FWD SWITCH <.5 view >=.5 exact"].eval_time`
   - `bpy.data.objects["RArm_Rig"].constraints["SWING CHECK 0=off .5=ready 1=end"].eval_time`
   - `bpy.data.objects["RArm_Rig"].pose.bones["IK_Hand.R"].location` / `.rotation_quaternion`
   - `bpy.data.objects["RArm_Rig"].pose.bones["IK_ElbowPole.R"].location`
   - 파일 안 텍스트 `README_ArmRig`에도 같은 내용이 있다.

### 7.2 치수와 근거

- **팔 길이**(관절 중심 사이)
  - 위팔(어깨 관절 → 팔꿈치)은 **0.310 m**, 아래팔(팔꿈치 → 손목 피벗 = Hand.R head)은 **0.250 m**다. 최대 도달 거리는 0.560 m다.
  - 근거:
    - v02 손 길이는 손목 피벗에서 중지 끝까지 186 mm다.
    - 눈높이는 1.60 m다.
    - Drillis·Contini/Winter 신장 비율(손 0.108 H, 아래팔 0.146 H, 위팔 0.186 H, 눈높이 ≈0.936 H)을 적용하면 두 값 모두 H ≈ 1.71 m를 준다.
    - 이 비율로 계산하면 아래팔은 0.250 m, 위팔은 0.318 m다. 위팔은 견봉이 아닌 관절 중심 기준이므로 0.310 m로 잡았다.
  - 스케일 스트레치는 없다. IK 스트레치는 끈 상태(`use_stretch` 꺼짐, `ik_stretch` 0)이고, 모든 측정에서 본 길이가 0.3100/0.2500으로 일정했다.
- **어깨 기준점** `Shoulder_Root.R`
  - 고정 FP 카메라(눈 (0, 0, 1.6), +Y를 봄, VFOV 60°) 기준으로 오른쪽 0.195 m, 뒤 0.07 m, 아래 0.20 m다. 월드 좌표는 (0.195, −0.07, 1.40)이다.
  - 몸통은 모델링하지 않았다. 어깨 끝은 둥근 캡으로 닫았다.
  - 자세 설계에서는 머리·목·가슴을 단순 프록시로 두고 검과 팔이 그 안으로 들어가지 않게 했다. 이 프록시는 검수 조건일 뿐 파일에는 없다.
- **손 변환:** v02의 손·검 상대 배치는 그대로다. 리그 오브젝트를 월드 원점에 두고, 손 전체를 강체 변환(`ra_rebase_matrix_from_v02_rig_space`)해 normal 자세 팔의 중립 손목 위치에 놓았다.

### 7.3 메시

- **정점·면 수:** 정점 1,193, 면 1,204(quad 1,178, 삼각형 26), 삼각형 2,382개다.
  - 손 부분: v02 손 786개에서 손목 캡 내부 정점 10개를 지운 776개다. v02 정점 순서를 유지한다.
  - 팔 부분: 417개다.
- **연결:** 손목 단면 캡 면 22개를 지웠다. 남은 26정점 경계 루프에서 팔 링을 이어 붙였다(weld와 같은 공유 정점).
  - 경계 0, non-manifold 0인 닫힌 메시다.
  - 첫 3개 링은 손목 단면 형태(29.0×12.2 mm 반폭)에서 타원으로 점차 바뀐다.
- **링 구성** (반폭 mm, 굽힘 평면 × 팔꿈치 힌지 축)
  - 손목 쪽: 원래 토막 링 0.035 m(29.0×12.2)부터 아래팔 0.065(30.5×17.5), 0.100(32×23), 0.140(34×28), 0.180(34.5×31)
  - **팔꿈치 루프 3개:** e1 +35 mm(32×32.5), e2 관절(30×34, 굽힘 이등분면, 반폭은 1/cos로 보정), e3 −35 mm(32.5×35)
  - 위팔: 0.08(36×36), 0.14(40×37), 0.20(41×38), 0.25(43×41), 0.29(46×45), 0.31 어깨 관절(48×47)
  - 어깨 돔 링 3개와 꼭짓점 1개
  - **손목 루프:** v02 손의 y=0 루프에 위 토막 링과 0.065 링을 더했다.
- **웨이트:** 빈 정점은 0개이고, 모든 정점의 합이 1.000이다.
  - 아래팔은 회전이 팔꿈치 0에서 손목 1까지 나뉘도록 `Forearm.R` → `ForearmTwist_Mid.R`(50%) → `ForearmTwist_Wrist.R`(100%)로 이어지게 섞었다.
  - 팔꿈치 루프는 위팔/아래팔을 0.2/0.5/0.8로 섞는다.
  - v02의 `Forearm_Stump.R` 그룹은 `ForearmTwist_Wrist.R`로 이름만 바꿨다. 손목 굽힘 블렌드(y −16~+2 mm)는 그대로다.
  - Armature 모디파이어의 Preserve Volume(DQ)은 v02 그대로 켜 두었다.
- **셰이프 키:** `FG_GripConform`은 그대로다. 팔 정점의 오프셋은 0이다(검증: 팔 정점 중 움직인 것 0개).
- **UV:** 손 섬은 0.443배로 줄여 u, v ≤ 0.45에 두었다. 팔은 원통 하나로 펴서 u 0.54~0.96, v 0.01~0.86에 두었다. 두 섬은 겹치지 않는다.
  - 텍셀 밀도는 손과 팔 모두 1.41 UV/m로 같다.
  - 재질은 `M_RHand_Skin` 하나다.

### 7.4 본, 제약, 관절 범위 (초기값)

- **팔 체인**
  - `Shoulder_Root.R`(고정, 숨김) → `UpperArm.R` → `Forearm.R`(IK, chain 2) → `ForearmTwist_Wrist.R` → `Hand.R`
  - `ForearmTwist_Mid.R`, `ForearmTwist_Wrist.R`, `MCH_WristAim.R`(숨김, 변형 안 함)는 `Forearm.R`의 자식이다.
- **IK**
  - 설정: 타깃 `IK_Hand.R` head(손목 피벗), pole `IK_ElbowPole.R`, pole_angle −90°(normal 자세 팔꿈치 오차 0.00 mm), 반복 500회다.
  - 팔꿈치는 `Forearm.R` X축 힌지다(Y·Z 잠금).
  - 굴곡 범위는 **0~125°**다. 이 메시는 125°까지 자기교차가 0이고 130°에서 8건이 생긴다. 125°는 연조직 접촉을 대신하는 메시 한계값이며 뼈 기준 해부학 한계가 아니다.
  - 어깨에는 IK 각도 제한을 두지 않았다. 팔꿈치 방향은 pole로 정한다.
- **손 방향** (2차 수정, §7.10). 요청 방향을 아래팔 회전과 손목 swing으로 나눠서 따로 제한한다.
  1. `MCH_WristAim.R`이 Copy Rotation으로 `IK_Hand.R`의 월드 방향을 그대로 받는다. 이 본의 로컬 회전 R이 '요청된 손목'이다(기준은 Hand.R rest).
  2. `ForearmTwist_Wrist.R` / `ForearmTwist_Mid.R`의 Transformation 제약이 R의 Swing+Twist Y 비틀림 τ를 읽는다. −80~+80°로 잘라서 각각 100% / 50%를 준다. 범위 밖 입력은 끝값에 멈춘다.
  3. `Hand.R`은 `ForearmTwist_Wrist.R`의 자식이다. Damped Track으로 손가락 축(Y)만 요청 방향(`MCH_WristAim.R` 꼬리)으로 최단 회전한다. 그래서 Hand.R 로컬 회전은 비틀림 없는 순수 swing이다.
  4. 그 swing에 Limit Rotation(Local, Euler `XYZ`, X·Z만 제한, Y 자유)을 건다.
  - **아래팔 회내/회외 (τ):** −80°(회내) ~ +80°(회외)
  - **손목 굴곡/신전 (swing X):** +70° 굴곡 ~ −60° 신전
  - **편위 (swing Z):** +35° 척측 ~ −20° 요측
  - 기준(0)은 rest 자세다. 손목은 곧고, 아래팔은 중립이다(아래팔이 앞을 향할 때 엄지 쪽이 위).
  - Hand.R 축: X는 엄지(요측), Y는 손가락, Z는 손바닥이다. 이 축과 부호는 v02 리그에서 실측했다.
  - 한계 안의 요청은 손이 정확히 따라간다(R = Ry(τ)·swing, 오차 0). 다섯 프리셋과 모든 경유점은 새 분해로도 한계 안이다(§7.5 표).
  - 1차의 Euler `XZY` 한 번 분해에서는 편위 요청이 90°(한계보다 55° 큰 값)를 지나면 Euler 해가 다른 가지로 바뀌어 손이 튀었다. 순수 swing의 Euler XYZ는 swing이 180° 미만이면 가운데 축 |Y|가 90° 미만이라 이런 가지 전환이 없다. 남은 불연속은 §7.7 '손목 연속성'과 §7.9에 적었다.
- **아래팔 비틀림 분산:** 위 2번이다. 요청 비틀림을 잘라서 Mid 본에 50%, Wrist 본에 100%를 준다.
- **제거한 것:** v02의 SWORD POSE 본 제약 2개, 그 드라이버 2개, 액션 `SG_PoseForward`, 본 `Forearm_Stump.R`이다. 같은 본에 옛 포즈와 IK가 함께 걸리지 않는다.
- **새로 만든 것:** 프리셋 액션 `RA_Preset_SwordPose`(view), `RA_Preset_SwordPose_Exact`, `RA_Preset_SwingCheck`를 새로 만들었다. 이 액션들은 PRESET 본의 Action 제약으로 걸린다.
  - SWORD POSE 두 제약의 eval_time은 MIN 드라이버로 `min(SWORD POSE, mech SWORD POSE cap)`이다. cap은 SWING CHECK 0→0.25에서 1→0이 된다.
  - 두 제약의 influence는 `FWD SWITCH`의 CONSTANT 키로 정한다. 0.5 미만은 view 1 / exact 0이고, 0.5 이상은 그 반대다.
  - SWING CHECK 제약은 mix REPLACE다. influence는 SWING CHECK 0.25→0.5에서 0→1이다.
  - Blender 5가 새 드라이버 곡선에 넣는 기본 키 (0,0),(1,1)은 지우고 매핑 키만 남겼다.
- **드라이버:** 31개다. AVERAGE 27개, MIN 4개이며 Python 식은 0개다. 자동 실행을 꺼도 작동한다.
- **본 컬렉션**
  - 보이는 컬렉션: `Arm IK Controls`, `Hand Fingers`
  - 숨긴 컬렉션: `Arm Deform (constraint driven)`, `Mechanism (presets, root, socket)`

### 7.5 자세 (카메라 좌표 = 월드 − 눈, m. 검증 로그 실측값)

손목 회전 / 굴곡 / 편위는 §7.4의 새 분해(Swing+Twist τ, swing의 Euler XYZ X / Z)로 잰 값이다. 1차 문서의 Euler XZY 값과 정의가 달라서 숫자가 조금 다르다. 자세 자체는 1차와 같다.

| 자세 | 다이얼 | 손목 피벗 | 팔꿈치 | 팔꿈치 굴곡 | swivel | 손목 회전 / 굴곡 / 편위 (°) | 화면 손목 (NDC) | 칼날 방향 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| normal | POSE 0 | (0.267, 0.425, −0.189) | (0.353, 0.195, −0.232) | 53.7° | 72° | +55.6 회외 / −1.4 / +30.9 척측 | (0.61, −0.77) | v02에서 4.2° 차이 |
| forward (잠정) | POSE 1 | (0.290, 0.376, 0.094) | (0.314, 0.160, −0.030) | 28.8° | 96° | −53.1 회내 / +18.8 / +33.2 척측 | (0.75, 0.43) | 카메라 정면에서 16.1°, 칼끝 화면 (0.18, −0.05) |
| ready (오른쪽 위) | CHECK 0.5 | (0.116, 0.366, 0.066) | (0.211, 0.229, −0.121) | 45.6° | 40° | +36.7 / +19.4 / +20.4 | (0.31, 0.31) | 위·뒤·왼쪽 (−0.25, −0.35, 0.90) |
| finish (왼쪽 아래) | CHECK 1 | (−0.068, 0.398, −0.126) | (0.110, 0.224, −0.152) | 29.4° | 96° | −24.6 / +29.3 / +12.1 | (−0.17, −0.55) | 왼쪽·아래 (−0.80, −0.11, −0.59) |
| forward_exact (잠정 후보) | POSE 1 + FWD SWITCH 1 | (−0.020, 0.300, 0.146) | (0.100, 0.113, 0.032) | 21.5° | 169° | −53.7 회내 / +12.3 / +33.2 척측 | (−0.06, 0.84) | 카메라 정면과 0.00° |

- 네 자세 모두 타깃 오차 0.00 mm / 0.00°이고, 판독값도 0이다. 모두 관절 한계 안에 있다.
- 네 자세 모두 다음 교차가 0건이다: 메시 자기교차, 팔과 손, 메시와 검.
- 팔과 검의 최소 간격은 64~83 mm다. 손과 검의 최소 간격은 0.125 mm로 v02와 같다.
- **ready·finish 위치:** 손 피벗이 화면 안에 들어오도록 정했다. finish는 주먹이 화면 아래에 잘리지 않도록 NDC z ≥ −0.55로 올렸다.
- **normal:** v02의 칼날 방향을 4.2° 안에서 유지했다. 대신 칼날 롤(날 방향)이 34° 바뀌었다. 손목 위치도 옮겼다.
- **설계 방법**(`tools/ra_design.py`): 2본 팔을 해석적으로 풀어 다음 항목을 함께 점수화하고 탐색했다.
  - 변수: 손목 위치, swivel 360°, 칼날 축 롤, 칼날 방향 원뿔
  - 점수 항목: 손목 각도, 팔꿈치 굴곡, 몸 프록시와의 간격, 화면 위치
- **SWORD POSE 경유점:** 한계 안의 경유 타깃을 키로 넣었다.
  - 0.25/0.5/0.625/0.75(nf25~nf75)는 두 후보가 같이 쓴다. 0→1 view 경로 전 구간에서 `IK turn gap`이 0이다. 경유점이 없을 때는 0.6 부근에서 척측 한계에 걸려 최대 18.9° 벌어졌다.
  - exact 쪽은 0.75 이후에 nx1(0.875, swivel 126.5°), nx2(0.9375, swivel 147.8°)를 지난다. `ra_design.py -- expath`로 만들었다.
    - 방법: nf75→forward_exact 사이를 키 보간 그대로 샘플링하며 검사한다. 위반 구간에는 직선 보간에서 가장 덜 벗어나는 한계 안 경유점을 이분법으로 넣는다.
    - 검사 조건: 손목 τ ±76°, 굴곡 −56~66°, 편위 −17~33.5°, swivel 변화 4°/샘플 미만, 팔·검과 몸 프록시 간격, 손목 화면 NDC z ≤ 0.97
    - 결과: τ −53.7~−48.9°, 굴곡 9.7~16.4°, 편위 27.7~33.3°, 팔꿈치 굴곡 21.5~34.2°, swivel 84→169° 단조, 손목 NDC z 최대 0.91
    - 키 간격은 각 구간의 이동량(swivel, 손 회전, 손목 이동/5 mm 중 최대)에 비례하게 잡았다. 그래서 0.75~1의 팔꿈치 회전 속도가 고르다.
  - 1차의 exact 경유점 ne25~ne75는 각 키를 따로 풀어서 swivel 54°→182°, τ +70°→−60°로 튀었다. 그래서 지웠다.
  - SWING CHECK는 0.75에 경유점 1개를 넣었다.
- **최종 렌더 해석**
  - 1인칭 고정 카메라에서 팔이 화면 가장자리에 가깝게 크게 보이는 것은 정상이다. 어깨가 눈 바로 옆(0.2 m)에 있기 때문이다.
  - ready에서는 칼날이 위·뒤로 서 있어 날 대부분이 화면 위로 나간다.
  - finish에서는 칼끝이 화면 왼쪽 아래 밖으로 나간다.
  - 이 두 가지는 고정 어깨와 손목 가동범위 안에서 정한 자세의 결과다. 화면 구도를 맞추려고 팔을 늘리거나 카메라를 돌리지 않았다.

### 7.6 전방 자세 — 아직 정하지 않은 tradeoff (사용자 판단 필요)

- **그립 기하** (`evidence/RA_Geometry_grip74_sheet.png`)
  - 승인 그립의 칼날 축은 Hand.R 좌표로 (0.961, 0.276, 0.000)이다.
  - 손가락 축(손목이 곧을 때의 아래팔 축)과 **74.0°**를 이루며 손바닥 평면 안에 있다(평면 밖 0.0°). 너클 라인과는 9.4°다.
  - 따라서 손목 각도별 효과는 다음과 같다.
    - 척측 편위 d는 칼날과 아래팔 사이 각을 74−d로 줄인다.
    - 굴곡/신전은 이 각을 키우기만 한다.
    - 회내/회외는 칼날을 아래팔 축 둘레로 돌리기만 한다.
- **정면 0° 가능 여부** (`evidence/RA_forward_sensitivity_log.txt`)
  - 결론: 칼날을 카메라 정면과 정확히 평행하게 둘 수 있다. 다만 팔꿈치를 들어야 하고, 회내가 한계에 닿는다.
  - 탐색 조건: 칼날을 카메라 정면과 정확히 평행하게 둔다. 손 피벗은 화면 안, 팔꿈치는 15° 이상, 도달은 98.5% 이하, 몸 프록시와는 비충돌이다. swivel은 360° 전부 탐색했다.
  - 기준 팔에서는 0° 해가 있다. 팔꿈치를 든 자세(swivel 160°)이고, 손은 화면 상단(−0.27, 0.76)에 온다. 이때 회내 79.7°(한계 80°), 굴곡 46°, 척측 30°다.
  - 어깨 ±4 cm 27조합 중 22개, 팔 길이 0.30/0.24 · 0.32/0.26 · 0.33/0.27, 척측 40°나 회내 90°로 넓힌 경우에서도 위반이 0이다.
  - 어깨 −4 cm(x) / −4 cm(y) 등 5개 조합에서는 위반이 1.7~6.9°다.
  - '편한' 한계(회내 60°, 척측 30°, 굴곡 ±30°)를 쓰면 위반이 4.7°다.
- **0° 후보 `forward_exact`** (잠정 후보, `FWD SWITCH`=1로 재현, `evidence/RA_FP_forward_options_sheet.png`, 정사영 시트에 포함)
  - 측정값: 오차 0.00°, 회내 53.7°, 척측 33.2°, 굴곡 12.3°다(§7.4의 새 분해).
  - 팔꿈치 굴곡은 21.5°, swivel은 169°로 팔꿈치가 들려 있다. 도달은 98%다.
  - 손이 화면 상단(−0.06, 0.84)에 오고, FP 화면 위쪽을 아래팔이 덮는다.
  - SWORD POSE로 가는 경로: 0.75까지는 16° 후보와 같고, 그다음 팔꿈치를 위로 넘겨 든다(§7.5 'SWORD POSE 경유점', `evidence/RA_Transitions_exact_side_sheet.png`).
- **16° 후보 `forward`** (잠정 후보, `FWD SWITCH`=0, 파일의 기본값)
  - 칼끝이 화면 중앙 근처에 오고, 손이 화면 오른쪽 위에 보인다.
  - 기본값이 0인 것은 열었을 때의 상태일 뿐, 최종 선택이 아니다.
- **사용자가 정할 것:** 0° 정면과 FP 가시성 중 무엇을 우선할지. 정해지면 쓰지 않는 쪽은 `ra_build.py`에서 지우고 다시 빌드한다.

### 7.7 검증 (실행한 것만, `evidence/RA_verify_log.txt`, `RA_verify.json`)

- **재열기:** `--disable-autoexec`로 다시 열었다.
  - Python 자동 실행은 False다.
  - Pose Mode에서 활성 본은 `IK_Hand.R`, Properties 탭은 `CONSTRAINT`다.
  - 드라이버 31개가 모두 valid다. AVERAGE 27개, MIN 4개이고 Python 식은 0개다.
  - Hand.R Limit Rotation은 Euler `XYZ`, legacy 동작 꺼짐, X −60~70°, Z −20~35°다.
  - 옛 SWORD POSE 본 제약과 `Forearm_Stump.R`은 남아 있지 않다.
  - 원본 4개의 SHA-256이 `source_hashes_before.txt`와 같다(로그 맨 앞).
- **v02 그립 보존:** 평가된 정점을 포즈된 Hand.R 공간에서 비교했다. 조건은 GRIP CLOSE 0 / 0.5 / 0.7 / 1, normal·forward다.
  - 손목 웨이트가 없는 손 정점 724개는 최대 0.0018 mm 차이다.
  - 검의 Hand.R 상대 행렬 차이는 최대 1.2e-6이다.
  - 손목 블렌드 정점은 최대 16.6 mm까지 움직인다. 새 손목 각도대로 굽힌 결과다.
- **GRIP CLOSE 스윕:** 0~1(0.1 간격 + 0.85)을 다섯 자세 모두에서 돌렸다. 손 자기교차와 손-검 교차는 모두 0이다.
- **컨트롤 실제 조작**
  - IK_Hand.R을 월드 ±6 cm(x/y/z) 옮기면 손목이 정확히 같은 양(0.0600 m)만큼 움직이고, 오차는 0이다.
  - IK_Hand.R을 회전하면 칼날 방향이 바뀐다(+30° X에서 8.2°, −20° Z에서 20.0°, −40° Y에서 38.4°). 세 경우 모두 한계 안이라 turn gap은 0.00°다.
  - IK_ElbowPole.R을 ±0.10 m 옮기면 swivel이 72°에서 75.0° / 67.5°로 바뀌고, 손목은 움직이지 않는다.
  - 오프셋을 준 채 SWORD POSE를 0→1→0으로 바꿔도 손목은 0.0000 mm 차이로 같은 자리에 돌아온다.
- **도달 한계**
  - 타깃을 어깨에서 0.56, 0.58, 0.60, 0.75 m에 두면 판독 gap이 각각 0.3, 20.3, 40.3, 190.3 mm다.
  - 본 길이는 그대로이고 swivel도 72°로 유지된다.
- **완전히 펴지는 구간:** 타깃을 0.54→0.60 m로 2 mm씩 옮겼다.
  - swivel 변화는 0.00°이고 pole 쪽에서 뒤집히지 않는다.
  - 굴곡이 0.26°에 가까워질 때 팔꿈치는 한 단계에 최대 22.9 mm 이동한다. 기하적으로 정상인 특이점 근처 거동이다.
- **pole 360° 회전:** pole을 15°씩 돌리면 swivel이 매번 −15°씩 단조롭게 따라온다. 뒤집힘은 없다.
- **팔꿈치 굴곡 30~150° 요청**
  - 125° 이내에서는 자기교차가 0이다. 요청이 125°를 넘으면 125°에서 멈추고 gap이 드러난다(150° 요청 시 107.9 mm).
  - DQ 블렌드라 팔꿈치 e2 링의 관절 중심 반경은 전 구간에서 ×1.00이다(부피 손실이나 꺾임 없음).
- **아래팔 비틀림 분산:** 타깃을 아래팔 축 둘레로 −60° 돌렸다.
  - 링별 회전은 토막 −60.0°, 0.065 m −49.9°, 0.100 m −38.0°, 0.140 m −24.5°, 0.180 m −11.0°, 팔꿈치 0°다.
  - +30°·+60° 요청은 회외 한계(+80°)에서 멈춘다. Mid 본은 +40°, Wrist 본은 +80°다.
- **손목 범위 표:** 타깃을 X·Z·Y 축으로 −160~+160°(20° 간격) 돌렸다. 요청값, 실제값, turn gap(판독값과 같음), 팔-검 교차를 적었다. 팔-검 교차는 모든 칸에서 0이다.
- **손목 연속성** (2차 수정의 핵심 검증, `evidence/RA_ROM_wrist_overlimit_sheet.png`)
  - 방법: 세 프리셋(normal, forward, forward_exact)에서 IK_Hand.R을 축 7개(X, Z, Y, X±Z, Y+Z, X+Y)로 −180~+180°를 1° 간격으로 돌렸다. 모두 7,581 샘플이다.
    - 손이 1° 요청에 3° 넘게 돌면 그 구간을 0.05°로 다시 나눴다. 이때 0.05°에 2° 넘게 돌면 '점프(불연속)'로 센다.
  - 한계 안의 요청: 손 회전 속도는 요청의 최대 1.08배다(한계 경계를 스칠 때 포함).
  - 한계를 30°까지 초과한 요청: 최대 1.85배다.
  - 30~60° 초과한 요청: 최대 2.75배이고, 점프가 없다.
  - 60~99° 초과한 요청: 최대 18.9배다. 이 구간 끝쪽에서 아래 특이 요청 점프가 시작된다.
  - 점프는 모두 27회다. 가장 한계에 가까운 점프도 83.1° 초과한 요청에서 났다.
    - 27회 모두 swing-twist의 특이 요청에서만 났다. 하나는 요청 비틀림이 ±180°를 지나는 경우(아래팔 회전 한계보다 100° 큰 쪽)이다. 다른 하나는 요청 손가락 축이 거의 뒤를 향하는 경우(요청 swing ≥ 165°)이다.
    - 그 밖의 점프는 0회다.
  - 판독값 `IK turn gap`과 실제 각도 차이의 오차는 최대 0.07°다. 손목 위치 gap은 모든 샘플에서 0.00 mm다.
  - **신고된 결함 재현 조건**(normal에서 Z축 −150~+150°, 1° 간격)
    - 요청 편위 −119~+175°가 실제 −20~+35°로 묶인다.
    - 요청 편위 90.9°(한계 +55.9°)에서도 실제는 35.0°, gap은 55.9°다. 1차에서 손이 튀던 지점이다.
    - 요청 swing 120° 이하에서 손 회전 속도는 최대 1.00배다.
    - 점프는 요청 swing 178°(+148°)에서만 났다.
- **다이얼 전환** (0.025 간격, FWD SWITCH는 0.05 간격. 단계마다 타깃 오차, swivel 변화, 팔꿈치 이동, 손 회전, 메시·검 교차, 드라이버 재평가 차이를 쟀다)
  - SWORD POSE view 0→1: gap 0, swivel 62~98°(단계당 최대 3.3°), 손 회전 최대 7.7°
  - SWORD POSE exact 0→1: gap 0, swivel 62→169° 단조(단계당 최대 8.7°), 팔꿈치 단계당 최대 32 mm, 손 회전 최대 7.9°
    - 1차의 신고 결함(0.5~0.6 팔꿈치 아래→위 뒤집힘, turn gap 18.4°)은 더 이상 없다.
  - SWING CHECK(POSE 0) 0→1: gap 0, 손 회전 최대 5.9°. 0~0.25는 움직이지 않는다.
  - SWING CHECK(POSE 1 view) 0→0.5: gap 0, 손 회전 최대 28.0°/0.025. 경로를 4배 속도로 되감기 때문이다.
  - SWING CHECK(POSE 1 exact) 0→0.5: gap 0, swivel 169→40°, 손 회전 최대 28.6°/0.025
    - 0.0025 간격으로 다시 돌린 0→0.25에서는 손 회전이 최대 3.2°, swivel이 최대 3.5°다. 점프가 아니라 빠른 연속 이동이다.
    - 같은 조건을 동시 섞기(되감기와 ready 섞기를 함께)로 시험하면 0.075에서 손이 54° 튀었다. 그래서 순차 방식을 택했다.
  - FWD SWITCH 0→1: SWORD POSE 0.5와 0.75에서는 움직이는 단계가 0이다. SWORD POSE 1에서는 0.5에서 한 번 바뀐다(손 61.7°, 팔꿈치 228 mm). 의도한 스위치다.
  - 모든 전환에서 타깃 오차 0.00 mm / 0.00°, 메시 자기교차·팔-손·메시-검 교차 0이다. 같은 다이얼 값을 다시 평가해도 손목 차이가 0.0000 mm다(cap 드라이버 순서 문제 없음).
- **실제 UI:** GUI Blender에서 `--disable-autoexec`, `--enable-event-simulate`로 15개 상태를 캡처했다. 저장은 하지 않았다(`evidence/ui/`, `UI_screenshot_log.txt`). 모든 상태에서 Python 자동 실행은 False다.
  - 처음 연 화면과 개요 시점(본 이름 표시)을 찍었다.
  - 타깃 이동·회전, pole 이동, 다이얼 값, FWD SWITCH exact를 찍었다.
  - exact 경로 0.875에서 팔꿈치가 위로 넘어가는 장면과 exact에서 SWING CHECK 0.125로 되감는 장면(cap 0.5)도 찍었다.
  - 판독값: 도달 실패 때 `IK reach gap` 175.48 mm, 손목 한계 초과(Z +60°) 때 `IK turn gap` 55.91°다.
- **증거 이미지:** `ArtSource/Arms/RArm_SwordRig/evidence/`
  - 2차에서 새로 만든 시트: `RA_FP_four_poses_sheet.png`(Cycles 48spp), `RA_FP_forward_options_sheet.png`, `RA_Transitions_sheet.png`, `RA_Transitions_exact_side_sheet.png`, `RA_ROM_wrist_overlimit_sheet.png`, `RA_UI_sheet.png`
  - 1차 시트를 그대로 둔 것: `RA_World_orthos_sheet.png`(side·front·top), `RA_Joints_{normal,forward,ready,finish}_sheet.png`(팔꿈치 안·밖, 손목 손등·손바닥·척측), `RA_ROM_controls_sheet.png`, `RA_ROM_limits_sheet.png`, `RA_Geometry_grip74_sheet.png`
    - 이 시트들의 프리셋 자세와 한계 안 조작은 2차에서 바뀌지 않았다. 원본 프레임은 2차 파일로 `render/`에 다시 렌더했다.

### 7.8 재현 순서 (`ArtSource/Arms/RArm_SwordRig`에서 실행)

1. `blender -b --factory-startup --disable-autoexec ../../Hands/RHand_SwordGrips/RHand_SwordGrips_v02.blend --python tools/ra_v02_ref.py`
2. `... v02.blend --python tools/ra_design.py -- normal forward ready finish write`
3. `... -- mid write merge`
4. `... -- fexact write merge`
5. `... -- expath write merge`: exact SWORD POSE 경로의 경유점 nx1, nx2를 만든다. 옛 ne25~ne75는 이때 지운다.
   - 결과는 `work/design.json`, 기록은 `work/design_log.txt`다.
   - 민감도 분석은 `-- sens`로 따로 돌린다.
6. `blender -b --factory-startup --python tools/ra_build.py -- load rebase rig mesh controls scene save`
   - 보호 대상 원본 경로로는 저장을 거부한다. 로그는 `evidence/RA_build_log.txt`다.
7. `blender -b --factory-startup --disable-autoexec RArm_SwordRig_v01.blend --python tools/ra_verify.py`
8. `... --python tools/ra_render.py -- evidence/render WB 100 @tools/ra_render_jobs_wb.txt`
   - Cycles는 `CY 100 @tools/ra_render_jobs_cycles.txt`로 돌린다.
9. `blender --factory-startup --disable-autoexec --enable-event-simulate RArm_SwordRig_v01.blend --python tools/ra_ui_shot.py -- evidence/ui`
10. 시트는 시스템 Python으로 `python tools/ra_sheet.py all`을 실행해 만든다(2차 시트 6장). 개별 시트는 `python tools/ra_sheet.py OUT COLS W TITLE img=label ...`로 만든다.

### 7.9 한계

- **forward 프리셋은 잠정값이다**(§7.6). normal, forward, 경유점 모두 척측 편위가 25~33°이고, 회내·회외도 50~60°에 가깝다. 74° 그립 각도에서 오는 결과다.
  - forward와 경유점 nf25~nf75는 팔꿈치 굴곡이 24~29°이고, 도달률이 96~98%로 거의 다 펴진 자세다.
- **어깨는 고정점이다.**
  - 몸통 회전과 견갑 이동이 없다. 그래서 finish에서 손을 화면 왼쪽으로 더 보내지 못한다. 현재 손 피벗은 화면 NDC x −0.17이고, 칼날이 화면 왼쪽 아래로 뻗는다.
  - 어깨 각도는 IK에서 제한하지 않는다. 자세 설계와 검수에서만 확인했다.
- **손목 한계 밖의 동작** (§7.7 '손목 연속성')
  - 한계를 넘는 요청에서 손은 한계에 멈춘다. 60° 넘게 초과하면 손이 요청보다 빠르게(최대 18.9배) 돌 수 있다.
  - 두 종류의 특이 요청에서는 손이 한 번에 반대쪽 한계로 넘어간다. 하나는 요청 아래팔 비틀림이 ±180°를 지날 때(한계보다 100° 큰 요청)이다. 다른 하나는 손가락 축을 거의 뒤로 돌린 요청(swing ≥ 165°)이다. 검증에서 가장 이른 경우는 한계를 83.1° 넘긴 요청이었다.
  - 이 둘은 어떤 연속 한계 방식으로도 없앨 수 없는 지점이다(360° 회전을 유한 범위로 묶는 이상 어딘가에서 끊긴다). 그 직전까지는 turn gap 판독값이 넘친 양을 보여 준다.
- **한계 정의가 바뀌었다.** 굴곡·편위는 비틀림을 뺀 swing의 Euler XYZ 각도다. 1차의 Euler XZY 값과 같은 숫자가 아니다. 프리셋의 손목 수치는 §7.5 표에 다시 적었다.
- **SWING CHECK**
  - 0→0.25는 SWORD POSE 경로를 4배 속도로 되감는다. 전방에서 시작하면 0.025 간격에 손이 최대 28.6° 돈다(연속).
  - SWORD POSE 0에서는 0~0.25 구간이 움직이지 않는다.
  - 0.25→0.5는 normal에서 ready로 섞이는 보간이다. 공격 궤적이나 타이밍이 아니다.
- **FWD SWITCH는 선택 스위치다.** SWORD POSE가 0.75보다 클 때 바꾸면 다른 경로로 한 번에 옮겨진다. 후보를 비교할 때는 SWORD POSE 1에서 바꿔 보거나, 0에서 고른 뒤 SWORD POSE를 돌리면 된다.
- **로우폴리 형태:** 팔꿈치 뼈 돌출, 근육 형태, 어깨-몸통 연결이 없다. 어깨 끝은 둥근 캡이며 FP 화면에는 보이지 않는다.
- **입력 기반:** 팔 치수와 어깨 위치는 신장 비율 기반의 가정값이다. 관절 범위는 초기값이며, 일반적인 해부학 한계라고 주장하지 않는다.
- **확인하지 않은 것:** 엔진 임포트, Unity, FBX/GLB 내보내기는 확인하지 않았다.

### 7.10 조작 안정성 수정 (2026-11-11 2차)

사용자 가동범위 검수에서 직접 조작할 때 끊기는 지점 두 가지가 나왔다. 둘 다 고쳤다. 전방 0°/16° 선택은 아직 사용자 결정 대기라 두 후보와 각 끝 자세(타깃 오차 0)를 그대로 두었다.

| 항목 | 1차 | 2차 |
| --- | --- | --- |
| 손목 제한 구조 | Hand.R Copy Rotation + Limit Rotation(Euler XZY) 한 번 | `MCH_WristAim.R` → 비틀림 잘라내기(Transformation) → `Hand.R` Damped Track swing → swing Limit Rotation(Euler XYZ) |
| 편위를 한계보다 55° 넘게 요청할 때 | Euler 해가 바뀌어 손이 튐 | 35°에 멈춤, turn gap 55.9° |
| 불연속이 나는 요청 | 한계 +55°(편위) | 비틀림 ±180° 또는 swing ≥ 165°만, 가장 이른 것이 한계 +83.1° |
| exact SWORD POSE 경로 | 0.5~0.6에서 팔꿈치가 아래→위로 뒤집힘, turn gap 18.4° | 0.75까지 view와 같고, 그 뒤 nx1·nx2로 팔꿈치를 위로 넘김. gap 0, swivel 단조 |
| 후보 선택 | `FORWARD VARIANT`, 0.45~0.5에서 두 자세를 섞음 | `FWD SWITCH <.5 view >=.5 exact`, CONSTANT 스위치. SWORD POSE 0.75 이하에서는 바꿔도 변화 없음 |
| 전방 자세에서 SWING CHECK | forward_exact→ready를 바로 섞음. 아래팔이 180° 돌아감(설계 시뮬레이션) | 0→0.25에서 SWORD POSE 경로를 되감고 0.25→0.5에서 normal→ready. gap 0, 연속 |
| 드라이버 | AVERAGE 30 | AVERAGE 27 + MIN 4 (Python 0) |

- 바뀐 도구: `tools/ra_lib.py`, `ra_design.py`(`expath`, `st_wrist`), `ra_build.py`, `ra_verify.py`, `ra_render.py`(`rot=`), `ra_render_jobs_wb.txt`, `ra_ui_shot.py`, `ra_sheet.py`(`all`).
- 원본(v02, v01, `RHand_FistRig_v01.blend`, 검 GLB)은 읽기만 했다. SHA-256이 작업 전과 같다.

### 7.11 v02 — 기본 파지(normal) 칼끝 위치 수정 (RArm_SwordRig_v02, 2026-11-11)

> 이 절의 수치·증거·한계는 모두 `RArm_SwordRig_v02.blend`(승인 기준본)의 것이다. v02의 normal을 다시 고친 v03은 §7.12에 따로 적었다. v02 파일과 이 절의 기록은 그대로 둔다.

> §7.1~§7.10은 v01 기준 기록이며 그대로 둔다. v02에서 달라진 것은 이 절에 적은 normal 자세뿐이다. §7.5 표의 normal 행 수치와, `ra_build.py`가 전제하는 "PRESET 본의 rest = normal"은 v01에만 맞는다.

**파일:** `ArtSource/Arms/RArm_SwordRig/RArm_SwordRig_v02.blend` (SHA-256 `c87af2b6…d420`). v01을 열어 고친 뒤 새 이름으로만 저장했다. v01은 작업 전후 SHA-256이 같다(`9816010f…d04b`). 손 v02·v01, `RHand_FistRig_v01.blend`, 검 GLB도 `source_hashes_before.txt`와 같다(`evidence/v02_tip/source_hashes_v02_tip.txt`).

**요청:** 고정 FP 카메라에서 normal의 칼끝이 화면 중심보다 약간 왼쪽에 있었다. 파지·팔 자세·화면 구성은 유지하고 칼끝만 중심보다 살짝 오른쪽으로 옮긴다.

- **바꾼 것**
  - 숨긴 `PRESET_Hand.R`의 SWORD POSE 프레임 0 회전 키 하나다. 두 액션 `RA_Preset_SwordPose`, `RA_Preset_SwordPose_Exact`에 같은 값을 넣었다(숫자 8개).
  - 값은 (1, 0, 0, 0) → (0.9947827, −0.0273590, 0.0968467, 0.0167213)이다. 위치 키는 0 그대로다.
  - 뜻: 손과 검을 한 덩어리로 손목 피벗(Hand.R head)을 축으로 11.71° 돌렸다. 칼끝이 새 화면 위치로 가는 최단 회전이며, 칼날 축 둘레의 추가 롤은 없다.
  - v02에서는 normal이 본 rest가 아니라 rest에 이 키를 더한 값이다.
  - 파일 안 `README_ArmRig`에 설명 4줄을 덧붙였고, 리그에 기록용 커스텀 속성 `ra_v02_normal_tip`을 추가했다.
- **바꾸지 않은 것:** 카메라, 조명, 메시, 웨이트, 셰이프 키, 검과 그 부모 관계, 본 rest, 제약, 드라이버, 본 컬렉션, 나머지 액션 키 313개. 지문 26종 중 위 두 액션만 달라졌다.
- **조작법:** §7.1과 같다. 다이얼, `IK_Hand.R` / `IK_ElbowPole.R`, 판독값, RNA 경로가 그대로다. Alt+G / Alt+R은 새 normal로 돌아간다.

| normal (POSE 0, GRIP CLOSE 1, CHECK 0, FWD SWITCH 0) | v01 | v02 |
| --- | --- | --- |
| 칼끝 화면 x (왼쪽 0 %, 오른쪽 100 %) | 45.35 % (870.8 px) | 54.00 % (1036.8 px) |
| 칼끝 화면 y (위에서) | 6.21 % | 6.21 % |
| 렌더 이미지에서 찾은 칼끝 x | 871.5 px | 1038.0 px |
| 손목 피벗 이동 | – | 0.0003 mm (화면 0.00 px) |
| 팔꿈치·어깨 이동 | – | 0.0000 mm |
| 팔꿈치 굴곡 / swivel | 53.71° / 72.00° | 같음 |
| 아래팔 회외 (한계 ±80°) | +55.64° | +65.98° |
| 손목 굴곡 (한계 −60~+70°) | −1.42° | −9.93° |
| 척측 편위 (한계 +35°) | +30.94° | +31.60° |
| 칼날 축 / 날 방향 변화 | – | 11.71° / 1.92° |
| 화면에서 가드 / 손 정점 이동 | – | 23.2 px / 평균 13.9 px, 최대 26.7 px |
| 메시 자기교차·팔-손·메시-검 교차 | 0 | 0 |
| 팔-검 / 손-검 최소 간격 | 76.0 mm / 0.125 mm | 77.5 mm / 0.125 mm |

- 칼끝은 검 메시에서 로컬 Z가 가장 큰 정점(칼끝점)이다. 화면 값은 저장된 카메라로 투영한 값이며, 렌더 이미지에서 따로 찾은 위치와 1.2 px 이내로 맞는다.
- 53~56 % 후보를 같은 방법으로 쟀다. 53 %는 10.3° / 회외 +64.8°, 55 %는 13.1° / +67.2°, 56 %는 14.5° / +68.4°다. 54 %를 골랐다.
- 비용은 회외 +10.3°다. 한계까지 14° 남는다.

**검증** (`--disable-autoexec`로 v02를 다시 열어 실행, `evidence/v02_tip/RA_tip_verify_after_log.txt`. v01 기준값은 `RA_tip_verify_before_log.txt`)

- **재열기:** Python 자동 실행 False, Pose Mode, 활성 본 `IK_Hand.R`, Properties `CONSTRAINT` 탭이다. 드라이버 31개(AVERAGE 27, MIN 4)가 모두 valid이고 Python 식은 0개다.
- **카메라:** `CAM_FP_Fixed_VFOV60`의 행렬, 렌즈 20.7846 mm, 센서 VERTICAL 36×24, 세로 FOV 60°, shift 0, clip, 1920×1080이 v01과 같다.
- **그립:** 검의 Hand.R 상대 행렬 차이는 최대 1.3e-7이다. 손목 웨이트가 없는 손 정점은 Hand.R 공간에서 최대 0.0014 mm, 손가락 본은 최대 4.2e-7 차이다(GRIP CLOSE 0 / 0.5 / 0.7 / 1). GRIP CLOSE 0~1 스윕에서 교차는 0건이다.
- **끝 자세:** forward, forward_exact, ready, finish는 손목·팔꿈치·손 회전·칼끝·전체 메시 정점 차이가 모두 0이다. Cycles 렌더도 v01과 최대 1/255 차이(28~50픽셀)다.
- **SWORD POSE 0→1** (0.025 간격, view·exact)
  - 달라지는 구간은 0~0.25 미만이다. 0.25부터는 v01과 같다.
  - 전 구간에서 타깃 오차 0.00 mm / 0.00°, 한계 안, 교차 0건이다.
  - swivel 범위와 단계 최대값(view 3.29°, exact 8.72°)이 v01과 같다. 팔꿈치는 뒤집히지 않는다.
  - 0~0.25에서 회외는 66.0→19.3°로 줄고, 척측 편위는 최대 32.75°(v01 31.4°)다.
  - 0.0025 간격에서 손 회전은 단계당 0.382~0.394°다(v01 0.354~0.365°).
  - 0.25 키에서 손 회전 방향이 꺾이는 각은 30.2°에서 12.5°로 줄었다.
- **SWING CHECK:** normal→ready 구간(0.25~0.5)만 달라지고 0.5부터는 같다. 손 회전 단계 최대값은 5.90°에서 5.99°가 됐다. 오차와 교차는 0이다.
- **사용자 오프셋:** `IK_Hand.R`에 오프셋을 준 채 SWORD POSE 0→1→0을 돌리면 0.0000 mm 차이로 돌아온다. 오프셋을 지우면 프리셋과 0.0000 mm 차이다.

**증거** (`ArtSource/Arms/RArm_SwordRig/evidence/v02_tip/`)

- 비교 시트: `RA_FP_normal_tip_before_after_sheet.png`(3864×1326), `_half.png`. 두 렌더를 크기 변경·자르기·보정 없이 붙였고 중심선·칼끝 표시·글자만 덧그렸다.
- 원본 렌더: `render/RA_FP_normal_BEFORE_v01.png`, `render/RA_FP_normal_AFTER_v02.png`, `render/RA_FP_{forward,ready,finish}_{v01,v02}.png`. 설정은 Cycles CPU 48 spp + denoise, AgX, 1920×1080, 파일의 조명 3개다(`tools/ra_render.py`).
- 표시본과 진단 이미지: `RA_FP_normal_{BEFORE_v01,AFTER_v02}_annotated.png`, `RA_FP_normal_before_after_overlay.png`(두 렌더를 50 %씩 섞은 진단용).
- 보조 시트(Workbench): `RA_Tip_wrist_before_after_sheet.png`, `RA_Tip_world_orthos_before_after_sheet.png`, `RA_Tip_transitions_before_after_sheet.png`.
- 수치: `RA_tip_measure_{before,after}.json` / `.npz`, `RA_tip_render_compare.txt`. 설계값은 `work/tip_design.json`이다.
- 도구(새 파일, 기존 스크립트는 수정 없음): `tools/ra_tip_lib.py`, `ra_tip_design.py`, `ra_tip_build.py`, `ra_tip_verify.py`, `ra_tip_sheet.py`, `ra_tip_render_jobs_wb.txt`. 재현 순서는 `ra_tip_sheet.py` 머리말에 있다.

**한계와 확인하지 않은 것**

- 검증은 모두 백그라운드 Blender(5.2.3)에서 했다. 실제 GUI 화면은 v02로 다시 찍지 않았다. `evidence/ui/`는 v01 화면이다.
- `tools/ra_verify.py`는 v02에 돌리지 않았다. v01 증거 파일을 덮어쓰고, normal을 `work/design.json` 값과 비교하기 때문이다.
- `ra_build.py`로 다시 빌드하면 v01 normal이 나온다. v02는 그 뒤 `ra_tip_build.py`를 실행해야 만들어진다.
- 엔진 임포트, Unity, FBX/GLB 내보내기는 확인하지 않았다. §7.9의 나머지 한계는 그대로다.

### 7.12 v03 — 기본 파지(normal) 칼끝 낮춤 · 칼날 전방 기울임 (RArm_SwordRig_v03, 2026-11-11)

> §7.1~§7.11은 그대로 둔다. v03에서 달라진 것은 이 절에 적은 normal 자세뿐이고, 비교 기준은 승인된 v02다. v03은 아직 사용자 검수 전이다.

**파일:** `ArtSource/Arms/RArm_SwordRig/RArm_SwordRig_v03.blend` (SHA-256 `c0bcaa05…287b`). v02를 열어 고친 뒤 새 이름으로만 저장했다. v02(`c87af2b6…d420`), v01, 손 v02·v01, `RHand_FistRig_v01.blend`, 검 GLB는 SHA-256이 §7.11 기록과 같다(`evidence/v03_forward_tip/source_hashes_v03_forward_tip.txt`).

**요청:** normal에서 칼끝이 더 내려오고 검이 더 앞으로 뻗은 형태로 바꾼다. 칼끝 가로 위치(약 54 %), 그립, 손 위치, 화면 구성은 유지한다.

- **바꾼 것**
  - SWORD POSE 프레임 0 키 두 종류다. 두 액션 `RA_Preset_SwordPose`, `RA_Preset_SwordPose_Exact`에 같은 값을 넣었다(숫자 14개).
    - `PRESET_Hand.R` 회전: (0.9947827, −0.0273590, 0.0968467, 0.0167213) → (0.9867017, −0.1225389, 0.0662541, 0.0837519). 위치 키는 0 그대로다.
    - `PRESET_ElbowPole.R` 위치: (0, 0, 0) → (0.0219668, 0.1218551, 0.0059249).
  - 뜻: 손과 검을 한 덩어리로 손목 피벗(Hand.R head)을 축으로 13.83° 돌렸다. 칼끝을 새 화면 위치로 옮기는 최단 회전에 손목→칼끝 선 둘레 롤 −12°를 더한 값이다. 그리고 pole을 어깨–손목 선 둘레로 돌려 팔꿈치 swivel을 72° → 87°로 올렸다.
  - 파일 안 `README_ArmRig`에 설명 5줄을 덧붙였고, 리그에 기록용 커스텀 속성 `ra_v03_normal_forward_tip`을 추가했다.
- **팔꿈치를 함께 올린 이유** (`evidence/v03_forward_tip/RA_fwd_design_log.txt`)
  - 승인 그립에서 칼날을 앞으로 숙이는 손목 관절은 척측 편위다. v02가 이미 +31.60°(한계 +35°)다.
  - 손목만 돌리면 칼끝 y 10 %(칼날 −2.95°)에서 편위가 34.38°가 되고, 그 아래로는 한계에 걸려 `IK turn gap`이 생긴다.
  - 팔꿈치를 올리면 아래팔이 앞으로 숙어서(고도각 +9.99° → +2.60°) 편위를 더 쓰지 않고 칼날이 숙는다. 대신 회외가 swivel 1°당 약 1° 늘어난다. 롤 −12°는 그 일부를 손목 신전으로 옮긴다.
  - 칼끝 y 12 / 14 / 15 / 16 / 18 % 후보의 swivel × 롤 표를 냈고 15 %를 골랐다(회외 여유 5.1°, 편위 여유 3.2°).
    - 같은 수준의 여유(회외 76° 이하, 편위 32.5° 이하)를 두려면 16 %는 swivel +16° 이상과 롤 −15° 안팎이 필요하다. 18 %는 표 범위(swivel +20°, 롤 −25°까지) 안에 그런 조합이 없다.
    - 18 % 아래는 탐색하지 않았다.
- **바꾸지 않은 것:** 카메라, 조명, 메시, 웨이트, 셰이프 키, 검과 그 부모 관계, 본 rest, 제약, 드라이버, 본 컬렉션, 나머지 액션 키 307개. 지문 26종 중 위 두 액션만 달라졌다.
- **조작법:** §7.1과 같다. Alt+G / Alt+R은 새 normal로 돌아간다.

| normal (POSE 0, GRIP CLOSE 1, CHECK 0, FWD SWITCH 0) | v02 | v03 |
| --- | --- | --- |
| 칼끝 화면 x (왼쪽 0 %, 오른쪽 100 %) | 54.00 % (1036.8 px) | 54.00 % (1036.8 px) |
| 칼끝 화면 y (위에서) | 6.21 % (67.1 px) | 15.00 % (162.0 px), 8.79 %p = 94.9 px 아래 |
| 렌더 이미지에서 찾은 칼끝 (x, y) | (1038.0, 66.5) px | (1037.5, 160.5) px |
| 칼날 축의 월드 전방(+Y) / 위(+Z) 성분 | +0.5616 / +0.7969 | +0.6515 / +0.7281 |
| 칼날 축 각도, 측면에서 전방 수평 기준 | 54.83° | 48.18° (−6.64°) |
| 칼날 축 고도각, 수평면 기준 | 52.84° | 46.73° (−6.11°) |
| 칼끝 월드 위치 (m) | (0.0700, 0.8524, 2.0310) | (0.0761, 0.9268, 1.9746): 앞 +74.4 mm, 아래 56.4 mm, 오른쪽 +6.1 mm |
| 눈에서 본 칼끝 올려본각 | 26.82° | 22.01° |
| 손목 피벗 / 어깨 이동 | – | 0.0002 mm (화면 0.00 px) / 0.0000 mm |
| 팔꿈치 이동 | – | 32.6 mm (위 +32.0, 오른쪽 +5.8, 앞 −1.6) |
| 팔꿈치 굴곡 / swivel | 53.71° / 72.00° | 53.71° / 87.00° |
| 아래팔 회외 (한계 ±80°) | +65.98° | +74.89° (여유 5.11°) |
| 손목 굴곡 (한계 −60~+70°) | −9.93° | −21.07° (신전, 여유 38.93°) |
| 척측 편위 (한계 +35°) | +31.60° | +31.77° (여유 3.23°) |
| 손 회전 / 칼날 축 / 날 방향 변화 | – | 13.83° / 6.51° / 13.83° |
| 화면에서 가드 / 손 정점 이동 | – | 27.3 px / 평균 29.2 px, 최대 47.1 px |
| 메시 자기교차·팔-손·메시-검 교차 | 0 | 0 |
| 팔-검 / 손-검 최소 간격 | 77.5 mm / 0.125 mm | 79.1 mm / 0.125 mm |

- 월드 축은 +Y가 전방(FP 카메라가 보는 방향), +Z가 위, +X가 캐릭터 오른쪽이다. 칼날 축은 검 로컬 +Z(자루 축)다. 칼몸이 휘어 있어서 측면 그림의 축 점선은 칼몸과 조금 벌어져 보인다.
- 칼끝이 화면에서 내려간 것은 카메라가 아니라 칼날이 실제로 앞으로 숙었기 때문이다. 카메라는 v02와 같고, 칼날 축의 전방 성분이 +0.0898 늘었으며 칼끝이 월드에서 앞으로 74.4 mm 나가고 56.4 mm 내려갔다.

**검증** (`--disable-autoexec`로 v03을 다시 열어 실행, `evidence/v03_forward_tip/RA_tip_verify_after_log.txt`. v02 기준값은 `RA_tip_verify_before_log.txt`. 로그 끝의 합격 항목 18개가 모두 PASS다)

- **재열기:** Python 자동 실행 False, Pose Mode, 활성 본 `IK_Hand.R`, Properties `CONSTRAINT` 탭이다. 드라이버 31개(AVERAGE 27, MIN 4)가 모두 valid이고 Python 식은 0개다.
- **카메라:** `CAM_FP_Fixed_VFOV60`의 행렬, 렌즈, 센서, 세로 FOV 60°, shift, clip, 1920×1080이 v02와 같다. 조명·월드·컬러 매니지먼트 지문도 같다.
- **그립:** 검의 Hand.R 상대 행렬 차이는 최대 1.0e-7이다. 손목 웨이트가 없는 손 정점 724개는 Hand.R 공간에서 최대 0.0012 mm, 손가락 본은 최대 3.6e-7 차이다(GRIP CLOSE 0 / 0.5 / 0.7 / 1). GRIP CLOSE 0~1 스윕에서 교차는 0건이다.
- **손목 피부:** 손목 비틀림·아래팔 웨이트가 있는 손 정점 52개는 Hand.R 기준으로 평균 3.59 mm, 최대 8.41 mm 움직였다. 회외 +8.91°, 신전 +11.14°에 따른 변형이며 교차는 0건이다(`RA_Fwd_wrist_elbow_before_after_sheet.png`).
- **끝 자세:** forward, forward_exact, ready, finish는 손목·팔꿈치·손 회전·칼끝·전체 메시 정점 차이가 모두 0이다. Cycles 렌더도 v02와 최대 1/255 차이(32~55픽셀)다.
- **SWORD POSE 0→1** (0.025 간격, view·exact)
  - 달라지는 구간은 0~0.25 미만이다. 0.25부터는 v02와 같다.
  - 전 구간에서 타깃 오차 0.00 mm / 0.00°, 한계 안, 교차 0건이다. swivel 단계 최대값(view 3.29°, exact 8.72°)이 v02와 같다.
  - 0~0.25에서 회외는 74.9→19.3°로 줄고 swivel은 87→62°로 내려간다. 척측 편위는 SWORD POSE 0.09~0.11에서 최대 34.14°다(v02 32.75°, 한계 35°).
  - 0.0025 간격에서 손 회전은 단계당 최대 0.280°(v02 0.394°), swivel은 최대 0.277°(v02 0.112°)다. 0.25 키에서 손 회전 방향이 꺾이는 각은 12.5°에서 5.4°로 줄었다.
- **SWING CHECK:** POSE 0에서 0.5 미만만 달라지고(0~0.25는 normal 자체, 0.25~0.5는 normal→ready) 0.5부터는 같다. 0.0025 간격에서 손 회전 단계 최대값은 0.599°에서 0.707°, swivel은 0.351°에서 0.535°가 됐다. 오차와 교차는 0이고 편위는 최대 31.77°다.
- **사용자 오프셋:** `IK_Hand.R`에 오프셋을 준 채 SWORD POSE 0→1→0을 돌리면 0.0000 mm 차이로 돌아온다. 오프셋을 지우면 프리셋과 0.0000 mm 차이다.

**증거** (`ArtSource/Arms/RArm_SwordRig/evidence/v03_forward_tip/`)

- 정면 비교: `RA_FP_normal_forward_tip_before_after_sheet.png`(3864×1372), `_half.png`. 같은 FP 카메라·조명·해상도의 v02 / v03 렌더다.
- 왼쪽 측면 비교: `RA_SideL_normal_forward_tip_before_after_sheet.png`(3224×1492), `_half.png`.
  - 카메라는 캐릭터 왼쪽(−X)에서 오른쪽(+X)을 보는 정사영이다. 위치 (−3.0, 0.42, 1.62) m, 위 +Z, 화면 폭 1.4 m, 1600×1200. 그림에서 **화면 왼쪽이 월드 전방(+Y)**이다.
  - 이 카메라는 파일에 저장하지 않았다. `tools/ra_fwd_render_side.py`가 두 파일에 똑같이 만들어 렌더한다. 렌더 옆 `.json`에 카메라와 측정점이 있다.
  - 측면 렌더에서 찾은 칼끝은 투영값과 0.3 px 이내로 맞는다.
- 두 시트 모두 렌더를 크기 변경·자르기·보정 없이 붙였고 선·표시·글자만 덧그렸다. 표시본은 `RA_FP_normal_{BEFORE_v02,AFTER_v03}_annotated.png`, `RA_SideL_normal_{BEFORE_v02,AFTER_v03}_annotated.png`다.
- 원본 렌더: `render/RA_FP_normal_BEFORE_v02.png`, `render/RA_FP_normal_AFTER_v03.png`, `render/RA_FP_{forward,ready,finish}_{v02,v03}.png`, `render/RA_SideL_normal_{BEFORE_v02,AFTER_v03}.png`. 설정은 Cycles CPU 48 spp + denoise, AgX, 파일의 조명 3개다.
- 보조 시트(Workbench): `RA_Fwd_wrist_elbow_before_after_sheet.png`, `RA_Fwd_world_orthos_before_after_sheet.png`, `RA_Fwd_transitions_FP_before_after_sheet.png`, `RA_Fwd_transitions_sideL_before_after_sheet.png`.
- 수치: `RA_tip_measure_{before,after}.json` / `.npz`, `RA_fwd_measure_{before,after}.json`, `RA_fwd_render_compare.txt`, `RA_fwd_design_log.txt`, `RA_fwd_build_log.txt`. 설계값은 `work/fwd_tip_design.json`이다. 이 폴더에서 `before`는 v02, `after`는 v03이다.
- 도구(새 파일, 기존 스크립트는 수정 없음): `tools/ra_fwd_lib.py`, `ra_fwd_design.py`, `ra_fwd_build.py`, `ra_fwd_verify.py`(`ra_tip_verify.py`를 그대로 실행하고 전방 성분·각도·합격 항목을 덧붙인다), `ra_fwd_render_side.py`, `ra_fwd_sheet.py`. 재현 순서는 `ra_fwd_sheet.py` 머리말에 있다.

**한계와 확인하지 않은 것**

- 손목 여유가 v02보다 줄었다. 회외 여유는 14.0°에서 5.1°가 됐고, SWORD POSE 0→0.25 구간의 편위 최대값은 한계까지 0.86° 남는다. 모두 한계 안이고 `IK turn gap`은 0이지만, normal에서 `IK_Hand.R`을 손으로 더 돌리면 v02보다 빨리 한계에 닿는다.
- 팔꿈치가 32 mm 올라가 swivel이 87°다(forward 96°, finish 96°보다 낮다). 팔꿈치는 FP 화면 밖이라 화면에서는 아래팔이 들어오는 방향만 조금 달라진다.
- normal에서 `IK turn gap (deg)` 판독값이 0.040으로 보인다(v02는 0.000). 같은 값 0.0396°가 v02의 SWORD POSE 0.5에서도 나온다. 드라이버 회전 차이 계산의 float32 최소 눈금으로 추정한다. 직접 잰 차이는 0.000°다.
- 검증은 모두 백그라운드 Blender(5.2.3)에서 했다. 실제 GUI 화면은 v03으로 찍지 않았다.
- `tools/ra_verify.py`는 v03에 돌리지 않았다(§7.11과 같은 이유). `ra_fwd_build.py`는 설계 파일에 적힌 SHA-256과 같은 v02에서만 v03을 저장한다. v02를 다시 빌드해 해시가 달라진 경우는 시험하지 않았다.
- 엔진 임포트, Unity, FBX/GLB 내보내기는 확인하지 않았다. §7.9의 나머지 한계는 그대로다.
