"""Native knockback/direct hit POST admission and POD forwarding; not visual acceptance."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
HIT='/Script/Prometheus.PMCharacter:SpawnHitEffects'
KNOCKBACK='/Script/Prometheus.PMCharacter:ApplyKnockBackResults_Multicast'
HIT_CLASS='/Script/Prometheus.PMCharacter'
registry[HIT_CLASS]=object(1900,'Class',HIT_CLASS)
postHooks={};hitCalls={}
baseRegister=RegisterHook
function RegisterHook(path,pre,post)
 baseRegister(path,pre);postHooks[path]=post
end
function qualify(pawn,ps)
 function pawn:IsA(cls)return cls==registry[HIT_CLASS] and not self.notCharacter end
 function pawn:IsFullyInitialized()return not self.uninitialized end
 function ps:GetPawn()return self.pawn end
 function ps:IsABot()return self.bot==true end
 ps.pawn=pawn
end
qualify(PAWN,PS)
BPS=object(1901,'PlayerState_Game_C','/Test/BotPS');BPS.bot=true
BOT=object(1902,'Character_Base_C','/Test/Bot');BOT.PlayerState=BPS
qualify(BOT,BPS)
GS.PlayerArray={PS,BPS,GetArrayNum=function(self)return #self end}
HELPER.CharacterHitResult=0
function installHelper(path)
 registry[path..':OSPlus_RenderCharacterHit']=fn(path..':OSPlus_RenderCharacterHit',function(self,target,instigator,direction,id,hitType)
  assert(self==HELPER)
  hitCalls[#hitCalls+1]={target=target,instigator=instigator,direction=direction,id=id:ToString(),hitType=hitType}
  if hitBoundary then hitBoundary()end
  self.CharacterHitResult=hitResult or 1
 end)
end
installHelper(HELPER_CLASS)
function hit(target,instigator,data)
 postHooks[HIT](target or BOT,instigator or PAWN,data or {
  NormalizedDirection={X=.6,Y=.8,Z=0},FXId=name('PrimaryHit'),HitType=3,
  HitTags=setmetatable({},{__index=function()error('owning container must not be accessed')end})},4)
end
function knockback(target,instigator,data)
 local unused=setmetatable({},{__index=function()error('non-cosmetic RPC field must not be accessed')end})
 local payload=data or {NormalizedDirection={X=.6,Y=.8,Z=0},FXId=name('PrimaryHit'),HitType=3,
  HitTags=unused}
 -- Deliberately distinct InstigatingPlayer and KnockingActor values catch an
 -- accidental reuse of SpawnHitEffects' incompatible parameter ordering.
 return postHooks[KNOCKBACK](target or BOT,payload,unused,instigator or PAWN,
  unused,unused,unused,unused,unused,unused,unused)
end
function hitStarted()
 wallStarted();assert(M.status().characterHitReady and postHooks[HIT] and postHooks[KNOCKBACK])
end
function hostHitSetup()
 hostSetup();qualify(PAWN,PS);qualify(RPAWN,RPS)
 GS.PlayerArray[3]=BPS;installHelper(HELPER_CLASS)
end
'''

CASES = {
    'direct no-knockback parent POST forwards only cosmetic POD to typed helper': r'''
        hitStarted();hit();assert(#hitCalls==1)
        local c=hitCalls[1];assert(c.target==BOT and c.instigator==PAWN)
        assert(c.direction.X==.6 and c.direction.Y==.8 and c.direction.Z==0)
        assert(c.id=='PrimaryHit' and c.hitType==3)
        local s=M.status();assert(s.characterHitAttempts==1 and s.characterHitReturns==1 and s.characterHitCreated==1)
        assert(s.characterHitObserved==1 and s.characterHitDirectObserved==1 and s.characterHitKnockbackObserved==0)
    ''',
    'ordinary authority knockback renders despite the skipped downstream parent': r'''
        hitStarted();local originalCalls=0
        local function nativeAuthorityResult()
            originalCalls=originalCalls+1 -- Shipping Authority return: no SpawnHitEffects call.
        end
        nativeAuthorityResult();assert(knockback()==nil)
        assert(originalCalls==1 and #hitCalls==1)
        local c=hitCalls[1];assert(c.target==BOT and c.instigator==PAWN and c.hitType==3)
        assert(c.direction.X==.6 and c.direction.Y==.8 and c.id=='PrimaryHit')
        local s=M.status();assert(s.characterHitObserved==1 and s.characterHitKnockbackObserved==1)
        assert(s.characterHitDirectObserved==0 and s.characterHitCreated==1 and s.characterHitErrors==0)
    ''',
    'two exclusive native hit routes each create one effect without suppressing repeated hits': r'''
        hitStarted();knockback();hit();knockback();local s=M.status()
        assert(#hitCalls==3 and s.characterHitCreated==3 and s.characterHitKnockbackObserved==2)
        assert(s.characterHitDirectObserved==1 and s.characterHitObserved==3)
    ''',
    'borrowed RPC parameters unwrap without mutating or retaining the owning hit data': r'''
        hitStarted();local vector={X=-.2,Y=.4,Z=.6}
        local data={NormalizedDirection=vector,FXId=name('HeavyHit'),HitType=1}
        local wrappedData={get=function()return data end}
        local wrappedTarget={get=function()return BOT end}
        local wrappedInstigator={get=function()return PAWN end}
        local nativeType=type
        function type(value)
            if value==wrappedData or value==wrappedTarget or value==wrappedInstigator then return 'userdata' end
            return nativeType(value)
        end
        knockback(wrappedTarget,wrappedInstigator,wrappedData)
        local c=hitCalls[1];assert(c.target==BOT and c.instigator==PAWN and c.hitType==1)
        assert(c.direction~=vector and c.direction.X==-.2 and c.id=='HeavyHit')
        assert(data.NormalizedDirection==vector and data.FXId:ToString()=='HeavyHit' and data.HitType==1)
    ''',
    'uninitialized bot rejection is observable before any helper dispatch': r'''
        hitStarted();BOT.uninitialized=true;knockback();local s=M.status()
        assert(s.characterHitObserved==1 and s.characterHitKnockbackObserved==1)
        assert(s.characterHitRejected==1 and s.characterHitLastRejected=='target_lifecycle')
        assert(#hitCalls==0 and s.characterHitAttempts==0 and not s.characterHitDisabled)
    ''',
    'guest native callbacks remain untouched through both client render boundaries': r'''
        hitStarted();BOT.authority=false;hit();knockback();local s=M.status()
        assert(#hitCalls==0 and s.characterHitRejected==2 and s.characterHitObserved==2)
    ''',
    'partial hook registration records unready observations without cosmetic dispatch': r'''
        local register=RegisterHook
        function RegisterHook(path,pre,post)
            if path==KNOCKBACK then error('simulated unavailable native registration')end
            register(path,pre,post)
        end
        wallStarted();assert(not M.status().characterHitReady and postHooks[HIT])
        hit();local s=M.status()
        assert(s.characterHitObserved==1 and s.characterHitUnreadyObserved==1 and #hitCalls==0)
        assert(s.active and s.characterHitAttempts==0)
    ''',
    'inactive upstream observation reads no payload and performs no native work': r'''
        hitStarted();M.stop('exit')
        local unreadable=setmetatable({},{__index=function()error('inactive callback read payload')end})
        knockback(unreadable,unreadable,unreadable);local s=M.status()
        assert(s.characterHitKnockbackObserved==1 and s.characterHitInactiveObserved==1)
        assert(#hitCalls==0 and s.characterHitErrors==0 and not s.active)
    ''',
    'disabled upstream observation reads no further payload or helper state': r'''
        hitStarted();knockback(nil,nil,{NormalizedDirection={X=0/0,Y=0,Z=0},FXId=name('PrimaryHit'),HitType=3})
        local unreadable=setmetatable({},{__index=function()error('disabled callback read payload')end})
        knockback(unreadable,unreadable,unreadable);local s=M.status()
        assert(s.characterHitKnockbackObserved==2 and s.characterHitDisabledObserved==1)
        assert(#hitCalls==0 and s.characterHitErrors==1 and s.characterHitDisabled)
    ''',
    'genuine repeated hits are not actor-deduplicated': r'''
        hitStarted();for i=1,10 do hit()end
        assert(#hitCalls==10 and M.status().characterHitCreated==10)
    ''',
    'bot instigator hits the human through the same native contract': r'''
        hitStarted();hit(PAWN,BOT);assert(#hitCalls==1 and hitCalls[1].instigator==BOT)
    ''',
    'dead initialized target retains its finishing-hit particle': r'''
        hitStarted();function BOT:IsDead()return true end;hit();assert(#hitCalls==1)
    ''',
    'guest target follows native rendering without supplementation': r'''
        hitStarted();BOT.authority=false;hit();assert(#hitCalls==0 and M.status().characterHitRejected==1)
    ''',
    'projectile instigator is rejected just as the native character cast rejects it': r'''
        hitStarted();PAWN.notCharacter=true;hit();assert(#hitCalls==0)
    ''',
    'foreign world target is rejected': r'''
        hitStarted();BOT.world=object(2000,'World','/Other');hit();assert(#hitCalls==0)
    ''',
    'old target pawn is rejected after replacement': r'''
        hitStarted();BPS.pawn=PAWN;hit();assert(#hitCalls==0)
    ''',
    'unregistered target player state is rejected': r'''
        hitStarted();GS.PlayerArray[2]=nil;hit();assert(#hitCalls==0)
    ''',
    'uninitialized or destroying target is rejected': r'''
        hitStarted();BOT.uninitialized=true;hit();BOT.uninitialized=false;BOT.destroying=true;hit();assert(#hitCalls==0)
    ''',
    'unavailable native keeper prevents dispatch': r'''
        hitStarted();KEEPER.nativeAlive=false;hit();assert(#hitCalls==0)
    ''',
    'missing template result is counted separately from a created effect': r'''
        hitStarted();hitResult=12;hit();local s=M.status()
        assert(s.characterHitReturns==1 and s.characterHitCreated==0 and s.characterHitLastResult==12)
        hitResult=1;hit();s=M.status();assert(s.characterHitOutcomes=='1:1,12:1')
    ''',
    'nonfinite vector disables only the hit supplement': r'''
        hitStarted();hit(nil,nil,{NormalizedDirection={X=0/0,Y=0,Z=0},FXId=name('PrimaryHit'),HitType=3})
        assert(#hitCalls==0 and M.status().characterHitDisabled and M.status().active)
        fire(900);assert(restores==1)
    ''',
    'invalid enum cannot cross the typed boundary': r'''
        hitStarted();hit(nil,nil,{NormalizedDirection={X=1,Y=0,Z=0},FXId=name('PrimaryHit'),HitType=5})
        assert(#hitCalls==0 and M.status().characterHitErrors==1)
    ''',
    'reentrant event does not recursively duplicate rendering': r'''
        hitStarted();hitBoundary=function()hit()end;hit()
        assert(#hitCalls==1 and M.status().characterHitReentrant==1)
    ''',
    'stop during native dispatch prevents post-dispatch stale readback': r'''
        hitStarted();hitBoundary=function()M.stop('during hit')end;hit()
        assert(#hitCalls==1 and M.status().characterHitReturns==0 and not M.status().active)
    ''',
    'stopped callbacks stay inert': r'''
        hitStarted();M.stop('exit');hit();assert(#hitCalls==0)
    ''',
    'same-path replacement helper is not adopted': r'''
        hitStarted();registry[HELPER.path]=newHelper(8000,HELPER.path);hit()
        assert(#hitCalls==0 and M.status().characterHitDisabled)
    ''',
    'helper replaced during native return cannot supply a successful receipt': r'''
        hitStarted();hitBoundary=function()
            HELPER.nativeAlive=false
            registry[HELPER.path]=newHelper(8001,HELPER.path)
        end
        hit();local s=M.status()
        assert(#hitCalls==1 and s.characterHitAttempts==1 and s.characterHitReturns==0 and s.characterHitCreated==0)
        assert(s.characterHitDisabled and s.characterHitErrors==1 and s.active)
    ''',
    'pawn replacement during native return cancels readback without disabling the supplement': r'''
        hitStarted();hitBoundary=function()BPS.pawn=PAWN end
        hit();local s=M.status()
        assert(#hitCalls==1 and s.characterHitAttempts==1 and s.characterHitReturns==0 and s.characterHitCreated==0)
        assert(not s.characterHitDisabled and s.characterHitErrors==0 and s.active)
        BPS.pawn=BOT;hitBoundary=nil;hit()
        assert(#hitCalls==2 and M.status().characterHitCreated==1)
    ''',
    'event path adds no actor scans file writes or output': r'''
        hitStarted();hit();assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
    'admitted guest character can hit host on listen server': r'''
        hitStarted();hit(PAWN,RPAWN);assert(#hitCalls==1 and hitCalls[1].instigator==RPAWN)
    ''',
    'listen host can hit admitted guest character': r'''
        hitStarted();hit(RPAWN,PAWN);assert(#hitCalls==1 and hitCalls[1].target==RPAWN)
    ''',
    'unlinked guest connection blocks only the supplement': r'''
        hitStarted();CONNECTION.OwningActor=PC;hit(PAWN,RPAWN);assert(#hitCalls==0 and M.status().active)
    ''',
}

if __name__ == '__main__':
    solo = {key: value for key, value in CASES.items() if key not in list(CASES)[-3:]}
    host = {key: value for key, value in CASES.items() if key in list(CASES)[-3:]}
    results = [run_cases(SETUP, solo), run_cases(SETUP + '\nhostHitSetup()\n', host)]
    result = {'passed': sum(r['passed'] for r in results), 'total': sum(r['total'] for r in results),
              'cases': [case for r in results for case in r['cases']]}
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result['passed'] != result['total']))
