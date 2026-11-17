# moves6 움직임 v02 QA 보고서 (`Moves6_anim_v02.blend`)

QA팀이 3D 부서와 별도로 확인한 결과다. 영상은 직접 디코딩하고 프레임을 하나씩 확인했다. 수치는 Blender에서 따로 다시 측정했다. `.blend`와 기존 파일은 고치지 않았고 저장하지도 않았다(해시 확인은 8절).

**검수 범위 — 6개 동작:** GuardSlam, JumpStart, JumpAir, JumpLand, Draw, Sheathe.

**검수 제외 — 다시 만들어질 예정인 5개 동작:**
- **Dash:** 운반 자세를 새로 바꿀 예정이다.
- **GuardEnter·GuardHold·GuardHit·GuardExit:** 손 거리 수정으로 다시 만들 예정이다.
- 이미 잰 값은 판정에 넣지 않았다. 부록 A(Dash)와 부록 B(가드 4개)에 참고로만 남겼다.

## 0. 환경

| 항목 | 내용 |
|---|---|
| OS | Windows (win32 10.0.26200), x64 |
| Blender | 5.2.3 LTS. 모든 실행은 `-b --factory-startup --disable-autoexec`로 했고 저장은 하지 않았다. 스크립트 끝에서 `is_dirty=False`를 확인했다. |
| 영상 디코딩 | imageio-ffmpeg 7.1(`-v error -f null` 전체 디코드), OpenCV 5.0.0 |
| 대상 | `Moves6_anim_v02.blend` sha256 `ac02ff41…63d3`(3D 보고서 값과 같음). 비교용으로 `Moves6_anim_v01.blend`, `Moves6_keyposes_v01.blend`(승인 키)를 읽었다. |
| 측정 방식 | 동작마다 액션을 직접 걸었다(팔 → `RArm_Rig`, `_CamFX` → `FX_CamShake`, `_BodyFX` → `FX_Body`, `_ScabbardProxy` → 입구, `_SwordParent` → 검). 0.25프레임 간격으로 쟀다(검수 6개 동작 402샘플, 제외 동작은 참고). 내려찍기는 0.05프레임 간격으로 한 번 더 쟀다. 카메라는 `CAM_FP_Anim`(세로 시야 60°, 16:9)이다. |
| QA 도구 | `qa_v02/tools/` (`qa_video.py`, `qa_sheets.py`, `qa_inspect.py`, `qa_measure.py`, `qa_sheath.py`, `qa_keys.py`, `qa_render.py`, `qa_analyze.py`, `qa_hashes.py`, `qa_probe*.py`) |
| 결과 데이터 | `qa_v02/video_check.json`, `measure_v02.json`, `measure_v01.json`, `measure_v0?_slam005.json`, `sheath_v02.json`, `keys_*.json`, `qa_summary.json` |

## 1. 판정 요약 (검수 6개 동작)

| # | 항목 | 판정 | 근거 |
|---|---|---|---|
| A1 | 영상 19개 디코딩·프레임 수·16:9 | **합격** | 2절 |
| A2 | 6개 동작 1인칭 전 프레임: 관통, 칼이 손에서 떨어짐, 튀는 프레임, 빈 프레임, 칼집 메시 노출 | **합격**(관찰 2건) | 3절 |
| A3 | 발도·납도에서 칼이 화면 안에서 생기거나 사라지지 않음 | **합격** | 4절 |
| A4 | 칼집 임시 메시가 보이지 않음 | **합격** | 4절 |
| A5 | GuardSlam S3 키 f7 → f6.5 이동, 포즈 값 불변, 다른 승인 키 불변 | **합격** | 5절 |
| A6 | GuardSlam 베기 중간 속도 꺼짐 **해소**(사용자 결정 1의 목적) | **불합격(부분 해소)** | 6.1절, QA-01 |
| A7 | 관절 한계·IK 틈·회전 틈·교차 | **합격**(한계 넘음 0, 손·팔–검 교차 0, 자기 교차 0) | 6.3절 |
| A8 | JumpAir 루프 이음매(위치·속도) | **합격** | 6.4절 |
| A9 | 3D 보고서 수치와 재측정 일치 | **대부분 일치**. 다른 점 3건 | 7절 |
| A10 | 기존 파일 해시 작업 전후 동일 | **합격** | 8절 |
| — | Dash 칼집 피하기 키 제거·팔꿈치 급반전 | **검수 제외**(부록 A) | — |
| — | 가드 4개 동작 | **검수 제외**(부록 B) | — |

치명·높음 결함은 없다. 보통 1건(QA-01), 낮음 2건(QA-02·03), 관찰 1건(QA-04), 정보 1건(QA-05)이다.

## 2. 영상 검사 (`video_check.json`)

- 19개 모두 디코드 오류가 0이다. 30 fps, H.264, 오디오 스트림은 없다.
- 해상도는 1인칭·측면 1280×720, `ref_vs_anim` 1920×1080이다. 모두 16:9다.
- 프레임 수는 동작 범위와 맞다.

| 동작 | 1x | quarter |
|---|---|---|
| Draw | 21 (f0–20) | 81 |
| GuardSlam | 22 (f0–21) | 85 |
| Sheathe | 20 (f0–19) | 77 |
| Dash (제외) | 31 | 121 |

  - `side_1x`, `ref_vs_anim`도 같은 프레임 수다.
  - `sequence_FP_1x` = 184 (10+21+30+11+10+13+10+22+9+20+9+19).
  - Jump 3개는 시퀀스에만 들어 있다(#127–#164).
- 빈 프레임(표준편차 < 2)은 0장이다.
- 튀는 프레임은 1장인데 제외 동작(GuardEnter)이다(부록 B). 검수 6개 동작에는 0장이다.
- 같은 프레임 반복은 `Sheathe_ref_vs_anim_1x` #16·#19에만 있다. 납도가 끝나 결과 화면이 빈 구간(f14.5–19)에서 레퍼런스 프레임도 멈춰 있었던 것이라 결함이 아니다.
- 프레임:
  - 1인칭·측면 영상은 모두 프레임 단위로 뽑았다(영상 프레임 736장).
  - Jump 3개는 1x 시퀀스뿐이라 Workbench 간이 렌더를 만들었다(JumpStart·JumpLand 0.25 간격 각 37장, JumpAir 1프레임 간격 21장).
  - `qa_v02/frames/`에는 제외 동작 렌더까지 1,009장이 있다.
- 접촉 시트는 44장(`qa_v02/sheets/`)이고 39장을 직접 봤다. 나머지 `*_FP_1x` 시트 5장은 quarter 영상 정수 프레임과 같은 렌더(평균 차 ≤ 0.69/255)라 quarter 시트로 대신 확인했다.

## 3. 1인칭 프레임 직접 확인

| 확인 항목 | 결과 |
|---|---|
| 손·검 관통 | 안 보임. 측정 결과도 손·팔–검 교차 0이다(6.3절). |
| 칼이 손에서 떨어짐 | 안 보임. 손이 부모인 모든 샘플에서 검과 손 소켓의 상대 위치 편차는 0.0000 mm다. 부모 전환(Draw f0, Sheathe f19)은 CONSTANT 키라 중간 섞임이 없다. |
| 튀는 프레임 | 없음 |
| 빈 프레임 | 의도된 빈 화면만 있다(아래 표). |
| 칼집 메시 | 1인칭·측면 영상 어디에도 없다(`sheets/*_side_*`). |
| Jump 3개 | 시퀀스(1x)와 Workbench 렌더(`sheets/JumpStart_wb_*`, `JumpLand_wb_*`, `JumpAir_wb_1x_*`)로 봤다. 이상 없음. |
| 시트 | Draw·GuardSlam·Sheathe `*_FP_quarter_*`, `*_side_1x_*`, `sequence_FP_1x_*` |

화면에 아무것도 없는 구간(측정: 검·손·팔 정점 화면 안 0):

| 동작 | 빈 화면 구간 |
|---|---|
| Draw | f−1–7.5 (발도 전 대기) |
| GuardSlam | f9.0–15.25 (QA-04) |
| Sheathe | f12.25–12.5, f14.5–19 |

## 4. 발도·납도 화면 노출 (`sheath_v02.json`, `measure_v02.json`)

**상상한 칼집 정의(QA 방식).** 납도 끝(Sheathe f19, 부모 = 칼집)에서 칼날이 놓인 자리를 입구(`M6_ScabbardProxy_Mouth`) 로컬 공간에 고정했다. 중심선 길이는 0.694 m, 반지름은 25 mm다.

| 항목 | 발도 (f−1–20) | 납도 (f0–19) |
|---|---|---|
| 칼날이 칼집 안에 있는 구간 | f−1–8.0 | f13.0–19 |
| 칼집 안 칼날이 화면에 보임 | 0 | 0 |
| 칼집 축·입구가 화면에 보임 | 0 | 0 |
| 화면 한가운데서 생김·사라짐 | 없음 | 없음 |

- 판정 기준: 물체가 0 → 보임(또는 반대)으로 바뀌는 샘플에서 보이는 쪽이 화면 가장자리에 걸쳐 있지 않으면 "생김·사라짐"으로 본다. 6개 동작 모두 0건이다.
- **발도:**
  - f7.75: 오른쪽 아래 모서리로 손 3정점과 손잡이 5정점이 들어온다.
  - f8.5: 칼날이 아래 가장자리에 걸쳐 보이기 시작한다(칼날 정점 3%).
  - f8.75: 칼날 전체가 보인다(QA-05).
  - 손 오른쪽으로 뻗은 회색 막대는 칼자루다.
  - 근거: `evidence/Draw_f7.75-9.0_full.png`, `Draw_f8.5-9.25_bottomright_crop.png`, `Draw_1x_f7-10.png`
- **납도:**
  - f12.0: 칼날이 왼쪽 아래 가장자리로 나간다.
  - f12.75–14.25: 오른쪽 아래 모서리에 다시 조금 걸친다(QA-02).
  - f2.75–12.0: 손 없이 칼날만 보인다(QA-03).
  - 근거: `evidence/Sheathe_f11.0-12.75_full.png`, `Sheathe_f12.5-14.5_knuckle_crop_x4.png`, `Sheathe_f1.75-9.0_full.png`
- **칼집 임시 메시 `M6_ScabbardProxy`:**
  - `hide_render=True`, `hide_viewport=True`, `visible_get=False`이다.
  - 가시성 F커브가 없다(v01에서는 보였다).
  - 측면·1인칭 영상에도 없다.

## 5. 키 검사 (`keys_*.json`, `qa_summary.json › approved_keys`)

**승인 키**
- 검수 6개 동작의 승인 키는 38프레임이다(`Moves6_keyposes_v01.blend`): GuardSlam 11, JumpStart 4, JumpAir 2, JumpLand 4, Draw 8, Sheathe 9.
- v02에 모두 들어 있다. 값 최대 차이 0, 빠진 키 0.
- 프레임이 바뀐 것은 GuardSlam S3(f7 → **f6.5**) 하나다. v02 GuardSlam에는 f7 키가 없다.
- 전체 11개 동작 67프레임으로 봐도 같다.

**v01 대비 바뀐 액션**
- 키 값·핸들·보간까지 비교했다. 6개 동작 중 바뀐 것은 `Katana_GuardSlam` 하나다.
- 6개 동작의 연출 층(CamFX·BodyFX), 칼집 입구·부모 액션, Jump 3개·Draw·Sheathe 팔 액션은 v01과 같다.

**포즈 결과 차이(v01 → v02, 칼끝·코등이·팔꿈치·손목)**
- GuardSlam: f5.25–9.75 사이 17샘플, 최대 296.9 mm @ f7.25
- 나머지 5개: 0

## 6. 재측정

### 6.1 GuardSlam 칼끝 속도 (월드 공간, mm/f)

| 항목 | v01 (S3 f7) | v02 (S3 f6.5) |
|---|---|---|
| f6–7 최소 / 평균 / 최대 (0.25 간격) | 201 / 236 / 305 | 403 / 495 / 647 |
| f6–7 최소 / 평균 / 최대 (**0.05 간격**) | 199 / 238 / 384 | **344 / 504 / 710** |
| 베기 최고 (SA→S2) | 1942 @ f5.58 | 1900 @ f5.58 |
| 베기 사이 최저점 | 199 @ f6.53 | **344 @ f6.48** (S3 키 바로 앞) |
| S4 앞 최고 | 1290 @ f7.58 | **799 @ f7.33** (−38%) |
| 최저점 / S4 앞 최고 | 0.15 | **0.43** |
| S4 앞 최고 → 20% 아래까지 | 1.05 f | 1.8 f |

- 0.25 간격 값(f5.6 1838 … f7.4 790 …)은 3D 보고서와 같다.
- 그래프: `evidence/GuardSlam_tip_speed_v01_v02_step005.png`

### 6.2 팔꿈치 급반전 (rig 공간, 0.25 간격, 방향 변화 > 150°, 양쪽 이동 > 5 mm)

- 6개 동작 중 해당하는 곳은 GuardSlam f5.75(5.5–5.75–6.0) 하나다.
  - v01 173.0° → v02 167.0°(36.6 → 42.8 mm)
  - 감김에서 베기로 넘어가는 설계 지점이고 3D 보고서와 같다.
- 나머지 5개 동작에는 없다.

### 6.3 관절 한계·IK·교차 (6개 동작 0.25 전수 402샘플)

- 한계값(rig에서 직접 읽음):
  - 팔꿈치 IK X −53.7…71.3°
  - 손목 Limit Rotation X −60…70°, Z −20…35°
  - 비틀기 ±80°
- 결과:
  - 한계 넘음 0
  - IK 틈 최대 0.0011 mm (JumpStart)
  - 요청한 손 방향과 실제 손 방향의 틈 최대 0.0000°
- 최소 여유: 3D 보고서 표와 같다.

| 동작 | 최소 여유 |
|---|---|
| GuardSlam | 0.00° (손목 Z, f16.75) |
| JumpStart | 3.23° |
| JumpAir | 8.71° |
| JumpLand | 3.23° |
| Draw | 0.82° |
| Sheathe | 0.00° (손목 Z, f7.5·7.75) |

  - 0.00°는 한계에 붙었지만 넘지는 않은 SNAP 키다.
- 교차: 손·팔–검 겹치는 삼각형 0, 팔 메시 자기 교차(꼭짓점을 공유하는 삼각형 제외) 0.
- 칼끝 프레임당 최대·손 회전 최대(정수 프레임 간격): 6개 동작 모두 3D 보고서 표와 같다.

| 동작 | 칼끝 프레임당 최대 | 손 회전 최대 |
|---|---|---|
| GuardSlam | 1245 mm | 71.8° |
| JumpStart | 73 | 4.9 |
| JumpAir | 1 | 0.2 |
| JumpLand | 193 | 9.4 |
| Draw | 520 | 42.4 |
| Sheathe | 367 | 42.9 |

### 6.4 루프 이음매 — JumpAir f0 ↔ f20 (`qa_summary.json › loop_seam`)

- 위치 차(칼끝·코등이·팔꿈치·손목) 0.0000 mm
- 이음매 앞 / 뒤 칼끝 속도 0.04 / 0.04 mm/f
- 팔·CamFX·BodyFX F커브 값 차 0, 기울기 차 ≤ 3e−6
- 카메라 연출 각도 차 0
- 판정: 합격.
- 참고: 루프 동안 카메라 기준 칼끝 이동 범위가 5 mm라 사실상 정지해 있다(설정값, 판정 대상 아님).

## 7. 3D 보고서(ANIM_REPORT_v02)와 다른 점

| # | 보고서 주장 | QA 재측정 | 영향 |
|---|---|---|---|
| D1 | 4절: "f12.75–14.25 … 손 마디가 … 다시 걸쳤다가 나간다(정점 최대 29개)", "보이는 것은 흰 손 마디다" | 손이 보이는 것은 **f12.75–13.5**뿐이다(손 정점 최대 17개, 높이 ≤ 10 px, 폭 최대 125 px @ f13.0). **f13.75–14.25에는 칼자루(손잡이) 끝만** 보인다(검 정점 15 → 3개, 회색 RGB ≈ 160). "29개"는 손이 아니라 **검 손잡이 정점 수**다(f13.25). | 낮음. 보고서 정정 필요. 칼날은 아니므로 판정에는 영향 없음 |
| D2 | 2절: "f6–7 꺼짐 줄었다(최소 201 → 403 mm/f, 뒤 최고 대비 0.16 → 0.51)" | 0.25 간격 표본이 최저점을 지나쳤다. 0.05 간격으로 재면 최저는 **344 mm/f @ f6.475**, 뒤 최고 대비 **0.43**이다. | 보통. QA-01 판단 근거 |
| D3 | 5절 표: 최소 여유 0.00° 위치가 Sheathe 7.75 한 곳 | Sheathe f7.5도 0.00°다. GuardSlam f16.5도 0.05° 미만이다. 넘는 곳은 없다. | 정보 |

나머지 주장은 6개 동작 기준으로 재측정과 같다. 확인한 항목:
- 키·포즈: S3 이동, 승인 키 불변, v01 대비 차이(GuardSlam 296.9 mm, 나머지 0)
- 속도·관절: 0.25 속도 표, GuardSlam 팔꿈치 급반전, 한계 넘음 0, IK 틈, 교차 0
- 발도·납도 노출: 발도 f7.75 첫 노출, 납도 f12 칼날 퇴장, 칼집 안 칼날 노출 0, 칼집 축 노출 0, 부모 전환 튐 0
- 영상: 19개 프레임 수

## 8. 기존 파일 해시 (작업 전후)

- 범위: `ArtSource/Anim/Katana/moves6/` 아래 기존 파일 2,856개(`qa_v02/` 제외)
- 결과: 작업 전 `qa_v02/hashes_before.json`, 최종 `qa_v02/hashes_after.json`. **기존 파일 중 바뀐 파일 0, 없어진 파일 0.**
- 작업 중 `anim_v03/` 아래에 새 파일 17개가 생겼다(최종 확인 시점, 계속 늘고 있음).
  - `m6c_design.json`, `evidence/hashes_before_anim_v03.json`, `tools/m6c_*.py` 등이다.
  - 3D 부서가 동시에 진행 중인 v03 작업 산출물이다[추정: QA 스크립트는 `qa_v02/`에만 쓴다].
  - QA는 이 파일들을 만들거나 읽지 않았다.
- `Moves6_anim_v02.blend` sha256 `ac02ff41e305ac2234f94afd45ff000f43470ffbe673fed9c4bbae2cb15263d3`. 3D 보고서 값과 같고 작업 후에도 같다.
- Blender 스크립트는 모두 `sys.dont_write_bytecode=True`로 돌렸다. `qa_v02/` 아래 `__pycache__`는 0개다.

## 9. 결함·관찰 목록 (검수 6개 동작)

### QA-01 GuardSlam: S3 이동 후에도 베기 중간에 속도가 꺼짐 — 심각도 **보통**, 담당 **3D**(결정은 기획·사용자)

- **재현:**
  1. `qa_measure.py -- out.json 0.05 Katana_GuardSlam`을 v01·v02 파일에 각각 실행한다.
  2. f5–9 칼끝 속도를 비교한다. 또는 `GuardSlam_FP_quarter.mp4` #20–#32(f5–8)를 본다.
- **기대:** 사용자 결정 1의 목적대로 S2 → S4 베기가 한 번에 이어지고 중간에 꺼지지 않는다.
- **실제:**
  - S3 이동은 지시대로 반영됐다(A5 합격).
  - 그래도 f6.475(S3 키 바로 앞)에서 344 mm/f까지 떨어졌다가 f7.33에 799 mm/f로 다시 오른다(최저점 = S4 앞 최고의 43%).
  - 베기 최고(1900)와 S4 앞 최고(799) 사이에 골이 남아 있다.
  - S4 직전 최고는 1290 → 799(−38%)로 낮아졌고, 제동은 1.05 → 1.8프레임으로 길어졌다. 임팩트 쪽 힘이 약해진 것이다.
  - 3D 보고서도 굴곡이 남았다고 적었지만, 0.25 표본 때문에 골을 실제보다 얕게 적었다(D2).
- **증거:** `evidence/GuardSlam_tip_speed_v01_v02_step005.png`, `qa_summary.json › guardslam_speed`, `video_v02/speed_GuardSlam.png`
- **사용자 결정 필요:** 다음 중 하나.
  - 현재 값으로 수용("꺼짐 완화")
  - 추가 조정(S3 타이밍·값 또는 SA 예비 동작). 보고서의 SA 조정 제안은 미실행·미검증이다.

### QA-02 납도 f12.75–14.25: 오른쪽 아래 모서리에 손·칼자루가 다시 걸침 — 심각도 **낮음**, 담당 **3D**

- **재현:** `Sheathe_FP_quarter.mp4` #51–#57에서 오른쪽 아래 160×60 px를 확대해 본다.
- **기대:** 칼날이 f12에 왼쪽 아래로 나간 뒤에는 다시 보이는 것이 없다.
- **실제:**
  - f12.75–13.5: 흰 손 마디(높이 ≤ 10 px, 폭 ≤ 125 px)
  - f13.0–14.25: 회색 칼자루 끝
  - 1x 영상에서는 f13(손+칼자루), f14(칼자루, 약 34픽셀 면적)에 해당한다.
  - 칼날·칼집 안 칼날은 보이지 않으므로 A3은 합격이다.
- **증거:** `evidence/Sheathe_f12.5-14.5_knuckle_crop_x4.png`, `Sheathe_f12.0-14.5_bottomleft_crop.png`
- 보고서 정정 사항은 D1. 카메라 피치 수정안은 미검증이다.

### QA-03 납도 f2.75–12.0: 손 없이 칼날만 화면 중앙에 서 있음 — 심각도 **낮음**, 담당 **기획 확인 → 3D**

- **재현:** `Sheathe_FP_quarter.mp4` #11–#48, 1x에서는 `Sheathe_FP_1x` #3–#12
- **실제:**
  - 손과 코등이가 f2.75에 아래로 나간 뒤 약 9.25프레임(0.31초) 동안 칼날만 보인다.
  - 칼날은 세로로 선 채 내려가다가 기울어져 왼쪽 아래로 빠진다.
  - 칼날 뿌리는 모든 샘플에서 아래 가장자리에 걸쳐 있어 "화면 안 생성·소멸"은 아니다.
  - 다만 손이 안 보여 칼이 떠 있는 것처럼 읽힐 수 있다.
  - 3D 보고서에는 언급이 없다.
- **증거:** `evidence/Sheathe_f2.25-11.75_blade_without_hand.png`, `Sheathe_f1.75-9.0_full.png`

### QA-04 내려찍기 임팩트가 화면 밖 — **관찰**, 담당 **기획 확인**

- **재현:** `GuardSlam_FP_quarter.mp4` #28–#64
- **실제:**
  - f7.25 이후 손이 화면 밖으로 나간다.
  - S4(f8)에는 칼날 위쪽만 화면 아래 가운데(y 575–720 px)에 보인다.
  - f9.0–15.25(6.25프레임)에는 화면에 아무것도 없다.
  - v01도 같다(연출 층 동일).
  - 1인칭 강공격의 타격 순간이 보이지 않는 것이 의도인지 확인이 필요하다.
- **증거:** `evidence/GuardSlam_f6-16.5_impact_offscreen.png`

### QA-05 발도 1x f8 → f9: 칼 전체가 한 프레임에 나타남 — **정보**

- 아래 가장자리에서 쓸려 올라오는 0.25프레임 동작이다(f8.5에 3%, f8.75에 100%).
- 화면 안 생성은 아니므로 합격이다.
- 엔진에서 블러나 보간 없이 30 fps로 보면 "툭 나타남"으로 느껴질 수 있다. 미검증이다.
- 증거: `evidence/Draw_1x_f7-10.png`, `Draw_f7.75-9.0_full.png`

## 10. 미확인 (미검증)

- **Unity:** 임포트, 루프 재생, 애니메이션 이벤트(발도 f0, 납도 f19), 엔진 1인칭 카메라의 시야각·위치에 따른 가장자리 노출. QA 측정은 Blender `CAM_FP_Anim`(세로 60°, 16:9) 기준이다.
- **검–몸 간격**(보고서: Sheathe 61 mm, GuardSlam 65.6 mm 등): 몸 메시나 기준 형상이 파일에 없어 QA가 다시 재지 못했다.
- **효과음·음악:** 영상에 오디오 스트림이 없고 검수 범위 밖이다. 재생 시점, 중복, 무음, 루프, 음량은 미검증이다.
- **3D 보고서 수정안:** 납도 카메라 피치 약 +0.5°, GuardSlam SA 조정 — 미실행·미검증.
- **엔진 쪽:** JumpAir 루프의 엔진 블렌딩, 동작 사이 전환(시퀀스 영상은 끝·시작 포즈를 그대로 이어 붙인 것).
- **Jump 3개:** Cycles 영상은 1x 시퀀스뿐이다. 0.25 간격 확인은 Workbench 렌더로 했으므로 재질·조명 관련 노출은 미확인이다.
- **실제 플레이 입력**(시작 → 입력 → 핵심 루프 → 성공·실패 → 재시작): 대상이 Blender 애니메이션 파일이라 해당 없다.
- **제외 동작:** Dash와 가드 4개(GuardEnter·Hold·Hit·Exit)는 다시 만들어지면 재검수해야 한다.

## 11. 재현 명령 (작업 폴더 `ArtSource/Anim/Katana/moves6`)

```
set B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
python qa_v02/tools/qa_hashes.py qa_v02/hashes_before.json
python qa_v02/tools/qa_video.py                      # 디코드·프레임 추출·video_check.json
%B% -b --factory-startup --disable-autoexec Moves6_anim_v02.blend --python qa_v02/tools/qa_measure.py -- qa_v02/measure_v02.json 0.25
%B% -b --factory-startup --disable-autoexec Moves6_anim_v01.blend --python qa_v02/tools/qa_measure.py -- qa_v02/measure_v01.json 0.25
%B% -b --factory-startup --disable-autoexec Moves6_anim_v02.blend --python qa_v02/tools/qa_measure.py -- qa_v02/measure_v02_slam005.json 0.05 Katana_GuardSlam
%B% -b --factory-startup --disable-autoexec Moves6_anim_v01.blend --python qa_v02/tools/qa_measure.py -- qa_v02/measure_v01_slam005.json 0.05 Katana_GuardSlam
%B% -b --factory-startup --disable-autoexec Moves6_anim_v02.blend --python qa_v02/tools/qa_sheath.py -- qa_v02/sheath_v02.json
%B% -b --factory-startup --disable-autoexec <각 .blend> --python qa_v02/tools/qa_keys.py -- qa_v02/keys_<이름>.json
%B% -b --factory-startup --disable-autoexec Moves6_anim_v02.blend --python qa_v02/tools/qa_render.py -- qa_v02/frames/JumpStart_wb_quarter Katana_JumpStart 0 9 0.25
   (같은 방식: JumpLand 0 9 0.25 → JumpLand_wb_quarter, JumpAir 0 20 1 → JumpAir_wb_1x; 제외 동작 렌더도 같은 스크립트)
python qa_v02/tools/qa_sheets.py                     # 접촉 시트
python qa_v02/tools/qa_analyze.py                    # qa_summary.json
python qa_v02/tools/qa_hashes.py qa_v02/hashes_after.json qa_v02/hashes_before.json
```

## 부록 A. Dash 참고 기록 (검수 제외 — 운반 자세 변경 예정)

판정하지 않았다. 새 Dash 검수 때 비교용으로만 쓴다.

- **키:**
  - v02 키 프레임: 0, 2, 4, 6, 8, 10, 13, 16, 19, 22, 24, 26, 28, 30
  - v01의 칼집 피하기 키(8.5, 9, 9.5, 22.75)는 없다.
  - 승인 키 11개 값은 그대로다.
- **v01 대비 포즈 차이:** f6.25–25.75 사이 28샘플, 최대 107.8 mm @ f23
- **팔꿈치 급반전(rig 공간):**
  - f4(3.75–4–4.25) 173.2°(10.6 → 5.1 mm)는 v01부터 있던 것이고 남아 있다.
  - v01 f8.5 159.8°는 사라졌다.
- **한계·교차:**
  - 최소 여유 3.23°, 한계 넘음 0, IK 틈 0.0013 mm, 손·팔–검 교차 0
  - 손 메시 자기 접촉(중지 PIP–약지 PIP): f10, 10.25, 16, 17.25, 21.25, 22. 3D 보고서는 21.25 대신 19.5를 적었다.
- **속도:**
  - 칼끝 최고 823 mm/f @ f1.1
  - 정수 프레임 기준: 칼끝 프레임당 최대 596 mm(v01 693), 손 회전 최대 45.6°/f(v01 48.5)
- **루프 f10 ↔ f22:** 위치 차 0, 칼끝 속도 2.21 / 1.93 mm/f, F커브 값 차 0, 기울기 차 ≤ 7e−5
- **영상:**
  - `Dash_*` 5개 디코드 정상(31·121프레임, 16:9)
  - 1인칭 프레임에서 관통·튐은 보지 못했다(`evidence/Dash_f1.25-2.5_hand_crop.png`, `Dash_f8-10_f22-22.75_CLR_removed.png`).
- **데이터:** `measure_v02.json`·`qa_summary.json`의 `Katana_Dash`

## 부록 B. 가드 4개 동작 참고 기록 (검수 제외 — 손 거리 수정으로 다시 만들 예정)

판정하지 않았다. 다시 만든 뒤 검수할 때 비교용이다. 4개 모두 v02 팔·연출 액션이 v01과 같다(키 값·핸들·보간 동일).

| 동작 | 샘플 | 한계 넘음 | 최소 여유 (0.00° 샘플) | IK 틈 최대 | 교차 | 칼끝 프레임당 최대 / 손 회전 최대 |
|---|---|---|---|---|---|---|
| GuardEnter | 45 | 0 | 0.00° (손목 Z f3.5·3.75, 비틀기 f6.25–6.75) | 0.0021 mm | 0 | 350 mm / 50.3° |
| GuardHold | 121 | 0 | 4.17° | 0.0006 | 0 | 0 / 0.0 |
| GuardHit | 49 | 0 | 4.32° | 0.0009 | 0 | 138 / 9.1 |
| GuardExit | 53 | 0 | 0.00° (비틀기 f3.75, 손목 Z f5.75) | 0.0008 | 0 | 233 / 56.6 |

- 3D 보고서의 최소 여유 위치는 GuardEnter 3.5, GuardExit 3.75 한 곳씩이다. QA는 위 0.00° 샘플을 더 찾았다(넘지는 않음).
- **GuardHold 루프 f0 ↔ f30:** 위치 차 0, 속도 0.01 / 0.01 mm/f, F커브 값·기울기 차 0. 카메라 기준 칼끝 이동 범위는 3 mm다.
- **화면 확인:** 시퀀스 1x(#61–#105)와 Workbench 렌더로 봤다.
  - GuardEnter·GuardHit·GuardExit는 0.25 간격, GuardHold는 1프레임 간격이다.
  - 관통·튐·생성/소멸은 보지 못했다.
- **관찰 B-1 (GuardEnter f9 = 시퀀스 #69):** 칼날 반사광이 1프레임 번쩍인다.
  - 칼날 영역 평균 밝기가 95 → 118 → 93으로 튄다. 카메라 이동은 ≤ 1.2 px다.
  - Cycles 조명 결과이고 애니메이션 결함이 아니다[추정].
  - `evidence/seq_GuardEnter_f8-10_spike.png`
- **관찰 B-2 (GuardHit f2.75–5.75):** 칼날이 화면 위로 완전히 빠지고 주먹과 코등이만 보인다.
  - 칼날은 위 가장자리로 나갔다가 같은 쪽으로 돌아온다. 생성·소멸은 아니다.
  - 피격 순간 막기가 읽히지 않을 수 있다. v01도 같다.
  - `evidence/GuardHit_f1-7.5_blade_above_frame_wb.png`
- **데이터:** `measure_v02.json`·`qa_summary.json`의 `Katana_Guard*`, 렌더 `frames/Guard*_wb_*`
