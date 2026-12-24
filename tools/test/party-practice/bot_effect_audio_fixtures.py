"""Exercise Lua coordinator hooks for AI-owned audio, attached VFX and creations."""
import hashlib
import json

from actor_audio_coordinator_fixtures import AUDIO, RECIPES, SETUP as AUDIO_SETUP
from atlas_audio_coordinator_fixtures import SETUP as HALO_SETUP
from attached_audio_coordinator_fixtures import HOOKS
from effects_attached_tails_fixtures import SETUP as TAIL_SETUP
from effects_helper_fixtures import LuaRuntime, SOURCE
from effects_projectile_materials_fixtures import SETUP as MATERIAL_SETUP

CREATION = AUDIO.with_name('local_practice_creation_effects.lua')

SOLO_PARTY = r'''
local startSolo=wallStarted
hostSetup()
wallStarted=startSolo
A.validate=A.validateHost
A.helperPath=function()return HELPER_CLASS end
A.admitHelper=function()end
DRIVER.ClientConnections={GetArrayNum=function()return 0 end}
GS.PlayerArray={PS,GetArrayNum=function(self)return #self end}
'''

# Append after WALL_SETUP and optional hostSetup(). The AI is its own participant,
# never a human controller with the bot flag toggled.
BOT_SETUP = r'''
AI_CLASS=object(7100,'Class','/Script/Prometheus.PMAIController')
BOT_MATH=object(7101,'KismetMathLibrary','/Script/Engine.Default__KismetMathLibrary')
registry[AI_CLASS.path]=AI_CLASS
registry[BOT_MATH.path]=BOT_MATH
function BOT_MATH:ClassIsChildOf(c,parent)
 return parent==AI_CLASS and c:GetFName():ToString()=='PMAIController'
end
AI=object(7102,'PMAIController','/Test/AI')
BPS=object(7103,'PlayerState_Game_C','/Test/BotPS')
BPAWN=object(7104,'Character_Base_C','/Test/BotPawn')
BPAWN.template=object(7105,'NiagaraSystem','/Skin/Bot/Visual')
AI.PlayerState=BPS;AI.Pawn=BPAWN
function AI:K2_GetPawn()return self.Pawn end
function AI:IsA(c)return BOT_MATH:ClassIsChildOf(self:GetClass(),c)end
BPS.owner=AI;BPS.bot=true;BPS.Pawn=BPAWN;BPS.AssignedTeam=2
function BPS:IsLocalPlayer()return self.player==true end
function BPS:IsABot()return self.bot end
function BPS:GetPawn()return self.Pawn end
BPAWN.PlayerState=BPS;BPAWN.Controller=AI;BPAWN.botControlled=true
function BPAWN:GetController()return self.Controller end
function BPAWN:IsBotControlled()return self.botControlled end
function BPAWN:IsDead()return self.dead==true end
function BPAWN:IsFullyInitialized()return not self.pending end
function BPAWN:IsLocallyControlled()return true end
function PS:IsABot()return false end
function PS:GetPawn()return PC.Pawn end
GS.PlayerArray=GS.PlayerArray or {PS,GetArrayNum=function(self)return #self end}
table.insert(GS.PlayerArray,BPS)
'''

EVENTS = r'''
local prevRequire=require
function require(key)
 if key=='local_practice_creation_effects' then return CreationModule end
 return prevRequire(key)
end
BPAWN.GetNiagaraTemplate=tailTemplate
local bind=HELPER.OSPlus_BindAtlasHaloDestroyed
local bindBot=HELPER_CLASS..':OSPlus_BindBotAtlasHaloDestroyed'
botBinds=0
HELPER.OSPlus_BindBotAtlasHaloDestroyed=fn(bindBot,function(helper,a,ps)
 assert(helper==HELPER and ps==BPS and a.owner==ps)
 botBinds=botBinds+1;bind(helper,a,ps)
end)
registry[bindBot]=HELPER.OSPlus_BindBotAtlasHaloDestroyed
botMaterials=0
BOT_MATERIAL_HELPER=HELPER_CLASS..':OSPlus_SetBotProjectileTeamColor'
registry[BOT_MATERIAL_HELPER]=fn(BOT_MATERIAL_HELPER,function(helper,a,ps,material,alpha)
 assert(helper==HELPER and ps==BPS and a.owner==ps)
 botMaterials=botMaterials+1;registry[MATERIAL_HELPER](helper,a,ps,material,alpha)
end)
HELPER.OSPlus_SetBotProjectileTeamColor=registry[BOT_MATERIAL_HELPER]
local base='/Game/Prometheus/Characters/'
GALE=base..'GravityMage/Abilities/Galeforce/HV_Galeforce.HV_Galeforce_C'
CYCLONE=base..'GravityMage/Abilities/Cyclone/HV_Cyclone.HV_Cyclone_C'
SEED=base..'Healer/Abilities/Secondary/HV_Seed.HV_Seed_C'
CHAIN=base..'EDMOni/Abilities/Primary/Proj_EDMOniChainLightning.Proj_EDMOniChainLightning_C'
for i,p in ipairs({GALE,SEED,CYCLONE,
 base..'Healer/Abilities/Secondary/HV_SeedBomb.HV_SeedBomb_C',
 base..'DrumOni/Abilities/Special/HV_DrumTrapWall_Base.HV_DrumTrapWall_Base_C'}) do
 registry[p]=object(7200+i,'BlueprintGeneratedClass',p)
end
GALE_CUE='/Game/WwiseAudio/Events/sfx/sfx_cha/sfx_cha_fini/sfx_cha_fini_doubletake_explode.sfx_cha_fini_doubletake_explode'
registry[GALE_CUE]=object(7206,'AkAudioEvent',GALE_CUE)
bursts={};disarms={};emitters={}
local spawn='/Script/Prometheus.PMGameplayStatics:SpawnNiagaraSystemWithId'
registry[spawn]=fn(spawn,function(_,vfx,ps,loc,rot,scale,life,attach,team,destroy,activate,cull,mode)
 bursts[#bursts+1]={id=vfx:ToString(),ps=ps,mode=mode}
end)
local disarm=SEED..':SpawnSteppedOnEffects'
registry[disarm]=fn(disarm,function(a)disarms[#disarms+1]=a end)
local emit='/Script/AkAudio.AkGameplayStatics:SpawnAkComponentAtLocation'
registry[emit]=fn(emit,function()
 local component=object(7300+#emitters,'AkComponent','/Test/Emitter/'..#emitters,'/Script/AkAudio.AkComponent')
 function component:GetAttachParent()return self.parent end
 emitters[#emitters+1]=component
 return component
end)
local attach='/Script/Engine.SceneComponent:K2_AttachToComponent'
registry[attach]=fn(attach,function(emitter,parent)emitter.parent=parent;return true end)
local newTail=tailComponent
function tailComponent(...)
 local c=newTail(...)
 c.classPath='/Script/Niagara.NiagaraComponent';registry[c.path]=c
 return c
end
local destroy='/Script/Engine.ActorComponent:K2_DestroyComponent'
registry[destroy]=fn(destroy,function(self,c)assert(self==c);c.alive=false end)
function actorFor(path,id)
 local a=object(id,path:match('%.([^%.]+)$'),'/Test/Skill_'..id,path)
 a.owner=BPS;a.instigator=BPAWN
 function a:GetOwnerPlayerState()return self.owner end
 function a:K2_GetActorLocation()return {X=1,Y=2,Z=3}end
 return a
end
SLOW=base..'NimbleBlaster/Abilities/SlowBomb/HV_SlowArea.HV_SlowArea_C'
local circle='/Game/Prometheus/Materials/Shared/M_Circle_TransparentIndicator.M_Circle_TransparentIndicator'
registry[circle]=object(7500,'Material',circle)
function BPS:GetHitIndicatorColor(kind)assert(kind==1);return {R=0.9,G=0.1,B=0.2,A=1}end
function slowArea()
 local a=actorFor(SLOW,7501)
 local cylinder=object(7502,'StaticMeshComponent',a.path..'.Cylinder')
 cylinder.owner=a;a.Cylinder=cylinder
 function cylinder:CreateDynamicMaterialInstance(slot,source)
  assert(slot==0 and source==registry[circle])
  local m=object(7503,'MaterialInstanceDynamic','/Test/SlowIndicator')
  function m:GetOuter()return cylinder end
  function m:SetVectorParameterValue(key,color)assert(key:ToString()=='Color');self.color=color end
  function m:K2_GetVectorParameterValue(key)return self.color end
  return m
 end
 function cylinder:SetMaterial(slot,m)assert(slot==0);self.assigned=m end
 function cylinder:GetMaterial(slot)assert(slot==0);return self.assigned end
 return a
end
function gale()
 local a=actorFor(GALE,7400)
 a.VolumeSize={X=100,Y=200,Z=50};a.NiagaraId=name('GaleBurst')
 return a
end
function cyclone()
 local a=actorFor(CYCLONE,7490)
 a.VolumeSize={X=400,Y=500,Z=100}
 a.CycloneCastVFXId=name('Cast');a.CycloneEndVFXId=name('End')
 a.VFX=object(7491,'SceneComponent',a.path..'.VFX');a.VFX.owner=a
 function a.VFX:K2_GetComponentLocation()return {X=0,Y=1,Z=2}end
 function a.VFX:K2_GetComponentRotation()return {Pitch=0,Yaw=1,Roll=0}end
 return a
end
function entered(a)hooks[a:GetClass():GetFullName():match('^Class (.+)$')..':ReceiveBeginPlay'](a)end
function removeFromRoster()assert(table.remove(GS.PlayerArray)==BPS)end
function noCosmetics()
 assert(#bursts==0 and #tailSpawns==0 and #audioCalls==0 and #disarms==0)
 assert(#materialCalls==0 and #bindCalls==0)
 local s=M.status()
 assert(s.active and s.actorAudioErrors==0 and s.creationErrors==0 and s.visualErrors==0,
        s.actorAudioCoverage..' / '..s.creationCoverage)
end
'''

CASES = {
    'human pulse error does not suppress subsequent bot visuals': r'''
        local a=tail('octavia_bassdrop',8001,PS,PAWN);a.VFXSpawn.owner=PS;entered(a)
        assert(M.status().visualErrors==1 and #tailSpawns==0)
        entered(tail('octavia_bassdrop',8002,BPS,BPAWN))
        assert(#tailSpawns==1 and tailSpawns[1].template==BPAWN.template)
    ''',
    'bot pulse error does not suppress subsequent player visuals': r'''
        local a=tail('octavia_bassdrop',8001,BPS,BPAWN);a.VFXSpawn.owner=BPS;entered(a)
        assert(M.status().visualErrors==1 and #tailSpawns==0)
        entered(tail('octavia_bassdrop',8002,PS,PAWN))
        assert(#tailSpawns==1 and tailSpawns[1].template==PAWN.template)
    ''',
    'bot slow area uses its own team and applies the material only once': r'''
        local a=slowArea();local paint=hooks[SLOW..':SetTeamColor']
        paint(a);paint(a)
        assert(a.Cylinder.assigned and a.Cylinder.assigned.color.R==0.9)
        assert(M.status().slowAreaReturns==1 and M.status().slowAreaDuplicates==1)
    ''',
    'malformed bot slow area cannot retire the player material repair': r'''
        local a=slowArea();a.Cylinder=nil;hooks[SLOW..':SetTeamColor'](a)
        assert(M.status().botSlowAreaDisabled and not M.status().slowAreaDisabled)
        local b=slowArea();b.owner=PS;b.instigator=PAWN;PS.GetHitIndicatorColor=BPS.GetHitIndicatorColor
        hooks[SLOW..':SetTeamColor'](b)
        assert(b.Cylinder.assigned and M.status().slowAreaReturns==1)
    ''',
    'bot slow area after removal leaves the floor untouched': r'''
        local a=slowArea();removeFromRoster();hooks[SLOW..':SetTeamColor'](a)
        assert(not a.Cylinder.assigned and M.status().slowAreaAttempts==0 and M.status().slowAreaErrors==0)
    ''',
    'bot slow area with a stale native owner and live predicted owner cannot paint': r'''
        local a=slowArea();a.owner=PS;function a:GetOwnerPlayerState()return BPS end
        hooks[SLOW..':SetTeamColor'](a)
        assert(not a.Cylinder.assigned and M.status().slowAreaAttempts==0 and M.status().slowAreaErrors==0)
    ''',
    'Atlas binds destruction once through the bot helper before playing': r'''
        local a=halo(6789,BPS,BPAWN)
        audioBoundary=function()assert(botBinds==1 and HELPER.AtlasAudioBound)end
        begin(a);begin(a)
        assert(botBinds==1 and #bindCalls==1 and bindCalls[1].actor==a and bindCalls[1].ps==BPS)
        assert(#audioCalls==2 and M.status().actorAudioLoops==1)
        finish(a);finish(a);assert(#audioCalls==2 and M.status().actorAudioLoops==0)
    ''',
    'removed Atlas bot still retires the exact playing loop': r'''
        local a=halo(6789,BPS,BPAWN);begin(a)
        assert(botBinds==1 and M.status().actorAudioLoops==1)
        removeFromRoster();finish(a);finish(a)
        assert(#audioCalls==3 and audioCalls[3].stop==102 and M.status().actorAudioLoops==0)
    ''',
    'failed bot Atlas bind does not start unowned cues or break a later human halo': r'''
        failedBind=true;begin(halo(6789,BPS,BPAWN))
        assert(botBinds==1 and #audioCalls==0 and M.status().actorAudioLoops==0)
        failedBind=false;local a=halo(6790);begin(a)
        assert(#bindCalls==2 and botBinds==1 and bindCalls[2].ps==PS and #audioCalls==2)
        finish(a)
    ''',
    'missing bot Atlas helper never falls back to human binding': r'''
        HELPER.OSPlus_BindBotAtlasHaloDestroyed=nil;registry[HELPER_CLASS..':OSPlus_BindBotAtlasHaloDestroyed']=nil
        begin(halo(6789,BPS,BPAWN));assert(#bindCalls==0 and #audioCalls==0)
        local a=halo(6790);begin(a)
        assert(#bindCalls==1 and bindCalls[1].ps==PS and #audioCalls==2)
        finish(a)
    ''',
    'inherited color event preserves checker, alpha, owner and subsequent human dispatch': r'''
        local a=colored(760,nil,BPS,BPAWN);materialEvent(a,0.625,true)
        assert(#materialCalls==1 and botMaterials==1 and materialCalls[1].ps==BPS,M.status().botProjectileMaterialCoverage)
        assert(materialCalls[1].actor==a and materialCalls[1].alpha==0.625)
        assert(materialCalls[1].material.path==MATERIAL_ROOT..'M_Team_Temp_Checkered.M_Team_Temp_Checkered')
        materialEvent(colored(761),0.25,false)
        assert(#materialCalls==2 and botMaterials==1 and materialCalls[2].ps==PS)
        assert(materialCalls[2].alpha==0.25 and scans==scanBaseline)
        assert(M.status().botProjectileMaterialCoverage:find('base:1/1/2/0/0',1,true))
        assert(M.status().projectileMaterialCoverage:find('base:1/1/2/0/0',1,true))
    ''',
    'Cannon override renders bot material with authored full opacity': r'''
        materialEvent(colored(762,CANNON,BPS,BPAWN),0.2,true,'cannon')
        assert(botMaterials==1 and materialCalls[1].ps==BPS and materialCalls[1].alpha==1)
        assert(materialCalls[1].material.path==MATERIAL_ROOT..'M_Spirit_Temp.M_Spirit_Temp')
    ''',
    'removal during material dispatch does not report success or affect human shots': r'''
        materialBoundary=removeFromRoster;materialEvent(colored(763,nil,BPS,BPAWN),1,false)
        assert(botMaterials==1 and M.status().botProjectileMaterialCoverage:find('base:1/0',1,true))
        materialBoundary=nil;materialEvent(colored(764),1,false)
        assert(#materialCalls==2 and materialCalls[2].ps==PS)
    ''',
    'failed bot color helper isolates the bot recipe and keeps human shots live': r'''
        materialReject=true;materialEvent(colored(765,nil,BPS,BPAWN),0.8,false)
        materialReject=false;materialEvent(colored(766,nil,BPS,BPAWN),0.5,true)
        assert(botMaterials==1 and M.status().botProjectileMaterialCoverage:find('base:1/0/0/0/1:disabled',1,true))
        materialEvent(colored(767),0.6,true)
        assert(#materialCalls==2 and materialCalls[2].ps==PS and M.status().active)
        assert(M.status().projectileMaterialCoverage:find('base:1/1/2/0/0',1,true))
        materialEvent(colored(768,CANNON,BPS,BPAWN),0.4,false,'cannon')
        assert(#materialCalls==3 and botMaterials==2 and materialCalls[3].ps==BPS)
    ''',
    'failed human color helper does not disable bot shots': r'''
        materialReject=true;materialEvent(colored(770),0.8,false);materialReject=false
        assert(M.status().projectileMaterialCoverage:find('base:1/0/0/0/1:disabled',1,true))
        materialEvent(colored(771,nil,BPS,BPAWN),1,false)
        assert(#materialCalls==2 and botMaterials==1 and materialCalls[2].ps==BPS)
        assert(M.status().botProjectileMaterialCoverage:find('base:1/1/2/0/0',1,true))
    ''',
    'human control still emits while AI is present': r'''
        local a=gale();a.owner=PS;a.instigator=PAWN
        entered(a);entered(tail('octavia_bassdrop',7452,PS,PAWN))
        assert(#bursts==1 and bursts[1].ps==PS and #tailSpawns==1 and tailSpawns[1].template==PAWN.template)
        assert(#audioCalls==2 and audioCalls[1].pawn==PAWN and audioCalls[2].emitter==PAWN)
    ''',
    'six bots with the full party retain distinct skin and audio identities': r'''
        local function copy(o,id)
            local duplicate=object(id,o.kind,o.path..id)
            for k,v in pairs(o)do if duplicate[k]==nil then duplicate[k]=v end end
            return duplicate
        end
        local function add(id,sourcePS,sourcePawn,controller)
            local ps=copy(sourcePS,id);local pawn=copy(sourcePawn,id+1);local owner=copy(controller,id+2)
            ps.owner=owner;ps.Pawn=pawn
            function ps:GetPawn()return self.Pawn end
            pawn.Controller=owner;pawn.PlayerState=ps;owner.Pawn=pawn;owner.PlayerState=ps
            pawn.template=object(id+3,'NiagaraSystem','/Skin/Other/'..id)
            table.insert(GS.PlayerArray,ps)
            return ps,pawn,owner
        end
        if RPS and #DRIVER.ClientConnections>0 then
            local _,_,other=add(8000,RPS,RPAWN,REMOTE)
            local connection=copy(CONNECTION,8004)
            connection.PlayerController=other;connection.OwningActor=other
            other.NetConnection=connection;other.Player=connection
            table.insert(DRIVER.ClientConnections,connection)
        end
        local ps,pawn
        for i=1,5 do ps,pawn=add(8100+i*10,BPS,BPAWN,AI)end
        entered(tail('octavia_bassdrop',8200,BPS,BPAWN));entered(tail('octavia_bassdrop',8201,ps,pawn))
        assert(#audioCalls==2 and audioCalls[1].emitter==BPAWN and audioCalls[2].emitter==pawn)
        assert(#tailSpawns==2 and tailSpawns[1].template==BPAWN.template and tailSpawns[2].template==pawn.template)
        assert(tailColors[1].ps==BPS and tailColors[2].ps==ps and scans==scanBaseline)
        if #DRIVER.ClientConnections>0 then
            RPAWN.GetNiagaraTemplate=tailTemplate
            entered(tail('octavia_bassdrop',8202,RPS,RPAWN))
            assert(#audioCalls==3 and audioCalls[3].emitter==RPAWN and tailColors[3].ps==RPS)
        end
    ''',
    'Octavia primary launches a single projectile loop that retires after bot removal': r'''
        local a=actorFor(CHAIN,7401)
        a.HitCollision=object(7402,'SceneComponent','/Test/Collision')
        a.HitCollision.owner=a
        function a.HitCollision:K2_GetComponentLocation()return {X=11,Y=22,Z=33}end
        entered(a);entered(a)
        assert(#emitters==1 and emitters[1].parent==a.HitCollision,M.status().actorAudioCoverage)
        assert(#audioCalls==1 and audioCalls[1].pawn==BPAWN and audioCalls[1].actor==a)
        assert(audioCalls[1].cue.path:find('sfx_cha_octavia_sonicboom_projectile',1,true))
        assert(M.status().botAudioReturns==1)
        removeFromRoster();a.destroying=true
        hooks[CHAIN..':ReceiveDestroyed'](a);hooks[CHAIN..':ReceiveDestroyed'](a)
        assert(#audioCalls==2 and audioCalls[2].stop==101 and M.status().actorAudioLoops==0)
    ''',
    'Octavia pulse emits once with the bot template, team and emitter': r'''
        local a=tail('octavia_bassdrop',7450,BPS,BPAWN);entered(a);entered(a)
        assert(#tailSpawns==1 and tailSpawns[1].template==BPAWN.template)
        assert(tailColors[1].ps==BPS and #audioCalls==1 and audioCalls[1].emitter==BPAWN)
        assert(scans==scanBaseline)
    ''',
    'Finii activation uses owner PS in local mode and bot as audio mix': r'''
        local a=gale();entered(a);entered(a)
        assert(#bursts==1 and bursts[1].ps==BPS and bursts[1].mode==0 and bursts[1].id=='GaleBurst',M.status().creationCoverage)
        assert(#audioCalls==1 and audioCalls[1].cue==registry[GALE_CUE])
        assert(audioCalls[1].pawn==BPAWN and audioCalls[1].actor==a)
    ''',
    'Finii creation stays with the bot skin and retires alongside its sound': r'''
        local a=cyclone();entered(a);entered(a)
        assert(#tailSpawns==1 and tailSpawns[1].ps==BPS and tailSpawns[1].template==BPAWN.template)
        assert(a.SpawnVFX.alive and M.status().creationOwned==1 and M.status().actorAudioLoops==1)
        a.destroying=true;hooks[CYCLONE..':ReceiveDestroyed'](a);hooks[CYCLONE..':ReceiveDestroyed'](a)
        assert(#tailSpawns==2 and tailTemplates[2].id=='End' and not a.SpawnVFX.alive)
        assert(#audioCalls==3 and audioCalls[3].stop==101 and M.status().actorAudioLoops==0 and M.status().creationOwned==0)
    ''',
    'Finii removal cleans both persistent resources without an extra ending burst': r'''
        local a=cyclone();entered(a);removeFromRoster();a.destroying=true
        hooks[CYCLONE..':ReceiveDestroyed'](a)
        assert(#tailSpawns==1 and not a.SpawnVFX.alive and M.status().creationOwned==0)
        assert(#audioCalls==3 and audioCalls[3].stop==101 and M.status().actorAudioLoops==0)
    ''',
    'Nao seed disarm is gated on actual contact and deduplicated': r'''
        local a=actorFor(SEED,7403);local step=hooks[SEED..':OnRep_bEnemySteppedOnSeed']
        a.bEnemySteppedOnSeed=false;step(a);assert(#disarms==0)
        a.bEnemySteppedOnSeed=true;step(a);step(a)
        assert(#disarms==1 and disarms[1]==a,M.status().creationCoverage)
    ''',
    'roster departure inside an audio post cancels follow-up and stops the new loop': r'''
        audioBoundary=removeFromRoster;audioBegin(blast(BPS,BPAWN))
        assert(#audioCalls==2 and audioCalls[2].stop==101 and M.status().actorAudioLoops==0)
    ''',
    'stale actor after pawn replacement never borrows the replacement or player visuals': r'''
        local a=gale();local b=blast(BPS,BPAWN);a.instigator=PAWN;b.instigator=PAWN
        entered(a);audioBegin(b);noCosmetics()
    ''',
    'mismatched predicted owner never colors a bot creation as the human': r'''
        local a=gale()
        function a:GetOwnerPlayerState()return PS end
        entered(a);noCosmetics()
    ''',
    'owner change at template lookup cancels the pending bot creation': r'''
        local a=cyclone()
        tailBoundary=function(stage)
            if stage=='template' then
                function a:GetOwnerPlayerState()return PS end
            end
        end
        entered(a)
        assert(#tailSpawns==0 and M.status().creationOwned==0 and M.status().creationErrors==0)
    ''',
    'guest replica actors never play supplements': r'''
        local a=gale();local b=blast(BPS,BPAWN);a.authority=false;b.authority=false
        entered(a);audioBegin(b);noCosmetics()
    ''',
}
for reason, change in {
    'removed bot': 'removeFromRoster()',
    'duplicate roster entry': 'table.insert(GS.PlayerArray,BPS)',
    'retiring pawn': 'BPAWN.destroying=true',
    'dead pawn': 'BPAWN.dead=true',
    'uninitialized pawn': 'BPAWN.pending=true',
    'foreign world': 'BPS.world=object(7550,"World","/Other")',
    'non-authoritative controller': 'AI.authority=false',
    'non-authoritative player state': 'BPS.authority=false',
    'non-authoritative pawn': 'BPAWN.authority=false',
    'AI teardown': 'AI.destroying=true',
    'player state teardown': 'BPS.destroying=true',
    'AI player state mismatch': 'AI.PlayerState=PS',
    'AI controller mismatch': 'BPAWN.Controller=PC',
    'pawn player state mismatch': 'BPAWN.PlayerState=PS',
    'non-bot owner': 'BPS.bot=false',
    'mismatched bot owner': 'BPS.owner=PC',
    'different bot pawn': 'AI.Pawn=PAWN',
    'false AI controller': 'AI.kind="PlayerController_Practice_C"',
    'non-bot pawn': 'BPAWN.botControlled=false',
    'local player impostor': 'BPS.player=true',
}.items():
    CASES['reject ' + reason] = change + r'''
        entered(gale());audioBegin(blast(BPS,BPAWN))
        entered(tail('octavia_bassdrop',7450,BPS,BPAWN))
        begin(halo(6789,BPS,BPAWN));materialEvent(colored(760,nil,BPS,BPAWN),0.5,true)
        noCosmetics()
    '''


def run(source=SOURCE):
    results = []
    for role, init in [('solo', SOLO_PARTY), ('host', 'hostSetup()\n'), ('standalone', '')]:
        cases = CASES if role != 'standalone' else {
            'debug helper leaves AI effects alone': r'''
                entered(gale());audioBegin(blast(BPS,BPAWN));entered(tail('octavia_bassdrop',7450,BPS,BPAWN))
                begin(halo(6789,BPS,BPAWN));materialEvent(colored(760,nil,BPS,BPAWN),0.5,true)
                noCosmetics()
            ''',
        }
        for name, case in cases.items():
            result = {'name': role + ' ' + name}
            try:
                lua = LuaRuntime(unpack_returned_tuples=True)
                lua.globals().AudioRecipes = lua.execute(RECIPES.read_text(encoding='utf-8'))
                lua.execute(TAIL_SETUP + init + BOT_SETUP + AUDIO_SETUP + HOOKS + HALO_SETUP + MATERIAL_SETUP + EVENTS)
                lua.globals().AudioModule = lua.execute(AUDIO.read_text(encoding='utf-8'))
                lua.globals().CreationModule = lua.execute(CREATION.read_text(encoding='utf-8'))
                lua.globals().M = lua.execute(source)
                lua.execute('wallStarted();assert(M.status().creationReady and M.status().actorAudioActive)\n' + case)
                result['passed'] = True
            except Exception as error:
                result.update(passed=False, error=str(error))
            results.append(result)
    return dict(effectsSha256=hashlib.sha256(source.encode()).hexdigest(), cases=results,
                passed=sum(x['passed'] for x in results), total=len(results))


if __name__ == '__main__':
    report = run()
    print(json.dumps(report, indent=2))
    raise SystemExit(report['passed'] != report['total'])
