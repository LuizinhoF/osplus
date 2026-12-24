"""Exercise the actual source collector with authored coincident spawn markers."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa import LuaRuntime
source = (ROOT/'mod/OmegaStrikersExplorer/scripts/local_practice_orbs.lua').read_text()
collector = source[source.index('local function collectSources('):source.index('local function orbClass(')]
setup = r'''
local MAX_SOURCES=64
local function finite(n)return type(n)=='number'and n==n and math.abs(n)<math.huge end
local function nativeString(s)return s end
local function same(a,b)return a==b end
local function path(a)return a.name end
local H={FindOrAddFName=function(n)return n end}
local level={GetAddress=function()return 1 end,GetFullName=function()return 'level' end}
local function terrainLevel()return level end
local function inWorld(a)return not a.foreign end
function StaticFindObject()return {} end
sources={}
function FindAllOf()return sources end
function add(x,y,team,goalie,foreign)
 local a={name='source'..(#sources+1),foreign=foreign}
 function a:IsA()return true end
 function a:GetLevel()return level end
 function a:ActorHasTag(t)return t=='neutral'and not goalie or t=='goalie'and goalie or t=='one'and team==1 or t=='two'and team==2 end
 function a:GetAddress()return #self.name end
 function a:GetFullName()return self.name end
 function a:K2_GetActorLocation()return {X=x,Y=y,Z=0}end
 sources[#sources+1]=a
end
gm={PowerUpSpawnTag='neutral',GoaliePowerUpSpawnTag='goalie',TeamOnePowerUpTag='one',TeamTwoPowerUpTag='two'}
state={settings={normal=2,goalie=1}}
'''
cases = {
 'bass_drop_authored_pairs': ("for i=1,2 do add(-250,1300,2,true);add(250,1300,2,true);add(-250,-1300,1,true);add(250,-1300,1,true)end;add(-600,0,0,false);add(600,0,0,false)", "assert(#state.slots==6 and state.duplicateSources==4);assert(state.sourceCounts[1]==2 and state.sourceCounts[2]==2 and state.sourceCounts[3]==2)"),
 'normal_arena_unchanged': ("add(-250,1300,2,true);add(250,-1300,1,true);add(600,0,0,false)", "assert(#state.slots==3 and state.duplicateSources==0)"),
 'foreign_marker_ignored': ("add(100,100,1,true);add(100,100,2,true,true);add(200,200,2,true);add(300,300,0,false)", "assert(#state.slots==3 and state.duplicateSources==0)"),
 'team_conflict_rejected': ("add(100,100,1,true);add(100,100,2,true)", "assert(not ok and tostring(err):find('Conflicting native orb source roles',1,true))"),
 'pool_conflict_rejected': ("add(100,100,0,false);add(100,100,2,true)", "assert(not ok and tostring(err):find('Conflicting native orb source roles',1,true))"),
 'duplicate_bound': ("for i=1,65 do add(100,100,1,true)end", "assert(not ok and tostring(err):find('Excessive native orb sources',1,true))"),
 'unique_bound': ("for i=1,65 do add(i,100,0,false)end", "assert(not ok and tostring(err):find('Excessive native orb sources',1,true))"),
 'missing_pool_still_rejected': ("add(100,100,1,true);add(100,100,1,true)", "assert(not ok and tostring(err):find('Native orb sources missing',1,true))"),
}
for name,(arrange,check) in cases.items():
 lua=LuaRuntime()
 expected_failure='rejected' in name or 'bound' in name
 lua.execute(setup+collector+'\n'+arrange+"\nlocal ok,err=pcall(collectSources,state,{},gm,{},function(a)return a~=nil end)\n"+("assert(ok,err)\n" if not expected_failure else '')+check)
print(json.dumps({'passed':len(cases),'cases':list(cases)}))
