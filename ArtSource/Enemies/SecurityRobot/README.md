# SecurityRobot — 경비 로봇 모델·리그·5클립 인계

출처와 포인트 기록은 `VARCO_raw/PROVENANCE.md`에 있다. 생성기에서 총열이 빠졌고, 그 부분은 Blender로 후편집했다.
**현재 납품본은 v02다(아래 첫 절).** v01 파일은 모두 그대로 남겨 두었고(해시 `work/v01_sha256_before_v02.txt`, v02 작업 후 재검사 일치), v01 설명은 그 아래 절에 있다.

## v02 — 조준 예고 자세 + 모델 후처리 (2026-11-11)

### 파일
| 경로 | 내용 |
|---|---|
| `SecurityRobot_v02.blend` | 열면 **`SR_AimPreview` 씬**이 뜬다(조준 프리뷰). 게임용은 `SecurityRobot` 씬(`SR_Rig`/`SR_Body`/`SR_Visor`, 5클립) |
| `Export/SecurityRobot_v02.fbx` | 메시 2개, 본 24개, 테이크 5개(`Robot_Idle/AimTelegraph/Fire/Hit/Exit`). 프리뷰 액션은 들어 있지 않다 |
| `Textures/SR_v02_BaseColor_4K.png` | sRGB. VARCO 텍셀은 v01과 같고, 총열 부품 텍셀만 추가 |
| `Textures/SR_v02_Normal_4K.png` | OpenGL(+Y) 탄젠트 노멀, v02 최종 삼각형·코너 노멀·MikkTSpace 기준으로 재생성 |
| `Textures/SR_v02_MetallicSmoothness_4K.png` | URP `_MetallicGlossMap`: R=metallic, A=smoothness |
| `Textures/SR_v02_Occlusion_4K.png`, `Textures/SR_v02_ORM_4K.png` | AO / Blender 재질용 glTF ORM(R=AO, G=roughness, B=metallic) |
| `tools/robot_v02_build.py` | v02 재현 스크립트. v01 파일은 열기만 하고 `save()`는 v02 경로 외에는 거부한다 |
| `tools/robot_v02_aimrig.py` | Unity `EnemyArmAim.Apply` 포팅(프리뷰 굽기 + blend 안 패널 텍스트와 같은 코드) |
| `tools/robot_v02_render.py`, `robot_v02_audit.py`, `robot_v02_verify.py`, `robot_v02_test_panel.py`, `robot_v02_wrist_bend.py` | 증거 렌더, 변형·관통·UV·노멀 감사, 클립·FBX 검증, 패널 동작 시험, 손목 꺾임 각 |
| `evidence/v02/*.png` | 비교 시트. 원본 렌더는 `evidence/v02/before`(v01·VARCO raw), `evidence/v02/after`(v02) |
| `work/v02/` | `v02_facts.json`(빌드 수치), `audit_*.json`, `verify_v02_blend.json`, `verify_v02_fbx.json`, `verify_v01_fbx.json`, `logs/` |

재현(모두 독립 백그라운드 Blender, 작업 폴더는 이 폴더):

```
blender -b --factory-startup --disable-autoexec --python tools/robot_v02_build.py -- init arm weights uv normals bake anim preview export
blender -b --factory-startup --disable-autoexec SecurityRobot_v02.blend --python tools/robot_v02_audit.py -- work/v02/audit_final.json Robot_AimTelegraph:30 SR_AimPreview_Down61:0
blender -b --factory-startup --disable-autoexec SecurityRobot_v02.blend --python tools/robot_v02_verify.py -- work/v02/verify_v02_blend.json
blender -b --factory-startup --disable-autoexec --python tools/robot_v02_verify.py -- work/v02/verify_v02_fbx.json Export/SecurityRobot_v02.fbx
blender -b --factory-startup --disable-autoexec SecurityRobot_v02.blend --python tools/robot_v02_render.py -- evidence/v02/after v02 pbr nrm aimcmp sil clips aim
```
`checker`와 `raw` 렌더 세트는 씬을 바꾸므로 따로 실행한다. 공유 iGPU가 검은 EEVEE 프레임을 내면 렌더 스크립트가 3번 다시 그리고, 그래도 안 되면 종료 코드 3으로 끝난다(그 세트를 다시 실행).

### Blender에서 조준 자세 고르기·조작하기
1. `SecurityRobot_v02.blend`를 연다. 씬은 `SR_AimPreview`, 리그는 `SR_AimRig`, 액션은 `SR_AimPreview_Sweep`이다. Material Preview 셰이딩이 켜져 있다.
2. **타임라인을 넘겨 본다.** 10프레임마다 한 방향이고, 마커에 이름이 있다.
   `0 Front, 10 Left45, 20 Right45, 30 Left90, 40 Right90, 50 Up30, 60 Down40, 70 Down61(퍼치 최대), 80 Down61Left30, 90 Down61Right30`. yaw +는 로봇의 오른쪽, pitch +는 위.
3. 직접 조작하려면 Scripting 탭의 Text `SR_AimPreview_panel.py`에서 **Run Script**를 누른다(자동 실행 없음). 3D 뷰 N 패널에 `SR Aim` 탭이 생긴다.
   - `Baked presets`: 위 10방향 중 하나를 `SR_AimRig`에 띄운다.
   - `Yaw / Pitch` + `Aim at yaw / pitch`: AimTelegraph 마지막 포즈에서 런타임과 같은 순서로 푼다(팔 IK → 몸통 비틀기 → 쇄골 → 사격선 슬라이드).
   - `AIM_Target` 빈 객체를 옮기고 `Aim at AIM_Target`: 그 점을 향해 푼다. `AIM_HitscanMuzzle`은 사격 원점(Unity 0.25, 1.25, 0.8)이다.
   - `Keep result`를 켜면 결과가 `SR_AimPreview_User` 액션에 키로 남는다.
4. 이 씬의 물체는 게임 리그와 메시 데이터만 공유하고 포즈는 따로 갖는다. 여기서 무엇을 해도 `SR_Rig`와 5클립, FBX는 바뀌지 않는다(시험: `tools/robot_v02_test_panel.py`, `SR_Rig` 액션 그대로 확인).

### 바뀐 것과 근거
**1. 조준 예고(`Robot_AimTelegraph` 1.0 s)와 `Robot_Fire`.** Idle·Hit·Exit는 v01 타이밍·동작 그대로이고, 늘어뜨린 팔만 조금 벌렸다(아래 검증의 '늘어뜨린 팔').
- 0프레임 = Idle 0프레임, 0.17 s에 웅크리기 시작, 0.4 s에 살짝 넘쳤다가 정착, 21~30프레임(마지막 0.3 s)은 완전히 같다.
- 자세: 골반 −11.5 cm, 앞뒤로 벌린 스탠스(왼발 앞 9 cm·바깥 6 cm, 오른발 뒤 7 cm), 상체 앞으로 기울임 + 총 든 어깨를 앞으로 돌림, 머리를 총열선으로 내리고 기울임, 왼팔은 **열린 가드**(주먹은 왼가슴 앞, 팔꿈치는 바깥 아래).
- 왼손은 가슴 기준으로 고정했고 총팔을 쥐지 않는다. 런타임 IK가 총팔을 돌려도 손이 떨어지는 장면이 생기지 않는다.
  - 처음 만든 가드는 주먹이 몸 중앙을 넘어 오른쪽으로 갔다. 그 자세에서는 단단한 왼 상완이 가슴판에 1.2~3.1 cm 박혔다.
  - 가드 목표 9종을 비교했다(`work/v02/logs/gsearch*`). 그 결과 지금의 열린 가드로 바꿨고, Aim f5/f12/f17/f30과 Fire 전 프레임에서 관통이 0이다.
- 총구는 계약대로 Muzzle 위에 있고 총열은 정면이다. `Robot_Fire` 0프레임 = Aim 30프레임, 9프레임 = Aim 30프레임. 반동 크기는 v01과 같다.
- 실루엣 IoU(Idle↔Aim, 낮을수록 다르게 보임): 정면 0.848 → **0.679**, 측면 0.789 → **0.617** (`evidence/v02/SR_v02_Idle_vs_Aim.png`).

**2. 오른팔 형상(전완 각진 면·손목 찌그러짐).**
- 원인: v01은 VARCO 30k를 13.6k로 줄일 때 오른팔 장갑이 깨졌고, 손을 x 기준으로 잘라 장갑 끝에 찢긴 조각이 남았다.
- v02 조치: 오른팔 UV 섬 37개를 원본 30k 그대로 되살렸다. 원본과 UV 배치가 같아서 텍스처는 그대로 맞는다. 손·손목 섬 44개는 버렸다. 이 작업은 리토폴로지가 아니다.
- 손목 소켓(본·피벗·총구축·0.35 m 총구 거리 그대로):
  - 전완 장갑을 축 방향 0.25 m에서 평면으로 잘랐다. 칼라 앞면이 볼 피벗보다 8.1 cm 뒤에 온다.
  - 볼은 칼라에서 나온 스템(r 1.3 cm)과 플랜지(r 3 cm)에 얹힌 기계식 볼 관절로 보인다. 빈 공간은 다시 장갑으로 메우지 않았다.
  - 덮개·고정링은 피벗에서 14 cm부터 시작하고(v01은 3 cm), 그 사이를 얇은 목(r 2 cm)이 잇는다.
  - 근거: 124°로 꺾일 때 목 표면은 피벗 뒤 0.559a+1.66 cm, 반경 0.829a−1.1 cm까지 온다. 그래서 반경 7 cm 칼라의 앞면은 7.5 cm보다 뒤에 있어야 한다.
- 효과: 런타임 IK 손목 꺾임이 정면 23°부터 Left90 124°까지인데, 10방향 모두 손목 관통이 0이다(정점 0, 삼각형 교차 0).
- 삼각형: 14,351 → **18,247** (SR_Body, UV 접힘 섬 복원과 손목 부품 포함). 정점당 영향 본 최대 4개, 웨이트 없는 정점 0개.

**3. 웨이트(단단한 장갑 / 유연한 관절 구분).**
- 전완·상완 장갑 튜브(축 반경 0.105 m 안)를 한 본에 100% 고정했다. 팔꿈치는 ±3.5 cm만 섞는다. 어깨 7.5 cm 안쪽과 견갑(pauldron)은 VARCO 웨이트를 유지한다.
- 가슴판 중앙: 측정해 보니 가슴판 601개 정점 중 285개에 Root(Hips), 215개에 Head 웨이트가 새어 있었다. v02에서는 가슴판 중앙(|x|<0.12 m, Chest 피벗~목 아래)을 Chest에만 묶었다.
- 0.15 m 바깥, 어깨 쪽 가슴판 가장자리는 VARCO 웨이트를 그대로 둬서 팔과 함께 움직인다. 이 띠를 0.17 m까지 넓히면 Hit f2에서 오른 상완이 가슴판 가장자리에 1.6 cm 박혀서 이 폭으로 정했다.
- 장갑 구역 변형률(간선 길이 변화, p95 / 최대), AimTelegraph f30 기준 v01 → v02 (`work/v02/audit_v01.json`, `audit_final.json`):

  | 구역 | v01 | v02 |
  |---|---|---|
  | 오른 전완 | 8.2 / 26.7 % | 0.0 / 0.0 % |
  | 오른 상완 | 12.4 / 38.9 % | 0.0 / 0.0 % |
  | 왼 전완 / 상완 | 11.0 / 28.3 %, 11.9 / 67.1 % | 0 / 0 % |
  | 가슴판 | 38.6 / 661 % | 9.6 / 58 % |

**4. 노멀과 노멀맵.**
- 규약: VARCO 노멀맵을 높이장 적분성(curl)으로 검사했다. 64개 타일 모두에서 +Y(OpenGL) 해석의 curl이 더 작았다(평균 0.0245 대 0.0306). 그래서 green flip은 하지 않았다. Unity의 NormalMap 타입도 같은 규약이다.
- 코너 노멀: VARCO 표면은 매끈한 커스텀 노멀을 쓰고, 노멀맵도 그 노멀을 기준으로 구워져 있다. 그래서 일괄 smooth나 weighted normal을 적용하지 않고 VARCO 코너 노멀을 그대로 유지했다(복원 팔 = 원본 노멀). 총열 부품만 각도 35°로 경계를 나눴다.
- 메시는 전부 삼각형으로 바꿨다. FBX와 Unity가 같은 삼각형을 쓰게 하려는 것이다.
- 노멀맵 재생성: 원본 30k의 음영 노멀(원본 노멀맵 + 원본 MikkTSpace)을 같은 UV 텍셀에서 v02 탄젠트 공간으로 옮겼다.
  - 검증 1: 형상이 원본과 같은 복원 팔에서는 VARCO 맵과의 차이가 p95 0.02°로, 변환식이 맞다.
  - 검증 2: 감축된 몸통은 p50 6.5°, p95 28° 보정됐다.
  - Cycles 광선 베이크와 비교하면 p50 0.7°가 같았지만, 1.3% 텍셀에서 30° 넘게 잘못 맞았다(중첩 셸). 그래서 광선 베이크는 쓰지 않았다.
- 재반입한 FBX의 코너 노멀은 blend와 최대 0.034° 차이다.

**5. UV.**
- VARCO 몸통 UV 배치는 그대로 두었다. 아틀라스의 61%를 쓰고, 가장 큰 빈 정사각형이 약 128 텍셀인 조각난 아틀라스다.
- **UV 접힘(섬 방향과 반대로 뒤집힌 삼각형) 점검:**
  - 원본 30k와 복원 팔에는 0개였다. v01 감축 메시에는 42개 면, 4K 기준 2,249텍셀이 있었다(Chest 9, Hips 7, UpLeg_L 7, UpLeg_R 5, 그 밖의 부위 14).
  - 1단계: 해당 UV 모서리 499개를 원본 표면에서 다시 투영했다. 텍스처가 그려진 UV 공간이 원본이므로 텍스처는 그대로 맞는다. 이것으로 6개가 풀렸다.
  - 2단계: 남은 36개는 감축으로 뒤집힌 삼각형 자체였다. 그 면이 속한 UV 섬 33개(감축 면 1,095개)를 원본 30k 섬으로 교체했다(오른팔과 같은 방식, 리토폴로지 아님).
  - 결과: 접힘 1면, 20텍셀이 남았다(`work/v02/v02_facts.json` `uvfold.after.remaining`).
    - 위치: 배 앞 왼쪽 아래(x +10.4 cm, 정면 쪽 y −4.6 cm, 높이 1.153 m), 면적 0.38 cm², UV (0.866, 0.775).
    - 이 면은 원본 섬과 짝이 맞지 않아 교체되지 않았다. 모서리 재투영으로도 풀리지 않는 감축 삼각형이다.
    - 4K에서 약 4×5텍셀, Unity 2K에서 약 2×2텍셀이 뒤집힌 방향으로 찍히는 정도다. 렌더에서는 보이지 않았다.
  - 섬 전체가 좌우로 뒤집혀 있는 것은 정상 미러링이라 그대로 두었다.
- v01 총열 부품: 전부 12텍셀 한 점에 겹쳐 있어 밀도가 0이었다(체커에서 단색). v02에서는 다음과 같이 다시 펼쳤다.
  - smart project로 펼친 뒤, 아틀라스 빈 곳에 맞게 56텍셀 이하 조각 176개로 나눠 117자리에 넣었다.
  - 밀도는 11.1 텍셀/cm다(몸통 15.9의 0.7배, 빈 공간 한계). 여백은 4K 기준 8텍셀(2K에서 4)이고, VARCO 텍셀과 겹치는 곳은 0이다. 안 보이는 면은 873개다.
  - 의도한 중복: 같은 모양의 방열핀 7개가 한 자리를 쓴다. 안 보이는 면 873개(덮개 안쪽 등)는 6×6 텍셀 한 자리를 함께 쓴다.
  - 부품 텍스처는 위치 기반 노이즈 + AO로 구웠고, 색·거칠기·금속도는 전완 장갑 텍셀 통계(밝은 판 / 어두운 관절)에 맞췄다. 그래서 조각 경계에 이음매가 보이지 않는다. 노멀은 0.4 mm 가공 범프만 넣었다.

### 검증 결과
- **클립(blend·재반입 FBX 동일):**
  - Aim 21~30프레임 본 차이 0. Aim f0=Idle f0, Fire f0=Fire f9=Aim f30, Idle f0=f90, Hit f0=f11=Idle f0 모두 차이 0(FBX에서는 ≤ 2e-7).
  - 총구 오차: Idle ≤ 0.006 cm, Aim 5~30프레임 ≤ 0.18 cm. 정착 이후(12~30프레임)는 ≤ 0.013 cm다.
  - 루트 오브젝트 키 없음. Hips 수평 이동 0, 높이 −10.3 cm.
- **FBX 재반입(Blender):**
  - 축 설정(UpAxis Y, FrontAxis Z, 단위 100, 30 fps)과 테이크 5개(이름 정확)를 확인했다.
  - 본 24개 이름·계층이 v01 FBX와 같다. rest 소켓 위치도 v01 FBX와 같다(MuzzleSocket x +1.1642, Barrel_R (0.8275, 1.5089, 0.0226)).
  - 클립별 프레임마다 총구가 blend와 0.01 cm 이내로 같다.
  - 재질은 `M_SecurityRobot_Body`/`_Visor` 두 개이고, `SR_v02_BaseColor_4K`/`SR_v02_Normal_4K`를 참조한다.
- **관통**(rest에 없던 정점 안쪽 들어감 + 삼각형 교차, `audit_final.json`, 27자세):
  - 검사한 자세: Idle 0/22/45/68, Hit 2/5, Exit 4/8/12/18/24/30/42, Aim 5/12/30, Fire 4, 프리뷰 10방향.
  - 모든 쌍에서 0이다: 총팔·총열↔몸통·머리, 오른 상완↔몸통, 왼팔↔몸통·총팔, 머리↔왼팔, 손목 총열↔전완.
- **늘어뜨린 팔(포즈 국소 보정):**
  - 단단해진 v02 상완 장갑 때문에 v01 Idle/Hit/Exit에서 왼 상완이 옆구리에(최대 1.03 cm), 오른 상완이 겨드랑이 뒤에 닿았다.
  - 보정 1: Idle 계열 포즈에서 왼 상완을 12°(+호흡 3°) 벌렸다.
  - 보정 2: 오른 쇄골을 3° 올렸다. Exit 무릎꿇기도 같은 쇄골에 팔 방향을 바깥으로 열었다.
  - 연속성: Idle f0=f90, Hit 시작=끝=Idle f0, Aim f0=Idle f0이 그대로다(FBX ≤ 7.5e-8).
- **조준 프리뷰(런타임 IK 포팅):** 10방향 모두 총구 오차 0, 총열 각 0, 슬라이드 0이다. Left90은 몸통 비틀기와 쇄골, Right90은 몸통 비틀기를 썼다.

### 남은 것 / 미검증
- 손목 관통은 모델로 없앴다. 런타임 제한은 넣지 않았다.
- Unity 반입은 2026-11-11 완료했다(`Assets/Tutorial/Enemies/SecurityRobot/`, 설정·검증은 `Assets/Tutorial/README.md` '경비 로봇' 절). Unity에서 정면 +Z·`MuzzleSocket`=`Muzzle`·IK 10방향 오차 0을 확인했다. 단, FBX 반입 시 **Bake Axis Conversion을 켜면 정면이 −Z로 뒤집히므로 끈다.** 텍스처는 2048로 제한해 반입했다.
- 게임 화면 크기에서 읽히는 정도(실제 플레이어 판단)는 아직 사람이 확인하지 않았다.
- 몸통의 감축 메시 자체는 다시 만들지 않았다. 접힘이 있던 섬만 원본으로 바꿨다(1면은 위에 기록).
- 라이선스는 여전히 확인하지 못했다.

---

# (이전) SecurityRobot_v01 — 경비 로봇 모델·리그·5클립 인계

## 파일
| 경로 | 내용 |
|---|---|
| `Export/SecurityRobot_v01.fbx` | 메시 2개, 리그, 테이크 5개. 텍스처는 포함하지 않고 `../Textures/`를 상대 경로로 참조한다 |
| `Textures/SR_BaseColor_4K.png` | sRGB |
| `Textures/SR_Normal_2K.png` | OpenGL(+Y) 탄젠트 노멀. VARCO 원본이다 **[추정: glTF 규약]** |
| `Textures/SR_MetallicSmoothness_4K.png` | URP Lit `_MetallicGlossMap` 용. R = metallic(VARCO ORM의 B), A = smoothness(1 − ORM의 G) |
| `Textures/SR_Occlusion_4K.png` | ORM의 R 채널. 평균 0.998로 효과가 거의 없어서 생략해도 된다 |
| `SecurityRobot_v01.blend` | 작업 파일. 씬 `SecurityRobot`, 오브젝트 `SR_Rig`, `SR_Body`, `SR_Visor` |
| `tools/robot_build.py` | 전 과정 재현 스크립트(Blender 백그라운드 전용). `prep visor lod barrel rig anim tex export` 순서로 실행한다 |
| `tools/robot_verify.py`, `tools/robot_look.py`, `tools/robot_stats.py`, `tools/robot_fbx_header.py` | 샘플링 검증, 증거 렌더, 통계, FBX 헤더 확인 |
| `evidence/` | 컨셉 대비 모델, T-포즈, 총열 클로즈업, 5클립 포즈 시트 |
| `work/verify_blend.txt`, `work/verify_fbx.txt` | 클립별 프레임 단위 총구·총열 방향 샘플 결과. 앞은 blend, 뒤는 FBX를 다시 불러온 것 |

재현 명령:

`blender -b --factory-startup --disable-autoexec --python tools/robot_build.py -- prep visor lod barrel rig anim tex export`

## 메시와 재질
- `SR_Body`
  - 삼각형 14,351개, 정점 14,870개, UV 1개
  - 재질 슬롯 1개 `M_SecurityRobot_Body`
  - 정점당 영향 본 최대 4개, 웨이트 없는 정점 0개
  - VARCO 30k 메시를 13.6k로 줄이고(Decimate) 총열 부품을 더했다
- `SR_Visor`
  - 삼각형 30개. 바이저 위치에 1.5 mm 떠 있는 껍데기 메시다
  - 재질 `M_SecurityRobot_Visor`(붉은 발광)는 Body와 따로 둔다
  - `Head` 본에 100% 고정돼 있다
- 키 1.88 m, 1 단위 = 1 m. 원점은 두 발 사이 바닥이다.

## FBX 규약
- 축 설정: Forward −Z, Up Y, `FBX_SCALE_ALL`, leaf 본 없음. FBX GlobalSettings는 UpAxis Y, FrontAxis Z, UnitScale 100, 30 fps다.
- 모델 정면은 Unity +Z, 오른쪽은 +X가 될 것으로 계산했다. **Unity에 실제로 반입해서 확인하지는 않았다.**
  - 반입 직후 rest 포즈에서 `MuzzleSocket`의 x가 **+1.164**면 방향이 맞다. 음수면 정면이 반대로 뒤집힌 것이다.
- 테이크 이름이 클립 이름과 정확히 같다(헤더 확인).

| 클립 | 길이 | 내용 |
|---|---|---|
| `Robot_Idle` | 3.0 s (0–90f) | 루프, 첫 프레임 = 끝 프레임. 경계 자세. 총구가 계속 Muzzle에 있다(오차 0.0 cm) |
| `Robot_AimTelegraph` | 1.0 s (0–30f) | 0.17 s까지 몸을 버팀 자세로 낮추고 조금 흔들린 뒤 멈춘다. 21–30f(마지막 0.3 s)는 완전히 같다. 0.15–1.0 s 동안 총구 오차 0.0 cm, 방향 0.0°. 끝 포즈 = Fire 첫 프레임 |
| `Robot_Fire` | 0.3 s (0–9f) | 0–0.067 s 정지 → 0.133–0.167 s 반동 최대(총구 5.3 cm 들림, 4.7°, 내부 총열 3.5 cm 후퇴) → 0.3 s에 조준 포즈로 복귀 |
| `Robot_Hit` | 0.367 s (0–11f) | Idle 포즈에서 시작해 Idle 포즈로 끝난다. 상체가 뒤로 젖혀지고 머리가 튄다. 오른팔 체인의 로컬 회전은 Idle 값 그대로다 |
| `Robot_Exit` | 1.4 s (0–42f) | 충격 → 무릎 꺾임 → 무릎 꿇음 → 상체 처짐. 36–42f는 고정이다. Hips 최종 수평 이동 3 cm. 메시 최저점 z = 0.000, 메시 최대 수평 반경 0.74 m(총열·발끝) |

## 본 계약 (RobotRuntimeIntegration 합의)
- 본 계층: `Hips → Spine → Chest → (Neck → Head → VisorSocket, Clavicle_R → UpperArm_R → Forearm_R → Barrel_R → (BarrelKick_R, MuzzleSocket), Clavicle_L → UpperArm_L → Forearm_L → Hand_L)`, `Hips → UpLeg_* → Leg_* → Foot_* → Toe_*`
- 본은 모두 24개다. 이 중 `VisorSocket`과 `MuzzleSocket`은 변형에 쓰이지 않는 소켓 본이다.
- 루트 오브젝트 `SR_Rig`에는 키가 없다. 루트 모션은 없고, Hips는 위치만 바뀐다.

rest 포즈 위치 (Unity 좌표, m):

| 본 | 위치 / 길이 |
|---|---|
| Spine 피벗 | (−0.004, 1.198, −0.016) |
| Chest 피벗 | (−0.004, 1.317, −0.032) |
| Clavicle_R | (0.068, 1.587, −0.079), 길이 0.141 |
| UpperArm_R(어깨) | (0.2025, 1.547, −0.079), 길이 0.301 |
| Forearm_R(팔꿈치) | (0.500, 1.504, −0.070), 길이 0.341 |
| Barrel_R(볼 피벗) | (0.8275, 1.509, 0.023) |
| MuzzleSocket | Barrel_R에서 총열 축 방향으로 정확히 0.350 m |
| VisorSocket | (0, 1.752, 0.128) |

- **총열 축:** `MuzzleSocket.position − Barrel_R.position`을 쓴다. Unity에서 본의 로컬 축 방향은 확인하지 않았으므로 로컬 +Z를 가정하지 않는다.
- **이전 허용오차와의 차이:** 이전 계획의 허용오차(어깨 y 1.30–1.42, z ≥ 0.05, 팔 길이 합 ≥ 0.69)는 **지키지 못했다.** 실측은 어깨 y 1.547, z −0.079, 팔 길이 합 0.641이다. 대신 몸통·쇄골 자유도로 도달 범위를 확보했다. 계산 근거는 아래 표다.

도달 계산 조건: Spine·Chest yaw 합 ±60° / pitch 합 ±40°, Clavicle_R ±35°(어깨 이동 ≤ 0.085 m), 손목 거리 ≤ 팔 길이 × 0.95(0.609 m).

| 사격 방향 (pitch −52 ~ +30°) | 총구 끝 = Muzzle 정확 일치 | 사격선 앞쪽으로 미끄러짐 필요량 |
|---|---|---|
| yaw −37 ~ +60° | 100% | 0 |
| yaw −73 ~ −1° | 84% | 최대 0.31 m |
| yaw +60 ~ +120° | 72% | 최대 0.33 m |
| yaw −126 ~ −87°, −180 ~ −126° | 0% | 최대 0.34 m (≤ 0.35 m 범위 안) |

- 위 계산에서 몸 관통은 반영하지 않았다.
- 총열 방향은 볼 피벗이라 모든 경우에 맞출 수 있다.
- 탄도·판정·회전 코드는 바꾸지 않는다는 전제다.

## 검증한 것 / 하지 않은 것
- **검증함 (Blender 5.2.3, 백그라운드):**
  - 5개 클립을 프레임마다 샘플링했다. blend와 FBX를 다시 불러온 결과를 비교하면 총구·Hips 좌표 차이가 최대 0.1 cm(Hit)이고, 나머지 클립은 0이다.
  - 포즈별 변형을 렌더했다(`evidence/SR_v01_Clips_*_sheet.png`).
  - FBX 헤더와 테이크를 확인했다.
- **미검증:**
  - Unity 반입: Unity `Assets/`를 고칠 수 없는 범위라서 하지 않았다.
  - URP 재질 모습: 증거 렌더는 Workbench의 텍스처 표시라서 바이저 발광이 보이지 않는다.
  - 극단 각도에서 IK를 걸었을 때 메시가 관통하는지.
- **알려진 품질 한계:**
  - LOD(13.6k)를 거친 오른쪽 전완 장갑은 가까이서 보면 각진 면이 보인다.
  - 조준 포즈에서 팔꿈치와 손목 부근에 약한 메시 찌그러짐이 있다.
  - 거리가 3 m 이상이면 드러나지 않는다 **[추정]**.
- **라이선스:** 상업 이용 조건은 확인하지 못했다(`VARCO_raw/PROVENANCE.md` 참고).
