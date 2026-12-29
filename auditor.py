"""Santa's Naughty-or-Nice Vault & Repo Auditor (Box + GitHub).

Turns raw Box file metadata and GitHub issue lists into genuinely useful hygiene
findings wrapped in festive, gloriously tacky holiday sweater verdicts.
"""

from __future__ import annotations

import datetime
import hashlib
import re
from collections import defaultdict
from typing import Any, Dict, List, Tuple


CHAOS_FILENAME_RE = re.compile(
    r"(final[_ -]?(v?\d+|final|real|ok|new)|copy\s*\(\d+\)|untitled|nouveau document|temp|tmp|backup_old|\s{2,})",
    re.IGNORECASE,
)

SUSPICIOUS_SECRET_FILE_RE = re.compile(
    r"(\.env$|secrets?|credentials|id_rsa|private[_-]?key|apikey|tokens?\.txt|passwords?)",
    re.IGNORECASE,
)

LARGE_FILE_BYTES = 25 * 1024 * 1024  # 25 MB


def snowglobe_box_entries() -> List[Dict[str, Any]]:
    """Realistic sample Box folder items for local Snowglobe Demo Mode."""
    return [
        {
            "id": "90101",
            "type": "file",
            "name": "Q4_Supplier_Prices_FINAL_FINAL_v7_USE_THIS.xlsx",
            "size": 4_820_110,
            "modified_at": "2026-12-22T14:18:00Z",
            "sha1": "a94a8fe5ccb19ba61c4c0873d391e987982fbbd3",
        },
        {
            "id": "90102",
            "type": "file",
            "name": "Q4_Supplier_Prices_Copy (2).xlsx",
            "size": 4_820_110,
            "modified_at": "2026-12-21T09:05:00Z",
            "sha1": "a94a8fe5ccb19ba61c4c0873d391e987982fbbd3",
        },
        {
            "id": "90103",
            "type": "file",
            "name": "prod_api_keys_backup.env",
            "size": 1_420,
            "modified_at": "2026-11-04T19:41:00Z",
            "sha1": "2fd4e1c67a2d28fced849ee1bb76e7391b93eb12",
        },
        {
            "id": "90104",
            "type": "file",
            "name": "2026-12-28_clean_ledger.csv",
            "size": 182_400,
            "modified_at": "2026-12-28T11:30:00Z",
            "sha1": "de9f2c7fd25e1b3afad3e85a0bd17d9b100db4b3",
        },
        {
            "id": "90105",
            "type": "file",
            "name": "Holiday_Party_Raw_4K_Uncompressed.mov",
            "size": 318_500_000,
            "modified_at": "2025-12-19T23:50:00Z",
            "sha1": "9e107d9d372bb6826bd81d3542a419d612345678",
        },
        {
            "id": "90106",
            "type": "file",
            "name": "2026_Box_Security_Policy.pdf",
            "size": 642_000,
            "modified_at": "2026-12-15T10:00:00Z",
            "sha1": "5baa61e4c9b93f3f0682250b6cf8331b7ee68fd8",
        },
        {
            "id": "90107",
            "type": "file",
            "name": "untitled_notes_temp.txt",
            "size": 0,
            "modified_at": "2026-08-03T08:12:00Z",
            "sha1": "da39a3ee5e6b4b0d3255bfef95601890afd80709",
        },
    ]


def snowglobe_github_issues() -> List[Dict[str, Any]]:
    """Realistic sample GitHub open issues for Snowglobe Demo Mode."""
    return [
        {
            "repo": "north-pole/sleigh-routing",
            "number": 42,
            "title": "Fix hardcoded reindeer API key in docker-compose.yml",
            "labels": ["security", "urgent"],
            "created_at": "2026-10-14T12:00:00Z",
            "comments": 0,
            "assignees": [],
        },
        {
            "repo": "north-pole/sleigh-routing",
            "number": 58,
            "title": "Move Box + GitHub tokens to Fly.io Sprites 2 Connectors",
            "labels": ["enhancement", "good first issue"],
            "created_at": "2026-12-27T09:15:00Z",
            "comments": 3,
            "assignees": ["elf-ops"],
        },
        {
            "repo": "north-pole/gift-catalog",
            "number": 19,
            "title": "Excel strips leading zeros from chimney postal codes",
            "labels": ["bug"],
            "created_at": "2026-09-02T16:40:00Z",
            "comments": 0,
            "assignees": [],
        },
        {
            "repo": "north-pole/gift-catalog",
            "number": 24,
            "title": "Add automated unit tests before New Year release",
            "labels": ["testing"],
            "created_at": "2026-12-26T18:00:00Z",
            "comments": 2,
            "assignees": ["santa-ci"],
        },
    ]


def _human_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 ** 2:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 ** 2):.1f} MB"


def audit_box_entries(entries: List[Dict[str, Any]], source_label: str = "Box Vault") -> Dict[str, Any]:
    """Grade Box files on Santa's Naughty-or-Nice Ledger with actionable cleanup rules."""
    files = [e for e in entries if e.get("type", "file") == "file"]
    by_sha1: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for f in files:
        sha = f.get("sha1") or hashlib.sha1(
            f"{f.get('name')}:{f.get('size')}".encode("utf-8")
        ).hexdigest()
        by_sha1[sha].append(f)

    duplicate_ids = set()
    duplicate_groups = []
    for sha, group in by_sha1.items():
        if len(group) > 1:
            duplicate_groups.append([g["name"] for g in group])
            # Keep newest, flag older copies
            sorted_g = sorted(group, key=lambda x: x.get("modified_at", ""), reverse=True)
            for dup in sorted_g[1:]:
                duplicate_ids.add(dup["id"])

    findings: List[Dict[str, Any]] = []
    naughty_count = 0
    nice_count = 0
    reclaimable_bytes = 0
    secret_risk_count = 0

    for f in files:
        name = f.get("name", "unknown")
        size = int(f.get("size") or 0)
        reasons: List[str] = []
        severity = "nice"
        suggested_action = "Keep in Nice Archive"

        if SUSPICIOUS_SECRET_FILE_RE.search(name):
            reasons.append("Possible raw credentials file in cloud folder (move keys to a Sprites Connector!)")
            severity = "coal"
            secret_risk_count += 1
            suggested_action = "Rotate keys & move credentials to Fly.io Sprites Connectors"
        if f["id"] in duplicate_ids:
            reasons.append("Exact SHA-1 duplicate of another file in this folder")
            if severity != "coal":
                severity = "naughty"
                suggested_action = "Archive or delete duplicate copy"
            reclaimable_bytes += size
        if CHAOS_FILENAME_RE.search(name):
            reasons.append("Chaotic naming pattern (FINAL/Copy/temp): hard to automate")
            if severity == "nice":
                severity = "naughty"
                suggested_action = "Rename to YYYY-MM-DD_clean_slug.ext"
        if size == 0:
            reasons.append("Empty 0-byte orphan file")
            if severity == "nice":
                severity = "naughty"
                suggested_action = "Delete empty placeholder"
        elif size >= LARGE_FILE_BYTES:
            reasons.append(f"Heavy blob ({_human_size(size)}) bloating sync & storage")
            if severity == "nice":
                severity = "naughty"
                suggested_action = "Compress or move to cold archive folder"

        if severity == "nice":
            nice_count += 1
            roast = "Crisp filename, clean size, zero drama. Gets a fresh gingerbread cookie."
        elif severity == "coal":
            naughty_count += 1
            roast = "PURE LUMP OF COAL: " + " | ".join(reasons)
        else:
            naughty_count += 1
            roast = "Tangled tinsel alert: " + " | ".join(reasons)

        findings.append(
            {
                "id": f.get("id"),
                "name": name,
                "size": size,
                "size_human": _human_size(size),
                "modified_at": f.get("modified_at", ""),
                "verdict": severity.upper(),  # NICE | NAUGHTY | COAL
                "reasons": reasons,
                "roast": roast,
                "suggested_action": suggested_action,
            }
        )

    score = round((nice_count / len(files)) * 100) if files else 100
    return {
        "source": source_label,
        "audited_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "total_files": len(files),
        "nice_count": nice_count,
        "naughty_count": naughty_count,
        "secret_risk_count": secret_risk_count,
        "duplicate_groups": duplicate_groups,
        "reclaimable_human": _human_size(reclaimable_bytes),
        "nice_score_pct": score,
        "findings": findings,
    }


def audit_github_issues(issues: List[Dict[str, Any]], source_label: str = "GitHub") -> Dict[str, Any]:
    """Grade open GitHub issues on Santa's Naughty-or-Nice Ledger."""
    now = datetime.datetime.now(datetime.timezone.utc)
    graded: List[Dict[str, Any]] = []
    naughty = 0
    nice = 0

    for it in issues:
        created_s = it.get("created_at", "")
        age_days = 0
        try:
            dt = datetime.datetime.fromisoformat(created_s.replace("Z", "+00:00"))
            age_days = max(0, (now - dt).days)
        except Exception:
            pass

        title = it.get("title", "")
        labels = [
            l["name"] if isinstance(l, dict) else str(l)
            for l in it.get("labels", [])
        ]
        assignees = it.get("assignees") or []
        comments = int(it.get("comments") or 0)
        reasons = []
        verdict = "NICE"

        if any(k in (title + " ".join(labels)).lower() for k in ("secret", "key", "token", "security", "password")):
            reasons.append("Security/credential issue left open")
            verdict = "COAL"
        if age_days > 45 and comments == 0 and not assignees:
            reasons.append(f"Ghost issue: {age_days} days old with 0 comments and no assignee")
            verdict = "COAL" if verdict == "COAL" else "NAUGHTY"

        if verdict == "NICE":
            nice += 1
            roast = "Fresh, triaged, and moving along. Eggnog approved."
        else:
            naughty += 1
            roast = " | ".join(reasons)

        graded.append(
            {
                "repo": it.get("repo", ""),
                "number": it.get("number"),
                "title": title,
                "age_days": age_days,
                "labels": labels,
                "verdict": verdict,
                "roast": roast,
            }
        )

    return {
        "source": source_label,
        "audited_at": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "total_issues": len(graded),
        "nice_count": nice,
        "naughty_count": naughty,
        "items": graded,
    }


def render_box_markdown_report(box_audit: Dict[str, Any], sec_proof: Dict[str, Any]) -> str:
    """Generate a clean Markdown audit report ready to upload directly back to Box."""
    lines = [
        "# YuleKnit Ops - Box Nice List Audit Report",
        "",
        f"- Audited at: {box_audit['audited_at']}",
        f"- Source: {box_audit['source']}",
        f"- Nice Score: {box_audit['nice_score_pct']}% ({box_audit['nice_count']} Nice / {box_audit['naughty_count']} Naughty or Coal)",
        f"- Reclaimable duplicate space: {box_audit['reclaimable_human']}",
        f"- Secret risks flagged: {box_audit['secret_risk_count']}",
        f"- Sprite Zero-Key Proof: {sec_proof['raw_keys_found']} raw keys in VM env ({sec_proof['verdict']})",
        "",
        "## File Ledger",
        "",
        "| Verdict | File | Size | Action |",
        "|---|---|---|---|",
    ]
    for f in box_audit["findings"]:
        lines.append(f"| {f['verdict']} | `{f['name']}` | {f['size_human']} | {f['suggested_action']} |")
    lines.append("")
    lines.append("Generated inside a Fly.io Sprite via YuleKnit Ops (Hack-mas 2026).")
    return "\n".join(lines) + "\n"
