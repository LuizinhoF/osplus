"""Asher's real beam tail uses skin/VFX transform, never collision geometry."""
import json
from effects_helper_fixtures import run_cases
from effects_wall_fixtures import WALL_SETUP

SETUP = WALL_SETUP + r'''
BEAM='/Game/Prometheus/Characters/Shieldz/Abilities/Beam/HV_ArcBeam.HV_ArcBeam_C'
BEAM_EVENT=BEAM..':ReceiveBeginPlay'
registry[BEAM]=object(1600,'BlueprintGeneratedClass',BEAM)
GAME_LIBRARY=object(1601,'PMGameplayStatics','/Script/Prometheus.Default__PMGameplayStatics')
registry[GAME_LIBRARY.path]=GAME_LIBRARY
function PAWN:IsFullyInitialized()return true end
beamSpawns={};beamTemplates=0
function beamTemplate(pawn,id,out)
 assert(id:ToString()=='ArcBeam');beamTemplates=beamTemplates+1
 if beamBoundary then beamBoundary('template')end
 out.OutTemplate=pawn.template;return not beamMissing
end
PAWN.GetNiagaraTemplate=beamTemplate
registry['/Script/Prometheus.PMGameplayStatics:CreateSystemAttached']=fn('CreateSystemAttached',function(lib,ps,template,location,rotation,scale,a,b,c,d)
 assert(lib==GAME_LIBRARY)
 beamSpawns[#beamSpawns+1]={ps=ps,template=template,location=location,rotation=rotation,scale=scale,flags={a,b,c,d}}
 if beamBoundary then beamBoundary('spawn')end
 if beamCulled then return nil end
 local component=object(1700+#beamSpawns,'NiagaraComponent','/Keeper/Beam'..#beamSpawns)
 component.owner=KEEPER
 component.bHiddenInGame=false
 function component:K2_GetComponentScale()return {X=.25,Y=.5,Z=10}end
 function component:IsVisible()return true end
 return component
end)
function beam(id,owner,pawn)
 local a=object(id or 1602,'HV_ArcBeam_C','/Test/Beam'..(id or 1602),BEAM)
 a.owner=owner or PS;a.instigator=pawn or PAWN;a.ArcBeamVFXId=name('ArcBeam')
 function a:GetOwnerPlayerState()return self.owner end
 a.VolumeSize={X=400,Y=900,Z=2000}
 for i,field in ipairs({'VFX','ArcCenter','ArcLarge'})do
  local c=object(1610+i,'SceneComponent',a.path..'.'..field);c.owner=a;c.bHiddenInGame=false;c.visible=field=='VFX'
  c.location={X=7,Y=13,Z=60};c.rotation={Pitch=3,Yaw=99,Roll=8}
  c.scale=field=='VFX' and {X=1.25,Y=2.5,Z=3.75} or {X=4,Y=4,Z=field=='ArcCenter' and 1 or .5}
  function c:IsVisible()return self.visible end
  function c:K2_GetComponentLocation()if beamBoundary then beamBoundary('location')end;return self.location end
  function c:K2_GetComponentRotation()if beamBoundary then beamBoundary('rotation')end;return self.rotation end
  function c:K2_GetComponentScale()if beamBoundary then beamBoundary('scale')end;return self.scale end
  function c:SetVisibility()error('must not expose or conceal collision geometry')end
  function c:SetWorldScale3D()error('must not rescale collision geometry')end
  a[field]=c
 end
 function a:ReceiveBeginPlay()error('must not replay gameplay BeginPlay')end
 function a:SetTeamColor()error('must not replay team-material graph')end
 return a
end
function beamFire(actor)hooks[BEAM_EVENT](actor)end
'''

CASES = {
 'skin template and component world transform exactly match the shipping tail': r'''
  wallStarted();local a=beam();beamFire(a);assert(#beamSpawns==1)
  local call=beamSpawns[1];assert(call.ps==PS and call.template==PAWN.template)
  assert(call.location.X==7 and call.location.Y==13 and call.location.Z==60)
  assert(call.rotation.Pitch==3 and call.rotation.Yaw==99 and call.rotation.Roll==8)
  assert(call.scale.X==1.25 and call.scale.Y==2.5 and call.scale.Z==3.75)
  assert(call.flags[1]==false and call.flags[2] and call.flags[3] and call.flags[4])
  assert(call.scale~=a.VFX.scale and call.location~=a.VFX.location and call.rotation~=a.VFX.rotation)
  assert(not a.ArcCenter.visible and not a.ArcLarge.visible and a.ArcCenter.scale.Z==1 and a.ArcLarge.scale.Z==.5)
  local s=M.status();assert(s.visualComponentsCreated==1 and s.asherBeamOutcome:find('ArcCenter=false:false:4,4,1',1,true))
  assert(s.asherBeamOutcome:find('render_scale=0.25,0.5,10;render_visible=true:false',1,true))
 ''',
 'repeated Begin notification cannot duplicate the real beam': r'''
  wallStarted();local a=beam();beamFire(a);beamFire(a);assert(#beamSpawns==1 and beamTemplates==1)
 ''',
 'each cast resolves its current skin instead of retaining a previous template': r'''
  wallStarted();beamFire(beam());PAWN.template=object(1660,'NiagaraSystem','/Skin/Another/ArcBeam');beamFire(beam(1603))
  assert(#beamSpawns==2 and beamSpawns[1].template~=beamSpawns[2].template and beamSpawns[2].template==PAWN.template)
 ''',
 'missing skin template is recorded without drawing a replacement collision mesh': r'''
  wallStarted();beamMissing=true;local a=beam();beamFire(a)
  assert(#beamSpawns==0 and M.status().asherBeamOutcome=='template_missing' and M.status().visualTemplatesMissing==1)
  assert(not a.ArcCenter.visible and not a.ArcLarge.visible)
 ''',
 'preculled spawn is observable rather than counted as an emitted component': r'''
  wallStarted();beamCulled=true;beamFire(beam());local s=M.status()
  assert(#beamSpawns==1 and s.visualComponentsCreated==0 and s.visualSpawnsEmpty==1 and s.asherBeamOutcome:find('component=none',1,true))
 ''',
 'guest old world old pawn and foreign component cannot spawn cosmetics': r'''
  wallStarted();local a=beam();a.authority=false;beamFire(a)
  a=beam(1603);a.world=object(1900,'World','/Other');beamFire(a)
  a=beam(1604);a.instigator=object(1901,'Character_Base_C','/OldPawn');beamFire(a)
  a=beam(1605);a.VFX.owner=PAWN;beamFire(a);assert(#beamSpawns==0)
 ''',
 'stop during template resolution prevents a native spawn': r'''
  wallStarted();beamBoundary=function(stage)if stage=='template'then M.stop('template interrupted')end end
  beamFire(beam());assert(#beamSpawns==0 and not M.status().active)
 ''',
 'current pawn replacement during template resolution prevents a native spawn': r'''
  wallStarted();beamBoundary=function(stage)if stage=='template'then PC.Pawn=object(2000,'Character_Base_C','/NextPawn');PC.Pawn.PlayerState=PS end end
  beamFire(beam());assert(#beamSpawns==0)
 ''',
 'replacement VFX component during transform reads cancels stale targets': r'''
  wallStarted();local a=beam();beamBoundary=function(stage)if stage=='location'then a.VFX=object(1902,'SceneComponent','/Replacement');a.VFX.owner=a end end
  beamFire(a);assert(#beamSpawns==0)
 ''',
 'invalid transform is rejected before native emission': r'''
  wallStarted();local a=beam();a.VFX.rotation.Pitch=0/0;beamFire(a);assert(#beamSpawns==0 and M.status().visualErrors==1)
 ''',
 'exposed orange collision component is reported and not silently hidden': r'''
  wallStarted();local a=beam();a.ArcCenter.visible=true;beamFire(a)
  assert(a.ArcCenter.visible and M.status().asherBeamOutcome:find('ArcCenter=true:false:4,4,1',1,true))
 ''',
 'cast repair has no actor inventory or per-cast disk logging': r'''
  wallStarted();beamFire(beam());assert(scans==scanBaseline and prints==printBaseline and fileOpens==fileBaseline)
 ''',
}

HOST_CASES = {
 'host handles a connected remote cast with the remote skin': r'''
  wallStarted();beamFire(beam(1606,RPS,RPAWN))
  assert(#beamSpawns==1 and beamSpawns[1].ps==RPS and beamSpawns[1].template==RPAWN.template)
 ''',
 'unconnected remote cannot use host presentation dispatch': r'''
  wallStarted();DRIVER.ClientConnections={GetArrayNum=function()return 0 end}
  beamFire(beam(1606,RPS,RPAWN));assert(#beamSpawns==0)
 ''',
}

if __name__ == '__main__':
    result=run_cases(SETUP,CASES)
    host=run_cases(SETUP+'\nhostSetup();RPAWN.GetNiagaraTemplate=beamTemplate\n',HOST_CASES)
    result['cases']+=host['cases'];result['passed']+=host['passed'];result['total']+=host['total']
    print(json.dumps(result,indent=2))
    raise SystemExit(int(result['passed']!=result['total']))
