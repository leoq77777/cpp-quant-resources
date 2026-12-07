#!/usr/bin/env python3
"""Build data/resources.json from public pages. Drops anything that 404s.

Titles, blurbs, star counts, and the one YouTube view label come from the
pages or APIs this script (or a prior fetch of the same page) actually read.
Key lessons are attached only for URLs whose text was read while building
this catalog. They live in OVERLAYS below.
"""

from __future__ import annotations

import html
import json
import re
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request

socket.setdefaulttimeout(18)
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "resources.json"
REPORT = ROOT / "scripts" / "build_report.txt"

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
CTX = ssl.create_default_context()

FIRMS = {
    "hrt", "jump", "citadel", "optiver", "imc", "tower",
    "virtu", "drw", "akuna", "sig", "janestreet",
}
KINDS = {
    "talk", "video", "podcast", "blog", "code", "puzzle",
    "guide", "paper", "book", "tool", "career",
}
TOPICS = {
    "low-latency", "fast-systems", "networking", "fpga", "market-making",
    "trading", "probability", "interviews", "puzzles", "code", "ai-ml", "culture",
}

# Stars observed from api.github.com on this build machine. Used only if the
# live API call is rate-limited. Refreshed numbers win when the call succeeds.
STAR_FALLBACK = {
    "optiver/timestamp9": 129,
    "optiver/vulcan-py": 16,
    "optiver/courier": 9,
    "optiver/advent-of-code-2022": 1,
    "imc-trading/svlangserver": 138,
    "imc-trading/dock2box": 80,
    "imc-trading/devschool-precourse-work": 29,
    "imc-trading/telerista": 19,
    "imc-trading/peekaboo": 14,
    "imc-trading/ifwatch": 10,
    "imc-trading/django-gss-spnego": 5,
    "imc-trading/devschool-googletest-exercise": 0,
    "imc-trading/devschool-maven-exercise": 0,
    "imc-trading/devschool-junit-exercise": 0,
    "JumpCrypto/crypto-reading-list": 1415,
    "JumpCrypto/plonky2-crypto": 77,
    "JumpCrypto/cyclone": 29,
    "JumpCrypto/Safu": 29,
    "JumpCrypto/crosschain": 27,
    "JumpCrypto/podite": 12,
    "JumpCrypto/zprize-fpga-msm": 6,
    "jumptrading/influx-spout": 81,
    "jumptrading/luddite": 28,
    "firedancer-io/firedancer": 1565,
    "firedancer-io/radiance": 118,
    "firedancer-io/solana_dissector": 30,
    "firedancer-io/fd-yellowstone": 20,
    "firedancer-io/solana-conformance": 14,
    "firedancer-io/token.sbpf": 19,
}

JUMP_SKIP = {
    "introducing-jump-crypto",
    "re-introducing-jump-crypto",
    "injective-raises-40m-from-jump-crypto-and-bh-digital-to-accelerate-growth",
    "meet-us-at-breakpoint-in-abu-dhabi",
    "recap-high-altitude-innovation-at-the-pit-ethdenver",
    "scaling-smart-contract-security-why-we-invested-in-certora",
    "pushing-the-boundaries-of-web3-gaming-together-with-the-pit-supported-by-google-cloud",
    "where-the-multi-billion-dollar-crypto-derivatives-market-is-headed-next",
    "jump-crypto-sets-out-to-build-new-validator-client-for-the-solana-blockchain-to-increase-the-throughput-and-reliability-of-the-network",
    "blockworks-state-of-firedancer",
    "hot-topics-with-jump-crypto-aptos-labs",
    "building-the-foundation-for-creator-economy",
    "extend---creating-the-most-customizable-nft",
    "insights",
    "insights-copy",
}

IMC_SLUGS = [
    "how-are-fpgas-used-in-trading",
    "how-to-prepare-for-an-interview-at-imc",
    "smart-minds-engineering-for-a-market-that-never-stands-still",
    "combining-both-hardware-and-software-at-imc",
    "site-reliability-engineering-at-imc-build-for-our-future",
    "maximising-our-edge-inside-quant-research-at-imc",
    "quant-research-vs-quant-trading-what-s-the-difference-at-imc",
    "what-is-a-market-maker",
    "coding-the-path-forward",
    "were-using-technology-thats-at-the-cutting-edge-of-whats-currently-possible",
    "imc-engineers-explore-the-projects-they-re-most-excited-for-in-2025",
    "smart-minds-how-imc-graduates-think-about-hard-problems",
    "how-imc-is-adopting-ai-at-scale",
    "technology-collaboration-ownership-a-trader-perspective",
    "a-day-in-the-life-of-a-graduate-site-reliability-engineer",
    "imc-interns-tackle-real-world-projects",
    "imc-interns-tackle-real-world-projects-part-2",
    "from-wite-to-an-icml-poster",
    "reflections-on-icml-2026-in-seoul",
    "reflections-on-iclr-2026",
    "chip-off-the-old-block",
    "navigating-markets-and-code-himanshus-journey-from-intern-to-graduate-software-engineer",
    "java-user-group-meetup",
    "prosperity-4-imc-global-trading-challenge",
    "imc-in-sydney-built-for-speed-designed-for-traders",
]

DRW_URLS = [
    "https://drw.com/updates/insights/acing-your-phone-interview",
    "https://drw.com/updates/insights/an-inside-look-at-the-drw-linux-services-team",
    "https://drw.com/updates/insights/a-software-engineers-path-from-big-tech-to-drw",
    "https://drw.com/updates/insights/applying-computer-science-to-a-career-in-trading",
    "https://drw.com/updates/insights/building-fast-thinking-deep-from-intern-to-full-time-software-developer-at-drw",
    "https://drw.com/updates/insights/can-you-solve-this",
    "https://drw.com/updates/insights/code-markets-and-strategy",
    "https://drw.com/updates/insights/coding-for-speed-and-scale-a-software-developers-first-year-at-drw",
    "https://drw.com/updates/insights/combining-research-code-and-trading",
    "https://drw.com/updates/insights/crafting-a-set-of-utilities-for-traders",
    "https://drw.com/updates/insights/a-creative-journey-into-software-engineering",
    "https://drw.com/updates/news/drw-nx-pioneers-latency-solutions-for-market-participants",
    "https://drw.com/updates/news/what-its-like-to-be-a-quant-trading-analyst",
    "https://drw.com/updates/news/cryptoasset-pioneers-how-drws-engineers-are-building-tech-for-the-future-of-trading",
    "https://drw.com/updates/news/how-8-software-engineers-solved-their-biggest-technical-challenges",
    "https://drw.com/vc/updates/trading-tech-accelerates-toward-speed-of-light",
    "https://drw.com/careers",
    "https://drw.com/tags/software-engineering",
]

SIG_URLS = [
    "https://sig.com/educationqtguide/",
    "https://sig.com/qtguide/",
    "https://sig.com/sydneyqtguide/",
    "https://sig.com/sydneyresearchguide/",
    "https://sig.com/sydneytradingguide/",
    "https://sig.com/officepuzzles/",
    "https://sig.com/sigenigmas/",
    "https://sig.com/chess/",
    "https://sig.com/waves/posts/risk-management-quant-trading/",
    "https://sig.com/waves/posts/microsecond-mandate/",
    "https://sig.com/waves/posts/true-size-financial-data/",
    "https://sig.com/waves/posts/early-quant-education/",
    "https://sig.com/waves/posts/cppconrecap/",
    "https://sig.com/cppcon/",
    "https://sig.com/who-we-are/game-theory-decision-science/",
    "https://sig.com/what-we-do/quantitative-trading/",
    "https://sig.com/careers/technology/",
    "https://sig.com/careers/quant/",
    "https://sig.com/careers/trading/",
    "https://sig.com/neurips/",
    "https://sig.com/icml/",
    "https://sig.com/iclr/",
    "https://predictionscup.com/",
]

TOWER_URLS = [
    "https://tower-research.com/engineering/",
    "https://tower-research.com/quantitative-trading/",
    "https://tower-research.com/liquidity-provision/",
    "https://tower-research.com/careers/",
    "https://tower-research.com/ask-tower-anything-questions-and-answers-for-quants-engineers-and-other-prospective-employees/",
    "https://tower-research.com/preparing-for-a-quant-internship-interview-how-to-stand-out-in-the-age-of-ai/",
    "https://tower-research.com/culture/",
    "https://tower-research.com/internships/",
]

AKUNA_URLS = [
    "https://akunacapital.com/options-market-making/",
    "https://akunacapital.com/what-we-do/technology/",
    "https://akunacapital.com/what-we-do/quant/",
    "https://akunacapital.com/what-we-do/trading/",
    "https://akunacapital.com/work-with-us/options-101/",
    "https://akunacapital.com/work-with-us/early-careers/",
    "https://akunacapital.com/what-we-do/",
]

VIRTU_URLS = [
    "https://www.virtu.com/market-making/",
    "https://www.virtu.com/thinking/thought-leadership/",
    "https://www.virtu.com/careers/",
    "https://www.virtu.com/about/transparency/",
    "https://www.virtu.com/solutions/analytics/",
]

CITADEL_URLS = [
    "https://www.citadelsecurities.com/",
    "https://www.citadelsecurities.com/careers/",
    "https://www.citadelsecurities.com/who-we-are/",
    "https://www.citadelsecurities.com/what-we-do/",
    "https://cppcon.org/2026-keynote-timur-doumler/",
    "https://cppcon.org/2026-keynote-herb-sutter/",
    "https://cppcon2026.sched.com/event/2RT5b/if-you-cant-measure-it-you-cant-improve-it-from-profiling-to-automatic-benchmarking",
    "https://cppcon2026.sched.com/event/2RT7S/how-c++26-changes-the-way-we-write-code",
]

OPTIVER_EXTRA = [
    "https://www.optiver.com/join-us/careers-in-focus/getting-hired/optiver-interview-tips-for-software-engineers/",
    "https://www.optiver.com/join-us/careers-in-focus/teams-and-roles/tech-career-paths/",
    "https://www.optiver.com/what-we-do/technology/",
    "https://www.optiver.com/what-we-do/research/",
    "https://www.optiver.com/join-us/students/internships/technology/",
]


def _fetch(url: str, timeout: int, data: bytes | None, headers: dict | None):
    h = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as resp:
            body = resp.read(750_000)
            ctype = resp.headers.get("Content-Type", "")
            return resp.status, resp.geturl(), body, ctype, None
    except urllib.error.HTTPError as e:
        body = e.read() if e.fp else b""
        return e.code, url, body, "", str(e)
    except Exception as e:  # noqa: BLE001
        return 0, url, b"", "", f"{type(e).__name__}: {e}"


def fetch(url: str, timeout: int = 12, data: bytes | None = None, headers: dict | None = None):
    """urlopen's timeout does not fire when a server trickles bytes. Join a daemon thread instead."""
    box: dict = {}

    def run() -> None:
        box["r"] = _fetch(url, timeout, data, headers)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(timeout + 4)
    if "r" in box:
        return box["r"]
    return 0, url, b"", "", "hard-timeout"


def clean(text: str | None) -> str:
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clip(text: str, n: int = 320) -> str:
    text = clean(text)
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0]
    return cut.rstrip(".,;:") + "…"


def meta_content(page: str, key: str) -> str:
    """Read one meta tag. Attribute order varies, and a value must not cross a tag."""
    wanted = re.compile(rf'(?:property|name)=["\']{re.escape(key)}["\']', re.I)
    content = re.compile(r'content=["\']([^"\']*)["\']', re.I)
    for tag in re.finditer(r"<meta\b[^>]*>", page, re.I):
        raw = tag.group(0)
        if wanted.search(raw):
            found = content.search(raw)
            if found:
                return clean(found.group(1))
    return ""


def page_title(page: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    tag = clean(m.group(1)) if m else ""
    candidates = [meta_content(page, "og:title"), meta_content(page, "twitter:title"), tag]
    for candidate in candidates:
        if candidate and "<" not in candidate and "description" not in candidate[-20:]:
            return candidate
    return tag if tag and "<" not in tag else ""


def page_blurb(page: str) -> str:
    for key in ("og:description", "description", "twitter:description"):
        t = meta_content(page, key)
        if t and len(t) > 40:
            return t
    return ""


def page_year(page: str, url: str) -> int | None:
    for key in ("article:published_time", "og:updated_time"):
        t = meta_content(page, key)
        m = re.search(r"(20\d{2})", t or "")
        if m:
            return int(m.group(1))
    m = re.search(r"/(20\d{2})/", url)
    if m:
        return int(m.group(1))
    m = re.search(r"\b(20\d{2})\b", url)
    if m:
        return int(m.group(1))
    return None


def strip_title(title: str) -> str:
    title = clean(title)
    title = re.sub(
        r"\s*[|–—-]\s*(Hudson River Trading|Optiver|IMC Trading|IMC|Jump Crypto|"
        r"Jump Trading|Citadel Securities|Tower Research Capital|Tower Research|"
        r"Virtu Financial|Virtu|DRW|Akuna Capital|Susquehanna|SIG|Jane Street|"
        r"CppCon|YouTube)\s*$",
        "",
        title,
        flags=re.I,
    )
    title = re.sub(r"\s*::\s*Jane Street\s*$", "", title)
    return title.strip(" |-–—")


BAD_TITLE = re.compile(
    r"just a moment|access denied|attention required|403 forbidden|404|page not found|"
    r"not found|login|sign in|enable javascript|cloudflare",
    re.I,
)


def topics_for(title: str, blurb: str, url: str, kind: str) -> list[str]:
    blob = f"{title} {blurb} {url}".lower()
    found: list[str] = []

    def add(t: str) -> None:
        if t not in found:
            found.append(t)

    if any(k in blob for k in ("fpga", "verilog", "systemverilog", "asic", "hardware", "cyclone", "wiredancer")):
        add("fpga")
        add("fast-systems")
    if any(k in blob for k in ("latency", "nanosecond", "microsecond", "low-latency", "low latency", "huge page", "compiler", "assembly", "devirtual")):
        add("low-latency")
        add("fast-systems")
    if any(k in blob for k in ("network", "packet", "quic", "xdp", "kernel", "multicast", "nic", "tcp", "udp")):
        add("networking")
        add("fast-systems")
    if any(k in blob for k in ("market maker", "market-making", "market making", "liquidity", "order book", "options")):
        add("market-making")
        add("trading")
    if any(k in blob for k in ("interview", "hiring", "prepare for", "recruit")):
        add("interviews")
        add("culture")
    if any(k in blob for k in ("puzzle", "brainteaser", "brain teaser", "enigma", "riddle")):
        add("puzzles")
        add("probability")
    if any(k in blob for k in ("probability", "expected value", "odds", "game theory")):
        add("probability")
    if any(k in blob for k in ("machine learning", "deep learning", "neural", "reinforcement", "diffusion", "artificial intelligence", " llm", "ai ")):
        add("ai-ml")
    if any(k in blob for k in ("intern", "career", "culture", "life at", "campus", "graduate")):
        add("culture")
    if kind == "code" or "github.com" in blob:
        add("code")
    if kind == "puzzle":
        add("puzzles")
    if any(k in blob for k in ("trading", "market", "exchange", "quant", "order")):
        add("trading")
    if not found:
        add("code" if kind == "code" else "trading")
    return found


def kind_for(url: str, title: str, hint: str | None = None) -> str:
    if hint:
        return hint
    u = url.lower()
    b = f"{title} {u}"
    if "youtube.com" in u or "youtu.be" in u:
        return "talk"
    if u.endswith(".pdf") or "/slides/" in u:
        return "talk"
    if "github.com" in u:
        return "code"
    if "godbolt.org" in u:
        return "tool"
    if "signalsandthreads.com" in u or "podcast" in u:
        return "podcast"
    if any(k in u for k in ("puzzle", "enigma", "officepuzzles")):
        return "puzzle"
    if any(k in u for k in ("/explainer", "guide", "/qtguide", "education")):
        return "guide"
    if any(k in u for k in ("/career", "/join-us", "/students", "/intern", "work-with-us", "early-careers")):
        return "career"
    if "interview" in b:
        return "guide"
    if any(k in u for k in ("/paper", "arxiv.org")):
        return "paper"
    return "blog"


def default_rank(item: dict) -> int:
    if item.get("startHere"):
        return int(item.get("startHereOrder") or 1)
    topics = set(item.get("topics") or [])
    kind = item["kind"]
    if kind == "talk":
        return 20
    if "low-latency" in topics or "fpga" in topics:
        return 30
    if kind == "podcast":
        return 34
    if kind in ("guide", "paper", "tool"):
        return 40
    if kind == "puzzle":
        return 45
    if kind == "code":
        return 50
    if kind == "blog":
        return 55
    if kind == "career":
        return 72
    return 60


def slug_id(url: str, firm: str) -> str:
    path = re.sub(r"^https?://", "", url).strip("/")
    path = re.sub(r"[^a-zA-Z0-9]+", "-", path).strip("-").lower()
    return f"{firm}-{path}"[:96]


# Lessons and one-line blurbs below are taken from pages, abstracts, or
# transcripts that were actually read. Do not add to this map without reading.
OVERLAYS: dict[str, dict] = {
    "https://www.youtube.com/watch?v=NH1Tta7purM": {
        "firm": "optiver",
        "kind": "talk",
        "year": 2017,
        "authors": ["Carl Cook"],
        "blurb": "Carl Cook, then at Optiver, on a day writing automated trading systems: the hot path, and why measurement matters more than knowing the standard by heart.",
        "audience": "C++ engineers who want the classic trading-systems talk",
        "startHere": True,
        "startHereOrder": 2,
        "rank": 2,
        "topics": ["low-latency", "fast-systems", "market-making", "trading"],
        "keyLessons": [
            "He says you do not need to know the standard inside out to write very fast C++. You need to measure well and apply the scientific method.",
            "Market makers quote a buy price and a higher sell price. If those quotes do not move in time, you miss the trade or get filled on a price you no longer want.",
            "The hot path is about one to five percent of the codebase. It runs rarely and unpredictably, and it still has to be fast when it runs.",
            "Being slightly faster than the next system is the whole game. The margin can be a picosecond, as long as you are first.",
            "Compilers, operating systems, and ordinary hardware aim at throughput and fairness. He spends the last part of the talk on how to measure, and calls those the important slides.",
        ],
    },
    "https://www.youtube.com/watch?v=sX2nF1fW7kI": {
        "firm": "optiver",
        "kind": "talk",
        "year": 2024,
        "authors": ["David Gross"],
        "blurb": "Optiver's David Gross on designing a low-latency trading system: order books, why the FPGA does not replace C++, and how to fan a book out over shared memory.",
        "audience": "People building tick-to-trade systems",
        "startHere": True,
        "startHereOrder": 1,
        "rank": 1,
        "topics": ["low-latency", "fast-systems", "networking", "fpga", "market-making"],
        "keyLessons": [
            "A market maker loses by being stale. When news hits, quotes that do not update or cancel become bad trades.",
            "The strategies that send rules to the FPGA have their own latency budget. If those rules refresh slowly, the fast path trades on old information.",
            "He keeps the FPGA functionally simple, compare bits and send bits, because extra logic makes it slower. Software stays because it is more flexible and cheaper to operate.",
            "On a stock book of about a thousand levels a side, a node-based map cached badly in his week of market data. Reversing a vector so the busy top of book is not constantly shifted, then a linear scan, beat the fancier structures. He treats fast and simple as the point where the work is done.",
            "On one host he fans the book out through shared memory, not sockets. The queue has a single writer and does not block that writer on a slow reader. The largest speedup he shows is reserving a chunk so the write counter is not touched on every message.",
        ],
    },
    "https://www.youtube.com/watch?v=bSkpMdDe4g4": {
        "firm": "drw",
        "kind": "talk",
        "year": 2017,
        "authors": ["Matt Godbolt"],
        "blurb": "Matt Godbolt, then a senior software engineer at DRW, on reading the assembly your compiler emits, and how a 2012 argument about range-for became Compiler Explorer.",
        "audience": "C++ engineers who want to see what the compiler actually did",
        "startHere": True,
        "startHereOrder": 3,
        "rank": 3,
        "topics": ["low-latency", "fast-systems", "code"],
        "keyLessons": [
            "Compiler Explorer started at work in 2012. He and a colleague wanted to know whether range-for was as cheap as an index loop before turning on C++11.",
            "At a high-frequency shop you do not flip on a language feature until you have checked that it did no harm.",
            "He wants the audience able to read compiler output with some confidence. The slides also warn that reading assembly alone is misleading, and that you should measure too.",
            "The examples are the compiler's own tricks: range-for versus an index loop, and what it does with multiply, divide, and modulus.",
            "He then shows the site itself: user code shipped to compilers in Docker on AWS, and the security problems of compiling untrusted input.",
        ],
    },
    "https://www.youtube.com/watch?v=8nyq8SNUTSc": {
        "firm": "tower",
        "kind": "talk",
        "year": 2018,
        "authors": ["Nir Friedman"],
        "duration": "64 min",
        "views": 19100,
        "viewsLabel": "19.1K",
        "blurb": "Nir Friedman, quantitative developer at Tower Research, on predicting when a compiler will inline, propagate, and prune, and how to write code the optimizer can actually see.",
        "topics": ["low-latency", "fast-systems", "code"],
        "keyLessons": [
            "The published abstract says optimizers look fickle because we do not see the limits on what they are allowed to know or emit.",
            "He uses static types, basic blocks, and the correctness of the generated code as the way to predict an optimization.",
            "The examples are inlining, constant propagation, branch pruning, and the difference between const and value versus reference.",
            "The practical half is writing the same idea in a shape the compiler is allowed to optimize.",
        ],
    },
    "https://www.youtube.com/watch?v=ZX_z6wzEOG0": {
        "firm": "jump",
        "kind": "talk",
        "year": 2025,
        "authors": ["Barry Revzin"],
        "blurb": "Barry Revzin, a software engineer at Jump Trading, uses a struct-of-arrays vector to teach C++26 reflection rather than stopping at enum-to-string.",
        "topics": ["low-latency", "code", "fast-systems"],
        "keyLessons": [
            "He introduces himself as a software engineer at Jump Trading and says the firm is research- and technology-driven.",
            "A colleague sent him Andrew Kelley's data-oriented design talk. The slide that stuck was switching an array of structs to a struct of arrays in one line.",
            "He calls enum-to-string a boring goal for reflection. The goal he wants is a library you can use without thinking about the machinery.",
            "The talk implements that struct-of-arrays vector in standard C++26, and uses it as the vehicle for the reflection techniques.",
        ],
    },
    "https://www.youtube.com/watch?v=Qvr9MTAU_y4": {
        "firm": "citadel",
        "kind": "video",
        "year": 2026,
        "authors": ["Herb Sutter"],
        "blurb": "Herb Sutter, on a Citadel Securities stage, on why he thinks C++ is growing and why he expects C++26 to reach production faster than C++20 did.",
        "topics": ["low-latency", "code", "fast-systems"],
        "keyLessons": [
            "He says he has been at Citadel Securities for a little over a year, and that this is a short remark before a panel, not a feature-by-feature talk.",
            "His growth claim is that, of the top languages, C++ had the fastest percentage growth in developers over three years. He points to his year-end blog post and to SlashData, IDC, and JetBrains for the numbers.",
            "The reason he offers is control of space and time: layout, and no garbage-collection pause. He says that control is why C++, Rust, and C grew, and why it matters in finance.",
            "He argues C++20's headline features were slow to become everyday tools: modules not working at scale, coroutines as a toolkit, concepts mostly for library authors.",
            "He expects reflection and the safety work in C++26 to be adopted faster, and says contracts and reflection looked set to ship in GCC that spring.",
        ],
    },
    "https://www.youtube.com/watch?v=ijTUJA4hMxA": {
        "firm": "citadel",
        "kind": "talk",
        "year": 2026,
        "authors": ["Kris Jusiak"],
        "blurb": "Citadel Securities' recording of Kris Jusiak on measuring C++ performance: why a tight loop lies, and how he drives cache and branch state before trusting a number.",
        "audience": "People who benchmark low-latency C++",
        "topics": ["low-latency", "fast-systems", "code"],
        "keyLessons": [
            "A benchmark loop usually measures throughput. The CPU overlaps the repeated work. A trading path more often cares about the latency of a single call.",
            "A sampling profiler misses the rare event. If the process is spinning and the important message is occasional, the samples land on the idle path.",
            "A best-case microbenchmark keeps data in L1 and branches predictable. Optimizing that case can make production slower, because that was not the distribution you have.",
            "He sets the state on purpose: predictable versus unpredictable branches, and residency in L1, L2, L3, or RAM, then reads the whole latency distribution instead of one average.",
            "Unused code and alignment can move a hot loop across a cache-line boundary. If alignment is not pinned, an unrelated edit changes the timing.",
        ],
    },
    "https://www.hudsonrivertrading.com/hrtbeat/low-latency-optimization-part-1/": {
        "startHere": True,
        "startHereOrder": 4,
        "rank": 4,
        "authors": ["Guillaume Morin"],
        "year": 2022,
        "topics": ["low-latency", "fast-systems"],
        "blurb": "Guillaume Morin at HRT on why a 4KiB page walk costs real nanoseconds, and what a 2MiB page does to the TLB.",
        "keyLessons": [
            "With 4KiB pages, translating an address can take three dependent memory loads, or four if five-level paging is on. At 70ns a load, three uncached walks are about 210ns before the data itself is fetched.",
            "He uses a rule of thumb of 1500 to 2000 TLB entries per core on a recent server CPU. That covers about 8MiB with 4KiB pages, and about 4GiB with 2MiB pages.",
            "A huge-page miss is still cheaper. The page tables are about 512 times smaller, and the lookup needs one fewer memory access.",
            "On an otherwise idle Alder Lake machine, linear initialization was about 40% faster with huge pages. Random accesses over the doubles were about 4.5 times faster. He notes the times move around with small program or compiler changes.",
            "He treats huge pages as an optimization, and the post includes a section on when not to use them.",
        ],
    },
    "https://www.hudsonrivertrading.com/hrtbeat/low-latency-optimization-part-2/": {
        "authors": ["Guillaume Morin"],
        "year": 2022,
        "topics": ["low-latency", "fast-systems"],
        "keyLessons": [
            "Transparent huge pages can back a long-running process without a source change. always mode is the simple switch. madvise mode is opt-in.",
            "In always mode the program does not choose which memory is promoted, or when.",
            "Linux will split a transparent huge page back up under memory pressure, and that split is itself a latency hit.",
            "He says always mode does not suit every program. Some widely used open-source projects recommend turning transparent huge pages off, and he wants a fairly recent kernel if you try it.",
        ],
    },
    "https://www.hudsonrivertrading.com/hrtbeat/optimising-compiler-performance-a-case-for-devirtualisation/": {
        "year": 2024,
        "topics": ["low-latency", "fast-systems", "code"],
        "keyLessons": [
            "A virtual call adds a vpointer to the object, puts a vtable in the cache, risks an indirect-branch miss, and blocks inlining.",
            "A compiler can devirtualise when it can prove the dynamic type, including through a base pointer if it can see where the object was created.",
            "That proof usually fails once the object crosses a translation unit.",
            "-fwhole-program tells GCC that this compilation is the whole program, so a class with no derived type in view does not need a vtable call. It fits a small single-unit build.",
            "-flto writes GIMPLE into the object files and optimises them as one unit at link time, which is what makes the same devirtualisation possible in a real multi-file codebase.",
        ],
    },
    "https://www.hudsonrivertrading.com/hrtbeat/verify-custom-hardware/": {
        "year": 2021,
        "topics": ["fpga", "fast-systems", "low-latency"],
        "keyLessons": [
            "HRT uses FPGAs to cut latency, absorb bursts, and take complexity out of the surrounding system. The device also has to obey the firm's risk checks and the market's rules.",
            "They want the tests written in C++ and Python, the languages the trading stack already uses, so the checker is not a second implementation that can drift.",
            "A Verilog testbench can stimulate a Verilog design. They still prefer the software languages, which are more expressive than the verification subset they would otherwise be writing.",
            "The goals they list up front are functional correctness, reuse, finding a bug when it is introduced, and actually running the suite on the compute they have.",
        ],
    },
    "https://www.hudsonrivertrading.com/hrtbeat/engineering-and-interviewing-at-hrt/": {
        "year": 2025,
        "kind": "guide",
        "topics": ["interviews", "culture", "low-latency", "code"],
        "keyLessons": [
            "The post splits engineering into Trading Tech, whose problem is latency and whose code is about 70% C++ and 30% Python, and Research & Development, whose problem is scale and whose mix is roughly the reverse.",
            "Trading Tech is the path that parses exchange data, places orders, runs FPGA and ASIC acceleration, and handles processing, clearing, and reconciliation.",
            "Research & Development is storage, data centers, CPU and GPU clusters, scheduling, ETL, and the tools the algo group uses on history rather than on today.",
            "The author says the quality bar is the same on both sides. A Python team in Trading Tech is expected to be as serious as a C++ team in research.",
        ],
    },
    "https://jumpcrypto.com/resources/jump-vs-the-speed-of-light": {
        "startHere": True,
        "startHereOrder": 5,
        "rank": 5,
        "year": 2022,
        "authors": ["Kevin Bowers"],
        "unit": "Jump Crypto",
        "topics": ["low-latency", "fast-systems", "networking", "fpga", "trading"],
        "blurb": "Kevin Bowers on the answer he gave Jump's CIO: the binding constraint is the speed of light, and the stack had to be rebuilt from the fiber up.",
        "keyLessons": [
            "Asked for the greatest challenge facing Jump, he answered the speed of light. The CIO's reaction told him that was not the usual answer.",
            "He describes the move off conventional C++ on commodity Linux toward custom links, protocols, switches, NICs, ASICs, FPGAs, time sync, lock-free algorithms, and file systems.",
            "Markets do not look like the workload vendors optimize for. Each venue has its own rules for data and orders, and vendor hardware is built for throughput and developer time.",
            "Jump was already latency-bound when he joined, so staying competitive meant building technology rather than buying the commodity stack.",
            "He uses that same list of constraints to explain Firedancer: a second Solana validator, written in the open, with a looser latency target than quantitative finance but the same hardware-aware approach.",
        ],
    },
    "https://jumpcrypto.com/resources/firedancer-reliability-efforts": {
        "year": 2022,
        "authors": ["Kevin Bowers"],
        "unit": "Jump Crypto",
        "topics": ["networking", "fast-systems", "low-latency", "code"],
        "keyLessons": [
            "The post's claim is that Solana's halts came from software-module failures, not from a protocol that had to be redesigned.",
            "Firedancer is an independent validator client from the R&D team led by Kevin Bowers, using Jump's experience with trading networks that measure performance in nanoseconds.",
            "They describe moving the peer-to-peer interface to QUIC so that resending the same transaction is not a way to buy a confirmation.",
            "Tiles are C pieces that pass messages without the usual kernel path. AF_XDP reads NIC buffers directly. The early result they report is accepting and filtering about 100 Gbps on a typical validator server.",
            "A tile can be replaced in seconds without stopping the validator. State sits in shared-memory workspaces.",
        ],
    },
    "https://www.optiver.com/join-us/careers-in-focus/getting-hired/optiver-interview-tips-for-software-engineers/": {
        "startHere": True,
        "startHereOrder": 6,
        "rank": 6,
        "kind": "guide",
        "year": 2025,
        "topics": ["interviews", "low-latency", "code", "culture"],
        "blurb": "Optiver's own software-engineer interview note: they say they skip standard LeetCode puzzles and brainteasers, and they ask how you think about performance.",
        "audience": "Engineers preparing for an Optiver technical interview",
        "keyLessons": [
            "They want a major object-oriented language, and they name C++, Java, or Python, including the standard library and how a data structure sits in memory.",
            "Choosing a data structure is part of the performance requirement. They may ask for the complexity and for the representation, not just the API.",
            "The fundamentals they list are computer architecture, networking, concurrency, and memory management, tied back to how the physics of the machine shapes the design.",
            "They want clarifying questions about load, latency, and edge cases before a design is locked in.",
            "Interviewers ask why a choice was made. The note suggests a small labeled diagram when the architecture is easier to draw than to say, and the STAR method for the behavioral part.",
        ],
    },
    "https://www.optiver.com/in-exchange/designing-for-latency-and-iteration/": {
        "topics": ["low-latency", "fast-systems", "trading", "ai-ml"],
        "keyLessons": [
            "Daniel B., an engineering team lead in Shanghai, describes three generations of one trading stack. Each generation fixed the bottleneck of the one before it.",
            "The first generation was visual graphs traders could edit. It shipped ideas quickly, then the graphs became forests and the live path got too heavy.",
            "The second compiled a higher-level strategy language into a thinner runtime. That is what let machine learning run in research and in production, until the compiler itself, and the split between strategy surface and runtime, became the tax.",
            "The third is native code from market data to the order, so a research abstraction does not add a runtime cost, and a simulation that cannot be reproduced in production does not count as working.",
        ],
    },
    "https://cppunderthesea.nl/slides/2026/cuts2026-terpstra-low-latency-in-a-multithreaded-world.pdf": {
        "firm": "imc",
        "kind": "talk",
        "year": 2026,
        "authors": ["Martijn Terpstra"],
        "title": "Low-Latency in a Multithreaded World",
        "blurb": "Martijn Terpstra of IMC's execution team, slides from C++ Under the Sea 2026, on isolating a hot path and which queue is allowed to exist.",
        "topics": ["low-latency", "fast-systems", "networking", "code"],
        "keyLessons": [
            "The opening slide says multi-threading is bad for latency, and the first guideline is to optimize before adding threads.",
            "The second guideline is that only one thread should write a given piece of shared data.",
            "He compares a locked queue, an SPSC queue with a locked producer, and an MPSC that reserves, writes, then publishes.",
            "The shape he lands on is independent SPSC rings, one pair of pointers per producer and consumer, polled round-robin.",
            "Roles (background, driver, connectivity, executor) are pinned from a CPU list, and an optional role falls back onto another role's thread.",
        ],
    },
    "https://signalsandthreads.com/performance-engineering-on-hard-mode/": {
        "firm": "janestreet",
        "kind": "podcast",
        "year": 2023,
        "authors": ["Andrew Hunter", "Ron Minsky"],
        "contrast": True,
        "topics": ["low-latency", "fast-systems", "code"],
        "blurb": "Andrew Hunter, on Jane Street's podcast, on finding performance in a bursty trading system, and on magic-trace.",
        "keyLessons": [
            "He argues a tiny win is easier to justify at Google's scale than in a trading system, where the workload is bursty and the latency that matters is a tail.",
            "Magic-trace uses Intel Processor Trace, a ring buffer of control flow compressed to roughly a bit per branch, and dumps the last few milliseconds when you tell it to stop.",
            "That dump is the exact path the code took, not a sampled profile.",
            "He triggers the snapshot when a run is already in a high-percentile tail, so the trace is of the slow case rather than of the average.",
            "He says a remarkably common pattern is that those tails are not a weird one-off.",
        ],
    },
    "https://www.janestreet.com/tech-talks/ocaml-all-the-way-down/": {
        "contrast": True,
        "kind": "talk",
        "authors": ["Andy Ray"],
        "topics": ["fpga", "code", "fast-systems"],
        "blurb": "Andy Ray of Jane Street on designing and testing FPGAs in OCaml with Hardcaml, down to a demo on an Arty A7.",
    },
    "https://www.janestreet.com/performance-engineering/": {
        "contrast": True,
        "kind": "guide",
        "topics": ["low-latency", "fast-systems", "fpga", "networking"],
        "blurb": "Jane Street's own page on performance work: multicast market data on one core, a replicated-state-machine framework, Hardcaml, and magic-trace.",
    },
    "https://godbolt.org/": {
        "firm": "drw",
        "kind": "tool",
        "year": 2012,
        "authors": ["Matt Godbolt"],
        "title": "Compiler Explorer",
        "topics": ["low-latency", "code", "fast-systems"],
        "blurb": "The public compiler site Matt Godbolt built while working on low-latency C++ at DRW. Paste code, read the assembly.",
        "rank": 8,
    },
    "https://docs.firedancer.io/guide/internals/net_tile.html": {
        "firm": "jump",
        "unit": "Jump Crypto",
        "kind": "guide",
        "topics": ["networking", "fast-systems", "low-latency"],
        "blurb": "Firedancer's net tile: the piece that sits between IPv4 and the validator's own messaging, using AF_XDP.",
        "keyLessons": [
            "A net tile translates between IPv4 and Firedancer's messaging subsystem, which the docs call tango.",
            "The implementations described use Linux AF_XDP, skipping most of the kernel routing path and leaving the copy to the NIC.",
            "The tile does not sleep. It busy-polls, and wakes the kernel about 20,000 times a second to batch receive and transmit.",
            "The performance target named for XDP receive is about 20 million packets per second. A proof of concept reached that on an Ivy Bridge CPU and an Intel XL710 in drv mode. The doc says the current tile is slower and is being optimized in steps.",
        ],
    },
    "https://docs.firedancer.io/guide/networking.html": {
        "firm": "jump",
        "unit": "Jump Crypto",
        "kind": "guide",
        "topics": ["networking", "fast-systems"],
        "blurb": "Firedancer's networking guide: skb mode is the stable default, and drv mode is the one they recommend when you want the speed.",
        "keyLessons": [
            "The guide says XDP is implemented twice in the kernel: skb, which is slow and stable, and drv.",
            "skb is Firedancer's default. drv is described as several times faster and is the recommended mode.",
        ],
    },
    "https://old.cpponsea.uk/2023/sessions/sponsored-how-to-simulate-a-low-latency-exchange.html": {
        "firm": "imc",
        "kind": "talk",
        "year": 2023,
        "authors": ["Benjamin Catterall"],
        "topics": ["low-latency", "trading", "code"],
        "blurb": "Benjamin Catterall of IMC, at C++ on Sea 2023, on writing an exchange simulator in C++ so a strategy can be backtested before it goes near a live market.",
    },
}


def manual_seeds() -> list[dict]:
    """URLs the sitemap crawl will not discover. Titles are filled from the live page."""
    rows = [
        ("https://www.youtube.com/watch?v=NH1Tta7purM", "optiver", "talk"),
        ("https://www.youtube.com/watch?v=sX2nF1fW7kI", "optiver", "talk"),
        ("https://www.youtube.com/watch?v=bSkpMdDe4g4", "drw", "talk"),
        ("https://www.youtube.com/watch?v=8nyq8SNUTSc", "tower", "talk"),
        ("https://www.youtube.com/watch?v=ZX_z6wzEOG0", "jump", "talk"),
        ("https://www.youtube.com/watch?v=Qvr9MTAU_y4", "citadel", "video"),
        ("https://www.youtube.com/watch?v=ijTUJA4hMxA", "citadel", "talk"),
        ("https://cppunderthesea.nl/slides/2026/cuts2026-terpstra-low-latency-in-a-multithreaded-world.pdf", "imc", "talk"),
        ("https://old.cpponsea.uk/2023/sessions/sponsored-how-to-simulate-a-low-latency-exchange.html", "imc", "talk"),
        ("https://godbolt.org/", "drw", "tool"),
        ("https://docs.firedancer.io/guide/networking.html", "jump", "guide"),
        ("https://docs.firedancer.io/guide/internals/net_tile.html", "jump", "guide"),
        ("https://docs.firedancer.io/", "jump", "guide"),
        ("https://www.janestreet.com/tech-talks/index.html", "janestreet", "guide"),
        ("https://www.janestreet.com/tech-talks/ocaml-all-the-way-down/", "janestreet", "talk"),
        ("https://www.janestreet.com/performance-engineering/", "janestreet", "guide"),
        ("https://signalsandthreads.com/", "janestreet", "podcast"),
        ("https://signalsandthreads.com/performance-engineering-on-hard-mode/", "janestreet", "podcast"),
        ("https://signalsandthreads.com/programmable-hardware/", "janestreet", "podcast"),
        ("https://www.janestreet.com/puzzles/", "janestreet", "puzzle"),
        ("https://www.figgie.com/", "janestreet", "puzzle"),
        ("https://blog.janestreet.com/", "janestreet", "blog"),
    ]
    return [{"url": u, "firm": f, "kind": k, "seed": True} for u, f, k in rows]


GITHUB = [
    ("optiver/timestamp9", "optiver", ["low-latency", "code"]),
    ("optiver/vulcan-py", "optiver", ["code"]),
    ("optiver/courier", "optiver", ["code"]),
    ("optiver/advent-of-code-2022", "optiver", ["puzzles", "code"]),
    ("imc-trading/svlangserver", "imc", ["fpga", "code"]),
    ("imc-trading/dock2box", "imc", ["fast-systems", "code"]),
    ("imc-trading/devschool-precourse-work", "imc", ["culture", "code"]),
    ("imc-trading/telerista", "imc", ["code"]),
    ("imc-trading/peekaboo", "imc", ["fast-systems", "code"]),
    ("imc-trading/ifwatch", "imc", ["networking", "code"]),
    ("imc-trading/django-gss-spnego", "imc", ["code"]),
    ("imc-trading/devschool-googletest-exercise", "imc", ["code", "culture"]),
    ("imc-trading/devschool-maven-exercise", "imc", ["code", "culture"]),
    ("imc-trading/devschool-junit-exercise", "imc", ["code", "culture"]),
    ("JumpCrypto/crypto-reading-list", "jump", ["trading", "code", "ai-ml"]),
    ("JumpCrypto/plonky2-crypto", "jump", ["code"]),
    ("JumpCrypto/cyclone", "jump", ["fpga", "fast-systems", "code"]),
    ("JumpCrypto/Safu", "jump", ["code"]),
    ("JumpCrypto/crosschain", "jump", ["code", "trading"]),
    ("JumpCrypto/podite", "jump", ["code"]),
    ("JumpCrypto/zprize-fpga-msm", "jump", ["fpga", "code"]),
    ("jumptrading/influx-spout", "jump", ["fast-systems", "code"]),
    ("jumptrading/luddite", "jump", ["code"]),
    ("firedancer-io/firedancer", "jump", ["networking", "fast-systems", "low-latency", "code"]),
    ("firedancer-io/radiance", "jump", ["code", "networking"]),
    ("firedancer-io/solana_dissector", "jump", ["networking", "code"]),
    ("firedancer-io/fd-yellowstone", "jump", ["code", "networking"]),
    ("firedancer-io/solana-conformance", "jump", ["code"]),
    ("firedancer-io/token.sbpf", "jump", ["code", "fpga"]),
    ("compiler-explorer/compiler-explorer", "drw", ["low-latency", "code", "fast-systems"]),
    ("janestreet/hardcaml", "janestreet", ["fpga", "code"]),
    ("janestreet/magic-trace", "janestreet", ["low-latency", "fast-systems", "code"]),
    ("janestreet/core", "janestreet", ["code"]),
    ("janestreet/base", "janestreet", ["code"]),
]


def get_text(url: str) -> str:
    status, _, body, _, err = fetch(url)
    if status != 200:
        raise RuntimeError(f"{url} -> {status} {err}")
    return body.decode("utf-8", "replace")


def locs(xml: str) -> list[str]:
    return re.findall(r"<loc>(.*?)</loc>", xml)


def discover() -> list[dict]:
    found: list[dict] = []

    # HRT posts captured from the public WordPress API. Cloudflare blocks a
    # bare client; the API body was fetched and saved, and individual articles
    # were opened while writing the lessons.
    raw = (ROOT / "scripts" / "hrt_posts.json").read_text()
    posts = json.loads(raw[raw.find("["):])
    for post in posts:
        found.append({
            "url": post["link"],
            "firm": "hrt",
            "kind": "blog",
            "title": clean(post["title"]["rendered"]),
            "blurb": clip(post["excerpt"]["rendered"]),
            "year": int(post["date"][:4]),
            "verified": "wp-json",
            "status": 200,
        })

    opt = get_text("https://www.optiver.com/sitemap.xml")
    for url in locs(opt):
        path = url.replace("https://www.optiver.com", "")
        if path.startswith("/in-exchange/") and path.count("/") >= 2 and not path.rstrip("/").endswith("in-exchange"):
            found.append({"url": url if url.endswith("/") else url + "/", "firm": "optiver"})
        elif re.match(r"/insights/explainers/[^/]+/?$", path):
            found.append({"url": url if url.endswith("/") else url + "/", "firm": "optiver", "kind": "guide"})
    for url in OPTIVER_EXTRA:
        found.append({"url": url, "firm": "optiver"})

    jump = get_text("https://jumpcrypto.com/sitemap.xml")
    paths = set()
    for url in locs(jump):
        m = re.search(r"https?://[^/]+(/resources/[^<]+)", url)
        if not m:
            continue
        path = m.group(1).strip("/")
        slug = path.strip("/").split("/")[-1]
        if slug in JUMP_SKIP:
            continue
        paths.add(path if path.startswith("/") else "/" + path)
    for path in sorted(paths):
        found.append({
            "url": "https://jumpcrypto.com" + path,
            "firm": "jump",
            "unit": "Jump Crypto",
            "alt": "https://www-webflow.jumpcrypto.com" + path,
        })

    imc_xml = get_text("https://www.imc.com/sitemap.xml")
    region_order = ["eu", "us", "ap", "hk", "in"]
    by_slug: dict[str, dict[str, str]] = {}
    for url in locs(imc_xml):
        m = re.match(r"https://www\.imc\.com/(us|eu|ap|hk|in)/articles/([^/]+)/?", url)
        if m:
            by_slug.setdefault(m.group(2), {})[m.group(1)] = url
    for slug in IMC_SLUGS:
        regions = by_slug.get(slug, {})
        url = None
        for region in region_order:
            if region in regions:
                url = regions[region]
                break
        if url is None and regions:
            url = next(iter(regions.values()))
        if url:
            found.append({"url": url, "firm": "imc"})

    for url in DRW_URLS:
        found.append({"url": url, "firm": "drw"})
    for url in SIG_URLS:
        found.append({"url": url, "firm": "sig"})
    for url in TOWER_URLS:
        found.append({"url": url, "firm": "tower"})
    for url in AKUNA_URLS:
        found.append({"url": url, "firm": "akuna"})
    for url in VIRTU_URLS:
        found.append({"url": url, "firm": "virtu"})
    for url in CITADEL_URLS:
        kind = "talk" if "cppcon.org" in url else None
        row = {"url": url, "firm": "citadel"}
        if kind:
            row["kind"] = kind
        found.append(row)

    # Tower's WordPress posts, if the API is open.
    status, _, body, _, _ = fetch("https://tower-research.com/wp-json/wp/v2/posts?per_page=50&_fields=link,title,date,excerpt")
    if status == 200:
        try:
            for post in json.loads(body.decode("utf-8", "replace")):
                found.append({
                    "url": post["link"],
                    "firm": "tower",
                    "title": clean(post["title"]["rendered"]),
                    "blurb": clip(post.get("excerpt", {}).get("rendered", "")),
                    "year": int(post["date"][:4]),
                    "verified": "wp-json",
                    "status": 200,
                })
        except json.JSONDecodeError:
            pass

    found.extend(manual_seeds())
    return found


def youtube_oembed(url: str) -> dict | None:
    status, _, body, _, _ = fetch(
        "https://www.youtube.com/oembed?format=json&url=" + urllib.request.quote(url, safe=":/?=&")
    )
    if status != 200:
        return None
    try:
        return json.loads(body.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return None


def hydrate_page(seed: dict) -> dict | None:
    url = seed["url"]
    if "youtube.com/watch" in url:
        data = youtube_oembed(url)
        if not data or not data.get("title"):
            return None
        item = {
            "url": url,
            "firm": seed["firm"],
            "kind": seed.get("kind") or "talk",
            "title": strip_title(data["title"]),
            "verified": "youtube-oembed",
            "status": 200,
        }
        return item

    status, final, body, ctype, err = fetch(url)
    if status != 200 and seed.get("alt"):
        status, final, body, ctype, err = fetch(seed["alt"])
        if status == 200:
            url = seed["alt"]
    if status == 403 and seed.get("verified") == "wp-json":
        item = dict(seed)
        item["verified"] = "wp-json"
        return item
    if status != 200:
        return None
    # Soft 404s and interstitial walls.
    if re.search(r"/404/?$", final) or final.rstrip("/").endswith(("login", "signin")):
        return None
    page = body[:200_000].decode("utf-8", "replace") if "pdf" not in ctype and not url.lower().endswith(".pdf") else ""
    if url.lower().endswith(".pdf") or "pdf" in ctype:
        title = seed.get("title") or Path(url).stem.replace("-", " ").replace("_", " ")
        item = {
            "url": url,
            "firm": seed["firm"],
            "kind": seed.get("kind") or "paper",
            "title": strip_title(title),
            "verified": f"http-{status}",
            "status": status,
        }
        return item
    title = strip_title(page_title(page))
    if not title or BAD_TITLE.search(title) or len(title) < 3:
        return None
    blurb = clip(page_blurb(page))
    if blurb and BAD_TITLE.search(blurb[:80]):
        blurb = ""
    item = {
        "url": final if final.startswith("http") else url,
        "firm": seed["firm"],
        "kind": seed.get("kind") or kind_for(url, title),
        "title": title,
        "blurb": blurb,
        "year": page_year(page, url),
        "verified": f"http-{status}",
        "status": status,
    }
    if seed.get("unit"):
        item["unit"] = seed["unit"]
    # Keep the URL we asked for when the redirect is only a trailing slash or host canonicalization.
    return item


def overlay_for(url: str) -> dict | None:
    for candidate in (url, url.rstrip("/"), url.rstrip("/") + "/"):
        if candidate in OVERLAYS:
            return OVERLAYS[candidate]
    path = re.sub(r"^https?://[^/]+", "", url).rstrip("/")
    if not path:
        return None
    for key, value in OVERLAYS.items():
        key_path = re.sub(r"^https?://[^/]+", "", key).rstrip("/")
        if key_path and key_path == path:
            return value
    return None


def hydrate_github() -> list[dict]:
    items = []
    for full, firm, topics in GITHUB:
        status, _, body, _, err = fetch(
            f"https://api.github.com/repos/{full}",
            headers={"Accept": "application/vnd.github+json"},
        )
        data = None
        if status == 200:
            data = json.loads(body.decode("utf-8", "replace"))
        elif status == 403 and full in STAR_FALLBACK:
            # Rate limit. Confirm the HTML page exists, keep the earlier star count.
            html_status, _, _, _, _ = fetch(f"https://github.com/{full}")
            if html_status != 200:
                print(f"DROP github {full} html {html_status}")
                continue
            data = {
                "full_name": full,
                "html_url": f"https://github.com/{full}",
                "description": None,
                "stargazers_count": STAR_FALLBACK[full],
                "language": None,
            }
        else:
            print(f"DROP github {full} {status} {err}")
            continue
        if data.get("message"):
            print(f"DROP github {full} {data.get('message')}")
            continue
        desc = clean(data.get("description"))
        title = data["full_name"]
        blurb = desc
        if not blurb:
            # First paragraph of the README, when GitHub has one.
            rstatus, _, rbody, _, _ = fetch(f"https://api.github.com/repos/{full}/readme", headers={"Accept": "application/vnd.github.raw"})
            if rstatus == 200:
                text = rbody.decode("utf-8", "replace")
                lines = [clean(re.sub(r"^#+\s*", "", ln)) for ln in text.splitlines()]
                lines = [ln for ln in lines if ln and not ln.startswith("!") and ln.lower() not in {"overview"}]
                if lines:
                    blurb = clip(lines[0] if len(lines[0]) > 40 else " ".join(lines[:2]))
        item = {
            "url": data["html_url"],
            "firm": firm,
            "kind": "code",
            "title": title,
            "blurb": blurb,
            "stars": int(data.get("stargazers_count") or 0),
            "topics": topics,
            "verified": "github-api" if status == 200 else "github-html+cached-stars",
            "status": 200,
        }
        if firm == "jump" and (full.startswith("JumpCrypto/") or full.startswith("firedancer-io/") or full.startswith("jump-crypto/")):
            item["unit"] = "Jump Crypto" if not full.startswith("jumptrading/") else "Jump Trading"
        if full.startswith("jumptrading/"):
            item["unit"] = "Jump Trading"
        if firm == "janestreet":
            item["contrast"] = True
        if data.get("language"):
            item["blurb"] = clip(f"{data['language']}. {blurb}" if blurb else data["language"])
        items.append(item)
        time.sleep(0.15)
    return items


def dedupe(items: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for item in items:
        key = item["url"].rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


def apply_overlay(item: dict) -> dict:
    extra = overlay_for(item["url"])
    if extra:
        for key, value in extra.items():
            if value not in (None, "", []):
                item[key] = value
    if "topics" not in item or not item["topics"]:
        item["topics"] = topics_for(item.get("title", ""), item.get("blurb", ""), item["url"], item["kind"])
    item["topics"] = [t for t in item["topics"] if t in TOPICS]
    if not item["topics"]:
        item["topics"] = ["trading"]
    if "rank" not in item:
        item["rank"] = default_rank(item)
    if item["firm"] == "janestreet":
        item["contrast"] = True
    item["id"] = slug_id(item["url"], item["firm"])
    # Drop empty optional strings.
    for key in ("blurb", "duration", "unit", "audience"):
        if not item.get(key):
            item.pop(key, None)
    item.pop("seed", None)
    item.pop("alt", None)
    item.pop("status", None)
    return item


def main() -> None:
    seeds = discover()
    print(f"seeds {len(seeds)}")
    hydrated = []
    dropped = []
    # Items that already carry a title from an API can skip a second fetch,
    # except we still want HTML titles for ordinary pages.
    todo = []
    for seed in seeds:
        if "youtube.com/watch" in seed.get("url", "") and not seed.get("title"):
            data = youtube_oembed(seed["url"])
            if data and data.get("title"):
                seed = dict(seed)
                seed["title"] = strip_title(data["title"])
                seed["verified"] = "youtube-oembed"
                seed["status"] = 200
                print(f"youtube {seed['title'][:70]}", flush=True)
            else:
                print(f"youtube miss {seed['url']}", flush=True)
        if seed.get("verified") in ("wp-json", "youtube-oembed") and seed.get("title"):
            hydrated.append(seed)
        else:
            todo.append(seed)

    done = 0
    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = {pool.submit(hydrate_page, seed): seed for seed in todo}
        for fut in as_completed(futures):
            seed = futures[fut]
            done += 1
            try:
                item = fut.result()
            except Exception as exc:  # noqa: BLE001
                dropped.append((seed["url"], str(exc)))
                item = None
            if item is None:
                if not any(d[0] == seed["url"] for d in dropped):
                    dropped.append((seed["url"], "no-200-or-bad-title"))
            else:
                hydrated.append(item)
            if done % 20 == 0 or done == len(todo):
                print(f"progress {done}/{len(todo)} kept {len(hydrated)} dropped {len(dropped)}", flush=True)

    print(f"pages kept {len(hydrated)} dropped {len(dropped)}", flush=True)
    hydrated.extend(hydrate_github())
    items = [apply_overlay(dict(it)) for it in dedupe(hydrated)]

    # Drop generic duplicate blurbs (the same marketing sentence on many pages).
    counts: dict[str, int] = {}
    for it in items:
        b = it.get("blurb") or ""
        if b:
            counts[b] = counts.get(b, 0) + 1
    for it in items:
        b = it.get("blurb") or ""
        if b and counts.get(b, 0) >= 4 and it["url"] not in OVERLAYS:
            it.pop("blurb", None)

    ids = set()
    for it in items:
        base = it["id"]
        n = 2
        while it["id"] in ids:
            it["id"] = f"{base}-{n}"
            n += 1
        ids.add(it["id"])
        assert it["firm"] in FIRMS, it["firm"]
        assert it["kind"] in KINDS, it["kind"]
        assert it["title"] and it["url"].startswith("http")

    items.sort(key=lambda it: (it["rank"], -(it.get("stars") or 0), -(it.get("views") or 0), it["title"].lower()))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")

    by_firm: dict[str, int] = {}
    by_kind: dict[str, int] = {}
    for it in items:
        by_firm[it["firm"]] = by_firm.get(it["firm"], 0) + 1
        by_kind[it["kind"]] = by_kind.get(it["kind"], 0) + 1
    lines = [
        f"total {len(items)}",
        "firms " + json.dumps(by_firm, sort_keys=True),
        "kinds " + json.dumps(by_kind, sort_keys=True),
        f"with lessons {sum(1 for it in items if it.get('keyLessons'))}",
        f"with stars {sum(1 for it in items if it.get('stars') is not None)}",
        f"with views {sum(1 for it in items if it.get('viewsLabel') or it.get('views'))}",
        f"start here {sum(1 for it in items if it.get('startHere'))}",
        f"dropped {len(dropped)}",
    ]
    lines.extend(f"DROP {url} {why}" for url, why in sorted(dropped))
    REPORT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
