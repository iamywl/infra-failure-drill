export const meta = {
  name: 'persona-review-loop',
  description: '발표 자료·문서를 학부생 페르소나 5명이 검토하고, 공통 지적을 고친 뒤, 낮은 점수 페르소나로 재검토하고 회차 기록을 남긴다',
  whenToUse: '문서나 발표 자료를 크게 고친 뒤 학부생이 이해할 수 있는지 확인하고 고칠 때(docs/review/README.md 절차). args: {round, date, docs, focus, rereview, maxRounds, commit}',
  phases: [
    { title: 'Prepare', detail: '발표 자료 렌더와 노트 모음, 보고서 그림 참조를 자리표시로' },
    { title: 'Review', detail: '페르소나 P1~P5 동시 검토' },
    { title: 'Plan', detail: '공통 지적 모으기와 영역별 반영 계획' },
    { title: 'Fix', detail: '영역별 수정(발표, 보고서 앞, 보고서 뒤, 그 밖 문서)' },
    { title: 'Build', detail: '그림 번호 매기기, 그림·발표 자료 생성, 넘침 확인' },
    { title: 'Re-review', detail: '점수가 낮았던 페르소나로 다시 검토' },
    { title: 'Record', detail: '회차 기록 docs/review/rounds/ 작성(선택: 커밋)' },
  ],
}

// ── 인자 ──────────────────────────────────────────────────────────────
// round: 회차 번호(예: 3), date: 'YYYYMMDD'(스크립트는 시각을 못 읽으므로 넘겨준다)
// docs: 검토할 문서 범위(기본: 보고서 본문), focus: 이번 회차에 특히 볼 것(예: '4.10절 복구 흐름')
// rereview: 재검토 인원(기본 3), maxRounds: 고치고 다시 보는 횟수(기본 1), commit: true면 끝에 커밋·푸시
const A = args || {}
const ROUND = A.round || 0
const DATE = A.date || 'unknown-date'
const DOCS = A.docs || 'docs/paper.md 본문(처음부터 "## 6." 앞까지)'
const FOCUS = A.focus ? `이번 회차에 특히 볼 것: ${A.focus}.` : ''
const REREVIEW = A.rereview || 3
const MAX_ROUNDS = A.maxRounds || 1
const ROOT = '/home/ywlee/infra-failure-drill'
const DIR = `${ROOT}/.review-tmp/round-${ROUND}`   // gitignore. 렌더 이미지와 피드백 원문

const RULES = `이 레포의 문서 규칙: CLAUDE.md(도해 위주, 학부생이 이해할 수 있게), docs/review/README.md(검토 절차), 가장 최근의 docs/review/rounds/*.md(선의 약속·색·알림 단계 번호 등 이미 정한 약속 — 반드시 지킨다).`

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    persona: { type: 'string' },
    resolved_previous: { type: 'string', description: '직전 회차 지적이 해결됐는가(해결/일부/안 됨)와 한 줄 근거' },
    slides: {
      type: 'array',
      items: {
        type: 'object',
        properties: { slide: { type: 'integer' }, screen: { type: 'integer' }, notes: { type: 'integer' }, stuck: { type: 'string' } },
        required: ['slide', 'screen', 'notes', 'stuck'],
      },
    },
    doc_issues: {
      type: 'array',
      items: {
        type: 'object',
        properties: { where: { type: 'string' }, problem: { type: 'string' }, want: { type: 'string' } },
        required: ['where', 'problem', 'want'],
      },
    },
    terms: { type: 'array', items: { type: 'string' } },
    top5: { type: 'array', items: { type: 'string' } },
    can_explain: { type: 'array', items: { type: 'string' } },
    cannot_explain: { type: 'array', items: { type: 'string' } },
  },
  required: ['persona', 'slides', 'doc_issues', 'terms', 'top5', 'can_explain', 'cannot_explain'],
}

const PLAN_SCHEMA = {
  type: 'object',
  properties: {
    summary: { type: 'string', description: '이번 회차 공통 지적과 결정(새 약속이 있으면 그 내용)을 마크다운으로' },
    areas: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          area: { type: 'string', enum: ['slides', 'paper-front', 'paper-back', 'other-docs'] },
          instructions: { type: 'string', description: '그 영역 담당이 그대로 따를 반영 지시(지적 → 고칠 것, 근거 확인 방법)' },
        },
        required: ['area', 'instructions'],
      },
    },
  },
  required: ['summary', 'areas'],
}

const AREA_SCOPE = {
  slides: `docs/slides/gen_slides.js 만 고친다. 도해 전용 덱(화면엔 이름표만, 설명은 발표자 노트). 고친 뒤 \`scripts/prepare-review.sh ${DIR}/deck-check\`로 넘침 검사를 통과시키고 고친 장의 이미지를 연다.`,
  'paper-front': `docs/paper.md의 처음부터 "## 3." 앞까지와 그 범위 그림. 새 그림은 새 part 파일 docs/figures/paper_parts/part_r${ROUND}a.py(접두어 r${ROUND}a-)에만.`,
  'paper-back': `docs/paper.md의 "## 3."부터 부록 끝까지와 그 범위 그림. 새 그림은 새 part 파일 docs/figures/paper_parts/part_r${ROUND}b.py(접두어 r${ROUND}b-)에만.`,
  'other-docs': `docs/stages/*.md, docs/troubleshooting/*.md, README.md 등 보고서·발표 밖의 문서. 새 그림이 필요하면 docs/figures/paper_parts/part_r${ROUND}c.py(접두어 r${ROUND}c-)에만.`,
}
const FIX_RULES = `공통: 기존 part_*.py는 고치지 않는다(바꿀 그림은 새 이름으로 다시 그리거나, 같은 이름으로 뒤 파일에서 덮어 그린다 — gen_paper_figures.py는 뒤 파일이 앞 파일의 같은 이름을 덮는다). docs/paper.md는 Edit만 쓰고(Write 금지, 다른 담당도 동시에 고친다), 그림 참조는 지금 모두 {{fig:이름}} 자리표시이니 새 참조도 그렇게 쓴다. 그림은 scratch(${DIR}/figs)에 직접 그려 PNG를 열어 확인한다. 사실은 코드와 docs/reports/ 결과 파일로 확인하고, 측정값을 새로 만들지 않는다. make figures 전체 실행, 커밋, VM·인프라를 건드리는 명령은 하지 않는다.`

function reviewPrompt(id, tag) {
  return `페르소나 ID: ${id}. 작업 디렉터리 ${ROOT}. 검토 자료 폴더: ${DIR}/${tag} (deck-notes.md와 deck/slide-NN.png). 문서 범위: ${DOCS}. ${ROUND}회차 ${tag.startsWith('r') ? '재' : ''}검토다. ${FOCUS} 직전 회차 기록은 docs/review/rounds/ 의 가장 최근 파일이다. 출력은 지정된 구조(StructuredOutput)로 낸다. slides에는 모든 장을 넣는다.`
}

function lowCount(r) {
  return r ? r.slides.filter((s) => s.screen <= 2).length : -1
}

// ── 1. 준비 ──────────────────────────────────────────────────────────
phase('Prepare')
await agent(
  `${ROOT}에서 다음을 차례로 실행하고 결과 줄만 돌려준다(파일을 고치지 않는다, 명령만):
1) mkdir -p ${DIR} && grep -qx '.review-tmp/' .gitignore || echo '.review-tmp/' >> .gitignore
2) python3 scripts/paper-figrefs.py unresolve
3) scripts/prepare-review.sh ${DIR}/v`,
  { label: 'prepare', phase: 'Prepare', effort: 'low' },
)

// ── 2~5. 검토 → 계획 → 수정 → 빌드 (maxRounds번) ─────────────────────
let reviews = []
let plan = null
let tag = 'v'
for (let k = 0; k < MAX_ROUNDS; k++) {
  phase('Review')
  const ids = k === 0 ? ['P1', 'P2', 'P3', 'P4', 'P5'] : reviews.filter(Boolean).sort((a, b) => lowCount(b) - lowCount(a)).slice(0, REREVIEW).map((r) => r.persona.slice(0, 2))
  reviews = await parallel(ids.map((id) => () =>
    agent(reviewPrompt(id, tag), { label: `review ${id}`, phase: 'Review', agentType: 'lecture-persona-reviewer', schema: REVIEW_SCHEMA })))
  const got = reviews.filter(Boolean)
  log(`검토 ${got.length}명: ` + got.map((r) => `${r.persona} 2점 이하 ${lowCount(r)}장`).join(', '))

  phase('Plan')
  plan = await agent(
    `${RULES}
아래는 학부생 페르소나 ${got.length}명의 ${ROUND}회차 검토 결과(JSON)다. ${FOCUS}
두 명 이상이 짚은 것을 먼저, 한 명만 짚었어도 그 페르소나 배경에서 당연히 막힐 곳이면 반영 대상으로 삼는다. 이미 정한 약속(최근 회차 기록)과 충돌하는 제안은 약속을 지키는 쪽으로 바꾼다. 사실 정정이 필요한 지적은 근거를 코드·결과 파일로 확인하라고 지시에 적는다.
영역(slides, paper-front, paper-back, other-docs)별로 담당이 그대로 따를 지시를 만든다. 고칠 것이 없는 영역은 빼라.
검토 결과: ${JSON.stringify(got)}`,
    { label: 'plan', phase: 'Plan', schema: PLAN_SCHEMA },
  )

  phase('Fix')
  await parallel(plan.areas.map((a) => () =>
    agent(`${RULES}\n맡은 영역: ${a.area}. 범위: ${AREA_SCOPE[a.area]}\n${FIX_RULES}\n이번 회차 결정:\n${plan.summary}\n\n반영 지시:\n${a.instructions}\n\n최종 답변: 지적 → 반영 목록, 반영하지 않은 것과 이유, 새 그림 이름, 남은 걱정. 짧게.`,
      { label: `fix ${a.area}`, phase: 'Fix' })))

  phase('Build')
  tag = `r${k + 1}`
  await agent(
    `${ROOT}에서 차례로 실행한다. 실패하면 원인을 고치고(그림 함수 오류, 풀리지 않은 참조 등 — 원인이 된 그림·문서만 최소로 고친다) 다시 실행한다:
1) python3 scripts/paper-figrefs.py resolve
2) make figures
3) 보고서·README가 가리키지 않는 deliverables/figures/ 의 png·svg·figcraft는 지운다(가리키는 이름은 docs/paper.md와 README.md의 deliverables/figures/<이름>.png 링크). 공개 그림 수를 README.md, deliverables/README.md, docs/figures/README.md의 그림 수 표기에 맞춘다.
4) 발표 자료 생성: APPLY_THEME="$(find ~/.claude/skills/synced -path '*/pptx/scripts/apply_theme.js' | head -1)" NODE_PATH=~/.cache/ti-doc-tools/node_modules node docs/slides/gen_slides.js — 장 수가 바뀌었으면 README.md와 deliverables/README.md의 장 수를 고친다.
5) ${k + 1 < MAX_ROUNDS ? 'python3 scripts/paper-figrefs.py unresolve 후 ' : ''}scripts/prepare-review.sh ${DIR}/${tag}
돌려줄 것: 그림 수, 장 수, 고친 것 한 줄씩.`,
    { label: 'build', phase: 'Build' },
  )
}

// ── 6. 재검토 ─────────────────────────────────────────────────────────
phase('Re-review')
const before = reviews.filter(Boolean)
const reIds = before.sort((a, b) => lowCount(b) - lowCount(a)).slice(0, REREVIEW).map((r) => r.persona.slice(0, 2))
const after = (await parallel(reIds.map((id) => () =>
  agent(reviewPrompt(id, tag), { label: `re-review ${id}`, phase: 'Re-review', agentType: 'lecture-persona-reviewer', schema: REVIEW_SCHEMA })))).filter(Boolean)
log('재검토: ' + after.map((r) => `${r.persona} 2점 이하 ${lowCount(r)}장`).join(', '))

// ── 7. 기록 ──────────────────────────────────────────────────────────
phase('Record')
const record = await agent(
  `${ROOT}/docs/review/rounds/${String(ROUND).padStart(2, '0')}-${DATE}.md 를 쓴다. 형식은 같은 폴더의 기존 회차 파일을 따른다(대상, 점수 요약 표: 페르소나 | 이번 회차 2점 이하 장 → 재검토 뒤, 공통 지적 → 반영 표, 반영하지 않은 것, 결과 장 수·그림 수). 원문 피드백은 넣지 않고 요약한다.
이번 회차 결정과 계획: ${plan ? plan.summary : '(없음)'}
첫 검토: ${JSON.stringify(before.map((r) => ({ persona: r.persona, low: r.slides.filter((s) => s.screen <= 2).map((s) => s.slide), top5: r.top5 })))}
재검토: ${JSON.stringify(after.map((r) => ({ persona: r.persona, resolved: r.resolved_previous, low: r.slides.filter((s) => s.screen <= 2).map((s) => s.slide), top5: r.top5 })))}
${A.commit ? `그다음 이번 회차에 바뀐 문서·그림·발표 자료·기록만 경로를 지정해 커밋하고 푸시한다(.review-tmp/와 다른 작업의 미커밋 파일은 넣지 않는다). 메시지는 한국어 "페르소나 검토 ${ROUND}회차 반영: …", 끝에 빈 줄 뒤 Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>.` : '커밋하지 않는다.'}
돌려줄 것: 기록 파일 경로, 페르소나별 2점 이하 장 수(첫 검토 → 재검토), 남은 큰 문제 3가지${A.commit ? ', 커밋 해시' : ''}.`,
  { label: 'record', phase: 'Record' },
)
return { record, before: before.map((r) => ({ persona: r.persona, low: lowCount(r) })), after: after.map((r) => ({ persona: r.persona, low: lowCount(r) })) }
