"""False-positive protections for the narrow terminal-authority proof."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "re"))
from practice_presentation_review import terminal_authority_exclusion, family


def variable(name):
    return {"op": "LocalVariable", "Variable": {"Path": [name]}}


def authority(receiver=None):
    call = {"op": "FinalFunction", "StackNode": "/Script/Engine:Actor:HasAuthority", "Parameters": []}
    if receiver:
        call = {"op": "Context", "ObjectExpression": variable(receiver), "ContextExpression": call}
    return {"op": "LetBool", "VariableExpression": variable("authority"), "AssignmentExpression": call}


TAIL = [{"op": "Return", "ReturnExpression": {"op": "Nothing"}}, {"op": "EndOfScript"}]
BRANCH = {"op": "JumpIfNot", "CodeOffset": 39, "BooleanExpression": variable("authority")}
EXIT = {"op": "Jump", "CodeOffset": 97}
SINK = {"op": "CallMath", "StackNode": "SpawnNiagaraSystemWithId", "Parameters": []}
EXPORT = {"ObjectName": "SetupVisual", "ScriptBytecodeSize": 100}


class PresentationReviewTests(unittest.TestCase):
    def test_transform_family_requires_component_role_review(self):
        self.assertEqual(family({"name": "AdjustMeshScale"}, [{"kinds": ["component_transform"]}]),
                         "component_transform_state_requires_role_review")
        self.assertEqual(family({"name": "MoveCollisionAndFX"}, [{"kinds": ["component_transform", "vfx"]}]),
                         "actor_or_character_vfx_lifecycle")

    def test_proves_true_authority_terminal_path_only(self):
        result = terminal_authority_exclusion(EXPORT, [authority(), BRANCH, EXIT, SINK, *TAIL])
        self.assertEqual(result["terminalReturnOffset"], 97)
        self.assertEqual(result["exitKind"], "terminal_jump")

    def test_does_not_guess_nonterminal_jump_destination(self):
        self.assertIsNone(terminal_authority_exclusion(EXPORT, [authority(), BRANCH, {"op": "Jump", "CodeOffset": 96}, SINK, *TAIL]))

    def test_does_not_interpret_merged_graph_entry_as_function_entry(self):
        self.assertIsNone(terminal_authority_exclusion({**EXPORT, "ObjectName": "ExecuteUbergraph_SetupVisual"}, [authority(), BRANCH, EXIT, SINK, *TAIL]))

    def test_owner_authority_requires_a_traced_native_owner_getter(self):
        owner = {"op": "LetObj", "VariableExpression": variable("owner"), "AssignmentExpression": {"op": "FinalFunction", "StackNode": "/Script/Prometheus:PMPredictedActor:GetOwnerPlayerState", "Parameters": []}}
        result = terminal_authority_exclusion(EXPORT, [owner, authority("owner"), BRANCH, EXIT, SINK, *TAIL])
        self.assertEqual(result["authorityReceiver"], "owner_player_state")
        self.assertIsNone(terminal_authority_exclusion(EXPORT, [authority("unknown"), BRANCH, EXIT, SINK, *TAIL]))

    def test_only_terminal_preconditions_may_precede_authority_gate(self):
        guard = {"op": "JumpIfNot", "CodeOffset": 97, "BooleanExpression": variable("valid")}
        result = terminal_authority_exclusion(EXPORT, [guard, authority(), BRANCH, EXIT, SINK, *TAIL])
        self.assertEqual(result["earlierTerminalGuards"], [0])
        guard["CodeOffset"] = 40
        self.assertIsNone(terminal_authority_exclusion(EXPORT, [guard, authority(), BRANCH, EXIT, SINK, *TAIL]))

    def test_terminal_flow_stack_is_proved_without_other_offset_arithmetic(self):
        push = {"op": "PushExecutionFlow", "PushingAddress": 97}
        result = terminal_authority_exclusion(EXPORT, [push, authority(), BRANCH, {"op": "PopExecutionFlow"}, SINK, *TAIL])
        self.assertEqual(result["exitKind"], "terminal_flow_pop")
        push["PushingAddress"] = 85
        self.assertIsNone(terminal_authority_exclusion(EXPORT, [push, authority(), BRANCH, {"op": "PopExecutionFlow"}, SINK, *TAIL]))

    def test_earlier_visibility_is_explicitly_preserved(self):
        visibility = {"op": "VirtualFunction", "VirtualFunctionName": "SetActorHiddenInGame", "Parameters": [{"op": "False"}]}
        result = terminal_authority_exclusion(EXPORT, [visibility, authority(), BRANCH, EXIT, SINK, *TAIL])
        self.assertEqual(result["preservedEarlierCalls"], ["SetActorHiddenInGame"])

    def test_nonempty_return_value_cannot_use_three_byte_tail(self):
        tail = [{"op": "Return", "ReturnExpression": variable("result")}, {"op": "EndOfScript"}]
        self.assertIsNone(terminal_authority_exclusion(EXPORT, [authority(), BRANCH, EXIT, SINK, *tail]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
