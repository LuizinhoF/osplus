"""Actual Asher conversion cosmetic callback, never gameplay replay."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP=WALL_SETUP+r'''
ASHER='/Game/Prometheus/Characters/Shieldz/Abilities/Pathcarver/Proj_Pathcarver_Arrow.Proj_Pathcarver_Arrow_C'
registry[ASHER]=object(990,'BlueprintGeneratedClass',ASHER)
function PAWN:IsFullyInitialized()return true end
vfxCalls={}
for _,r in ipairs({{'/Script/Engine.ActorComponent:K2_DestroyComponent','destroy'},
 {'/Script/Engine.ActorComponent:Activate','activate'},
 {'/Script/Engine.SceneComponent:SetVisibility','visible'}})do
 registry[r[1]]=fn(r[1],function(receiver,...)
  vfxCalls[#vfxCalls+1]={kind=r[2],receiver=receiver,args={...}}
  if visualBoundary then visualBoundary(r[2],receiver)end
 end)
end
function arrow()
 local a=object(991,'Proj_Pathcarver_Arrow_C','/Test/Arrow',ASHER);a.owner=PS;a.instigator=PAWN
 function a:GetOwnerPlayerState()return self.owner end
 for i,n in ipairs({'VFX_MeshPhase1','VFX_R2','VFX_R1','VFX_L1','VFX_L2','VFX_MeshPhase2'})do
  local c=object(1000+i,'NiagaraComponent','/Test/Arrow.'..n);c.owner=a;a[n]=c
 end
 function a:ExpandAndTurnIntoCreation()error('must never replay gameplay creation')end
 function a:UpdateForwardVelocity()error('must never replay gameplay velocity')end
 return a
end
function convert(a)hooks[ASHER..':DoAllCreationChanges'](a)end
'''
CASES={
 'converts exact phase visuals after native event without replaying gameplay':r'''
  wallStarted();local a=arrow();convert(a);assert(#vfxCalls==7)
  assert(vfxCalls[1].kind=='destroy' and vfxCalls[1].receiver==a.VFX_MeshPhase1 and vfxCalls[1].args[1]==a)
  for i=2,6 do assert(vfxCalls[i].kind=='activate' and vfxCalls[i].args[1]==false)end
  assert(vfxCalls[7].receiver==a.VFX_MeshPhase2 and vfxCalls[7].args[1] and not vfxCalls[7].args[2])
  assert(M.status().visualCoverage:find('asher_creation:1',1,true))
 ''',
 'same conversion notification is not destructively replayed':r'''
  wallStarted();local a=arrow();convert(a);convert(a);assert(#vfxCalls==7)
 ''',
 'already removed phase one allows remaining phase two restoration':r'''
  wallStarted();local a=arrow();a.VFX_MeshPhase1.nativeAlive=false;convert(a);assert(#vfxCalls==6 and vfxCalls[1].kind=='activate')
 ''',
 'guest and foreign world events retain their native rendering':r'''
  wallStarted();local a=arrow();a.authority=false;convert(a);a.authority=true;a.world=object(999,'World','/Elsewhere');convert(a);assert(#vfxCalls==0)
 ''',
 'foreign component owner cannot be destroyed':r'''
  wallStarted();local a=arrow();a.VFX_MeshPhase1.owner=PAWN;convert(a);assert(#vfxCalls==0)
 ''',
 'Stop during component destruction prevents further native calls':r'''
  wallStarted();visualBoundary=function()M.stop('during conversion')end;convert(arrow());assert(#vfxCalls==1 and not M.status().active)
 ''',
 'callbacks do not perform actor inventories or per-cast file writes':r'''
  wallStarted();convert(arrow());assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}
if __name__=='__main__':
 result=run_cases(SETUP,CASES);print(json.dumps(result,indent=2));raise SystemExit(int(result['passed']!=result['total']))
