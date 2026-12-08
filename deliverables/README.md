# deliverables — 제출용 문서

바깥에 내는 문서를 여기에 모은다. 제출물은 마크다운(.md)과 발표 자료(.pptx)로 만든다. PDF와 Word(docx)는 만들지 않는다(2026-12-03 사용자 결정).

| 파일 | 내용 | 만드는 법 |
|---|---|---|
| [`docs/paper.md`](../docs/paper.md) | 보고서(마크다운). 원본이 곧 제출본이다 | 직접 쓴다 |
| `infra-failure-drill-portfolio-early.pptx` | **포트폴리오 초기편 10장**(1~7단계, 12/1~12/2: 개요, 그때의 구조, 핵심 성과, 깊이 보기 4개, 교차 검토, 한계·원본 링크). 3분 안에 읽는 제출용 | `docs/slides/build_portfolio.sh` |
| `infra-failure-drill-portfolio-late.pptx` | **포트폴리오 후기편 10장**(8·9단계, 12/3~12/4: 복구가 실패하는 경우, 복제·자동 전환, 수치 대조 검토, 한계·원본 링크) | `docs/slides/build_portfolio.sh` |
| [`external/infra-failure-drill-external.pptx`](external/) | **외부 소개용 24장**. 처음 보는 사람용으로 다섯 관점(왜 → 배경 개념 5개 → 왜 이 인프라인가: 고른 기준 · 고른 것과 버린 것 · 고려한 점 → 검증 결과와 사례 3개 → 트레이드오프 · 한계)으로 짰다 | `node docs/slides/gen_external.js` (`build_portfolio.sh`가 함께 만든다) |
| `infra-failure-drill-slides.pptx` | 발표 자료 76장 | `node docs/slides/gen_slides.js` |
| `figures/` | 보고서·README·USAGE가 쓰는 공개 문서용 그림 130장 | `docs/figures/gen_paper_figures.py` |

- 발표 자료와 그림은 생성물이다. 직접 고치지 않고 생성 코드를 고친다.
- 보고서는 그림을 `../deliverables/figures/`로 가리킨다. 그림 파일 이름을 바꾸면 `docs/paper.md`도 함께 고친다.
- 단계 문서 같은 내부 문서의 그림은 `docs/figures/internal/`에 따로 있다.
