# moves6 움직임 v04 QA 보고서 (`Moves6_anim_v04.blend`)

3D 부서와 별도로 확인했다. 영상은 직접 디코딩하고 프레임을 하나씩 봤으며, 수치는 Blender로 다시 쟀다. `.blend`·기존 파일·`qa_v02/`는 고치지 않았고 저장하지도 않았다(해시 확인은 8절).

**검수 대상**
- Dash: v02 운반 자세를 바탕으로 칼날을 수평으로 바꿨다.
- 기존 가드 4개(Enter·Hold·Hit·Exit): 손 위치 +10 cm 확정본.
- 새 상단 가드 4개, 새 측면 가드 4개: 레퍼런스가 없는 설정값이다.
- GuardSlam: f0 키를 바꿨다. 가드에서 내려찍기로 넘어가는 연결부를 본다.
- `sequence_FP_1x`

## 0. 환경

| 항목 | 내용 |
|---|---|
| OS | Windows (win32 10.0.26200), x64 |
| Blender | 5.2.3 LTS. 모든 실행을 `-b --factory-startup --disable-autoexec`로 했고 저장하지 않았다. 스크립트 끝에서 `is_dirty=False`를 확인했다. |
| 영상 디코딩 | imageio-ffmpeg 7.1(`-v error -f null`로 전체 디코딩), OpenCV 5.0.0 |
| 대상 | `Moves6_anim_v04.blend` sha256 `0b0eb8b7…81af`(3D 보고서 값과 같음). 비교용으로 `Moves6_anim_v02/v03.blend`, `Moves6_keyposes_v01.blend`(승인 키)를 읽었다. |
| 측정 방식 | 동작마다 액션을 직접 걸었다: 팔 → `RArm_Rig`, `_CamFX` → `FX_CamShake`, `_BodyFX` → `FX_Body`, `_ScabbardProxy` → 입구, `_SwordParent` → 검. 0.25프레임 간격으로 19개 동작 1,327샘플을 쟀다. 카메라는 `CAM_FP_Anim`(세로 60°, 16:9)이다. |
| QA 도구 | `qa_v04/tools/`: `qa_video.py`, `qa_sheets.py`, `qa_inspect.py`, `qa_measure.py`, `qa_keys.py`, `qa_render.py`, `qa_analyze_v04.py`, `qa_hashes.py`. qa_v02 도구를 복사한 뒤 v04 경로와 동작 목록만 바꿨다. |
| 결과 데이터 | `qa_v04/`: `video_check.json`, `measure_v04.json`, `measure_v02.json`, `keys_*.json`, `qa_summary.json`, `blend_inspect.json` |

## 1. 판정 요약

| # | 항목 | 판정 | 근거 |
|---|---|---|---|
| A1 | 영상 30개 디코딩·프레임 수·16:9 | **합격** | 2절 |
| A2 | 1인칭 전 프레임: 관통, 칼 이탈, 튀는/빈 프레임, 칼집 노출, 반사광 번쩍임 | **합격**(관찰 2건: QA4-03·04) | 3절 |
| A3 | Dash 운반: 칼날이 아래로 처지지 않고 바닥과 수평 | **합격**. f10–22 칼날 수평각 +0.6…+1.0° | 4.1절 |
| A4 | Dash 키: 승인 키는 f8·f10·f22만 바뀌고 나머지 값은 그대로 | **합격** | 5절 |
| A5 | 기존 가드 +10 cm 반영 | **합격**. 코등이 이동 100.0 mm, 키 값은 v03과 같음 | 4.2절 |
| A6 | GuardSlam f0 변경 후 가드 → 내려찍기 연결부 튐 | **합격**. 연결부 위치 차 0.000 mm, 새로 생긴 속도 튐 없음 | 4.3절 |
| A7 | 관절 한계·IK 틈·회전 틈·교차(19개 동작) | **합격**. 한계 넘음 0, IK 틈 ≤ 0.0021 mm, 회전 틈 0, 손·팔–검 교차 0 | 6.1절 |
| A8 | 손목 반전 | **합격**. 180° 넘김 없음, 0.25 간격 최대 비틀기 변화 23.9°(GuardEnter, v02와 같음) | 6.1절 |
| A9 | 팔꿈치 급반전(> 150°, 이동 > 5 mm) | **합격**. 새 가드 8개는 0건. Dash f4·GuardSlam f5.75는 v02부터 있던 것 | 6.1절 |
| A10 | 루프 이음매 5개(Dash, GuardHold, HighHold, SideHold, JumpAir) | **합격**. 위치 차 0, 키 값 차 0 | 6.2절 |
| A11 | 시퀀스 연결 22곳 포즈 차 | **합격**. 최대 0.19 mm(JumpLand → Sheathe) | 6.3절 |
| A12 | 새 가드 2종이 1인칭에서 "막는 자세"로 읽히는가 | **관찰: 약함**. 기획·사용자 판단이 필요하다(수용 기준 없음). | 7절, QA4-01·02 |
| A13 | 3D 보고서 수치와 재측정 | **대부분 일치**. 다른 점 5건 | 9절 |
| A14 | 기존 파일 해시 작업 전후 | **합격** | 8절 |

치명·높음 결함은 없다. 보통 2건(QA4-01·02, 둘 다 1인칭 가독성이고 기획 판단 사항), 낮음 2건, 정보 2건이다.

## 2. 영상 검사 (`qa_v04/video_check.json`)

- 30개 모두 디코딩 오류 0이다. 30 fps, H.264, 오디오 스트림은 없다.
- 해상도는 1인칭·측면 1280×720, `Dash_ref_vs_anim` 1920×1080이다. 모두 16:9다.
- 프레임 수는 동작 범위와 맞다.

| 동작 | 1x / quarter / side |
|---|---|
| Dash | 31 / 121 / 31 |
| High·SideEnter | 12 / 45 / 12 |
| High·SideHold | 31 / 121 / 31 |
| High·SideHit | 13 / 49 / 13 |
| High·SideExit | 14 / 53 / 14 |
| `sequence_FP_1x` | 300 |

- 빈 프레임(표준편차 < 2)은 0장이다.
- 앞뒤와 다른 프레임 하나만 튀는 경우는 3곳이다.
  - `GuardHighEnter_FP_1x` #9 → QA4-03
  - `sequence` #135(같은 장면) → QA4-03
  - `sequence` #69(GuardEnter f9 반사광) → QA4-04
- 같은 프레임이 반복되는 것은 Hold 영상의 정지 구간뿐이다. Hold 루프는 사실상 정지해 있다(6.2절).
- 프레임 추출과 렌더:
  - 1인칭·측면·시퀀스 영상 전 프레임 1,299장을 뽑았다.
  - Cycles 0.25 영상이 없는 기존 가드 4개와 GuardSlam f0–6은 1인칭 카메라 Workbench로 간이 렌더했다. 0.25 간격은 GuardEnter·Hit·Exit 45·49·53장과 GuardSlam 25장, 1프레임 간격은 GuardHold 31장이다.
  - `qa_v04/frames/`에 모두 1,502장이 있다.
- 접촉 시트는 70장(`qa_v04/sheets/`)이다.
  - 직접 본 것: 움직이는 1인칭 quarter 전부(Dash, High·Side Enter/Hit/Exit), 시퀀스 전부, Workbench 렌더 전부, Hold 2종 1x, Dash·Hold 측면.
  - High·SideHold quarter 시트는 인접 프레임 차가 ≤ 0.2/255라 1x 시트로 대신 확인했다.
  - `*_FP_1x` 시트는 quarter의 정수 프레임과 같은 렌더라 quarter 시트로 대신 확인했다.
  - 측면 시트는 Dash와 Hold 2종만 직접 봤다.

## 3. 1인칭 프레임 직접 확인

| 확인 항목 | 결과 |
|---|---|
| 손·검 관통 | 안 보임. 측정 결과도 손·팔–검 교차 0이다. |
| 칼이 손에서 떨어짐 | 안 보임. 손이 부모인 모든 샘플에서 검과 손 소켓의 상대 위치 편차가 ≤ 0.001 mm다. |
| 화면 안에서 생기거나 사라짐 | 19개 동작에서 0건(가장자리에 걸치지 않은 채 0 ↔ 보임으로 바뀌는 샘플 기준). |
| 튀는 프레임 | 새 동작 1건(QA4-03). 테두리 잘림 때문에 생긴 것이다. |
| 반사광 번쩍임 | 기존 가드 진입 f9 1건(QA4-04). 렌더 조명 때문이다. |
| 빈 프레임 | 의도된 것만 있다: Draw f−1–7.5, GuardSlam f9–15.25(v02 QA-04와 같음), Sheathe 끝. |
| 칼집 메시 | `M6_ScabbardProxy`는 `hide_render`·`hide_viewport`가 켜져 있고 `visible_get=False`다. 1인칭·측면 영상 어디에도 없다. |
| 기존 가드 4개·GuardSlam f0–6 | Workbench 렌더로 봤다. 손·칼이 이어지고 튐이 없다. |

## 4. 핵심 변경 확인

### 4.1 Dash: 칼날 수평 (`qa_summary.json › dash_blade`)

칼날 수평각은 코등이 중심에서 칼끝 정점까지의 벡터를 월드 수평면 기준으로 쟀다. +는 칼끝이 위다.

| 구간 | v02 | **v04** |
|---|---|---|
| Dn4 f8 | −39.6° | −5.2° |
| 운반 유지 f10–22 (걸음 흔들림 포함) | −57.7 … −57.3° | **+0.6 … +1.0°** |
| f8–24 전체 | −57.7 … +5.7° | −5.2 … +5.7° |
| 운반 구간 f8–22 관절 여유 최소 | 10.1° (f8) | **4.74°** (손목 편위, f9) |

- 칼날이 아래로 처지지 않는다. 운반 유지 내내 칼끝이 수평보다 0.6–1.0° 위다.
- 1인칭에서는 운반 중 주먹·팔과 칼자루 끝만 화면 아래 가운데에 보이고 칼날은 화면 밖이다. 측면에서는 칼날이 수평으로 뒤를 향한다.
- 근거: `evidence/Dash_FP_f8-23_carry.png`, `Dash_side_f8-22_carry_crop.png`
- 키 값이 바뀐 것은 f8·10·22와 루프 키 13·16·19(Dhold와 같은 양으로 이동해 걸음 흔들림을 유지)다. f6·f24는 값이 그대로이고 자동 핸들만 바뀌었다.
- 포즈 차이는 f4.25–25.75 구간에만 생긴다. 칼끝 최고 속도는 823 mm/f @ f1.1로 v02와 같다.

### 4.2 기존 가드 +10 cm

- GuardHold f0의 코등이 위치가 v02 대비 **100.0 mm** 이동했다(손목 100.0, 칼끝 100.0 mm, 손 회전 0°).
  - 카메라 기준 방향은 앞 84.7, 오른쪽 44.6, 위 29.0 mm다. 주로 눈에서 멀어지는 쪽이다.
  - 카메라–코등이 거리는 0.216 → 0.314 m다.
- 바뀐 승인 키: GuardEnter f8, GuardHold f0·30, GuardHit f0·2·5·9·12, GuardExit f0, GuardSlam f0. 값은 v03과 같다(v03 → v04 키 차이는 Dash뿐이다).
- 관절 여유가 v02보다 커졌다: GuardHold 4.17 → 20.8°, GuardHit 4.32 → 13.7°. GuardEnter의 비틀기가 한계에 붙던 구간(v02 f6.25–6.75)도 없어졌다.

### 4.3 GuardSlam 연결부 (`qa_summary.json › guardslam_link`, `junctions`)

| 연결 | 칼끝·코등이·손목·팔꿈치 차 | 손 회전 차 | 카메라 연출 차 |
|---|---|---|---|
| GuardHold f30 → GuardSlam f0 | 0.000 mm | 0.000° | 0° |
| GuardHit f12 → GuardSlam f0 | 0.000 mm | 0.000° | 0° |

- GuardSlam f0이 v02 대비 100 mm 옮겨졌다. f2 이후 키는 그대로다.
- f0–2 속도에 새 튐은 없고 오히려 줄었다.
  - 칼끝 최고: v02 1117 → v04 1075 mm/f
  - 손목 최고: v02 132 → v04 65 mm/f
- f2 이후 곡선은 v02와 같다(`evidence/GuardSlam_f0-6_speed_v02_v04.png`).
- 시퀀스 #105(GuardHold f10) → #106(GuardSlam f1)과 Workbench f0–2에서 튐이 보이지 않는다(`evidence/seq_103-107_GuardHold_to_GuardSlam.png`, `GuardSlam_wb_f0-2_v04.png`).
- v02에서 바뀌지 않은 내려찍기 속도 꺼짐(v02 QA-01)과 임팩트 화면 밖(v02 QA-04)은 그대로다. 내려찍기는 이번 검수 대상이 아니며, 3D 보고서에 따르면 v02 상태를 받아들이기로 했다.

## 5. 키 검사 (`qa_summary.json › approved_keys`)

- 키포즈 파일의 승인 키 67프레임 중:
  - 54프레임은 값이 그대로다.
  - 13프레임이 바뀌었는데 모두 지시된 것이다: Dash f8·10·22, 가드 +10 cm 키 10개(4.2절).
  - 빠진 키 0. GuardSlam S3는 f6.5(v02부터)다.
- v03 → v04에서 키가 바뀐 기존 액션은 `Katana_Dash` 하나다. 연출 층과 나머지 기존 액션은 같다.
- 새 동작은 팔 8개와 연출 층 16개다.
  - 팔 키: Enter 0·3·5·8 + 오버슈트 8.5·9·9.6·10·11, Hold 0·15·30, Hit 0·2·5·9·12, Exit 0·5·7·8·10 + 정착.
  - SNAP 키는 GuardHighExit f8.75 하나다(3D 보고서와 같다).

## 6. 재측정

### 6.1 관절·IK·교차·손목·팔꿈치 (0.25 전수)

| 동작 | 최소 여유 | IK 틈 최대 | 손·팔–검 교차 | 손 자기 접촉(결함) | 비틀기 변화 최대 (0.25 간격) | 팔꿈치 급반전 | 칼끝 프레임당 최대 / 손 회전 최대 |
|---|---|---|---|---|---|---|---|
| Dash | 3.23° (f0 IDLE). 운반 4.74° (f9) | 0.0013 mm | 0 | 0 | 13.2° | f4 173° (10.6 → 5.1 mm, v02부터) | 573 mm / 40.4° |
| GuardEnter | 0.00° (손목 편위 f3.5·3.75, SNAP) | 0.0021 | 0 | 0 | 23.9 | 0 | 350 / 50.3 |
| GuardHold | 20.8° | 0.0010 | 0 | 0 | 0.0 | 0 | 0 / 0.1 |
| GuardHit | 13.7° | 0.0009 | 0 | 0 | 0.4 | 0 | 138 / 9.1 |
| GuardExit | 0.00° (손목 편위 f5.75, SNAP) | 0.0008 | 0 | 0 | 17.2 | 0 | 233 / 56.6 |
| GuardHighEnter | 1.28° (f3.75) | 0.0013 | 0 | 0 | 7.8 | 0 | 269 / 30.5 |
| GuardHighHold | 11.0° | 0.0010 | 0 | 0 | 0.0 | 0 | 0 / 0.1 |
| GuardHighHit | 5.27° | 0.0012 | 0 | 0 | 0.9 | 0 | 92 / 5.3 |
| GuardHighExit | 0.00° (f8.75, SNAP) | 0.0010 | 0 | f11.75 | 16.7 | 0 | 257 / 30.1 |
| GuardSideEnter | 3.23° (f0 IDLE) | 0.0008 | 0 | f10 | 8.1 | 0 | 93 / 12.4 |
| GuardSideHold | 20.1° | 0.0004 | 0 | 0 | 0.0 | 0 | 0 / 0.2 |
| GuardSideHit | 13.9° | 0.0012 | 0 | f4.75 | 0.9 | 0 | 87 / 4.9 |
| GuardSideExit | 2.02° (f10.5) | 0.0008 | 0 | f3·4.5 | 11.2 | 0 | 112 / 16.8 |
| GuardSlam | 0.00° (f16.5·16.75 SNAP) | 0.0009 | 0 | 0 | 21.5 | f5.75 167° (v02부터) | 1245 / 71.8 |
| Jump×3·Draw·Sheathe | v02 QA 결과와 같다 | ≤ 0.0011 | 0 | 0 | ≤ 16 | 0 | v02와 같음 |

- 한계값은 rig에서 직접 읽었다: 팔꿈치 −53.7…71.3°, 손목 X −60…70°, Z −20…35°, 비틀기 ±80°.
- 19개 동작 모두 한계 넘음 0, 요청 방향과 실제 손 방향의 틈 0.0000°다.
- 손 자기 접촉은 v01부터 있던 손 메시의 중지·약지 PIP 옆면 결함 접촉뿐이다.
- 칼끝 최고 속도(0.25 간격)는 3D 보고서와 같다.

| 동작 | 상단 가드 | 측면 가드 |
|---|---|---|
| 진입 | 290 mm/f @ f3.6 | 98 |
| 해제 | 271 @ f9.1 | 120 |
| 피격 | 99 @ f0.9 | 90 |

  - 기존 가드: 진입 361, 해제 334.
  - Dash: 823 @ f1.1.

### 6.2 루프 이음매 (`qa_summary.json › loop_seam`)

| 루프 | 위치 차 | 이음매 앞 / 뒤 칼끝 속도 (mm/f) | 키 값 차 (팔·CamFX·BodyFX) | 카메라 기준 칼끝 이동 범위 |
|---|---|---|---|---|
| Dash f10 ↔ 22 | 0.0000 mm | 4.05 / 3.66 | 0 | 15 mm |
| GuardHold f0 ↔ 30 | 0.0000 | 0.00 / 0.00 | 0 | 3 mm |
| GuardHighHold | 0.0000 | 0.02 / 0.02 | 0 | 3 mm |
| GuardSideHold | 0.0000 | 0.01 / 0.01 | 0 | 3 mm |
| JumpAir f0 ↔ 20 | 0.0000 | 0.04 / 0.04 | 0 | 5 mm |

### 6.3 시퀀스 연결 (`qa_summary.json › junctions`)

- 시퀀스 순서대로 연결 22곳을 확인했다: Draw → Dash → 가드 → GuardSlam → 상단 가드 → 측면 가드 → Jump → Sheathe. GuardHold → Exit, Hit → Slam도 포함했다.
- 끝·시작 포즈 차는 최대 0.19 mm(JumpLand f9 → Sheathe f0)이고 카메라 연출 차는 0.01° 이하다.
- IDLE을 거치는 연결(Dash → GuardEnter, Slam → HighEnter, HighExit → SideEnter)은 0.054 mm다.

## 7. 새 가드 2종의 1인칭 읽힘 — 관찰 의견

수용 기준이 없어 결함으로 판정하지 않고 관찰 의견으로 남긴다. 기준은 Blender 카메라(세로 60°, 16:9)다.

| 항목 (유지 f0) | 기존 가드 (+10 cm) | 상단 가드 | 측면 가드 |
|---|---|---|---|
| 화면 안 검 정점 비율 | 61% | 41% | 69% |
| 손·주먹 화면 노출 | 750정점 전부(손 전체가 보임) | **0** | **0** |
| 코등이·손잡이 노출 | 보임 | 0 / 0 | 0 / 0 |
| 칼이 보이는 영역 | 화면 위쪽 1/3을 가로지름 | 화면 맨 위 띠(y 0–153 px, 대부분 높이 50–60 px, 왼쪽 위 초승달 모양) | 오른쪽 세로선(x 1062–1108 px, 실제 폭 **6–7 px**), 위아래 끝까지 |
| 카메라–코등이 거리 | 0.31 m | 0.34 m | 0.67 m |

손 없이 칼만 보이는 구간(측정):

| 동작 | 상단 가드 | 측면 가드 |
|---|---|---|
| 진입 | f4–11 | f5.25–11 |
| 유지 | 전체 | 전체 |
| 피격 | 전체 | 전체 |
| 해제 | f0–5.75 | f0–4.25 |

- **측면 가드 — 가장 약함.**
  - 유지 중 화면에 남는 것은 오른쪽의 폭 6–7 px짜리 세로선 하나다. 손·코등이·손잡이가 모두 화면 밖이다.
  - 칼등·칼날 옆선만 보여서 "칼을 세워 옆을 막는다"보다 "화면 가장자리의 줄"처럼 읽힐 가능성이 높다[추정, 플레이 테스트 미실시].
  - 피격(f2–5)에서는 칼이 왼쪽으로 기울며 칼면이 넓어져 반응은 보인다.
  - 근거: `evidence/GuardSideHold_f0_line_crop.png`, `GuardSideHit_f0-12.png`, `GuardHigh_Side_hold_FP_vs_side.png`
- **상단 가드 — 약함.**
  - 유지 중 손이 화면 위 오른쪽 밖에 있다. 칼날은 화면 맨 위 가장자리를 초승달처럼 스친다.
  - 위를 막는 방향은 전달되지만 "내가 칼을 들고 있다"는 손 단서가 없다.
  - 피격(f2–9) 동안에는 칼날이 화면 가운데로 크게 내려와 막는 반응이 잘 보인다.
  - 근거: `evidence/GuardHighHit_f0-12.png`, `GuardHigh_Side_hold_FP_vs_side.png`
- 3D 보고서 8절 2번(측면 가드 세로선)과 같은 지적이다. QA는 상단 가드의 손 화면 밖 문제도 같은 무게로 본다.
- 개선 방향(제안, 미검증, 기획 판단):
  - 코등이나 주먹 일부를 화면 가장자리 안으로 들이기
  - 측면 가드 칼면을 카메라 쪽으로 돌리기
  - 상단 가드 손 높이·앞뒤 조정
- 엔진 카메라의 시야각·위치가 다르면 결과가 달라진다.

## 8. 기존 파일 해시 (작업 전후)

- 작업 전 해시: `qa_v04/hashes_before.json`(5,639개). 이 안에 qa_v04 도구 복사본 8개가 들어 있다. qa_v02는 당시 도구가 빼서 포함되지 않았다.
- 작업 후 해시: `qa_v04/hashes_after.json`(qa_v04 제외).
- 비교 결과(qa_v04 제외 기존 파일 5,631개): **바뀐 파일 0, 없어진 파일 0.**
  - 새로 잡힌 파일 1,092개는 모두 `qa_v02/`다. 작업 전 해시에서 빠져 있었을 뿐이다.
  - `qa_v02/` 아래에 작업 전 해시 시점 이후 수정된 파일은 0개다(`find -newer` 확인).
- `Moves6_anim_v04.blend` sha256 `0b0eb8b74b8fd9212c3ac037b31dc7c225088b8817397663c5cc9490d7aa81af`. 3D 보고서 값과 같고 작업 후에도 같다.
- `__pycache__`는 qa_v02·qa_v04 아래 0개다. Blender 스크립트는 `sys.dont_write_bytecode=True`로 돌렸다.

## 9. 3D 보고서(ANIM_REPORT_v04)와 다른 점

| # | 보고서 주장 | QA 재측정 | 영향 |
|---|---|---|---|
| D1 | 1절: Dash Dhold 칼날 수평각 −0.1°, Dn4 −6.4° | +0.6°(f10), 루프 중 +0.6…+1.0°. Dn4 −5.2°. 기준점 정의 차이로 추정한다[추정: QA = 코등이 중심 → 칼끝 정점]. 두 측정 모두 처지지 않고 수평 ±1°다. | 정보 |
| D2 | 1절·8절: Dash 운반 관절 여유 최소 5.3°(Dhold), Dn4 6.0° | 키 사이 f8.5–9.25에서 더 낮다. **4.74° @ f9**(손목 편위). 넘지는 않는다. | 낮음 (QA4-05) |
| D3 | 5절: GuardSideHit 결함 접촉 f4.75·11 | QA는 f4.75만 잡았다. | 정보 |
| D4 | 5절: Dash 루프 이음매 속도 차 칼끝 0.21 mm/f(2차 차분) | QA 한쪽 0.25 차분으로 4.05 / 3.66 mm/f(차 1.7). 재는 방법이 다르다. 둘 다 작다. | 정보 |
| D5 | 6절: "시퀀스 이음매에서 튀는 프레임이 보이지 않았다" | 연결부는 QA도 튐 0이다. 다만 동작 안쪽에 1프레임 튐 2곳이 있다: #69 반사광(QA4-04), #135 테두리 잘림(QA4-03). | 정보 |

나머지 주장은 재측정과 같다.
- 새 가드 최소 여유: 1.28 / 11.0 / 5.27 / 0.00 / 3.23 / 20.1 / 13.9 / 2.02
- 한계 넘음 0, 회전 틈 0, IK 틈, 교차 0
- 팔꿈치 급반전: Dash f4
- 칼끝 속도표, 화면 안 검 정점 비율 41% / 69%
- 측면 가드 칼날 위치(화면 x ≈ 84%), 눈–코등이 거리
- 루프 위치 차 0, 영상 30개 프레임 수, v03 → v04 바뀐 동작은 Dash 하나

## 10. 결함·관찰 목록

### QA4-01 측면 가드: 1인칭에서 오른쪽 6–7 px 세로선만 보임 — 심각도 **보통**(가독성), 담당 **기획 판단 → 3D**

- **재현:** `GuardSideHold_FP_quarter.mp4` 전체, `GuardSideEnter_FP_quarter` #21–#44, `sequence` #189–#234
- **기대:** 1인칭에서 측면을 막는 자세로 읽힌다.
- **실제:**
  - 유지·피격 전 구간에서 손·코등이·손잡이가 화면 밖이다.
  - 칼날은 x ≈ 1062–1108 px에 폭 6–7 px 세로선으로 위아래 끝까지 이어진다.
  - 카메라–코등이 거리는 0.67 m로 팔을 앞으로 뻗은 자세다.
- **증거:** `evidence/GuardSideHold_f0_line_crop.png`, `GuardHigh_Side_hold_FP_vs_side.png`, `GuardSideHit_f0-12.png`

### QA4-02 상단 가드: 손이 화면 밖이고 칼날은 화면 맨 위 띠 — 심각도 **보통**(가독성), 담당 **기획 판단 → 3D**

- **재현:** `GuardHighHold_FP_quarter.mp4` 전체, `GuardHighEnter_FP_quarter` #16–#44, `sequence` #131–#176
- **실제:**
  - 유지·피격 전 구간과 진입 f4 이후, 해제 f5.75까지 손·코등이가 화면 밖이다.
  - 유지 중 칼날은 화면 위 0–153 px 띠(대부분 50–60 px 높이)에 초승달처럼 보인다.
  - 피격 f2–9에는 칼날이 화면 가운데로 내려와 잘 보인다.
  - 참고: 3D 영상의 왼쪽 위 글자 라벨이 유지 프레임에서 칼날 일부를 가린다. 영상 자료 문제이고 게임과는 무관하다.
- **증거:** `evidence/GuardHigh_Side_hold_FP_vs_side.png`, `GuardHighHit_f0-12.png`

### QA4-03 GuardHighEnter 1x f9: 칼날이 위 가장자리에서 잘려 1프레임 줄어듦 — 심각도 **낮음**, 담당 **3D**

- **재현:** `GuardHighEnter_FP_1x.mp4` #8–#10, `sequence_FP_1x` #134–#136
- **실제:**
  - 오버슈트 정착 중 칼끝은 f8 대비 8.8 mm만 움직인다.
  - 그런데 칼날이 화면 위 가장자리에 걸쳐 있어 보이는 밝은 칼날 면적이 크게 변한다: f8 31.4k → f9 22.9k → f10 30.5k px(−27%).
  - 정상 속도에서 칼날이 한 번 "깜빡"하는 것처럼 보일 수 있다. 검사기에서도 튀는 프레임으로 잡혔다.
- **증거:** `evidence/GuardHighEnter_1x_f8-10_top_edge.png`

### QA4-04 기존 가드 진입 f9(시퀀스 #69): 칼날 반사광이 1프레임 번쩍임 — **정보**, 담당 **3D(렌더)**

- 칼날 영역 평균 밝기가 87 → 100 → 87로 튄다. 이 프레임에서 손 회전은 f8 대비 1.5°다.
- v02 QA-06과 같은 현상이다(v03 렌더를 복사해 씀). 애니메이션 결함이 아니라 Cycles 조명 결과다[추정]. 엔진 셰이딩에서는 미검증이다.
- 증거: `evidence/seq_68-70_GuardEnter_f8-10_flash.png`

### QA4-05 Dash 운반 진입 f8.5–9.25: 손목 편위 여유 4.74° — 심각도 **낮음**, 담당 **3D**

- Dn4(5.98°)와 Dhold(5.33°) 사이 곡선에서 여유가 4.74°까지 내려간다. 3D 목표 6°보다 낮고 보고서에는 없다.
- 넘지는 않는다. 근거: `measure_v04.json` Dash f9.

### QA4-06 Dash 1인칭: 운반 중 칼날이 화면에 보이지 않음 — **정보**

- f8.75–22.25에 화면 아래 가운데에 팔과 칼자루 끝만 보인다(3D 보고서 1절과 같다).
- 사용자 지시(칼날 수평)는 측면·수치로만 확인된다. 1인칭에서 칼날을 볼 필요가 있는지는 기획 확인 사항이다.
- 근거: `evidence/Dash_FP_f8-23_carry.png`

## 11. 미확인 (미검증)

- **몸 간격**(보고서: 상체·허리 근사 캡슐): `.blend`에 몸 메시가 없어 다시 재지 못했다. 측면 영상의 회색 몸은 렌더 때만 쓴 근사체다.
- **Unity:** 임포트, 루프 재생, 엔진 카메라에서의 가장자리 노출, 게임 판정(위·옆 공격 막기 범위). 판정 기준이 정해져 있지 않다.
- **플레이 테스트:** 새 가드 2종의 실제 가독성은 사람 대상 테스트를 하지 않았다. 7절은 화면 측정과 QA 시각 판단이다.
- **간이 렌더로만 본 동작:** 기존 가드 4개와 GuardSlam f0–6은 이번 버전의 Cycles 0.25 영상이 없다. 시퀀스 1x(v03 렌더 복사)와 Workbench 렌더로만 봤으므로 재질·조명 관련 노출은 미확인이다.
- **측면 영상:** 새 가드 Enter·Hit·Exit의 측면 시트는 직접 보지 않았다(1인칭과 수치로만 확인).
- **효과음·음악:** 오디오 스트림이 없고 검수 범위 밖이다.
- **기계팔 교체 후 교차·노출:** 다음 단계.

## 12. 재현 명령 (작업 폴더 `ArtSource/Anim/Katana/moves6`)

```
set B="C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
python qa_v04/tools/qa_hashes.py qa_v04/hashes_before.json
python qa_v04/tools/qa_video.py
%B% -b --factory-startup --disable-autoexec Moves6_anim_v04.blend --python qa_v04/tools/qa_inspect.py -- qa_v04/blend_inspect.json
%B% -b --factory-startup --disable-autoexec Moves6_anim_v04.blend --python qa_v04/tools/qa_measure.py -- qa_v04/measure_v04.json 0.25
%B% -b --factory-startup --disable-autoexec Moves6_anim_v02.blend --python qa_v04/tools/qa_measure.py -- qa_v04/measure_v02.json 0.25
%B% -b --factory-startup --disable-autoexec <v04|v03|v02 .blend> --python qa_v04/tools/qa_keys.py -- qa_v04/keys_<이름>.json
   (keys_Moves6_keyposes_v01.json은 qa_v02에서 복사: 키포즈 파일은 v02 검수 이후 그대로)
%B% -b --factory-startup --disable-autoexec Moves6_anim_v04.blend --python qa_v04/tools/qa_render.py -- qa_v04/frames/GuardEnter_wb_quarter Katana_GuardEnter 0 11 0.25
   (같은 방식: GuardHit 0 12, GuardExit 0 13, GuardSlam 0 6 → *_wb_quarter, GuardHold 0 30 1 → GuardHold_wb_1x)
python qa_v04/tools/qa_sheets.py
python qa_v04/tools/qa_analyze_v04.py
python qa_v04/tools/qa_hashes.py qa_v04/hashes_after.json qa_v04/hashes_before.json
```
