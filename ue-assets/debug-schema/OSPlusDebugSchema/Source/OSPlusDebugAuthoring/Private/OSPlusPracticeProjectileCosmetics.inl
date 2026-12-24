#include "K2Node_OSPlusHaloDestroyedDelegate.h"
#include "K2Node_AddDelegate.h"

namespace PracticeProjectileCosmetics
{
using PracticeEffects::Builder;
constexpr const TCHAR* LunaPath=TEXT("/Game/Prometheus/Characters/ChaoticRocketeer/Abilities/BigRocket/Proj_BigRocket.Proj_BigRocket_C");
constexpr const TCHAR* HaloPath=TEXT("/Game/Prometheus/Characters/AngelicSupport/Abilities/Halo/HV_Halo.HV_Halo_C");
constexpr const TCHAR* BindName=TEXT("OSPlus_BindAtlasHaloDestroyed");
constexpr const TCHAR* Bound=TEXT("AtlasAudioBound");
constexpr const TCHAR* Returns=TEXT("AtlasAudioBindReturns");
constexpr const TCHAR* Result=TEXT("AtlasAudioBindResult");

bool ExtendTargeting(UBlueprint* BP,FString& Error)
{
    UEdGraph* Graph=nullptr;
    for (const auto& G:BP->FunctionGraphs) if (G->GetFName()==PracticeVyceTargeting::Name) Graph=G.Get();
    if (!Graph) {Error=TEXT("targeting graph missing");return false;}
    UK2Node_CallFunction* Existing=nullptr;int32 LunaChecks=0;
    for (const auto& N:Graph->Nodes)
    {
        auto* C=Cast<UK2Node_CallFunction>(N.Get());auto* B=C?C->FindPin(TEXT("B")):nullptr;
        if (!C || C->FunctionReference.GetMemberName()!=TEXT("EqualEqual_StrStr") || !B) continue;
        if (B->DefaultValue==LunaPath) ++LunaChecks;
        if (B->DefaultValue==PracticeVyceTargeting::ActorPath) Existing=C;
    }
    if (LunaChecks==1) return true;
    if (LunaChecks || !Existing || Existing->FindPin(TEXT("A"))->LinkedTo.Num()!=1
        || Existing->GetReturnValuePin()->LinkedTo.Num()!=1) {Error=TEXT("unexpected targeting class gate");return false;}
    Builder G{BP,Graph};auto* Out=Existing->GetReturnValuePin();auto* Consumer=Out->LinkedTo[0];
    Out->BreakAllPinLinks();
    auto* Other=G.EqualString(Existing->FindPin(TEXT("A"))->LinkedTo[0],LunaPath);
    auto* Either=G.Call(UKismetMathLibrary::StaticClass(),TEXT("BooleanOR"));
    G.Link(Out,G.Pin(Either,TEXT("A")));G.Link(Other,G.Pin(Either,TEXT("B")));G.Link(Either->GetReturnValuePin(),Consumer);
    Error=G.Errors;return G.OK;
}

UEdGraphPin* Guard(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Condition,int32 Code)
{
    auto* B=G.Node<UK2Node_IfThenElse>();G.Link(Exec,B->GetExecPin());G.Link(Condition,B->GetConditionPin());
    G.Return(G.Set(B->GetElsePin(),Result,nullptr,*FString::FromInt(Code)));return B->GetThenPin();
}
UEdGraphPin* Valid(Builder& G,UEdGraphPin* Exec,UEdGraphPin* Object,int32 Code)
{
    auto* C=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));G.Link(Object,G.Pin(C,TEXT("Object")));
    return Guard(G,Exec,C->GetReturnValuePin(),Code);
}
bool BuildHalo(UBlueprint* BP,FString& Error)
{
    if (BP->GeneratedClass->FindFunctionByName(BindName)) return true;
    FEdGraphPinType Bool;Bool.PinCategory=UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType Int;Int.PinCategory=UEdGraphSchema_K2::PC_Int;
    if (!PracticeEffects::AddVariable(BP,Bound,Bool,TEXT("false"))
        || !PracticeEffects::AddVariable(BP,Returns,Int,TEXT("0")) || !PracticeEffects::AddVariable(BP,Result,Int,TEXT("0"))) return false;
    UEdGraph* Graph=nullptr;auto* Entry=PracticeEffects::Function(BP,BindName,Graph);if (!Entry) return false;
    auto* Actor=Entry->CreateUserDefinedPin(TEXT("Actor"),PracticeEffects::ObjectType(APMPredictedActor::StaticClass()),EGPD_Output);
    auto* PS=Entry->CreateUserDefinedPin(TEXT("PlayerState"),PracticeEffects::ObjectType(APMPlayerState::StaticClass()),EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP,Graph};G.Self=G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec=G.Set(Entry->GetThenPin(),Bound,nullptr,TEXT("false"));Exec=G.Set(Exec,Result,nullptr,TEXT("0"));
    Exec=Guard(G,Exec,G.Get(TEXT("EffectsActive")),10);
    auto* PC=G.Get(TEXT("ConfiguredController"));Exec=Valid(G,Exec,PC,11);
    auto* Current=G.Call(UGameplayStatics::StaticClass(),TEXT("GetPlayerController"));G.Default(Current,TEXT("PlayerIndex"),TEXT("0"));
    Exec=Guard(G,Exec,G.EqualObject(PC,Current->GetReturnValuePin()),12);
    Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),PC)->GetReturnValuePin(),13);
    Exec=Guard(G,Exec,G.Call(AController::StaticClass(),TEXT("IsLocalController"),PC)->GetReturnValuePin(),14);
    Exec=Guard(G,Exec,G.Call(APMPlayerControllerGame::StaticClass(),TEXT("IsInPracticeGameMode"),PC)->GetReturnValuePin(),15);
    Exec=Valid(G,Exec,Actor,20);Exec=Valid(G,Exec,PS,21);
    auto* Cls=G.Call(UGameplayStatics::StaticClass(),TEXT("GetObjectClass"));G.Link(Actor,G.Pin(Cls,TEXT("Object")));
    auto* Soft=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetSoftClassPath"));G.Link(Cls->GetReturnValuePin(),G.Pin(Soft,TEXT("Class")));
    auto* Path=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("BreakSoftClassPath"));G.Link(Soft->GetReturnValuePin(),G.Pin(Path,TEXT("InSoftClassPath")));
    Exec=Guard(G,Exec,G.EqualString(G.Pin(Path,TEXT("PathString")),HaloPath),22);
    for (auto* A:{Actor,PS}) Exec=Guard(G,Exec,G.Call(AActor::StaticClass(),TEXT("HasAuthority"),A)->GetReturnValuePin(),23);
    Exec=Guard(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Actor)->GetReturnValuePin()),24);
    Exec=Guard(G,Exec,G.Not(G.Call(APlayerState::StaticClass(),TEXT("IsABot"),PS)->GetReturnValuePin()),25);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Call(APMPredictedActor::StaticClass(),TEXT("GetOwnerPlayerState"),Actor)->GetReturnValuePin()),26);
    auto* Pawn=G.Call(APMPredictedActor::StaticClass(),TEXT("GetInstigatorCharacter"),Actor)->GetReturnValuePin();Exec=Valid(G,Exec,Pawn,27);
    Exec=Guard(G,Exec,G.Call(APMCharacter::StaticClass(),TEXT("IsFullyInitialized"),Pawn)->GetReturnValuePin(),28);
    Exec=Guard(G,Exec,G.Not(G.Call(APMCharacter::StaticClass(),TEXT("IsDead"),Pawn)->GetReturnValuePin()),29);
    Exec=Guard(G,Exec,G.Not(G.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Pawn)->GetReturnValuePin()),30);
    Exec=Guard(G,Exec,G.EqualObject(PS,G.Get(TEXT("PlayerState"),APawn::StaticClass(),Pawn)),31);
    auto* PSPawn=G.Call(APlayerState::StaticClass(),TEXT("GetPawn"),PS);if (PSPawn->GetExecPin()) Exec=G.Chain(Exec,PSPawn);
    Exec=Guard(G,Exec,G.EqualObject(Pawn,PSPawn->GetReturnValuePin()),32);
    auto* TargetPC=G.Call(AActor::StaticClass(),TEXT("GetOwner"),PS)->GetReturnValuePin();Exec=Valid(G,Exec,TargetPC,33);
    Exec=Guard(G,Exec,G.EqualObject(TargetPC,G.Call(APawn::StaticClass(),TEXT("GetController"),Pawn)->GetReturnValuePin()),34);
    auto* Outer=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(G.Self,G.Pin(Outer,TEXT("Object")));
    for (auto* A:{Actor,PS,Pawn,PC})
    {
        auto* TheirOuter=G.Call(UKismetSystemLibrary::StaticClass(),TEXT("GetOuterObject"));G.Link(A,G.Pin(TheirOuter,TEXT("Object")));
        Exec=Guard(G,Exec,G.EqualObject(Outer->GetReturnValuePin(),TheirOuter->GetReturnValuePin()),35);
    }
    // Final object guard also anchors the isolated native-delegate controls.
    Exec=Valid(G,Exec,Actor,40);
    auto* Delegate=G.Node<UK2Node_OSPlusHaloDestroyedDelegate>();G.Link(Actor,G.Pin(Delegate,TEXT("Actor")));
    FGraphNodeCreator<UK2Node_AddDelegate> Creator(*Graph);auto* Add=Creator.CreateNode();
    Add->SetFromProperty(FindFProperty<FMulticastDelegateProperty>(AActor::StaticClass(),TEXT("OnDestroyed")),false,AActor::StaticClass());Creator.Finalize();
    G.Link(Actor,G.Pin(Add,UEdGraphSchema_K2::PN_Self));G.Link(G.Pin(Delegate,TEXT("Delegate")),G.Pin(Add,TEXT("Delegate")));
    G.Link(Exec,G.Pin(Add,UEdGraphSchema_K2::PN_Execute));Exec=G.Pin(Add,UEdGraphSchema_K2::PN_Then);
    Exec=G.Increment(Exec,Returns);Exec=G.Set(Exec,Bound,nullptr,TEXT("true"));Exec=G.Set(Exec,Result,nullptr,TEXT("1"));G.Return(Exec);
    Error=G.Errors;return G.OK;
}

bool HaloControls(UBlueprint* BP,FString& Detail)
{
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    auto* Function=BP&&BP->GeneratedClass?BP->GeneratedClass->FindFunctionByName(BindName):nullptr;
    if (!World || !Function) {Detail=TEXT("Halo bind graph missing");return false;}
    TGuardValue<bool> Script(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);FStructOnScope Empty(Function);
    Helper->ProcessEvent(Function,Empty.GetStructMemory());
    bool Passed=!FindFProperty<FBoolProperty>(BP->GeneratedClass,Bound)->GetPropertyValue_InContainer(Helper);
    World->DestroyActor(Helper);
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/HaloBinding_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));Package->SetFlags(RF_Transient);
    auto* Copy=DuplicateObject<UBlueprint>(BP,Package,TEXT("Fixture"));UEdGraph* Graph=nullptr;
    for (const auto& G:Copy->FunctionGraphs) if (G->GetFName()==BindName) Graph=G.Get();
    UK2Node_FunctionEntry* Entry=nullptr;UK2Node_IfThenElse* Last=nullptr;
    for (const auto& N:Graph->Nodes)
    {
        if (auto* E=Cast<UK2Node_FunctionEntry>(N.Get())) Entry=E;
        auto* Set=Cast<UK2Node_VariableSet>(N.Get());auto* Pin=Set?Set->FindPin(Result):nullptr;
        if (Pin && Pin->DefaultValue==TEXT("40")) Last=Cast<UK2Node_IfThenElse>(Set->GetExecPin()->LinkedTo[0]->GetOwningNode());
    }
    if (!Entry || !Last) {Detail=TEXT("Halo bind control boundary missing");return false;}
    Last->GetExecPin()->BreakAllPinLinks();Entry->GetThenPin()->BreakAllPinLinks();GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Entry->GetThenPin(),Last->GetExecPin());
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copy);FKismetEditorUtilities::CompileBlueprint(Copy);
    if (Copy->Status==BS_Error) {Detail=TEXT("Halo bind fixture compile");return false;}
    auto* TargetBP=FKismetEditorUtilities::CreateBlueprint(APMPredictedActor::StaticClass(),Package,TEXT("Target"),BPTYPE_Normal,UBlueprint::StaticClass(),UBlueprintGeneratedClass::StaticClass());
    FEdGraphPinType Int;Int.PinCategory=UEdGraphSchema_K2::PC_Int;PracticeEffects::AddVariable(TargetBP,TEXT("ObservedDestruction"),Int,TEXT("0"));
    UEdGraph* TargetGraph=nullptr;auto* TargetEntry=PracticeEffects::Function(TargetBP,TEXT("Destroyed"),TargetGraph);
    TargetEntry->CreateUserDefinedPin(TEXT("DestroyedActor"),PracticeEffects::ObjectType(AActor::StaticClass()),EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(TargetBP);Builder T{TargetBP,TargetGraph};T.Self=T.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    T.Return(T.Increment(TargetEntry->GetThenPin(),TEXT("ObservedDestruction")));FKismetEditorUtilities::CompileBlueprint(TargetBP);
    if (!T.OK || TargetBP->Status==BS_Error) {Detail=TEXT("Halo target fixture compile");return false;}
    Helper=World->SpawnActor<AActor>(Copy->GeneratedClass,Spawn);auto* Target=World->SpawnActor<APMPredictedActor>(TargetBP->GeneratedClass,Spawn);
    auto* Bind=Helper->FindFunction(BindName);FStructOnScope Params(Bind);
    FindFProperty<FObjectPropertyBase>(Bind,TEXT("Actor"))->SetObjectPropertyValue_InContainer(Params.GetStructMemory(),Target);
    Helper->ProcessEvent(Bind,Params.GetStructMemory());Helper->ProcessEvent(Bind,Params.GetStructMemory());
    Target->OnDestroyed.Broadcast(Target);
    Passed&=FindFProperty<FIntProperty>(TargetBP->GeneratedClass,TEXT("ObservedDestruction"))->GetPropertyValue_InContainer(Target)==1;
    Passed&=FindFProperty<FBoolProperty>(Copy->GeneratedClass,Bound)->GetPropertyValue_InContainer(Helper);
    Target->OnDestroyed.Clear();World->DestroyActor(Target);World->DestroyActor(Helper);Package->SetDirtyFlag(false);
    Detail=Passed?TEXT("Halo inactive guard; exact saved stock BindDelegate/AddUnique tail fires existing callback once after duplicate binding"):TEXT("Halo native delegate controls failed");return Passed;
}
}

FString UOSPlusPracticeTargetingAuthoringLibrary::UpgradePracticeProjectileCosmetics()
{
    using namespace PracticeProjectileCosmetics;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);auto* Party=LoadObject<UBlueprint>(nullptr,PracticeEffectsDubu::PartyPath);
    if (!Source || !Party) return TEXT("FAIL: effects assets missing");
    if (Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty()) return TEXT("FAIL: expected clean effects assets");
    for (auto* BP:{Source,Party})
    {
        FString Error;if (!ExtendTargeting(BP,Error) || !BuildHalo(BP,Error)) return TEXT("FAIL: projectile cosmetics graph ")+Error;
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error) return TEXT("FAIL: projectile cosmetics compile; unsaved");
        FString Detail;if (!PracticeVyceTargeting::Controls(BP,Detail) || !HaloControls(BP,Detail)) return TEXT("FAIL: ")+Detail;
    }
    Source->MarkPackageDirty();if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true)) return TEXT("FAIL: source save");
    const auto Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);Party->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true)) return TEXT("FAIL: party save");
    return TEXT("PASS: Luna exact marker admission plus Atlas native destruction binding; saved both helpers; editor controls only");
}
