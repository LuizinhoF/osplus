#include "OSPlusCharacterHitAuthoringLibrary.h"
#include "PracticePresentationSchema.h"
#include "Components/CapsuleComponent.h"
#include "UObject/StrongObjectPtr.h"

// Exact cosmetic subset of shipping PMCharacter::SpawnHitEffects_Implementation
// (0x141efec90, shipping SHA256 2100f77f...e1c). Authority exits before this
// subset. Never dispatch the whole character event, hit audio, damage, or RPC.
namespace PracticeCharacterHit
{
using PracticeEffects::Builder;
constexpr const TCHAR* FunctionName=TEXT("OSPlus_RenderCharacterHit");
constexpr const TCHAR* Success=TEXT("CharacterHitSucceeded");
constexpr const TCHAR* Result=TEXT("CharacterHitResult");
constexpr const TCHAR* Returns=TEXT("CharacterHitReturns");
constexpr const TCHAR* Resolved=TEXT("CharacterHitTemplateResolved");
constexpr const TCHAR* Fallback=TEXT("CharacterHitUsedNormalFallback");
constexpr const TCHAR* Busy=TEXT("CharacterHitBusy");
UEdGraphPin* Check(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Condition,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* B=G.Node<UK2Node_IfThenElse>();if(Comment)B->NodeComment=Comment;G.Link(Exec,B->GetExecPin());G.Link(Condition,B->GetConditionPin());
    G.Return(G.Set(G.Set(B->GetElsePin(),Busy,nullptr,TEXT("false")),Result,nullptr,*FString::FromInt(Code)));return B->GetThenPin();
}
UEdGraphPin* Valid(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Value,int32 Code,const TCHAR* Comment=nullptr)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Value,G.Pin(C,TEXT("Object")));return Check(G,Exec,C->GetReturnValuePin(),Code,Comment);
}
bool Build(UBlueprint* BP,FString& Error)
{
    for(const TCHAR* N:{Success,Resolved,Fallback,Busy})if(!PracticeEffects::AddVariable(BP,N,PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Boolean),TEXT("false")))return false;
    for(const TCHAR* N:{Result,Returns})if(!PracticeEffects::AddVariable(BP,N,PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Int),TEXT("0")))return false;
    UEdGraph* Graph=nullptr;auto* E=PracticeEffects::Function(BP,FunctionName,Graph);
    auto Add=[&](const TCHAR* N,FEdGraphPinType T){return E->CreateUserDefinedPin(N,T,EGPD_Output);};
    auto* Target=Add(TEXT("Target"),PracticeEffects::ObjectType(APMCharacter::StaticClass()));
    auto* Instigator=Add(TEXT("Instigator"),PracticeEffects::ObjectType(APMCharacter::StaticClass()));
    auto* Direction=Add(TEXT("NormalizedDirection"),PracticeEffects::StructType(TBaseStructure<FVector>::Get()));
    auto* Id=Add(TEXT("FXId"),PracticeSharedTargeting::Simple(UEdGraphSchema_K2::PC_Name));
    auto* HitType=Add(TEXT("HitType"),PracticeSharedTargeting::EnumType(StaticEnum<EKnockBackHitType>()));
    auto SoftType=PracticeEffects::ObjectType(UNiagaraSystem::StaticClass());SoftType.PinCategory=UEdGraphSchema_K2::PC_SoftObject;
    FBPVariableDescription Selected;Selected.VarName=TEXT("SelectedTemplate");Selected.VarGuid=FGuid::NewGuid();Selected.VarType=SoftType;Selected.PropertyFlags=CPF_BlueprintVisible;E->LocalVariables.Add(Selected);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Reentry=G.Node<UK2Node_IfThenElse>();G.Link(E->GetThenPin(),Reentry->GetExecPin());G.Link(G.Get(Busy),Reentry->GetConditionPin());G.Return(Reentry->GetThenPin());
    auto* Exec=G.Set(Reentry->GetElsePin(),Busy,nullptr,TEXT("true"));for(const TCHAR* N:{Success,Resolved,Fallback})Exec=G.Set(Exec,N,nullptr,TEXT("false"));Exec=G.Set(Exec,Result,nullptr,TEXT("0"));
    Exec=Check(G,Exec,G.Get(TEXT("EffectsActive")),100,TEXT("CHARACTER_HIT_ADMISSION_START"));
    auto* PC=G.Get(TEXT("ConfiguredController"));Exec=Valid(G,Exec,PC,101);Exec=Valid(G,Exec,Target,102);Exec=Valid(G,Exec,Instigator,103);
    auto* Current=G.Call(UGameplayStatics::StaticClass(),TEXT("GetPlayerController"));G.Default(Current,TEXT("PlayerIndex"),TEXT("0"));
    Exec=Check(G,Exec,G.EqualObject(PC,Current->GetReturnValuePin()),104);Exec=Check(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PC)->GetReturnValuePin(),105);
    Exec=Check(G,Exec,G.Call(AController::StaticClass(),TEXT("IsLocalController"),PC)->GetReturnValuePin(),106);Exec=Check(G,Exec,G.Call(APMPlayerControllerGame::StaticClass(),TEXT("IsInPracticeGameMode"),PC)->GetReturnValuePin(),107);
    auto* Outer=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(G.Self,G.Pin(Outer,TEXT("Object")));
    for(auto* Actor:{Target,Instigator})
    {
        Exec=Check(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),Actor)->GetReturnValuePin(),108);Exec=Check(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Actor)->GetReturnValuePin()),109);
        auto* O=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(Actor,G.Pin(O,TEXT("Object")));Exec=Check(G,Exec,G.EqualObject(Outer->GetReturnValuePin(),O->GetReturnValuePin()),110);
        auto* PS=G.CastObject(G.Get(TEXT("PlayerState"),APawn::StaticClass(),Actor),APMPlayerState::StaticClass());Exec=Valid(G,Exec,PS,111);
        auto* Pawn=G.Call(APlayerState::StaticClass(),TEXT("GetPawn"),PS);if(Pawn->GetExecPin())Exec=G.Chain(Exec,Pawn);Exec=Check(G,Exec,G.EqualObject(Actor,Pawn->GetReturnValuePin()),112);
    }
    auto* Skin=G.Call(APMCharacter::StaticClass(),TEXT("GetSkinData"),Instigator)->GetReturnValuePin();Exec=Valid(G,Exec,Skin,10,TEXT("CHARACTER_HIT_RENDER_START"));
    auto* HasId=G.Call(UKismetMathLibrary::StaticClass(),TEXT("NotEqual_NameName"));G.Link(Id,G.Pin(HasId,TEXT("A")));G.Default(HasId,TEXT("B"),TEXT("None"));Exec=Check(G,Exec,HasId->GetReturnValuePin(),11);
    auto* OuterFind=G.Call(UBlueprintMapLibrary::StaticClass(),TEXT("Map_Find"));G.Link(G.Get(TEXT("HitFXTemplates"),UPMSkinData::StaticClass(),Skin),G.Pin(OuterFind,TEXT("TargetMap")));G.Link(Id,G.Pin(OuterFind,TEXT("Key")));Exec=Check(G,Exec,OuterFind->GetReturnValuePin(),12);
    auto* Break=G.Node<UK2Node_BreakStruct>();Break->StructType=FPerKnockBackHitTypeVFX::StaticStruct();Break->ReconstructNode();G.Link(G.Pin(OuterFind,TEXT("Value")),G.Pin(Break,TEXT("PerKnockBackHitTypeVFX")));
    auto* Find=G.Call(UBlueprintMapLibrary::StaticClass(),TEXT("Map_Find"));G.Link(G.Pin(Break,TEXT("PerKnockBackTypeVFX")),G.Pin(Find,TEXT("TargetMap")));G.Link(HitType,G.Pin(Find,TEXT("Key")));
    auto* Found=G.Node<UK2Node_IfThenElse>();G.Link(Exec,Found->GetExecPin());G.Link(Find->GetReturnValuePin(),Found->GetConditionPin());
    auto* Exact=PracticeTeamMaterials::LocalSet(G,Found->GetThenPin(),Selected,G.Pin(Find,TEXT("Value")));
    auto* Normal=G.Call(UBlueprintMapLibrary::StaticClass(),TEXT("Map_Find"));G.Link(G.Pin(Break,TEXT("PerKnockBackTypeVFX")),G.Pin(Normal,TEXT("TargetMap")));G.Default(Normal,TEXT("Key"),TEXT("Normal"));
    Exec=Check(G,Found->GetElsePin(),Normal->GetReturnValuePin(),13);Exec=G.Set(Exec,Fallback,nullptr,TEXT("true"));Exec=PracticeTeamMaterials::LocalSet(G,Exec,Selected,G.Pin(Normal,TEXT("Value")));
    auto* Load=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("LoadAsset_Blocking"));G.Link(PracticeSharedTargeting::LocalGet(G,Selected),G.Pin(Load,TEXT("Asset")));G.Link(Exact,Load->GetExecPin());G.Link(Exec,Load->GetExecPin());
    auto* Template=G.CastObject(Load->GetReturnValuePin(),UNiagaraSystem::StaticClass());Exec=Valid(G,Load->GetThenPin(),Template,14);Exec=G.Set(Exec,Resolved,nullptr,TEXT("true"));
    auto* Capsule=G.Get(TEXT("CapsuleComponent"),ACharacter::StaticClass(),Target);Exec=Valid(G,Exec,Capsule,15);
    auto* Radius=G.Call(UCapsuleComponent::StaticClass(),TEXT("GetScaledCapsuleRadius"),Capsule);
    auto* Offset=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Multiply_VectorFloat"));G.Link(Direction,G.Pin(Offset,TEXT("A")));G.Link(Radius->GetReturnValuePin(),G.Pin(Offset,TEXT("B")));
    auto* Position=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_VectorVector"));G.Link(G.Call(AActor::StaticClass(),TEXT("K2_GetActorLocation"),Target)->GetReturnValuePin(),G.Pin(Position,TEXT("A")));G.Link(Offset->GetReturnValuePin(),G.Pin(Position,TEXT("B")));
    auto* Rotation=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Conv_VectorToRotator"));G.Link(Direction,G.Pin(Rotation,TEXT("InVec")));
    auto* Native=G.Call(UPMGameplayStatics::StaticClass(),TEXT("CreateSystemAttached"));G.Pin(Native,UEdGraphSchema_K2::PN_Self)->DefaultObject=GetMutableDefault<UPMGameplayStatics>();
    G.Link(G.CastObject(G.Get(TEXT("PlayerState"),APawn::StaticClass(),Instigator),APMPlayerState::StaticClass()),G.Pin(Native,TEXT("OwnerPlayerState")));G.Link(Template,G.Pin(Native,TEXT("SystemTemplate")));G.Link(Position->GetReturnValuePin(),G.Pin(Native,TEXT("WorldLocation")));G.Link(Rotation->GetReturnValuePin(),G.Pin(Native,TEXT("WorldRotation")));G.Default(Native,TEXT("WorldScale"),TEXT("1,1,1"));
    for(const TCHAR* Flag:{TEXT("bApplyTeamColors"),TEXT("bAutoActivate"),TEXT("bAutoDestroy")})G.Default(Native,Flag,TEXT("true"));G.Default(Native,TEXT("bPreCullCheck"),TEXT("false"));
    Exec=G.Increment(G.Chain(Exec,Native),Returns);Exec=Valid(G,Exec,Native->GetReturnValuePin(),16);Exec=G.Set(Exec,Success,nullptr,TEXT("true"));Exec=G.Set(Exec,Result,nullptr,TEXT("1"));G.Return(G.Set(Exec,Busy,nullptr,TEXT("false")));Error+=G.Errors;return G.OK;
}
bool Controls(UBlueprint* BP,FString& Detail);
}

namespace PracticeCharacterHit
{
bool Controls(UBlueprint* BP,FString& Detail)
{
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!World||!BP||!BP->GeneratedClass||!BP->GeneratedClass->FindFunctionByName(FunctionName)){Detail=TEXT("character hit function unavailable");return false;}
    TGuardValue<bool> Script(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/CharacterHit_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));Package->SetFlags(RF_Transient);
    auto* Target=World->SpawnActor<APMCharacter>(Spawn);auto* Instigator=World->SpawnActor<APMCharacter>(Spawn);auto* PS=World->SpawnActor<APMPlayerState>(Spawn);
    FindFProperty<FObjectPropertyBase>(APawn::StaticClass(),TEXT("PlayerState"))->SetObjectPropertyValue_InContainer(Instigator,PS);
    auto* Skin=NewObject<UPMSkinData>(Package);Instigator->DebugSkinData=Skin;
    auto* ExactSystem=NewObject<UNiagaraSystem>(Package,TEXT("ExactSystem"));auto* NormalSystem=NewObject<UNiagaraSystem>(Package,TEXT("NormalSystem"));
    // CompileBlueprint below can collect unreferenced transient fixtures. These
    // data assets have no shipping counterpart and must live across compilation.
    TStrongObjectPtr<UPMSkinData> KeepSkin(Skin);
    TStrongObjectPtr<UNiagaraSystem> KeepExact(ExactSystem),KeepNormal(NormalSystem);
    auto* Component=NewObject<UNiagaraComponent>(Target);Target->AddInstanceComponent(Component);
    auto& Capture=UPMGameplayStatics::CharacterHitCapture;Capture=FOSPlusCharacterHitCapture();Capture.ReturnComponent=Component;
    auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);
    auto GetInt=[&](const TCHAR* N){return FindFProperty<FIntProperty>(Helper->GetClass(),N)->GetPropertyValue_InContainer(Helper);};
    auto GetBool=[&](const TCHAR* N){return FindFProperty<FBoolProperty>(Helper->GetClass(),N)->GetPropertyValue_InContainer(Helper);};
    auto Invoke=[&](FName Id,EKnockBackHitType Type)
    {
        const FVector Direction(0.36,-0.48,0.8);
        auto* F=Helper->FindFunction(FunctionName);FStructOnScope P(F);
        FindFProperty<FObjectPropertyBase>(F,TEXT("Target"))->SetObjectPropertyValue_InContainer(P.GetStructMemory(),Target);
        FindFProperty<FObjectPropertyBase>(F,TEXT("Instigator"))->SetObjectPropertyValue_InContainer(P.GetStructMemory(),Instigator);
        *FindFProperty<FStructProperty>(F,TEXT("NormalizedDirection"))->ContainerPtrToValuePtr<FVector>(P.GetStructMemory())=Direction;
        FindFProperty<FNameProperty>(F,TEXT("FXId"))->SetPropertyValue_InContainer(P.GetStructMemory(),Id);
        auto* T=FindFProperty<FEnumProperty>(F,TEXT("HitType"));
        if(T)T->GetUnderlyingProperty()->SetIntPropertyValue(T->ContainerPtrToValuePtr<void>(P.GetStructMemory()),static_cast<uint64>(Type));
        else FindFProperty<FByteProperty>(F,TEXT("HitType"))->SetPropertyValue_InContainer(P.GetStructMemory(),static_cast<uint8>(Type));
        Helper->ProcessEvent(F,P.GetStructMemory());
    };
    int32 Cases=0;bool Passed=true;FString Failures;auto Case=[&](bool OK,const TCHAR* Label){++Cases;if(!OK){Passed=false;Failures+=FString(Label)+TEXT("; ");}};
    Invoke(TEXT("Hit"),EKnockBackHitType::Normal);Case(GetInt(Result)==100&&!GetBool(Busy)&&Capture.Calls==0,TEXT("inactive helper rejects before lookup or native renderer"));World->DestroyActor(Helper);
    auto* Copy=DuplicateObject<UBlueprint>(BP,Package,TEXT("HitHelper"));UEdGraph* Graph=nullptr;
    for(const auto& G:Copy->FunctionGraphs)if(G->GetFName()==FunctionName)Graph=G.Get();UK2Node_IfThenElse *Start=nullptr,*Render=nullptr;
    for(const auto& N:Graph->Nodes)if(auto* B=Cast<UK2Node_IfThenElse>(N.Get())){if(B->NodeComment==TEXT("CHARACTER_HIT_ADMISSION_START"))Start=B;if(B->NodeComment==TEXT("CHARACTER_HIT_RENDER_START"))Render=B;}
    if(!Start||!Render||Start->GetExecPin()->LinkedTo.Num()!=1){Detail=TEXT("character hit fixture boundary unavailable");return false;}
    auto* Prev=Start->GetExecPin()->LinkedTo[0];Start->GetExecPin()->BreakAllPinLinks();Render->GetExecPin()->BreakAllPinLinks();GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Prev,Render->GetExecPin());FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copy);FKismetEditorUtilities::CompileBlueprint(Copy);
    if(Copy->Status==BS_Error){Detail=TEXT("character hit fixture compile failed");return false;}Helper=World->SpawnActor<AActor>(Copy->GeneratedClass,Spawn);
    Target->SetActorLocation(FVector(127,-61,33));Target->GetCapsuleComponent()->SetCapsuleRadius(47);Target->SetActorScale3D(FVector(1.4,0.8,2));
    for(uint8 Value=0;Value<5;++Value)
    {
        const auto Type=static_cast<EKnockBackHitType>(Value);auto& Map=Skin->HitFXTemplates.FindOrAdd(TEXT("Hit")).PerKnockBackTypeVFX;Map.Reset();Map.Add(EKnockBackHitType::Normal,NormalSystem);Map.Add(Type,ExactSystem);
        const int32 Before=Capture.Calls;Invoke(TEXT("Hit"),Type);const FVector Direction(0.36,-0.48,0.8);
        Case(GetBool(Success)&&GetInt(Result)==1&&GetBool(Resolved)&&!GetBool(Fallback)&&!GetBool(Busy)&&Capture.Calls==Before+1&&Capture.Template==ExactSystem&&Capture.Owner==PS,TEXT("exact hit-type selection renders once with instigator ownership"));
        Case(Capture.Location.Equals(Target->GetActorLocation()+Direction*Target->GetCapsuleComponent()->GetScaledCapsuleRadius(),0.0001)&&Capture.Rotation.Equals(Direction.Rotation(),0.0001)&&Capture.Scale==FVector::OneVector&&Capture.TeamColors&&Capture.Activate&&Capture.Destroy&&!Capture.PreCull,TEXT("exact shipping location rotation unit scale and four renderer flags"));
    }
    auto& Map=Skin->HitFXTemplates.FindChecked(TEXT("Hit")).PerKnockBackTypeVFX;Map.Reset();Map.Add(EKnockBackHitType::Normal,NormalSystem);Invoke(TEXT("Hit"),EKnockBackHitType::Heavy);
    Case(GetBool(Success)&&GetBool(Fallback)&&Capture.Template==NormalSystem,TEXT("absent requested type selects Normal"));
    int32 Before=Capture.Calls;Map.Add(EKnockBackHitType::Heavy,TSoftObjectPtr<UNiagaraSystem>());Invoke(TEXT("Hit"),EKnockBackHitType::Heavy);
    Case(!GetBool(Success)&&GetInt(Result)==14&&!GetBool(Fallback)&&!GetBool(Resolved)&&!GetBool(Busy)&&Capture.Calls==Before,TEXT("present null requested value does not fall back"));
    Map.Reset();Invoke(TEXT("Hit"),EKnockBackHitType::Heavy);Case(GetInt(Result)==13&&Capture.Calls==Before&&!GetBool(Busy),TEXT("both requested and Normal keys absent"));
    Invoke(TEXT("Missing"),EKnockBackHitType::Normal);Case(GetInt(Result)==12&&Capture.Calls==Before,TEXT("missing outer FXId"));
    Skin->HitFXTemplates.FindOrAdd(NAME_None).PerKnockBackTypeVFX.Add(EKnockBackHitType::Normal,NormalSystem);Invoke(NAME_None,EKnockBackHitType::Normal);Case(GetInt(Result)==11&&Capture.Calls==Before,TEXT("empty FXId rejected even if map contains it"));
    Instigator->DebugSkinData=nullptr;Invoke(TEXT("Hit"),EKnockBackHitType::Normal);Case(GetInt(Result)==10&&Capture.Calls==Before,TEXT("missing current skin"));Instigator->DebugSkinData=Skin;
    Skin->HitFXTemplates.FindChecked(TEXT("Hit")).PerKnockBackTypeVFX.Add(EKnockBackHitType::Normal,NormalSystem);Capture.ReturnComponent=nullptr;Invoke(TEXT("Hit"),EKnockBackHitType::Normal);Case(GetInt(Result)==16&&GetBool(Resolved)&&!GetBool(Success)&&!GetBool(Busy)&&Capture.Calls==Before+1,TEXT("native empty return counted distinctly from created component"));
    FindFProperty<FBoolProperty>(Helper->GetClass(),Busy)->SetPropertyValue_InContainer(Helper,true);Before=Capture.Calls;const int32 Prior=GetInt(Result);Invoke(TEXT("Hit"),EKnockBackHitType::Normal);Case(Capture.Calls==Before&&GetInt(Result)==Prior&&GetBool(Busy),TEXT("reentry preserves outer receipt and emits no duplicate"));
    FindFProperty<FBoolProperty>(Helper->GetClass(),Busy)->SetPropertyValue_InContainer(Helper,false);Capture.ReturnComponent=Component;Invoke(TEXT("Hit"),EKnockBackHitType::Normal);Case(GetBool(Success)&&GetInt(Returns)==Capture.Calls&&!GetBool(Busy),TEXT("later valid hit recovers; cumulative return count exact"));
    const auto& FinalMap=Skin->HitFXTemplates.FindChecked(TEXT("Hit")).PerKnockBackTypeVFX;Case(Skin->HitFXTemplates.Num()==2&&FinalMap.Num()==1&&FinalMap.FindChecked(EKnockBackHitType::Normal).Get()==NormalSystem,TEXT("native skin owning maps unchanged"));
    World->DestroyActor(Helper);World->DestroyActor(Target);World->DestroyActor(Instigator);World->DestroyActor(PS);Package->SetDirtyFlag(false);Capture=FOSPlusCharacterHitCapture();
    Detail=Passed?FString::Printf(TEXT("%d controls: native lookup and fallback, map ownership, exact nonplanar transform and capsule scale, flags, null renderer, reentry and rejection; synthetic renderer boundary only"),Cases):Failures;return Passed;
}
}
FString UOSPlusCharacterHitAuthoringLibrary::UpgradeCharacterHit()
{
    using namespace PracticeCharacterHit;using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);if(!Source||!Party)return TEXT("FAIL: effects assets missing");
    if(Source->GeneratedClass->FindFunctionByName(FunctionName)&&Party->GeneratedClass->FindFunctionByName(FunctionName))return TestCharacterHit();
    if(Source->GetOutermost()->IsDirty()||Party->GetOutermost()->IsDirty())return TEXT("FAIL: expected clean effects assets");
    TSet<const UEdGraphPin*> Allowed;const auto BeforeS=Snapshot(Source,Allowed),BeforeP=Snapshot(Party,Allowed);
    for(auto* BP:{Source,Party}){if(BP->GeneratedClass->FindFunctionByName(FunctionName))return TEXT("FAIL: partial character hit upgrade");FString Error;if(!Build(BP,Error))return TEXT("FAIL: build ")+Error;FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);if(BP->Status==BS_Error)return TEXT("FAIL: character hit graph compile");FString Detail;if(!Controls(BP,Detail))return TEXT("FAIL: ")+Detail;}
    const auto AfterS=Snapshot(Source,Allowed),AfterP=Snapshot(Party,Allowed);
    for(const auto& Item:BeforeS)if(AfterS.FindRef(Item.Key)!=Item.Value)return TEXT("FAIL: original source graph changed");for(const auto& Item:BeforeP)if(AfterP.FindRef(Item.Key)!=Item.Value)return TEXT("FAIL: original party graph changed");
    Source->MarkPackageDirty();if(!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true))return TEXT("FAIL: save source");Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects")));Party->MarkPackageDirty();if(!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true))return TEXT("FAIL: save party");return TestCharacterHit();
}
FString UOSPlusCharacterHitAuthoringLibrary::TestCharacterHit()
{
    FString Report;for(const TCHAR* Path:{PracticeEffects::ObjectPath,PracticeEffectsDubu::PartyPath}){auto* BP=LoadObject<UBlueprint>(nullptr,Path);FString Detail;if(!PracticeCharacterHit::Controls(BP,Detail))return FString(TEXT("FAIL: "))+Path+TEXT(" ")+Detail;Report+=Detail+TEXT("; ");}return TEXT("PASS: ")+Report;
}
