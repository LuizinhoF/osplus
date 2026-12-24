"""Actual bot inventory, ownership, skin initialization and mesh scale lifecycle.

Widget attachment and ring rendering are unrelated seams. Cooked host resolver
authorization is source/asset-reviewed separately; a mock return is not BP proof.
"""
from pathlib import Path
import hashlib
import json
import sys

import remote_skin_manager_fixtures as base
from lupa.lua54 import LuaRuntime

SOURCE_PATH = base.SOURCE_PATH
SOURCE_BYTES = SOURCE_PATH.read_bytes()
SETUP = base.SETUP + r'''
local originalObject=object
function object(id,kind,path)
 local o=originalObject(id,kind,path)
 function o:GetLevel()return self.level or LEVEL end
 function o:IsBotControlled()return self.botControlled==true end
 function o:K2_GetPawn()return self.Pawn end
 function o:GetRelationshipToLocalPlayer()return 1 end
 function o:GetMaterial()return self.material end
 return o
end
LEVEL=object(999,'Level','/Level');LEVEL.OwningWorld=WORLD
local function patch(o)
 function o:GetLevel()return self.level or LEVEL end
 function o:IsBotControlled()return self.botControlled==true end
 function o:K2_GetPawn()return self.Pawn end
 function o:GetRelationshipToLocalPlayer()return 1 end
 function o:GetMaterial()return self.material end
end
for _,o in ipairs({WORLD,PC,PS,PAWN,RPC,RPS,RPAWN,RPC2,RPS2,RPAWN2,RPAWN.TeamIndicator,RPAWN2.TeamIndicator})do patch(o)end
AI=object(600,'Class','/Script/Prometheus.PMAIController')
PSCLASS=object(601,'Class','/Script/Prometheus.PMPlayerState')
PLATFORM=object(602,'OdyUtilsStatics','/Script/OdyUtils.Default__OdyUtilsStatics')
PLATFORMFN=nativeFunction('/Script/OdyUtils.OdyUtilsStatics:GetPlatformType',function()return 0 end)
scaleCalls={};helperCalls={};attachCalls={};hostFlags={}
SCALE=nativeFunction('/Script/Engine.SceneComponent:SetRelativeScale3D',function(mesh,value)
 table.insert(scaleCalls,{mesh=mesh,value=value});mesh.RelativeScale3D=value
 if scaleCallback then scaleCallback(mesh)end
end)
local originalFind=StaticFindObject
function StaticFindObject(path)
 if path==AI.path then return AI elseif path==PSCLASS.path then return PSCLASS
 elseif path==PLATFORM.path then return PLATFORM elseif path==PLATFORMFN.path then return PLATFORMFN
 elseif path==SCALE.path then return SCALE elseif path:match(':ResolveBotNameplateClass$')then return INIT end
 return originalFind(path)
end
function MATH:ClassIsChildOf(test,parent)
 if parent==AI then return test:GetFName():ToString()=='PMAIController' end
 if parent==PSCLASS then return test:GetFName():ToString()=='PlayerState_Game_C' end
 return test:GetFName():ToString()=='Character_Base_C'
end
function bot(pc,ps,pawn)
 pc.kind='PMAIController';ps.bot=true;pawn.botControlled=true
 pawn.DidMeshAdjustment=false;pawn.PCMeshMult=1.1;pawn.MobileMeshMult=1
 pawn.Mesh.RelativeScale3D={X=1,Y=1,Z=1};pawn.ActorScale=1
 local ring=pawn.TeamIndicator;patch(ring)
 local mid=object(800+pawn.id,'MaterialInstanceDynamic','/RingMID/'..pawn.id)
 function mid:GetBaseMaterial()return RING end
 function mid:GetOuter()return ring end
 function mid:K2_GetVectorParameterValue()return ps:GetTeamColor()end
 ring.material=mid
end
bot(RPC,RPS,RPAWN);bot(RPC2,RPS2,RPAWN2)
function HELPER:ResolveBotNameplateClass(pawn)
 table.insert(helperCalls,pawn);if helperCallback then helperCallback(pawn)end;return WIDGET
end
function prepareBots()
 actual=seam(M.refreshBots,'refreshBots')
 inventory=seam(actual,'botInventory');inspect=seam(actual,'inspectBot')
 put(actual,'resolveHelper',function(w,pc,valid,host)
  table.insert(hostFlags,host==true);if resolveCallback then resolveCallback()end;return HELPER
 end)
 put(actual,'nameplateComponent',function(pawn)return pawn.Mesh end)
 put(actual,'attachNameplate',function(_,_,_,_,ps)table.insert(attachCalls,ps);return false end)
 put(actual,'refreshRing',function()return false,false end)
 put(inspect,'inspectNameplate',function()return {componentValid=true,widgetValid=true,
  widgetOwnerPCMatches=true,widgetNetOwnerPSMatches=true,widgetClassPath=WIDGET.path}end)
end
function run(host)return M.refreshBots(WORLD,PC,host)end
function goodBot(host)local ok,r=run(host);assert(ok,r);assert(scans==0 and timers==0);return r end
function replacedBot()
 local unusedPC,unusedPS,new=human(400,false);patch(new);patch(new.TeamIndicator)
 new.PlayerState=RPS;new.controller=RPC;RPS.pawn=new;RPC.Pawn=new
 bot(RPC,RPS,new);RPAWN=new
end
'''

CASES = {
    'solo initializes bot managers and mesh scale once before nameplates': r'''
      local r=goodBot(false);assert(r.appliedCount==2 and r.skinManagersInitialized==2)
      assert(#initCalls==2 and #scaleCalls==2 and #helperCalls==2 and #attachCalls==2)
      assert(callsFor(PAWN)==0 and RPAWN.DidMeshAdjustment and RPAWN.Mesh.RelativeScale3D.X==1.1)
      assert(RPAWN.ActorScale==1 and RPAWN2.ActorScale==1 and hostFlags[1]==false)
    ''',
    'paired host passes explicit host admission to resolver': r'''
      WORLD.NetDriver=object(700,'NetDriver','/Driver');function LIB:IsStandalone()return false end
      ADAPTER.validate=function()return false end
      local r=goodBot(true);assert(r.skinManagersInitialized==2 and hostFlags[1]==true)
      assert(#scaleCalls==2 and RPAWN.Mesh.RelativeScale3D.X==1.1)
    ''',
    'repeated refresh preserves attachment and avoids repeated resize': r'''
      goodBot(true);local part=RPAWN.parts.Weapon
      for i=1,20 do assert(goodBot(true).skinManagersInitialized==0)end
      assert(#initCalls==2 and #scaleCalls==2 and RPAWN.parts.Weapon==part and RPAWN.Mesh.RelativeScale3D.X==1.1)
    ''',
    'new bot pawn initializes only replacement': r'''
      goodBot(true);local old=RPAWN;replacedBot();goodBot(true)
      assert(#initCalls==3 and #scaleCalls==3 and callsFor(old)==1 and callsFor(RPAWN)==1)
    ''',
    'skin replacement rebuilds manager but native mesh flag prevents resize': r'''
      goodBot(true);RPAWN.skin=skin(888);goodBot(true)
      assert(#initCalls==3 and #scaleCalls==2 and RPAWN.Mesh.RelativeScale3D.X==1.1)
    ''',
    'native adjusted mesh is never multiplied again': r'''
      RPAWN.DidMeshAdjustment=true;RPAWN.Mesh.RelativeScale3D={X=1.3,Y=1.3,Z=1.3}
      goodBot(false);assert(#scaleCalls==1 and RPAWN.Mesh.RelativeScale3D.X==1.3)
    ''',
    'human remote pawn is never treated as a bot': r'''
      RPS.bot=false;local r=goodBot(true)
      assert(r.nonBotCount==1 and r.pendingCount==0 and callsFor(RPAWN)==0 and callsFor(RPAWN2)==1)
    ''',
    'remote humans alone never request bot preparation retries': r'''
      RPS.bot=false;RPS2.bot=false;local r=goodBot(true)
      assert(r.nonBotCount==2 and r.pendingCount==0 and r.readyCount==0 and r.appliedCount==0)
      assert(#initCalls==0 and #scaleCalls==0 and #helperCalls==0 and #hostFlags==0)
    ''',
    'pending native bot is counted separately from remote human': r'''
      RPS.bot=false;RPAWN2.initialized=false;local r=goodBot(true)
      assert(r.nonBotCount==1 and r.pendingCount==1 and r.readyCount==0 and r.appliedCount==0)
      assert(#initCalls==0 and #scaleCalls==0 and #helperCalls==0)
      RPAWN2.initialized=true;r=goodBot(true)
      assert(r.nonBotCount==1 and r.pendingCount==0 and r.appliedCount==1 and callsFor(RPAWN2)==1)
    ''',
    'dead bot is pending then initialized once when ready': r'''
      RPAWN.dead=true;local r=goodBot(true);assert(r.pendingCount==1 and callsFor(RPAWN)==0)
      RPAWN.dead=false;goodBot(true);assert(callsFor(RPAWN)==1)
    ''',
    'duplicate native roster entry is rejected before initialization': r'''
      GS.PlayerArray[4]=RPS;local ok=run(true);assert(not ok and #initCalls==0)
    ''',
    'guest local controller cannot perform bot authority repairs': r'''
      PC.authority=false;local ok=run(true);assert(not ok and #initCalls==0 and #scaleCalls==0)
    ''',
    'foreign manager owner rejects initialization': r'''
      RPAWN.SkinDataManager.owner=PAWN;local ok=run(true);assert(not ok and #initCalls==0)
    ''',
    'unrelated AI class leaves bot pending': r'''
      RPC.kind='OtherController';local r=goodBot(true);assert(r.pendingCount==1 and callsFor(RPAWN)==0)
    ''',
    'wrong AI possession leaves bot pending': r'''
      RPC.Pawn=PAWN;local r=goodBot(true);assert(r.pendingCount==1 and callsFor(RPAWN)==0)
    ''',
    'foreign level owning world leaves bot pending': r'''
      RPAWN.level=object(900,'Level','/OtherLevel');RPAWN.level.OwningWorld=object(901,'World','/OtherWorld')
      local r=goodBot(true);assert(r.pendingCount==1 and callsFor(RPAWN)==0)
    ''',
    'owner replacement during preflight rejects before InitData': r'''
      categoryCallback=function(pawn)if pawn==RPAWN then RPC.Pawn=PAWN end end
      local ok=run(true);assert(not ok and #initCalls==0 and #scaleCalls==0)
    ''',
    'world revoked during preflight rejects before InitData': r'''
      categoryCallback=function()ADMITTED=false end
      local ok=run(true);assert(not ok and #initCalls==0 and #scaleCalls==0)
    ''',
    'team change during preflight rejects before InitData': r'''
      categoryCallback=function(pawn)if pawn==RPAWN then RPS.AssignedTeam=2 end end
      local ok=run(true);assert(not ok and #initCalls==0)
    ''',
    'pawn replacement during InitData stops later cosmetic writes': r'''
      initCallback=function(pawn)if pawn==RPAWN then replacedBot()end end
      local ok=run(true);assert(not ok and #initCalls==1 and #scaleCalls==0 and #helperCalls==0)
    ''',
    'world revoked during InitData stops later cosmetic writes': r'''
      initCallback=function()ADMITTED=false end
      local ok=run(true);assert(not ok and #initCalls==1 and #scaleCalls==0 and #helperCalls==0)
    ''',
    'reentrant same target initialization cannot duplicate native call': r'''
      local nested
      initCallback=function()if nested==nil then nested=select(1,run(true))end end
      goodBot(true);assert(nested==false and #initCalls==2 and #scaleCalls==2)
    ''',
    'InitData error is latched and never retried': r'''
      initCallback=function()error('native callback failure')end
      assert(not select(1,run(true)));initCallback=nil
      assert(not select(1,run(true)));assert(#initCalls==1 and #scaleCalls==0)
    ''',
    'scope revoked after mesh setter prevents adjustment publication': r'''
      scaleCallback=function()ADMITTED=false end
      local ok=run(true);assert(not ok and #scaleCalls==1 and RPAWN.DidMeshAdjustment==false and #helperCalls==0)
    ''',
    'roster removal during preflight rejects before initialization': r'''
      categoryCallback=function(pawn)if pawn==RPAWN then GS.PlayerArray[2]=RPS2;GS.PlayerArray[3]=nil end end
      local ok=run(true);assert(not ok and #initCalls==0 and #scaleCalls==0)
    ''',
    'destroying bot during preflight rejects before initialization': r'''
      categoryCallback=function(pawn)if pawn==RPAWN then RPAWN.destroying=true end end
      local ok=run(true);assert(not ok and #initCalls==0 and #scaleCalls==0)
    ''',
    'roster removal during InitData stops resize and nameplate work': r'''
      initCallback=function(pawn)if pawn==RPAWN then GS.PlayerArray[2]=RPS2;GS.PlayerArray[3]=nil end end
      local ok=run(true);assert(not ok and #initCalls==1 and #scaleCalls==0 and #helperCalls==0)
    ''',
    'PlayerState starts destruction during InitData stops resize and nameplate work': r'''
      initCallback=function(pawn)if pawn==RPAWN then RPS.destroying=true end end
      local ok=run(true);assert(not ok and #initCalls==1 and #scaleCalls==0 and #helperCalls==0)
    ''',
    'roster exceeding bound during preflight rejects before initialization': r'''
      categoryCallback=function()GS.PlayerArray.GetArrayNum=function()return 65 end end
      local ok=run(true);assert(not ok and #initCalls==0 and #scaleCalls==0)
    ''',
    'foreign manager introduced during InitData stops subsequent operations': r'''
      initCallback=function(pawn)if pawn==RPAWN then RPAWN.SkinDataManager.owner=PAWN end end
      local ok=run(true);assert(not ok and #initCalls==1 and #scaleCalls==0 and #helperCalls==0)
    ''',
}

if __name__ == '__main__':
    results = []
    for title, body in CASES.items():
        lua = LuaRuntime(unpack_returned_tuples=True)
        try:
            lua.execute(SETUP)
            lua.globals().M = lua.execute(SOURCE_BYTES.decode('utf-8'))
            lua.execute('prepareBots()\n' + body)
            results.append({'case': title, 'pass': True})
        except Exception as exc:
            results.append({'case': title, 'pass': False, 'error': str(exc)})
    output = {'source': str(SOURCE_PATH), 'sha256': hashlib.sha256(SOURCE_BYTES).hexdigest(),
              'passed': sum(r['pass'] for r in results), 'total': len(results), 'cases': results}
    print(json.dumps(output, indent=2))
    sys.exit(0 if output['passed'] == output['total'] else 1)
