# FPKatana — 1인칭 카타나 Idle / Walk r5 엔진 검사 (오른손 한 손 파지)

현재 FBX 내용은 `C:/dev/varco_hands_compare/fp_anim/final/idle_walk_r5/FP_Katana_IdleWalk_r5.fbx`입니다. **칼은 오른손만으로 듭니다**(`WEAPON` 부모 `VM_Root`, 왼쪽 본 의존 없음). 왼손은 칼에서 떨어져 화면 밖에 있고, 나중에 투척 무기 레이어가 움직입니다. 손가락 메시·본 길이와 오른손 파지도 바뀌었습니다. 메시와 애니메이션이 한 FBX에 함께 있으므로 `ImportFromSource`로 통째로 교체합니다. 프로젝트 안에서는 버전과 무관하게 `Models/FP_Katana_IdleWalk.fbx` 경로/GUID를 유지합니다. 재질·텍스처는 r1–r5 이미지 8개의 MD5 및 노드 파라미터가 모두 같아 재사용합니다.

## 실행 / QA
- 씬: `Assets/Scenes/FPKatana_Test.unity` (Build Settings에도 활성 씬으로 추가).
- WASD 이동 **2.4 m/s**, 왼쪽 Shift **2.88 m/s**, 마우스 시점, Esc 커서 해제, 클릭 다시 잠금, B 카메라 밥 켜기/끄기(기본 꺼짐).
- `FPTestPlayer.AutoWalkForward`는 무입력 캡처용입니다. 실제 입력 검사는 Inspector 조작 대신 별도 가상 Input System Keyboard의 W / W+Shift 이벤트로 합니다.
- `Tools/FPKatana/Build Windows Player (test scene only)` → `Builds/FPKatana_Test/FPKatana_Test.exe`. SampleScene을 포함하지 않는 전용 빌드이며 결과는 같은 폴더 `build_report.txt`에 기록합니다.
- 검사 메뉴: `Check Import Compression`, `Check Animator at 60 Hz`, `Check Simulated Keyboard Play`.
- 증거: `C:/dev/varco_hands_compare/fp_anim/final/idle_walk_r2/` … `idle_walk_r5/` 아래 `unity_check/`. 검사 대상 경로는 `FPKatanaChecks.Output`으로 바꾸며 에디터 SessionState에 유지됩니다. 압축 비교·시뮬레이션 CSV·실제 입력 Play CSV·프레임 캡처를 저장합니다. Play 검사는 외부 키보드/마우스/게임패드를 잠시 비활성화하고 끝나면 복원합니다. 파일 캡처 I/O 프레임은 프레임 시간과 함께 기록됩니다. Play 검사는 활성 씬을 실행하므로 먼저 테스트 씬을 열어야 합니다(다른 세션의 씬이 저장되지 않았으면 열지 않습니다).

## 에셋 / 저장된 계층
- `Models/FP_Katana_IdleWalk.fbx`: Generic, Bake Axis Conversion 켬, 압축 Off, Optimize Game Objects 끔. `FP_Idle` 0–180(6 s), `FP_Walk` 0–20(0.666667 s), Loop Time 켬 / Loop Pose 끔. `FP_IW_Base` 0–1 비루프.
- `Animation/FPKatana_Viewmodel.controller`, `Prefabs/FP_Katana_Viewmodel.prefab`: FBX 변형 프리팹, Animator Always Animate, 루트 모션 끔, 뷰모델 그림자 드리우기 끔.
- `Animation/FP_LeftArm.mask`: Transform 마스크. `VM_Rig/VM_Root/UPPER_L`과 그 아래 왼팔 체인 24본만 켭니다(r5 README 3절 목록; 문서의 "25개"는 목록 기준 24개).
- 컨트롤러 레이어 2 `Throw`: Override, 기본 weight **0**, 마스크 `FP_LeftArm`, 기본 상태 `Empty`(모션 없음, Write Defaults 끔). 투척 클립을 이 레이어에 넣고 투척 시 weight 0→1(0.1–0.15 s). Additive로 만들 경우 레퍼런스 포즈는 `FP_IW_Base` f1. 메뉴 `Tools/FPKatana/Build Left Arm Mask + Throw Layer`로 다시 만들 수 있고 `Build Test Scene`도 이를 포함합니다.
- Throw 레이어 검증(`idle_walk_r5/unity_check/throw_layer_mask_test.txt`): 왼팔·오른팔·WEAPON·VM_Root에 커브가 있는 테스트 포즈를 weight 1로 걸면 왼팔 체인만 움직이고, 오른팔·칼·나머지 본은 0.000000 mm / 0° 그대로입니다. 빈 상태 그대로 weight 1이어도 포즈 변화 0입니다.
- `Materials/FP_Arm`, `V16_Hand`, `V16_Cup`, `Katana`: URP Lit. `Textures/`는 albedo(sRGB), normal, metallic/AO/smoothness 마스크(선형)입니다. 팔 마스크는 R=metallic, G=AO, A=smoothness. 손·커프는 Blender 노드의 색 보정이 구워진 albedo를 사용합니다.
- `Materials/Env_*`, `Textures/Env_Grid.png`: 1 m 바닥 격자와 크기 비교 소품.
- 저장된 씬: `FPKatana_Player`(CharacterController 높이 1.8 m) → `CameraPivot`(눈 1.62 m) → `PlayerCamera` → `ViewmodelCamera` 및 `FP_Katana_Viewmodel`.
- 뷰모델은 눈 원점에 로컬 위치/회전 0, 배율 1. 모든 하위 오브젝트는 **Viewmodel 레이어(8)**.
- Base `PlayerCamera`: vFOV 60°, near 0.1 m, Viewmodel 제외. URP stack에 `ViewmodelCamera`를 넣습니다.
- Overlay `ViewmodelCamera`: vFOV 60°, near **0.05 m**, far 5 m, Viewmodel만 렌더, 깊이 초기화, shadow rendering 켬. 벽이 팔/칼을 가리지 않도록 월드 다음에 그립니다. AudioListener는 Base 카메라에 하나만 있습니다.

## 애니메이션 / 사운드 인터페이스
- `Speed` float(실제 수평 m/s): >0.2면 Walk, <0.1이면 Idle. 전환은 0.2 s 고정 크로스페이드, Exit Time 끔, Offset 0, 중단 없음.
- `WalkSpeedMul` float: **Clamp(speed / 2.4, 0.85, 1.2)**. 2.04–2.88 m/s에서 153–216 spm, 명목 180 spm. 범위 아래를 천천히 걷는 용도로는 별도 클립/블렌드가 필요합니다.
- Walk φ0은 오른발 접지 직후 처짐 바닥이고, 접지는 **L φ0.30 / R φ0.80**입니다. 재진입 시 φ0부터 시작하며 재생 중 속도가 바뀌어도 Animator 정규화 위상이 연속입니다.
- r3의 손가락 감기·Walk squeeze는 FBX 본 애니메이션에 구워져 있습니다. 별도 런타임 손가락 드라이버는 없습니다.
- `WEAPON` 소켓: `VM_Katana` 로컬 위치/회전 0, 배율 1. 교체 무기는 소켓 공간에서 m 단위로 작성합니다(Blender +Y 칼날 방향).
- 발소리/오디오 버스/실제 AudioClip은 제공되지 않았고 생성하지 않았습니다. 사운드팀 연동 지점은 Walk 접지 위상이며 이벤트는 아직 클립에 넣지 않았습니다.
- 카메라 밥: 옵션, 기본 끔. 세로 ±10 mm(낮은 위상 φ0.40 / 0.90), 좌우 ±4 mm, 롤 ±0.1°, 0.2 s 감쇠. 원본 README의 시작 권장값입니다.

## 같은 규약의 FBX 개정본 교체
에디터/MCP에서 `FPKatana.EditorTools.FPKatanaTestSceneBuilder.ImportFromSource("절대경로/새파일.fbx")`를 호출하면 안정 경로에 복사하고 권장 리그/축/클립/루프/루트 베이크/압축/재질 리맵을 다시 적용합니다. 모델 GUID를 유지하므로 같은 본·테이크·재질 규약의 포즈 개정은 씬/컨트롤러 재생성 없이 한 번 재가져오기로 교체할 수 있습니다. 텍스처나 재질 규약이 바뀐 개정은 별도로 맵을 갱신해야 합니다.

`Tools/FPKatana/Build Test Scene`은 컨트롤러·프리팹·테스트 씬을 다시 만듭니다. 편집 중인 씬을 보존하는 도구가 아니므로 필요한 경우에만 실행합니다. `Apply Recommended Model Import`는 현재 모델 가져오기 설정만 재적용합니다.
