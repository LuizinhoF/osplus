"""Luna's source-proven two marker calls through the owning cooked helper."""
import json
from effects_helper_fixtures import run_cases
from effects_lifecycle_visuals_fixtures import SETUP

CASES={
 'exact outer and sweetspot diameters lifetime material and source point':r'''
  wallStarted();local a=impact('luna');impactBegin('luna',a);assert(#warningCalls==2)
  for i,c in ipairs(warningCalls)do
   assert(c.actor==a and c.ps==PS and c.location.X==17 and c.location.Y==23 and c.location.Z==31)
   assert(c.size.X==(i==1 and 600 or 300)and c.size.Y==c.size.X and c.size.Z==c.size.X and c.lifetime==1.25)
   assert(c.material.path:find('M_Circle_TransparentIndicator',1,true))
  end
  assert(a.PredictedImpactPoint.Z==29 and #impactSpawns==0 and M.status().lunaWarningReturns==2)
  impactEnd('luna',a);assert(#impactSpawns==1 and #warningCalls==2)
 ''',
 'one native spawn cannot duplicate the two finite markers':r'''
  wallStarted();local a=impact('luna');impactBegin('luna',a);impactBegin('luna',a)
  assert(#warningCalls==2 and M.status().lunaWarningReturns==2)
 ''',
 'guest and unknown descendant receive no extra warning':r'''
  wallStarted();local a=impact('luna');a.authority=false;impactBegin('luna',a)
  a=impact('luna',6600,nil,nil,LUNA..'_Unknown');impactBegin('luna',a);assert(#warningCalls==0)
 ''',
 'helper failure is observed once and impact remains independent':r'''
  wallStarted();HELPER.OSPlus_RestoreVyceTargeting=fn('/Test/NoReturn',function()end)
  local a=impact('luna');impactBegin('luna',a);impactBegin('luna',a);impactEnd('luna',a)
  assert(#warningCalls==0 and #impactSpawns==1 and M.status().visualErrors==1 and M.status().lunaWarningReturns==0)
 ''',
 'stop between markers cannot emit a second warning':r'''
  wallStarted();warningBoundary=function()M.stop('exit')end
  impactBegin('luna',impact('luna'));assert(#warningCalls==1 and not M.status().active)
 ''',
 'pawn swap between markers cannot emit a second warning':r'''
  wallStarted();warningBoundary=function()PC.Pawn=object(777,'Character_Base_C','/Next');PC.Pawn.PlayerState=PS end
  impactBegin('luna',impact('luna'));assert(#warningCalls==1)
 ''',
 'invalid lifetime and missing material fail before marker dispatch':r'''
  wallStarted();local a=impact('luna');a.ComputedLifeSpan=0/0;impactBegin('luna',a)
  assert(#warningCalls==0 and M.status().visualErrors==1)
 ''',
 'finite markers introduce no tick polling or inventory':r'''
  wallStarted();impactBegin('luna',impact('luna'));for i=1,50 do M.status()end
  assert(not hooks[LUNA..':ReceiveTick']and scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}
HOST={
 'host markers carry admitted remote human PlayerState':r'''
  wallStarted();impactBegin('luna',impact('luna',6600,RPS,RPAWN));assert(#warningCalls==2)
  assert(warningCalls[1].ps==RPS and warningCalls[2].ps==RPS)
 ''',
 'disconnect between markers stops subsequent dispatch':r'''
  wallStarted();warningBoundary=function()REMOTE.NetConnection=nil end
  impactBegin('luna',impact('luna',6600,RPS,RPAWN));assert(#warningCalls==1)
 ''',
}
if __name__=='__main__':
 result=run_cases(SETUP,CASES);host=run_cases(SETUP+'\nhostSetup();RPAWN.GetNiagaraTemplate=tailTemplate\n',HOST)
 result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total']
 print(json.dumps(result,indent=2));raise SystemExit(result['passed']!=result['total'])
