# 사이버 카타나 v01 — VARCO 생성 원본과 Blender 후처리 기록

**상태:** 1차 제작 → 표면 수정 → 날 끝 수정 → 칼등(mune) 수정 → **최종 품질 승인 후 손잡이 슬림화 완료(2026-11-10)**. VARCO로 생성한 메시를 Blender에서 규격에 맞게 후처리했다. 그립·fuchi·kashira·가드 표면(§3.2), 날 끝·칼끝(§3.3), 칼등 윗면 모서리의 점선 하이라이트(§3.4)를 고쳤고, 승인 후 요청에 따라 손잡이 단면만 감은 끈 32×25 → **29×22.5 mm**로 줄였다(§3.5, 길이·가드·칼날·텍스처 그대로). 재반입 검증(치수·UV 겹침 0·삼각형 수)과 최종 렌더를 마쳤다. 추가 유료 실행은 없고 VARCO 원본 GLB 해시는 그대로다(`12917c8f…`). Unity 임포트와 검-손 접촉 승인은 범위 밖이다.
**폴더:** `ArtSource/Weapons/Katana/`

| 용도 | 파일 | 오브젝트 / 씬 |
|---|---|---|
| VARCO 원본(읽기 전용, 수정 안 함) | `VARCO_raw/Katana_VARCO_raw_A_7b2fb6d7.glb` | `texture_mapping` |
| 생성 입력 이미지 | `VARCO_raw/katana_concept_A_3cfb3e69.png` | – |
| 편집용 blend | `Katana_Cyber_v01.blend` | 씬 `Katana_Cyber_Post`, 오브젝트 `Katana_Cyber_v01`, `Katana_Cyber_v01_LOD0`, `Katana_VARCO_raw_A` |
| 작업 원본 GLB (4K) | `Export/Katana_Cyber_v01_post_4K.glb` | `Katana_Cyber_v01` |
| 게임용 GLB (LOD0, 2K) | `Export/Katana_Cyber_v01_game_LOD0_2K.glb` | `Katana_Cyber_v01_LOD0` |
| 4K 텍스처 | `Textures/Katana_Cyber_v01_{BaseColor,ORM,Normal}_4K.png` | – |
| 2K 텍스처 | `Export/Textures/Katana_Cyber_v01_{BaseColor,ORM,Normal}_2K.png` | – |
| 검수 이미지 | `evidence/` (전후 비교: 표면 `Katana_SurfaceFix_BeforeAfter_*`, 날 끝 `Katana_EdgeFix_BeforeAfter_*`, 칼등 `Katana_SpineFix_BeforeAfter_*`, 손잡이 슬림화 `Katana_SlimHandle_BeforeAfter_*`) | – |
| 수정 전 백업 | `work/before_surfacefix/`, `work/before_edgefix/`, `work/before_spinefix/`, `work/before_slimhandle/` (각 단계 직전 blend, GLB, 4K·2K 텍스처, 검수 이미지) | – |
| 스크립트 | `tools/katana_deform.py`(비율 보정), `tools/katana_surface_fix_{geo,uv,mat,bake,finalize}.py`(표면 수정), `tools/katana_edge_fix_{lib,geo,tex,cams}.py`(날 끝·칼등·칼끝 형상), `tools/katana_spine_fix_{texmap,tex}.py`(칼등 텍스처), `tools/katana_handle_slim.py`(손잡이 단면 29×22.5), `tools/katana_bg_run.py`(백그라운드 실행기), `tools/verify_katana.py`·`verify_katana_uv.py`(재열기·재반입 검증) | – |

## 1. 좌표계와 원점
- Blender 기준으로 칼끝은 +Z, 칼등은 +Y, 날은 −Y를 향한다. 두께 방향은 X다. glTF/Unity에서는 칼끝 +Y, 날이 앞(+Z)을 향한다 **[추정: Unity 미반입]**.
- 원점은 손잡이 축 위의 오른손 쥐는 지점이다. 칼자루 끝에서 186 mm, 가드 뒷면에서 56 mm 떨어져 있다.
- 재질은 BaseColor, ORM(R=AO, G=roughness, B=metallic), Normal(OpenGL, +Y) 3장이다. 발광은 0이고 doubleSided는 false다.

## 2. 생성 (VARCO)
- **플로우:** `사이버펑크` `c5cabbec-d061-4ad0-8a75-8d81024e20c9`.
  - 전용 플로우는 만들지 못했다. MCP에 플로우 생성 도구가 없고, 브라우저 relay는 응답하지 않았으며, 관리형 브라우저는 로그아웃 상태였다.
  - 그래서 캔버스 y ≥ 13300 위치에 새 노드만 추가했다. 기존 48개 노드와 47개 연결은 수정하거나 다시 실행하지 않았다.
- **새로 만든 노드:**
  - Annotation `93257d82-3834-4577-95ce-65968633e040`
  - TextInput `2f1935e0-62c9-45f7-8568-431278b89d41`
  - GenerateImage `30e6aaab-b29e-4ba6-a55f-895d4f743f52`
  - ImageInput `cd316f80-f5fb-4e60-bfa4-6151ae5502ae`
  - Generate3D(quad, 실패) `72cbfdb3-b080-43be-8552-f4e4718df25b`
  - Generate3D(tri, 성공) `cbcd476d-9e3a-4d34-857d-08253794a8ff`
- **포인트:** run_flow가 돌려준 예상 포인트 기준이다. 실제 차감액과 잔액은 조회할 도구가 없어 확인하지 못했다.

| 실행 | executionId | 예상 포인트 | 결과 |
|---|---|---|---|
| 이미지 1장 (nano-banana-2, 16:9) | `ee2bd58e-1aff-4fc5-82ab-c4afe0aa8344` | 50 | 성공 |
| 3D quad 30000 / 4K / PBR | `24a2aa9f-179c-410c-8c05-d747ef25551e` | 200 | **실패** (`Task 9a243d2f… failed`). 차감 여부 **미확인** |
| 3D tri 30000 / 4K / PBR (재시도) | `07063c9b-50b0-4a6d-9a40-97202fb9f5e9` | 200 | 성공. task `7b2fb6d7-4f80-49f3-9980-52895f44830f` |
| **합계** | | **최악 450 / 상한 560** | 실패분이 차감되지 않았다면 250 |

- **견적과 달랐던 점:** 사전 견적은 이미지 1장당 20포인트(가격표의 `GENERATE_IMAGE_V2`)였다. 실제로는 이 계정이 기억한 모델 nano-banana-2가 1장당 50포인트였다. 2026-11-02 기록에서도 같은 값을 확인했다.
  - 그래서 4장(200) 대신 1장만 생성하고 직접 검수했다. 칼끝·자루 잘림 없음, 날은 볼록한 아래쪽, 자루 비율 0.29, 가드/날 폭 2.5배로 R1 기준을 통과했다.
- **라이선스:** 생성 시 `PRIVATE`로 지정했다. VARCO 공지(2026-10-12)에 따르면 Private는 Plus 이상 요금제에서 상업적 이용이 가능하다. 이 계정의 요금제 표기는 `CREATOR`이고 공개 요금표에 없는 이름이라, Plus 이상과 같은 권리인지는 **미확인**이다.

## 3. 후처리 (Blender 5.2, MCP safe mode)
### 3.1 1차 후처리
- **실제 크기 보정:** `tools/katana_deform.py`가 원본 메시의 정점을 다시 배치한다. 생성된 메시와 텍스처를 그대로 쓰며, 이 단계에서 절차적으로 새로 만든 형상은 없다. 정점 15002개, 삼각형 30000개의 토폴로지를 유지했다.
  - 축 방향은 구간별로 보정했다. 자루 ×0.886, 가드 ×0.46, 칼날 ×0.981.
  - 칼날 두께는 원본 약 24 mm였다. 이를 shinogi 1.15·M, 칼등 M = 6→3 mm인 단면 프로필로 바꿨다.
  - 휨은 원본 약 25 mm였다. 반지름 4185 mm 원호로 다시 굽혀 15 mm로 맞췄다.
- **UV:** 새 UV `UV_Post`를 만들었다. 칼날은 175 mm씩 4토막 × 양면으로 나눴고, Minimum Stretch로 펼친 뒤 4K 기준 16 px 여백으로 패킹했다. 원본 UV는 BakeSource 오브젝트에만 남겼다.
- **텍스처:** 원본 4K 텍스처를 새 UV에 다시 구웠다. 칼날은 중성 강철색(원본 변화량 45%), roughness 0.20–0.35, metallic 1, 노멀 강도 0(생성 노이즈 제거)이다. 이 칼날 텍셀은 표면 수정 후에도 그대로 쓴다.
- **셰이딩:** 칼날 sharp edge 40°, Triangulate, WeightedNormal(감은 끈 제외). 1차의 칼날 능선 Bevel 0.25 mm(weight 기준)는 날 끝·칼등 모서리를 띠로 다시 만들면서 대상 엣지가 없어져 `Bevel_EdgeRidges` 모디파이어를 뺐다(§3.4).
- **1차의 손잡이·가드 처리(표면 수정으로 대체됨):** fuchi 타원 투영, 가드 7→8 mm 보정, 끈 무늬 재사용. 1차 문서의 "가드 두께 8.0"은 bbox 값이었다. 실제 판은 약 5.3 mm였고 Y 방향으로 2.2–2.6° 기울어 있었다(§3.2에서 평면 적합으로 확인).

### 3.2 표면 수정 (그립·fuchi·kashira·가드)
1차 그립 근접 렌더(`work/before_surfacefix/Katana_Cyber_v01_GripCloseup.png`)에서 확인한 결함: 감은 끈이 회색으로 녹은 주름처럼 보이고 다이아몬드 끈 형태가 없음, wrap/fuchi·kashira 경계가 VARCO 부위 라벨을 따라 톱니 모양, kashira가 울퉁불퉁함, 가드 앞면에 칼날 뿌리를 타고 오르는 VARCO 가드 면과 구워진 빛줄기. 텍스처만 다시 칠해서는 지오메트리 주름과 톱니 경계가 남으므로, 칼날은 보존하고 장구(fittings)만 깨끗한 형상으로 다시 만들었다.

- **칼날(VARCO 메시 보존):** z = 66 mm 위의 칼날 정점은 수정 전과 동일하다(정점 6858개, 최대 차 0.00006 mm). z = 66에서 bisect 한 번으로 자르고, 그 단면을 가드 앞면 z = 64까지 2 mm 수직 연장했다. 그 아래에 있던 VARCO 손잡이·가드·칼날 뿌리 면 16317개(bisect 후 기준)는 삭제했다.
- **가드(재구성):** z = 56–64의 8 mm 판. 외곽선은 VARCO 가드 외곽을 6차 Fourier로 근사해 정확히 60×70 mm로 맞췄고, 테에 1 mm 필릿을 넣었다(둘레 128 분할). 앞판은 칼날 단면, 뒷판은 fuchi 링과 평면 삼각형으로 연결했다.
- **손잡이 코어(재구성, 동축 타원):** kashira 33×26(끝 4 mm 돔), 감은 끈 외경 32×25, fuchi 33.5×26.5. z = −156.3과 45.3에 0.5 mm 모따기 단차를 두고 sharp 처리했다(둘레 48 분할, 감은 끈 구간 20 분할). 감은 끈의 요철은 노멀 맵에만 있어 외경이 정확히 32×25다. *(표면 수정 당시 값. 현재 단면은 §3.5의 29×22.5 / 30.36×23.85 / 29.91×23.40이다.)*
- **UV:** 새 면은 원통/돔/평면 해석 전개로 펼쳐 기존 아틀라스 빈 곳에 같은 밀도로 넣었다(`katana_surface_fix_uv.py`, 회전 없이 또는 90°만). 결과는 29섬, 점유율 58.5%.
- **텍스처 (Cycles bake 4096², 8 샘플, margin 16 px EXTEND, 탄젠트 OpenGL):** `M_Katana_SurfaceFix_Bake`(blend 보관)를 구워 3장을 덮어썼다. 2K는 4K를 Lanczos로 축소했다.

| 부위 | 표면 | BaseColor (linear) | Roughness | Metallic | 노멀 |
|---|---|---|---|---|---|
| 감은 끈 | 평직 끈 두 가닥이 면마다 9개 다이아몬드로 교차, 교차마다 위·아래 교대, ~0.8 mm 헤링본 결, 칼등·날 쪽은 끈이 겹쳐 접힘 | 0.034 charcoal (결·AO 음영) | 0.80–0.88 | 0 | 높이 −0.35~+1.2 mm 상당 bump |
| 다이아몬드 창 | 어두운 합성 가오리 가죽(면 쪽에만 열림) | 0.011–0.015 | 0.54–0.60 | 0 | 미세 돌기 |
| mekugi 핀 | fuchi에서 두 번째 창(z = 11.7 mm), 양면 | 0.56 강철 | 0.30 | 1 | 돔 |
| fuchi·kashira | 깨끗한 satin 강철, 선반 결, 홈 링 1줄씩(+ kashira 돔 링) | 0.47–0.55 | 0.24–0.34 | 1 | 결·홈 |
| 가드 | 어두운 gunmetal (VARCO 가드 텍셀의 빛줄기 제거) | 0.046–0.060 | 0.35–0.42 | 1 | 미세 노이즈 |
| 칼날 | 1차 4K 텍셀을 `UV_PreFix`로 재샘플. z 64–74 mm는 VARCO 톱니 얼룩 대신 칼날 중앙값(z 78–110) 상수로 페이드 | 1차와 동일 | 1차와 동일 | 1 | 평면 |

- **LOD0:** 수정된 메시 사본에 Decimate(collapse, UV·seam·sharp 유지)를 칼날 정점만 담은 그룹 `VG_LOD_Decimate`로 제한해 걸었다(ratio 0.6741). 손잡이 3120, 가드 2161 삼각형은 post와 같고 칼날만 16823 → 9619로 줄였다.
- **재현 순서:** `katana_surface_fix_geo.py` → `_uv.py` → `_mat.py` → `_bake.py`(PASS = bc/orm/nrm) → 2K 축소 → `_finalize.py`(STEP = materials → lod → export). geo는 항상 `Katana_Cyber_v01_mesh_PreSurfaceFix`(수정 전 메시, fake user)에서 다시 시작한다.

### 3.3 날 끝 수정 (edge fix, 2026-11-10)
- **진단:** 같은 근접 카메라로 단색 금속 재질과 WeightedNormal 끈 상태를 비교했다. 삼각형 단절이 그대로 남았으므로 원인은 텍스처나 노멀 설정이 아니라 지오메트리다.
  - VARCO 날 끝은 정점 한 줄이 지그재그로 이어져 있었다. `katana_deform.py`가 각 정점을 x = ±0.25 mm 중 원래 부호 쪽으로 밀었다.
  - 그래서 0.5 mm 날 평면이 무작위 삼각형으로 이어졌고, 날 끝 1.5 mm 안의 정점에는 생성 오목이 최대 0.33 mm 남아 있었다.
  - 칼끝 마지막 약 6 mm는 2 mm 두께의 뭉툭한 면이었다.
- **수정 (`tools/katana_edge_fix_geo.py`, `PreEdgeFix` 메시에서 다시 시작):**
  - 날 끝 깊이 0.9 mm 안의 VARCO 면 1,798개를 지우고, 3 mm 간격 스테이션으로 다시 채웠다. 날 평면 모서리 2줄(x = ±0.25)과 hold선(0.3 mm)을 넣고, 경계까지는 constrained Delaunay로 이었다. 모서리·hold 띠는 사각형으로 합쳤다.
  - 날면 평면(|x| = 0.25 + k·d)을 맞춰 오목 정점 211개를 되돌렸다(최대 0.53 mm). 루트 링 z 64/66의 날 정점은 쌍으로 맞췄다.
  - 칼끝 16 mm는 절단면을 날 곡선과 VARCO 칼등 외곽을 따라 로프트한 캡으로 바꿨다. 캡은 칼끝 정점 하나(VARCO 칼끝 위치, x = 0)로 모인다.
  - 칼끝 근처 VARCO 접힘 면 2개는 x를 이완하고 sliver 1개를 접었다.
  - 띠와 캡 정점은 VG_HardSurface에서 뺐다. Triangulate 뒤 WeightedNormal(면적 가중)이 스테이션마다 노멀을 다르게 만들기 때문이다.
  - 띠와 캡 정점은 `VG_EdgeBand`에 넣었고, LOD0 decimate는 이 그룹을 건드리지 않는다.
- **UV:**
  - 띠는 각 쪽 칼날 섬의 (t, w) 국소 아핀 맞춤으로 펼쳤다. 섬 이음부(z 238/414/588)에는 가로 seam 체인을 넣었다.
  - 캡은 4K (1840, 24)의 빈 340 px 칸에 펼친 섬 하나로 넣었다.
  - LOD0는 decimate 후 겹침을 정확히 재고, 겹치면 해당 정점을 고정해 다시 줄인다(`katana_surface_fix_finalize.py` lod()). 이번에는 1회차에서 0이었다.
- **텍스처 (`tools/katana_edge_fix_tex.py`, 시스템 Python):**
  - 띠 UV 아래 빈 텍셀 410개를 가까운 칼날 텍셀로 채웠다(bake margin과 같은 방식).
  - 캡 칸은 캡과 칼날이 만나는 곳의 강철 중앙값(BaseColor 170/171/172, ORM 255/62/255)과 평면 노멀로 채웠다.
  - 2K는 4K의 Lanczos 축소다. 수정 전 맵은 `work/before_edgefix/`에 있다.
- **재현 순서:** geo → (Blender에서 띠 UV를 출력해 `work/edgefix/band_uv_tris.txt`, `cap_seam_uv.txt`에 저장) → tex → finalize `materials` → `lod` → `export`. QA 카메라는 `katana_edge_fix_cams.py`로 만든다.
- **검증 (실행한 것):**
  - 재반입: 위 명령에 `--python tools/verify_katana_uv.py`를 더해 실행했다. 로그는 `work/edgefix/verify_log.txt`다.
  - 치수는 두 GLB 모두 전체 950.02, 칼날 700.97, 손잡이 242.00이다. 감은 끈 32.00×25.00, 가드 8.00 / 70×60으로 수정 전과 같다.
  - 삼각형은 post 21,494, LOD0 14,900이다.
  - **GLB UV 정확 겹침(삼각형 쌍 클리핑):** post와 LOD0 모두 0쌍 / 0 px²다. 수정 전 LOD0 메시는 같은 방식으로 21쌍 / 259.8 px²였다.
  - 메시 검사에서 비다양체 0, 경계 0, 와인딩 불일치 0이었다. 이웃과 반대 방향인 칼날 면은 수정 전 63개에서 0개로 줄었다.
  - 띠 텍셀의 BaseColor는 나머지 칼날 범위 안에 있다.
- **검수 이미지 (Cycles 64, 1920×1080):**
  - 수정 후: `Katana_Cyber_v01_{BladeEdge,BladeEdge_LightB,EdgeOtherSide,EdgeJunction239,Kissaki,KissakiTip,3Q,Side,Front,BladeRoot,GuardRim}.png`
  - LOD0 2K: `Katana_Cyber_v01_LOD0_2K_{BladeEdge,KissakiTip,3Q}.png`
  - 전후 비교: `Katana_EdgeFix_BeforeAfter_{BladeEdge,BladeEdge_LightB,EdgeOtherSide,EdgeJunction239,Kissaki,KissakiTip,3Q,Side,BladeRoot,LOD0_2K_BladeEdge,LOD0_2K_KissakiTip}.png`
  - 새 카메라의 수정 전 이미지는 `PreEdgeFix` 메시를 임시로 끼워 렌더했다(`work/before_edgefix/renders/`). LightB는 조명 세트를 Z축으로 +90° 돌린 것이다.
- **형상 변경:**
  - 칼끝 캡의 칼등 외곽은 VARCO 외곽선을 매끄럽게 한 것이다.
  - 칼끝 정점은 x 0.94 mm에서 0으로 옮겼다(blade plane 위치는 같다).
  - 날 끝 0.9 mm 안과 칼끝 16 mm 밖의 VARCO 칼날 정점은 수정 전과 같지 않다.

### 3.4 칼등(mune) 수정 (spine fix, 2026-11-10)
- **증상:** 3Q 렌더 칼끝 쪽 칼등 윗선의 하이라이트가 점선처럼 끊겼다(`evidence/Katana_SpineFix_BeforeAfter_Spine3QTip.png` 왼쪽).
- **원인:** 날 끝과 같은 지오메트리 문제다. `katana_deform.py`는 칼등 윗면(h ≥ 0.92)의 VARCO 정점 두께를 원래 비율대로 남겼다. 그래서 윗면 정점이 두 모서리 사이 아무 x에나 흩어져 있었고, 모서리 엣지 400개는 sharp + bevel weight였다. 그 결과 모서리가 지그재그 삼각형으로 이어져 하이라이트가 끊겼다.
- **형상 (`katana_edge_fix_geo.py` PASS `back`; 이제 PASS `edge` → `back` → `cap` 순서로 `PreEdgeFix`에서 다시 시작):**
  - 칼등 외곽선(VARCO 외곽, sigma 6 mm 평활)에서 깊이 0.6 mm 안의 VARCO 면 1,870개를 지우고, 3 mm 간격 스테이션으로 다시 채웠다.
  - 한 단면은 어깨 hold선(모서리 0.3 mm 아래), 모서리 2줄(x = ±a), 윗면 hold선(모서리 0.3 mm 안쪽), 중앙선으로 이뤄진다. 경계까지 constrained Delaunay로 잇고 띠는 사각형으로 합쳤다.
  - 어깨 평면 |x| = a + k·d는 양쪽을 합쳐 robust 회귀했다. 날의 중앙에서 바깥으로 이웃 해를 초기값 삼아 구했다(뿌리 a 2.66 / k 0.10, t 483에서 1.72 / 0.06, 끝 1.26 / 0.07). 회귀와 오목 복원은 국소 날폭의 8% 깊이까지만 쓴다. kissaki에서 고정 2 mm로 하면 shinogi-ji 정점까지 끌려와 칼등 아래 어두운 홈이 생겼다.
  - 오목 정점 84개를 어깨 평면으로 되돌렸다. 칼끝 캡은 새 칼등 단면에서 로프트한다.
  - 칼날 bevel weight 3개(z 66 뿌리 링의 shinogi)를 지웠다. 이 엣지의 bevel 면이 링 seam에서 UV가 접혀 2쌍이 겹쳤다. 이제 bevel weight가 남은 엣지가 없어서 `Bevel_EdgeRidges`를 post·LOD0에서 뺐다.
  - 칼끝 캡을 만들기 전에 감김을 먼저 맞추도록 바꿨다. 이전 순서에서는 z 745 VARCO 면이 거짓 접힘으로 잡혀 1.3 mm 엣지가 접혔다.
  - 날 끝 띠 정점 1,366개는 수정 전과 같다(최대 차 0, 비교 확인). 날 끝 띠만 다시 돌렸을 때 메시는 기존 산출물과 정점·UV가 같았다. 캡 UV는 좌우가 뒤집히지만 단색 칸이다.
- **UV:**
  - 칼등 띠는 이웃 VARCO 섬을 늘리지 않고 자체 섬을 쓴다. VARCO 섬은 톱니 외곽을 따라 비틀려 있어서, 늘리면 아핀 맞춤은 뿌리·kissaki에서, 고정 LSCM은 z ≈ 604에서 접혔다.
  - 띠를 60 mm씩 11조각으로 나누고 (t, w) 펼침 좌표 11.75 px/mm로 아틀라스 빈 곳에 16 px 여백으로 배치했다. 기존 텍셀과 겹치는 조각 텍셀은 0이다.
  - 정점 그룹 `VG_BackBand`는 LOD0 decimate에서 제외한다.
- **텍스처 (`katana_spine_fix_texmap.py` → `katana_spine_fix_tex.py`):**
  - 띠 텍셀 679,689개마다 3D 위치에서 `PreEdgeFix` 칼날의 가장 가까운 점을 찾았다(최대 0.86 mm). 그 점의 원래 UV에서 `work/before_spinefix` 맵을 bilinear로 가져왔다.
  - 노멀은 평면 (128,128,255)이고 8 px bleed를 넣었다. 2K는 Lanczos 축소다.
- **재현:** `blender -b --factory-startup --disable-autoexec Katana_Cyber_v01.blend --python tools/katana_bg_run.py -- geo:edge geo:back geo:cap texmap save` → `python tools/katana_spine_fix_tex.py` → `... katana_bg_run.py -- finalize:materials finalize:lod finalize:export cams save`.
  - 날 끝 텍스처(`katana_edge_fix_tex.py`)는 다시 돌릴 필요가 없다. 칼등 텍스처 단계가 그 결과(`work/before_spinefix/Textures`)에서 시작한다.
- **검증:** `work/spinefix/verify_log.txt`(§4와 같은 명령 + `verify_katana_uv.py` + 메시 검사).
  - 치수는 950.02 / 700.97 / 242.00, 감은 끈 32.00×25.00, 가드 8.00 / 70×60이다.
  - 삼각형은 post 22,116, LOD0 14,900이다.
  - GLB UV 겹침은 post·LOD0 모두 0쌍 / 0 px²다. LOD0는 1회차에 69쌍이 나와 정점 207개를 고정하고 다시 줄였다.
  - 비다양체·경계·와인딩 불일치·접힌 칼날 면은 모두 0이다.
- **검수 이미지 (Cycles 64, 1920×1080, `evidence/`):**
  - 수정 후: `Katana_Cyber_v01_{3Q,Side,Front,Spine3QTip,Spine3QTip_LightB,SpineTopTip,SpineTopMid,KissakiTip,BladeEdge,GripCloseup,LOD0_2K_3Q,LOD0_2K_Spine3QTip}.png`
  - 전후 비교(왼쪽 수정 전, 오른쪽 수정 후): `Katana_SpineFix_BeforeAfter_*.png`
  - QA 카메라 `QA_Cam_Spine3QTip`(3Q 시점 6배 확대), `QA_Cam_SpineTopTip`, `QA_Cam_SpineTopMid`를 추가했다.

### 3.5 손잡이 슬림화 (slim handle, 2026-11-10, 최종 품질 승인 후 요청)
- **요청:** 최종 품질 승인 후 손잡이 두께만 약 10% 얇게. 감은 끈 외경 32×25 → **29×22.5 mm**(y×x, 칼등-날 방향 × 두께 방향). fuchi·kashira도 같은 축 비율로 줄이고, 길이·가드·칼날·표면 무늬는 유지한다. 유료 생성은 없다.
- **형상 (`tools/katana_handle_slim.py`):** part_id 2·3·4(fuchi·감은 끈·kashira) 면에 속한 정점 1,584개의 x·y만 손잡이 축(x = y = 0)을 중심으로 x ×0.9, y ×0.90625로 줄였다. z는 그대로라 길이 242, 모따기 단차 위치(z −156.8/−156.3, 45.3/45.8), kashira 돔 깊이 4 mm가 그대로다. 오브젝트 scale·원점·변환은 손대지 않았다(scale 1, 원점 그대로).
  - fuchi 33.5×26.5 → 30.36×23.85, kashira 33×26 → 29.91×23.40. 감은 끈과의 반경 단차는 kashira 0.5 → 0.45 mm, fuchi 0.75 → 0.68 mm(같은 비율)다.
  - **가드와의 접합:** fuchi 윗링(z = 56)은 가드 뒷판과 정점을 공유하므로 그 48개 정점만 같이 안쪽으로 들어왔다. 뒷판은 z = 56 평면 그대로 넓어져 틈이 생기지 않는다(비다양체·경계 0). 가드 외곽·테·앞판과 그 밖의 가드 정점, 칼날 정점은 0 mm 이동이다(GLB 재반입 비교).
  - 계수는 측정한 감은 끈 반폭에서 구하므로 다시 실행하면 변화가 없다(확인함).
- **UV·텍스처:** `UV_Post`와 4K·2K 맵은 그대로다(바이트 동일, 해시 불변). 끈 다이아몬드 9개, mekugi 핀, fuchi·kashira 홈 링의 개수와 위치가 그대로이고, 둘레 방향만 약 10% 좁아진다. 감은 끈의 텍셀 밀도는 축 방향 11.75 px/mm 그대로, 둘레 방향 11.76 → 13.01 px/mm다. 가드 뒷판은 UV를 유지해 안쪽 링 근처가 반지름 방향으로 약 8–9% 늘어난다(무늬 없는 gunmetal). UV를 새 위치로 투영하면 bake margin(16 px) 밖의 빈 텍셀을 읽게 되므로 그렇게 하지 않았다. 다시 굽기·리토폴로지는 하지 않았다.
- **동기화:** 같은 스크립트를 `Katana_Cyber_v01_mesh`(post, `QA_KatanaInHand`도 이 메시를 공유), `Katana_Cyber_v01_LOD0_mesh`(decimate 전 사본), `Katana_Cyber_v01_mesh_PreEdgeFix`(날 끝·칼등 수정의 재시작 메시)에 적용했다. LOD0는 decimate가 칼날 정점만 줄이므로 결과 메시의 삼각형·UV·칼날 정점이 슬림화 전과 같다(14,900 삼각형). `Katana_Cyber_v01_LOD0_mesh_PreEdgeFix`와 `PreSurfaceFix`는 과거 기록용이라 그대로 두었다.
- **재현:** `blender -b --factory-startup --disable-autoexec Katana_Cyber_v01.blend --python tools/katana_bg_run.py -- slim finalize:export save`(`ArtSource/Weapons/Katana`에서).
  - §3.4의 재현 경로(`geo:edge` …)는 슬림화된 `PreEdgeFix`에서 다시 시작하므로 손잡이가 되돌아가지 않는다. 안전하게 `geo:cap` 뒤에 `slim`을 넣어도 된다(변화 없음).
  - `katana_surface_fix_geo.py`로 처음부터 다시 만들면 `ELL`(슬림화 전 크기)로 손잡이가 생기므로 그 뒤에 반드시 `slim`을 실행한다.
- **검증 (`work/slimhandle/verify_log.txt`):** §4 재반입 명령 + `verify_katana_uv.py` + 메시 검사(`work/spinefix/chk_post.py`) + 슬림화 전 GLB(`work/before_slimhandle/Export`)와의 정점 비교(`work/slimhandle/glb_compare.py`).
  - 두 GLB 모두 전체 950.02, 칼날 700.97, 손잡이 242.00, bbox 60.00×102.99×947.36으로 슬림화 전과 같다.
  - 감은 끈 21단면 전부 29.000×22.500, fuchi 30.359×23.850, kashira 29.906×23.400(돔 시작 z −182 포함).
  - 가드 8.00 / 70.00×60.00. 칼날 정점(post 9,407 / LOD0 5,698)과 가드 정점 1,435개의 이동은 0, 어느 정점도 z는 바뀌지 않았다.
  - 삼각형·정점 post 22,116 / 12,779, LOD0 14,900 / 9,070(변화 없음). UV 좌표는 슬림화 전 GLB와 완전히 같다. UV 겹침은 post·LOD0 모두 0쌍 / 0 px²다.
  - 비다양체·경계·와인딩 불일치·접힌 칼날 면 0. GLB에 들어간 이미지는 4K·2K PNG와 픽셀 단위로 같다.
- **검수 이미지 (Cycles 64, AgX, 1920×1080, 같은 카메라·조명, `evidence/`):**
  - 전후 비교(왼쪽 슬림화 전, 오른쪽 슬림화 후): `Katana_SlimHandle_BeforeAfter_{GripCloseup,GripOrthoY,GripOrthoX,GripEnd,3Q,Side,Front,GripFaceMacro,FuchiMacro,KashiraMacro,GuardRim,BladeRoot,LOD0_2K_GripCloseup,LOD0_2K_GripOrthoY,LOD0_2K_3Q}.png`
  - 슬림화 후 단독: `Katana_Cyber_v01_{같은 이름}.png`. 슬림화 전 렌더는 `work/before_slimhandle/renders/`, 슬림화 전 단독 이미지 사본은 `work/before_slimhandle/evidence/`.
  - `GripOrthoY`(−x에서 본 직교, 6.4 px/mm, y 폭), `GripOrthoX`(−y 날 쪽에서 본 직교, x 폭), `GripEnd`(kashira 끝에서 축 방향 직교, 13.7 px/mm, 가드 대비 단면)는 렌더 스크립트 `work/slimhandle/render.py`가 그때만 만드는 카메라라 blend에 저장하지 않았다.
  - 렌더 확인: 직교 렌더 실루엣 폭은 y 32.19 → 29.06, x 25.00 → 22.50 mm(±1 px = 0.16 mm). 같은 카메라 전후 차이(채널 차 > 12)는 손잡이·fuchi 영역에만 있고 `BladeRoot`는 0 px, `Side`는 x 87–528 px(손잡이 구간)뿐이다. 근접 렌더에서 접합부 틈, 끈 무늬 깨짐, 텍스처 늘어짐은 보이지 않았다.

## 4. 검증 (실행한 것만)
- **재반입:** `blender -b --factory-startup --disable-autoexec Katana_Cyber_v01.blend --python tools/verify_katana.py`를 `ArtSource/Weapons/Katana`에서 실행했다. 출력은 `work/verify_log.txt`(표면 수정 당시). 최신(손잡이 슬림화 후) 출력은 `work/slimhandle/verify_log.txt`이고 아래 표의 "현재" 열이 그 값이다.
  - blend 재열기: `Katana_Cyber_Post` 씬, 4개 오브젝트, `Katana_Cyber_v01_mesh_PreSurfaceFix`, `M_Katana_SurfaceFix_Bake`를 확인했다.
  - 두 GLB 모두 노드 1개(씬 `Katana_Cyber_Post`만), 메시 1개, UV 1세트, 재질 1개였다. 이미지는 4K 3장 / 2K 3장이고 색 공간은 sRGB, Non-Color, Non-Color였다. BSDF의 Base Color, Metallic, Roughness, Normal 입력이 연결되어 있었고 backface culling은 켜져 있었다.
  - GLB에 들어간 이미지는 `Textures/`·`Export/Textures/` PNG와 픽셀 단위로 같았다(최대 차 0). 2K 3장은 4K의 Lanczos 축소와 같았다(최대 차 0).
- **치수:** 재반입한 GLB 정점으로 측정했다(mm). post와 LOD0의 값이 같다.

| 항목 | 목표 | **현재 (손잡이 슬림화 후)** | 표면 수정 후 | 1차 |
|---|---|---|---|---|
| 전체 (칼자루 끝→칼끝 직선) | 950±2 | 950.02 (축 투영 947.36) | 950.02 | 950.02 |
| 칼날 (가드 앞면 중심 z=64 → 칼끝 직선) | 700±2 | 700.97 | 700.97 | 700.68 |
| 손잡이 (칼자루 끝→가드 뒷면) | 242±2 | 242.00 | 242.00 | 242.26 |
| 유효 그립 (감은 끈 구간) | ≥190 | 201.6 (z −156.3…45.3) | 201.6 | 약 201.6 |
| 감은 끈 외경 (21 단면 전부, y×x) | 29×22.5±0.5 (슬림화 전 32×25) | **29.00×22.50** | 32.00×25.00 | 31.99×25.04 (요철 31.45–33.01 × 23.25–26.76) |
| fuchi / kashira 단면 | 감은 끈과 같은 축 비율 | **30.36×23.85 / 29.91×23.40** | 33.50×26.50 / 33.00×26.00 | – |
| 가드 두께 / 크기 | 8±0.5 / 70×60±1 | 8.00 (z 56.00–64.00) / 70.00×60.00 | 같음 | bbox 8.0, 실제 판 약 5.3 |
| 날폭 근원 (z 64–66) | 32±0.5 | 31.91 (shinogi 두께 6.74) | 31.91 | 31.99 |
| 요코테 날폭, 칼등 두께, 휨 | 24 / 6→3 / 15 | z > 66 칼날 정점 동일 → 1차 값 유지 (24.03 / 6.05→3.09 / 15.06) | 같음 | 같음 |

- **메시 비용 (glTF):** post 22116 삼각형 / 12779 정점(칼등 수정 전 21494, 1차 33162). game LOD0 14900 삼각형 / 9070 정점(목표 15k 이하).
- **LOD0 편차 (평가 메시, BVH 최근접):** LOD0 정점→post 면 최대 0.0005 mm, 평균 0.00001 mm. post 정점→LOD0 면 최대 0.0006 mm, 평균 0.00003 mm.
- **UV (내보낸 GLB, 1024 래스터와 4096 섬별 래스터):**

| 항목 | 원본 | 1차 post | 수정 후 post | 수정 후 LOD0 |
|---|---|---|---|---|
| 점유율 (1024) | 27.7% | 58.6% | 58.5% | 58.4% |
| 섬 수 | – | 101 | 29 | 26 |
| 겹친 픽셀 | – | 29 @1024 (440 @4096) | 0 | 3 @1024 (176 @4096) |
| 텍셀 밀도 (4K, px/mm) | 약 8.0–8.7 | 11.74 | kashira 11.80, 끈 11.76, fuchi 11.77, 가드 11.76, 칼날 11.75 (손잡이 슬림화 후 끈 둘레 방향 13.01, 축 방향 11.75, §3.5) | – |

  - **1차 29 px 겹침의 원인:** 래스터 경계 오차가 아니라 실제 겹침이었다. 같은 섬 안의 자기 겹침 5곳으로, 3곳은 VARCO 부위 경계가 톱니였던 손잡이(z ≈ −156, 46, 56), 2곳은 칼날 4토막 이음부(z ≈ 237–240)였다. 손잡이는 재구성으로 사라졌고, 칼날 쪽은 겹친 면 7개(면 번호 2903, 6356, 6357, 6362, 6365, 9654, 13996)를 각각 작은 섬으로 떼어 빈 곳에 옮긴 뒤 다시 구웠다.
  - **LOD0의 176 px:** decimate가 칼날 날 끝(x ≈ 0–1.7 mm, z 293–618 mm)에 만든 접힘이다. 균일한 강철 영역이라 렌더에서 구분되지 않았다. post 아틀라스를 공유하므로 UV를 따로 옮기지 않았다.
- **검수 이미지:** `evidence/`. Cycles 64 샘플, AgX, 1920×1080, 표면 수정 후 셰이딩 재질(구운 4K 텍스처)로 렌더했다.
  - 전후 비교(왼쪽 1차, 오른쪽 수정 후, 같은 카메라): `Katana_SurfaceFix_BeforeAfter_{GripCloseup,GripFaceMacro,FuchiMacro,KashiraMacro,BladeRoot,3Q,Side,UV}.png`
  - 수정 후 단독: `Katana_Cyber_v01_{Side,Front,3Q,GripCloseup,GripFaceMacro,FuchiMacro,KashiraMacro,BladeRoot,GuardRim,BladeEdge}.png`, LOD0·2K 근접 `Katana_Cyber_v01_LOD0_2K_GripCloseup.png`
  - `Katana_RawVARCO_vs_Post_Side.png`(위 원본 950 mm 균등 확대, 아래 수정 후), `Katana_UV_raw_vs_post.png`, `Katana_Cyber_v01_UV_Post_layout.png`
  - 매크로 카메라 `QA_Cam_{GripFaceMacro,FuchiMacro,KashiraMacro,BladeRoot,GuardRim,BladeEdge}`를 `Katana_QA` 컬렉션에 추가했다. 수정 전 같은 카메라 렌더는 `work/surfacefix/before_*.png`.

## 5. 미충족·한계
- **손과 그립 (범위 밖, 미승인):** 1차의 손 리그 `eval_time` 0.6 배치 검사(손 정점 22개가 최대 4.7 mm 관통)는 그립 지오메트리가 바뀐 뒤(표면 수정, 손잡이 슬림화) 다시 하지 않았다. 손이 들어간 1차 이미지 `GripHand_Fist060`, `FirstPerson_VFOV60`은 수정 전 그립이라 `evidence/pre_surfacefix/`로 옮겼다. 실제 무기 그립 승인으로 쓰면 안 된다. `Katana_Cyber_Post`의 `QA_KatanaInHand`(렌더 숨김)는 post 메시를 공유하므로 이제 29×22.5 그립이고, 손 리그·다른 씬은 수정하지 않았다.
- **칼날 날 끝·칼등 하이라이트:** 해결됨(§3.3, §3.4). 남은 것은 kissaki 근처 칼등 외곽이 6배 확대에서 아주 약하게 굽이치는 정도로, VARCO 외곽선 자체의 형상이다(수정 전과 같거나 더 매끄러움).
- **형상 출처:** 손잡이와 가드는 이제 VARCO 메시가 아니라 깨끗하게 다시 만든 형상이다(가드 외곽선만 VARCO 외곽에서 유도). VARCO 생성 메시로 남은 부분은 z > 66 mm 칼날이다.
- **BakeSource:** `Katana_Cyber_v01_BakeSource`는 1차 bake(원본 UV → 1차 UV_Post)의 출처로 그대로 두었다. 수정 후 메시와 형상이 다르다.
- **미확인:**
  - Unity 임포트 (이번 범위 밖)
  - 실제 포인트 차감액 (표면 수정은 VARCO 호출 0회, 추가 소비 0)
  - CREATOR 요금제의 상업적 이용 조건
- **blend 파일 구성:** MCP safe mode라 열린 세션에서 save copy(압축)로 저장했다. 기존 씬 `RHand_FistRig`, `V3_QA_Grip_200_220`, `VARCO_Compare`가 수정 없이 함께 들어 있다(약 52 MB).
  - 원본 세션 파일 `D_hands_on_keypose_v16.blend`는 덮어쓰지 않았고, Blender 화면 씬은 `RHand_FistRig`로 되돌렸다.
  - `Katana_Cyber_Post` 씬에는 `RHand_Collection`이 링크되어 있지 않다.
- **칼등 수정과 손잡이 슬림화는 Blender 백그라운드에서 `Katana_Cyber_v01.blend`를 직접 열어 실행했다.** 열려 있는 Blender 세션은 건드리지 않았다. 그 세션에 남은 카타나 데이터는 칼등 수정 전·슬림화 전 상태이므로, 그 세션에서 다시 save copy하면 이 파일을 덮어쓴다. 기준 파일은 `Katana_Cyber_v01.blend`다.
