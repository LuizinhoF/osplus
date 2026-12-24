"""Execute the actual data-driven lifecycle audio module against native boundaries."""
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.codex-work/re-python'))
from lupa import LuaRuntime

SOURCE = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_actor_audio.lua'
RECIPES = ROOT / 'mod/OmegaStrikersExplorer/scripts/local_practice_actor_audio_recipes.lua'
SETUP = r'''
hooks={};calls={};objects={};active=true;nextId=100;boundary=nil;loadCount=0;registerCount=0
function obj(path,address)
 local o={path=path,address=address or path,valid=true}
 function o:IsValid()return self.valid end
 function o:GetAddress()return self.address end
 function o:GetFullName()return 'Object '..self.path end
 function o:GetOwner()return self.owner end
 objects[path]=o;return o
end
pawn=obj('/pawn',1)
function pawn:GetNiagaraTemplate(id,out)
 if boundary then boundary('template')end
 out.OutTemplate=templateAvailable==false and nil or obj('/template')
 return templateAvailable~=false
end
function RegisterHook(path,callback)registerCount=registerCount+1;assert(not hooks[path]);hooks[path]=callback end
function find(path)
 if boundary then boundary('find',path)end
 if missing==path then return nil end
 return objects[path] or obj(path)
end
function actor(class,address)
 local a=obj('/actor/'..tostring(address or 2),address or 2);a.class=obj(class);a.pawn=pawn;a.allowed=true
 a.TotalLifeTime=2;a.NiagaraId='authored';a.PredictedImpactPoint={X=11,Y=12,Z=13}
 function a:GetClass()return self.class end
 function a:K2_GetActorLocation()return {X=1,Y=2,Z=3}end
 function a:GetActorForwardVector()return {X=0,Y=1,Z=0}end
 a.Ak=obj(a.path..'/Ak');a.Ak.owner=a
 return a
end
function byKey(key)for _,r in ipairs(R)do if r.key==key then return r end end;error(key)end
function fire(key,a)local r=byKey(key);hooks[r.class..':'..r.event](a)end
function made(key,address)return actor(byKey(key).class,address)end
function count(key)local n=0;for _,x in ipairs(calls)do if x.path:find(key,1,true)then n=n+1 end end;return n end
function row(key)for _,x in ipairs(A.status().recipes)do if x.key==key then return x end end end
D={valid=function(o)return o and o.valid==true end,objectPath=function(o)return o.path end,
 loadClass=function(path)loadCount=loadCount+1;find(path)end,
 resolve=function(a,ending)if boundary then boundary('resolve',a,ending)end;return a.allowed and a.pawn or nil end,
 active=function()return active end,findObject=find,
 invoke=function(path,...)
  local args={...};local item={path=path,args=args};calls[#calls+1]=item
  if boundary then boundary('invoke',path,args)end
  if throwCall then error('uncertain dispatch')end
  if path:find('ExecuteActionOnPlayingID',1,true)then return end
  nextId=nextId+1;return zeroId and 0 or nextId
 end}
'''

CASES = {
    'Nao healburst is a single source-location cue independent of Niagara': '''
      A.start();templateAvailable=false;local a=made('nao_healdash_impact')
      fire('nao_healdash_impact',a);fire('nao_healdash_impact',a)
      assert(#calls==1 and calls[1].path:match('AkEventLocation$'))
      assert(calls[1].args[2].path:find('sfx_cha_healer_healdash_healburst',1,true))
      assert(calls[1].args[3].X==1 and calls[1].args[3].Z==3)
      assert(calls[1].args[4]==pawn and calls[1].args[5]==a and A.status().loops==0)
    ''',
    'Nao healburst rejects an unadmitted actor and unknown descendant': '''
      A.start();local a=made('nao_healdash_impact');a.allowed=false
      fire('nao_healdash_impact',a)
      a=made('nao_healdash_impact',3);a.class=obj('/UnknownHealBurstChild')
      fire('nao_healdash_impact',a);assert(#calls==0 and row('nao_healdash_impact').rejected==2)
    ''',
    'Juno audited data-only skin children inherit the same launch cue': '''
      A.start();local i=1
      for class in pairs(byKey('juno_friends_launch').derived)do
       local a=made('juno_friends_launch',100+i);a.class=obj(class);a.FloorLocation={X=1,Y=2,Z=3}
       fire('juno_friends_launch',a);fire('juno_friends_launch',a);i=i+1 end
      assert(i==3 and #calls==2 and row('juno_friends_launch').duplicates==2)
      local a=made('juno_friends_launch',200);a.class=obj('/UnreviewedChild');a.FloorLocation={X=1,Y=2,Z=3}
      fire('juno_friends_launch',a);assert(#calls==2 and row('juno_friends_launch').rejected==1)
    ''',
    'Luna impact uses cosmetic floor trace and preserves server damage location': '''
      A.start();local a=made('luna_rocket_begin');a.OverlapLocation={X=91,Y=92,Z=93}
      fire('luna_rocket_begin',a);calls={};local original=D.invoke
      D.invoke=function(p,...)
       local args={...};if p:match('FindFloorLocation$')then
        assert(args[2]==a and args[3].Z==503 and args[4].Z==-997)
        args[5].X=31;args[5].Y=32;args[5].Z=33;return true end
       return original(p,...) end
      fire('luna_rocket_impact',a);fire('luna_rocket_impact',a)
      assert(#calls==1 and calls[1].args[3].X==31 and calls[1].args[3].Z==35)
      assert(calls[1].args[2].path:find('bigRocket_impact',1,true) and a.OverlapLocation.Z==93)
    ''',
    'Luna missing floor uses unchanged predicted point without Niagara gate': '''
      A.start();local a=made('luna_rocket_begin');fire('luna_rocket_begin',a);calls={}
      templateAvailable=false;local original=D.invoke
      D.invoke=function(p,...)if p:match('FindFloorLocation$')then return false end;return original(p,...)end
      fire('luna_rocket_impact',a)
      assert(#calls==1 and calls[1].args[3].X==11 and calls[1].args[3].Z==13)
    ''',
    'Luna owner change during floor query stops impact audio': '''
      A.start();local a=made('luna_rocket_begin');fire('luna_rocket_begin',a);calls={}
      local original=D.invoke
      D.invoke=function(p,...)if p:match('FindFloorLocation$')then a.allowed=false;return false end;return original(p,...)end
      fire('luna_rocket_impact',a);assert(#calls==0 and row('luna_rocket_impact').rejected==1)
    ''',
    'Octavia charge retains skin template admission and source location': '''
      A.start();local a=made('octavia_bassdrop_charge');a.BassDropPulseVFX='BassDropAnchor'
      templateAvailable=false;fire('octavia_bassdrop_charge',a);assert(#calls==0)
      templateAvailable=true;a=made('octavia_bassdrop_charge',3);a.BassDropPulseVFX='BassDropAnchor'
      fire('octavia_bassdrop_charge',a);fire('octavia_bassdrop_charge',a)
      assert(#calls==1 and calls[1].path:match('AkEventLocation$'))
      assert(calls[1].args[3].X==1 and calls[1].args[3].Z==3 and calls[1].args[4]==pawn)
      assert(calls[1].args[2].path:find('sfx_cha_octavia_bassdrop_charge',1,true))
    ''',
    'Juno launch uses floor plus three without depending on Niagara lookup': '''
      A.start();templateAvailable=false;local a=made('juno_friends_launch')
      a.FloorLocation={X=21,Y=22,Z=23};fire('juno_friends_launch',a)
      assert(#calls==1 and calls[1].args[3].X==21 and calls[1].args[3].Y==22 and calls[1].args[3].Z==26)
      assert(a.FloorLocation.Z==23 and calls[1].args[4]==pawn and calls[1].args[5]==a)
    ''',
    'Juno invalid floor cannot invent an audio position': '''
      A.start();local a=made('juno_friends_launch');a.FloorLocation={X=0/0,Y=2,Z=3}
      fire('juno_friends_launch',a);assert(#calls==0 and row('juno_friends_launch').failures==1)
    ''',
    'Mako loop emits from admitted instigator and retires only captured ID with native fade': '''
      A.start();local a=made('mako_drumroll_begin');fire('mako_drumroll_begin',a);fire('mako_drumroll_begin',a)
      assert(#calls==1 and calls[1].args[3]==pawn and calls[1].args[4]==pawn and calls[1].args[5]==a)
      assert(calls[1].args[2].path:find('sfx_cha_drumoni_drumroll_activate',1,true) and A.status().loops==1)
      fire('mako_drumroll_end',a);assert(#calls==2 and A.status().loops==0)
      assert(calls[2].args[2]==0 and calls[2].args[3]==101 and calls[2].args[4]==450 and calls[2].args[5]==0)
    ''',
    'Octavia pulse emits once per pulse actor from its admitted instigator': '''
      A.start();local a=made('octavia_bassdrop_begin');fire('octavia_bassdrop_begin',a);fire('octavia_bassdrop_begin',a)
      fire('octavia_bassdrop_begin',made('octavia_bassdrop_begin',3))
      assert(#calls==2 and A.status().loops==0 and calls[1].args[3]==pawn and calls[1].args[4]==pawn and calls[1].args[5]==a)
      assert(calls[1].args[2].path:find('sfx_cha_octavia_bassdrop_pulse',1,true))
    ''',
    'Mako missing VFX template does not suppress independent native audio': '''
      A.start();templateAvailable=false;fire('mako_drumroll_begin',made('mako_drumroll_begin'))
      assert(#calls==1 and A.status().loops==1)
    ''',
    'Mako old owner destruction still retires captured loop without new audio': '''
      A.start();local a=made('mako_drumroll_begin');fire('mako_drumroll_begin',a);a.allowed=false
      fire('mako_drumroll_end',a);assert(#calls==2 and A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
    ''',
    'Mako return interrupted by Stop retires newly returned loop ID': '''
      A.start();local a=made('mako_drumroll_begin');boundary=function(k,path)
       if k=='invoke' and path:find('AkEventActorWithInstigator',1,true)then A.stop()end end
      fire('mako_drumroll_begin',a);assert(#calls==2 and A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
    ''',
    'instigator changed during cue lookup cannot emit on stale pawn': '''
      A.start();local a=made('octavia_bassdrop_begin');boundary=function(k,path)
       if k=='find'and path:find('sfx_cha_octavia_bassdrop_pulse',1,true)then a.pawn=obj('/nextpawn',99)end end
      fire('octavia_bassdrop_begin',a);assert(#calls==0 and row('octavia_bassdrop_begin').rejected==1)
    ''',
    'Asher creation loop uses exact conversion event and owned end receipt': '''
      A.start();local a=made('asher_creation_loop');fire('asher_creation_loop',a);fire('asher_creation_loop',a)
      assert(#calls==1 and A.status().loops==1 and row('asher_creation_loop').duplicates==1)
      assert(calls[1].args[2].path:find('pathcarver_arrow_loop',1,true) and calls[1].args[3]==a)
      fire('asher_creation_end',a);assert(#calls==2 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
    ''',
    'Asher destructor without conversion never emits an invented end cue': '''
      A.start();fire('asher_creation_end',made('asher_creation_loop'));assert(#calls==0)
    ''',
    'Asher conversion loop is retired when owning pawn has departed': '''
      A.start();local a=made('asher_creation_loop');fire('asher_creation_loop',a);a.allowed=false
      fire('asher_creation_end',a);assert(#calls==2 and A.status().loops==0 and count('ExecuteActionOnPlayingID')==1)
    ''',
    'uncertain hook registration is not retried after restart': '''
      local old=RegisterHook;local attempts=0
      RegisterHook=function(path,callback)attempts=attempts+1;old(path,callback);error('after registration')end
      assert(not A.start());assert(attempts==#R);A.stop();assert(not A.start());assert(attempts==#R)
    ''',
    'class load failure before hook registration can be retried': '''
      local old=D.loadClass;D.loadClass=function()error('not loaded yet')end
      assert(not A.start());assert(registerCount==0);A.stop();D.loadClass=old
      assert(A.start());assert(registerCount==#R)
    ''',
    'full receipt table still retires loops then admits new casts': '''
      A.start();local actors={};for i=1,256 do actors[i]=made('finii_cyclone_begin',1000+i);fire('finii_cyclone_begin',actors[i])end
      assert(A.status().loops==256);fire('finii_cyclone_begin',made('finii_cyclone_begin',2000));assert(A.status().loops==256)
      fire('finii_cyclone_end',actors[2]);assert(A.status().loops==255)
      fire('finii_cyclone_end',actors[2]);assert(row('finii_cyclone_end').duplicates==1)
      fire('finii_cyclone_begin',made('finii_cyclone_begin',2001));assert(A.status().loops==256)
      A.stop();assert(A.status().loops==0)
    ''',
    'full receipt table with departed owner still stops captured loop': '''
      A.start();local actors={};for i=1,256 do actors[i]=made('finii_cyclone_begin',1000+i);fire('finii_cyclone_begin',actors[i])end
      actors[1].allowed=false;fire('finii_cyclone_end',actors[1]);assert(A.status().loops==255)
    ''',
    'all exact class events installed once across restart': '''
      assert(A.start());assert(registerCount==#R);A.stop();assert(A.start());assert(registerCount==#R)
    ''',
    'Blast restores actor loop and component launch exact cues and owner': '''
      A.start();local a=made('kai_blast_begin');fire('kai_blast_begin',a)
      assert(#calls==2 and A.status().loops==1)
      assert(calls[1].path:match('AkEventActorWithInstigator$') and calls[1].args[3]==a)
      assert(calls[2].path:match('AkEventComponentWithInstigator$') and calls[2].args[3]==a.Ak)
      assert(calls[1].args[4]==pawn and calls[1].args[5]==a and row('kai_blast_begin').returned==2)
    ''',
    'duplicate same Begin is suppressed but new actor accepted': '''
      A.start();local a=made('kai_blast_begin');fire('kai_blast_begin',a);fire('kai_blast_begin',a)
      fire('kai_blast_begin',made('kai_blast_begin',3));assert(#calls==4 and row('kai_blast_begin').duplicates==1)
    ''',
    'same address different object path is a new identity': '''
      A.start();local a=made('estelle_volley_begin');fire('estelle_volley_begin',a);a.path='/replacement'
      fire('estelle_volley_begin',a);assert(#calls==2)
    ''',
    'wrong exact class is rejected before dispatch': '''
      A.start();fire('kai_blast_begin',made('kai_big_blast_begin'));assert(#calls==0)
      assert(row('kai_blast_begin').rejected==1)
    ''',
    'provider excludes guest stale owner bot or foreign world': '''
      A.start();local a=made('kai_blast_begin');a.allowed=false;fire('kai_blast_begin',a)
      assert(#calls==0 and row('kai_blast_begin').rejected==1)
    ''',
    'inactive coordinator and stopped module dispatch nothing': '''
      A.start();local a=made('kai_blast_begin');active=false;fire('kai_blast_begin',a)
      active=true;A.stop();fire('kai_blast_begin',a);assert(#calls==0)
    ''',
    'BigBlast preserves template gate for loop': '''
      A.start();templateAvailable=false;fire('kai_big_blast_begin',made('kai_big_blast_begin'))
      assert(#calls==0 and row('kai_big_blast_begin').rejected==1)
    ''',
    'Barrage ripple survives unavailable template while delayed destination calls do not': '''
      A.start();templateAvailable=false;fire('dubu_barrage_begin',made('dubu_barrage_begin'))
      assert(#calls==1 and row('dubu_barrage_begin').returned==1 and row('dubu_barrage_begin').rejected==2)
    ''',
    'Barrage destination uses authored speed lifetime and forward vector': '''
      A.start();fire('dubu_barrage_begin',made('dubu_barrage_begin'));assert(#calls==3)
      assert(calls[2].args[3].X==1 and calls[2].args[3].Y==2002 and calls[2].args[3].Z==3)
      assert(calls[3].args[2].path:find('shieldslam_cook',1,true))
    ''',
    'Luna and Vyce buildup use predicted impact plus two': '''
      A.start();for i,key in ipairs({'luna_rocket_begin','vyce_secondary_begin'})do
       fire(key,made(key,i+10));local p=calls[i].args[3];assert(p.X==11 and p.Y==12 and p.Z==15)
      end
    ''',
    'Kai exact shipping end cue retires owned loop without extra immediate stop': '''
      A.start();local a=made('kai_blast_begin');fire('kai_blast_begin',a);fire('kai_blast_end',a)
      assert(#calls==3 and A.status().loops==0 and calls[3].args[2].path:find('bigBlast_loop_stop',1,true))
      fire('kai_blast_end',a);assert(#calls==3)
    ''',
    'end without recorded begin does not replay': '''
      A.start();fire('kai_blast_end',made('kai_blast_begin'));assert(#calls==0)
    ''',
    'old pawn or lost ownership destruction retires only previously owned loop': '''
      A.start();local a=made('kai_blast_begin');fire('kai_blast_begin',a);a.allowed=false
      fire('kai_blast_end',a);assert(#calls==3 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
    ''',
    'missing end cue falls back to captured loop ID cleanup': '''
      A.start();local a=made('kai_blast_begin');fire('kai_blast_begin',a)
      missing=byKey('kai_blast_end').steps[1].cue;fire('kai_blast_end',a)
      assert(#calls==3 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
    ''',
    'failed end cue cannot abandon captured loop': '''
      A.start();local a=made('kai_blast_begin');fire('kai_blast_begin',a);zeroId=true;fire('kai_blast_end',a)
      assert(#calls==4 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
    ''',
    'Finii loop and spawn have native location and destruction fade': '''
      A.start();local a=made('finii_cyclone_begin');fire('finii_cyclone_begin',a);fire('finii_cyclone_end',a)
      assert(#calls==3 and calls[1].args[3].Y==2 and calls[2].args[3].Z==3)
      local args=calls[3].args;assert(args[2]==0 and args[3]==101 and args[4]==400 and args[5]==6)
      assert(A.status().loops==0)
    ''',
    'Stop retires only captured playing IDs without UObject ownership calls': '''
      A.start();fire('kai_blast_begin',made('kai_blast_begin'));pawn.valid=false;active=false
      assert(A.stop());assert(count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
      assert(A.stop());assert(count('ExecuteActionOnPlayingID')==1)
    ''',
    'missing cue fails one actor once no uncertain same actor retry': '''
      A.start();missing=byKey('estelle_volley_begin').steps[1].cue;local a=made('estelle_volley_begin')
      fire('estelle_volley_begin',a);fire('estelle_volley_begin',a)
      assert(#calls==0 and row('estelle_volley_begin').failures==1 and row('estelle_volley_begin').duplicates==1)
    ''',
    'missing or foreign component does not issue audio': '''
      A.start();local a=made('kai_big_blast_begin');a.Ak.owner=made('kai_big_blast_begin',99)
      fire('kai_big_blast_begin',a);assert(#calls==0 and row('kai_big_blast_begin').failures==1)
    ''',
    'nonfinite source location rejected': '''
      A.start();local a=made('vyce_secondary_begin');a.PredictedImpactPoint.Z=0/0
      fire('vyce_secondary_begin',a);assert(#calls==0 and row('vyce_secondary_begin').failures==1)
    ''',
    'zero playing ID rejected and not retained': '''
      A.start();zeroId=true;fire('kai_big_blast_begin',made('kai_big_blast_begin'))
      assert(A.status().loops==0 and row('kai_big_blast_begin').rejected==1 and row('kai_big_blast_begin').returned==0)
    ''',
    'native reentrant notification cannot replay': '''
      A.start();local a=made('kai_blast_begin');boundary=function(k)if k=='invoke'then fire('kai_blast_begin',a)end end
      fire('kai_blast_begin',a);assert(#calls==2)
    ''',
    'Stop during native loop return retires just returned ID and prevents next sound': '''
      A.start();local a=made('kai_blast_begin');boundary=function(k,path)
       if k=='invoke'and path:find('AkEvent',1,true)then A.stop()end end
      fire('kai_blast_begin',a);assert(#calls==2 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0)
    ''',
    'owner replacement during cue lookup prevents dispatch': '''
      A.start();local a=made('kai_blast_begin');boundary=function(k,path)
       if k=='find'and path:find('sfx_cha_kai_blast_loop',1,true)then a.pawn=obj('/newpawn',99)end end
      fire('kai_blast_begin',a);assert(#calls==0 and row('kai_blast_begin').rejected==1)
    ''',
    'owner changes after first sound prevents remainder of sequence': '''
      A.start();local a=made('kai_blast_begin');boundary=function(k)if k=='invoke'then a.allowed=false end end
      fire('kai_blast_begin',a);assert(#calls==2 and count('ExecuteActionOnPlayingID')==1 and A.status().loops==0 and row('kai_blast_begin').rejected==1)
    ''',
    'uncertain dispatch cannot replay same actor': '''
      A.start();throwCall=true;local a=made('estelle_volley_begin');fire('estelle_volley_begin',a)
      throwCall=false;fire('estelle_volley_begin',a);assert(#calls==1 and row('estelle_volley_begin').failures==1)
    ''',
    'no idle work and status exposes primitive counters only': '''
      A.start();local before=loadCount;for i=1,100 do local s=A.status();assert(#s.recipes==#R)end
      assert(loadCount==before and #calls==0)
    ''',
}

def run():
    results=[]
    for name, code in CASES.items():
        try:
            lua=LuaRuntime(unpack_returned_tuples=True)
            registry=lua.execute(RECIPES.read_text(encoding='utf-8'))
            lua.globals().R=registry
            lua.execute("package.preload.local_practice_actor_audio_recipes=function()return R end")
            module=lua.execute(SOURCE.read_text(encoding='utf-8'))
            lua.globals().M=module
            lua.execute(SETUP+"\nA=M.new(D)\n"+code)
            results.append(dict(name=name,passed=True))
        except Exception as e:
            results.append(dict(name=name,passed=False,error=str(e)))
    report=dict(sourceSha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        recipesSha256=hashlib.sha256(RECIPES.read_bytes()).hexdigest(),cases=results,
        passed=sum(r['passed'] for r in results),failed=sum(not r['passed'] for r in results))
    print(json.dumps(report,indent=2))
    return int(bool(report['failed']))

if __name__=='__main__':
    raise SystemExit(run())
