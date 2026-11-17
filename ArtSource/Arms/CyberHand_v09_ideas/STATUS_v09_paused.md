# v09 아이디어 3안 — 일시 정지 상태

Main 지시로 모델링·렌더를 멈췄다. 사용자가 GPT 컨셉을 고르면 그 컨셉에 맞춰 다시 시작한다.

## 끝난 것
- **v08b 진단** `sheets/C9_sheet_0_v08b_diagnosis.png`
  - 화면 A(Attack3 f0)·B(GuardHold f0)의 1인칭, 3배 줌, 손목 근접에 문제 지점을 표시했다.
  - 렌더: `render/stills/v08b/`
- **VARCO 컨셉** 3안 × 2화면: `concepts/VC9_I*_*.png`, 300 pt, 기록은 `evidence/varco_ledger_v09.json`
  - 앞으로 컨셉은 GPT로 만든다. 이 VARCO 컨셉은 참고용으로만 둔다.
- **GPT 컨셉** 3안 × 2화면: `concepts_gpt/GPT_I*_*.png`, 프롬프트는 `concepts_gpt/prompts_gpt.json`
  - 입력: v08b 1인칭 렌더, 편집 방식, 모델 gpt-image-2.
  - 안 3 화면 B는 첫 요청이 공급자 안전 필터에 거절되어 문구를 바꿔 다시 생성했다.
- **3안 Blender 모델** (헬퍼 본 연동 포함)
  - 파일: `idea1/CyberArm_v09_i1.blend`, `idea2/...i2.blend`, `idea3/...i3.blend`
  - 3번째 빌드 결과다(15:37–15:41). 각 폴더의 `evidence/build_log_v09.json`, `check_v09_i*.json`
- **간이 검사** (3번째 빌드, 0.25 프레임: Combo3 3동작 + GuardEnter / GuardHold / GuardHitHeavy)
  - 칼 교차: 세 안 모두 0
  - 칼자루 접촉: f0 3,050.8 mm², f15 580.6 mm²
  - 관통 위반 (부품쌍, 표본수):

    | 안 | 위반 |
    |---|---|
    | 안 1 | 손목 피스톤 WP0 ↔ 손목 링 C (Attack3 156/181), 손 힘줄 I ↔ 손목 링 H, 캐리지 C1 ↔ 레일 C, WP1 ↔ 링 C. 가드 유지·강한 피격은 0 |
    | 안 2 | 손 앵커 판(Cap_H) ↔ 손 힘줄 P, 힘줄 3 ↔ 손 힘줄 P: 전 프레임 정적 겹침 |
    | 안 3 | Flange_H ↔ RotModule_C (Attack3 f4.5–5.5, 5표본). 나머지 0 |

## 고쳐 두었지만 빌드는 안 한 것
`tools/c9_i*_parts.py`, `c9_i*_rig.py`에 수정을 넣었다. 4번째 빌드는 실행 중에 정지했다.

| 안 | 수정 |
|---|---|
| 안 1 | 피스톤 채널 ±40°(링은 그 구간을 얇게), 손 쪽 안장 판 제거, 피스톤 손 끝 y262, C 레일 간격 ±6.6, 링 H는 엄지 쪽(az 108–176)을 비움 |
| 안 2 | 힘줄 az 266–302, 손 끝 y280 r26.6, 안장 판 r23.6, 뼈 로드 az 112 / 208 |
| 안 3 | 액추에이터 손 끝 y277(브래킷을 앞으로 옮김) |

## 아직 안 한 것
- 안별 최종 스틸(평가 화면 5칸), 안별·한눈 비교 시트(`tools/c9_sheets.py`는 작성만 함)
- 영상(`tools/c9_video.py`는 작성만 함)
- `IDEAS_REPORT_v09.md`

## 재개 명령
```
B="blender -b --factory-startup --disable-autoexec"
C9_IDEA=<1|2|3> $B ../CyberHand_build/CyberArm_v01.blend --python tools/c9_build.py -- <abs>/idea<N>/CyberArm_v09_i<N>.blend   (약 35분, 3개 병렬 가능)
$B idea<N>/CyberArm_v09_i<N>.blend --python tools/c9_check.py -- <abs>/idea<N>/evidence/check_v09_i<N>.json 0.25 <abs>/evidence/m6_samples_ideas.json
$B <blend> --python tools/c9_look.py -- <abs>/render/stills/i<N> Combo3_Attack3@0@FP,Combo3_Attack3@0@FPFORE3,Katana_GuardHold@0@FP,Katana_GuardHold@0@FPFORE3,Katana_GuardHold@0@FPWRIST200 32 1280x720
```

기존 파일 해시는 4,288개 모두 그대로다(`evidence/hashes_before.txt` / `hashes_after_pause.txt`).
