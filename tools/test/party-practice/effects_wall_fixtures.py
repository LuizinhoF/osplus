"""Actual Dubu wall POST branch: authored calls, ownership, lifecycle and cost."""
import json
import sys
from effects_helper_fixtures import SETUP, run_cases

WALL_SETUP = SETUP + r'''
SLAM='/Game/Prometheus/Characters/StalwartProtector/Abilities/BarrageWall/HV_SlamWall.HV_SlamWall_C'
SLAM_HOOK=SLAM..':ReceiveBeginPlay'
registry[SLAM]=object(300,'BlueprintGeneratedClass',SLAM)
NIAGARA=object(301,'NiagaraFunctionLibrary','/Script/Niagara.Default__NiagaraFunctionLibrary')
registry[NIAGARA.path]=NIAGARA
wallSpawns={};wallParams={};templateCalls=0;registrationCount={}
oldRegister=RegisterHook
function RegisterHook(path,hook)
 registrationCount[path]=(registrationCount[path]or 0)+1;oldRegister(path,hook)
end
function templateFor(pawn,id,bucket)
 assert(id:ToString()=='WallPillar');templateCalls=templateCalls+1
 if templateCallback then templateCallback()end
 bucket.OutTemplate=pawn.template
 return not templateMissing
end
PAWN.template=object(302,'NiagaraSystem','/Skin/Pink/WallPillar')
PAWN.GetNiagaraTemplate=templateFor
SPAWN_PATH='/Script/Niagara.NiagaraFunctionLibrary:SpawnSystemAttached'
FLOAT_PATH='/Script/Engine.FXSystemComponent:SetFloatParameter'
registry[SPAWN_PATH]=fn(SPAWN_PATH,function(lib,template,capsule,socket,location,angle,mode,destroy,activate,pool,preCull)
 assert(lib==NIAGARA)
 table.insert(wallSpawns,{template=template,capsule=capsule,socket=socket:ToString(),location=location,
  angle=angle,mode=mode,destroy=destroy,activate=activate,pool=pool,preCull=preCull})
 if culled then return nil end
 local c=object(400+#wallSpawns,'NiagaraComponent','/Effect/'..#wallSpawns);c.owner=capsule.owner
 if wrongComponentOwner then c.owner=PS end
 if spawnCallback then spawnCallback()end
 return c
end)
registry[FLOAT_PATH]=fn(FLOAT_PATH,function(component,key,value)
 table.insert(wallParams,{component=component,key=key:ToString(),value=value})
end)
function wall(id,owner,instigator)
 local a=object(id,'HV_SlamWall_C','/Test/Wall_'..id,SLAM)
 a.owner=owner or PS;a.instigator=instigator or PAWN
 function a:GetOwnerPlayerState()return self.owner end
 a.CollisionCapsule=object(id+2000,'CapsuleComponent',a.path..'.Capsule');a.CollisionCapsule.owner=a
 a.BarrageWallVFXId=name('WallPillar');a.InitialLifeSpan=4
 return a
end
function wallFire(a)hooks[SLAM_HOOK](a or wall(500))end
PROJECTILE='/Game/Prometheus/Characters/StalwartProtector/Abilities/BarrageWall/Proj_BarrageWall.Proj_BarrageWall_C'
function projectile(id,owner,pawn)
 local a=object(id,'Proj_BarrageWall_C','/Test/WallProjectile_'..id,PROJECTILE)
 a.owner=owner or PS;a.instigator=pawn or PAWN;a.NiagaraId=name('WallProjectile')
 a.RootComponent=object(id+2000,'SceneComponent',a.path..'.Root');a.RootComponent.owner=a
 function a:K2_GetActorRotation()return {Pitch=12,Yaw=73,Roll=-2}end
 return a
end
function wallStarted()
 started();assert(M.status().slamWallHookReady and not M.status().slamWallDisabled)
 assert(registrationCount[SLAM_HOOK]==1)
end
function unaffected()
 assert(#wallSpawns==0 and M.status().slamWallErrors==0 and M.status().active)
 assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
end
function isolated()
 assert(M.status().slamWallDisabled and M.status().slamWallErrors==1 and M.status().active)
 local count=#wallSpawns;wallFire(wall(501));assert(#wallSpawns==count)
 fire(900);assert(restores==1 and M.status().active)
end
function hostSetup()
 ROLE_ALLOWED=true
 local function same(a,b)return a and b and a:GetAddress()==b:GetAddress()end
 A={validateHost=function(w,pc)return ROLE_ALLOWED and same(w,WORLD)and same(pc,PC)end,
  admitHostHelper=function()end}
 function require(key)if key=='UEHelpers'then return H elseif key=='practice_adapter_context'then return A end;error(key)end
 HELPER_CLASS='/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor_C';HELPER.classPath=HELPER_CLASS
 HELPER.OSPlusParty_RestoreFollowingEffect=HELPER.OSPlusDebug_RestoreFollowingEffect
 DRIVER=object(1000,'IpNetDriver','/Test/Driver');WORLD.NetDriver=DRIVER
 REMOTE=object(1001,'PlayerController_Practice_C','/Test/Remote')
 function REMOTE:IsLocalController()return false end
 RPS=object(1002,'PlayerState_Game_C','/Test/RemotePS');RPS.owner=REMOTE
 function RPS:IsLocalPlayer()return false end
 RPAWN=object(1003,'Character_Base_C','/Test/RemotePawn');RPAWN.PlayerState=RPS;RPAWN.Controller=REMOTE
 RPAWN.template=object(1004,'NiagaraSystem','/Skin/Guest/WallPillar');RPAWN.GetNiagaraTemplate=templateFor
 REMOTE.PlayerState=RPS;REMOTE.Pawn=RPAWN
 for _,pair in ipairs({{PS,PAWN},{RPS,RPAWN}})do
  local ps,pawn=pair[1],pair[2]
  function ps:IsABot()return self.bot==true end
  function ps:GetPawn()return pawn end
  function pawn:IsFullyInitialized()return true end
  function pawn:IsDead()return false end
 end
 function RPAWN:IsLocallyControlled()return false end
 PAWN.Controller=PC
 CONNECTION=object(1005,'IpConnection','/Test/Connection');CONNECTION.PlayerController=REMOTE
 CONNECTION.OwningActor=REMOTE;CONNECTION.Driver=DRIVER;REMOTE.NetConnection=CONNECTION;REMOTE.Player=CONNECTION
 DRIVER.ClientConnections={CONNECTION,GetArrayNum=function(self)return #self end}
 GS.PlayerArray={PS,RPS,GetArrayNum=function(self)return #self end}
 function wallStarted()
  local ok,err=M.start(provider,{preserveReplicationHost=true});assert(ok,err)
  scanBaseline=scans;printBaseline=prints;fileBaseline=fileOpens
  assert(M.status().slamWallHookReady and not M.status().slamWallDisabled)
 end
end
'''

CASES = {
    'three distinct bowls use current skin and exact authored call and lifetime': r'''
        wallStarted();for i=1,3 do wallFire(wall(500+i))end
        assert(#wallSpawns==3 and #wallParams==3 and templateCalls==3)
        for i,call in ipairs(wallSpawns)do
          assert(call.template==PAWN.template and call.capsule.owner.id==500+i and call.socket=='None')
          assert(call.location.X==0 and call.location.Y==0 and call.location.Z==-30)
          assert(call.angle.Pitch==0 and call.angle.Yaw==0 and call.angle.Roll==0)
          assert(call.mode==0 and call.destroy and call.activate and call.pool==0 and call.preCull)
          assert(wallParams[i].component.owner==call.capsule.owner and wallParams[i].key=='LifeSpan'and wallParams[i].value==4)
        end
        local s=M.status();assert(s.slamWallAttempts==3 and s.slamWallReturns==3)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
    'repeated POST is deduplicated': r'''
        wallStarted();local a=wall(500);for i=1,10 do wallFire(a)end
        assert(#wallSpawns==1 and M.status().slamWallDuplicates==9 and templateCalls==1)
    ''',
    'current skin template is looked up separately for each wall': r'''
        wallStarted();local a=wall(500);wallFire(a)
        PAWN.template=object(303,'NiagaraSystem','/Skin/Default/WallPillar');wallFire(wall(501))
        assert(wallSpawns[2].template==PAWN.template and wallSpawns[1].template~=PAWN.template)
    ''',
    'unrelated exact class is skipped': r'''
        wallStarted();local a=wall(500);a.classPath='/Other/HV_SlamWall.HV_SlamWall_C';wallFire(a);unaffected()
    ''',
    'guest actor is skipped': r'''wallStarted();local a=wall(500);a.authority=false;wallFire(a);unaffected()''',
    'foreign world is skipped': r'''
        wallStarted();local a=wall(500);a.world=object(77,'World','/Foreign/World');wallFire(a);unaffected()
    ''',
    'foreign owner is skipped': r'''
        wallStarted();wallFire(wall(500,object(77,'PlayerState_Game_C','/Foreign/PS')));unaffected()
    ''',
    'previous pawn is skipped': r'''
        wallStarted();wallFire(wall(500,PS,object(77,'Character_Base_C','/Old/Pawn')));unaffected()
    ''',
    'destroying actor is skipped': r'''wallStarted();local a=wall(500);a.destroying=true;wallFire(a);unaffected()''',
    'disabled actor is skipped': r'''wallStarted();local a=wall(500);a.bDisabledAndMarkedForDestruction=true;wallFire(a);unaffected()''',
    'invalid actor is skipped': r'''wallStarted();local a=wall(500);a.nativeAlive=false;wallFire(a);unaffected()''',
    'native pre-cull null is successful skip and is not retried': r'''
        wallStarted();culled=true;local a=wall(500);wallFire(a);wallFire(a)
        assert(#wallSpawns==1 and #wallParams==0 and M.status().slamWallCulled==1)
        assert(M.status().slamWallDuplicates==1 and M.status().slamWallErrors==0)
    ''',
    'invalid capsule isolates wall repair': r'''
        wallStarted();local a=wall(500);a.CollisionCapsule.nativeAlive=false;wallFire(a);isolated()
    ''',
    'foreign capsule owner isolates wall repair': r'''
        wallStarted();local a=wall(500);a.CollisionCapsule.owner=PAWN;wallFire(a);isolated()
    ''',
    'invalid capsule class isolates wall repair': r'''
        wallStarted();local a=wall(500);a.CollisionCapsule.kind='SceneComponent';wallFire(a);isolated()
    ''',
    'wrong visual ID isolates wall repair': r'''
        wallStarted();local a=wall(500);a.BarrageWallVFXId=name('Unexpected');wallFire(a);isolated()
    ''',
    'missing template isolates wall repair': r'''wallStarted();templateMissing=true;wallFire();isolated()''',
    'invalid template isolates wall repair': r'''wallStarted();PAWN.template.nativeAlive=false;wallFire();isolated()''',
    'wrong template class isolates wall repair': r'''wallStarted();PAWN.template.kind='StaticMesh';wallFire();isolated()''',
    'nonpositive lifetime isolates wall repair': r'''
        wallStarted();local a=wall(500);a.InitialLifeSpan=0;wallFire(a);isolated()
    ''',
    'nonfinite lifetime isolates wall repair': r'''
        wallStarted();local a=wall(500);a.InitialLifeSpan=0/0;wallFire(a);isolated()
    ''',
    'invalid spawn function isolates wall repair': r'''
        wallStarted();registry[SPAWN_PATH]=object(80,'Actor','/Bad/Function');wallFire();isolated()
    ''',
    'invalid lifetime function isolates wall repair': r'''
        wallStarted();registry[FLOAT_PATH]=object(80,'Actor','/Bad/Function');wallFire();isolated()
    ''',
    'wrong spawned component owner isolates wall repair': r'''
        wallStarted();wrongComponentOwner=true;wallFire();assert(#wallParams==0);isolated()
    ''',
    'stop after template resolution prevents spawn': r'''
        wallStarted();templateCallback=function()M.stop('during template')end;wallFire()
        assert(#wallSpawns==0 and not M.status().active)
    ''',
    'stop inside native spawn prevents later parameter mutation': r'''
        wallStarted();spawnCallback=function()M.stop('during spawn')end;wallFire()
        assert(#wallSpawns==1 and not M.status().active)
        assert(#wallParams==0,'retired session still set LifeSpan after spawn callback')
    ''',
    'stop ignores subsequent POST and reentry resets deduplication': r'''
        wallStarted();local a=wall(500);wallFire(a);assert(M.stop('fixture'))
        wallFire(wall(501));assert(#wallSpawns==1)
        wallStarted();wallFire(a);assert(#wallSpawns==2 and M.status().slamWallReturns==1)
        assert(registrationCount[SLAM_HOOK]==1)
    ''',
    'exact Dubu projectile reaches helper with native rotation and unit scale': r'''
        wallStarted();EXPECTED_ID='WallProjectile';local a=projectile(600)
        hooks[OWNER_HOOK](a)
        assert(restores==1 and lastRestore.actor==a and lastRestore.ps==PS and lastRestore.id=='WallProjectile')
        assert(lastRestore.angle.Pitch==12 and lastRestore.angle.Yaw==73 and lastRestore.angle.Roll==-2)
        assert(lastRestore.scale.X==1 and lastRestore.scale.Y==1 and lastRestore.scale.Z==1)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
    'Dubu projectile duplicate does not render twice': r'''
        wallStarted();EXPECTED_ID='WallProjectile';local a=projectile(600)
        hooks[OWNER_HOOK](a);hooks[OWNER_HOOK](a)
        assert(restores==1 and M.status().duplicates==1)
    ''',
    'Dubu projectile wrong ID rejects helper call': r'''
        wallStarted();local a=projectile(600);a.NiagaraId=name('VolleyProjectile')
        hooks[OWNER_HOOK](a);assert(restores==0 and M.status().failed)
    ''',
    'Dubu projectile same class name in foreign package is ignored': r'''
        wallStarted();local a=projectile(600);a.classPath='/Other/Proj_BarrageWall.Proj_BarrageWall_C'
        hooks[OWNER_HOOK](a);assert(restores==0 and M.status().active)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
}

HOST_CASES = {
    'host repairs local human walls': r'''
        wallStarted();wallFire();assert(#wallSpawns==1 and wallSpawns[1].template==PAWN.template)
    ''',
    'host repairs connected remote human walls using remote skin': r'''
        wallStarted();wallFire(wall(500,RPS,RPAWN))
        assert(#wallSpawns==1 and wallSpawns[1].template==RPAWN.template)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
    'host rejects remote player without matching native connection': r'''
        wallStarted();REMOTE.Player=nil;wallFire(wall(500,RPS,RPAWN));unaffected()
    ''',
    'host rejects bot-owned wall': r'''
        wallStarted();RPS.bot=true;wallFire(wall(500,RPS,RPAWN));unaffected()
    ''',
    'host rejects remote player absent from current PlayerArray': r'''
        wallStarted();GS.PlayerArray[2]=object(79,'PlayerState_Game_C','/Other/PS')
        wallFire(wall(500,RPS,RPAWN));unaffected()
    ''',
    'host admission change isolates repair before render': r'''
        wallStarted();ROLE_ALLOWED=false;wallFire();assert(#wallSpawns==0)
        assert(M.status().slamWallErrors==1 and M.status().active)
    ''',
    'host repairs connected remote human projectile through party helper': r'''
        wallStarted();EXPECTED_ID='WallProjectile';EXPECTED_PS=RPS
        local a=projectile(600,RPS,RPAWN);hooks[OWNER_HOOK](a)
        assert(restores==1 and lastRestore.actor==a and lastRestore.ps==RPS)
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
}

if __name__ == '__main__':
    output = run_cases(WALL_SETUP, CASES)
    hosts = run_cases(WALL_SETUP + '\nhostSetup()\n', HOST_CASES)
    output['cases'].extend(hosts['cases'])
    output['passed'] += hosts['passed']
    output['total'] += hosts['total']
    print(json.dumps(output, indent=2))
    sys.exit(0 if output['passed'] == output['total'] else 1)
