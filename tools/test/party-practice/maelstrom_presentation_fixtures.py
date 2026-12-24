"""Run the actual Maelstrom adapter with native phase/gameplay left untouched."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, sys
R=Path(__file__).resolve().parents[3];sys.path.insert(0,str(R/'.codex-work/re-python'))
from lupa import LuaRuntime
spec=importlib.util.spec_from_file_location('splash',Path(__file__).with_name('splash_presentation_fixtures.py'));splash=importlib.util.module_from_spec(spec);spec.loader.exec_module(splash)
SOURCE=R/'mod/OmegaStrikersExplorer/scripts/party_practice_maelstrom_presentation.lua'
SETUP=splash.SETUP+r'''
world.short='GameMapClarionCorp';terrain.StreamingId=name('MapClarionCorpProjectMaelstrom')
MC='/Game/Prometheus/Blueprints/Gameplay/HA_Maelstrom.HA_Maelstrom_C'
MA=actor('/maelstrom',MC);MA.bIsAlive=true;MA.Damage=0;MA.MaxDamage=100;MA.CurrentScale={X=1,Y=1,Z=1}
component(MA,'NS_Arena_ClarionCorp_Maelstrom_Orb');component(MA,'NS_Hit')
function MA.NS_Arena_ClarionCorp_Maelstrom_Orb:ResetSystem()hit('reset',self)end
function MA:CreateHealthBarWidget()
 hit('createHealth',self)
 self.HealthBarWidget=obj(self.path..'.widget');self.HealthBarWidget.owner=pc
 function self.HealthBarWidget:GetOwningPlayer()return self.owner end
 self.HealthBarComponent=component(self,'HealthBarComponent')
 if afterCreate then afterCreate(self)end
end
function MA:DestroyHealthBarWidget()
 hit('destroyHealth',self);if failDestroy then error('uncertain health destroy')end
 if self.HealthBarWidget then self.HealthBarWidget.valid=false end
 if self.HealthBarComponent then self.HealthBarComponent.valid=false end
 self.HealthBarWidget=nil
 if hooks[MC..':DestroyHealthBarWidget']then hooks[MC..':DestroyHealthBarWidget'](self)end
end
function MA:UpdateHealthBar()hit('updateHealth',self)end
function FindAllOf(c)assert(c=='HA_Maelstrom_C');return initialActors or{MA}end
local oldInvoke=D.invoke
D.invoke=function(p,receiver,...)
 local v={...}
 if p:find('K2_TimerExists',1,true)then hit('timerExists',receiver,...);return MA.nativeTimer==true end
 if p:find('K2_ClearTimer',1,true)then hit('timerClear',receiver,...);if failTimerClear then error('timer clear failed')end;MA.nativeTimer=false;return end
 if p:find('K2_SetTimer',1,true)then hit('timerSet',receiver,...);MA.nativeTimer=true;if afterTimerSet then afterTimerSet()end;return {Handle=1}end
 if p:find('ExecuteActionOnPlayingIDFromAkStatics',1,true)then hit('audioStop',receiver,...);if failAudioStop then error('uncertain stop')end;return end
 if p:find('SpawnSystemAtLocation',1,true)then hit('particle',receiver,...);if precull then return nil end;return obj('/particle'..#calls)end
 if p:find('AkEventActor',1,true)then hit('audio',receiver,...);return zeroAudio and 0 or 102 end
 return oldInvoke(p,receiver,...)
end
function fireM(n,arg)hooks[MC..':'..n](MA,arg)end
'''
CASES={
 'exact loaded Maelstrom initial cosmetic sync':"assert(S.start());assert(S.status().healthCreates==1 and count('particle')==1 and count('reset')==1 and MA.HealthBarWidget.owner==pc)",
 'all other Clarion variants remain inactive':"terrain.StreamingId=name('MapClarionCorpProjectXeno');assert(S.start());assert(not S.status().active and loads==0 and count('hook')==0)",
 'other persistent maps remain inactive':"world.short='GameMapSummerSplash';assert(S.start());assert(loads==0)",
 'native gameplay state unchanged by initial render':"assert(S.start());assert(MA.Damage==0 and MA.MaxDamage==100 and MA.CurrentScale.Z==1 and MA.bIsAlive)",
 'exact cast particle worldspace flags':"assert(S.start());local v=last('particle').args;assert(v[1]==MA and v[2].path:find('_Cast.',1,true) and v[3].Z==0 and v[4].Yaw==0 and v[5].X==1 and v[6]and v[7]and v[8]==0 and v[9])",
 'damage updates bar without duplicate spawn':"assert(S.start());MA.Damage=50;fireM('OnDamageChanged');assert(count('particle')==1 and count('createHealth')==1 and count('updateHealth')==2)",
 'maxdamage updates without gameplay mutation':"assert(S.start());MA.MaxDamage=200;fireM('OnMaxDamageChanged');assert(MA.MaxDamage==200 and count('updateHealth')==2)",
 'alive transition removes owned bar and exact end burst':"assert(S.start());MA.bIsAlive=false;fireM('OnRep_bIsAlive');assert(not D.valid(MA.HealthBarWidget)and not D.valid(MA.HealthBarComponent)and last('particle').args[2].path:find('_End.',1,true)and S.status().cleaned==1)",
 'phase callback catches native alive transition':"assert(S.start());MA.bIsAlive=false;fireM('MatchPhaseChanged');assert(S.status().stateReturns==2 and S.status().cleaned==1)",
 'respawn recreates one display':"assert(S.start());MA.bIsAlive=false;fireM('OnDamageChanged');MA.bIsAlive=true;fireM('OnDamageChanged');assert(S.status().healthCreates==2 and count('particle')==3)",
 'dead repeated callbacks do not replay burst':"assert(S.start());MA.bIsAlive=false;fireM('OnRep_bIsAlive');fireM('OnDamageChanged');assert(count('particle')==2)",
 'hit effect uses native owned component and source actor':"assert(S.start());fireM('SpawnHitEffects',pc);assert(last('activate').actor==MA.NS_Hit and last('audio').args[3]==pc and S.status().hitReturns==1)",
 'invalid hit instigator stays nil':"assert(S.start());local bad=obj('/bad');bad.valid=false;fireM('SpawnHitEffects',bad);assert(last('audio').args[3]==nil)",
 'native widget existing is not taken over':"MA:CreateHealthBarWidget();assert(S.start());local widget=MA.HealthBarWidget;assert(S.stop());assert(D.valid(widget)and S.status().healthCreates==0 and count('destroyHealth')==0)",
 'stop destroys only own widget once':"assert(S.start());assert(S.stop());assert(S.stop());assert(count('destroyHealth')==1)",
 'failed cleanup receipt can retry':"assert(S.start());failDestroy=true;assert(not S.stop());assert(D.valid(MA.HealthBarWidget));failDestroy=false;assert(S.stop());assert(not D.valid(MA.HealthBarWidget))",
 'temporarily unavailable viewport retains cleanup':"assert(S.start());D.cleanupWorld=function()return nil end;assert(not S.stop());D.cleanupWorld=function()return world end;assert(S.stop());assert(count('destroyHealth')==1)",
 'departed world does not touch actors':"assert(S.start());D.cleanupWorld=function()return obj('/nextworld')end;assert(S.stop());assert(count('destroyHealth')==0)",
 'reentrant stop during creation cleans late widget':"afterCreate=function()S.stop()end;assert(not S.start());assert(not D.valid(MA.HealthBarWidget))",
 'stop during asset loading rejects callbacks':"onLoad=function()S.stop()end;assert(not S.start());assert(count('hook')==0)",
 'reentry on health update suppressed':"assert(S.start());boundary=function(k)if k=='updateHealth'then fireM('OnDamageChanged')end end;fireM('OnDamageChanged');assert(count('updateHealth')==2)",
 'zero audio is not confirmed playback':"zeroAudio=true;assert(S.start());fireM('SpawnHitEffects');assert(S.status().zeroReturns==3 and S.status().loopStarts==0)",
 'guest rejected':"pc.authority=false;assert(not S.start());assert(count('particle')==0)",
 'official mode rejected':"pc.practice=false;assert(not S.start())",
 'remote local controller rejected':"pc.localPC=false;assert(not S.start())",
 'invisible loaded terrain rejected':"stream.visible=false;assert(not S.start());assert(count('particle')==0)",
 'foreign actor level rejected':"MA.level=obj('/foreignlevel');MA.level.OwningWorld=world;assert(not S.start())",
 'non-authority actor excluded':"MA.authority=false;assert(not S.start())",
 'wrong initial count rejects before cosmetics':"initialActors={};assert(not S.start());assert(count('particle')==0)",
 'wrong component owner rejects':"MA.NS_Arena_ClarionCorp_Maelstrom_Orb.owner=A;assert(not S.start());assert(count('particle')==0)",
 'currentworld replacement stops later render':"assert(S.start());world.NetDriver=obj('/newdriver');fireM('SpawnHitEffects');assert(count('activate')==0)",
 'unknown own widget replacement is retained not destroyed':"assert(S.start());MA.HealthBarWidget=obj('/replaced');assert(not S.stop());assert(count('destroyHealth')==0)",
 'no Lua timer or idle work':"assert(S.start());local n=#calls;for i=1,50 do S.status()end;assert(#calls==n and count('hook')==6 and count('timerSet')==1)",
 'late create failed cleanup retains receipt':"afterCreate=function()S.stop();failDestroy=true end;assert(not S.start());assert(D.valid(MA.HealthBarWidget));afterCreate=nil;failDestroy=false;assert(S.stop());assert(not D.valid(MA.HealthBarWidget))",
 'native existing health display still updates':"MA:CreateHealthBarWidget();assert(S.start());fireM('OnDamageChanged');assert(count('updateHealth')==2);assert(S.stop());assert(count('destroyHealth')==0)",
 'foreign existing health widget refused':"MA:CreateHealthBarWidget();MA.HealthBarWidget.owner=obj('/otherpc');assert(not S.start());assert(count('updateHealth')==0 and count('destroyHealth')==0)",
 'role revoked inside streaming lookup rejects render':"assert(S.start());local n=count('updateHealth');boundary=function(k)if k=='invoke'then pc.authority=false end end;fireM('OnDamageChanged');assert(count('updateHealth')==n)",
 'practice revoked inside streaming lookup rejects render':"assert(S.start());local n=count('updateHealth');boundary=function(k)if k=='invoke'then pc.practice=false end end;fireM('OnDamageChanged');assert(count('updateHealth')==n)",
 'actor destroyed inside streaming lookup rejects render':"assert(S.start());local n=count('updateHealth');boundary=function(k)if k=='invoke'then MA.destroyed=true end end;fireM('OnDamageChanged');assert(count('updateHealth')==n)",
 'native cast precull still creates health display':"precull=true;assert(S.start());assert(S.status().particleCulled==1 and S.status().particleReturns==0 and S.status().healthCreates==1 and count('reset')==1)",
 'native end precull still retires health display':"assert(S.start());precull=true;MA.bIsAlive=false;fireM('OnRep_bIsAlive');assert(S.status().particleCulled==1 and S.status().cleaned==1 and not D.valid(MA.HealthBarWidget))",
 'exact ambient actor cue and authored native distance timer':"assert(S.start());local a=last('audio').args;assert(a[1].path:find('_loop.',1,true)and a[2]==MA and a[3]==MA);local t=last('timerSet').args;assert(t[1]==MA and t[2]=='SFX_Update_DistanceToPlayer_RTPC'and math.abs(t[3]-.1)<.000001 and t[4]and t[5]==0 and t[6]==0);assert(MA.nativeTimer and S.status().loopStarts==1)",
 'alive damage callbacks do not duplicate loop or timer':"assert(S.start());for i=1,20 do fireM('OnDamageChanged')end;assert(S.status().loopStarts==1 and count('timerSet')==1)",
 'native destroy callback stops own ambient once':"assert(S.start());MA:DestroyHealthBarWidget();assert(not MA.nativeTimer and count('audioStop')==1);assert(S.stop());assert(count('audioStop')==1)",
 'native fade arguments and one stop on death then stop':"assert(S.start());MA.bIsAlive=false;fireM('OnRep_bIsAlive');local a=last('audioStop').args;assert(a[1]==0 and a[2]==102 and a[3]==400 and a[4]==2);assert(S.stop());assert(count('audioStop')==1 and count('timerClear')==1)",
 'native reenable creates fresh loop and distance timer':"assert(S.start());MA.bIsAlive=false;fireM('OnRep_bIsAlive');MA.bIsAlive=true;fireM('OnRep_bIsAlive');assert(S.status().loopStarts==2 and S.status().loopStops==1 and count('timerSet')==2)",
 'existing native distance timer is never replaced or cleared':"MA.nativeTimer=true;assert(not S.start());assert(count('timerSet')==0 and count('timerClear')==0 and count('audioStop')==0 and MA.nativeTimer)",
 'failed timer cleanup retains sole receipt for retry':"assert(S.start());failTimerClear=true;assert(not S.stop());assert(MA.nativeTimer and count('audioStop')==0);failTimerClear=false;assert(S.stop());assert(not MA.nativeTimer and count('audioStop')==1)",
 'missing stop library preserves playing ID before invocation':"assert(S.start());missing='/Script/AkAudio.Default__AkGameplayStatics';assert(not S.stop());assert(count('audioStop')==0);missing=nil;assert(S.stop());assert(count('audioStop')==1)",
 'uncertain Wwise stop is not dispatched twice':"assert(S.start());failAudioStop=true;assert(not S.stop());failAudioStop=false;assert(S.stop());assert(count('audioStop')==1)",
 'reentrant stop during loop return cleans late returned ID':"boundary=function(k,_,...)if k=='audio'and #calls>0 then local c=last('audio');if c and c.args[1].path:find('_loop.',1,true)then S.stop()end end end;assert(not S.start());assert(count('audioStop')==1 and count('timerSet')==0)",
 'reentrant stop during timer create cleans late native timer':"boundary=function(k)if k=='timerSet'then S.stop()end end;assert(not S.start());assert(not MA.nativeTimer and count('audioStop')==1)",
 'departed world stops own playing ID without old timer calls':"assert(S.start());D.cleanupWorld=function()return obj('/next')end;assert(S.stop());assert(count('audioStop')==1 and count('timerClear')==0 and count('destroyHealth')==0)",
}
def main():
 p=argparse.ArgumentParser();p.add_argument('--output');args=p.parse_args();source=SOURCE.read_text(encoding='utf-8-sig');cases=[]
 for label,code in CASES.items():
  l=LuaRuntime(unpack_returned_tuples=True)
  try:l.execute(SETUP);l.globals().F=l.execute(source);l.execute('S=F.new(D)');l.execute(code);cases.append({'name':label,'passed':True})
  except Exception as ex:cases.append({'name':label,'passed':False,'error':str(ex)})
 out={'source':str(SOURCE),'source_bytes_sha256':hashlib.sha256(SOURCE.read_bytes()).hexdigest(),'passed':sum(c['passed']for c in cases),'total':len(cases),'cases':cases}
 if args.output:Path(args.output).write_text(json.dumps(out,indent=2),encoding='utf-8')
 print(json.dumps(out,indent=2));return 0 if out['passed']==out['total']else 1
if __name__=='__main__':raise SystemExit(main())
