"""Offline audit contract tests; no shipping assets or live process required."""
import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[2] / "re/practice_presentation_audit.py"
spec = importlib.util.spec_from_file_location("practice_presentation_audit", MODULE)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def example():
    return {
        "Imports": [
            {"ObjectName": "/Script/Prometheus", "OuterIndex": 0},
            {"ObjectName": "PMGameplayStatics", "OuterIndex": -1},
            {"ObjectName": "SpawnNiagaraSystemWithId", "OuterIndex": -2},
            {"ObjectName": "/Game/Shared/Character_Base", "OuterIndex": 0},
            {"ObjectName": "Character_Base_C", "OuterIndex": -4},
        ],
        "Exports": [
            {"$type": "UAssetAPI.ExportTypes.ClassExport, UAssetAPI", "ObjectName": "C_Test_C", "SuperIndex": -5},
            {"$type": "UAssetAPI.ExportTypes.FunctionExport, UAssetAPI", "ObjectName": "ExecuteUbergraph_C_Test", "ScriptBytecode": [
                {"$type": "EX_Context", "ContextExpression": {"$type": "EX_Self"}, "ContextExpressionResult": {
                    "$type": "EX_FinalFunction", "StackNode": -3, "Parameters": [{"$type": "EX_NameConst", "Value": "TeleportPressed"}]}},
                {"$type": "EX_VirtualFunction", "VirtualFunctionName": "HasAuthority", "Parameters": []},
            ]},
            {"$type": "UAssetAPI.ExportTypes.RawExport, UAssetAPI", "ObjectName": "Default__C_Test_C", "Data": "opaque"},
        ],
    }


class PresentationAuditTests(unittest.TestCase):
    def test_nested_sink_has_exact_source_context_and_argument(self):
        row = audit.analyze_asset("OmegaStrikers/Content/Test.uasset", example())
        self.assertEqual(len(row["sinks"]), 1)
        sink = row["sinks"][0]
        self.assertEqual(sink["sourceFunction"], "ExecuteUbergraph_C_Test")
        self.assertEqual(sink["location"], "$[0].ContextExpressionResult")
        self.assertEqual(sink["opcode"], "FinalFunction")
        self.assertEqual(sink["target"], "/Script/Prometheus:PMGameplayStatics:SpawnNiagaraSystemWithId")
        self.assertEqual(sink["expression"]["Parameters"][0]["Value"], "TeleportPressed")

    def test_authority_in_merged_graph_is_not_reported_as_proven_skip(self):
        row = audit.analyze_asset("OmegaStrikers/Content/Test.uasset", example())
        self.assertEqual(row["functions"][0]["classification"], "review_gate_cooccurrence")
        self.assertEqual(row["sinks"][0]["status"], "call_site_unverified")

    def test_raw_cdo_does_not_erase_readable_function_or_disappear(self):
        row = audit.analyze_asset("OmegaStrikers/Content/Test.uasset", example())
        self.assertEqual(row["decodeStatus"], "partial_raw_exports")
        self.assertEqual(row["rawExports"], ["Default__C_Test_C"])
        self.assertEqual(len(row["functions"]), 1)

    def test_opaque_function_bytecode_is_also_a_decode_gap(self):
        data = {"Imports": [], "Exports": [{"$type": "UAssetAPI.ExportTypes.FunctionExport, UAssetAPI", "ObjectName": "Unparsed", "ScriptBytecodeSize": 84, "ScriptBytecode": None, "ScriptBytecodeRaw": "bytes"}]}
        row = audit.analyze_asset("OmegaStrikers/Content/Test.uasset", data)
        self.assertEqual(row["decodeStatus"], "partial_raw_exports")
        self.assertEqual(row["opaqueFunctions"], ["Unparsed"])

    def test_inherited_reference_survives_with_full_package(self):
        row = audit.analyze_asset("OmegaStrikers/Content/Test.uasset", example())
        self.assertEqual(row["parents"], ["/Game/Shared/Character_Base:Character_Base_C"])
        self.assertIn("/Game/Shared/Character_Base", row["references"])
        self.assertEqual(audit.asset_for(row["references"][0]), "OmegaStrikers/Content/Shared/Character_Base.uasset")

    def test_invalid_and_cyclic_indices_are_explicit(self):
        data = {"Imports": [{"ObjectName": "Bad", "OuterIndex": -1}], "Exports": []}
        self.assertIn("cyclic-reference", audit.ref(data, -1))
        self.assertIn("unresolved-reference", audit.ref(data, -6))
        self.assertIn("unresolved-reference", audit.ref(data, 1))

    def test_soft_skin_and_animation_notify_references_remain_visible(self):
        data = {"Imports": [], "Exports": [{"ObjectName": "AM_Test", "$type": "NormalExport", "Data": [
            {"Name": "Notifies", "Value": [{"Name": "Notify", "Value": 12}]},
            {"Name": "ParentSkin", "Value": {"AssetPath": {"PackageName": "/Game/Skins/SD_Parent", "AssetName": "SD_Parent_C"}}},
        ]}]}
        row = audit.analyze_asset("OmegaStrikers/Content/AM_Test.uasset", data)
        self.assertIn("/Game/Skins/SD_Parent", row["softReferences"])
        self.assertEqual({x["property"] for x in row["notifyProperties"]}, {"Notifies", "Notify"})
        self.assertEqual(row["presentationProperties"][0]["property"], "ParentSkin")

    def test_object_binding_resolves_to_import_instead_of_bare_index(self):
        data = example()
        value = {"$type": "UAssetAPI.PropertyTypes.Objects.ObjectPropertyData, UAssetAPI", "Name": "VFXSource", "Value": -3}
        self.assertEqual(audit.compact(data, value)["Value"], "/Script/Prometheus:PMGameplayStatics:SpawnNiagaraSystemWithId")

    def test_media_is_never_extracted_even_under_ability_directory(self):
        self.assertFalse(audit.eligible_reference("OmegaStrikers/Content/Prometheus/Characters/Test/Abilities/NS_Foo.uasset"))
        self.assertFalse(audit.eligible_reference("OmegaStrikers/Content/Prometheus/Characters/Test/Abilities/T_Foo.uasset"))
        self.assertTrue(audit.eligible_reference("OmegaStrikers/Content/Prometheus/Characters/Test/Abilities/GA_Foo.uasset"))

    def test_seeds_include_shared_audio_and_gameplay_not_lobby_or_unplayable(self):
        paths = {"OmegaStrikers/Content/Prometheus/" + x for x in [
            "Characters/Test/C_Test.uasset", "Characters/Test/Default/Animations/AM_Test_Attack.uasset",
            "Characters/Test/Default/Animations/Lobby/AM_Test_Lobby.uasset", "Characters/Unreleased/C_Unreleased.uasset",
            "Audio/Lib_Audio.uasset", "Blueprints/AnimationNotifies/AN_Ak.uasset",
        ]}
        actual = audit.seed_paths(paths, [{"native": "Test"}])
        self.assertEqual(len(actual), 4)
        self.assertFalse(any("Lobby" in p or "Unreleased" in p for p in actual))

    def test_character_folder_alias_is_derived_from_skin_source(self):
        character = {"native": "ShieldUser", "skin": "OmegaStrikers/Content/Prometheus/DataAssets/SkinData/Shieldz/SD_ShieldUser_Default.uasset"}
        asset = "OmegaStrikers/Content/Prometheus/Characters/Shieldz/C_Shieldz.uasset"
        self.assertIn(asset, audit.seed_paths({asset}, [character]))
        self.assertEqual(audit.character_folders(character), {"ShieldUser", "Shieldz"})

    def test_owner_lookup_alone_is_not_a_gate(self):
        self.assertFalse(audit.CHECKS.search("GetOwnerPlayerState"))
        self.assertFalse(audit.CHECKS.search("GetOwningPlayerState"))

    def test_component_transform_setters_are_candidates_with_bounded_names(self):
        for name in ("SetWorldScale3D", "SetRelativeScale3D", "K2_SetRelativeTransform",
                     "/Script/Engine:SceneComponent:K2_SetWorldLocationAndRotation",
                     "K2_AddLocalRotation", "AddWorldOffset"):
            with self.subTest(name=name):
                self.assertEqual(audit.sink_kinds(name), ["component_transform"])
        for name in ("GetWorldScale3D", "SetActorScale3D", "K2_SetActorLocation",
                     "TeleportTo", "SetWorldScale3DGameplay", "ResetRelativeTransform"):
            with self.subTest(name=name):
                self.assertNotIn("component_transform", audit.sink_kinds(name))

    def test_transform_call_keeps_source_location_and_stays_unverified(self):
        data = example()
        data["Imports"][2]["ObjectName"] = "SetWorldScale3D"
        data["Exports"][1]["ScriptBytecode"][0]["ContextExpression"] = {
            "$type": "EX_InstanceVariable", "Variable": {"Path": ["ShieldForce"]}}
        row = audit.analyze_asset("OmegaStrikers/Content/Test.uasset", data)
        self.assertEqual(row["sinks"][0]["kinds"], ["component_transform"])
        self.assertEqual(row["sinks"][0]["status"], "call_site_unverified")
        self.assertEqual(row["sinks"][0]["location"], "$[0].ContextExpressionResult")
        self.assertEqual(row["functions"][0]["classification"], "review_gate_cooccurrence")
        self.assertEqual(row["calls"][0]["sourceFunction"], "ExecuteUbergraph_C_Test")

    def test_supported_map_metadata_and_gimmicks_exclude_pure_art(self):
        root = "OmegaStrikers/Content/Prometheus/Maps/"
        self.assertTrue(audit.eligible_reference(root + "GameMap/GameMapOniVillage.umap"))
        self.assertTrue(audit.eligible_reference(root + "GameMap/GameMapPractice.umap"))
        self.assertTrue(audit.eligible_reference(root + "GameMap/LevelActors/GTV_SummerSplashBlast.uasset"))
        self.assertFalse(audit.eligible_reference(root + "GameMap/GameMapObscura.umap"))
        self.assertFalse(audit.eligible_reference(root + "EnvironmentArt/Arenas/OniVillage/BP_Arena_OniVillage_LOD0.uasset"))

    def test_umap_companion_and_reference_lookup_preserve_real_extension(self):
        path = "OmegaStrikers/Content/Prometheus/Maps/GameMap/GameMapPractice.umap"
        self.assertEqual(audit.companion(path, ".uexp"), path[:-5] + ".uexp")


if __name__ == "__main__":
    unittest.main(verbosity=2)
