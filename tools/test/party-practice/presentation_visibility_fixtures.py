"""Actual presentation skin lifecycle: root visibility and native intent guards."""
from pathlib import Path
import hashlib
import json
import sys
import remote_skin_manager_fixtures as base

SETUP=base.SETUP+r'''
visibilityCalls={};intentReads=0;tagReads=0
function visibilityDefaults(pawn)
 pawn.bMeshVisibility=true;pawn.localVisibility=true;pawn.bHidden=false;pawn.AlwaysHiddenTag=name('AlwaysHidden')
 function pawn:GetCurrentLocalVisibility()
  intentReads=intentReads+1;if intentCallback then intentCallback(self)end;return self.localVisibility
 end
 local mesh=pawn.Mesh;mesh.bHiddenInGame=true;mesh.bVisible=false;mesh.visible=false
 function mesh:ComponentHasTag(tag)
  tagReads=tagReads+1;assert(tag:ToString()=='AlwaysHidden')
  if tagCallback then tagCallback(self)end;return self.alwaysHidden==true
 end
end
for _,pawn in ipairs({PAWN,RPAWN,RPAWN2})do visibilityDefaults(pawn)end
originalHuman=human
function human(id,isLocal)local pc,ps,pawn=originalHuman(id,isLocal);visibilityDefaults(pawn);return pc,ps,pawn end
HIDDEN_PATH='/Script/Engine.SceneComponent:SetHiddenInGame'
VISIBLE_PATH='/Script/Engine.SceneComponent:SetVisibility'
HIDDEN=nativeFunction(HIDDEN_PATH,function(mesh,hidden,propagate)
 visibilityCalls[#visibilityCalls+1]={kind='hidden',mesh=mesh,value=hidden,propagate=propagate}
 if failHidden then error('uncertain hidden setter')end
 mesh.bHiddenInGame=hidden
 if setterCallback then setterCallback('hidden',mesh)end
end)
VISIBLE=nativeFunction(VISIBLE_PATH,function(mesh,visible,propagate)
 visibilityCalls[#visibilityCalls+1]={kind='visible',mesh=mesh,value=visible,propagate=propagate}
 if failVisible then error('uncertain visible setter')end
 mesh.visible=visible;mesh.bVisible=visible
 if setterCallback then setterCallback('visible',mesh)end
end)
originalFind=StaticFindObject
function StaticFindObject(path)
 if path==HIDDEN_PATH then return HIDDEN elseif path==VISIBLE_PATH then return VISIBLE end
 return originalFind(path)
end
function localRefresh()return pcall(restore,WORLD,PC,PAWN,PS,nativeValid,false)end
function localGood()
 local ok,r=localRefresh();assert(ok,r);assert(scans==0 and timers==0);return r
end
function noVisibilityWrites()assert(#visibilityCalls==0 and scans==0 and timers==0)end
'''

CASES={
 'hidden ready root is made visible exactly once without propagation':r'''
  local r=localGood();assert(r.skinManagerMeshVisibility=='restored' and #initCalls==1 and #visibilityCalls==2)
  assert(visibilityCalls[1].kind=='hidden' and visibilityCalls[1].mesh==PAWN.Mesh and visibilityCalls[1].value==false)
  assert(visibilityCalls[2].kind=='visible' and visibilityCalls[2].mesh==PAWN.Mesh and visibilityCalls[2].value==true)
  for _,call in ipairs(visibilityCalls)do assert(call.propagate==false)end
  assert(not PAWN.Mesh.bHiddenInGame and PAWN.Mesh.visible and PAWN.bMeshVisibility and not PAWN.bHidden)
  for i=1,10 do localGood()end;assert(#initCalls==1 and #visibilityCalls==2 and scans==0 and timers==0)
 ''',
 'already visible root performs no native setters or later replay':r'''
  PAWN.Mesh.bHiddenInGame=false;PAWN.Mesh.visible=true;PAWN.Mesh.bVisible=true
  assert(localGood().skinManagerMeshVisibility=='already-visible');localGood()
  noVisibilityWrites();assert(#initCalls==1)
 ''',
 'false native mesh visibility blocks all cosmetic writes':r'''
  PAWN.bMeshVisibility=false;localGood();noVisibilityWrites();assert(PAWN.bMeshVisibility==false)
 ''',
 'false current local visibility blocks all cosmetic writes':r'''
  PAWN.localVisibility=false;localGood();noVisibilityWrites();assert(PAWN.localVisibility==false)
 ''',
 'native actor hiding blocks all cosmetic writes':r'''
  PAWN.bHidden=true;localGood();noVisibilityWrites();assert(PAWN.bHidden==true)
 ''',
 'AlwaysHidden component tag blocks all cosmetic writes':r'''
  PAWN.Mesh.alwaysHidden=true;localGood();noVisibilityWrites();assert(PAWN.Mesh.alwaysHidden)
 ''',
 'missing optional native intent cannot be treated as permission to show':r'''
  PAWN.GetCurrentLocalVisibility=function()error('getter unavailable')end
  localRefresh();noVisibilityWrites()
 ''',
 'foreign mesh owner is rejected before initialization or visibility writes':r'''
  PAWN.Mesh.owner=RPAWN;local ok=localRefresh();assert(not ok and #initCalls==0);noVisibilityWrites()
 ''',
 'dead pawn is rejected before initialization or visibility writes':r'''
  PAWN.dead=true;local ok=localRefresh();assert(not ok and #initCalls==0);noVisibilityWrites()
 ''',
 'uninitialized pawn is rejected before initialization or visibility writes':r'''
  PAWN.initialized=false;local ok=localRefresh();assert(not ok and #initCalls==0);noVisibilityWrites()
 ''',
 'guest authority is rejected without initializing or showing a root':r'''
  PC.authority=false;local ok=localRefresh();assert(not ok and #initCalls==0);noVisibilityWrites()
 ''',
 'death during the first setter prevents the second setter':r'''
  setterCallback=function(kind)if kind=='hidden'then PAWN.dead=true end end
  local ok=localRefresh();assert(not ok and #visibilityCalls==1 and not PAWN.Mesh.visible)
  PAWN.dead=false;setterCallback=nil;localRefresh();assert(#visibilityCalls==1 and #initCalls==1)
 ''',
 'viewport change during the first setter prevents old-world followup':r'''
  setterCallback=function(kind)if kind=='hidden'then VIEW.world=object(999,'World','/Other/World')end end
  local ok=localRefresh();assert(not ok and #visibilityCalls==1 and not PAWN.Mesh.visible)
 ''',
 'root replacement during the first setter prevents mutation of either replacement or old root':r'''
  local old=PAWN.Mesh
  setterCallback=function(kind)if kind=='hidden'then PAWN.Mesh=object(999,'SkeletalMeshComponent','/Replacement');PAWN.Mesh.owner=PAWN end end
  local ok=localRefresh();assert(not ok and #visibilityCalls==1 and visibilityCalls[1].mesh==old and not old.visible)
 ''',
 'pawn replacement during the first setter prevents old pawn followup':r'''
  setterCallback=function(kind)if kind=='hidden'then PC.Pawn=RPAWN end end
  local ok=localRefresh();assert(not ok and #visibilityCalls==1 and not PAWN.Mesh.visible)
 ''',
 'native intent becomes hidden during setter and is preserved':r'''
  setterCallback=function(kind)if kind=='hidden'then PAWN.bMeshVisibility=false end end
  localRefresh();assert(#visibilityCalls==1 and not PAWN.Mesh.visible and not PAWN.bMeshVisibility)
 ''',
 'local visibility becomes false during setter and is preserved':r'''
  setterCallback=function(kind)if kind=='hidden'then PAWN.localVisibility=false end end
  localRefresh();assert(#visibilityCalls==1 and not PAWN.Mesh.visible and not PAWN.localVisibility)
 ''',
 'actor hidden intent becomes true during setter and is preserved':r'''
  setterCallback=function(kind)if kind=='hidden'then PAWN.bHidden=true end end
  localRefresh();assert(#visibilityCalls==1 and not PAWN.Mesh.visible and PAWN.bHidden)
 ''',
 'AlwaysHidden tag appearing during setter prevents visibility setter':r'''
  setterCallback=function(kind)if kind=='hidden'then PAWN.Mesh.alwaysHidden=true end end
  localRefresh();assert(#visibilityCalls==1 and not PAWN.Mesh.visible and PAWN.Mesh.alwaysHidden)
 ''',
 'first setter failure is latched and never replayed':r'''
  failHidden=true;localRefresh();assert(#visibilityCalls==1 and #initCalls==1)
  failHidden=false;localRefresh();assert(#visibilityCalls==1 and #initCalls==1)
 ''',
 'second setter failure is latched and first setter is not replayed':r'''
  failVisible=true;localRefresh();assert(#visibilityCalls==2 and #initCalls==1)
  failVisible=false;localRefresh();assert(#visibilityCalls==2 and #initCalls==1)
 ''',
 'nested refresh during setter cannot duplicate the native visibility dispatch':r'''
  nested=0;setterCallback=function(kind)if kind=='hidden'then nested=nested+1;localRefresh()end end
  localRefresh();assert(nested==1 and #visibilityCalls<=2 and #initCalls==1)
 ''',
 'successful InitData followed by admission loss defers visibility without rebuilding skin':r'''
  initCallback=function()PC.authority=false end
  local ok=localRefresh();assert(not ok and #initCalls==1);noVisibilityWrites()
  PC.authority=true;initCallback=nil;localGood();assert(#initCalls==1 and #visibilityCalls==2)
 ''',
 'intent getter changes target before first dispatch and prevents writes':r'''
  intentCallback=function()PAWN.dead=true end
  local ok=localRefresh();assert(not ok and #initCalls==1);noVisibilityWrites()
 ''',
 'three ready human roots get distinct guarded receipts in host refresh':r'''
  good();assert(#initCalls==3 and #visibilityCalls==6)
  good();assert(#initCalls==3 and #visibilityCalls==6 and scans==0 and timers==0)
 ''',
 'tag getter changing local visibility must not show the now-hidden character':r'''
  local checks=0;tagCallback=function()checks=checks+1;if checks==2 then PAWN.localVisibility=false end end
  localRefresh();noVisibilityWrites();assert(not PAWN.localVisibility)
 ''',
 'IsVisible getter replacing root before setter must not mutate stale mesh':r'''
  local reads=0;local old=PAWN.Mesh
  function old:IsVisible()
   reads=reads+1
   if reads==2 then PAWN.Mesh=object(999,'SkeletalMeshComponent','/Replacement');PAWN.Mesh.owner=PAWN end
   return false
  end
  localRefresh();assert(reads>=2)
  for _,call in ipairs(visibilityCalls)do assert(call.kind~='visible')end
 ''',
 'intent getter replacing root prevents subsequent tag getter on retired target':r'''
  local retired,lateTagReads=false,0
  tagCallback=function()if retired then lateTagReads=lateTagReads+1 end end
  intentCallback=function()retired=true;PAWN.Mesh=object(999,'SkeletalMeshComponent','/Replacement');PAWN.Mesh.owner=PAWN end
  localRefresh();assert(retired and lateTagReads==0);noVisibilityWrites()
 ''',
 'native hidden skip remains deferred until native visibility actually permits showing':r'''
  PAWN.bMeshVisibility=false;assert(localGood().skinManagerMeshVisibility=='native-hidden');noVisibilityWrites()
  PAWN.bMeshVisibility=true;assert(localGood().skinManagerMeshVisibility=='restored')
  assert(#initCalls==1 and #visibilityCalls==2)
 ''',
 'completed visibility receipt does not undo later native hiding':r'''
  localGood();PAWN.bMeshVisibility=false;PAWN.bHidden=true;PAWN.Mesh.bHiddenInGame=true;PAWN.Mesh.visible=false
  localGood();assert(#visibilityCalls==2 and PAWN.Mesh.bHiddenInGame and not PAWN.Mesh.visible and PAWN.bHidden)
 ''',
 'only missing visibility flag is written on unhidden root':r'''
  PAWN.Mesh.bHiddenInGame=false;localGood();assert(#visibilityCalls==1 and visibilityCalls[1].kind=='visible')
 ''',
 'only hidden flag is written on already visible root':r'''
  PAWN.Mesh.visible=true;PAWN.Mesh.bVisible=true;localGood();assert(#visibilityCalls==1 and visibilityCalls[1].kind=='hidden')
 ''',
}

def run():
    results=[]
    for title,case in CASES.items():
        lua=base.LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP)
            lua.globals().M=lua.execute(base.SOURCE)
            lua.execute('prepare()')
            lua.execute(case)
            results.append({'case':title,'pass':True})
        except Exception as exc:
            results.append({'case':title,'pass':False,'error':str(exc)})
    assert base.SOURCE_PATH.read_bytes()==base.SOURCE_BYTES,'Product source changed during fixture execution'
    return {'source':str(base.SOURCE_PATH),'source_sha256':hashlib.sha256(base.SOURCE_BYTES).hexdigest(),
            'fixture_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'passed':sum(r['pass']for r in results),'total':len(results),'cases':results}

if __name__=='__main__':
    result=run()
    evidence=base.ROOT/'.codex-work/ability-audit-20260914/native-animation/presentation-visibility-fixtures.json'
    evidence.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
    sys.exit(0 if result['total'] and result['passed']==result['total'] else 1)
