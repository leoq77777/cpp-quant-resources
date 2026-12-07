import "./style.css";
import resources from "../data/resources.json";
import {
  FIRMS,
  FIRM_NAME,
  KIND_NAME,
  KINDS,
  TOPIC_NAME,
  TOPICS,
  type FirmId,
  type Kind,
  type Resource,
  type TopicId,
} from "./types";

const all = resources as Resource[];

type SortKey = "best" | "watched" | "alpha";

interface Filters {
  firm: FirmId | "all";
  topic: TopicId | "all";
  kind: Kind | "all";
  q: string;
  sort: SortKey;
}

const selected = new Set<string>();
const byId = new Map(all.map((item) => [item.id, item]));

const lede = document.querySelector<HTMLElement>("#lede")!;
const statRow = document.querySelector<HTMLElement>("#stat-row")!;
const firmRow = document.querySelector<HTMLElement>("#firm-row")!;
const start = document.querySelector<HTMLElement>("#start")!;
const topicChips = document.querySelector<HTMLElement>("#topic-chips")!;
const kindChips = document.querySelector<HTMLElement>("#kind-chips")!;
const list = document.querySelector<HTMLElement>("#list")!;
const showing = document.querySelector<HTMLElement>("#showing")!;
const empty = document.querySelector<HTMLElement>("#empty")!;
const search = document.querySelector<HTMLInputElement>("#search")!;
const sortSelect = document.querySelector<HTMLSelectElement>("#sort")!;
const sortNote = document.querySelector<HTMLElement>("#sort-note")!;
const surprise = document.querySelector<HTMLButtonElement>("#surprise")!;
const selectionBar = document.querySelector<HTMLElement>("#selection")!;
const selectionCount = document.querySelector<HTMLElement>("#selection-count")!;
const copyCombined = document.querySelector<HTMLButtonElement>("#copy-combined")!;
const clearSelection = document.querySelector<HTMLButtonElement>("#clear-selection")!;
const toast = document.querySelector<HTMLElement>("#toast")!;

function readFilters(): Filters {
  const params = new URLSearchParams(location.hash.replace(/^#/, ""));
  const firm = params.get("firm");
  const topic = params.get("topic");
  const kind = params.get("kind");
  const sort = params.get("sort");
  return {
    firm: FIRMS.some((f) => f.id === firm) ? (firm as FirmId) : "all",
    topic: TOPICS.some((t) => t.id === topic) ? (topic as TopicId) : "all",
    kind: KINDS.some((k) => k.id === kind) ? (kind as Kind) : "all",
    q: params.get("q") ?? "",
    sort: sort === "watched" || sort === "alpha" ? sort : "best",
  };
}

function writeFilters(filters: Filters) {
  const params = new URLSearchParams();
  if (filters.firm !== "all") params.set("firm", filters.firm);
  if (filters.topic !== "all") params.set("topic", filters.topic);
  if (filters.kind !== "all") params.set("kind", filters.kind);
  if (filters.q) params.set("q", filters.q);
  if (filters.sort !== "best") params.set("sort", filters.sort);
  const next = params.toString();
  history.replaceState(null, "", next ? `#${next}` : location.pathname);
}

function matches(item: Resource, filters: Filters, ignore?: "firm" | "topic" | "kind"): boolean {
  if (ignore !== "firm" && filters.firm !== "all" && item.firm !== filters.firm) return false;
  if (ignore !== "topic" && filters.topic !== "all" && !item.topics.includes(filters.topic)) return false;
  if (ignore !== "kind" && filters.kind !== "all" && item.kind !== filters.kind) return false;
  if (filters.q) {
    const hay = [
      item.title,
      item.blurb ?? "",
      item.authors?.join(" ") ?? "",
      item.unit ?? "",
      FIRM_NAME[item.firm],
      item.topics.map((t) => TOPIC_NAME[t]).join(" "),
    ]
      .join(" ")
      .toLowerCase();
    if (!hay.includes(filters.q.trim().toLowerCase())) return false;
  }
  return true;
}

function sortItems(items: Resource[], sort: SortKey): Resource[] {
  const copy = [...items];
  if (sort === "alpha") {
    copy.sort((a, b) => a.title.localeCompare(b.title));
  } else if (sort === "watched") {
    copy.sort((a, b) => {
      const av = a.views ?? -1;
      const bv = b.views ?? -1;
      if (av !== bv) return bv - av;
      return a.rank - b.rank || a.title.localeCompare(b.title);
    });
  } else {
    copy.sort((a, b) => a.rank - b.rank || a.title.localeCompare(b.title));
  }
  return copy;
}

function firmColor(id: FirmId): string {
  return `var(--${id})`;
}

function singlePrompt(item: Resource): string {
  const lines = [
    "Study this public resource and teach it to me.",
    "",
    `Title: ${item.title}`,
    `Firm: ${FIRM_NAME[item.firm]}${item.unit ? ` (${item.unit})` : ""}`,
    `Kind: ${KIND_NAME[item.kind]}`,
    `URL: ${item.url}`,
  ];
  if (item.blurb) lines.push(`Note: ${item.blurb}`);
  if (item.keyLessons?.length) {
    lines.push("", "Lessons already pulled from the source. Check them against the page, then go deeper:");
    for (const lesson of item.keyLessons) lines.push(`- ${lesson}`);
  }
  lines.push(
    "",
    "Explain the ideas in order, with the C++ or systems detail a trading-firm engineer would care about. Then ask me five questions, one at a time, and wait for my answer. Use only what is public at this URL. Do not invent titles, numbers, or lessons that the source does not support.",
  );
  return lines.join("\n");
}

function combinedPrompt(items: Resource[]): string {
  const lines = [
    "Build me one study plan from these public resources. Order them so a strong C++ engineer can learn how these trading firms actually build systems.",
    "",
    "Resources:",
  ];
  items.forEach((item, i) => {
    lines.push(`${i + 1}. ${item.title} — ${FIRM_NAME[item.firm]} — ${KIND_NAME[item.kind]} — ${item.url}`);
  });
  lines.push(
    "",
    "For each one: a short summary, the technical points worth keeping, and three quiz questions. Then show how the pieces connect across latency, markets, hardware, and interviews. Use only the public pages at these URLs. Do not invent titles, numbers, or lessons that the sources do not support.",
  );
  return lines.join("\n");
}

async function copyText(text: string, ok: string) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.left = "-9999px";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
  toast.textContent = ok;
  toast.classList.add("show");
  window.setTimeout(() => toast.classList.remove("show"), 1600);
}

function lessonsList(lessons: string[]): HTMLElement {
  const ul = document.createElement("ul");
  ul.className = "lessons";
  for (const lesson of lessons) {
    const li = document.createElement("li");
    li.textContent = lesson;
    ul.appendChild(li);
  }
  return ul;
}

function renderCard(item: Resource, mode: "start" | "list"): HTMLElement {
  const card = document.createElement("article");
  card.className = "card";
  card.id = `${mode}-${item.id}`;
  card.dataset.id = item.id;

  const top = document.createElement("div");
  top.className = "card-top";
  const meta = document.createElement("div");
  meta.className = "meta";
  const kind = document.createElement("span");
  kind.className = "pill";
  kind.textContent = KIND_NAME[item.kind];
  meta.append(kind);
  if (item.duration && /^\d/.test(item.duration)) {
    const d = document.createElement("span");
    d.textContent = item.duration;
    meta.append(d);
  }
  if (item.contrast) {
    const badge = document.createElement("span");
    badge.className = "pill contrast";
    badge.textContent = "OCaml contrast";
    meta.append(badge);
  }
  top.append(meta);

  const h = document.createElement("h3");
  const link = document.createElement("a");
  link.href = item.url;
  link.target = "_blank";
  link.rel = "noreferrer";
  link.textContent = item.title;
  h.append(link);

  const who = document.createElement("p");
  who.className = "metrics";
  const bits = [FIRM_NAME[item.firm]];
  if (item.unit) bits.push(item.unit);
  if (item.authors?.length) bits.push(item.authors.join(", "));
  if (item.year) bits.push(String(item.year));
  if (item.viewsLabel) bits.push(`${item.viewsLabel} views`);
  else if (item.views) bits.push(`${item.views.toLocaleString("en-US")} views`);
  if (item.stars) bits.push(`${item.stars.toLocaleString("en-US")} stars`);
  who.textContent = bits.join(" · ");

  card.append(top, h, who);
  if (item.blurb) {
    const p = document.createElement("p");
    p.className = "blurb";
    p.textContent = item.blurb;
    card.append(p);
  }
  if (item.keyLessons?.length) {
    if (mode === "start") {
      const label = document.createElement("p");
      label.className = "metrics";
      label.textContent = `${item.keyLessons.length} key lessons`;
      card.append(label, lessonsList(item.keyLessons));
    } else {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = `${item.keyLessons.length} key lessons`;
      details.append(summary, lessonsList(item.keyLessons));
      card.append(details);
    }
  }
  if (mode === "start" && item.audience) {
    const aud = document.createElement("p");
    aud.className = "audience";
    aud.textContent = item.audience;
    card.append(aud);
  }

  const actions = document.createElement("div");
  actions.className = "card-actions";
  const label = document.createElement("label");
  label.className = "check";
  const box = document.createElement("input");
  box.type = "checkbox";
  box.checked = selected.has(item.id);
  box.addEventListener("change", () => {
    if (box.checked) selected.add(item.id);
    else selected.delete(item.id);
    syncSelection();
    for (const other of document.querySelectorAll<HTMLInputElement>("article input[type=checkbox]")) {
      if (other.closest("article")?.dataset.id === item.id) other.checked = box.checked;
    }
  });
  const span = document.createElement("span");
  span.textContent = "Add to prompt";
  label.append(box, span);

  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "btn";
  copy.textContent = "Copy prompt";
  copy.addEventListener("click", () => {
    void copyText(singlePrompt(item), "Prompt copied");
  });
  const open = document.createElement("a");
  open.className = "btn";
  open.href = item.url;
  open.target = "_blank";
  open.rel = "noreferrer";
  open.textContent = item.kind === "talk" || item.kind === "video" ? "Watch" : "Open";
  actions.append(label, copy, open);
  card.append(actions);
  return card;
}

function syncSelection() {
  const count = selected.size;
  selectionBar.hidden = count === 0;
  selectionCount.textContent = count === 1 ? "1 item selected" : `${count} items selected`;
  document.body.style.paddingBottom = count ? "96px" : "";
}

function render(filters: Filters) {
  const visible = sortItems(all.filter((item) => matches(item, filters)), filters.sort);
  lede.textContent = `${all.length} public talks, posts, repos, puzzles, and guides from the firms that hire for low-latency C++. Jane Street is here only as an OCaml contrast. Pick a few, copy one prompt, and study them with an AI.`;

  statRow.replaceChildren();
  const stats: [string, string][] = [
    [String(all.length), "resources"],
    [String(all.filter((i) => i.keyLessons?.length).length), "with lessons"],
    [String(FIRMS.length), "firms"],
  ];
  for (const [n, label] of stats) {
    const s = document.createElement("span");
    s.className = "stat";
    const strong = document.createElement("strong");
    strong.textContent = n;
    s.append(strong, ` ${label}`);
    statRow.append(s);
  }

  firmRow.replaceChildren();
  const allFirm = document.createElement("button");
  allFirm.type = "button";
  allFirm.className = "firm-btn";
  allFirm.setAttribute("aria-pressed", String(filters.firm === "all"));
  allFirm.append(document.createTextNode("All firms "));
  const allCount = document.createElement("small");
  allCount.textContent = String(all.filter((item) => matches(item, { ...filters, firm: "all" }, "firm")).length);
  allFirm.append(allCount);
  allFirm.addEventListener("click", () => apply({ ...filters, firm: "all" }));
  firmRow.append(allFirm);
  for (const firm of FIRMS) {
    const count = all.filter((item) => item.firm === firm.id && matches(item, filters, "firm")).length;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "firm-btn";
    btn.style.setProperty("--firm", firmColor(firm.id));
    btn.setAttribute("aria-pressed", String(filters.firm === firm.id));
    const dot = document.createElement("span");
    dot.className = "dot";
    const name = document.createElement("span");
    name.textContent = firm.name;
    const small = document.createElement("small");
    small.textContent = String(count);
    btn.append(dot, name, small);
    btn.addEventListener("click", () => apply({ ...filters, firm: filters.firm === firm.id ? "all" : firm.id }));
    firmRow.append(btn);
  }

  const filtering = filters.firm !== "all" || filters.topic !== "all" || filters.kind !== "all" || filters.q.trim() !== "";
  start.hidden = filtering;
  const starters = all.filter((item) => item.startHere).sort((a, b) => (a.startHereOrder ?? 99) - (b.startHereOrder ?? 99));
  start.replaceChildren();
  const sh = document.createElement("h2");
  sh.id = "start-heading";
  sh.textContent = "Start here";
  const sp = document.createElement("p");
  sp.textContent = "Six public pieces that teach the most in the least time. Tick them and copy one combined prompt.";
  const grid = document.createElement("div");
  grid.className = "start-grid";
  for (const item of starters) grid.append(renderCard(item, "start"));
  start.append(sh, sp, grid);

  function chip(label: string, pressed: boolean, count: number, onClick: () => void) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.setAttribute("aria-pressed", String(pressed));
    btn.append(document.createTextNode(`${label} `));
    const small = document.createElement("small");
    small.textContent = String(count);
    btn.append(small);
    btn.addEventListener("click", onClick);
    return btn;
  }

  topicChips.replaceChildren();
  topicChips.append(
    chip("Any topic", filters.topic === "all", all.filter((item) => matches(item, { ...filters, topic: "all" }, "topic")).length, () =>
      apply({ ...filters, topic: "all" }),
    ),
  );
  for (const topic of TOPICS) {
    const count = all.filter((item) => item.topics.includes(topic.id) && matches(item, filters, "topic")).length;
    if (!count && filters.topic !== topic.id) continue;
    topicChips.append(
      chip(topic.name, filters.topic === topic.id, count, () =>
        apply({ ...filters, topic: filters.topic === topic.id ? "all" : topic.id }),
      ),
    );
  }

  kindChips.replaceChildren();
  kindChips.append(
    chip("Any kind", filters.kind === "all", all.filter((item) => matches(item, { ...filters, kind: "all" }, "kind")).length, () =>
      apply({ ...filters, kind: "all" }),
    ),
  );
  for (const kind of KINDS) {
    const count = all.filter((item) => item.kind === kind.id && matches(item, filters, "kind")).length;
    if (!count && filters.kind !== kind.id) continue;
    kindChips.append(
      chip(kind.name, filters.kind === kind.id, count, () =>
        apply({ ...filters, kind: filters.kind === kind.id ? "all" : kind.id }),
      ),
    );
  }

  showing.textContent = `Showing ${visible.length} of ${all.length}`;
  sortNote.hidden = filters.sort !== "watched";
  list.replaceChildren(...visible.map((item) => renderCard(item, "list")));
  empty.hidden = visible.length !== 0;
  if (search.value !== filters.q) search.value = filters.q;
  sortSelect.value = filters.sort;
  syncSelection();
}

function apply(filters: Filters) {
  writeFilters(filters);
  render(filters);
}

search.addEventListener("input", () => {
  const filters = readFilters();
  apply({ ...filters, q: search.value });
});
sortSelect.addEventListener("change", () => {
  const filters = readFilters();
  apply({ ...filters, sort: sortSelect.value as SortKey });
});
surprise.addEventListener("click", () => {
  const filters = readFilters();
  const visible = all.filter((item) => matches(item, filters));
  if (!visible.length) return;
  const item = visible[Math.floor(Math.random() * visible.length)]!;
  selected.add(item.id);
  render(filters);
  const card = document.getElementById(`list-${item.id}`);
  card?.scrollIntoView({ behavior: "smooth", block: "center" });
  card?.classList.add("flash");
  window.setTimeout(() => card?.classList.remove("flash"), 1600);
});
copyCombined.addEventListener("click", () => {
  const items = [...selected].map((id) => byId.get(id)).filter((item): item is Resource => Boolean(item));
  if (!items.length) return;
  void copyText(combinedPrompt(items), "Combined prompt copied");
});
clearSelection.addEventListener("click", () => {
  selected.clear();
  render(readFilters());
});
window.addEventListener("hashchange", () => render(readFilters()));

render(readFilters());
