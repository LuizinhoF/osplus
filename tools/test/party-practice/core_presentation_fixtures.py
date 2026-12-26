"""Run the real solo Core adapters against disposable UE and audio doubles."""
import unittest
from pathlib import Path

from effects_helper_fixtures import LuaRuntime, SETUP

SCRIPTS = Path(__file__).resolve().parents[3] / 'mod/OmegaStrikersExplorer/scripts'
BRIDGE = (SCRIPTS / 'local_practice_core_bridge.lua').read_text(encoding='utf-8')
DISPLAY = (SCRIPTS / 'local_practice_core_presentation.lua').read_text(encoding='utf-8')
CORE_SETUP = SETUP + r'''
local standaloneRequire=require
function require(k)
 if k=='practice_adapter_context' then
  return {helperPath=function(path)return path end,admitHelper=function(h,w,p)
   assert(h==HELPER and w==WORLD and p==PC)
  end}
 end
 return standaloneRequire(k)
end
function PC:IsInPracticeGameMode()return true end
GM.PMGameState=GS
GS.CurrentMatchPhase=5
LEVEL=object(11,'Level','/Test/GameMapPractice.GameMapPractice:PersistentLevel')
LEVEL.OwningWorld=WORLD
function level()return LEVEL end
HELPER.GetLevel=level
HELPER.EffectsActive=true
HELPER.ConfiguredController=PC
HELPER.CoreBusy=false
HELPER.CoreInvulnerabilityBusy=false
HELPER.CoreTeleportBusy=false
HELPER.CoreLastResult=0
setmetatable(HELPER,{__index=function(_,key)
 if key:match('^Core.*Count$') or key:match('^Core.*Skips$') then return 0 end
end})
function HELPER:IsActorTickEnabled()return self.CoreTrailActive end
function HELPER:OSPlusDebug_StopCore()
 self.CoreActive=false
 self.ConfiguredCore=nil
 self.CoreController=nil
 self.CoreTrailActive=false
 self.CoreTrailComponent=nil
 self.CoreStopCount=self.CoreStopCount+1
end
function HELPER:OSPlusDebug_ConfigureCore(pc,core)
 assert(pc==PC and core==GS.CurrentRock)
 self.CoreActive=true
 self.CoreController=pc
 self.ConfiguredCore=core
 self.CoreConfigureCount=self.CoreConfigureCount+1
end
function HELPER:OSPlusDebug_ConfigureCoreTrail(trail)
 assert(trail.owner==self.ConfiguredCore)
 self.CoreTrailActive=true
 self.CoreTrailComponent=trail
 self.CoreTrailConfigureCount=self.CoreTrailConfigureCount+1
end
HELPER:OSPlusDebug_StopCore()
ROCK='/Game/Prometheus/Blueprints/Core/Rock_Base.Rock_Base_C'
local niagara='/Script/Niagara.NiagaraComponent'
registry[niagara]=object(13,'Class',niagara)
function spawn(id)
 local core=object(id,'Rock_Base_C',LEVEL.path..'.Rock_Base_C_'..id,ROCK)
 core.GetLevel=level
 core.CurrentRockMode=0
 core.Mesh=object(id+1000,'Mesh',core.path..'.Mesh')
 core.Mesh.owner=core
 core.Mesh.RelativeScale3D={X=1,Y=1,Z=1}
 core.VFX_Energized=object(id+2000,'NiagaraComponent',core.path..'.VFX_Energized')
 core.VFX_Energized.owner=core
 function core.VFX_Energized:IsA(cls)return cls==registry[niagara]end
 function core:SetFloatingTextReferences()self.text=true end
 function core:MatchPhaseChanged(old,new)
  assert(self.text and old==0 and new==5 and not self.phaseCalled)
  self.phaseCalled=true
 end
 function core:HandleCosmeticRockModeChanges()self.cosmetics=(self.cosmetics or 0)+1 end
 GS.CurrentRock=core
 registry[core.path]=core
 return core
end
local loop='/Game/WwiseAudio/Events/sfx/sfx_ball/sfx_rock_loop_start.sfx_rock_loop_start'
registry[loop]=object(14,'AkAudioEvent',loop)
registry['/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C']=object(15,'Lib_Audio_C','/Test/Audio')
registry['/Script/AkAudio.Default__AkGameplayStatics']=object(16,'AkGameplayStatics','/Test/Ak')
local start='/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:AkEventActor'
local stop='/Script/AkAudio.AkGameplayStatics:ExecuteActionOnPlayingID'
registry[start]=fn(start,function(_,event,core,ctx)
 assert(core==GS.CurrentRock and ctx==core and event==registry[loop] and not playing)
 playing=core.id
 return playing
end)
registry[stop]=fn(stop,function(_,action,id)
 assert(action==0 and playing==id)
 playing=nil
end)
function begin()
 local ok,why=B.start(provider,D.onCoreEnded)
 assert(ok,why)
 assert(D.start(provider))
end
function refresh()
 assert(B.refreshCurrentCore())
 assert(D.refreshCurrentCore())
 local s=B.status()
 assert(s.nativeSnapshotValid,s.statusError)
 return s,D.status()
end
function retire()
 local core=GS.CurrentRock
 HELPER.CoreEndPlayForwardCount=HELPER.CoreEndPlayForwardCount+1
 hooks[HELPER_CLASS..':OSPlusDebug_CoreEndPlayCosmetic'](HELPER,core,0)
 HELPER:OSPlusDebug_StopCore()
 core.alive=false
 GS.CurrentRock=nil
 assert(not playing)
end
'''


class CorePresentation(unittest.TestCase):
    def script(self, code):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(CORE_SETUP)
        lua.globals().B = lua.execute(BRIDGE)
        lua.globals().D = lua.execute(DISPLAY)
        lua.execute(code)

    def test_retry_without_repeated_inventory_or_file_writes(self):
        self.script('''
            begin()
            assert(B.status().waitingForCore)
            for i=1,50 do
                local core=spawn(100+i)
                local s,d=refresh()
                assert(s.bound and s.trailActive and s.tickEnabled and s.configurations==i)
                assert(s.trailConfigurations==i and s.trail==core.VFX_Energized.id)
                assert(d.initializations==i and d.phaseCalls==i and playing==core.id)
                core.CurrentRockMode=5
                hooks[ROCK..':OnRockModeChanged'](core,0)
                s,d=refresh()
                assert(s.configurations==i and s.trailConfigurations==i and core.cosmetics==2)
                assert(d.loopCalls==i and d.loopStops==i-1)
                retire()
            end
            assert(B.stop('exit') and D.stop('exit'))
            assert(scans==1 and prints==0 and fileOpens==0, scans..' scans, '..fileOpens..' log opens')
        ''')

    def test_delayed_trail_and_wrong_owner(self):
        self.script('''
            local core=spawn(100)
            local trail=core.VFX_Energized
            core.VFX_Energized=nil
            begin()
            for i=1,4 do
                local s,d=refresh()
                assert(s.waitingForTrail and d.waitingForComponents and not playing)
            end
            core.VFX_Energized=trail
            local s,d=refresh()
            assert(s.configurations==1 and s.trailConfigurations==1 and d.initializations==1)
            trail.owner=PC
            assert(not B.refreshCurrentCore() and B.status().failed)
            assert(scans==1 and prints>0)
        ''')

    def test_startup_rejects_duplicate_helpers(self):
        self.script('''
            inventory[2]=newHelper(12,'/Test/Other')
            inventory[2].GetLevel=level
            assert(not B.start(provider) and HELPER.CoreConfigureCount==0)
        ''')

    def test_stale_helper_refused_without_replacement_or_rescan(self):
        for mutation in ['registry[HELPER.path]=nil', 'HELPER.id=99', 'HELPER.path="/Other"',
                         'HELPER.nativeAlive=false', 'HELPER.classPath="/OtherClass"',
                         'HELPER.destroying=true', 'HELPER.authority=false',
                         'LEVEL.OwningWorld=object(2,"World","/Other")']:
            with self.subTest(change=mutation):
                self.script('''
                    spawn(100)
                    begin()
                    local stopped=HELPER.CoreStopCount
                ''' + mutation + '''
                    assert(not B.status().nativeSnapshotValid)
                    assert(not B.refreshCurrentCore() and not B.stop('exit'))
                    assert(stopped==HELPER.CoreStopCount and scans==1)
                ''')

    def test_travel_does_not_call_old_world_helper(self):
        self.script('''
            spawn(100)
            begin()
            local stopped=HELPER.CoreStopCount
            VIEW.world=object(77,'World','/Next')
            assert(B.stop('travel') and D.stop('travel'))
            assert(stopped==HELPER.CoreStopCount and scans==1)
        ''')

    def test_pending_teleport_only_cleans_the_recorded_core(self):
        self.script('''
            local core=spawn(100)
            begin()
            -- Seed the scalar record normally set by the UE-only transform callback.
            local s
            for i=1,20 do
                local key,value=debug.getupvalue(B.cleanupTeleportIndicators,i)
                if key=='session' then s=value break end
            end
            s.teleportPending,s.teleportCore,s.teleportCoreName=true,core.id,core:GetFullName()
            local calls=0
            for _,side in ipairs({'Destination','Origin'}) do
                local key=ROCK..':Destroy Teleport '..side..' Indicator VFX'
                registry[key]=fn(key,function(actor) assert(actor==core) calls=calls+1 end)
            end
            registry[core.path]=spawn(101)
            assert(not B.cleanupTeleportIndicators() and calls==0)
            registry[core.path]=core
            assert(B.cleanupTeleportIndicators() and B.cleanupTeleportIndicators())
            assert(calls==2 and scans==1 and B.status().teleportCleanups==1)
        ''')


if __name__ == '__main__':
    unittest.main()
