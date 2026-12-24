"""Actual Lua catalog + native adapter regression fixtures; no game access."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".codex-work/re-python"))
from lupa.lua54 import LuaRuntime

class StructParam:
    """Userdata fixture for UE4SS's TArray<struct> LocalUnrealParam entries."""
    def __init__(self, row):
        self.row = row

    def get(self):
        return self.row

SETUP = r'''
objects={};lookups={};loads=0;scans=0;arrayReads=0;modelReads=0;cacheReads=0;addressSerial=0
function FindFirstOf()scans=scans+1;error('global scan')end
function FindAllOf()scans=scans+1;error('global scan')end
function text(s)return {ToString=function()return s end}end
function object(path,class)
 addressSerial=addressSerial+1
 local x={path=path,class=class,valid=true,address=addressSerial}
 function x:IsValid()return self.valid end
 function x:GetAddress()return self.address end
 function x:IsA(c)return self.class==(type(c)=='table' and c.path:match('%.([^.]+)$')or c:match('%.([^.]+)$'))end
 function x:GetFullName()return self.class..' '..self.path end
 function x:GetFName()return text(self.path:match('%.([^.]+)$'))end
 function x:GetWorld()return self.world end
 objects[path]=x;return x
end
function array(t)
 function t:GetArrayNum()arrayReads=arrayReads+1;return #self end
 return t
end
function mapping(t)
 return {ForEach=function(_,fn)for k,v in pairs(t)do fn(k,v)end end}
end
function StaticFindObject(path)
 lookups[path]=(lookups[path]or 0)+1
 if path=='/Script/Engine.KismetSystemLibrary:IsValid'then return function(_,o)return o and o.valid end end
 return objects[path]
end
local kis=object('/Script/Engine.Default__KismetSystemLibrary','KismetSystemLibrary')
for _,name in ipairs({'PMTrainingData','PMTrainingsSetupData','PMGameMapData','PMGameTerrainData','PMGameFormatData','PMCatalogUIData','PMCharacterUIData','PMCharacterData'})do
 object('/Script/Prometheus.'..name,'Class')
end
registry=object('/Script/AssetRegistry.Default__AssetRegistryHelpers','AssetRegistryHelpers')
function registry:GetAsset(desc)loads=loads+1;return coldAssets[desc.PackageName..'.'..desc.AssetName]end
coldAssets={}
world=object('/Fixture.World','World');viewport=object('/Fixture.Viewport','GameViewportClient');viewport.world=world
H={GetKismetSystemLibrary=function()return kis end,GetGameViewportClient=function()return viewport end,FindOrAddFName=function(s)return s end}
package.preload.UEHelpers=function()return H end
setup=object('/Fixture.Setup','PMTrainingsSetupData')
nativeRows={};mapTables={}
for _,r in ipairs(D.trainings)do
 local a=object(r.asset_path,'PMTrainingData');a.InGameName=text('Native '..r.name);a.SortPosition=r.sort_position
 function a:GetTrainingId()return self.path:match('%.([^.]+)$')end
 nativeRows[r.id]=a
end
for _,r in ipairs(D.maps)do
 local m=objects[r.map_path]or object(r.map_path,'PMGameMapData');m.PersistentLevelName=text(r.persistent_level)
 mapTables[r.map_path]=mapTables[r.map_path]or {};local groups=mapTables[r.map_path]
 groups[r.format_type]=groups[r.format_type]or {Array=array({})};m.PerFormatAvailableTerrains=mapping(groups)
 local a=object(r.asset_path,'PMGameTerrainData');a.Name=text('Native '..r.name);a.StreamingId=text(r.streaming_id)
 a.bAllowedForBotGames=false;a.bCanHaveWeight=true;a.bIsAllowedInCustomGames=r.native_customs~=false
 table.insert(groups[r.format_type].Array,a);nativeRows[r.id]=a
 local f=objects[r.format_path]or object(r.format_path,'PMGameFormatData');f.FormatType=r.format_type
end
normal=objects['/Game/Prometheus/DataAssets/GameFormatData/GFD_Normal.GFD_Normal']
model=object('/Fixture.Active','PMActiveTrainingModel')
response={source='native_active_training_cache',timestamp='2026-09-26T22:16:01.336Z',trainings={
 {id='TD_StrikeRockSpeedUp',active=true,available_for_customs=true},
 {id='TD_SizeIncrease',active=true,available_for_customs=true},
 {id='TD_PrimaryAbilityCooldownReduction',active=false,available_for_customs=true}}}
outSecond=false;cached=true
function model:GetCachedActiveTrainingDataV1(a,b)
 cacheReads=cacheReads+1;a.WasCached=cached
 local out=outSecond and b or a;out.Timestamp=text(response.timestamp);out.Trainings={}
 for _,r in ipairs(response.trainings)do
  local row={AssetId=text(r.id),Active=r.active,AvailableForCustoms=r.available_for_customs}
  table.insert(out.Trainings,wrappedRows and WrapTrainingEntry(row)or row)
 end
 if afterCache then afterCache()end
end
services=object('/Script/Prometheus.Default__PMServicesSubsystem','PMServicesSubsystem')
function services:GetActiveTrainingModel(w)modelReads=modelReads+1;assert(w==world);return model end
function proxy(x)
 return setmetatable({}, {__index=x})
end
'''

CASES = {
    "preparation_is_bounded_unique_scalar": "local p=C.preparationPaths();assert(#p==269);local seen={};for _,s in ipairs(p)do assert(type(s)=='string' and s:sub(1,6)=='/Game/' and not seen[s]);seen[s]=true end;assert(loads==0 and next(lookups)==nil)",
    "preparation_does_not_include_worlds": "local seen={};for _,s in ipairs(C.preparationPaths())do seen[s]=true;assert(s:find('%.'))end;for _,r in ipairs(D.maps)do assert(not seen[r.persistent_path]and not seen[r.persistent_path..'.'..r.persistent_level])end",
    "preparation_is_detached": "local p=C.preparationPaths();p[1]='bad';assert(C.preparationPaths()[1]~='bad')",
    "preparation_covers_class_and_terrain": "local seen={};for _,s in ipairs(C.preparationPaths())do seen[s]=true end;for _,r in ipairs(D.trainings)do assert(seen[r.asset_path]and seen[r.class_path]and seen[r.icon_path])end;for _,r in ipairs(D.maps)do assert(seen[r.map_path]and seen[r.asset_path]and seen[r.format_path])end",
    "offline_unknown_no_static_rotation": "local a,b,r=C.readAwakenings();assert(#a==66 and not r.rotation_known);for _,x in ipairs(a)do assert(x.rotation=='unknown')end",
    "live_current_first": "local a,b,r=C.readAwakenings(response);assert(#a==67 and r.rotation_known and a[1].rotation=='current' and a[2].rotation=='current');assert(b.TD_PrimaryAbilityCooldownReduction.rotation=='other')",
    "inconsistent_leftovers_are_not_selectable": "local _,b=C.readAwakenings();for _,id in ipairs({'TD_LevelUpSpeedUp','TD_EnhancedOrbsPower'})do assert(not b[id] and not C.resolveAwakening(id) and not P.resolveAwakening(id,setup))end",
    "inconsistent_leftovers_not_prepared": "for _,p in ipairs(C.preparationPaths())do assert(not p:find('LevelUpSpeedUp')and not p:find('EnhancedOrbsPower')and not p:find('/GreenTraining%.'))end",
    "functional_legacy_variants_retained": "for _,id in ipairs({'TD_AvoidKnockoutGainSpeed','TD_IncreasedPowerWithMaxStagger','TD_MaxStaggerIncrease','TD_CreationLifeTime','TD_OrbEffectsIncreased','TD_IncreasedStatsWhileStaggered','TD_HitCoreGainCDR'})do assert(C.resolveAwakening(id))end",
    "backend_promotes_old_gear": "local _,b=C.readAwakenings(response);assert(b.TD_StrikeRockSpeedUp.category=='awakening' and b.TD_StrikeRockSpeedUp.packaged_role=='forward')",
    "offline_gear_excluded": "assert(C.resolveAwakening('TD_StrikeRockSpeedUp')==nil);local _,b=C.readAwakenings();assert(not b.TD_StrikeRockSpeedUp)",
    "customs_only_gear_promotion": "response.trainings[1].active=false;local x=C.resolveAwakening('TD_StrikeRockSpeedUp',response);assert(x and x.rotation=='other')",
    "inactive_and_unavailable_gear_rejected": "response.trainings[1].active=false;response.trainings[1].available_for_customs=false;assert(not C.resolveAwakening('TD_StrikeRockSpeedUp',response))",
    "maps_current_six_before_twelve_other": "local a,b,r=C.readMaps(response);assert(#a==18 and r.rotation_known);for i,x in ipairs(a)do assert(x.rotation==(i<=6 and 'current' or 'other'))end;for _,id in ipairs({'GTD_AhtenCity','GTD_Lab','GTD_DigitalWorld','GTD_NightMarket','GTD_SummerSplash','GTD_Obscura'})do assert(b[id].rotation=='current')end;assert(b.GTD_ClarionCorpProjectXeno.rotation=='other' and b.GTD_FlippedXL.rotation=='other')",
    "map_snapshot_records_source_and_verification_date": "local _,_,r=C.readMaps();assert(r.source=='official_stats_snapshot' and r.source_url=='https://stats.omegastrikers.gg/map_rotation' and r.verified_at=='2026-09-26T23:19:36Z');local m=C.metadata();m.map_rotation.ids[1]='bad';assert(C.metadata().map_rotation.ids[1]~='bad')",
    "map_snapshot_does_not_change_native_categories": "assert(C.resolveMap('GTD_Lab').category=='arena' and C.resolveMap('GTD_FlippedXL').category=='variant');assert(C.resolveMap('GTD_Lab').available_for_customs==nil)",
    "map_snapshot_missing_is_unknown": "D.mapRotation=nil;local a,b,r=C.readMaps();assert(not r.rotation_known and r.source=='unavailable');for _,row in ipairs(a)do assert(row.rotation=='unknown')end",
    "map_snapshot_duplicate_is_unknown": "table.insert(D.mapRotation.ids,D.mapRotation.ids[1]);local _,_,r=C.readMaps();assert(not r.rotation_known)",
    "map_snapshot_unknown_id_is_unknown": "D.mapRotation.ids[1]='GTD_ClarionCorpDefault';local _,_,r=C.readMaps();assert(not r.rotation_known)",
    "map_snapshot_unverified_source_is_unknown": "D.mapRotation.source='packaged_available';local _,_,r=C.readMaps();assert(not r.rotation_known)",
    "map_snapshot_bad_date_is_unknown": "D.mapRotation.verified_at='today';local _,_,r=C.readMaps();assert(not r.rotation_known)",
    "clarion_staging_scene_is_not_playable": "assert(not C.resolveMap('GTD_ClarionCorpDefault'));assert(not P.resolveMap('GTD_ClarionCorpDefault',normal) and loads==0 and arrayReads==0);for _,p in ipairs(C.preparationPaths())do assert(not p:find('GTD_ClarionCorpDefault',1,true))end;for _,name in ipairs({'Expanse','Maelstrom','Obscura','Thunderstruck','Xeno'})do assert(C.resolveMap('GTD_ClarionCorpProject'..name))end",
    "formats_remain_distinct": "assert(C.resolveMap('GTD_FlippedXL').format_type==8 and C.resolveMap('GTD_Lab').format_type==2)",
    "map_native_customs_not_support_policy": "assert(C.resolveMap('GTD_ClarionCorpProjectXeno').native_customs==false)",
    "reject_arbitrary_path_and_debug": "assert(not C.resolveMap('/Game/Evil.Evil'));assert(not C.resolveMap('GTD_TESTBumpers'));assert(not C.resolveAwakening('TD_Template'))",
    "returned_data_is_detached": "local r=C.resolveMap('GTD_Lab');r.name='bad';r.team_layers.foo='bad';local s=C.resolveMap('GTD_Lab');assert(s.name~='bad' and not s.team_layers.foo)",
    "localization_callback": "local x=C.resolveAwakening('TD_SizeIncrease',nil,function(t,k)assert(t:match('StringTables')and k~='');return 'Localized'end);assert(x.name=='Localized')",
    "localization_failure_fallback": "local x=C.resolveAwakening('TD_SizeIncrease',nil,function()error('absent')end);assert(x.name=='Built Different')",
    "duplicate_rotation_fails_unknown": "table.insert(response.trainings,response.trainings[1]);local _,_,r=C.readAwakenings(response);assert(not r.rotation_known)",
    "bad_rotation_bool_fails_unknown": "response.trainings[1].active=1;local _,_,r=C.readAwakenings(response);assert(not r.rotation_known)",
    "bad_rotation_source_fails_unknown": "response.source='packaged';local _,_,r=C.readAwakenings(response);assert(not r.rotation_known)",
    "empty_timestamp_fails_unknown": "response.timestamp='';local _,_,r=C.readAwakenings(response);assert(not r.rotation_known)",
    "runtime_flattened_first_bucket": "local r=C.readRotation(world,H);assert(r and r.timestamp==response.timestamp and #r.trainings==3 and scans==0 and cacheReads==1)",
    "runtime_separate_struct_bucket": "outSecond=true;local r=C.readRotation(world,H);assert(r and r.trainings[1].id=='TD_StrikeRockSpeedUp')",
    "runtime_array_struct_userdata_is_unwrapped": "wrappedRows=true;local r=C.readRotation(world,H);assert(r and r.trainings[1].id=='TD_StrikeRockSpeedUp' and r.trainings[3].active==false and r.trainings[3].available_for_customs==true)",
    "runtime_only_detached_scalars_escape": "local r=C.readRotation(world,H);response.trainings[1].id='TD_Mutated';response.timestamp='changed';assert(r and type(r.trainings[1].id)=='string' and type(r.trainings[1].active)=='boolean' and r.trainings[1].id=='TD_StrikeRockSpeedUp' and r.timestamp~='changed')",
    "runtime_distinct_world_wrappers_same_native_identity": "function viewport:GetWorld()return proxy(world)end;assert(viewport:GetWorld()~=world);local r=C.readRotation(world,H);assert(r and #r.trainings==3 and cacheReads==1)",
    "runtime_distinct_model_wrappers_same_native_identity": "function services:GetActiveTrainingModel(w)modelReads=modelReads+1;return proxy(model)end;assert(services:GetActiveTrainingModel(world)~=model);local r=C.readRotation(world,H);assert(r and #r.trainings==3 and cacheReads==1)",
    "runtime_invalid_proxy_same_address_rejected": "local other=proxy(world);other.valid=false;function viewport:GetWorld()return other end;assert(not C.readRotation(world,H) and cacheReads==0)",
    "runtime_model_invalidated_after_read_rejected": "afterCache=function()model.valid=false end;assert(not C.readRotation(world,H))",
    "runtime_false_cache_unknown": "cached=false;assert(not C.readRotation(world,H))",
    "runtime_wrong_world_no_getter": "viewport.world=object('/Fixture.Other','World');assert(not C.readRotation(world,H) and cacheReads==0)",
    "runtime_wrong_model_no_getter": "model.class='Other';assert(not C.readRotation(world,H) and cacheReads==0)",
    "runtime_travel_reentry_invalidates": "afterCache=function()viewport.world=object('/Fixture.Other','World')end;assert(not C.readRotation(world,H))",
    "runtime_model_replacement_invalidates": "afterCache=function()model=object('/Fixture.Replacement','PMActiveTrainingModel')end;assert(not C.readRotation(world,H))",
    "runtime_duplicate_rejects_entire_snapshot": "table.insert(response.trainings,response.trainings[1]);assert(not C.readRotation(world,H))",
    "native_all_awakening_metadata": "local a,b,e=P.readAwakenings(setup,response);assert(not e and #a==67 and b.TD_SizeIncrease.name=='Native Built Different' and b.TD_SizeIncrease.class_path:match('TRN_SizeIncrease_C$'))",
    "legacy_suffix_after_native_localized_name": "nativeRows.TD_MaxStaggerIncrease.InGameName=text('Peixe Grande');local _,b,e=P.readAwakenings(setup,response,'pt-BR');assert(not e and b.TD_MaxStaggerIncrease.name=='Peixe Grande (Legado)' and b.TD_SizeIncrease2.name=='Native Big Fish');assert(b.TD_MaxStaggerIncrease.description:find('Orbes de poder'))",
    "legacy_suffix_english_and_individual_resolver": "local _,r,e=P.resolveAwakening('TD_IncreasedPowerWithMaxStagger',setup,nil,'en');assert(not e and r.name=='Native Unstoppable (Legacy)' and r.description:find('knockback resistance'))",
    "backend_current_variant_never_labeled_legacy": "table.insert(response.trainings,{id='TD_MaxStaggerIncrease',active=true,available_for_customs=true});local _,b,e=P.readAwakenings(setup,response,'pt-BR');assert(not e and b.TD_MaxStaggerIncrease.rotation=='current'and b.TD_MaxStaggerIncrease.name=='Native Big Fish');local _,r=P.resolveAwakening('TD_MaxStaggerIncrease',setup,response,'pt-BR');assert(r.name=='Native Big Fish')",
    "inactive_legacy_suffix_stays_detached": "local _,a=P.resolveAwakening('TD_AvoidHittingGainSpeed',setup,response,'pt-BR');local _,b=P.resolveAwakening('TD_AvoidHittingGainSpeed',setup,response,'en');assert(a.name=='Native Omega Infused Accelerator (Legado)'and b.name=='Native Omega Infused Accelerator (Legacy)')",
    "current_backend_omega_variant_keeps_native_name": "table.insert(response.trainings,{id='TD_AvoidKnockoutGainSpeed',active=true,available_for_customs=true});local _,b,e=P.readAwakenings(setup,response,'pt-BR');assert(not e and b.TD_AvoidKnockoutGainSpeed.name=='Native Omega Infused Accelerator'and b.TD_AvoidHittingGainSpeed.name=='Native Omega Infused Accelerator (Legado)')",
    "legacy_big_fish_description_matches_orb_stacking": "local _,r=P.resolveAwakening('TD_MaxStaggerIncrease',setup);assert(r.description=='Power Orbs build max Stagger and eventually grant knockback resistance.' and not r.description:find('Size'))",
    "native_all_maps_with_crossrefs": "local a,b,e=P.readMaps(normal);assert(not e and #a==18 and b.GTD_ClarionCorpProjectXeno.native_customs==false and b.GTD_FlippedXL.format_type==8)",
    "native_map_wrapper_preserves_groups_after_localized_sort": "nativeRows.GTD_Lab.Name=text('ZZZ active');nativeRows.GTD_FlippedXL.Name=text('AAA other');local a,b,e=P.readMaps(normal);assert(not e and #a==18);for i,row in ipairs(a)do assert(row.rotation==(i<=6 and 'current' or 'other'))end;assert(a[6].id=='GTD_Lab' and a[7].id=='GTD_FlippedXL')",
    "native_awakening_wrapper_preserves_groups_after_localized_sort": "nativeRows.TD_SizeIncrease.InGameName=text('ZZZ active');nativeRows.TD_PrimaryAbilityCooldownReduction.InGameName=text('AAA other');local a,b,e=P.readAwakenings(setup,response);assert(not e);for i,row in ipairs(a)do assert(row.rotation==(i<=2 and 'current' or 'other'))end;assert(a[2].id=='TD_SizeIncrease' and a[3].id=='TD_PrimaryAbilityCooldownReduction')",
    "native_each_map_index_once": "local a,b,e=P.readMaps(normal);assert(not e and arrayReads==11)",
    "native_single_awakening_resolution": "local a,r,e=P.resolveAwakening('TD_SizeIncrease',setup);assert(a and not e and r.name=='Native Built Different');local n=0;for p in pairs(lookups)do if p:match('/TrainingData/')then n=n+1 end end;assert(n==1)",
    "native_single_map_resolution": "local a,r,e=P.resolveMap('GTD_ClarionCorpProjectXeno',normal);assert(a and not e and arrayReads==1);assert(not lookups[C.resolveMap('GTD_Lab').map_path])",
    "native_wrong_awakening_type": "nativeRows.TD_SizeIncrease.class='PMCharacterData';assert(not P.resolveAwakening('TD_SizeIncrease',setup))",
    "native_wrong_awakening_identity": "function nativeRows.TD_SizeIncrease:GetTrainingId()return 'TD_Wrong'end;assert(not P.resolveAwakening('TD_SizeIncrease',setup))",
    "native_missing_awakening_loads_known_data_only": "local path=C.resolveAwakening('TD_SizeIncrease').asset_path;coldAssets[path]=objects[path];objects[path]=nil;local a,r,e=P.resolveAwakening('TD_SizeIncrease',setup);assert(a and not e and loads==1)",
    "native_invalid_loader_result": "local path=C.resolveAwakening('TD_SizeIncrease').asset_path;objects[path]=nil;assert(not P.resolveAwakening('TD_SizeIncrease',setup))",
    "native_wrong_wrapper_rejected": "objects[C.resolveMap('GTD_Lab').map_path].PersistentLevelName=text('Other');assert(not P.resolveMap('GTD_Lab',normal))",
    "native_wrong_terrain_stream_rejected": "nativeRows.GTD_Lab.StreamingId=text('Other');assert(not P.resolveMap('GTD_Lab',normal))",
    "native_wrong_format_rejected": "objects[C.resolveMap('GTD_FlippedXL').format_path].FormatType=2;assert(not P.resolveMap('GTD_FlippedXL',normal))",
    "native_missing_crossref_rejected": "local r=C.resolveMap('GTD_Lab');mapTables[r.map_path][2].Array=array({nativeRows.GTD_Drums});assert(not P.resolveMap('GTD_Lab',normal))",
    "native_duplicate_format_rejected": "local r=C.resolveMap('GTD_Lab');local group=mapTables[r.map_path][2];objects[r.map_path].PerFormatAvailableTerrains={ForEach=function(_,f)f(2,group);f(2,group)end};assert(not P.resolveMap('GTD_Lab',normal))",
    "native_no_partial_catalog_on_failure": "nativeRows.GTD_Lab.Name=text('');local a,b,e=P.readMaps(normal);assert(not a and not b and e)",
    "native_unknown_id_no_load": "assert(not P.resolveAwakening('TD_Evil',setup));assert(not P.resolveMap('GTD_Evil',normal));assert(loads==0)",
    "repeat_reads_hold_no_wrappers": "local a=P.resolveAwakening('TD_SizeIncrease',setup);a.valid=false;local path=C.resolveAwakening('TD_SizeIncrease').asset_path;objects[path]=nil;assert(not P.resolveAwakening('TD_SizeIncrease',setup))",
}


def run():
    paths = [ROOT / "mod/OSPlus/scripts" / p for p in ("game_content_catalog_data.lua", "game_content_catalog.lua", "practice_catalog.lua")]
    sources = [p.read_text(encoding="utf-8") for p in paths]
    results = []
    for name, case in CASES.items():
        runtime = LuaRuntime(unpack_returned_tuples=True)
        try:
            runtime.globals().D = runtime.execute(sources[0])
            runtime.globals().WrapTrainingEntry = StructParam
            runtime.execute("package.preload.game_content_catalog_data=function()return D end")
            runtime.execute(SETUP)
            runtime.globals().C = runtime.execute(sources[1])
            runtime.execute("package.preload.game_content_catalog=function()return C end")
            runtime.globals().P = runtime.execute(sources[2])
            runtime.execute(case)
            runtime.execute("assert(scans==0)")
            results.append({"name": name, "passed": True})
        except Exception as exc:
            results.append({"name": name, "passed": False, "error": str(exc)})
    # Every preload target must exist in the shipping package inventory. This
    # protects the all-or-nothing async entry cover from stale metadata refs.
    runtime = LuaRuntime(unpack_returned_tuples=True)
    runtime.globals().D = runtime.execute(sources[0])
    runtime.execute("package.preload.game_content_catalog_data=function()return D end")
    catalog = runtime.execute(sources[1])
    inventory = set((ROOT / "data/re/raw/pak-inventory/OmegaStrikers-Windows.list.txt").read_text(encoding="utf-8-sig").splitlines())
    missing = [p for p in catalog.preparationPaths().values()
               if "OmegaStrikers/Content/" + p.rsplit(".", 1)[0].removeprefix("/Game/") + ".uasset" not in inventory]
    results.append({"name": "all_preparation_packages_exist", "passed": not missing, "missing": missing})
    snapshot = ROOT / ".codex-work/practice-20260926/catalog-r29/live-active-training.json"
    if snapshot.exists():
        live = json.loads(snapshot.read_text(encoding="utf-8"))["models"][0]
        def convert(x):
            return runtime.table_from({k: convert(v) for k, v in x.items()}) if isinstance(x, dict) else runtime.table_from([convert(v) for v in x]) if isinstance(x, list) else x
        rows, by_id, receipt = catalog.readAwakenings(convert({"source": "native_active_training_cache", "timestamp": live["timestamp"], "trainings": live["trainings"]}))
        active = [r["id"] for r in live["trainings"] if r["active"]]
        results.append({"name": "captured_live_pool_all_members_retained", "passed": all(by_id[i] and by_id[i].rotation == "current" for i in active), "active_count": len(active)})
    return {"passed": all(r["passed"] for r in results), "count": len(results), "cases": results,
            "sources_sha256": {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser();parser.add_argument("--out", type=Path);args = parser.parse_args()
    result = run()
    if args.out:
        args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
