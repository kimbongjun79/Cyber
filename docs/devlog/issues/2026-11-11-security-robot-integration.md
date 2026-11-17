# [Cyber] 경비 로봇 v02(모델·리그·5동작)를 Enemy_BasicShooter 22기에 반입
- 날짜: 2026-11-11
- 상태: 로봇 반입 QA 완료(아래 4절의 실제 Play 확인 범위 한정). 로봇과 무관한 게임 전체 차단 1건(플레이어 총기 자기 피격)은 5절에서 맵 세션이 해결했다.
- 담당: 개발팀
- 근거: 변경 파일 아래 목록, Unity 6000.3.24f1 에디터(MCP) 편집 모드 검사, 에디터 Play 스모크 로그 `Backups/RobotIntegration_20261111/smoke/smoke_log.txt`, 캡처 `docs/devlog/issues/img/2026-11-11-security-robot/`

## 1. 최초 상태
- 기대 동작: 3D팀 v02 경비 로봇(24본, 5클립)이 실제 씬 22기에 보이고, 대기·조준 예고·발사·피격·사망 동작을 하며, 기존 판정(시야·사격 원점 `Eye`, 1 s 예고/0.3 s 고정/1.6 s 대기, 체력 2, 피해 1)과 체크포인트 초기화가 그대로여야 한다.
- 구현 전 상태: `Enemy_BasicShooter.prefab`은 박스 Body/Visor/Gun과 `Tut_Enemy*` 단색 재질. `EnemyArmAim.cs`는 있었지만 어디서도 쓰지 않았고 Unity에서 컴파일 검증된 적이 없었다. 반입 준비본(`Backups/RobotIntegration_20261110/staged/`)은 Unity에서 실행된 적이 없었다.
- 기준선: 22기 위치·회전·section·사거리 오버라이드 `Backups/RobotIntegration_20261111/baseline_enemies_before.txt`. 변경 전 파일 백업 `Backups/RobotIntegration_20261111/before/`.

## 2. 변경과 시도
### 시도 1: 준비본 스크립트를 최신 파일과 대조해 병합, editor API로 반입
- 변경 파일·핵심 변경:
  - `Assets/Tutorial/Scripts/EnemyShooter.cs`: 최신 Assets판(Eye = 루트 + 1.5 m 포함) 위에 Animator/`EnemyArmAim` 연결만 병합. 판정 코드(시야·탄도·피해·타이밍)는 바꾸지 않음.
  - `Assets/Tutorial/Scripts/EnemyArmAim.cs`: `ResetPose()` 추가(리셋 시 IK 잔여 제거), 주석 오타 수정.
  - 반입: FBX·텍스처 4장 → `Assets/Tutorial/Enemies/SecurityRobot/`, 재질 4개, 컨트롤러, Hit 마스크, 프리팹 `Model` 교체(GUID `310d5ecfbd32c6a41a124de172a75fb9` 유지).
- 실제 실행/검증 및 결과: 준비본 그대로 `bakeAxisConversion = true`로 반입하자 `MuzzleSocket`이 (−0.25, 1.25, −0.80)으로 정면이 −Z로 뒤집혔다.
- 판정: 실패(축 설정) → 시도 2

### 시도 2: Bake Axis Conversion 끔 + 변경 관련 문제 수정
- 변경:
  - FBX `bakeAxisConversion = false` → `MuzzleSocket` (0.25, 1.25, 0.80) = `Muzzle`, 정면 +Z.
  - 텍스처 유실 방지: Hit/Dead 재질을 Body 재질 복제로 생성(Base·Normal·MetallicGloss·Occlusion 동일). Body 렌더러는 슬롯 1개라 바이저(별도 메시)는 교체 대상이 아니다.
  - Hit 레이어 오른팔 침범: FBX 실측으로 Hit 클립의 총팔 로컬 회전 변화는 0°(몸통 11.2°, 골반 2.5 cm)였다. 이를 데이터 우연이 아닌 계약으로 고정하려고 Hit 레이어에 `SecurityRobot_HitMask`(Clavicle_R 이하 6개 제외)를 걸었다.
  - 리셋 포즈: `ResetState`에서 `EnemyArmAim.ResetPose()` → `Animator.Rebind()` → Idle 진입. 사망 시 루트 기울임(80°) 제거, Exit 클립이 대신한다.
  - Invoke 잔재: `Invoke(HideShot)`를 기존 `flashUntil`과 같은 타이머 방식(`shotFlashUntil`)으로 바꾸고 리셋에서 초기화.
  - `WarningLight` 프리팹 기본값을 꺼짐으로(코드가 조준 중에만 켬). 켜진 상태로는 편집 화면에서 로봇 전체가 붉게 보였다(`edit_q3r_warninglight_on_before.png` → `edit_q3r_nolight.png`).
  - 더 이상 참조가 없는 `Assets/Tutorial/Materials/Tut_Enemy{,Hit,Dead,Visor}.mat` 삭제(참조 0 확인, 백업 `before/Materials/`). `Tut_Gun`은 다른 곳에서 쓰므로 유지.
- 실제 실행/검증 및 결과:
  - 컴파일: 스크립트 변경마다 refresh 후 콘솔 오류·경고 0.
  - 재질: Body/Hit/Dead = URP Lit, `_BaseMap`(sRGB) `_BumpMap`(NormalMap, 선형) `_MetallicGlossMap`(선형, 알파 있음, `_Smoothness` 1, 채널 0) `_OcclusionMap`(선형), 키워드 `_NORMALMAP _METALLICSPECGLOSSMAP _OCCLUSIONMAP`. 텍스처 2048 반입.
  - 클립: Idle 3.0 s(루프)·AimTelegraph 1.0 s·Fire 0.3 s·Hit 0.367 s·Exit 1.4 s, 30 fps, 25개 본 회전 커브. 총구 오차(Unity 키프레임 감축 포함): Idle ≤ 0.34 cm, Aim 끝 0.01 cm, Fire 0/0.3 s 0.01 cm.
  - 씬: 22기 모두 `Model`·컨트롤러·`EnemyArmAim` 연결, 위치·회전·section·사거리 오버라이드가 기준선과 같음, 씬 dirty 아님(저장·재생성 안 함).
  - IK(프리팹 격리 장면, Aim 마지막 포즈, 5° 간격 2,520방향): 총열 방향 오차 ≤ 0.03°, 총구 수직 오차 0.00 cm. 정면대 425/425 총구 일치(슬라이드 0). 급하강대(pitch ≤ −55°) 404/504 일치, 최대 슬라이드 13.3 cm. 그 밖 909/1591, 최대 슬라이드 18.2 cm(모두 사격선 위). 3D팀 프리뷰 10방향(Front, Left/Right45·90, Up30, Down40, **Down61, Down61Left30, Down61Right30**) 모두 오차 0·슬라이드 0.
  - 편집 모드 캡처: `edit_front_nolight.png`, `edit_q3r_nolight.png`, `edit_side_nolight.png`, `edit_closeup_arm.png`.
  - 에디터 Play 스모크(가상 Input System 키보드·마우스, 실제 장치는 잠시 끄고 복원; 위치 잡기만 `PlayerMotor.Teleport`): **30/30 통과, 콘솔 오류 0**.
    | 항목 | 결과 |
    |---|---|
    | 노출 → 예고 → 발사 | 등 뒤 134° 위치에서도 다음 프레임 조준 시작, 1.011 s 뒤 발사, 피해 1(원점 = Eye), 발사 순간 Animator `Fire` |
    | 조준 IK | 48프레임 총열-조준선 오차 0.000°, 총구 수직 오차 0.00 cm |
    | 고정 중 회피 | 0.75 s에 대시(Ctrl+D) 7.6 m → 빗나감, 고정 방향 변화 0.000° |
    | 엄폐 취소 | D 이동으로 높은 엄폐 뒤 → 예고 0.17 s에 취소, 발사 없음 |
    | 총 1발 / 2발 | 1발: 체력 1, Hit 레이어 재생, 흰 발광 재질, 조준 중 총구 고정 유지(오차 0) / 2발: Dead, `Exit`, 콜라이더 끔, 조준선 끔 |
    | 죽은 적 | 3.6 s 동안 사격·조준선 없음, Exit 끝 포즈 골반 0.576 m |
    | 근접·투척·수류탄 | 카타나(1+좌클릭), 투척무기(Q), 수류탄(G 누름→뗌, 13 m) 모두 처치 → `Exit` |
    | 사망 재시작(CP0) | 로봇 사격 3회로 사망 → 1.2 s 뒤 부활, 22기 위치·회전 기준선 일치, 처치 적 Idle 포즈(골반 1.041 m)·체력 2·재질·콜라이더 복원 |
    | CP2 재시작 | Esc+Enter → 2층 3기 복원, 1층 처치 적은 계속 사망(현재 층 이상 규칙) |
    | 일시정지 | 예고 0.41 s에서 Esc → 1.5 s 동안 예고 시간·Animator 정지, 발사·피해 없음, Esc로 재개 후 발사 |
    | 종료 전 안전 | CP2 벙커 부활 후 3 s 무피격, 체력 3/3 → Play 종료 |
    - Play 캡처: `play_01_aim_telegraph.png`, `play_02_aim_telegraph_player_view.png`, `play_03_fire_shot_line.png`, `play_04_cover_cancel.png`, `play_05_hit_flash.png`, `play_06_exit_dead.png`, `play_07_reset_idle.png`, `play_08_paused_aim.png`, `play_09_cp2_reset.png`.
  - 정리: 임시 스모크 스크립트(`Assets/RobotSmokeTemp/`) 삭제 후 재컴파일, 콘솔 오류 0. 입력 설정(background/editor 입력 동작)·장치·`PlayerSettings.runInBackground`(False) 원래대로, 씬 dirty 아님.
- 판정: 개선

## 3. 최종 결과
- 채택한 변경과 이유: 시도 2. 판정 원점·타이밍을 건드리지 않고 표시(Animator·IK·재질)만 얹었으며, 리셋·Hit 레이어·재질 교체 문제를 코드와 에셋 계약으로 막았다.
- 최초 대비 확인된 차이: 박스 → 텍스처 로봇(편집 모드에서 22기 보임), 5동작 재생, 총열이 조준선과 일치. 판정 수치(1.011 s 예고, 피해 1, 체력 2)는 그대로.
- 검증 경로 및 결과: 위 표. 씬 `Assets/Scenes/Tutorial_Blockout.unity`에서 Play.
- 미해결·미검증 항목:
  - 사람의 실제 마우스 조작감, 게임 화면 크기에서 로봇 자세가 읽히는지(시각 만족도는 3D팀 판단).
  - 3·4층 로봇과 감시탑 3기는 같은 프리팹이지만 개별 Play 시나리오는 하지 않았다(4층 로봇 1기가 대시 중 실제로 사격한 것은 로그에 있음).
  - 성능 프로파일(22기 AlwaysAnimate + IK) 미측정.
  - 사운드: 로봇 소리 에셋·재생 코드 없음. 재생 지점(예고 시작/발사/피격/사망)은 `Assets/Tutorial/README.md`에 적었고 사운드팀 명세 요청이 필요하다.
  - Notion 전송 안 함(요청·승인 없음).

## 4. QA 결과 (RobotFinalGameplayQA, 2026-11-11)
- 환경: Unity 6000.3.24f1 에디터 Play, `Assets/Scenes/Tutorial_Blockout.unity`, Game 뷰 1920×1080, 플레이어 카메라 FOV 70. 입력은 가상 Input System 키보드·마우스(실제 장치는 QA 동안 끄고 복원)로 했다. 마우스 delta로 조준하고, 클릭·`2`·`Q`·`Esc`·`Enter`를 입력했다. 순간이동(`PlayerMotor.Teleport`)은 위치를 잡을 때만 썼다. 피해 함수는 직접 호출하지 않았다.
- 증거: 로그 `docs/devlog/issues/img/2026-11-11-security-robot/qa/qa_log.txt`(Play 4회, 각 회차는 `BOOT` 줄로 시작). 캡처도 같은 폴더에 있다. `_player`는 실제 게임 카메라 캡처, `_player_crop2x`는 그 2배 확대, `_screen`은 HUD를 포함한 Game 뷰, `_obs_*`는 관찰 카메라 캡처다.
- 임시 도구 `Assets/QATemp_RobotFinal/`은 삭제 후 재컴파일했다. 입력 설정, 장치, `runInBackground`(False)를 복원했다. 씬은 dirty가 아니며 저장하지 않았다. 생산 코드는 수정하지 않았다.

| 항목 | 판정 | 근거 |
|---|---|---|
| 시작 시 22기 Idle, 기준선 일치(위치·회전·section·사거리) | PASS | 매 Play `START idle=22/22 mismatches=none`. 종료 후 편집 모드 값도 기준선과 같다. |
| 5동작 가독성(실제 카메라 1080p) | PASS(3D팀 최종 판단) | Idle(36 m): `qa_01_idle_36m_*`, 약 30 px, 어두운 배경에서 대비가 낮다. Aim·Fire(12 m): `qa_10_T1_45_b/c_*`. Hit: `qa_31_PerchE_kill_d_hit0_flash_*`(흰 발광 보임). Exit: `qa_10_T1_45_f_exitEnd_*`. |
| 노출 → 예고 → 발사, 발사선 끝 = 플레이어 | PASS | 2~4회차 SHOT 150건 모두 `ENDS ON PLAYER`(캡슐 축에서 0.17~0.28 m). 판정 원점은 Eye이고 피해는 1이다. |
| 총 1발 Hit / 2발 Exit | PASS | T1_45, Perch_E/W/NW(지면에서 사격), T3_240(2층에서 3층으로 사격). 1발에 Hit 레이어 + BodyHit, 2발에 Dead·Exit·콜라이더 꺼짐. |
| 사망 후 사격 중지 | PASS | `DEAD-WATCH` 12회 모두 `shots=0 lineOnWhileDead=0`(약 3 s). |
| 일시정지 | PASS | 예고 0.424 s에서 Esc를 누르고 실시간 1.5 s 대기 → stateTime·Animator가 그대로다. 재개 0.58 s 뒤 발사(기대값 0.58). `qa_20_pause_T1_250_screen.png` |
| Esc+Enter·사망 리셋(CP0~CP4) | PASS | `RESET` 24회 모두 `baselineMismatch=none notRestored=0`. CP2에서는 sec1 Perch_E가 사망 유지, CP4에서는 sec3 T3_280이 사망 유지(`qa_40/42_*`). |
| 감시탑 3기 하향 조준 | PASS | 하향 −40~−52°에서 총열 축 오차 ≤0.02°, 슬라이드 0, 몸통 관통 없음(`qa_30/32/34_*_steep_*`). 탑 위 Exit도 접지된다(`qa_31_PerchE_kill_f_exitEnd_obs_top.png`). |
| −61° 하향 | 미검증(맵에서 발생 불가) | 서 있을 수 있는 모든 위치를 샘플링했을 때 최대 −50.0°, 실측 최대 −52.2°(Perch_NW 발사 프레임). 탑 3×3 상판 모서리가 더 가파른 시야를 막는다. 수용 기준 재정의가 필요하다(기획·3D팀). |
| 3·4층 근접 엄폐: 총열 몸통 관통 / 퇴장 접지 | PASS | T3_280(엄폐 가로질러 3.3 m, 엄폐 위 +44~74°, 상향 +59~64°), T3_50, T3_240, T4_110 모두 관통이 보이지 않았다. Exit 12회: 골반 0.56~0.58 m, 발목 0.12 m, 뼈가 지형 안에 들어간 경우 0, 허공 0. |
| IK 극단 슬라이드 | PASS(경미) | 실제로 관찰된 최대값은 12.3 cm. T3_280이 등진 상태(−142°)에서 +59° 위의 플레이어를 포착한 직후 0.16 s 동안 팔이 뒤로 뻗고 손목볼이 엄폐 윗면에 닿는다(`qa_61_T3_280_up_h_slide_*`). 그 밖의 모든 경우는 0이다. |
| Eye/총구 시각선 차이: 지형 관통 | 경미(Minor, 시각) | Eye 레이는 막히지 않아 명중하지만, 총구에서 시작하는 선 일부가 지형 안을 지난다. T4_110 → 3층 링 플레이어: 총구 앞 3.39 m 구간이 T4 바닥 모서리 안을 지난다(예고 10~16프레임과 발사선)(`qa_51_T4_110_edge_c_shot_obs_geom.png`). T3_50 → 지붕 위: Roof 모서리. 감시탑 포착 첫 프레임 1프레임. Perch_NW: T2_50 3~5프레임. 플레이어 화면에서는 선이 로봇 발치 모서리에서 나오는 것처럼 보인다. 담당: 개발(표시) / 기획(허용 판단). |
| Console | PASS | 4회 Play와 정리 후 재컴파일까지 error·warning 0. |

- 범위 메모: 지시된 `T4_240`은 씬에 없다(Tier4에는 110/255/275/30/300/330/70만 있다). 대신 `T3_240`을 검사했다.
- 관찰(로봇 범위 밖): 4층 중심부나 벙커 지붕에서는 6~8기가 동시에 예고선을 그려 화면이 붉은 선으로 뒤덮인다(`qa_61_T3_280_up_b_aim055_player.png`). 레벨·난이도 판단은 기획팀이 한다.
- **게임 전체 차단(로봇과 무관, 별도 담당)**: 3·4층(CP3 스폰 (9.70,9.04,15.75), T3 벙커 지붕, T3 링, T4)에서 카메라가 아래를 향하면(−5° 이하) `PlayerWeapons.Fire`의 레이 첫 히트가 플레이어 자신의 CharacterController(거리 0 m)가 된다. 그 결과 실제 Play에서 T3_50에 3발을 쏴도 무효였고, 플레이어가 '총기'로 피격되어 사망했다(`qa_log.txt` `name=총기`, `KILL-FAILED Enemy_T3_50`). 1·2층에서는 발생하지 않았다. 기대 결과는 자기 콜라이더를 무시하는 것이다. 코드 근거: hitMask -261에 Player 레이어 0(Default)이 포함되고, 자기 제외 필터가 없다. 높이에 따라 달라지는 이유는 확인하지 못했다. 그래서 3층 이상 로봇 처치는 투척무기(Q)로 검증했다. 담당: 플레이어/맵 세션.
- 미검증: 실제 사람의 마우스 조작감, Windows 빌드, 성능, 사운드(범위 밖).

## 5. 플레이어 무기 자기 피격 해결 (맵 세션, 2026-11-11)
- 원인: 카메라(눈높이 1.62 m)가 플레이어 캡슐(1.8 m, r 0.35) 위쪽 반구 안에 있다. 무기 `hitMask`(-261)가 Default 레이어의 플레이어 CharacterController를 포함했다. "레이 시작점이 안에 있는 콜라이더는 맞지 않는다"는 가정이 아래를 볼 때 성립하지 않아, 첫 히트가 자기 캡슐(0 m)이 됐다. 같은 마스크를 쓰는 카타나 가림 판정(`Linecast`)도 자기 캡슐에 막힐 수 있었다. 층에 따라 다른 이유는 여전히 미확인이다.
- 수정:
  - `ProjectSettings/TagManager`: `Player` 레이어(9번) 추가.
  - `TutorialBlockoutBuilder`: 플레이어 루트를 `Player` 레이어로 두고, 무기 `hitMask`를 `~(Viewmodel|Ignore Raycast|Player)`(= -773)로 바꿨다.
  - `PlayerWeapons.Fire`: 자기 콜라이더면 피해를 주지 않는다.
  - `KnifeProjectile`: 대상이 `PlayerHealth`면 피해를 주지 않는다.
  - 적 `sightMask`, `EnemyShooter`, `Enemy_BasicShooter.prefab`은 변경하지 않았다.
- 검증(에디터 Play, 가상 키보드, 피치는 반사로 설정, 매 위치 체력 복원):
  - QA가 보고한 4지점(T3 벙커 지붕, CP3, T4, T3 링) × 하향 5/15/32/60°에서 총기 2발, 투척무기, 카타나, 수류탄 궤적을 썼다. **자기 피격 0건**, 적 사격 피격 8건으로 적 공격은 정상이다.
  - 수류탄 궤적이 자기 캡슐에서 멈추지 않았다(궤적 점 2~9개).
  - 3층 `Enemy_T3_50`을 15° 하향으로 카타나 1회 공격해 처치했다(이전에는 가림 판정에 막힐 수 있던 경로).
  - 회귀: 자기 수류탄은 의도대로 1회 피해, 1층 연습 표적에 총기 명중.
  - 씬 재생성 전후 적 프리팹 MD5(`5A54B8DB…3197CC`)·GUID와 22기 위치·회전·section·사거리가 같다. 콘솔 오류 0. 임시 스모크 스크립트는 삭제했다.
- 남은 것: Eye/총구 시각선 지형 관통(4절 Minor)은 표시 문제로 미처리(개발·기획 판단).
