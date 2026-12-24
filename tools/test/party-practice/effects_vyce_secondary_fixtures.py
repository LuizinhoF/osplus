"""Actual Vyce secondary Lua at native boundaries; not a rendered UE test."""
import hashlib
import json
from pathlib import Path
import sys
import effects_helper_fixtures as base
from effects_roster_fixtures import ROSTER_SETUP

SETUP = ROSTER_SETUP + r'''
VYCE='/Game/Prometheus/Characters/RockOni/C_RockOni.C_RockOni_C'
NAO='/Game/Prometheus/Characters/Healer/C_Healer.C_Healer_C'
PROJ='/Game/Prometheus/Characters/RockOni/Abilities/Secondary/Proj_Thunderstruck.Proj_Thunderstruck_C'
MARKER='/Game/Prometheus/Characters/Healer/Abilities/Special/A_HealDashTeleporMarker.A_HealDashTeleporMarker_C'
RECIPE_PATHS.vyce_circle=PROJ;RECIPE_PATHS.vyce_marker=MARKER
registry[PROJ]=object(1100,'BlueprintGeneratedClass',PROJ)
registry[MARKER]=object(1101,'BlueprintGeneratedClass',MARKER)
oldRecipeHook=recipeHook
function recipeHook(key)if key=='vyce_marker'then return MARKER..':OnRep_RecastDuration'end;return oldRecipeHook(key)end
PAWN.classPath=VYCE
function PAWN:IsFullyInitialized()return true end
function PS:IsABot()return self.bot==true end
function PS:GetPawn()return PC.Pawn end
circleCalls={};mapAdds={};cleanupCalls={};floorCalls={}
MATERIAL='/Game/Prometheus/Materials/Shared/M_Circle_TransparentIndicator.M_Circle_TransparentIndicator'
registry[MATERIAL]=object(1120,'Material',MATERIAL)
HELPER.VyceTargetingReturns=0;HELPER.VyceTargetingSucceeded=false;HELPER.VyceTargetingResult=0
HELPER.OSPlus_RestoreVyceTargeting=fn('/Test/RestoreVyceTargeting',function(h,a,ps,location,size,life,material)
 assert(h==HELPER and material==registry[MATERIAL])
 circleCalls[#circleCalls+1]={actor=a,ps=ps,point=location,size=size,life=life,material=material};record('circle',a)
 h.VyceTargetingReturns=h.VyceTargetingReturns+1;h.VyceTargetingSucceeded=true;h.VyceTargetingResult=1
end)
registry[PROJ..':SpawnHitIndicators']=fn(PROJ..':SpawnHitIndicators',function()error('unsafe nested CallMath')end)
FLOOR='/Script/Prometheus.PMGameplayStatics:FindFloorLocation'
registry[FLOOR]=fn(FLOOR,function(lib,actor,from,to,out)
 assert(lib==PM);floorCalls[#floorCalls+1]={actor=actor,from=from,to=to};record('floor',actor)
 out.X,out.Y,out.Z=50,60,70;return floorFound~=false
end)
registry[KEEP_PATH]=fn(KEEP_PATH,function(lib,ps,template,location,angle,scale,a,b,c,d)
 assert(lib==PM);local call={ps=ps,template=template,location=location,angle=angle,scale=scale,flags={a,b,c,d}}
 keeperCalls[#keeperCalls+1]=call
 if culled then record('keeper',call);return nil end
 local comp=object(50000+#keeperCalls,'NiagaraComponent','/Keeper/Vyce_'..#keeperCalls);comp.owner=KEEPER
 registry[comp.path]=comp;call.component=comp
 record('keeper',call);return comp
end)
DESTROY='/Script/Engine.ActorComponent:K2_DestroyComponent'
registry[DESTROY]=fn(DESTROY,function(c,owner)
 assert(owner==c);cleanupCalls[#cleanupCalls+1]=c;c.nativeAlive=false;record('cleanup',c)
end)
function projectile(id,ps,pawn)
 local a=recipeActor('vyce_circle',id,ps,pawn);registry[a.path]=a
 a.ComputedLifeSpan=0.75;a.SweetSpotRadius=100;a.VFXRadiusModifier=0.02;a.TotalRadius=300
 a.PredictedImpactPoint={X=4,Y=5,Z=6};a.ExplosionNiagaraId=name('BigRocketExplosion')
 a.TeamColorParam={data={Unrelated={R=1,G=1,B=1,A=1}}}
 function a.TeamColorParam:Add(k,v)
  mapAdds[#mapAdds+1]={k:ToString(),v};error('Lua must not mutate native targeting map')
 end
 function a.TeamColorParam:ForEach()error('Lua must not inspect native targeting map')end
 return a
end
function marker(id,ps,pawn)
 local a=recipeActor('vyce_marker',id,ps,pawn);registry[a.path]=a
 a.RecastDuration=3.75;a.ThunderSturckMarkerVFXId=name('ThunderstruckBlinkMarker')
 local v=component(a,'VFX')
 function v:K2_GetComponentLocation()record('markerLocation',self);return {X=1,Y=2,Z=3}end
 function v:K2_GetComponentRotation()record('markerRotation',self);return {Pitch=0,Yaw=90,Roll=0}end
 v.scale={X=2,Y=2,Z=1}
 if a.instigator.classPath==NAO then a.instigator.BlinkMarkerInstance=a
 else a.instigator.ThunderstruckBlinkMarkerInstance=a end
 return a
end
function destroy(a)a.destroying=true;hooks[a.classPath or (a.key=='vyce_marker'and MARKER or PROJ)..':ReceiveDestroyed'](a)end
function gone(a)a.destroying=true;hooks[(a.key=='vyce_marker'and MARKER or PROJ)..':ReceiveDestroyed'](a)end
function okay()assert(M.status().visualErrors==0,M.status().visualError)end
'''

CASES = {
    'all four lifecycle hooks register once': '''rosterStarted();M.stop('test');rosterStarted()
        for _,p in ipairs({PROJ..':ReceiveBeginPlay',PROJ..':ReceiveDestroyed',MARKER..':OnRep_RecastDuration',MARKER..':ReceiveDestroyed'})do assert(registrationCount[p]==1)end''',
    'typed helper receives native computed geometry without crossing owning maps': '''rosterStarted();local a=projectile();recipeFire(a);okay()
        local c=circleCalls[1];assert(#circleCalls==1 and #mapAdds==0 and c.size.X==2 and c.size.Y==2 and c.size.Z==2 and c.life==0.75)
        assert(c.point.X==4 and c.point.Y==5 and c.point.Z==8 and a.PredictedImpactPoint.Z==6)
        assert(c.ps==PS and c.material==registry[MATERIAL] and a.TeamColorParam.data.Unrelated.R==1 and #keeperCalls==0);quiet()''',
    'circle duplicate does not replay helper or mutate a map': '''rosterStarted();local a=projectile();recipeFire(a);recipeFire(a)
        assert(#circleCalls==1 and #mapAdds==0);okay();quiet()''',
    'impact runs once during native destruction and matches floor geometry': '''rosterStarted();local a=projectile();recipeFire(a);gone(a);gone(a);okay()
        assert(#floorCalls==1 and floorCalls[1].from.Z==573 and floorCalls[1].to.Z==-927)
        assert(#keeperCalls==1 and keeperCalls[1].location.Z==72 and keeperCalls[1].scale.X>2.99)
        assert(keeperCalls[1].flags[1] and keeperCalls[1].flags[2] and keeperCalls[1].flags[3] and not keeperCalls[1].flags[4]);quiet()''',
    'impact trace failure uses native predicted point without offset': '''rosterStarted();local a=projectile();recipeFire(a);floorFound=false;gone(a)
        assert(#keeperCalls==1 and keeperCalls[1].location.Z==6);okay();quiet()''',
    'unrecorded destruction cannot render': '''rosterStarted();gone(projectile());assert(#floorCalls==0 and #keeperCalls==0);quiet()''',
    'marker uses skin template and live component world transform': '''rosterStarted();local a=marker();recipeFire(a);okay()
        local k=keeperCalls[1];assert(#keeperCalls==1 and k.ps==PS and k.template==PAWN.template)
        assert(k.location.Z==3 and k.angle.Yaw==90 and k.scale.X==2 and k.scale.Z==1)
        assert(a.SpawnedVFX==k.component and a.SpawnedVFX.owner==KEEPER and #drivers==0);quiet()''',
    'marker duplicate cannot spawn or replace visual': '''rosterStarted();local a=marker();recipeFire(a);recipeFire(a)
        assert(#keeperCalls==1);okay();quiet()''',
    'marker destruction cleans exactly captured component once': '''rosterStarted();local a=marker();recipeFire(a);local c=a.SpawnedVFX;gone(a);gone(a)
        assert(#cleanupCalls==1 and cleanupCalls[1]==c and not c.nativeAlive);okay();quiet()''',
    'replacement marker component survives captured-component cleanup': '''rosterStarted();local a=marker();recipeFire(a);local old=a.SpawnedVFX
        a.SpawnedVFX=component(a,'NewNativeVFX','NiagaraComponent');gone(a)
        assert(#cleanupCalls==1 and cleanupCalls[1]==old and a.SpawnedVFX.nativeAlive);quiet()''',
    'stop cleans marker after admission expires': '''rosterStarted();local a=marker();recipeFire(a);ROLE_ALLOWED=false
        assert(M.stop('test'));assert(#cleanupCalls==1 and not a.SpawnedVFX.nativeAlive)''',
    'readiness edge retires old pawn marker with no idle pump': '''rosterStarted();local a=marker();recipeFire(a);local old=a.SpawnedVFX
        PC.Pawn=object(901,'Character_Base_C','/Test/NewPawn');M.refreshOwnedVisuals()
        assert(#cleanupCalls==1 and cleanupCalls[1]==old)''',
    'old pawn marker cleanup still works at its native destruction': '''rosterStarted();local a=marker();recipeFire(a)
        PC.Pawn=object(901,'Character_Base_C','/Test/NewPawn');gone(a);assert(#cleanupCalls==1)''',
    'travel skips resolving old component paths': '''rosterStarted();local a=marker();recipeFire(a)
        WORLD=object(999,'World','/NextWorld');VIEW.world=WORLD
        local oldFind=StaticFindObject;StaticFindObject=function(p)assert(p~=a.SpawnedVFX.path,'stale lookup');return oldFind(p)end
        M.stop('travel');assert(#cleanupCalls==0)''',
    'wrong class is rejected': '''rosterStarted();local a=projectile();a.classPath='/Wrong/Class';recipeFire(a)
        assert(#circleCalls==0 and #keeperCalls==0);quiet()''',
    'nonauthority guest is rejected': '''rosterStarted();local a=projectile();a.authority=false;recipeFire(a)
        local b=marker(1001);b.authority=false;recipeFire(b);assert(#circleCalls==0 and #keeperCalls==0);quiet()''',
    'wrong marker owner is rejected': '''rosterStarted();local a=marker();a.owner=PC;recipeFire(a);assert(#keeperCalls==0);quiet()''',
    'retired marker pointer is rejected': '''rosterStarted();local a=marker();PAWN.ThunderstruckBlinkMarkerInstance=nil;recipeFire(a)
        assert(#keeperCalls==0 and M.status().visualErrors==0)''',
    'local pawn must be fully initialized before circle creation': '''rosterStarted()
        function PAWN:IsFullyInitialized()return false end;recipeFire(projectile())
        assert(#circleCalls==0 and #mapAdds==0);okay();quiet()''',
    'destroying local pawn cannot create circle': '''rosterStarted();PAWN.destroying=true;recipeFire(projectile())
        assert(#circleCalls==0 and #mapAdds==0);okay();quiet()''',
    'owner pawn binding mismatch cannot create circle': '''rosterStarted()
        function PS:GetPawn()return object(700,'Character_Base_C','/Old')end;recipeFire(projectile())
        assert(#circleCalls==0 and #mapAdds==0);okay();quiet()''',
    'Stop inside current-owner getter prevents circle mutation': '''rosterStarted();local reads=0
        function PS:GetPawn()reads=reads+1;if reads==2 then M.stop('guard getter')end;return PAWN end
        recipeFire(projectile());assert(#mapAdds==0 and #circleCalls==0)
        assert(not M.status().active and M.status().visualErrors==0)''',
    'marker retired during template lookup cannot spawn': '''rosterStarted();local a=marker()
        templateCallback=function()PAWN.ThunderstruckBlinkMarkerInstance=nil end;recipeFire(a)
        assert(#keeperCalls==0);okay();quiet()''',
    'failed marker cleanup does not skip another marker or helper stop': '''rosterStarted()
        local a=marker(1001);recipeFire(a);local b=marker(1002);recipeFire(b);local attempts=0
        registry[DESTROY]=fn(DESTROY,function()attempts=attempts+1;if attempts==1 then error('fixture native failure')end end)
        local before=stops;M.stop('review');assert(stops==before+1 and attempts==2)
        M.stop('repeat');assert(attempts==2,'uncertain cleanup repeated')''',
    'missing template produces no marker and no cleanup': '''rosterStarted();local a=marker();templateMissing=true;recipeFire(a);gone(a)
        assert(#keeperCalls==0 and #cleanupCalls==0);okay();quiet()''',
    'native existing marker visual is preserved': '''rosterStarted();local a=marker();a.SpawnedVFX=component(a,'Native','NiagaraComponent');recipeFire(a);gone(a)
        assert(#keeperCalls==0 and #cleanupCalls==0 and a.SpawnedVFX.nativeAlive);quiet()''',
    'zero duration fails before marker spawn': '''rosterStarted();local a=marker();a.RecastDuration=0;recipeFire(a)
        assert(#keeperCalls==0 and M.status().visualErrors==1)''',
    'nonfinite circle inputs fail before map mutation': '''rosterStarted();local a=projectile();a.ComputedLifeSpan=0/0;recipeFire(a)
        assert(#circleCalls==0 and #mapAdds==0 and M.status().visualErrors==1)''',
    'nested Stop in marker spawn cleans returned component': '''rosterStarted();local a=marker()
        boundary=function(kind)if kind=='keeper'then M.stop('nested')end end;recipeFire(a)
        assert(#keeperCalls==1 and #cleanupCalls==1 and not a.SpawnedVFX and not M.status().active)''',
    'nested Stop reading marker location prevents later reads and spawn': '''rosterStarted();local a=marker()
        boundary=function(kind)if kind=='markerLocation'then M.stop('nested')elseif kind=='markerRotation'then error('late read')end end
        recipeFire(a);assert(#keeperCalls==0 and M.status().visualErrors==0)''',
    'nested Stop in material resolution prevents native helper': '''rosterStarted();local a=projectile()
        local oldFind=StaticFindObject;StaticFindObject=function(p)if p==MATERIAL then M.stop('nested')end;return oldFind(p)end
        recipeFire(a);assert(#mapAdds==0 and #circleCalls==0 and M.status().visualErrors==0)''',
    'missing cooked helper fails once without calling shipping helper': '''rosterStarted();local a=projectile();HELPER.OSPlus_RestoreVyceTargeting=nil
        recipeFire(a);recipeFire(a);assert(#circleCalls==0 and #mapAdds==0 and M.status().visualErrors==1 and scans==scanBaseline)''',
    'missing material fails without native call or blocking load': '''rosterStarted();registry[MATERIAL]=nil;recipeFire(projectile())
        assert(#circleCalls==0 and #mapAdds==0 and M.status().visualErrors==1 and scans==scanBaseline)''',
    'helper rejection is reported without retrying cast': '''rosterStarted();local a=projectile()
        HELPER.OSPlus_RestoreVyceTargeting=fn('/Test/Reject',function(h)h.VyceTargetingResult=31 end)
        recipeFire(a);recipeFire(a);assert(M.status().visualErrors==1 and #circleCalls==0 and scans==scanBaseline)''',
    'nested Stop in helper return skips stale readback': '''rosterStarted();local a=projectile()
        boundary=function(kind)if kind=='circle'then M.stop('nested');registry[HELPER.path]=nil end end
        recipeFire(a);assert(#circleCalls==1 and not M.status().active and M.status().visualErrors==0)''',
    'nested Stop in impact trace prevents rendering': '''rosterStarted();local a=projectile();recipeFire(a)
        boundary=function(kind)if kind=='floor'then M.stop('nested')end end;gone(a)
        assert(#floorCalls==1 and #keeperCalls==0)''',
    'pawn replacement before impact prevents old cast rendering': '''rosterStarted();local a=projectile();recipeFire(a)
        PC.Pawn=object(901,'Character_Base_C','/Test/NewPawn');gone(a);assert(#floorCalls==0 and #keeperCalls==0)''',
    'changing same projectile address but path cannot use old receipt': '''rosterStarted();local a=projectile();recipeFire(a)
        a.path='/Reused';gone(a);assert(#keeperCalls==0)''',
    'culled marker is not retried': '''rosterStarted();local a=marker();culled=true;recipeFire(a);recipeFire(a);gone(a)
        assert(#keeperCalls==1 and #cleanupCalls==0);okay();quiet()''',
    'many casts clean receipts without scans or drivers': '''rosterStarted();for i=1,40 do
        local a=projectile(1000+i);recipeFire(a);gone(a);local b=marker(2000+i);recipeFire(b);gone(b)end
        assert(#circleCalls==40 and #keeperCalls==80 and #cleanupCalls==40 and #drivers==0);okay();quiet()''',
    'Nao ultimate uses Nao skin at its exact native marker pointer': '''rosterStarted();PAWN.classPath=NAO
        local a=marker();a.RecastDuration=3.25;recipeFire(a);okay()
        assert(#keeperCalls==1 and keeperCalls[1].template==PAWN.template and keeperCalls[1].ps==PS)
        assert(a.SpawnedVFX==keeperCalls[1].component and PAWN.BlinkMarkerInstance==a)
        gone(a);assert(#cleanupCalls==1);quiet()''',
    'Nao cannot authorize Vyce projectile cosmetics': '''rosterStarted();PAWN.classPath=NAO
        recipeFire(projectile());assert(#circleCalls==0 and #keeperCalls==0);okay();quiet()''',
    'Nao wrong marker pointer rejects before template mutation': '''rosterStarted();PAWN.classPath=NAO
        local a=marker();PAWN.BlinkMarkerInstance=nil;PAWN.ThunderstruckBlinkMarkerInstance=a
        recipeFire(a);assert(#keeperCalls==0);okay();quiet()''',
    'unknown character cannot authorize shared marker': '''rosterStarted();PAWN.classPath='/Other/Character'
        local a=marker();PAWN.BlinkMarkerInstance=a;recipeFire(a);assert(#keeperCalls==0);okay();quiet()''',
    'Nao marker duplicate and native existing visual are preserved': '''rosterStarted();PAWN.classPath=NAO
        local a=marker();recipeFire(a);recipeFire(a);assert(#keeperCalls==1)
        local b=marker(1002);b.SpawnedVFX=component(b,'Native','NiagaraComponent');recipeFire(b);gone(b)
        assert(#keeperCalls==1 and #cleanupCalls==0 and b.SpawnedVFX.nativeAlive);quiet()''',
    'Nao marker Stop during spawn cleans only returned component': '''rosterStarted();PAWN.classPath=NAO
        local a=marker();boundary=function(kind)if kind=='keeper'then M.stop('nested')end end
        recipeFire(a);assert(#keeperCalls==1 and #cleanupCalls==1 and not a.SpawnedVFX and not M.status().active)''',
    'Nao marker replacement during skin lookup prevents creation': '''rosterStarted();PAWN.classPath=NAO
        local a=marker();templateCallback=function()PAWN.BlinkMarkerInstance=nil end
        recipeFire(a);assert(#keeperCalls==0);okay();quiet()''',
    'Nao missing skin marker template cannot invent fallback': '''rosterStarted();PAWN.classPath=NAO
        local a=marker();templateMissing=true;recipeFire(a);gone(a)
        assert(#keeperCalls==0 and #cleanupCalls==0);okay();quiet()''',
}

HOST_CASES = {
    'remote Nao uses remote skin and native marker ownership': '''rosterStarted(true);RPAWN.classPath=NAO
        local a=marker(1002,RPS,RPAWN);recipeFire(a);gone(a)
        assert(#keeperCalls==1 and keeperCalls[1].template==RPAWN.template and keeperCalls[1].ps==RPS
            and #cleanupCalls==1);okay();quiet()''',
    'accepted remote player receives own skin and independent cleanup': '''rosterStarted(true);RPAWN.classPath=VYCE
        local a=projectile(1001,RPS,RPAWN);recipeFire(a);gone(a)
        local b=marker(1002,RPS,RPAWN);recipeFire(b);gone(b)
        assert(#circleCalls==1 and #keeperCalls==2 and keeperCalls[1].template==RPAWN.template
            and keeperCalls[2].ps==RPS and #cleanupCalls==1);okay();quiet()''',
    'remote bot and disconnected controller cannot create cosmetics': '''rosterStarted(true);RPAWN.classPath=VYCE;RPS.bot=true
        recipeFire(projectile(1001,RPS,RPAWN));RPS.bot=false;REMOTE.NetConnection=nil
        recipeFire(marker(1002,RPS,RPAWN));assert(#circleCalls==0 and #keeperCalls==0);quiet()''',
}

if __name__ == '__main__':
    result = base.run_cases(SETUP, CASES)
    host = base.run_cases(SETUP+'\nhostSetup();preparePawn(RPAWN,RPS)\n', HOST_CASES)
    result['cases'] += host['cases']; result['passed'] += host['passed']; result['total'] += host['total']
    result['source_sha256'] = hashlib.sha256(base.SOURCE_PATH.read_bytes()).hexdigest()
    target = base.ROOT/'.codex-work/ability-audit-20260914/native-animation/vyce-secondary-fixtures.json'
    target.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed']==result['total'] else 1)
