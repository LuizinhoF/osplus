"""Actual source-skipped Core Flip impact burst, with current-core admission."""
import json
from effects_helper_fixtures import LuaRuntime,SOURCE
from effects_wall_fixtures import WALL_SETUP
SETUP=r'''
CORE_PATH='/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C'
CORE_EVENT=CORE_PATH..':OnKnockedBack'
registry[CORE_PATH]=object(770,'BlueprintGeneratedClass',CORE_PATH)
TEMPLATE='/Game/Prometheus/Commons/VFX/Strike/FilpStrike/NS_VFX_FlipStrike_Hit.NS_VFX_FlipStrike_Hit'
registry[TEMPLATE]=object(771,'NiagaraSystem',TEMPLATE)
CORE=object(772,'Rock_Base_C','/Test/Core',CORE_PATH)
CORE.Mesh=object(773,'SkeletalMeshComponent','/Test/Core.Mesh');CORE.Mesh.owner=CORE
GS.CurrentRock=CORE
function flip(player,clear)
 hooks[CORE_EVENT](CORE,{},player or PS,PAWN,0,clear)
end
'''
CASES={
 'cleared flip restores exact one-shot attachment':r'''
 wallStarted();flip(nil,true);assert(#wallSpawns==1)
 local c=wallSpawns[1];assert(c.template==registry[TEMPLATE] and c.capsule==CORE.Mesh)
 assert(c.socket=='Rock_Center' and c.angle.Roll==90 and c.mode==0 and c.destroy and c.activate and c.preCull)
 assert(M.status().coreFlipHitReturns==1)
 ''',
 'ordinary hit never spawns flip feedback':r'''wallStarted();flip(nil,false);assert(#wallSpawns==0)''',
 'old core is rejected':r'''wallStarted();GS.CurrentRock=object(88,'Rock_Base_C','/OtherCore');flip(nil,true);assert(#wallSpawns==0)''',
 'guest authority path excluded':r'''wallStarted();CORE.authority=false;flip(nil,true);assert(#wallSpawns==0)''',
 'foreign instigator excluded':r'''wallStarted();flip(object(98,'PlayerState_Game_C','/OtherPlayer'),true);assert(#wallSpawns==0)''',
 'mesh ownership mismatch fails without spawning':r'''
 wallStarted();CORE.Mesh.owner=PAWN;flip(nil,true);assert(#wallSpawns==0 and M.status().coreFlipHitErrors==1)
 ''',
 'culled result reported without a false return':r'''
 wallStarted();culled=true;flip(nil,true);assert(M.status().coreFlipHitEmpty==1 and M.status().coreFlipHitReturns==0)
 ''',
 'reentrant event does not duplicate burst':r'''
 wallStarted();spawnCallback=function()flip(nil,true)end;flip(nil,true);assert(#wallSpawns==1)
 ''',
 'stop inside native spawn cancels post-return accounting':r'''
 wallStarted();spawnCallback=function()M.stop('fixture')end;flip(nil,true)
 assert(#wallSpawns==1 and not M.status().active and M.status().coreFlipHitReturns==0)
 ''',
 'stopped session ignores later hits':r'''wallStarted();M.stop('fixture');flip(nil,true);assert(#wallSpawns==0)''',
}
HOST_CASES={
 'connected remote human native flip gets host-only burst':r'''wallStarted();flip(RPS,true);assert(#wallSpawns==1)''',
 'disconnected remote human ignored':r'''wallStarted();REMOTE.NetConnection=nil;flip(RPS,true);assert(#wallSpawns==0)''',
}
def run():
 rows=[]
 for host,cases in [(False,CASES),(True,HOST_CASES)]:
  for name,code in cases.items():
   try:
    lua=LuaRuntime(unpack_returned_tuples=True)
    lua.execute(WALL_SETUP+('\nhostSetup()' if host else '')+SETUP)
    lua.globals().M=lua.execute(SOURCE);lua.execute(code)
    rows.append(dict(name=name,passed=True))
   except Exception as err:rows.append(dict(name=name,passed=False,error=str(err)))
 report=dict(cases=rows,total=len(rows),passed=sum(row['passed'] for row in rows))
 print(json.dumps(report,indent=2));return int(report['total']!=report['passed'])
if __name__=='__main__':raise SystemExit(run())
