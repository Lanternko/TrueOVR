"""Build the full local index or print active rules for one or more topics."""
import argparse
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "digest.md")

# 每個檔要抽哪一欄當摘要，依序找第一個有的。
SOURCES = [
    {
        "file": "lessons.md",
        "prefix": "L",
        "summary_keys": ["規則", "教訓", "錯誤", "錯"],
    },
    {
        "file": "rulings.md",
        "prefix": "R",
        "summary_keys": ["裁決", "套用", "細節", "實作", "原話"],
    },
]

FIELD_RE = re.compile(r"^- \*{0,2}(?P<key>[^*：:]+?)\*{0,2}\s*[：:]\s*(?P<val>.*)$")


def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def parse_entries(text, prefix):
    """回傳 [(id, {欄位: 值})]，略過範例 X-999。"""
    entries = []
    blocks = re.split(r"^#{2,3}[ \t]+", text, flags=re.M)[1:]
    for block in blocks:
        head, _, body = block.partition("\n")
        id_, _, title = head.strip().replace("\t", " ").partition(" ")
        if not id_.startswith(prefix + "-") or id_ == prefix + "-999":
            continue
        if not re.fullmatch(rf"{prefix}-[0-9]{{3,}}", id_) or any(i == id_ for i, _ in entries):
            raise ValueError(f"Invalid or duplicate heading: {head}")
        fields = {"標題": title.strip()}
        last_key = None
        for line in body.splitlines():
            if line.startswith("### ") or line.strip() == "---":
                break
            m = FIELD_RE.match(line)
            if m:
                last_key = m.group("key").strip()
                fields.setdefault(last_key, m.group("val").strip())
            elif last_key and line.startswith("  ") and line.strip():
                # 續行（縮排子彈）併進同一欄，用空格接
                fields[last_key] += " " + line.strip()
        entries.append((id_, fields))
    return entries


MAX_CHARS = 90  # 摘要只留第一句、超過就截斷，細節查原檔


def first_sentence(s):
    m = re.search(r"。", s)
    return s[: m.start() + 1] if m else s


def cell(s):
    return re.sub(r"\s+", " ", s or "").strip().replace("|", "｜")


TOPICS = ("ui", "trade", "player", "team", "research", "deploy", "sim", "ops", "memory")


def short_status(s):
    s = cell(s)
    if re.match(r"有效[（(]已被.*取代", s):
        return "被取代"
    return re.split(r"[（(，]", s)[0]


def build(topics=()):
    out = ["# 現行規則 " + " ".join(topics), "由 memory/build_digest.py 產生。細節按 ID 查來源。"]
    for src in SOURCES:
        entries = parse_entries(read(os.path.join(HERE, src["file"])), src["prefix"])
        inactive, rows = [], []
        for id_, f in entries:
            status = short_status(f.get("狀態"))
            tags = set(f.get("領域", "").split())
            if status not in {"有效", "被取代", "封存", "已自動檢查", "暫緩", "已廢止", "暫定"} or not tags or tags.difference(TOPICS):
                raise ValueError(f"{id_}: invalid status or topic")
            if status != "有效":
                inactive.append(id_ + " " + f["狀態"])
                continue
            if topics and tags.isdisjoint(topics):
                continue
            summary = next((f[k] for k in ["摘要", "標題", *src["summary_keys"]] if f.get(k)), "")
            summary = cell(summary if f.get("摘要") else first_sentence(summary))
            if not summary or len(summary) > MAX_CHARS or summary.endswith("…"):
                raise ValueError(f"{id_}: add a short 摘要 field")
            rows.append(f"- {id_} {summary}")
        if rows:
            out.extend(["", "## " + src["file"], *rows])
        if inactive and not topics:
            out.extend(["", "僅供追溯：" + "、".join(inactive)])
    return "\n".join(out) + "\n"


TRACKS = {"team": "一", "player": "二", "games": "三"}


def research_context(track):
    """Keep shared gates and the selected track. List all failed hypotheses for discovery."""
    contract = read(os.path.join(HERE, "research_contract.md"))
    if track == "games" and "### 軌道三" not in contract:
        contract += """
### 軌道三：賽程預測（本 checkout 缺完整契約）
以時間切分回測。賽前預測和確認名單後的預測分開計分，兩者皆禁用該場實際分鐘。
分別核對勝率校準、分差與總分誤差，並列真實賽前紀錄。未取得正式門檻前不能宣稱通過驗收。
"""
    parts = re.split(r"(?m)(?=^### 軌道|^## )", contract)
    heading = "### 軌道" + TRACKS[track]
    if sum(part.startswith(heading) for part in parts) != 1:
        raise ValueError(f"Missing or duplicate track: {track}")
    selected = [part for part in parts if not part.startswith("### 軌道") or part.startswith(heading)]
    closed = read(os.path.join(HERE, "closed_directions.md"))
    directions = [line.split("|")[1].strip() for line in closed.splitlines() if line.startswith("| ")][1:]
    return "".join(selected).rstrip() + "\n\n## 封閉方向（命中時查 closed_directions.md 原列）\n" + "".join(
        f"- {item}\n" for item in directions
    )


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true")
    group.add_argument("--topic", nargs="+", choices=TOPICS)
    group.add_argument("--track", choices=TRACKS)
    args = parser.parse_args(argv)
    if args.track:
        topic = "team" if args.track == "games" else args.track
        print(build(["research", topic]) + research_context(args.track), end="")
        return
    content = build(args.topic or ())
    if args.topic:
        print(content, end="")
    elif args.check:
        if not os.path.exists(OUT) or read(OUT) != content:
            sys.exit("Run python memory/build_digest.py to refresh digest.md")
    else:
        with io.open(OUT, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)


if __name__ == "__main__":
    main(sys.argv[1:])
