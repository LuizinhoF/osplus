"""Actual picker closures retain only two native class objects across travel."""
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'.codex-work/re-python'))
from lupa.lua54 import LuaRuntime
SOURCE=ROOT/'mod/OSPlus/scripts/practice_ui.lua'
SETUP=r'''
objects={};unloaded={};actors={};nextId=0;loads=0;spawns=0;lookups=0;scans=0;referenceWrites=0
ACTOR='/Game/Mods/OSPlusPracticeUI/ModActor.ModActor_C'
PICKER='/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker_C'
function obj(p)
 p=p or{};nextId=nextId+1;p.address=p.address or nextId;p.path=p.path or('/object'..nextId);p.valid=true;objects[p.path]=p
 function p:IsValid()return self.valid end
 function p:GetAddress()return self.address end
 function p:GetFullName()return 'Object '..self.path end
 function p:IsAnyClass()return self.classObject==true end
 function p:IsA(c)return self.classObject and c.path=='/Script/Engine.BlueprintGeneratedClass'end
 function p:GetClass()return self.cls end
 function p:GetWorld()return self.world end
 function p:GetOwner()return self.owner end
 function p:GetOwningPlayer()return self.owner end
 function p:SetOwner(owner)self.owner=owner end
 function p:IsLocalController()return not self.remote end
 function p:IsActorBeingDestroyed()return self.destroying==true end
 return p
end
function array(values)
 local a=values or{};function a:GetArrayNum()return countOverride or #self end
 return setmetatable(a,{__newindex=function(t,k,v)
  referenceWrites=referenceWrites+1;if not dropWrite then rawset(t,k,v)end
  if onReference then onReference(k,v)end
 end})
end
AC=obj{path=ACTOR,classObject=true};WC=obj{path=PICKER,classObject=true}
obj{path='/Script/Engine.BlueprintGeneratedClass',classObject=true}
world=obj();pc=obj{world=world};pc.PlayerState=obj();gi=obj{world=world,ReferencedObjects=array()}
view=obj{world=world,GameInstance=gi};ctx={world=world,pc=pc,ps=pc.PlayerState,ready=true,revision=1}
function pinned(cls)
 for i=1,#gi.ReferencedObjects do if gi.ReferencedObjects[i]==cls then return true end end;return false
end
function newWorld()
 world=obj();pc=obj{world=world};pc.PlayerState=obj();gi.world=world;view.world=world
 ctx={world=world,pc=pc,ps=pc.PlayerState,ready=true,revision=ctx.revision+1}
 function world:SpawnActor(cls,...)
  assert(pinned(AC)and pinned(WC),'spawn before class retention');spawns=spawns+1
  local a=obj{cls=cls,world=self};actors[#actors+1]=a;return a
 end
end
newWorld()
local gameplay={GetPlayerController=function(_,w,n)return w==world and pc or nil end}
local kismet={}
objects['/Script/Engine.KismetSystemLibrary:IsValid']=function(_,o)return o and o.valid and o.nativeValid~=false end
objects['/Script/AssetRegistry.Default__AssetRegistryHelpers']={GetAsset=function(_,data)
 loads=loads+1;local p=data.PackageName..'.'..data.AssetName
 local c=unloaded[p];objects[p]=c;if onLoad then onLoad(p)end;return c
end}
package.loaded.UEHelpers={GetGameViewportClient=function()return view end,GetGameplayStatics=function()return gameplay end,
 GetKismetSystemLibrary=function()return kismet end,FindOrAddFName=function(s)return s end}
package.loaded.practice_catalog={}
function StaticFindObject(p)lookups=lookups+1;return objects[p]end
function FindAllOf(c)scans=scans+1;assert(c=='ModActor_C');return actors end
function RegisterHook()end
function up(fn,wanted)
 for i=1,100 do local name,v=debug.getupvalue(fn,i);if name==wanted then return v,i end;if not name then break end end
 error('missing actual closure '..wanted)
end
M=assert(load(SOURCE,'practice_ui.lua','t'))()
M.init{context=function()return ctx end,chooseCharacter=function()end,chooseAwakening=function()end,chooseMap=function()end,log=function()end}
TICK=up(M.tick,'tick');MOUNT=up(TICK,'mount');ENSURE=up(MOUNT,'ensurePresentationActor')
RETAIN=up(ENSURE,'retainPresentationClasses');RETAINED=up(MOUNT,'retainedClass');LIVE=up(TICK,'livePicker')
function retain()RETAIN(world,pc)end
function cold(p)unloaded[p]=objects[p];objects[p]=nil end
function scalarOnly(t)
 for _,v in pairs(t)do assert(type(v)=='string'or type(v)=='number'or type(v)=='table');if type(v)=='table'then scalarOnly(v)end end
end
'''
CASES={
 'module init does no class loads inventory or reference writes':"assert(loads==0 and scans==0 and referenceWrites==0 and lookups==0)",
 'both exact classes retained before first actor spawn':"local a=ENSURE(ctx);assert(a.owner==pc and spawns==1 and #gi.ReferencedObjects==2 and pinned(AC)and pinned(WC))",
 'two cold classes retained in exact order':"cold(ACTOR);cold(PICKER);retain();assert(loads==2 and gi.ReferencedObjects[1]==AC and gi.ReferencedObjects[2]==WC)",
 'existing references retain their order including engine-invalid entry':"local a=obj();local dead=obj();dead.nativeValid=false;gi.ReferencedObjects=array{a,dead};retain();assert(#gi.ReferencedObjects==4 and gi.ReferencedObjects[1]==a and gi.ReferencedObjects[2]==dead and gi.ReferencedObjects[3]==AC and gi.ReferencedObjects[4]==WC)",
 'existing exact references are not duplicated or reordered':"local a=obj();gi.ReferencedObjects=array{WC,a,AC};retain();assert(#gi.ReferencedObjects==3 and referenceWrites==0)",
 'only missing class appended':"gi.ReferencedObjects=array{WC};retain();assert(#gi.ReferencedObjects==2 and gi.ReferencedObjects[2]==AC)",
 'twenty map transitions keep same two classes':"ENSURE(ctx);for i=1,20 do newWorld();ENSURE(ctx)end;assert(spawns==21 and referenceWrites==2 and #gi.ReferencedObjects==2)",
 'repeated preparation uses no registry inventory or reference writes':"retain();local n=lookups;for i=1,100 do retain()end;assert(loads==0 and scans==0 and referenceWrites==2 and lookups>n)",
 'receipt contains only detached scalar identities':"retain();scalarOnly(up(RETAIN,'retainedClasses'))",
 'foreign local controller is rejected before load or append':"pc.remote=true;assert(not pcall(retain));assert(referenceWrites==0 and loads==0)",
 'wrong game instance world rejected before append':"gi.world=obj();assert(not pcall(retain));assert(referenceWrites==0)",
 'game instance replacement fails before new actor spawn':"ENSURE(ctx);view.GameInstance=obj{world=world,ReferencedObjects=array()};assert(not pcall(ENSURE,ctx));assert(spawns==1 and referenceWrites==2)",
 'GI replacement during first cold load prevents ledger mutation':"cold(ACTOR);onLoad=function()view.GameInstance=obj{world=world,ReferencedObjects=array()}end;assert(not pcall(retain));assert(referenceWrites==0)",
 'partial success remains native-owned if second load loses context':"cold(PICKER);onLoad=function()view.GameInstance=obj{world=world,ReferencedObjects=array()}end;assert(not pcall(retain));assert(#gi.ReferencedObjects==1 and gi.ReferencedObjects[1]==AC and spawns==0)",
 'world replacement inside reference append prevents publication':"onReference=function()newWorld()end;assert(not pcall(retain));assert(up(RETAIN,'retainedClasses')==nil and spawns==0)",
 'missing class fails without spawn':"objects[ACTOR]=nil;assert(not pcall(ENSURE,ctx));assert(spawns==0 and referenceWrites==0)",
 'same-name nonclass object rejected':"AC.classObject=false;assert(not pcall(retain));assert(referenceWrites==0)",
 'failed reference append never publishes retention receipt':"dropWrite=true;assert(not pcall(ENSURE,ctx));assert(spawns==0 and #gi.ReferencedObjects==0 and up(RETAIN,'retainedClasses')==nil)",
 'reference ledger bound is enforced':"countOverride=4096;assert(not pcall(retain));assert(referenceWrites==0 and spawns==0)",
 'nested preparation cannot duplicate references':"cold(ACTOR);onLoad=function()assert(not pcall(retain))end;retain();assert(referenceWrites==2 and #gi.ReferencedObjects==2)",
 'same-path replacement actor class refused before adoption or spawn':"retain();objects[ACTOR]=obj{path=ACTOR,classObject=true};assert(not pcall(ENSURE,ctx));assert(spawns==0)",
 'same-path replacement picker class rejected before Lua field use':"retain();local c=obj{path=PICKER,classObject=true};assert(not pcall(RETAINED,c,PICKER,world,pc))",
 'live picker rejects replaced class before returning wrapper':"retain();local w=obj{world=world,owner=pc,cls=obj{path=PICKER,classObject=true}};local _,i=up(LIVE,'state');debug.setupvalue(LIVE,i,{world=world.address,pc=pc.address,widgetPath=w.path});assert(not pcall(LIVE,world,pc))",
 'unequal wrappers sharing native identities remain accepted':"retain();local proxy=setmetatable({},{__index=WC});RETAINED(proxy,PICKER,world,pc)",
}
rows=[];src=SOURCE.read_text(encoding='utf-8-sig')
for name,body in CASES.items():
 lua=LuaRuntime(unpack_returned_tuples=True);lua.globals().SOURCE=src
 try:lua.execute(SETUP);lua.execute(body);rows.append({'name':name,'passed':True})
 except Exception as e:rows.append({'name':name,'passed':False,'error':str(e)})
out={'source':str(SOURCE),'source_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
 'fixture_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'passed':sum(x['passed'] for x in rows),'total':len(rows),'cases':rows,
 'limits':'Actual Lua closures with engine doubles; no new live-travel or retained-FProperty acceptance claim.'}
p=ROOT/'.codex-work/practice-20260927/terrain-r32/ui-class-retention-fixtures.json';p.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
raise SystemExit(0 if out['passed']==out['total']else 1)
