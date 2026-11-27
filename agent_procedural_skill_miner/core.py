"""Extracts recurring tool-call workflows from trajectories into draft SKILL.md files."""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Sequence, Tuple


@dataclass
class ToolInvocation:
    tool_name: str
    args: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Trajectory:
    episode_id: str
    succeeded: bool
    steps: List[ToolInvocation]


@dataclass
class ParameterizedStep:
    tool_name: str
    arg_templates: Dict[str, str]


@dataclass
class MinedSkill:
    skill_name: str
    support: int
    steps: List[ParameterizedStep]
    parameters: List[str]

    def render_skill_md(self) -> str:
        params_line = ", ".join(f"`{{{p}}}`" for p in self.parameters) if self.parameters else "none"
        lines = [
            "---",
            f"name: {self.skill_name}",
            f"description: Automated workflow mined from {self.support} successful episodes executing {' -> '.join(s.tool_name for s in self.steps)}.",
            "---",
            f"# {self.skill_name.replace('-', ' ').title()}",
            "",
            f"Parameters: {params_line}",
            "",
            "## Steps",
        ]
        for idx, step in enumerate(self.steps, start=1):
            arg_str = ", ".join(f"{k}={v}" for k, v in sorted(step.arg_templates.items()))
            lines.append(f"{idx}. Call `{step.tool_name}({arg_str})`")
        return "\n".join(lines) + "\n"


def _slugify(parts: Sequence[str]) -> str:
    joined = "-".join(parts)
    cleaned = re.sub(r"[^a-z0-9]+", "-", joined.lower()).strip("-")
    return cleaned[:60] or "mined-workflow"


def mine_skills(
    trajectories: Sequence[Trajectory],
    min_support: int = 2,
    min_length: int = 2,
    max_length: int = 4,
) -> List[MinedSkill]:
    """Mines frequent contiguous tool-call motifs from successful trajectories."""
    if min_support < 1 or min_length < 1 or max_length < min_length:
        raise ValueError("Invalid mining thresholds")

    successful = [t for t in trajectories if t.succeeded and len(t.steps) >= min_length]
    if not successful:
        return []

    # Map signature tuple -> list of (episode_id, concrete slice)
    occurrences: Dict[Tuple[str, ...], Dict[str, List[ToolInvocation]]] = defaultdict(dict)
    for traj in successful:
        names = [s.tool_name for s in traj.steps]
        for length in range(min_length, min(max_length, len(names)) + 1):
            for start in range(0, len(names) - length + 1):
                sig = tuple(names[start : start + length])
                if traj.episode_id not in occurrences[sig]:
                    occurrences[sig][traj.episode_id] = traj.steps[start : start + length]

    candidates = [
        (sig, ep_map)
        for sig, ep_map in occurrences.items()
        if len(ep_map) >= min_support
    ]
    # Prefer longer sequences, then higher support.
    candidates.sort(key=lambda item: (len(item[0]), len(item[1]), item[0]), reverse=True)

    selected_sigs: List[Tuple[str, ...]] = []
    mined: List[MinedSkill] = []
    for sig, ep_map in candidates:
        # Skip sub-motifs fully covered by an already-selected longer motif with same/higher support.
        sig_str = "|".join(sig)
        if any(sig_str in "|".join(parent) and len(occurrences[parent]) >= len(ep_map) for parent in selected_sigs):
            continue
        selected_sigs.append(sig)

        param_steps: List[ParameterizedStep] = []
        param_names: List[str] = []
        slices = list(ep_map.values())
        for step_idx, tool_name in enumerate(sig):
            all_keys = sorted({k for sl in slices for k in sl[step_idx].args.keys()})
            templates: Dict[str, str] = {}
            for key in all_keys:
                vals = [repr(sl[step_idx].args.get(key)) for sl in slices]
                if len(set(vals)) == 1 and key in slices[0][step_idx].args:
                    templates[key] = repr(slices[0][step_idx].args[key])
                else:
                    slot = f"step{step_idx + 1}_{key}"
                    if slot not in param_names:
                        param_names.append(slot)
                    templates[key] = f"{{{slot}}}"
            param_steps.append(ParameterizedStep(tool_name=tool_name, arg_templates=templates))

        skill_name = _slugify(["wf", *sig[:3]])
        mined.append(
            MinedSkill(
                skill_name=skill_name,
                support=len(ep_map),
                steps=param_steps,
                parameters=param_names,
            )
        )
    return mined
