"""Shared hit audio's actual Lua observer; shipping audio/engine doubles only."""
import json
from effects_helper_fixtures import run_cases
from effects_character_hit_fixtures import SETUP as HIT_SETUP

SETUP = HIT_SETUP + r'''
audioCalls={};audioOrder={};soundLookups={};rtpcCalls={}
AUDIO_PATH='/Game/Prometheus/Audio/Lib_Audio.Lib_Audio_C:'
AUDIO_CDO='/Game/Prometheus/Audio/Lib_Audio.Default__Lib_Audio_C'
AK_CDO='/Script/AkAudio.Default__AkGameplayStatics'
KNOCKBACK_RTPC='/Game/WwiseAudio/Game_Parameters/Default_Work_Unit/cha/Knockback.Knockback'
DAMAGE_EVENT='/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_generic/sfx_cha_generic_takedamage.sfx_cha_generic_takedamage'
registry[AUDIO_CDO]=object(2000,'Lib_Audio_C',AUDIO_CDO)
registry[AK_CDO]=object(2001,'AkGameplayStatics',AK_CDO)
registry[KNOCKBACK_RTPC]=object(2002,'AkRtpc',KNOCKBACK_RTPC)
registry[DAMAGE_EVENT]=object(2003,'AkAudioEvent',DAMAGE_EVENT)
HIT_SOUND=object(2004,'AkAudioEvent','/Skin/NativeHitSound')
function audioQualify(pawn)
 if not pawn.IsLocallyControlled then function pawn:IsLocallyControlled()return false end end
 function pawn:K2_GetActorLocation()return {X=20,Y=30,Z=40}end
end
audioQualify(PAWN);audioQualify(BOT)
registry['/Script/Prometheus.PMCharacter:GetHitSoundEvent']=fn('GetHitSoundEvent',function(self,id,out)
 soundLookups[#soundLookups+1]={pawn=self,id=id:ToString()}
 if lookupBoundary then lookupBoundary()end
 if noSound then return false end
 out.OutEvent=HIT_SOUND;return true
end)
registry[AUDIO_PATH..'AkEventLocation']=fn('AkEventLocation',function(self,event,point,instigator,context,...)
 assert(self==registry[AUDIO_CDO] and select('#',...)==0)
 audioCalls[#audioCalls+1]={kind='location',event=event,point=point,instigator=instigator,context=context}
 audioOrder[#audioOrder+1]='ability'
 if audioBoundary then audioBoundary()end
 return audioId or 420
end)
registry[AUDIO_PATH..'AkEventActor']=fn('AkEventActor',function(self,event,actor,context,...)
 assert(self==registry[AUDIO_CDO] and select('#',...)==0)
 audioCalls[#audioCalls+1]={kind='actor',event=event,actor=actor,context=context}
 audioOrder[#audioOrder+1]='damage'
 if audioBoundary then audioBoundary()end
 return audioId or 421
end)
registry['/Script/AkAudio.AkGameplayStatics:SetRTPCValue']=fn('SetRTPCValue',function(self,param,value,ms,actor,name,...)
 assert(self==registry[AK_CDO] and param==registry[KNOCKBACK_RTPC] and ms==0 and name:ToString()=='None')
 assert(select('#',...)==0)
 rtpcCalls[#rtpcCalls+1]={value=value,actor=actor};audioOrder[#audioOrder+1]='rtpc:'..value
 if rtpcBoundary then rtpcBoundary()end
end)
function hitPayload(id)
 return {NormalizedDirection={X=1,Y=0,Z=0},FXId=name(id or 'PrimaryHit'),HitType=3,
  Amount=250,PlayerKnockbackPostMitAmount=125,
  HitTags=setmetatable({},{__index=function()error('owning hit tags accessed')end})}
end
function cast(target,instigator,id)knockback(target,instigator,hitPayload(id))end
'''

CASES = {
    'host attack plays native skin sound at victim with original local mix owner': r'''
        hitStarted();cast();assert(#audioCalls==1 and #rtpcCalls==0)
        local c=audioCalls[1];assert(c.kind=='location' and c.event==HIT_SOUND)
        assert(c.instigator==PAWN and c.context==BOT and c.point.X==20 and c.point.Y==30 and c.point.Z==40)
        assert(soundLookups[1].pawn==PAWN and soundLookups[1].id=='PrimaryHit')
        local s=M.status();assert(s.characterHitAudioAttempts==1 and s.characterHitAudioReturns==1)
        assert(s.characterHitAudioPlaying==1 and s.characterHitAudioErrors==0)
    ''',
    'local victim adds authored damage cue and post-mitigation RTPC': r'''
        hitStarted();cast(PAWN,BOT);assert(#audioCalls==2 and #rtpcCalls==1)
        assert(audioCalls[1].instigator==PAWN and audioCalls[1].context==PAWN)
        assert(soundLookups[1].pawn==BOT and rtpcCalls[1].value==125 and rtpcCalls[1].actor==PAWN)
        assert(audioCalls[2].kind=='actor' and audioCalls[2].event==registry[DAMAGE_EVENT])
        assert(audioCalls[2].actor==PAWN and audioCalls[2].context==PAWN)
        assert(M.status().characterHitAudioPlaying==2)
    ''',
    'native locally-controlled result is respected for a bot victim too': r'''
        hitStarted();function BOT:IsLocallyControlled()return true end;cast()
        assert(#audioCalls==2 and audioCalls[1].instigator==BOT and #rtpcCalls==1)
        assert(audioCalls[2].actor==BOT and audioCalls[2].event==registry[DAMAGE_EVENT])
    ''',
    'direct no-knockback event leaves its existing Blueprint audio alone': r'''
        hitStarted();hit(PAWN,BOT,hitPayload());assert(#audioCalls==0 and #soundLookups==0)
        assert(M.status().characterHitCreated==1 and M.status().characterHitAudioAttempts==0)
    ''',
    'missing visual template does not suppress valid hit audio': r'''
        hitStarted();hitResult=12;cast();local s=M.status()
        assert(s.characterHitCreated==0 and s.characterHitReturns==1 and s.characterHitLastResult==12)
        assert(#audioCalls==1 and s.characterHitAudioPlaying==1)
    ''',
    'missing optional ability sound still permits local victim damage audio': r'''
        hitStarted();noSound=true;cast(PAWN,BOT);local s=M.status()
        assert(#audioCalls==1 and audioCalls[1].kind=='actor' and #rtpcCalls==1)
        assert(s.characterHitAudioMissing==1 and s.characterHitAudioErrors==0)
    ''',
    'Flurry uses original amount before ability audio then mitigated amount before victim audio': r'''
        hitStarted();cast(PAWN,BOT,'Flurry')
        assert(table.concat(audioOrder,',')=='rtpc:250,ability,rtpc:125,damage')
        assert(M.status().characterHitAudioRtpcReturns==2)
    ''',
    'character empty filter does not import the separate Core Strike exclusion': r'''
        hitStarted();cast(nil,nil,'Strike');assert(soundLookups[1].id=='Strike' and #audioCalls==1)
    ''',
    'repeated real hits are not suppressed as duplicate audio': r'''
        hitStarted();for i=1,8 do cast()end
        assert(#audioCalls==8 and M.status().characterHitAudioPlaying==8)
    ''',
    'zero playing ID is recorded without success or retry': r'''
        hitStarted();audioId=0;cast();local s=M.status()
        assert(#audioCalls==1 and s.characterHitAudioReturns==1 and s.characterHitAudioPlaying==0)
        assert(s.characterHitAudioZeroReturns==1 and not s.characterHitAudioDisabled)
    ''',
    'failed audio disables only audio while hit particles remain available': r'''
        hitStarted();audioBoundary=function()error('audio dispatch failed')end;cast();cast();local s=M.status()
        assert(#audioCalls==1 and #hitCalls==2 and s.characterHitCreated==2)
        assert(s.characterHitAudioErrors==1 and s.characterHitAudioDisabled and not s.characterHitDisabled and s.active)
    ''',
    'nonfinite Flurry amount is rejected before audio without losing particles': r'''
        hitStarted();local data=hitPayload('Flurry');data.Amount=0/0;knockback(nil,nil,data)
        assert(#audioCalls==0 and #rtpcCalls==0 and M.status().characterHitCreated==1)
        assert(M.status().characterHitAudioErrors==1)
    ''',
    'stop during sound lookup prevents stale audio and damage suffix': r'''
        hitStarted();lookupBoundary=function()M.stop('sound lookup')end;cast(PAWN,BOT)
        assert(#audioCalls==0 and #rtpcCalls==0 and not M.status().active)
    ''',
    'pawn replacement during sound lookup cancels only this event': r'''
        hitStarted();lookupBoundary=function()BPS.pawn=PAWN end;cast();local s=M.status()
        assert(#audioCalls==0 and s.characterHitAudioErrors==0 and not s.characterHitAudioDisabled)
        BPS.pawn=BOT;lookupBoundary=nil;cast();assert(#audioCalls==1)
    ''',
    'reentrant sound callback cannot duplicate either sound or particle': r'''
        hitStarted();audioBoundary=function()cast()end;cast()
        assert(#audioCalls==1 and #hitCalls==1 and M.status().characterHitReentrant==1)
    ''',
    'stop after first cue prevents further local damage audio': r'''
        hitStarted();audioBoundary=function()M.stop('audio return')end;cast(PAWN,BOT)
        assert(#audioCalls==1 and #rtpcCalls==0 and not M.status().active)
    ''',
    'guest actors retain native audio without a host supplement': r'''
        hitStarted();BOT.authority=false;cast();assert(#audioCalls==0 and #soundLookups==0)
    ''',
    'uninitialized and unregistered targets never post audio': r'''
        hitStarted();BOT.uninitialized=true;cast();BOT.uninitialized=false;GS.PlayerArray[2]=nil;cast()
        assert(#audioCalls==0 and #soundLookups==0 and M.status().characterHitRejected==2)
    ''',
    'audio event path adds no scans polling or success logs': r'''
        hitStarted();for i=1,20 do cast()end
        assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
    ''',
}

HOST = {
    'host sees guest impact cue without pretending remote victim is local': r'''
        hitStarted();cast(RPAWN,PAWN);assert(#audioCalls==1 and #rtpcCalls==0)
        assert(audioCalls[1].instigator==PAWN and audioCalls[1].context==RPAWN)
    ''',
    'guest attack on host uses guest skin cue but target-local mix and damage cue': r'''
        hitStarted();cast(PAWN,RPAWN);assert(#audioCalls==2 and soundLookups[1].pawn==RPAWN)
        assert(audioCalls[1].instigator==PAWN and audioCalls[2].actor==PAWN)
    ''',
    'unlinked multiplayer owner cannot produce supplemented sound': r'''
        hitStarted();CONNECTION.OwningActor=PC;cast(PAWN,RPAWN);assert(#audioCalls==0)
    ''',
}

if __name__ == '__main__':
    results = [run_cases(SETUP, CASES), run_cases(SETUP + '\nhostHitSetup();audioQualify(RPAWN)\n', HOST)]
    result = {'passed': sum(r['passed'] for r in results), 'total': sum(r['total'] for r in results),
              'cases': [case for r in results for case in r['cases']]}
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result['passed'] != result['total']))
