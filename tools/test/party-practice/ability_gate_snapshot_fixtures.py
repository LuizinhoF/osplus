"""Run the actual F6 gate diagnostic with reflected-container doubles."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa.lua54 import LuaRuntime

SOURCE = (ROOT / 'mod/OmegaStrikersExplorer/scripts/party_practice.lua').read_text(encoding='utf-8-sig')
START = SOURCE.index('local function snapshotAbilityGates(world, pc)')
END = SOURCE.index('local function snapshotAbilityHud(world, pc)', START)
ROUTINE = SOURCE[START:END]

SETUP = r'''
LOGS={};CALLS={tags=0,inhibit=0,map=0}
function log(message) LOGS[#LOGS+1]=message end
function valid(object) return object~=nil and object.valid~=false end
function path(object) if valid(object)then return object.name end end
function text(value)return value end
function unwrap(value)return value end
H={FindOrAddFName=function(value)return value end}
function array(values)
 values.GetArrayNum=function(self)return #self end
 return values
end
function wrapped(value)return {get=function()return value end}end
function object(name,id)
 return {name=name,GetAddress=function()return id end}
end
WORLD=object('world',1);PS=object('ps',2);PAWN=object('pawn',3)
function PS:IsLocalPlayer()return true end
function PAWN:GetWorld()return WORLD end
ASC=object('asc',4);ASC.OwnerActor=PS;ASC.AvatarActor=PAWN
PS.AbilitySystemComponent=ASC;PC={PlayerState=PS,Pawn=PAWN}
COUNTS={['CoolDown.Strike']=1,['Abilities.Casting.Strike']=0,['Status.Channeling']=0}
function ASC:GetUserAbilityActivationInhibited()CALLS.inhibit=CALLS.inhibit+1;return false end
function ASC:GetGameplayTagCount(tag)
 CALLS.tags=CALLS.tags+1;return COUNTS[tag.TagName]or 0
end
function tags(...)
 local result={}
 for _,name in ipairs({...})do result[#result+1]={TagName=name}end
 return {GameplayTags=array(result)}
end
ABILITY=object('Default__GA_Strike_C',5)
ABILITY.ActivationBlockedTags=tags('Status.Channeling','Abilities.Casting.Strike')
ABILITY.ActivationRequiredTags=tags()
ABILITY.ActivationOwnedTags=tags('Abilities.Casting.Strike')
ABILITY.CooldownGameplayEffectClass=object('GE_StrikeCooldown_C',6)
INSTANCE=object('StrikeInstance',7);INSTANCE.bIsActive=true;INSTANCE.bIsAbilityEnding=false
SPEC={Handle={Handle=42},Ability=ABILITY,InputID=-1,ActiveCount=1,InputPressed=false,
 PendingRemove=false,RemoveAfterActivation=false,NonReplicatedInstances=array({INSTANCE}),
 ReplicatedInstances=array({})}
ASC.ActivatableAbilities={Items=array({SPEC})}
EFFECT={Spec={Def=object('Default__GE_StrikeUmbrella_Closed_Cooldown_C',8),
 Duration=0,bDurationLocked=true,StackCount=1},StartWorldTime=1085,StartServerWorldTime=1085}
ASC.ActiveGameplayEffects={GameplayEffects_Internal=array({EFFECT})}
PAWN.GrantedAbilities=setmetatable({ForEach=function(self,visit)
 CALLS.map=CALLS.map+1;visit(wrapped(1),wrapped({Handle=42}))
end},{__len=function()return 1 end})
function has(fragment)
 for _,line in ipairs(LOGS)do if line:find(fragment,1,true)then return true end end
 return false
end
'''

CASES = {
    'reports expired-cooldown gate with inactive false flags preserved': r'''
      run();assert(has('inhibited=false strike_cooldown_count=1'))
      assert(has('granted_slot=1 handle=42'))
      assert(has('active_count=1 input_pressed=false pending_remove=false remove_after_activation=false'))
      assert(has('instance=StrikeInstance active=true ending=false'))
      assert(has('tag=Abilities.Casting.Strike owned_count=0'))
      assert(has('cooldown_class=GE_StrikeCooldown_C'))
      assert(has('cooldown_effect=Default__GE_StrikeUmbrella_Closed_Cooldown_C duration=0 duration_locked=true start_world=1085 start_server=1085 stack=1'))
      assert(CALLS.tags==4 and CALLS.inhibit==1 and CALLS.map==1)
    ''',
    'one optional tag failure preserves later tag groups and cooldown info': r'''
      local original=ASC.GetGameplayTagCount
      function ASC:GetGameplayTagCount(tag)
       if tag.TagName=='Status.Channeling'then error('optional tag failure')end
       return original(self,tag)
      end
      run();assert(has('tags=ActivationBlockedTags unavailable='))
      assert(has('tags=ActivationOwnedTags tag=Abilities.Casting.Strike owned_count=0'))
      assert(has('cooldown_class=GE_StrikeCooldown_C'))
    ''',
    'native summary getter failure preserves granted specs': r'''
      function ASC:GetUserAbilityActivationInhibited()error('optional getter failure')end
      run();assert(has('system unavailable='));assert(has('active_count=1 input_pressed=false'))
    ''',
    'missing granted spec reports missing rather than matching another ability': r'''
      SPEC.Handle.Handle=43;run();assert(has('slot=1 handle=42 spec_missing=true'))
      assert(not has('active_count='))
    ''',
    'oversized map is rejected before iteration': r'''
      getmetatable(PAWN.GrantedAbilities).__len=function()return 1000 end
      run();assert(CALLS.map==0 and has('granted unavailable='))
    ''',
    'oversized spec array stops before indexing': r'''
      ASC.ActivatableAbilities.Items=setmetatable({GetArrayNum=function()return 1025 end},
       {__index=function()error('must not index oversized array')end})
      assert(not pcall(run));assert(CALLS.tags==1)
      assert(has('cooldown_effect=Default__GE_StrikeUmbrella_Closed_Cooldown_C duration=0'))
    ''',
    'oversized tag array preserves other optional blocks': r'''
      ABILITY.ActivationBlockedTags.GameplayTags.GetArrayNum=function()return 33 end
      run();assert(has('tags=ActivationBlockedTags unavailable='))
      assert(has('cooldown_class=GE_StrikeCooldown_C')and CALLS.tags==2)
    ''',
    'oversized instance array preserves tags and second instance list': r'''
      SPEC.NonReplicatedInstances.GetArrayNum=function()return 9 end
      run();assert(has('instances=NonReplicatedInstances unavailable='))
      assert(has('instances=ReplicatedInstances count=0'))
      assert(has('cooldown_class=GE_StrikeCooldown_C'))
    ''',
    'foreign avatar blocks every native read': r'''
      ASC.AvatarActor=object('oldpawn',9)
      assert(not pcall(run));assert(CALLS.tags==0 and CALLS.inhibit==0 and CALLS.map==0)
    ''',
    'foreign player blocks every native read': r'''
      function PS:IsLocalPlayer()return false end
      assert(not pcall(run));assert(CALLS.tags==0 and CALLS.inhibit==0 and CALLS.map==0)
    ''',
    'missing effects do not suppress actual ability gates': r'''
      ASC.ActiveGameplayEffects=nil;run();assert(has('cooldown_effects unavailable='))
      assert(has('active_count=1 input_pressed=false'))
    ''',
    'oversized effect array stops before indexing and preserves spec reporting': r'''
      ASC.ActiveGameplayEffects.GameplayEffects_Internal=setmetatable(
       {GetArrayNum=function()return 129 end},
       {__index=function()error('must not index oversized effects')end})
      run();assert(has('cooldown_effects unavailable='));assert(has('active_count=1 input_pressed=false'))
    ''',
    'duplicate active input bindings expose orphan handles beside current granted handle': r'''
      SPEC.InputID=1
      ASC.ActivatableAbilities.Items[2]={Handle={Handle=70},InputID=1,PendingRemove=false,RemoveAfterActivation=false}
      ASC.ActivatableAbilities.Items[3]={Handle={Handle=71},InputID=1,PendingRemove=true,RemoveAfterActivation=false}
      run();assert(has('input_id=1 spec_count=2 handles=42,70 handle_limit=16'))
    ''',
    'input summary is bounded in a long all cast session': r'''
      SPEC.InputID=1
      for index=2,240 do ASC.ActivatableAbilities.Items[index]={Handle={Handle=100+index},InputID=1,PendingRemove=false,RemoveAfterActivation=false}end
      run();assert(has('specs=240')and has('input_id=1 spec_count=240 handles='))
      assert(not has(',117,')and has('cooldown_class=GE_StrikeCooldown_C'))
    ''',
}

# The F6 diagnostic owns a separate pcall before the legacy HUD diagnostic.
CALL = '''        if armReflectionTrace then
            local gateOk, gateError = pcall(snapshotAbilityGates, world, pc)
            if not gateOk then log("ABILITY_GATE snapshot unavailable: " .. tostring(gateError)) end
        end
        local abilityOk, abilityError = pcall(snapshotAbilityHud, world, pc)'''
assert CALL in SOURCE
assert SOURCE.count('pcall(snapshotAbilityGates,') == 1
for name, body in CASES.items():
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute(SETUP + ROUTINE + '\nfunction run()snapshotAbilityGates(WORLD,PC)end')
    try:
        lua.execute(body)
    except Exception as exc:
        raise RuntimeError(name) from exc
print(json.dumps({'passed': len(CASES), 'f6_only_independent_pcall': True,
                  'cases': list(CASES)}, indent=2))
