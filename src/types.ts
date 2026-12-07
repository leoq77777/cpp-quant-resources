export type FirmId =
  | "hrt"
  | "jump"
  | "citadel"
  | "optiver"
  | "imc"
  | "tower"
  | "virtu"
  | "drw"
  | "akuna"
  | "sig"
  | "janestreet";

export type Kind =
  | "talk"
  | "video"
  | "podcast"
  | "blog"
  | "code"
  | "puzzle"
  | "guide"
  | "paper"
  | "book"
  | "tool"
  | "career";

export type TopicId =
  | "low-latency"
  | "fast-systems"
  | "networking"
  | "fpga"
  | "market-making"
  | "trading"
  | "probability"
  | "interviews"
  | "puzzles"
  | "code"
  | "ai-ml"
  | "culture";

export interface Resource {
  id: string;
  title: string;
  url: string;
  firm: FirmId;
  kind: Kind;
  topics: TopicId[];
  year?: number;
  authors?: string[];
  blurb?: string;
  keyLessons?: string[];
  audience?: string;
  views?: number;
  viewsLabel?: string;
  stars?: number;
  duration?: string;
  unit?: string;
  contrast?: boolean;
  startHere?: boolean;
  startHereOrder?: number;
  rank: number;
}

export const FIRMS: { id: FirmId; name: string }[] = [
  { id: "hrt", name: "Hudson River Trading" },
  { id: "jump", name: "Jump Trading" },
  { id: "citadel", name: "Citadel Securities" },
  { id: "optiver", name: "Optiver" },
  { id: "imc", name: "IMC Trading" },
  { id: "tower", name: "Tower Research" },
  { id: "virtu", name: "Virtu" },
  { id: "drw", name: "DRW" },
  { id: "akuna", name: "Akuna Capital" },
  { id: "sig", name: "Susquehanna" },
  { id: "janestreet", name: "Jane Street" },
];

export const KINDS: { id: Kind; name: string }[] = [
  { id: "talk", name: "Talk" },
  { id: "video", name: "Video" },
  { id: "podcast", name: "Podcast" },
  { id: "blog", name: "Blog post" },
  { id: "code", name: "Code" },
  { id: "puzzle", name: "Puzzle" },
  { id: "guide", name: "Guide" },
  { id: "paper", name: "Paper" },
  { id: "book", name: "Book" },
  { id: "tool", name: "Tool" },
  { id: "career", name: "Career" },
];

export const TOPICS: { id: TopicId; name: string }[] = [
  { id: "low-latency", name: "Low-latency C++" },
  { id: "fast-systems", name: "Fast systems" },
  { id: "networking", name: "Networking" },
  { id: "fpga", name: "FPGA / hardware" },
  { id: "market-making", name: "Market making" },
  { id: "trading", name: "Trading" },
  { id: "probability", name: "Probability" },
  { id: "interviews", name: "Interviews" },
  { id: "puzzles", name: "Puzzles" },
  { id: "code", name: "Code" },
  { id: "ai-ml", name: "AI / ML" },
  { id: "culture", name: "Culture & careers" },
];

export const FIRM_NAME = Object.fromEntries(FIRMS.map((f) => [f.id, f.name])) as Record<FirmId, string>;
export const KIND_NAME = Object.fromEntries(KINDS.map((k) => [k.id, k.name])) as Record<Kind, string>;
export const TOPIC_NAME = Object.fromEntries(TOPICS.map((t) => [t.id, t.name])) as Record<TopicId, string>;
