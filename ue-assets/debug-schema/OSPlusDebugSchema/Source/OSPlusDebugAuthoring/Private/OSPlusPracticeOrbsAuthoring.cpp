#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "K2Node_CallFunction.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetStringLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "LocalPracticeSchema.h"
#include "PracticeEffectsSchema.h"
#include "PracticeOrbSchema.h"
#include "UObject/StructOnScope.h"
#include "UObject/StrongObjectPtr.h"
#include "UObject/UnrealType.h"

namespace PracticeOrbs
{
constexpr const TCHAR* AssetPath = TEXT("/Game/Mods/OSPlusDebugPracticePresentation/ModActor.ModActor");
constexpr const TCHAR* ResolveName = TEXT("ResolveOrbClass");

FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType T; T.PinCategory = UEdGraphSchema_K2::PC_Object; T.PinSubCategoryObject = Class; return T;
}
FEdGraphPinType ClassType()
{
    FEdGraphPinType T; T.PinCategory = UEdGraphSchema_K2::PC_Class; T.PinSubCategoryObject = UObject::StaticClass(); return T;
}

// Every saved node is stock Engine or a read of a real Prometheus field.
// The native FSoftClassProperty stays entirely in Blueprint/Unreal; Lua receives
// only the loaded UClass. No orb spawning, timer, mutation or gameplay replay.
struct Builder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    UEdGraphPin* Self = nullptr;
    bool OK = true;
    FString Errors;
    int32 X = 240;

    UEdGraphPin* Pin(UEdGraphNode* N, FName Name)
    {
        auto* P = N ? N->FindPin(Name) : nullptr;
        if (!P) { OK = false; Errors += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(N), *Name.ToString()); }
        return P;
    }
    FString Describe(UEdGraphPin* P)
    {
        if (!P) return TEXT("null");
        auto* N = P->GetOwningNode(); auto* C = Cast<UK2Node_CallFunction>(N);
        return FString::Printf(TEXT("%s{%s}.%s:%s/%s"), *N->GetName(),
            C ? *C->FunctionReference.GetMemberName().ToString() : TEXT(""), *P->PinName.ToString(),
            *P->PinType.PinCategory.ToString(), *GetPathNameSafe(P->PinType.PinSubCategoryObject.Get()));
    }
    void Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        if (!A || !B || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A, B))
        { OK = false; Errors += FString::Printf(TEXT("%s -> %s; "), *Describe(A), *Describe(B)); }
    }
    void Default(UEdGraphNode* N, const TCHAR* Name, const TCHAR* Value)
    {
        if (auto* P = Pin(N, Name))
        {
            const auto* S = GetDefault<UEdGraphSchema_K2>();
            const FString Error = S->IsPinDefaultValid(P, Value, nullptr, FText::GetEmpty());
            if (!Error.IsEmpty()) { OK = false; Errors += Error; }
            else S->TrySetDefaultValue(*P, Value);
        }
    }
    UK2Node_CallFunction* Call(UClass* Class, const TCHAR* Name, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> C(*Graph); auto* N = C.CreateNode();
        auto* F = Class->FindFunctionByName(Name);
        if (F) N->SetFromFunction(F); else { OK = false; Errors += FString::Printf(TEXT("Missing %s.%s; "), *Class->GetName(), Name); }
        N->NodePosX = X; X += 240; C.Finalize();
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self));
        if (auto* Context = N->FindPin(TEXT("WorldContextObject"))) Link(Self, Context);
        return N;
    }
    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* N)
    {
        if (!N->GetExecPin()) return Exec;
        Link(Exec, N->GetExecPin()); return N->GetThenPin();
    }
    UEdGraphPin* Get(UClass* Owner, const TCHAR* Name, UEdGraphPin* Target)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, 200), Graph, Name, Owner);
        X += 240; Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self)); return N->GetValuePin();
    }
    UEdGraphPin* CastObject(UEdGraphPin* Object, UClass* Class)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> C(*Graph); auto* N = C.CreateNode(); N->TargetType = Class;
        N->NodePosX = X; X += 240; C.Finalize();
        // Finalize applies the editor cast preference; set purity afterward.
        N->SetPurity(true); Link(Object, N->GetCastSourcePin()); return N->GetCastResultPin();
    }
    UK2Node_FunctionResult* Result()
    {
        FGraphNodeCreator<UK2Node_FunctionResult> C(*Graph); auto* N = C.CreateNode();
        N->FunctionReference.SetSelfMember(ResolveName); N->NodePosX = X; X += 240; C.Finalize();
        if (!N->FindPin(UEdGraphSchema_K2::PN_ReturnValue))
            N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, ClassType(), EGPD_Input);
        return N;
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition)
    {
        FGraphNodeCreator<UK2Node_IfThenElse> C(*Graph); auto* N = C.CreateNode(); N->NodePosX = X; X += 240; C.Finalize();
        Link(Exec, N->GetExecPin()); Link(Condition, N->GetConditionPin());
        Link(N->GetElsePin(), Pin(Result(), UEdGraphSchema_K2::PN_Execute)); return N->GetThenPin();
    }
    UEdGraphPin* Valid(UEdGraphPin* Exec, UEdGraphPin* Object)
    {
        auto* N = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(Object, Pin(N, TEXT("Object")));
        return Guard(Exec, N->GetReturnValuePin());
    }
    UEdGraphPin* Same(UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
        Link(A, Pin(N, TEXT("A"))); Link(B, Pin(N, TEXT("B"))); return N->GetReturnValuePin();
    }
};

bool Build(UBlueprint* BP, bool ControlOnly, FString& Errors)
{
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, ResolveName, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
    UK2Node_FunctionEntry* Entry = nullptr;
    for (const auto& Node : Graph->Nodes) if (auto* E = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = E;
    if (!Entry) { Errors = TEXT("Missing orb resolver entry"); return false; }
    Entry->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
    Entry->CreateUserDefinedPin(TEXT("PowerUpData"), ObjectType(UPMPowerUpData::StaticClass()), EGPD_Output);
    Builder G{BP, Graph}; auto* Result = G.Result();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FGraphNodeCreator<UK2Node_Self> SC(*Graph); auto* Self = SC.CreateNode(); SC.Finalize(); G.Self = G.Pin(Self, UEdGraphSchema_K2::PN_Self);
    auto* Data = G.Pin(Entry, TEXT("PowerUpData"));
    auto* Exec = G.Valid(G.Pin(Entry, UEdGraphSchema_K2::PN_Then), Data);
    if (!ControlOnly)
    {
        Exec = G.Guard(Exec, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin());
        auto* Level = G.Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
        G.Default(Level, TEXT("bRemovePrefixString"), TEXT("true")); Exec = G.Chain(Exec, Level);
        auto* CorrectMap = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        G.Link(Level->GetReturnValuePin(), G.Pin(CorrectMap, TEXT("A"))); G.Default(CorrectMap, TEXT("B"), TEXT("GameMapPractice"));
        Exec = G.Guard(Exec, CorrectMap->GetReturnValuePin());
        auto* GetPC = G.Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController")); G.Default(GetPC, TEXT("PlayerIndex"), TEXT("0"));
        auto* PC = G.CastObject(GetPC->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
        Exec = G.Valid(Exec, PC);
        Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin());
        Exec = G.Guard(Exec, G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin());
        auto* PS = G.CastObject(G.Get(AController::StaticClass(), TEXT("PlayerState"), PC), APMPlayerState::StaticClass());
        Exec = G.Valid(Exec, PS);
        Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
        Exec = G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin());
        Exec = G.Guard(Exec, G.Same(PC, G.Call(AActor::StaticClass(), TEXT("GetOwner"), PS)->GetReturnValuePin()));
        auto* GS = G.CastObject(G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"))->GetReturnValuePin(), APMGameState::StaticClass());
        Exec = G.Valid(Exec, GS);
        Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), GS)->GetReturnValuePin());
        Exec = G.Guard(Exec, G.Same(Data, G.Get(APMGameState::StaticClass(), TEXT("CurrentPowerUpData"), GS)));
    }
    // The same typed path is exercised by the unsaved synthetic control.
    auto* SoftClass = G.Get(UPMPowerUpData::StaticClass(), TEXT("PowerUpClass"), Data);
    auto* HasClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidSoftClassReference"));
    G.Link(SoftClass, G.Pin(HasClass, TEXT("SoftClassReference"))); Exec = G.Guard(Exec, HasClass->GetReturnValuePin());
    auto* Load = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("LoadClassAsset_Blocking"));
    G.Link(SoftClass, G.Pin(Load, TEXT("AssetClass"))); Exec = G.Chain(Exec, Load);
    auto* ValidClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidClass"));
    G.Link(Load->GetReturnValuePin(), G.Pin(ValidClass, TEXT("Class"))); Exec = G.Guard(Exec, ValidClass->GetReturnValuePin());
    auto* IsOrb = G.Call(UKismetMathLibrary::StaticClass(), TEXT("ClassIsChildOf"));
    G.Link(Load->GetReturnValuePin(), G.Pin(IsOrb, TEXT("TestClass")));
    if (auto* Parent = G.Pin(IsOrb, TEXT("ParentClass"))) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultObject(*Parent, APMPowerUp::StaticClass());
    Exec = G.Guard(Exec, IsOrb->GetReturnValuePin());
    G.Link(Exec, G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    G.Link(Load->GetReturnValuePin(), G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    if (!G.OK) { Errors = G.Errors; return false; }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    return BP->Status != BS_Error && BP->GeneratedClass;
}

struct Resolver
{
    UFunction* Function = nullptr;
    FObjectPropertyBase* Input = nullptr;
    FClassProperty* Output = nullptr;
    bool DispatchValid = true;
    bool Init(UClass* Class)
    {
        Function = Class->FindFunctionByName(ResolveName);
        Input = Function ? FindFProperty<FObjectPropertyBase>(Function, TEXT("PowerUpData")) : nullptr;
        Output = Function ? FindFProperty<FClassProperty>(Function, UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
        return Input && Input->PropertyClass == UPMPowerUpData::StaticClass() && Output;
    }
    UObject* Run(AActor* Actor, UPMPowerUpData* Data)
    {
        // The fixture is strongly held by the caller. These native checks
        // report an unexpected lifetime/signature failure without treating it
        // as an expected null result. They do not replace GC ownership.
        if (!IsValid(Actor) || Actor->IsActorBeingDestroyed() || !IsValid(Function)
            || !Input || !Output || (Data && !IsValid(Data)))
        { DispatchValid = false; return nullptr; }
        FStructOnScope Params(Function);
        Input->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Data);
        Actor->ProcessEvent(Function, Params.GetStructMemory());
        return Output->GetObjectPropertyValue_InContainer(Params.GetStructMemory());
    }
};
}

FString UOSPlusPracticePresentationAuthoringLibrary::AddPracticeOrbClassResolver()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeOrbs::AssetPath);
    if (!BP || !BP->GeneratedClass) return TEXT("ERROR: existing presentation asset missing");
    for (const TCHAR* Name : {TEXT("ResolveNameplateClass"), TEXT("ResolveBotNameplateClass"), TEXT("BeginReactions"), TEXT("AppendReaction"), TEXT("CommitReactions"), TEXT("AbortReactions")})
        if (!BP->GeneratedClass->FindFunctionByName(Name)) return FString::Printf(TEXT("ERROR: existing presentation API missing %s"), Name);
    if (BP->GeneratedClass->FindFunctionByName(PracticeOrbs::ResolveName))
        return TEXT("ERROR: orb resolver already exists; inspect rather than overwrite");
    for (const auto& Graph : BP->FunctionGraphs) if (Graph && Graph->GetName() == PracticeOrbs::ResolveName)
        return TEXT("ERROR: partial orb resolver exists; inspect unsaved asset");
    FString Errors;
    if (!PracticeOrbs::Build(BP, false, Errors)) return TEXT("ERROR: orb resolver wiring/compile: ") + Errors;
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    if (!CDO || CDO->PrimaryActorTick.bCanEverTick || CDO->GetIsReplicated())
        return TEXT("ERROR: existing presentation actor unexpectedly active/replicated");
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: saving orb resolver failed");
    return TEXT("OK: added ResolveOrbClass(PowerUpData); admitted current native data -> typed soft-class validation/load -> PMPowerUp ancestry; no spawn/timer/gameplay action, existing presentation/reaction API preserved; runtime untested");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeOrbClassResolver()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeOrbs::AssetPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    PracticeOrbs::Resolver Saved;
    auto* Soft = FindFProperty<FSoftClassProperty>(UPMPowerUpData::StaticClass(), TEXT("PowerUpClass"));
    auto* Current = FindFProperty<FObjectPropertyBase>(APMGameState::StaticClass(), TEXT("CurrentPowerUpData"));
    if (!BP || !BP->GeneratedClass || !World || !Saved.Init(BP->GeneratedClass)
        || !Soft || Soft->MetaClass != APMPowerUp::StaticClass() || !Current || Current->PropertyClass != UPMPowerUpData::StaticClass())
        return TEXT("ERROR: saved orb resolver or native typed schema missing");
    if (UPMPowerUpData::StaticClass()->HasAnyClassFlags(CLASS_Abstract))
        return TEXT("ERROR: concrete synthetic orb data class unavailable");
    // CompileBlueprint below performs garbage collection by default. A raw
    // transient pointer is not a GC reference; retain the fixture through the
    // entire control with FGCObject-backed TStrongObjectPtr.
    TStrongObjectPtr<UPMPowerUpData> Fixture(NewObject<UPMPowerUpData>(GetTransientPackage(), NAME_None, RF_Transient));
    if (!IsValid(Fixture.Get())) return TEXT("ERROR: synthetic orb fixture unavailable");
    Fixture->PowerUpClass = APMPowerUp::StaticClass();
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) return TEXT("ERROR: transient saved resolver actor missing");
    TGuardValue<bool> Allow(GAllowActorScriptExecutionInEditor, true);
    const bool Inactive = !Actor->PrimaryActorTick.bCanEverTick && !Actor->IsActorTickEnabled() && !Actor->GetIsReplicated();
    const bool SavedRejected = Saved.Run(Actor, nullptr) == nullptr && Saved.Run(Actor, nullptr) == nullptr && Saved.Run(Actor, Fixture.Get()) == nullptr;
    World->DestroyActor(Actor);
    auto* ControlBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(),
        MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("PracticeOrbClassControl")),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    FString Errors;
    if (!ControlBP || !PracticeOrbs::Build(ControlBP, true, Errors)) return TEXT("ERROR: transient orb graph: ") + Errors;
    ControlBP->SetFlags(RF_Transient);
    PracticeOrbs::Resolver Control;
    if (!Control.Init(ControlBP->GeneratedClass)) return TEXT("ERROR: transient orb resolver API mismatch");
    auto* ControlActor = World->SpawnActor<AActor>(ControlBP->GeneratedClass, Spawn);
    if (!ControlActor) return TEXT("ERROR: transient orb control actor missing");
    const bool FixtureSurvivedCompile = IsValid(Fixture.Get());
    if (!FixtureSurvivedCompile)
    { World->DestroyActor(ControlActor); return TEXT("ERROR: strongly held orb fixture invalid after compile"); }
    const bool NativeClass = Control.Run(ControlActor, Fixture.Get()) == APMPowerUp::StaticClass();
    const bool Repeat = Control.Run(ControlActor, Fixture.Get()) == APMPowerUp::StaticClass();
    const bool NullData = Control.Run(ControlActor, nullptr) == nullptr;
    if (!IsValid(Fixture.Get()))
    { World->DestroyActor(ControlActor); return TEXT("ERROR: orb fixture invalid before empty-reference control"); }
    Fixture->PowerUpClass.Reset();
    const bool Empty = Control.Run(ControlActor, Fixture.Get()) == nullptr;
    // Deliberately mismatched reference uses the real soft-property type. The
    // stock loader may load this class, but the saved ancestry guard rejects it.
    if (!IsValid(Fixture.Get()))
    { World->DestroyActor(ControlActor); return TEXT("ERROR: orb fixture invalid before ancestry control"); }
    Fixture->PowerUpClass = AActor::StaticClass();
    const bool WrongClass = Control.Run(ControlActor, Fixture.Get()) == nullptr;
    World->DestroyActor(ControlActor);
    const bool Nameplates = TestLocalPracticePresentation().StartsWith(TEXT("PASS:"))
        && TestPracticeBotNameplateResolver().StartsWith(TEXT("PASS:"));
    const bool Reactions = TestPracticeReactions().StartsWith(TEXT("PASS:"));
    const bool DispatchesValid = Saved.DispatchValid && Control.DispatchValid;
    const bool Passed = Inactive && SavedRejected && FixtureSurvivedCompile && DispatchesValid
        && NativeClass && Repeat && NullData && Empty && WrongClass && Nameplates && Reactions;
    return FString::Printf(TEXT("%s: orb resolver inactive=%d saved_admission_rejected=%d fixture_survived_compile=%d native_dispatch_valid=%d typed_native_class=%d repeated_resolve=%d null_data=%d empty_soft_class=%d wrong_class_rejected=%d existing_nameplates=%d existing_reactions=%d; synthetic compiled controls only; actual game class resolution/spawn still requires runtime acceptance"),
        Passed ? TEXT("PASS") : TEXT("FAIL"), Inactive, SavedRejected, FixtureSurvivedCompile, DispatchesValid, NativeClass, Repeat, NullData, Empty, WrongClass, Nameplates, Reactions);
}
