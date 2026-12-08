#!/usr/bin/env bash
# 포트폴리오 발표 자료 두 편(초기편 1~7단계, 후기편 8·9단계)과 외부 소개용 한 편(deliverables/external/)을 만든다. 상세 발표 자료(76장 등)를 먼저 만들어 두면 장 수를 파일에서 센다.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
theme="$(find "${HOME}/.claude/skills/synced" -path "*/pptx/scripts/apply_theme.js" 2>/dev/null | head -1 || true)"
for d in early late; do
  DECK="$d" APPLY_THEME="${theme}" NODE_PATH="${HOME}/.cache/ti-doc-tools/node_modules" node "${ROOT}/docs/slides/gen_portfolio.js"
done
APPLY_THEME="${theme}" NODE_PATH="${HOME}/.cache/ti-doc-tools/node_modules" node "${ROOT}/docs/slides/gen_external.js"
