"""Tests for Agent Procedural Skill Miner."""
import unittest
from agent_procedural_skill_miner.core import ToolInvocation, Trajectory, mine_skills


class TestProceduralSkillMiner(unittest.TestCase):
    def test_mines_parameterized_workflow_and_ignores_failures(self):
        trajs = [
            Trajectory("e1", True, [
                ToolInvocation("read_file", {"path": "a.py"}),
                ToolInvocation("run_pytest", {"mode": "fast", "file": "test_a.py"}),
            ]),
            Trajectory("e2", True, [
                ToolInvocation("read_file", {"path": "b.py"}),
                ToolInvocation("run_pytest", {"mode": "fast", "file": "test_b.py"}),
            ]),
            Trajectory("e3", False, [
                ToolInvocation("rm_rf", {}),
                ToolInvocation("panic", {}),
            ]),
        ]
        skills = mine_skills(trajs, min_support=2, min_length=2)
        self.assertEqual(len(skills), 1)
        rendered = skills[0].render_skill_md()
        self.assertIn("name: wf-read-file-run-pytest", rendered)
        self.assertIn("mode='fast'", rendered)
        self.assertIn("{step1_path}", rendered)
        self.assertNotIn("rm_rf", rendered)

    def test_subsumes_redundant_shorter_subsequence(self):
        steps = [ToolInvocation("a"), ToolInvocation("b"), ToolInvocation("c")]
        trajs = [Trajectory("1", True, steps), Trajectory("2", True, steps)]
        skills = mine_skills(trajs, min_support=2, min_length=2, max_length=3)
        self.assertEqual(len(skills), 1)
        self.assertEqual([s.tool_name for s in skills[0].steps], ["a", "b", "c"])

    def test_no_matching_motifs_returns_empty(self):
        trajs = [Trajectory("1", True, [ToolInvocation("only_once")])]
        self.assertEqual(mine_skills(trajs, min_support=2, min_length=2), [])

    def test_invalid_thresholds_raise(self):
        with self.assertRaises(ValueError):
            mine_skills([], min_support=0)
        with self.assertRaises(ValueError):
            mine_skills([], min_length=4, max_length=2)
