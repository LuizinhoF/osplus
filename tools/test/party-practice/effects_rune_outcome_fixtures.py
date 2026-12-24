"""Banish native call remains once; endpoint observation is best effort and quiet."""
import json
import sys
from effects_helper_fixtures import run_cases
from effects_roster_fixtures import ROSTER_SETUP

SETUP=ROSTER_SETUP+r'''
function banishActor(id)
 local a=recipeActor('banish',id);a.NiagaraId=name('BanishProj');a.ShadowMeshId=name('VFXShadow')
 component(a,'SkeletalMesh','SkeletalMeshComponent');a.SkeletalMesh.asset=PAWN.attachment.asset
 return a
end
'''
CASES={
 'one native call and scalar endpoint result with no added render or logs':r'''
  rosterStarted();local a=banishActor();recipeFire(a);recipeFire(a);visualOkay(1)
  local result=M.status().runeBanishOutcome
  assert(type(result)=='string' and result:find('template=true:',1,true) and result:find('shadow=true:',1,true))
  assert(result:find('mesh_matches=true',1,true) and not result:find('\n',1,true))
  assert(banishCalls==1 and templateCalls==1 and #wallSpawns==0 and #keeperCalls==0 and #meshCalls==0);quiet()
 ''',
 'missing template and shadow expose independent outcomes without disabling recipe':r'''
  rosterStarted();templateMissing=true;attachmentMissing=true;local a=banishActor();a.SkeletalMesh.asset=nil;recipeFire(a)
  local result=M.status().runeBanishOutcome
  assert(result:find('template=false:',1,true) and result:find('shadow=false:none',1,true))
  assert(result:find('destination=none',1,true) and result:find('mesh_matches=unavailable',1,true));visualOkay(1);quiet()
 ''',
 'different destination mesh is visible in outcome without correction or extra spawn':r'''
  rosterStarted();local a=banishActor();a.SkeletalMesh.asset=object(1200,'SkeletalMesh','/Other/Mesh');recipeFire(a)
  assert(M.status().runeBanishOutcome:find('mesh_matches=false',1,true) and #meshCalls==0);visualOkay(1)
 ''',
 'throwing skin diagnostic does not suppress destination observations or disable native recipe':r'''
  rosterStarted();PAWN.GetNiagaraTemplate=function()error('getter unavailable')end;recipeFire(banishActor())
  local result=M.status().runeBanishOutcome
  assert(result:find('template=unavailable',1,true) and result:find('mesh_matches=true',1,true));visualOkay(1);quiet()
 ''',
 'foreign attachment and missing destination produce unavailable fields without writes':r'''
  rosterStarted();PAWN.attachment.owner=PS;local a=banishActor();a.SkeletalMesh=nil;recipeFire(a)
  local result=M.status().runeBanishOutcome
  assert(result:find('shadow=unavailable',1,true) and result:find('destination=unavailable',1,true));visualOkay(1);quiet()
 ''',
 'stop inside native SetupVFX skips every diagnostic getter':r'''
  rosterStarted();boundary=function(kind)if kind=='banish'then M.stop('nested')end end;recipeFire(banishActor())
  assert(banishCalls==1 and templateCalls==0 and not M.status().runeBanishOutcome and not M.status().active)
 ''',
 'stop during template observation prevents later attachment or destination reads':r'''
  rosterStarted();templateCallback=function()M.stop('nested')end;recipeFire(banishActor())
  assert(banishCalls==1 and count('attachment')==0 and count('meshAsset')==0 and not M.status().runeBanishOutcome)
 ''',
 'new session clears prior outcome and stopped events cannot overwrite it':r'''
  rosterStarted();recipeFire(banishActor());assert(M.status().runeBanishOutcome);M.stop('fixture');rosterStarted()
  assert(not M.status().runeBanishOutcome);recipeFire(banishActor(1001));assert(M.status().runeBanishOutcome)
 ''',
}
if __name__=='__main__':
 result=run_cases(SETUP,CASES)
 print(json.dumps(result,indent=2))
 sys.exit(0 if result['passed']==result['total'] else 1)
