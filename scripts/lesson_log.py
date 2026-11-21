#!/usr/bin/env python3
"""Mirror a study session into its lesson note, so Obsidian renders the math.

Commands
    link <note>      Run by Claude (via Bash) at the start of a lesson. The note
                     must be a session note (courses/<c>/sessions/*.md) with no
                     lesson content yet. The PostToolUse hook on that same Bash
                     call binds the note to the session: it checks the Bash
                     output for the one-time code this command prints.
    unlink <note>    Stop updating a note.
    hook             Hook entry point: reads the hook JSON on stdin. Registered
                     in .claude/settings.json for UserPromptSubmit,
                     PreToolUse(AskUserQuestion), PostToolUse(AskUserQuestion|Bash)
                     and Stop. Always exits 0. It blocks one thing: a quiz
                     pop-up whose text holds LaTeX (the pop-up shows it as raw
                     code) or points at "the table above" (the pop-up hides
                     the chat). Claude rewrites the question and asks again.
                     On the first prompt of a session that isn't linked, it
                     re-links a resumed session to its note, or reminds
                     Claude about notes whose sessions were never closed.
                     On any prompt that comes 6+ hours after the previous one
                     (a resumed or idle conversation), it tells Claude to
                     reload the study skill, since its rules may have changed.
    render <session> Re-render a linked note from its transcript (debugging).

The note has two parts. Everything above the marker line belongs to Claude
(title, summary). Everything below it is rebuilt from the session transcript:
your messages, Claude's text, quiz questions (written before you answer) and
the graded answers.

Quiz convention (see .claude/skills/study/references/quizzes.md): an
AskUserQuestion call whose options are "A", "B", "C" (claims in the
descriptions) plus "I don't know", with metadata.source = "quiz|B". This hook
grades the answer, writes it into the note and tells Claude the grade.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shlex
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

VAULT = Path(__file__).resolve().parent.parent
STATE = VAULT / ".claude" / "state"
PENDING = STATE / "pending-link.json"
LINKS = STATE / "links"
ERRORS = STATE / "lesson-log-errors.log"
MARKER = "%% lesson-log: everything below this line is rebuilt automatically. Don't edit it. %%"
MARKER_PREFIX = "%% lesson-log"
PENDING_MAX_AGE = 300  # seconds
TIME_BUDGET = 10.0  # seconds; the hook timeout is 15
DONT_KNOW = "i don't know"
QUIZ_PREFIX = "quiz|"
STARTED = time.monotonic()

TAG_BLOCKS = re.compile(
    r"<(system-reminder|local-command-stdout|local-command-stderr|command-message|"
    r"user-prompt-submit-hook|pasted_content[^>]*)>.*?</\1\s*>",
    re.S,
)
ANY_TAG = re.compile(r"</?[a-zA-Z][\w-]*(?:\s[^<>]*)?>")
ENTRY_TYPE = re.compile(r'"type":\s?"(?:user|assistant)"')
SEEN = STATE / "seen"
LIVE_WINDOW = 15 * 60        # a transcript written to this recently belongs to a live session
REMIND_MIN_AGE = 12 * 3600   # a note touched in the last 12 h may still be open in another window
RESUME_GAP = 6 * 3600        # a prompt this long after the last one means the rules should be reloaded
LAST_PROMPT = STATE / "last-prompt"
REMIND_MAX_AGE = 30 * 24 * 3600  # don't nag about notes older than a month
# Pop-up lint. LaTeX: $$, \( or \[ delimiters; a $...$ pair holding \ ^ _ { } or starting with a letter
# (money starts with a digit, so "$40,000 and $50,000" passes); or a \command (not a C:\path).
POPUP_LATEX = re.compile(
    r"\$\$|\\[(\[]|\$(?:[A-Za-z\\][^$\n]*?|[^$\n]*?[\\^_{}][^$\n]*?)\$|(?<![A-Za-z:\\])\\[A-Za-z]{2,}"
)
# Pointers at text the pop-up hides: "the table above", "the above data", "shown above".
REFERENT = (r"(?:tables?|figures?|graphs?|charts?|plots?|diagrams?|images?|pictures?|data|values|numbers|list|"
            r"equations?|expressions?|statements?|information|working|sketch|examples?|results?|problem|passage)")
POPUP_ABOVE = re.compile(
    rf"\b(?:the|this|that|these|those)\s+(?:[\w-]+\s+){{0,3}}{REFERENT}\s+above\b"
    r"|\bthe\s+above\b|\b(?:shown|given|listed|written|stated)\s+above\b",
    re.I,
)
# App housekeeping commands (not skill invocations like "/study chem") and interrupt markers.
NOISE_PROMPT = re.compile(
    r"^/(?:model|clear|compact|config|context|cost|effort|fast|help|login|logout|mcp|memory|"
    r"permissions|resume|status|usage|rewind|exit)(?:\s|$)|^\[Request interrupted"
)
NOISE_CLAUDE = re.compile(r"^(?:API Error|No response requested\.)")


class OutOfTime(Exception):
    pass


def check_time() -> None:
    if time.monotonic() - STARTED > TIME_BUDGET:
        raise OutOfTime()


def norm(label: str) -> str:
    """Compare labels case-insensitively and with straight apostrophes."""
    return str(label).replace("’", "'").replace("‘", "'").strip().lower()


# ---------------------------------------------------------------- state ----

def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _safe_id(session_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(session_id))[:120] or "unknown"


def link_file(session_id: str) -> Path:
    return LINKS / f"{_safe_id(session_id)}.json"


def resolve_note(arg: str) -> Path:
    p = Path(arg)
    if not p.is_absolute():
        p = VAULT / p
    p = p.resolve()
    try:
        rel = p.relative_to(VAULT)
    except ValueError:
        sys.exit(f"Note must be inside the vault: {p}")
    parts = rel.parts
    if len(parts) != 4 or parts[0] != "courses" or parts[2] != "sessions" or p.suffix.lower() != ".md":
        sys.exit(f"Lesson notes live in courses/<course>/sessions/<name>.md, not {rel.as_posix()}")
    return p


MARKER_LINE = re.compile(r"(?m)^%% lesson-log[^\r\n]*")


def read_raw(path: Path) -> str:
    """Read without newline translation, so the part above the marker round-trips byte for byte."""
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write_raw(path: Path, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def body_below_marker(text: str) -> str | None:
    m = MARKER_LINE.search(text)
    if m is None:
        return None
    return text[m.end():].strip()


# ------------------------------------------------------------- commands ----

def cmd_link(note_arg: str) -> None:
    note = resolve_note(note_arg)
    if not note.is_file():
        sys.exit(f"Create the note first (from templates/session.md): {note}")
    text = read_raw(note)
    below = body_below_marker(text)
    if below:
        sys.exit("That note already holds a lesson. Start a new note (e.g. add ' (2)' to the name) "
                 "so the earlier lesson isn't overwritten.")
    if below is None:
        nl = "\r\n" if "\r\n" in text else "\n"
        sep = nl if text.endswith("\n") else nl + nl
        write_raw(note, text + sep + MARKER + nl)
    nonce = secrets.token_hex(6)
    rel = note.relative_to(VAULT).as_posix()
    _write_json(PENDING, {"note": rel, "created": time.time(), "nonce": nonce})
    print(f"Lesson log linked: {rel} [{nonce}]")


def cmd_unlink(note_arg: str) -> None:
    note = resolve_note(note_arg).relative_to(VAULT).as_posix()
    removed = 0
    if LINKS.is_dir():
        for f in LINKS.glob("*.json"):
            data = _read_json(f)
            if data and data.get("note") == note:
                f.unlink()
                removed += 1
    print(f"Unlinked {note} from {removed} session(s).")


def is_link_command(command: str) -> bool:
    """True if the shell command runs `lesson_log.py link ...` (Bash or PowerShell syntax)."""
    for posix in (True, False):
        try:
            argv = [a.strip("'\"") for a in shlex.split(command, posix=posix)]
        except ValueError:
            continue
        for i, arg in enumerate(argv[:-1]):
            if arg.replace("\\", "/").endswith("lesson_log.py") and argv[i + 1] == "link":
                return True
    return False


def claim_pending(session_id: str, data: dict) -> bool:
    """Bind the pending link to this session if this Bash call is the one that created it."""
    pending = _read_json(PENDING)
    if not pending:
        return False
    try:
        age = time.time() - float(pending.get("created", 0))
    except (TypeError, ValueError):
        age = PENDING_MAX_AGE + 1
    if age > PENDING_MAX_AGE:
        PENDING.unlink(missing_ok=True)
        return False
    tool_input = data.get("tool_input")
    command = str(tool_input.get("command", "")) if isinstance(tool_input, dict) else ""
    if not is_link_command(command):
        return False
    nonce = str(pending.get("nonce", ""))
    response = data.get("tool_response")
    output = response if isinstance(response, str) else json.dumps(response)
    if not nonce or f"[{nonce}]" not in output:
        return False
    _write_json(link_file(session_id), {
        "note": pending["note"],
        "transcript_path": data.get("transcript_path"),
        "start_tool_use_id": data.get("tool_use_id"),
        "linked_at": time.time(),
    })
    PENDING.unlink(missing_ok=True)
    return True


# ----------------------------------------------------------- transcript ----

def read_transcript(path: str | None) -> list[dict]:
    if not path:
        return []
    entries, seen = [], set()
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f):
                if n % 200 == 0:
                    check_time()
                # Cheap prefilter: most lines (api blobs, snapshots) are neither.
                if not ENTRY_TYPE.search(line):
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict) or e.get("type") not in ("user", "assistant"):
                    continue
                if e.get("isSidechain") or e.get("isCompactSummary"):
                    continue
                uid = e.get("uuid")
                if uid:
                    if uid in seen:
                        continue
                    seen.add(uid)
                entries.append(e)
    except OSError:
        return []
    return entries


def clean_user_text(content) -> str:
    if isinstance(content, list):
        parts = []
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            elif block.get("type") == "image":
                parts.append("_(image attached)_")
        text = "\n".join(parts)
    else:
        text = str(content or "")
    m = re.search(r"<command-name>\s*(.*?)\s*</command-name>", text, re.S)
    if m:
        args = re.search(r"<command-args>(.*?)</command-args>", text, re.S)
        return (m.group(1) + (" " + args.group(1).strip() if args and args.group(1).strip() else "")).strip()
    text = TAG_BLOCKS.sub("", text)
    text = ANY_TAG.sub("", text) if text.lstrip().startswith("<") else text
    text = text.strip()
    if text.startswith("Caveat: The messages below were generated"):
        return ""
    return text


def has_tool_result(content) -> bool:
    return isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content)


def is_prompt(entry: dict) -> bool:
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    return not has_tool_result(content) and bool(clean_user_text(content))


def entry_time(entry: dict) -> float | None:
    ts = entry.get("timestamp")
    if not isinstance(ts, str):
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def find_start(entries: list[dict], link: dict) -> int:
    """Index of the user prompt that preceded the link command."""
    tool_use_id = link.get("start_tool_use_id")
    target = None
    for i, e in enumerate(entries):
        if e.get("type") != "assistant":
            continue
        for b in (e.get("message") or {}).get("content") or []:
            if not isinstance(b, dict) or b.get("type") != "tool_use":
                continue
            if tool_use_id and b.get("id") == tool_use_id:
                target = i
            elif not tool_use_id and is_link_command(str((b.get("input") or {}).get("command", ""))):
                target = i
    if target is None:
        # Fall back to the last prompt sent before the link was made.
        linked_at = link.get("linked_at")
        if isinstance(linked_at, (int, float)):
            for i in range(len(entries) - 1, -1, -1):
                t = entry_time(entries[i])
                if is_prompt(entries[i]) and t is not None and t <= linked_at:
                    return i
        return 0
    for i in range(target, -1, -1):
        if is_prompt(entries[i]):
            return i
    return 0


def tool_result_text(block: dict) -> str:
    c = block.get("content")
    if isinstance(c, list):
        return "\n".join(str(x.get("text", "")) for x in c if isinstance(x, dict))
    return str(c or "")


def build_blocks(entries: list[dict], start: int) -> list[tuple]:
    blocks: list[tuple] = []
    asked: set = set()
    claude_buf: list[str] = []

    def flush():
        if claude_buf:
            blocks.append(("claude", "\n\n".join(claude_buf)))
            claude_buf.clear()

    for e in entries[start:]:
        content = (e.get("message") or {}).get("content")
        if e.get("type") == "user":
            if has_tool_result(content):
                for b in content:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in asked:
                        flush()
                        result = e.get("toolUseResult")
                        if b.get("is_error") or not isinstance(result, dict):
                            result = {"dismissed": True, "text": tool_result_text(b)}
                        blocks.append(("answer", b["tool_use_id"], result))
                continue
            if e.get("isMeta"):
                continue
            text = clean_user_text(content)
            if text and not NOISE_PROMPT.match(text):
                flush()
                blocks.append(("you", text))
        else:
            for b in content or []:
                if not isinstance(b, dict):
                    continue
                text = str(b.get("text", "")).strip() if b.get("type") == "text" else ""
                if text and not NOISE_CLAUDE.match(text):
                    claude_buf.append(text)
                elif b.get("type") == "tool_use" and b.get("name") == "AskUserQuestion":
                    flush()
                    asked.add(b.get("id"))
                    blocks.append(("question", b.get("id"), b.get("input") or {}))
    flush()
    return blocks


def same_question(block: tuple, qid, qinput) -> bool:
    return block[0] == "question" and ((qid is not None and block[1] == qid) or block[2] == qinput)


def add_extras(blocks: list[tuple], extra: dict) -> list[tuple]:
    if "prompt" in extra:
        text = clean_user_text(extra["prompt"])
        # Only skip it if the transcript already ends with this very prompt.
        if text and not NOISE_PROMPT.match(text) and not (blocks and blocks[-1][0] == "you" and blocks[-1][1] == text):
            blocks.append(("you", text))
    if "question" in extra:
        qid, qinput = extra["question"]
        if not any(same_question(b, qid, qinput) for b in blocks):
            blocks.append(("question", qid, qinput))
    if "answer" in extra:
        qid, qinput, result = extra["answer"]
        if not any(b[0] == "answer" and b[1] == qid for b in blocks):
            if not any(same_question(b, qid, qinput) for b in blocks):
                blocks.append(("question", qid, qinput))
            pos = max(i for i, b in enumerate(blocks) if same_question(b, qid, qinput))
            blocks.insert(pos + 1, ("answer", qid, result if isinstance(result, dict) else {"text": str(result)}))
    return blocks


# -------------------------------------------------------------- grading ----

def quiz_keys(qinput: dict) -> list[list[str]] | None:
    """Per-question answer keys from metadata.source ("quiz|B", "quiz|B||A;;C")."""
    meta = (qinput or {}).get("metadata") if isinstance(qinput, dict) else None
    source = str((meta or {}).get("source", "")) if isinstance(meta, dict) else ""
    if not source.lower().startswith(QUIZ_PREFIX):
        return None
    body = source[len(QUIZ_PREFIX):]
    keys = [[k.strip() for k in part.split(";;") if k.strip()] for part in body.split("||")]
    return keys if any(keys) else None


def split_choices(given, labels: list[str]) -> list[str]:
    if isinstance(given, list):
        return [str(x) for x in given]
    if given is None:
        return []
    text = str(given)
    normed = {norm(l) for l in labels}
    if norm(text) not in normed and "," in text:
        parts = [p.strip() for p in text.split(",")]
        if parts and all(norm(p) in normed for p in parts):
            return parts
    return [text]


def grade(qinput: dict, result: dict) -> list[dict]:
    """One grade per question: status in correct|incorrect|dontknow|free|skipped|ungraded."""
    qinput = qinput if isinstance(qinput, dict) else {}
    result = result if isinstance(result, dict) else {}
    questions = qinput.get("questions") or result.get("questions") or []
    answers = result.get("answers") or qinput.get("answers") or {}
    annotations = result.get("annotations") or qinput.get("annotations") or {}
    if not isinstance(answers, dict):
        answers = {}
    if not isinstance(annotations, dict):
        annotations = {}
    keys = quiz_keys(qinput)
    grades = []
    for n, q in enumerate(questions):
        if not isinstance(q, dict):
            continue
        text = str(q.get("question", ""))
        options = [o for o in (q.get("options") or []) if isinstance(o, dict)]
        labels = [str(o.get("label", "")) for o in options]
        chosen = split_choices(answers.get(text), labels)
        note = ""
        ann = annotations.get(text)
        if isinstance(ann, dict):
            note = str(ann.get("notes") or "").strip()
        key = keys[n] if keys and n < len(keys) and keys[n] else None
        g = {"question": text, "chosen": chosen, "key": key, "note": note, "options": options}
        normed_labels = {norm(l) for l in labels}
        if result.get("dismissed") or not chosen or chosen == ["[No preference]"]:
            g["status"] = "skipped"
        elif any(norm(c) == DONT_KNOW for c in chosen):
            g["status"] = "dontknow"
        elif key is None:
            g["status"] = "ungraded"
        elif not all(norm(c) in normed_labels for c in chosen):
            g["status"] = "free"
        else:
            g["status"] = "correct" if sorted(map(norm, chosen)) == sorted(map(norm, key)) else "incorrect"
        grades.append(g)
    return grades


def describe(label: str, options: list[dict]) -> str:
    for o in options:
        if norm(o.get("label", "")) == norm(label):
            desc = str(o.get("description") or "").strip()
            shown = str(o.get("label", label))
            if desc and len(shown) <= 2:
                return f"**{shown}.** {desc}"
            return f"**{shown}**" + (f": {desc}" if desc else "")
    return label


# ------------------------------------------------------------ rendering ----

def safe(text: str) -> str:
    """Keep Claude's or her text from opening an Obsidian comment (%%)."""
    return str(text).replace("%%", "%​%")


def quote(text: str) -> list[str]:
    return [("> " + line) if line.strip() else ">" for line in safe(text).splitlines()]


def render_question(qinput: dict) -> str:
    out = []
    is_quiz = quiz_keys(qinput) is not None
    for q in (qinput or {}).get("questions") or []:
        if not isinstance(q, dict):
            continue
        header = str(q.get("header") or ("Check" if is_quiz else "Question"))
        lines = [f"> [!question] {safe(header)}"]
        lines += quote(str(q.get("question", "")))
        options = [o for o in (q.get("options") or []) if isinstance(o, dict)]
        if options:
            lines.append(">")
            for o in options:
                label = str(o.get("label", ""))
                desc = safe(str(o.get("description") or "").strip())
                if norm(label) == DONT_KNOW:
                    lines.append(f"> **{safe(label)}**")
                elif is_quiz and len(label) <= 2:
                    lines.append(f"> **{safe(label)}.** {desc}")
                else:
                    lines.append(f"> - **{safe(label)}**" + (f": {desc}" if desc else ""))
        out.append("\n".join(lines))
    return "\n\n".join(out)


def render_answer(qinput: dict, result: dict) -> str:
    result = result if isinstance(result, dict) else {}
    if result.get("dismissed"):
        return "> [!warning] Question dismissed"
    if "answers" not in result and "text" in result:
        return "\n".join(["> [!example] Your answer"] + quote(result["text"]))
    out = []
    for g in grade(qinput, result):
        opts = g["options"]
        chosen = ", ".join(describe(c, opts) for c in g["chosen"]) if g["chosen"] else ""
        key = ", ".join(describe(k, opts) for k in (g["key"] or []))
        s = g["status"]
        if s == "correct":
            lines = ["> [!success] Correct ✓"] + quote(f"You chose {chosen}")
        elif s == "incorrect":
            lines = ["> [!failure] Not quite ✗"] + quote(f"You chose {chosen}") + quote(f"Answer: {key}")
        elif s == "dontknow":
            lines = ["> [!question] You didn't know"] + (quote(f"Answer: {key}") if key else [])
        elif s == "skipped":
            lines = ["> [!warning] Skipped"]
        elif s == "free":
            lines = ["> [!example] Your answer (Claude grades it below)"] + quote(", ".join(g["chosen"]))
        else:
            lines = ["> [!example] You answered"] + quote(", ".join(g["chosen"]))
        if g["note"]:
            lines.append(">")
            lines += quote("Your note: " + g["note"])
        out.append("\n".join(lines))
    return "\n\n".join(out)


def render_blocks(blocks: list[tuple]) -> str:
    questions = {b[1]: b[2] for b in blocks if b[0] == "question"}
    parts = []
    for b in blocks:
        if b[0] == "you":
            parts.append("\n".join(["> [!quote] You"] + quote(b[1])))
        elif b[0] == "claude":
            parts.append(safe(b[1]))
        elif b[0] == "question":
            parts.append(render_question(b[2]))
        elif b[0] == "answer":
            parts.append(render_answer(questions.get(b[1], {}), b[2]))
    return "\n\n".join(p for p in parts if p.strip())


def write_note(note: Path, body: str) -> None:
    text = read_raw(note) if note.exists() else ""
    nl = "\r\n" if "\r\n" in text else "\n"
    m = MARKER_LINE.search(text)
    # Everything up to the end of the marker line is kept exactly as it is.
    head = text[: m.end()] if m else (text.rstrip("\r\n") + nl + nl + MARKER)
    new = head + nl + nl + body.rstrip("\n").replace("\n", nl) + nl
    if new == text:
        return
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = STATE / f"note-{os.getpid()}-{secrets.token_hex(3)}.tmp"
    write_raw(tmp, new)
    try:
        for attempt in range(5):
            try:
                os.replace(tmp, note)
                return
            except PermissionError:  # Windows: another program has the file open
                time.sleep(0.1 * (attempt + 1))
        raise PermissionError(f"could not replace {note} after 5 tries")
    finally:
        tmp.unlink(missing_ok=True)


def render_link(link: dict, transcript_path: str | None, extra: dict) -> None:
    note = VAULT / str(link.get("note", ""))
    if not note.is_file():
        return
    entries = read_transcript(transcript_path or link.get("transcript_path"))
    start = find_start(entries, link)
    blocks = add_extras(build_blocks(entries, start), extra)
    body = render_blocks(blocks)
    check_time()  # out of time: skip the write rather than half-render
    write_note(note, body)


def grade_context(qinput: dict, result) -> str | None:
    if quiz_keys(qinput) is None or not isinstance(result, dict):
        return None
    notes = []
    for g in grade(qinput, result):
        key = ", ".join(g["key"] or [])
        if g["status"] in ("correct", "incorrect"):
            notes.append(f"{g['status'].upper()}: she chose {', '.join(g['chosen'])}; the key is {key}.")
        elif g["status"] == "dontknow":
            notes.append(f"I DON'T KNOW: she chose not to guess; the key is {key}.")
        elif g["status"] == "free":
            notes.append(f"FREE TEXT (grade it yourself against the key {key}): {', '.join(g['chosen'])}")
        elif g["status"] == "skipped":
            notes.append("SKIPPED: she dismissed the question.")
        if g["note"]:
            notes.append(f"Her note: {g['note']}")
    if not notes:
        return None
    return "Lesson log graded the quiz. " + " ".join(notes) + " Respond to this grade; don't re-grade it."


def popup_problems(tool_input: dict) -> list[str]:
    """Why a quiz pop-up would read badly: LaTeX it can't render, or a pointer to text it hides."""
    texts = []
    for q in tool_input.get("questions") or []:
        if not isinstance(q, dict):
            continue
        texts += [str(q.get("question", "")), str(q.get("header", ""))]
        for o in q.get("options") or []:
            if isinstance(o, dict):
                texts += [str(o.get("label", "")), str(o.get("description", ""))]
    problems = []
    latex = sorted({m.group(0) for t in texts for m in POPUP_LATEX.finditer(t)})
    if latex:
        problems.append("it contains LaTeX the pop-up shows as raw code (" + ", ".join(latex[:4]) +
                        "). Write the math in plain Unicode: CO₂, x², 1.8 × 10⁻¹⁰, ΔG° < 0, ⇌, √, π")
    above = sorted({m.group(0) for t in texts for m in POPUP_ABOVE.finditer(t)})
    if above:
        problems.append("it points at something " + repr(above[0]) + ", but the pop-up covers the chat while "
                        "it's open. Put the data the question needs inside the question itself")
    return problems


def transcript_find(path: str | None, needles: list[str]) -> set[str] | None:
    """Which of the needles occur in the transcript file (one chunked pass). None if it couldn't be read."""
    wanted = {n: n.encode("utf-8") for n in needles if n}
    found: set[str] = set()
    if not wanted:
        return found
    if not path:
        return None
    keep = max(len(b) for b in wanted.values())
    tail = b""
    try:
        with open(path, "rb") as f:
            while len(found) < len(wanted):
                check_time()
                chunk = f.read(1 << 20)
                if not chunk:
                    break
                window = tail + chunk
                found.update(n for n, b in wanted.items() if n not in found and b in window)
                tail = window[-keep:]
    except (OSError, OutOfTime):
        return None
    return found


def recently_written(path, now: float, window: float) -> bool:
    try:
        return now - Path(str(path)).stat().st_mtime < window
    except (OSError, TypeError, ValueError):
        return False


def first_prompt_checks(session_id: str, data: dict) -> tuple[dict | None, str | None]:
    """Once per unlinked session: re-link a resumed session, else list notes left unclosed."""
    marker = SEEN / f"{_safe_id(session_id)}.done"
    if marker.exists() or not LINKS.is_dir():
        return None, None
    transcript = data.get("transcript_path")
    now = time.time()
    open_links: list[tuple[Path, dict]] = []
    for f in sorted(LINKS.glob("*.json")):
        link = _read_json(f)
        if link and isinstance(link.get("note"), str) and link["note"]:
            open_links.append((f, link))
    # A resumed session carries the old history, including the tool call that made the link.
    # Never take a link from a session whose transcript is still being written (a second window).
    candidates = [(f, link) for f, link in open_links
                  if isinstance(link.get("start_tool_use_id"), str)
                  and (VAULT / link["note"]).is_file()
                  and str(link.get("transcript_path") or "") != str(transcript or "")
                  and not recently_written(link.get("transcript_path"), now, LIVE_WINDOW)]
    found = transcript_find(transcript, [str(l["start_tool_use_id"]) for _, l in candidates])
    if found is None:
        return None, None  # couldn't read the transcript: try again on the next prompt
    _write_json(marker, {"at": now})
    for f, link in candidates:
        if str(link["start_tool_use_id"]) in found:
            moved = dict(link, transcript_path=transcript, resumed_at=now)
            _write_json(link_file(session_id), moved)
            try:
                f.unlink(missing_ok=True)
            except OSError:
                log_error(f"could not remove old link {f.name} after resume")
            return moved, None
    notes, listed = [], set()
    for _, link in open_links:
        note = VAULT / str(link["note"])
        if link["note"] in listed or not note.is_file():
            continue
        try:
            age = now - note.stat().st_mtime
        except OSError:
            continue
        if not REMIND_MIN_AGE <= age <= REMIND_MAX_AGE:
            continue  # too fresh (probably open in another window) or too old to matter
        listed.add(link["note"])
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(now - age))
        notes.append(f"{link['note']} (last updated {when})")
    if not notes:
        return None, None
    ctx = ("Study vault: these lesson notes were never closed, so their summary, mistakes.md lines and "
           "concept notes may be missing: " + "; ".join(notes) + ". Only if this request is a study session "
           "(not Upwork or other work in this folder): first ask Navy (one plain AskUserQuestion) whether "
           "to finish the write-up for those notes (SKILL.md section 7, steps 1-6, from the note's lesson "
           "log) before starting. If she says no, leave them. Otherwise ignore this.")
    return None, ctx


def last_activity_before(path, cutoff: float) -> float | None:
    """Newest user/assistant timestamp older than cutoff, from the transcript's last 4 MB (skips the current prompt)."""
    if not path:
        return None
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - (4 << 20)))
            tail = f.read().decode("utf-8", errors="replace")
    except OSError:
        return None
    newest = None
    for line in tail.splitlines():
        if not ENTRY_TYPE.search(line):
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        t = entry_time(e)
        if t is not None and t < cutoff and (newest is None or t > newest):
            newest = t
    return newest


def resume_context(session_id: str, data: dict, now: float) -> str | None:
    """A long gap since the last prompt (a resumed or idle conversation) means the study rules it loaded
    may be stale. Say so, so Claude reloads the skill and starts a fresh note for a new day."""
    marker = LAST_PROMPT / f"{_safe_id(session_id)}.json"
    prev = _read_json(marker)
    _write_json(marker, {"at": now})
    if prev and isinstance(prev.get("at"), (int, float)):
        gap = now - prev["at"]
    else:
        # No record for this session id: a resumed conversation copies its history into a new id.
        # Measure from the last activity before this prompt (anything in the last 2 minutes is this prompt).
        last = last_activity_before(data.get("transcript_path"), now - 120)
        gap = now - last if last is not None else 0
    if gap < RESUME_GAP:
        return None
    since = f"{gap / 86400:.0f} day(s)" if gap >= 2 * 86400 else f"{gap / 3600:.0f} hours"
    return ("Study vault: this conversation picked up again after about " + since + " (resumed or left idle). "
            "The study rules may have changed since they were loaded into it. Only if this is a study session: "
            "before the next teaching step, invoke the `study` skill again (Skill tool) and follow its current "
            "SKILL.md and references (quizzes.md, teaching.md, visuals.md), not the copies earlier in this "
            "conversation. If a lesson note is linked and its date isn't today, close it (SKILL.md section 7) "
            "and open a new note for today. If course.md shows an assessment between that note's date and "
            "today, ask once how it went and record the result in course.md.")


def emit(event: str, **fields) -> None:
    try:
        sys.stdout.write(json.dumps({"hookSpecificOutput": dict(hookEventName=event, **fields)}))
        sys.stdout.flush()
    except OSError:
        pass


def cmd_hook() -> None:
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except ValueError:
        return
    if not isinstance(data, dict):
        return
    event = data.get("hook_event_name")
    session_id = data.get("session_id")
    tool = data.get("tool_name")
    if event == "PreToolUse" and tool == "AskUserQuestion" and isinstance(data.get("tool_input"), dict):
        problems = popup_problems(data["tool_input"])
        if problems:
            emit("PreToolUse", permissionDecision="deny",
                 permissionDecisionReason="Rewrite this pop-up and ask again: " + "; and ".join(problems) + ".")
            return
    if not session_id:
        return
    claimed = False
    if event == "PostToolUse" and tool in ("Bash", "PowerShell"):
        claimed = claim_pending(session_id, data)
        if not claimed:
            return  # other shell calls don't change what the note shows
    link = _read_json(link_file(session_id))
    if event == "UserPromptSubmit":
        notes = []
        try:
            notes.append(resume_context(session_id, data, time.time()))
        except Exception:
            log_error()
        if not link:
            try:
                link, ctx = first_prompt_checks(session_id, data)
                notes.append(ctx)
            except Exception:
                log_error()
                link = None
        notes = [n for n in notes if n]
        if notes:
            emit("UserPromptSubmit", additionalContext="\n\n".join(notes))
    if not link:
        return
    extra: dict = {}
    qinput, result = None, None
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}
    if event == "UserPromptSubmit":
        extra["prompt"] = str(data.get("prompt") or "")
    elif event == "PreToolUse" and tool == "AskUserQuestion":
        extra["question"] = (data.get("tool_use_id"), tool_input)
    elif event == "PostToolUse" and tool == "AskUserQuestion":
        qinput = tool_input
        result = data.get("tool_response")
        if isinstance(result, str):
            try:
                result = json.loads(result)
            except ValueError:
                result = {"text": result}
        extra["answer"] = (data.get("tool_use_id"), qinput, result)

    try:
        render_link(link, data.get("transcript_path"), extra)
    except OutOfTime:
        log_error("render skipped: over the time budget")
    except Exception:
        log_error()

    if qinput is not None:
        try:
            ctx = grade_context(qinput, result)
        except Exception:
            log_error()
            ctx = None
        if ctx:
            emit("PostToolUse", additionalContext=ctx)


def log_error(message: str | None = None) -> None:
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        with ERRORS.open("a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + (message or traceback.format_exc()) + "\n")
    except OSError:
        pass


def main(argv: list[str]) -> None:
    if len(argv) >= 1 and argv[0] == "hook":
        try:
            cmd_hook()
        except Exception:
            log_error()
        try:
            sys.stdout.flush()
        except OSError:
            pass
        os._exit(0)  # never let shutdown errors turn into a non-zero hook exit
    if len(argv) == 2 and argv[0] == "link":
        cmd_link(argv[1])
    elif len(argv) == 2 and argv[0] == "unlink":
        cmd_unlink(argv[1])
    elif len(argv) == 2 and argv[0] == "render":
        link = _read_json(link_file(argv[1]))
        if not link:
            sys.exit(f"No link for session {argv[1]}")
        render_link(link, None, {})
        print(f"Rendered {link['note']}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
