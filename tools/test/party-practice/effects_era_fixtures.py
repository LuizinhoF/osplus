"""Execute the effects module plus reviewed Era snippet at native mock boundaries.

Before root integration, inject the exact proposed snippet only in memory.
After integration, execute product source directly. No gameplay or live UE use.
"""
from pathlib import Path
import hashlib
import json
import sys
import effects_helper_fixtures as base
from effects_roster_fixtures import ROSTER_SETUP

EVIDENCE = base.ROOT / '.codex-work/ability-audit-20260914/era-rune-r12'
ENTRIES = (EVIDENCE / 'era-recipe-entries.lua').read_text(encoding='utf-8')
BRANCHES = (EVIDENCE / 'era-recipe-branches.lua').read_text(encoding='utf-8')
ORIGINAL = base.SOURCE
INJECTED = 'key="era_ray"' not in ORIGINAL
if INJECTED:
    assert ORIGINAL.count('local visualRecipes = {') == 1
    assert ORIGINAL.count('    elseif key=="pillar" then') == 1
    base.SOURCE = ORIGINAL.replace('local visualRecipes = {', 'local visualRecipes = {\n' + ENTRIES, 1)
    base.SOURCE = base.SOURCE.replace('    elseif key=="pillar" then', BRANCHES + '    elseif key=="pillar" then', 1)

SETUP = ROSTER_SETUP + r'''
RECIPE_PATHS.era_ray='/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/DimensionRay/HV_DimensionRay.HV_DimensionRay_C'
RECIPE_PATHS.era_swarm_grow='/Game/Prometheus/Characters/EmpoweringEnchanter/Abilities/Swarm/Proj_Swarm.Proj_Swarm_C'
RECIPE_PATHS.era_swarm_shoot=RECIPE_PATHS.era_swarm_grow
for _,key in ipairs({'era_ray','era_swarm_grow','era_swarm_shoot'})do
 registry[RECIPE_PATHS[key]]=object(800,'BlueprintGeneratedClass',RECIPE_PATHS[key])
end
oldRecipeHook=recipeHook
function recipeHook(key)
 if key=='era_swarm_shoot'then return RECIPE_PATHS[key]..':ShootProjectile_Multicast'end
 return oldRecipeHook(key)
end
MATH=object(810,'KismetMathLibrary','/Script/Engine.Default__KismetMathLibrary');registry[MATH.path]=MATH
registry['/Script/Engine.KismetMathLibrary:GetForwardVector']=fn('/Script/Engine.KismetMathLibrary:GetForwardVector',function(lib,rot)
 assert(lib==MATH and rot.Yaw==45);return {X=0.6,Y=0.8,Z=0}
end)
registry[KEEP_PATH]=fn(KEEP_PATH,function(lib,ps,template,location,angle,scale,a,b,c,d)
 assert(lib==PM);local call={ps=ps,template=template,location=location,angle=angle,scale=scale,flags={a,b,c,d}}
 keeperCalls[#keeperCalls+1]=call;record('keeper',call)
 if culled then return nil end
 local comp=object(820+#keeperCalls,'NiagaraComponent','/Keeper/Beam_'..#keeperCalls);comp.owner=KEEPER
 call.component=comp;return comp
end)
vectorCalls={};boolCalls={};destroyCalls={};visibilityCalls={}
VECTOR='/Script/Engine.FXSystemComponent:SetVectorParameter'
BOOL='/Script/Engine.FXSystemComponent:SetBoolParameter'
DESTROY='/Script/Engine.ActorComponent:K2_DestroyComponent'
VISIBILITY='/Script/Engine.SceneComponent:SetVisibility'
registry[VECTOR]=fn(VECTOR,function(c,k,v)vectorCalls[#vectorCalls+1]={c,k:ToString(),v};record('vector',c,k,v)end)
registry[BOOL]=fn(BOOL,function(c,k,v)boolCalls[#boolCalls+1]={c,k:ToString(),v};record('bool',c,k,v)end)
registry[DESTROY]=fn(DESTROY,function(c,owner)
 assert(c.owner==owner);destroyCalls[#destroyCalls+1]=c;c.nativeAlive=false;record('destroyComponent',c,owner)
end)
registry[VISIBILITY]=fn(VISIBILITY,function(c,v,propagate)
 visibilityCalls[#visibilityCalls+1]={c,v,propagate};record('visibility',c,v,propagate)
end)
originalRecipeActor=recipeActor
function eraActor(key,id,ps,pawn)
 local a=originalRecipeActor(key,id,ps,pawn)
 component(a,'Box','BoxComponent');component(a,'CylinderVisual','StaticMeshComponent')
 component(a,'ArrowMesh1','StaticMeshComponent');component(a,'ArrowMesh2','StaticMeshComponent')
 function a.Box:K2_GetComponentRotation()return {Pitch=0,Yaw=45,Roll=0}end
 function a.Box:K2_GetComponentLocation()return {X=500,Y=400,Z=100}end
 a.VolumeSize={X=100,Y=50,Z=25};a.NiagaraId=name('DimensionRay')
 a.VFXTemplateId=name('Swarm');a.VFXTemplateId2=name('SwarmShoot')
 a.InitialLifeSpan=2.75;a.InitialParticleSize=81;a.ChargeAlpha=1
 return a
end
function shot(a)a.key='era_swarm_shoot';recipeFire(a)end
function approx(a,b)assert(math.abs(a-b)<0.00001,tostring(a)..' != '..tostring(b))end
function noVisuals()
 assert(#wallSpawns==0 and #keeperCalls==0 and #drivers==0 and M.status().visualErrors==0)
end
'''

CASES = {
    'three lifecycle hooks registered exactly once across reentry': r'''
        rosterStarted();M.stop('fixture');rosterStarted()
        for _,key in ipairs({'era_ray','era_swarm_grow','era_swarm_shoot'})do assert(registrationCount[recipeHook(key)]==1)end
    ''',
    'beam keeper spawn uses Box leading edge and authored dimensions': r'''
        rosterStarted();local a=eraActor('era_ray');recipeFire(a);visualOkay(1)
        local k=keeperCalls[1];assert(#keeperCalls==1 and k.ps==PS and k.template==PAWN.template)
        approx(k.location.X,440);approx(k.location.Y,320);approx(k.location.Z,100)
        assert(k.angle.Yaw==45 and k.scale.X==1 and k.scale.Y==1 and k.scale.Z==1)
        assert(k.flags[1] and k.flags[2] and k.flags[3] and not k.flags[4])
        assert(#vectorCalls==1 and vectorCalls[1][1].owner==KEEPER and vectorCalls[1][2]=='BoxSize')
        approx(vectorCalls[1][3].X,2);approx(vectorCalls[1][3].Y,1);approx(vectorCalls[1][3].Z,0.5)
        assert(#drivers==0 and M.status().visualComponentsCreated==1);quiet()
    ''',
    'growing Swarm uses live skin ids exact flags and authored float parameters': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');recipeFire(a);visualOkay(1)
        local c=wallSpawns[1];assert(#wallSpawns==1 and c.template==PAWN.template and c.target==a.CylinderVisual)
        assert(c.socket=='None' and c.location.X==0 and c.angle.Yaw==0 and c.mode==0)
        assert(not c.destroy and c.activate and c.pool==0 and not c.preCull)
        assert(a.SwarmGrowParticle==c.component and #wallParams==2)
        assert(wallParams[1].key=='LifeSpan' and wallParams[1].value==2.75)
        assert(wallParams[2].key=='Size' and wallParams[2].value==81)
        assert(#colorCalls==1 and #drivers==0 and #scaleCalls==0);quiet()
    ''',
    'release destroys only grow visual and stores full-charge shot without gameplay replay': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');recipeFire(a);local grow=a.SwarmGrowParticle
        shot(a);visualOkay(2);assert(#destroyCalls==1 and destroyCalls[1]==grow and not grow.nativeAlive)
        local c=wallSpawns[2];assert(c.target==a.CylinderVisual and not c.destroy and c.activate and c.preCull)
        assert(a.ShootVFX==c.component and #boolCalls==1 and boolCalls[1][2]=='FullCharge' and boolCalls[1][3])
        assert(#visibilityCalls==2 and visibilityCalls[1][1]==a.ArrowMesh2 and visibilityCalls[2][1]==a.ArrowMesh1)
        assert(not visibilityCalls[1][2] and not visibilityCalls[1][3] and #drivers==0 and #scaleCalls==0);quiet()
    ''',
    'partial charge is not marked full and shoot works if grow was absent': r'''
        rosterStarted();local a=eraActor('era_swarm_shoot');a.ChargeAlpha=0.6;recipeFire(a)
        visualOkay(1);assert(#destroyCalls==0 and not boolCalls[1][3] and a.ShootVFX)
    ''',
    'each phase resolves the current pawn skin rather than cached particle template': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');recipeFire(a)
        local nextSkin=object(900,'NiagaraSystem','/Skin/Alternate/SwarmShoot');PAWN.template=nextSkin
        shot(a);assert(wallSpawns[2].template==nextSkin and templateCalls==2)
    ''',
    'duplicate callbacks produce no duplicate visuals or repeated cleanup': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');recipeFire(a);recipeFire(a);shot(a);shot(a)
        assert(#wallSpawns==2 and #destroyCalls==1 and M.status().visualDuplicates==2);quiet()
    ''',
    'already native grow and shot references are not replaced': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');a.SwarmGrowParticle=component(a,'NativeGrow','NiagaraComponent')
        recipeFire(a);a.ShootVFX=component(a,'NativeShot','NiagaraComponent');shot(a)
        assert(#wallSpawns==0 and #destroyCalls==0);visualOkay(2)
    ''',
    'missing beam skin template reports without spawn or retry': r'''
        rosterStarted();templateMissing=true;local a=eraActor('era_ray');recipeFire(a);recipeFire(a)
        noVisuals();assert(M.status().visualTemplatesMissing==1 and templateCalls==1)
    ''',
    'missing release template still retires old grow but leaves arrows as authored': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');recipeFire(a);templateMissing=true;shot(a)
        assert(#destroyCalls==1 and #wallSpawns==1 and #visibilityCalls==0 and M.status().visualTemplatesMissing==1)
    ''',
    'empty beam keeper return records no nonexistent component parameter writes': r'''
        rosterStarted();culled=true;recipeFire(eraActor('era_ray'))
        assert(#keeperCalls==1 and #vectorCalls==0 and M.status().visualSpawnsEmpty==1);visualOkay(1)
    ''',
    'empty grow spawn records no native particle references or parameters': r'''
        rosterStarted();culled=true;local a=eraActor('era_swarm_grow');recipeFire(a)
        assert(not a.SwarmGrowParticle and #wallParams==0 and M.status().visualSpawnsEmpty==1);visualOkay(1)
    ''',
    'precull release still hides authored arrows without invalid parameter calls': r'''
        rosterStarted();culled=true;local a=eraActor('era_swarm_shoot');recipeFire(a)
        assert(not a.ShootVFX and #boolCalls==0 and #visibilityCalls==2 and M.status().visualSpawnsEmpty==1);visualOkay(1)
    ''',
    'guests foreign worlds destroyed and disabled actors skip': r'''
        rosterStarted()
        for i=1,4 do local a=eraActor('era_swarm_grow',1000+i)
          if i==1 then a.authority=false elseif i==2 then a.world=object(99,'World','/Foreign')
          elseif i==3 then a.destroying=true else a.bDisabledAndMarkedForDestruction=true end
          recipeFire(a)
        end
        noVisuals();quiet()
    ''',
    'foreign owner and previous pawn reject before skin or component work': r'''
        rosterStarted();local a=eraActor('era_ray');a.owner=object(90,'PlayerState_Game_C','/OtherPS');recipeFire(a)
        local b=eraActor('era_swarm_grow',1001);b.instigator=object(91,'Character_Base_C','/OldPawn');recipeFire(b)
        noVisuals();assert(templateCalls==0);quiet()
    ''',
    'beam foreign Box fails only its recipe': r'''
        rosterStarted();local a=eraActor('era_ray');a.Box.owner=PS;recipeFire(a)
        assert(M.status().visualErrors==1 and #keeperCalls==0)
        recipeFire(eraActor('era_swarm_grow',1001));assert(#wallSpawns==1 and M.status().active)
    ''',
    'foreign grow reference is never destroyed by shoot': r'''
        rosterStarted();local a=eraActor('era_swarm_shoot');a.SwarmGrowParticle=component(a,'BadGrow','NiagaraComponent')
        a.SwarmGrowParticle.owner=PS;recipeFire(a)
        assert(#destroyCalls==0 and #wallSpawns==0 and M.status().visualErrors==0)
    ''',
    'nonfinite grow values isolate before template or spawn': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');a.InitialParticleSize=0/0;recipeFire(a)
        assert(#wallSpawns==0 and templateCalls==0 and M.status().visualErrors==1)
        recipeFire(eraActor('era_ray',1001));assert(#keeperCalls==1)
    ''',
    'nested stop at grow spawn prevents parameter and retained reference writes': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');spawnCallback=function()M.stop('nested')end
        recipeFire(a);assert(not M.status().active and not a.SwarmGrowParticle and #wallParams==0 and #colorCalls==0)
    ''',
    'nested stop at grow cleanup prevents shot rendering': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');recipeFire(a)
        boundary=function(kind)if kind=='destroyComponent'then M.stop('nested')end end
        shot(a);assert(not M.status().active and #wallSpawns==1 and not a.ShootVFX)
    ''',
    'nested stop at keeper spawn prevents beam parameter calls': r'''
        rosterStarted();boundary=function(kind)if kind=='keeper'then M.stop('nested')end end
        recipeFire(eraActor('era_ray'));assert(not M.status().active and #vectorCalls==0)
    ''',
    'reentrant same hook is suppressed while native spawn executes': r'''
        rosterStarted();local a=eraActor('era_swarm_grow');spawnCallback=function()recipeFire(a)end
        recipeFire(a);assert(#wallSpawns==1);visualOkay(1)
    ''',
    'ordinary stop suppresses subsequent events and reentry starts fresh receipts': r'''
        rosterStarted();local a=eraActor('era_ray');recipeFire(a);M.stop('fixture');recipeFire(eraActor('era_ray',1001))
        assert(#keeperCalls==1);rosterStarted();recipeFire(eraActor('era_ray',1002));assert(#keeperCalls==2)
    ''',
    'validated remote human uses their current skin while bot is rejected': r'''
        rosterStarted(true)
        recipeFire(eraActor('era_ray',1000,RPS,RPAWN));assert(keeperCalls[1].template==RPAWN.template)
        RPS.bot=true;recipeFire(eraActor('era_swarm_grow',1001,RPS,RPAWN));assert(#wallSpawns==0);quiet()
    ''',
    'many distinct beam events add no inventory scans file writes or drivers': r'''
        rosterStarted();for i=1,30 do recipeFire(eraActor('era_ray',1000+i))end
        assert(#keeperCalls==30 and #drivers==0);visualOkay(30);quiet()
    ''',
}

if __name__ == '__main__':
    host_title='validated remote human uses their current skin while bot is rejected'
    host_cases={host_title:CASES.pop(host_title)}
    result = base.run_cases(SETUP, CASES)
    hosts=base.run_cases(SETUP+'\nhostSetup();preparePawn(RPAWN,RPS)\n',host_cases)
    result['cases'].extend(hosts['cases'])
    result['passed']+=hosts['passed'];result['total']+=hosts['total']
    result.update({'snippet_injected_in_memory': INJECTED,
        'product_sha256': hashlib.sha256(base.SOURCE_PATH.read_bytes()).hexdigest(),
        'snippet_sha256': hashlib.sha256(BRANCHES.encode()).hexdigest(),
        'entries_sha256': hashlib.sha256(ENTRIES.encode()).hexdigest()})
    (EVIDENCE / 'fixture-results.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    sys.exit(0 if result['passed'] == result['total'] else 1)
