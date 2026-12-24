"""Team-material readiness coordination; native graph has separate editor controls."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
BASE='/Game/Prometheus/Blueprints/Core/Character_Base.Character_Base_C'
registry[BASE]=object(901,'BlueprintGeneratedClass',BASE)
mathlib=object(902,'KismetMathLibrary','/Script/Engine.Default__KismetMathLibrary');registry[mathlib.path]=mathlib
function mathlib:ClassIsChildOf(a,b)return not foreignClass and b==registry[BASE]end
materialCalls={}
function materials(pawn)
 function pawn:IsFullyInitialized()return true end
 function pawn:IsDead()return false end
 pawn.DynamicMaterialInstances={GetArrayNum=function(self)return #self end}
 pawn.Mesh=object(903,'SkeletalMeshComponent',pawn.path..'.Mesh');pawn.Mesh.owner=pawn
 pawn.Mesh.slots={object(904,'MaterialInstanceDynamic','/Skin/MID1'),object(905,'MaterialInstanceDynamic','/Skin/MID2')}
 function pawn.Mesh:GetNumMaterials()return #self.slots end
 function pawn.Mesh:GetMaterial(i)return self.slots[i+1]end
end
function materialHelper()
 registry[HELPER_CLASS..':OSPlus_RefreshTeamMaterials']=fn('/Test/TeamMaterials',function(h,pawn)
  materialCalls[#materialCalls+1]=pawn
  h.TeamMaterialsSucceeded=not reject;h.TeamMaterialsResult=reject and 100 or 1
  h.TeamMaterialsCreated=0;h.TeamMaterialsChanged=2;h.TeamMaterialsCount=2
  if duringMaterials then duringMaterials(pawn)end
  if badCopy then return end
  for i,material in ipairs(pawn.Mesh.slots)do pawn.DynamicMaterialInstances[i]=material end
  if wrongSlot then pawn.DynamicMaterialInstances[2]=pawn.DynamicMaterialInstances[1]end
 end)
end
materials(PAWN)
function refresh()return M.refreshOwnedVisuals()end
'''

CASES = {
    'current material inventory readback and diagnostic counts': '''
        wallStarted();materialHelper();local ok,e=refresh();assert(ok,e)
        assert(#materialCalls==1 and materialCalls[1]==PAWN and #PAWN.DynamicMaterialInstances==2)
        assert(M.status().teamMaterialsChanged==2 and M.status().teamMaterialRefreshes==1)
    ''',
    'readiness refresh does not replace native managed materials': '''
        wallStarted();materialHelper();local mid=PAWN.Mesh.slots[1]
        assert(refresh());assert(refresh());assert(PAWN.DynamicMaterialInstances[1]==mid)
        assert(scans==scanBaseline and fileOpens==fileBaseline)
    ''',
    'missing older helper preserves previous supported behavior': '''
        wallStarted();assert(refresh());assert(#materialCalls==0 and M.status().teamMaterialRefreshes==0)
    ''',
    'native helper rejection remains a visible failed readiness result': '''
        wallStarted();materialHelper();reject=true;assert(not refresh());assert(#materialCalls==1 and M.status().teamMaterialRefreshes==0)
    ''',
    'failed owning array copy is not reported as success': '''
        wallStarted();materialHelper();badCopy=true;assert(not refresh());assert(#materialCalls==1)
    ''',
    'crossed material slot detected even with correct count': '''
        wallStarted();materialHelper();wrongSlot=true;assert(not refresh());assert(#materialCalls==1)
    ''',
    'foreign mesh and class rejected before any typed call': '''
        wallStarted();materialHelper();PAWN.Mesh.owner=PS;assert(not refresh());assert(#materialCalls==0)
        PAWN.Mesh.owner=PAWN;foreignClass=true;assert(not refresh());assert(#materialCalls==0)
    ''',
    'reentrant stop cannot confirm material refresh': '''
        wallStarted();materialHelper();duringMaterials=function()M.stop('fixture')end
        assert(not refresh());assert(M.status().teamMaterialRefreshes==0)
    ''',
}
HOST_CASES = {
    'host uses each current human native pawn': '''
        wallStarted();materials(RPAWN);materialHelper();local ok,e=refresh();assert(ok,e)
        assert(#materialCalls==2 and materialCalls[1]==PAWN and materialCalls[2]==RPAWN)
    ''',
    'bot is not included in human presentation refresh': '''
        wallStarted();materials(RPAWN);RPS.bot=true;materialHelper();assert(refresh());assert(#materialCalls==1)
    ''',
    'departed connection cannot receive host material writes': '''
        wallStarted();materials(RPAWN);materialHelper();REMOTE.NetConnection=nil
        assert(refresh());assert(#materialCalls==1 and materialCalls[1]==PAWN)
    ''',
}

if __name__ == '__main__':
    report = run_cases(SETUP, CASES)
    host = run_cases(SETUP + '\nhostSetup()\n', HOST_CASES)
    report['cases'] += host['cases']
    report['passed'] += host['passed']
    report['total'] += host['total']
    print(json.dumps(report, indent=2))
    raise SystemExit(report['passed'] != report['total'])
