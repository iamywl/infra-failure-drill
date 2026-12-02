# deliverables — 제출용 문서

바깥에 내는 문서를 여기에 모은다. 원본은 `docs/`에 있고, 이 폴더의 파일은 생성물이다. 직접 고치지 않는다.

| 파일 | 내용 | 만드는 법 |
|---|---|---|
| `infra-failure-drill-report.pdf` | 보고서(PDF). 쪽 나눔이 고정된 판 | 아래 "PDF 만들기" |
| `infra-failure-drill-report.docx` | 보고서(Word). `docs/paper.md`를 변환한 것 | `python3 deliverables/gen_docx.py` |
| `infra-failure-drill-slides.pptx` | 발표 자료 28장 | `node docs/slides/gen_slides.js` |

## 보고서의 조판

USENIX의 논문 규격을 A4에 옮겼다: 두 단, 본문 10pt, 글 상자 너비 7인치(17.8cm), 단 사이 0.33인치.

- 제목부는 두 단에 걸치고 초록부터 두 단이다. 줄 간격은 한글이 빽빽해 보여 12pt 대신 13.5pt로 했다.
- 표의 캡션은 표 위, 그림의 캡션은 그림 아래에 둔다. 표는 가로줄만 긋는다. 그림과 표의 번호는 본문에 나오는 순서다.
- 한 단에 들어가지 않는 표와 그림은 두 단에 걸쳐 넣는다.
- 그림은 이 디렉터리의 `figures/`에 있는 공개 문서용 41장을 쓴다(`docs/figures/gen_paper_figures.py`가 만든다). 단계 문서 같은 내부 문서의 그림은 `docs/figures/internal/`에 따로 있다. 지면 폭에 맞춰 그려 본문에서 글자가 8pt 안팎이다.
- 바깥 자료는 번호로 인용하고 끝의 참고 문헌에 모은다.
- Word에는 그림을 쪽 위로 띄우는 기능이 없어, 그림이 남은 자리에 들어가지 않으면 앞 쪽 아래가 빈다. `tune_floats.py`가 그런 그림을 본문 몇 덩이 뒤로 미루는 값을 찾아 `floats.json`에 적고 `gen_docx.py`가 그 값을 쓴다. 본문이나 그림을 고치면 `tune_floats.py`를 다시 돌린다.

## 알아 둘 것

- `gen_docx.py`는 python-docx와 Pillow가, `tune_floats.py`는 wordcraft-cli와 pdftotext가 필요하다.
- Word 파일의 글꼴은 바탕과 Times New Roman이다. 이 글꼴이 없는 환경에서 열면 줄바꿈과 쪽 나눔이 달라진다. 쪽 나눔까지 같은 판이 필요하면 PDF를 쓴다.
- PDF는 이 서버에 있는 명조 글꼴(Noto Serif CJK KR)로 만든다. Word 파일과 글꼴이 달라 쪽 나눔이 조금 다를 수 있다. `floats.json`은 PDF 기준으로 맞춘 값이다.

## PDF 만들기

```
TI_DOC_FONTS="Noto Serif CJK KR,Noto Serif CJK KR" python3 deliverables/gen_docx.py /tmp/report-pdf.docx
wordcraft-cli convert /tmp/report-pdf.docx deliverables/infra-failure-drill-report.pdf
```
