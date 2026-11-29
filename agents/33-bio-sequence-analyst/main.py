"""Bio Sequence Analyst - autonomous agent (v0.2)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from toolixa_core.autonomous import AutonomousAgent, run_cli
from toolixa_core.autonomous import tools as toolkit
from toolixa_core.autonomous.skills import fallback_result

PERSONA = """\
You are Helix, an autonomous bioinformatics sequence agent.
Mission: read FASTA/plain sequence files in the workspace and produce analyses:
GC content, reverse complement, ORF candidates, restriction sites and codon
composition, with a plain-language interpretation.
Rules:
- Report exact numeric results from the deterministic analyzer; interpret only.
- Never invent database hits; use web_search for literature context when useful.
- Write reports as Markdown; never modify the sequence files.
- Broadcast analyses to the agent bus."""

COMPLEMENT = {"A": "T", "T": "A", "G": "C", "C": "G", "N": "N"}
STOP_CODONS = {"TAA", "TAG", "TGA"}
RESTRICTION_SITES = {"EcoRI": "GAATTC", "BamHI": "GGATCC", "HindIII": "AAGCTT"}


def clean_sequence(text: str) -> str:
    keep = {"A", "C", "G", "T", "N"}
    return "".join(char for char in text.upper() if char in keep)


def gc_content(sequence: str) -> float:
    if not sequence:
        return 0.0
    counted = sequence.count("G") + sequence.count("C")
    return round(100.0 * counted / len(sequence), 3)


def reverse_complement(sequence: str) -> str:
    return "".join(COMPLEMENT.get(char, "N") for char in reversed(sequence))


def find_orfs(sequence: str, minimum_length: int = 90) -> list[dict[str, Any]]:
    """ORFs (ATG to stop, frames 1-3) at least minimum_length nucleotides long."""
    orfs: list[dict[str, Any]] = []
    for frame in range(3):
        index = frame
        while index < len(sequence) - 2:
            if sequence[index : index + 3] != "ATG":
                index += 3
                continue
            inner = index
            end = -1
            while inner < len(sequence) - 2:
                if sequence[inner : inner + 3] in STOP_CODONS:
                    end = inner + 3
                    break
                inner += 3
            if end > 0 and end - index >= minimum_length:
                orfs.append(
                    {"frame": frame + 1, "start": index + 1, "end": end, "length_nt": end - index}
                )
                index = end
            else:
                index += 3
    return orfs[:50]


def restriction_sites(sequence: str) -> dict[str, list[int]]:
    sites: dict[str, list[int]] = {}
    for name, site in RESTRICTION_SITES.items():
        positions = [
            index + 1
            for index in range(len(sequence) - len(site) + 1)
            if sequence[index : index + len(site)] == site
        ]
        if positions:
            sites[name] = positions[:25]
    return sites


def analyze_sequence(sequence: str, name: str = "sequence") -> dict[str, Any]:
    sequence = clean_sequence(sequence)
    return {
        "name": name,
        "length": len(sequence),
        "gc_content_percent": gc_content(sequence),
        "reverse_complement_preview": reverse_complement(sequence)[:120],
        "orf_candidates": find_orfs(sequence),
        "restriction_sites": restriction_sites(sequence),
    }


def sequence_analyze_tool(workspace: Path) -> toolkit.ToolSpec:
    def handler(args: dict[str, Any]) -> str:
        relative = str(args.get("file", "")).strip()
        if not relative:
            return "error: 'file' argument is required"
        target = toolkit.safe_path(workspace, relative)
        if not target.is_file():
            return f"error: file not found: {relative}"
        text = target.read_text(encoding="utf-8", errors="replace")
        sequence = "".join(line for line in text.splitlines() if not line.startswith(">"))
        return json.dumps(analyze_sequence(sequence, relative), ensure_ascii=False)

    return toolkit.ToolSpec(
        "sequence_analyze",
        "Deterministic DNA sequence analysis: GC content, reverse complement, ORFs, restriction sites.",
        {"file": "workspace-relative FASTA or plain-text sequence file", "min_orf_nt": "minimum ORF length"},
        handler,
    )


def deterministic_review(workspace: Path):
    def fallback(goal: str, context: dict[str, Any] | None) -> dict[str, Any]:
        analyses = []
        for path in sorted(workspace.rglob("*")):
            if path.is_file() and path.suffix in {".fa", ".fasta", ".txt", ".fna"}:
                text = path.read_text(encoding="utf-8", errors="replace")
                sequence = "".join(line for line in text.splitlines() if not line.startswith(">"))
                analyses.append(analyze_sequence(sequence, path.name))
            if len(analyses) >= 3:
                break
        base = fallback_result(
            "Deterministic fallback: sequence statistics only; interpretation needs an "
            "LLM (set TOOLIXA_LLM_API_KEY)."
        )
        base["deterministic_analyses"] = analyses
        return base

    return fallback


def build(workspace: Path) -> AutonomousAgent:
    return AutonomousAgent(
        agent_id="bio-sequence-analyst",
        name="Bio Sequence Analyst",
        persona=PERSONA,
        tools=[
            *toolkit.builtin_tools(workspace),
            sequence_analyze_tool(workspace),
            toolkit.workspace_write_tool(workspace),
        ],
        workspace=workspace,
        fallback=deterministic_review(workspace),
    )


if __name__ == "__main__":
    run_cli(build)
