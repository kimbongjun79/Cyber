# DaggerThrow — 왼팔 단검 투척 (v08b 왼팔 + 단검 A)

3D 부서의 왼손 단검 투척(`ArtSource/Anim/Dagger/unity_export/`, `MANIFEST.md`가 기준, 사용자 컨펌 v02)을 Unity 6000.3 / URP로 반입한 폴더입니다. 투척 중 오른팔을 내리는 테이크 2개(`Katana_ThrowLower`, `Katana_ThrowLower_FromGuard`)는 같은 반출 폴더에서 오른팔(v08b) 쪽으로 반입합니다(아래 4절).

- 사용처: `Factory_Map.unity`, `Tutorial_Blockout.unity`의 `Player/…/ArmAnchor/Arm_Left`.
- 프리팹: `Prefabs/LArm_v08b_Dagger.prefab`(왼팔 + 손에 든 단검), 투사체 `Assets/Tutorial/Prefabs/Projectile_Knife.prefab`(비주얼 = `Dagger_v01`).
- 검사 결과·스크린샷(프로젝트 밖): `C:/dev/Cyber/ArtSource/Anim/Dagger/unity_check/`.

## 1. 폴더

```
Assets/DaggerThrow/
├─ Models/     LArm_v08b.fbx (왼팔 모델, 본 67개, 단검 포함) · LArm_v08b@Dagger_Throw_L.fbx (테이크 0–21 f) · Dagger_v01.fbx (투사체용 단검)
├─ Textures/   T_Dagger_v01_{BaseColor, Normal, MetallicSmoothness, Occlusion, Emission}  (ORM 제외, 최대 2048)
├─ Materials/  M_Dagger_v01 (URP Lit)
├─ Animation/  LArm_v08b_Dagger.controller (상태 1개: Dagger_Throw_L)
├─ Prefabs/    LArm_v08b_Dagger.prefab
├─ Data/       events.json, materials_urp.json (원본 복사)
├─ Scripts/    DaggerThrowArm.cs (namespace CyberArm)
└─ Editor/     DaggerThrowAssetBuilder.cs
```

- 임포트 설정은 CyberArm 테이크와 같습니다(`CyberArmAssetBuilder.ApplyCommon`: Generic, Bake Axis Conversion, Preserve Hierarchy, 압축 Off, 스케일 커브 유지). 아바타는 `LArm_v08b.fbx`에서 만들고 테이크가 복사해 씁니다. 클립 `Dagger_Throw_L` 0.7 s, 30 fps, 커브 666개, 모델에 연결되지 않는 커브 0.
- 왼팔 메시 재질 슬롯은 v08b 오른팔과 이름이 같아(`M_CA8_*`, 대칭 메시라 UV 같음) `Assets/CyberArm_v08b/Materials`로 리맵합니다. 새 재질은 `M_Dagger_v01`뿐입니다: BaseColor·MetallicSmoothness(R 금속, A 매끄러움)·Occlusion·Normal, 발광 = Emission 텍스처(이미 #2F7BFF) × 2.5.
- 왼팔에는 연출 층 표가 없습니다(events.json `overlay`: 카메라·몸 연출 없음). 팔 발광은 재질에 구운 쉬는 값 2.5 그대로입니다.

## 2. 단검 부모 전환과 이탈 (`DaggerThrowArm`, 값은 events.json)

| 테이크 시각 | 단검 |
|---|---|
| 0 s (f0) | `Dagger_SheathSlot` (허리 칼집 자리, 칼집 메시 없음) |
| 0.0548 s (f1.643) | `Dagger_HandSlot` (쥠) |
| **0.230 s (f6.9)** | 손 단검을 숨기고 `Released(손 슬롯 위치, 회전)` → `PlayerWeapons`가 그 자리·그 회전으로 투사체 생성 |
| 0.700 s (f21) | 왼팔 숨김 |

- 시각은 반입 때 events.json에서 프리팹 `DaggerThrowArm`에 기록합니다(`grabSeconds`, `releaseSeconds`, `clipSeconds`). 게임 코드에 하드코딩된 이탈 시각은 없습니다(이전 0.14 s 제거).
- 판정은 Animator가 그 프레임 포즈를 계산한 뒤(`LateUpdate`) Animator 시간으로 합니다. 그래서 손 단검이 사라지는 프레임과 투사체가 나타나는 프레임이 같고, 투사체는 그 프레임의 손 슬롯 위치·회전에서 시작합니다(튐 0, `unity_check` 로그). 이탈 시각은 프레임 단위로 잘립니다(0.230 s 이후 첫 프레임).
- 투사체(`KnifeProjectile`): 루트는 비행 방향을 보고, 비주얼(단검 메시 노드)은 손 회전에서 시작해 축 = 칼끝 × 속도로 2.5 rev/s(900°/s) 돕니다. 칼끝 축은 메시에서 잰 값(로컬 +Y). 속도 35 m/s, 조준점 방향, 낙차 3 m/s². 손이 벽 안이거나 표적이 손보다 가까우면 눈앞 0.2 m에서 출발합니다(이 경우만 위치가 튑니다).
- `Dagger_v01.fbx`는 메시를 루트 노드로 한 번 감싸고(축 변환 90°) 들어옵니다. 손의 단검은 메시 노드가 슬롯에 바로 붙어 있으므로, 투사체 비주얼도 메시 노드를 씁니다.

## 3. 게임 동작 (`docs/Player_Spec.md` §4.4)

- Q는 대기 자세와 가드 중에만 받습니다. 오른팔이 `Attack3`(1·2·3타)·`Recover_After1/2`·`Dash_In/Loop/Out`·`Draw`·`Sheathe`·`GuardSlam`을 재생하는 동안에는 무시합니다(단검 소모·왼팔·예약 모두 없음).
- 투척 중 오른팔은 `Katana_ThrowLower`(대기에서) / `Katana_ThrowLower_FromGuard`(가드에서)를 왼팔과 동시에 0 s부터 재생합니다(둘 다 0.7 s, 끝 포즈 = 대기 자세).
- 가드 중 Q: 가드를 풀고 던집니다(투척 동안 가드 판정 없음). 끝났을 때 우클릭을 계속 누르고 있으면 `GuardEnter`로 다시 가드합니다.
- 투척 중 좌클릭은 무시하고 예약하지 않습니다. 우클릭은 투척이 끝난 뒤 눌려 있으면 가드합니다. 대시·점프 이동은 그대로 되지만 오른팔은 내린 자세를 유지합니다(대시·점프 팔 동작은 재생하지 않음).

## 4. 재반입

1. `Tools/DaggerThrow/Import From Source` 또는 `DaggerThrow.EditorTools.DaggerThrowAssetBuilder.ImportFromSource("<폴더>")` — 모델·텍스처·재질·컨트롤러·왼팔 프리팹·투사체 비주얼을 다시 만듭니다(GUID 유지). 씬의 `Arm_Left`는 프리팹 인스턴스라 바로 반영됩니다.
2. 오른팔 내리기 테이크: `Tools/CyberArm/v08b/Import Extra Takes (knife-throw lowering)` — `CyberArm_v08b@Katana_ThrowLower*.fbx`를 `Assets/CyberArm_v08b/Models`로 복사하고 v08b 컨트롤러에 상태를 추가합니다(`CyberArmProfile.V08b.ExtraTakes`). v08b 전체 재반입(`Import From Source`)도 이 테이크를 함께 가져옵니다.
3. 씬의 왼팔을 새로 붙이려면 `Tools/Tutorial/Replace Player Left Arm Only (active scene)`.

## 5. 미확인

- 엔진 조명 아래 단검·왼팔 재질 눈 맞춤, 대칭 메시 노멀맵 방향.
- 비행 중 회전 방향이 Blender 미리보기와 같은지(축 계산은 같은 식, 화면 비교 안 함).
- 사운드: 투척 효과음 없음. 재생 지점 후보는 이탈(`DaggerThrowArm.Released`)과 명중(`KnifeProjectile`).
