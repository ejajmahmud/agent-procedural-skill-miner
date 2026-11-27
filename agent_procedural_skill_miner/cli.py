"""CLI for Agent Procedural Skill Miner."""
import argparse
import json
from .core import ToolInvocation, Trajectory, mine_skills


def main() -> None:
    parser = argparse.ArgumentParser(description="Mine draft SKILL.md workflows from trajectories")
    parser.add_argument("--input", required=True, help="JSON list of trajectory dicts")
    parser.add_argument("--min-support", type=int, default=2)
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as handle:
        raw = json.load(handle)
    trajs = [
        Trajectory(
            episode_id=t["episode_id"],
            succeeded=bool(t["succeeded"]),
            steps=[ToolInvocation(**s) for s in t["steps"]],
        )
        for t in raw
    ]
    skills = mine_skills(trajs, min_support=args.min_support)
    for sk in skills:
        print(sk.render_skill_md())


if __name__ == "__main__":
    main()
