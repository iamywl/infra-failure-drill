#!/usr/bin/env bash
# 페르소나 검토용 자료를 만든다: 발표 자료를 장마다 PNG로 그리고, 장별 화면 글자와 발표자 노트를 한 파일에 모은다.
#
#   scripts/prepare-review.sh <출력 폴더>              상세 발표 자료(gen_slides.js)
#   DECK=early scripts/prepare-review.sh <출력 폴더>   포트폴리오 초기편(gen_portfolio.js), DECK=late는 후기편
#   DECK=report scripts/prepare-review.sh <출력 폴더>  포트폴리오 결과 보고(gen_report.js)
#
# 결과: <출력 폴더>/deck/slide-NN.png, <출력 폴더>/deck-notes.md
# 검토는 .claude/agents/lecture-persona-reviewer.md 에이전트가 이 폴더를 읽어서 한다(docs/review/README.md).
set -euo pipefail

out="${1:?사용법: $0 <출력 폴더>}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS="${HOME}/.cache/ti-doc-tools"
mkdir -p "${out}/deck"

# 이 서버에는 맑은 고딕이 없어 검수 렌더는 Noto Sans CJK KR로 한다.
theme="$(find "${HOME}/.claude/skills/synced" -path "*/pptx/scripts/apply_theme.js" 2>/dev/null | head -1 || true)"
gen="gen_slides.js"
[ -n "${DECK:-}" ] && gen="gen_portfolio.js"
[ "${DECK:-}" = "report" ] && gen="gen_report.js"   # 포트폴리오(결과 보고) 최신 버전
APPLY_THEME="${theme}" TI_FONT="Noto Sans CJK KR" TI_OUT="${out}/deck.pptx" \
  NODE_PATH="${TOOLS}/node_modules" node "${ROOT}/docs/slides/${gen}" >/dev/null
deckcraft-cli render "${out}/deck.pptx" --all "${out}/deck" --scale 1.5 >/dev/null

rm -rf "${out}/x" && mkdir -p "${out}/x"
unzip -o -q "${out}/deck.pptx" -d "${out}/x"
python3 - "${out}" <<'PY'
import glob, re, sys
out = sys.argv[1]
n = len(glob.glob(f"{out}/x/ppt/slides/slide*.xml"))
parts = []
for i in range(1, n + 1):
    s = open(f"{out}/x/ppt/slides/slide{i}.xml", encoding="utf-8").read()
    shown = " ".join(re.findall(r"<a:t>([^<]*)</a:t>", s))[:200]
    rel = open(f"{out}/x/ppt/slides/_rels/slide{i}.xml.rels", encoding="utf-8").read()
    m = re.search(r"notesSlide(\d+)\.xml", rel)
    note = ""
    if m:
        ns = open(f"{out}/x/ppt/notesSlides/notesSlide{m.group(1)}.xml", encoding="utf-8").read()
        note = " ".join(t for t in re.findall(r"<a:t>([^<]*)</a:t>", ns) if not t.strip().isdigit())
    parts.append(f"## 슬라이드 {i}\n이미지: {out}/deck/slide-{i:02d}.png\n화면 글자: {shown}\n발표자 노트: {note}\n")
open(f"{out}/deck-notes.md", "w", encoding="utf-8").write("\n".join(parts))
print(f"{n}장: {out}/deck-notes.md")
PY
rm -rf "${out}/x"
