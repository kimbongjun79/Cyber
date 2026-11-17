# Tutorial — 회색 블록아웃 (원형 계단식 전장)

기준 문서: `docs/Tutorial_Map_Flow.md`(동선), `docs/Player_Spec.md`(조작·수치). 모든 수치는 블록아웃 시작값이다.

## 실행
- 씬: `Assets/Scenes/Tutorial_Blockout.unity` (Build Settings에 추가됨). Play 후 바로 조작.
- 조작(2026-11-17 변경, 세부는 `docs/Player_Spec.md`): WASD 이동, Shift 달리기, G 걷기 전환, Space 점프(공중에서 한 번 더 = 더블 점프)/벽 이탈, Ctrl 대시(공중 1회), C 앉기, 좌클릭 카타나 3단 공격, 우클릭 누르고 있기 가드(가드 중 좌클릭 = 내려찍기 강공격), Q 왼손 단검 투척, Esc 일시정지(Enter: 체크포인트에서 다시). 총기와 수류탄은 제거했다. 공중에서 정면 모서리(발 기준 2 m 이내)에 닿으면 자동으로 올라선다. 모든 수직 벽을 달릴 수 있다. 아래 검증 기록의 총기·수류탄 항목은 제거 이전 것이다.
- 결과 화면에서 Enter: 처음부터 다시.

## 구성 (저장된 씬 계층)
- `Environment/PracticeCorridor`: +z 방향 연습 통로(z 42–104). 3.8 m 더블 점프 벽, 10 m 구덩이(복귀 경사로), 무기 표적, 문 안쪽 4 m 차단벽.
- `Environment/Tiers`: 원형 4층 + 코어. 반지름 1층 30–42 / 2층 21–30 / 3층 13–21 / 4층 6–13 / 코어 0–6, 바닥 높이 0 / 4.5 / 9 / 13.5 / 18. 각 층은 박스 세그먼트 고리(층 벽과 바닥이 한 덩어리).
- `Environment/OuterWall`, `Ramps`(층 사이 접선 경사로 + 착지대, 4층→코어 반지름 경사로), `PerchTowers`(1층 2기·2층 1기), `SpawnBunkers`(2~4층), `Cover`(층이 높을수록 감소).
- `Player`: CharacterController + `PlayerMotor`(이동·더블 점프·대시·올라서기·벽달리기) + `PlayerHealth`(3회 피격 사망) + `PlayerWeapons`. 루트는 **`Player` 레이어**이며 무기 `hitMask`에서 빠진다. 카메라가 캡슐 안에 있어 포함하면 아래를 볼 때 자기 자신을 쏜다. 적 `sightMask`에는 포함된다. 카메라/뷰모델은 `Assets/FPKatana` 규약을 따른다.
- `Zones`: `Checkpoint` 5개(출발/문/2~4층) — 트리거가 아니라 **높이·반지름 범위**로 층 도달을 판정하므로 경사로든 벽 오르기든 같다. 안내·낙사·출구는 `TutorialZone`.
- `Enemies`: `Enemy_BasicShooter` 22기 — 1층 4 · 2층 5 · 3층 6 · 4층 7(감시탑 사수 3기는 사거리 60 m). section = 층 번호. 재시작 시 현재 체크포인트 층 이상 적만 초기화. 외형·동작은 아래 '경비 로봇' 절.
- `PracticeTargets`, `TutorialFlow`(체크포인트·사망/재시작·일시정지·결과), `HUD`(uGUI, 대시·공중 점프 표시 포함).

## 경비 로봇 (Enemy_BasicShooter 외형·동작)
- 원본·재현: `ArtSource/Enemies/SecurityRobot/`(v02 절). 게임 반입본: `Assets/Tutorial/Enemies/SecurityRobot/`
  - `SecurityRobot_v02.fbx`: Generic(아바타 자체 생성), Optimize Game Objects 끔, **Bake Axis Conversion 끔**(켜면 정면이 −Z로 뒤집힘), 콜라이더·카메라·라이트·블렌드셰이프 없음, 재질은 아래 `.mat`로 리맵. 클립 5개(`Robot_Idle` 루프, `AimTelegraph`/`Fire`/`Hit`/`Exit` 비루프).
  - `Textures/SR_v02_{BaseColor(sRGB), Normal(NormalMap), MetallicSmoothness(선형, R=금속 A=매끄러움), Occlusion(선형)}_4K.png`, 모두 최대 2048로 반입.
  - `Materials/M_SecurityRobot_Body`(URP Lit: Base·Normal·MetallicGloss(알파=매끄러움, `_Smoothness` 1)·Occlusion), `_BodyHit`(Body 복제 + 흰 발광), `_BodyDead`(Body 복제, Base 색 0.35), `_Visor`(붉은 발광, 텍스처 없음). Hit/Dead는 Body를 복제해 만들었으므로 텍스처를 바꾸면 세 재질을 함께 바꾼다.
  - `SecurityRobot.controller` + `SecurityRobot_HitMask.mask`
- 프리팹(GUID 유지): 루트(캡슐 콜라이더·`EnemyShooter`·`EnemyArmAim`·`Muzzle`(0.25, 1.25, 0.8)·`AimLine`·`WarningLight`(0, 1.71, 0.33), 기본 꺼짐) 아래 `Model`(FBX 프리팹 인스턴스, Animator, 루트 모션 끔, AlwaysAnimate). 이전 박스 Body/Visor/Gun과 사망 시 루트 기울임은 제거. 씬 22기는 프리팹 인스턴스라 씬 저장 없이 반영된다.
- 컨트롤러 상태 이름이 코드 계약이다. Base: `Idle`(기본)·`Aim`·`Fire`(끝나면 0.2 s에 Idle)·`Exit`. `Hit` 레이어: 가산, 가중치 1, `Empty`↔`Hit`, 마스크로 총팔 체인(`Clavicle_R` 이하 6개)을 제외한다.
- 상태 연결(`EnemyShooter.Enter`): 대기 → Idle 0.2 s 블렌드, 조준 예고 → Aim 0.15 s, 발사(Cooldown 진입) → Fire 즉시, 사망 → Exit 0.1 s. 피격 생존(`TakeHit`) → Hit 레이어 처음부터 + 0.1 s 흰 발광 재질. 사망 → Dead 재질, 콜라이더 끔.
- `EnemyArmAim`(표시 전용): Animator 뒤(LateUpdate)에서 총구 끝을 `Muzzle`에, 총열을 화면에 그려진 조준선/발사선 방향에 맞춘다. 팔 2본 IK → Spine·Chest 비틀기(합 yaw ±60°/pitch ±40°) → `Clavicle_R`(±35°) → 그래도 닿지 않으면 사격선 위 앞으로 최대 총열 길이만큼 이동. 가중치는 조준 0.15 s에 1, 발사선이 보이는 0.08 s 유지 후 0.12 s에 0. 시야·탄도·피해·타이밍은 읽지도 바꾸지도 않는다.
- 판정(변경 없음): 시야·사격 원점 `Eye` = 루트 + 1.5 m(캡슐 안, 등 돌린 적도 감지), 노출 → 1.0 s 예고(마지막 0.3 s 방향 고정) → 히트스캔 1회 피해 1 → 1.6 s 대기, 체력 2. 고정 전 시야를 잃으면 취소.
- 체크포인트 재시작(`ResetState`): 위치·회전·체력·콜라이더·재질 복원, 발사선 타이머·IK 포즈 정리 후 `Animator.Rebind`로 Idle에서 다시 시작.
- 다른 팀 인터페이스: 사운드는 아직 없다(에셋·재생 코드 없음). 재생 지점이 필요하면 `EnemyShooter.Enter(Aiming)`(예고 시작), `Shoot`(발사), `TakeHit`(피격), `Die`(사망)이 이벤트 위치다. 3D 교체 시 본 이름 24개·소켓(`MuzzleSocket`, `VisorSocket`)·클립 이름 5개와 재질 슬롯 이름 2개를 유지해야 이 프리팹·컨트롤러가 그대로 동작한다.

## 재생성
`Tools/Tutorial/Build Blockout Scene`은 `Assets/Tutorial/Materials`, 표적·투척물 프리팹, `Assets/Scenes/Tutorial_Blockout.unity`를 **덮어쓴다**. 적 프리팹(`Enemy_BasicShooter`, 로봇·Animator 포함)은 적 제작 작업 소유이며 빌더는 배치만 한다. 프리팹이 없으면 빌드를 중단한다. 씬에서 손으로 옮긴 배치를 보존하지 않으므로, 손으로 편집을 시작한 뒤에는 실행하지 않는다.

## 검증 기록
- 2026-11-10 일직선 맵 기록은 폐기(맵 개편).
- 2026-11-11 원형 맵, 에디터 Play + 가상 키보드(임시 스모크 스크립트, 검증 후 삭제): 한 번 점프로는 3.8 m 벽 불가, 더블 점프+올라서기로 통과 · 질주 점프만으로는 10 m 구덩이에 떨어지고 공중 대시로 건넘 · 표식 없는 일반 통로 벽에서 벽달리기 후 벽 점프로 구덩이 횡단 · 1층에서 경사로 없이 더블 점프+올라서기로 2층 진입(CP2) · 2층→3층 경사로를 걸어 올라 착지대를 거쳐 3층 진입(CP3) · 문/2/3/4층 부활 지점 각 3초 무피격 · 4층 노출 시 3회 피격 사망 → 1.2초 뒤 4층 벙커 부활 · 코어 꼭대기 도달 시 완료 · 저층 감시탑이 2층 경사로·코어 꼭대기의 플레이어를 실제로 맞힘. 실제 마우스 조작감과 고층 난도는 미검증.
- 경사로 착지대는 경사로 끝에서 시작하는 솔리드 블록이다. 경사로 위로 겹치면 머리가 걸려 오르지 못한다(2026-11-11 재현·수정).
- 2026-11-11 경비 로봇 반입(편집 모드 + 에디터 Play, 가상 키보드/마우스, 임시 스모크 스크립트는 검증 후 삭제, 상세 `docs/devlog/issues/2026-11-11-security-robot-integration.md`):
  - 편집 모드: 씬 22기 모두 `Model`·컨트롤러·`EnemyArmAim` 연결, 위치·회전·section·사거리 오버라이드가 반입 전 기준선과 같음, 씬 미저장(dirty 아님). 정면 +Z(`MuzzleSocket` = `Muzzle`), Aim 마지막 포즈에서 IK 2,520방향 총열 방향 오차 ≤ 0.03°, 정면대(yaw ±60°, pitch −52~+30°) 425/425 총구 일치, 10개 프리뷰 방향(Down61·Down61±30 포함) 오차 0.
  - Play 30/30 통과, 콘솔 오류 0: 노출 → 1.01 s 예고 후 발사·피해 1, 조준 중 IK 총열 오차 0.000° · 고정 0.3 s 중 대시 회피(방향 변화 0°) · 고정 전 엄폐로 0.17 s에 취소 · 총 1발 Hit(가산 레이어+흰 발광, 총구 고정 유지)/2발 Exit · 죽은 적 3.6 s 무사격 · 카타나·투척무기·수류탄 처치 · 사망 → 부활 시 22기 기준선 복원(Exit에서 Idle 포즈 복귀) · CP2에서 Esc+Enter 재시작 시 2층 이상만 복원, 1층 처치 적 유지 · 일시정지 중 예고 시간·Animator 정지 · CP2 부활 후 3초 무피격.
  - 미검증: 실제 마우스 조작감, 게임 화면 크기에서의 읽힘, 3~4층·감시탑 로봇의 개별 동작(같은 프리팹), 성능 프로파일.
- 2026-11-11 상층 자기 피격 수정 후(맵 세션, 임시 스크립트는 검증 후 삭제): QA 보고 4지점 × 하향 5/15/32/60°에서 총기·투척무기·카타나·수류탄 궤적 자기 피격 0건, 3층 적 15° 하향 카타나 처치, 자기 수류탄 1회 피해 유지, 적 프리팹 MD5·22기 배치 불변. 상세는 이슈 문서 5절.
