# public_doc — 제출용 문서

바깥에 내는 문서를 여기에 모은다. 원본은 `docs/`에 있고, 이 폴더의 파일은 생성물이다. 직접 고치지 않는다.

| 파일 | 내용 | 만드는 법 |
|---|---|---|
| `toss-infra-report.docx` | 보고서(Word). `docs/paper.md`를 변환한 것 | `python3 public_doc/gen_docx.py` |
| `toss-infra-slides.pptx` | 발표 자료 28장 | `node docs/slides/gen_slides.js` |
| `figures/` | 보고서용 그림. `docs/figures/`의 그림과 내용은 같고 글자만 1.3배 키웠다 | `gen_docx.py`가 함께 만든다 |

- `gen_docx.py`는 python-docx, Pillow, FigCraft CLI(`~/.local/opt/figcraft`)가 필요하다.
- 보고서의 그림은 각 장의 끝에 모아 한 쪽에 하나씩(주로 가로 방향 쪽에) 넣는다. 세로 쪽의 본문 폭(17cm)에 넣으면 그림 안 글자가 4~5pt가 되어 읽기 어렵기 때문이다.
- 두 파일 모두 글꼴을 맑은 고딕으로 지정했다. 맑은 고딕이 없는 환경에서 열면 줄바꿈과 쪽 나눔이 달라질 수 있다.
- 배경 개념 그림(29~35, 본문 1.2절)은 본문 폭에 맞춰 큰 글자로 그린 것이라 본문 사이에 그대로 넣는다.
