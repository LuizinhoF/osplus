#include "OSPlusDebugAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/ActorComponent.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "K2Node_CallFunction.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_Event.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_Message.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetStringLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "LocalPracticeSchema.h"
#include "Misc/PackageName.h"
#include "TimerManager.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

namespace PracticeBridge
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugPracticeBridge/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugPracticeBridge/ModActor.ModActor");
constexpr const TCHAR* ConfigureName = TEXT("OSPlusDebug_Configure");
constexpr const TCHAR* StopName = TEXT("OSPlusDebug_Stop");
constexpr const TCHAR* UIName = TEXT("OSPlusDebug_UpdateAbilityUI");
constexpr const TCHAR* PrepareName = TEXT("OSPlusDebug_PrepareMovement");

FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Object;
    Type.PinSubCategoryObject = Class;
    return Type;
}

// All nodes authored here are stock engine nodes or references into the real
// game's Prometheus package. This library is never referenced by the graph.
struct GraphBuilder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    bool OK = true;
    int32 NextX = 0;
    int32 Y = 0;
    UEdGraphPin* Self = nullptr;

    bool Link(UEdGraphPin* Out, UEdGraphPin* In)
    {
        const bool Linked = Out && In && GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Out, In);
        OK &= Linked;
        return Linked;
    }

    template<class T> T* NewNode()
    {
        FGraphNodeCreator<T> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        Node->NodePosX = NextX;
        Node->NodePosY = Y;
        NextX += 260;
        Creator.Finalize();
        return Node;
    }

    UK2Node_CallFunction* Call(UClass* Owner, const TCHAR* Name, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        Node->SetFromFunction(Owner->FindFunctionByName(Name));
        Node->NodePosX = NextX;
        Node->NodePosY = Y;
        NextX += 260;
        Creator.Finalize();
        if (Target) Link(Target, Node->FindPin(UEdGraphSchema_K2::PN_Self));
        if (auto* WorldPin = Node->FindPin(TEXT("WorldContextObject"))) Link(Self, WorldPin);
        return Node;
    }

    UK2Node_CallFunction* SelfCall(const TCHAR* Name)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        Node->FunctionReference.SetSelfMember(Name);
        Node->NodePosX = NextX;
        Node->NodePosY = Y;
        NextX += 260;
        Creator.Finalize();
        return Node;
    }

    UEdGraphPin* Get(const TCHAR* Name, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* Node = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(
            FVector2D(NextX, Y+150), Graph, Name, Owner ? Owner : BP->SkeletonGeneratedClass);
        NextX += 260;
        if (Target) Link(Target, Node->FindPin(UEdGraphSchema_K2::PN_Self));
        return Node->GetValuePin();
    }

    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr, const TCHAR* Default = nullptr)
    {
        auto* Node = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(
            FVector2D(NextX, Y), Graph, Name, BP->SkeletonGeneratedClass);
        NextX += 260;
        Link(Exec, Node->GetExecPin());
        if (Value) Link(Value, Node->FindPin(Name));
        if (Default) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*Node->FindPin(Name), Default);
        return Node->GetThenPin();
    }

    UEdGraphPin* CastObject(UEdGraphPin* Object, UClass* Class)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        Node->TargetType = Class;
        Node->NodePosX = NextX;
        Node->NodePosY = Y+150;
        NextX += 260;
        Creator.Finalize();
        // Finalize calls PostPlacedNewNode, which applies the editor's cast
        // purity preference. Override it afterwards, before linking any pins.
        Node->SetPurity(true);
        Link(Object, Node->GetCastSourcePin());
        return Node->GetCastResultPin();
    }

    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* CallNode)
    {
        Link(Exec, CallNode->GetExecPin());
        return CallNode->GetThenPin();
    }

    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, bool StopOnFailure = true)
    {
        auto* Branch = NewNode<UK2Node_IfThenElse>();
        Link(Exec, Branch->GetExecPin());
        Link(Condition, Branch->GetConditionPin());
        if (StopOnFailure) Chain(Branch->GetElsePin(), SelfCall(StopName));
        return Branch->GetThenPin();
    }

    UEdGraphPin* Valid(UEdGraphPin* Exec, UEdGraphPin* Object, bool StopOnFailure = true)
    {
        auto* IsValid = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
        Link(Object, IsValid->FindPin(TEXT("Object")));
        return Guard(Exec, IsValid->GetReturnValuePin(), StopOnFailure);
    }

    // Separate branches deliberately short-circuit before evaluating any
    // reflected member on a null/pending-kill target.
    UEdGraphPin* LocalContext(UEdGraphPin* Exec, UEdGraphPin* Controller)
    {
        Exec = Valid(Exec, Controller);
        auto* CurrentController = Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
        CurrentController->FindPin(TEXT("PlayerIndex"))->DefaultValue = TEXT("0");
        auto* SameController = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
        Link(Controller, SameController->FindPin(TEXT("A")));
        Link(CurrentController->GetReturnValuePin(), SameController->FindPin(TEXT("B")));
        Exec = Guard(Exec, SameController->GetReturnValuePin());
        Exec = Guard(Exec, Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin());
        auto* Level = Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
        Level->FindPin(TEXT("bRemovePrefixString"))->DefaultValue = TEXT("true");
        Exec = Chain(Exec, Level);
        auto* Equal = Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        Link(Level->GetReturnValuePin(), Equal->FindPin(TEXT("A")));
        Equal->FindPin(TEXT("B"))->DefaultValue = TEXT("GameMapPractice");
        Exec = Guard(Exec, Equal->GetReturnValuePin());
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), Controller)->GetReturnValuePin());
        return Guard(Exec, Call(AController::StaticClass(), TEXT("IsLocalController"), Controller)->GetReturnValuePin());
    }
};

UK2Node_CustomEvent* Event(UEdGraph* Graph, const TCHAR* Name, int32 Y)
{
    FGraphNodeCreator<UK2Node_CustomEvent> Creator(*Graph);
    auto* Node = Creator.CreateNode();
    Node->CustomFunctionName = Name;
    Node->NodePosY = Y;
    Creator.Finalize();
    return Node;
}

bool AddVariable(UBlueprint* BP, const TCHAR* Name, const FEdGraphPinType& Type, const FString& Default = FString())
{
    if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, Type, Default)) return false;
    BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
    return true;
}

bool TestCompiledModifierGraph(UWorld* World, APMCharacter* Character)
{
    // Execute the same member-get -> interface-message path as the real
    // movement graph. Direct native ProcessEvent alone cannot establish that
    // UK2Node_Message preserves the connected variable's reference/copyback.
    // This separate transient BP is never saved, cooked, or installed, and
    // adds no bypass event to the guarded runtime Practice bridge.
    const FName TestName = MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("OSPlusPracticeRefControl"));
    auto* TestBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(), TestName,
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebugTransientTest"));
    if (!TestBP) return false;
    TestBP->SetFlags(RF_Transient);
    TestBP->ClearFlags(RF_Standalone);
    FEdGraphPinType VectorType;
    VectorType.PinCategory = UEdGraphSchema_K2::PC_Struct;
    VectorType.PinSubCategoryObject = TBaseStructure<FVector>::Get();
    if (!AddVariable(TestBP, TEXT("TestTarget"), ObjectType(APMCharacter::StaticClass()))
        || !AddVariable(TestBP, TEXT("TestMove"), VectorType)) return false;
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(TestBP, TEXT("RefControlGraph"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(TestBP, Graph);
    auto* Run = Event(Graph, TEXT("RunRefControl"), 0);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(TestBP);
    GraphBuilder G{TestBP, Graph};
    FGraphNodeCreator<UK2Node_Message> Creator(*Graph);
    auto* Message = Creator.CreateNode();
    Message->SetFromFunction(URespondsToExternalMoveModifiers::StaticClass()->FindFunctionByName(TEXT("ApplyModifiedMove")));
    Message->NodePosX = 300;
    Creator.Finalize();
    G.Link(G.Get(TEXT("TestTarget")), Message->FindPin(UEdGraphSchema_K2::PN_Self));
    G.Link(G.Get(TEXT("TestMove")), Message->FindPin(TEXT("CurrentMove")));
    G.Chain(Run->FindPin(UEdGraphSchema_K2::PN_Then), Message);
    if (!G.OK) return false;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(TestBP);
    FKismetEditorUtilities::CompileBlueprint(TestBP);
    if (TestBP->Status == BS_Error || !TestBP->GeneratedClass) return false;
    auto* Function = TestBP->GeneratedClass->FindFunctionByName(TEXT("RunRefControl"));
    auto* TargetProperty = FindFProperty<FObjectPropertyBase>(TestBP->GeneratedClass, TEXT("TestTarget"));
    auto* MoveProperty = FindFProperty<FStructProperty>(TestBP->GeneratedClass, TEXT("TestMove"));
    if (!Function || !TargetProperty || !MoveProperty || MoveProperty->Struct != TBaseStructure<FVector>::Get()) return false;
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(TestBP->GeneratedClass, Spawn);
    if (!Actor) return false;
    auto* Move = MoveProperty->ContainerPtrToValuePtr<FVector>(Actor);
    TargetProperty->SetObjectPropertyValue_InContainer(Actor, Character);
    *Move = FVector(3.0, 4.0, 0.0);
    Actor->ProcessEvent(Function, nullptr);
    bool Passed = Move->Equals(FVector(6.0, 8.0, 0.0), 0.00001);
    // Failed interface dispatch is a no-op for this input reference. This
    // distinguishes it from an output pin whose default-clearing path differs.
    TargetProperty->SetObjectPropertyValue_InContainer(Actor, nullptr);
    *Move = FVector(3.0, 4.0, 0.0);
    Actor->ProcessEvent(Function, nullptr);
    Passed &= Move->Equals(FVector(3.0, 4.0, 0.0), 0.00001);
    World->DestroyActor(Actor);
    return Passed;
}
}

FString UOSPlusDebugAuthoringLibrary::CreateLocalPracticeBridge()
{
    using namespace PracticeBridge;
    if (FPackageName::DoesPackageExist(PracticeBridge::PackagePath) || FindObject<UObject>(nullptr, PracticeBridge::ObjectPath))
        return TEXT("ERROR: Practice bridge already exists; inspect it instead of overwriting");

    auto* Package = CreatePackage(PracticeBridge::PackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP) return TEXT("ERROR: could not create Practice bridge");
    BP->BlueprintDescription = TEXT("DEV ONLY. Explicitly configured standalone GameMapPractice adapter. Stock BP Tick forwards native move modifiers; 0.1s timer forwards existing ability UI notifications. Never auto-starts, requests matchmaking or modifies authoritative ability data.");
    FEdGraphPinType BoolType;
    BoolType.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType VectorType;
    VectorType.PinCategory = UEdGraphSchema_K2::PC_Struct;
    VectorType.PinSubCategoryObject = TBaseStructure<FVector>::Get();
    FEdGraphPinType TimerType;
    TimerType.PinCategory = UEdGraphSchema_K2::PC_Struct;
    TimerType.PinSubCategoryObject = FTimerHandle::StaticStruct();
    if (!AddVariable(BP, TEXT("ConfiguredController"), ObjectType(APMPlayerControllerGame::StaticClass()))
        || !AddVariable(BP, TEXT("BridgeActive"), BoolType, TEXT("false"))
        || !AddVariable(BP, TEXT("ModifiedMove"), VectorType)
        || !AddVariable(BP, TEXT("AbilityTimer"), TimerType))
        return TEXT("ERROR: Practice bridge variable creation failed");

    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("PracticeBridgeGraph"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Configure = Event(Graph, ConfigureName, 0);
    Configure->CreateUserDefinedPin(TEXT("Controller"), ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    auto* Stop = Event(Graph, StopName, 700);
    auto* UI = Event(Graph, UIName, 1400);
    auto* Prepare = Event(Graph, PrepareName, 2800);
    FGraphNodeCreator<UK2Node_Event> TickCreator(*Graph);
    auto* Tick = TickCreator.CreateNode();
    Tick->EventReference.SetExternalMember(TEXT("ReceiveTick"), AActor::StaticClass());
    Tick->bOverrideFunction = true;
    Tick->NodePosY = 2100;
    TickCreator.Finalize();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    GraphBuilder G{BP, Graph};
    G.Self = G.NewNode<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);

    // Stop has no dependence on a surviving controller/pawn. The actor's own
    // timer is cleared; its controller reference and per-frame tick are dropped.
    G.NextX = 300; G.Y = 700;
    auto* Exec = G.Set(Stop->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("BridgeActive"), nullptr, TEXT("false"));
    auto* Clear = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("K2_ClearAndInvalidateTimerHandle"));
    G.Link(G.Get(TEXT("AbilityTimer")), Clear->FindPin(TEXT("Handle")));
    Exec = G.Chain(Exec, Clear);
    auto* Disable = G.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), G.Self);
    Disable->FindPin(TEXT("bEnabled"))->DefaultValue = TEXT("false");
    Exec = G.Chain(Exec, Disable);
    // Remove the old weak controller prerequisite when it still resolves, then
    // clear the reference on both paths. The stopped actor cannot execute a
    // retained movement prerequisite, whose actor reference is also weak.
    auto* OldController = G.Get(TEXT("ConfiguredController"));
    auto* ValidController = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
    G.Link(OldController, ValidController->FindPin(TEXT("Object")));
    auto* Cleanup = G.NewNode<UK2Node_IfThenElse>();
    G.Link(Exec, Cleanup->GetExecPin());
    G.Link(ValidController->GetReturnValuePin(), Cleanup->GetConditionPin());
    auto* RemoveController = G.Call(AActor::StaticClass(), TEXT("RemoveTickPrerequisiteActor"), G.Self);
    G.Link(OldController, RemoveController->FindPin(TEXT("PrerequisiteActor")));
    G.Set(G.Chain(Cleanup->GetThenPin(), RemoveController), TEXT("ConfiguredController"));
    G.Set(Cleanup->GetElsePin(), TEXT("ConfiguredController"));

    G.NextX = 300; G.Y = 0;
    Exec = G.Chain(Configure->FindPin(UEdGraphSchema_K2::PN_Then), G.SelfCall(StopName));
    auto* PC = Configure->FindPin(TEXT("Controller"));
    Exec = G.LocalContext(Exec, PC);
    auto* PS = G.CastObject(G.Get(TEXT("PlayerState"), AController::StaticClass(), PC), APMPlayerState::StaticClass());
    Exec = G.Valid(Exec, PS);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin());
    Exec = G.Set(Exec, TEXT("ConfiguredController"), PC);
    auto* AfterController = G.Call(AActor::StaticClass(), TEXT("AddTickPrerequisiteActor"), G.Self);
    G.Link(PC, AfterController->FindPin(TEXT("PrerequisiteActor")));
    Exec = G.Chain(Exec, AfterController);
    // Install the dependency before the first active frame when a pawn is
    // already present. This event can return without a pawn during a switch;
    // that does not reject configuration and Tick will reacquire it later.
    Exec = G.Chain(Exec, G.SelfCall(PrepareName));
    Exec = G.Set(Exec, TEXT("BridgeActive"), nullptr, TEXT("true"));
    auto* Timer = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("K2_SetTimerDelegate"));
    G.Link(UI->FindPin(UK2Node_Event::DelegateOutputName), Timer->FindPin(TEXT("Delegate")));
    Timer->FindPin(TEXT("Time"))->DefaultValue = TEXT("0.1");
    Timer->FindPin(TEXT("bLooping"))->DefaultValue = TEXT("true");
    Exec = G.Chain(Exec, Timer);
    Exec = G.Set(Exec, TEXT("AbilityTimer"), Timer->GetReturnValuePin());
    auto* Enable = G.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), G.Self);
    Enable->FindPin(TEXT("bEnabled"))->DefaultValue = TEXT("true");
    G.Chain(Exec, Enable);

    G.NextX = 300; G.Y = 1400;
    Exec = G.Guard(UI->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("BridgeActive")), false);
    PC = G.Get(TEXT("ConfiguredController"));
    Exec = G.LocalContext(Exec, PC);
    PS = G.CastObject(G.Get(TEXT("PlayerState"), AController::StaticClass(), PC), APMPlayerState::StaticClass());
    Exec = G.Valid(Exec, PS);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin());
    Exec = G.Chain(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("OnRep_AbilityLocalUIInfos"), PS));
    G.Chain(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("OnRep_AbilityChargesInfos"), PS));

    G.NextX = 300; G.Y = 2100;
    Exec = G.Guard(Tick->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("BridgeActive")), false);
    PC = G.Get(TEXT("ConfiguredController"));
    Exec = G.LocalContext(Exec, PC);
    auto* Pawn = G.CastObject(G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin(), APMCharacter::StaticClass());
    // A switch/KO can briefly have no pawn: skip this frame, reacquire next
    // frame. The BP owns no retained pawn or movement-component reference.
    Exec = G.Valid(Exec, Pawn, false);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APawn::StaticClass(), TEXT("IsLocallyControlled"), Pawn)->GetReturnValuePin());
    auto* Alive = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool"));
    G.Link(G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin(), Alive->FindPin(TEXT("A")));
    Exec = G.Guard(Exec, Alive->GetReturnValuePin(), false);
    auto* Movement = G.Get(TEXT("CharacterMovement"), ACharacter::StaticClass(), Pawn);
    Exec = G.Valid(Exec, Movement, false);
    // UE MovementComponent can tick before its owner. Do not add a dependency
    // on the pawn actor (which can create a cycle). Use controller -> helper ->
    // movement; AddTickPrerequisiteActor is native and idempotent on reacquire.
    auto* BeforeMovement = G.Call(UActorComponent::StaticClass(), TEXT("AddTickPrerequisiteActor"), Movement);
    G.Link(G.Self, BeforeMovement->FindPin(TEXT("PrerequisiteActor")));
    Exec = G.Chain(Exec, BeforeMovement);
    Exec = G.Set(Exec, TEXT("ModifiedMove"), G.Get(TEXT("CurrentMoveVector"), APMPlayerControllerGame::StaticClass(), PC));
    FGraphNodeCreator<UK2Node_Message> ModifierCreator(*Graph);
    auto* Modifier = ModifierCreator.CreateNode();
    Modifier->SetFromFunction(URespondsToExternalMoveModifiers::StaticClass()->FindFunctionByName(TEXT("ApplyModifiedMove")));
    Modifier->NodePosX = G.NextX; Modifier->NodePosY = G.Y; G.NextX += 260;
    ModifierCreator.Finalize();
    G.Link(Pawn, Modifier->FindPin(UEdGraphSchema_K2::PN_Self));
    G.Link(G.Get(TEXT("ModifiedMove")), Modifier->FindPin(TEXT("CurrentMove")));
    Exec = G.Chain(Exec, Modifier);
    auto* AddInput = G.Call(APawn::StaticClass(), TEXT("AddMovementInput"), Pawn);
    G.Link(G.Get(TEXT("ModifiedMove")), AddInput->FindPin(TEXT("WorldDirection")));
    AddInput->FindPin(TEXT("ScaleValue"))->DefaultValue = TEXT("1.0");
    AddInput->FindPin(TEXT("bForce"))->DefaultValue = TEXT("false");
    G.Chain(Exec, AddInput);

    G.NextX = 300; G.Y = 2800;
    PC = G.Get(TEXT("ConfiguredController"));
    Exec = G.LocalContext(Prepare->FindPin(UEdGraphSchema_K2::PN_Then), PC);
    Pawn = G.CastObject(G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin(), APMCharacter::StaticClass());
    Exec = G.Valid(Exec, Pawn, false);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin(), false);
    Exec = G.Guard(Exec, G.Call(APawn::StaticClass(), TEXT("IsLocallyControlled"), Pawn)->GetReturnValuePin(), false);
    Movement = G.Get(TEXT("CharacterMovement"), ACharacter::StaticClass(), Pawn);
    Exec = G.Valid(Exec, Movement, false);
    BeforeMovement = G.Call(UActorComponent::StaticClass(), TEXT("AddTickPrerequisiteActor"), Movement);
    G.Link(G.Self, BeforeMovement->FindPin(TEXT("PrerequisiteActor")));
    G.Chain(Exec, BeforeMovement);

    if (!G.OK) return TEXT("ERROR: Practice bridge graph connection failed; inspect unsaved graph");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return TEXT("ERROR: Practice bridge compilation failed; inspect compiler log");
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    CDO->PrimaryActorTick.bCanEverTick = true;
    CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    CDO->PrimaryActorTick.TickGroup = TG_PrePhysics;
    CDO->SetReplicates(false);
    FAssetRegistryModule::AssetCreated(BP);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: Practice bridge saving failed");
    return TEXT("OK: created and compiled /Game/Mods/OSPlusDebugPracticeBridge/ModActor; default inactive; runtime parity still untested");
}

FString UOSPlusDebugAuthoringLibrary::TestLocalPracticeBridge()
{
    using namespace PracticeBridge;
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeBridge::ObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || !World) return TEXT("ERROR: Practice bridge/editor world missing");
    auto* Configure = BP->GeneratedClass->FindFunctionByName(ConfigureName);
    auto* Stop = BP->GeneratedClass->FindFunctionByName(StopName);
    auto* Active = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("BridgeActive"));
    auto* ControllerProperty = FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, TEXT("ConfiguredController"));
    auto* TimerProperty = FindFProperty<FStructProperty>(BP->GeneratedClass, TEXT("AbilityTimer"));
    auto* Modifier = URespondsToExternalMoveModifiers::StaticClass()->FindFunctionByName(TEXT("ApplyModifiedMove"));
    auto* VectorParameter = Modifier ? FindFProperty<FStructProperty>(Modifier, TEXT("CurrentMove")) : nullptr;
    if (!Configure || !Stop || !Active || !ControllerProperty || !TimerProperty
        || TimerProperty->Struct != FTimerHandle::StaticStruct() || !VectorParameter)
        return TEXT("ERROR: Practice bridge reflected contract incomplete");
    const bool SignaturePassed = VectorParameter->Struct == TBaseStructure<FVector>::Get()
        && VectorParameter->GetOffset_ForUFunction() == 0
        && Modifier->ParmsSize == sizeof(FVector)
        && VectorParameter->HasAllPropertyFlags(CPF_OutParm | CPF_ReferenceParm);
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    const bool CDOTickDefaultsPassed = CDO && CDO->PrimaryActorTick.bCanEverTick
        && !CDO->PrimaryActorTick.bStartWithTickEnabled && CDO->PrimaryActorTick.TickGroup == TG_PrePhysics;
    const bool CDODefaultInactivePassed = CDO && !Active->GetPropertyValue_InContainer(CDO)
        && ControllerProperty->GetObjectPropertyValue_InContainer(CDO) == nullptr
        && !TimerProperty->ContainerPtrToValuePtr<FTimerHandle>(CDO)->IsValid() && !CDO->GetIsReplicated();

    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    auto* Character = World->SpawnActor<APMCharacter>(APMCharacter::StaticClass(), Spawn);
    auto* State = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    if (!Actor || !Character || !State)
    {
        if (Actor) World->DestroyActor(Actor);
        if (Character) World->DestroyActor(Character);
        if (State) World->DestroyActor(State);
        return TEXT("ERROR: transient test actors unavailable");
    }
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor, true);
    // Editor spawning and runtime BeginPlay are different lifecycle stages,
    // but AActor::InitializeDefaults disables TickState and registration uses
    // bStartWithTickEnabled || TickState. Keep both real inactivity checks;
    // report lifecycle facts rather than excusing an enabled editor actor.
    const bool InitialTickEnabled = Actor->IsActorTickEnabled();
    const bool InitialTickRegistered = Actor->PrimaryActorTick.IsTickFunctionRegistered();
    const bool InitialBegunPlay = Actor->HasActorBegunPlay();
    const bool ActorTickDefaultsPassed = Actor->PrimaryActorTick.bCanEverTick
        && !Actor->PrimaryActorTick.bStartWithTickEnabled;
    const bool DefaultActorTickPassed = !InitialTickEnabled;
    const bool DefaultActorInactivePassed = !Active->GetPropertyValue_InContainer(Actor)
        && ControllerProperty->GetObjectPropertyValue_InContainer(Actor) == nullptr
        && !TimerProperty->ContainerPtrToValuePtr<FTimerHandle>(Actor)->IsValid() && !Actor->GetIsReplicated();
    struct { APMPlayerControllerGame* Controller; } ConfigureParams{nullptr};
    Actor->ProcessEvent(Configure, &ConfigureParams);
    const bool NullConfigPassed = !Active->GetPropertyValue_InContainer(Actor) && !Actor->IsActorTickEnabled()
        && ControllerProperty->GetObjectPropertyValue_InContainer(Actor) == nullptr
        && !TimerProperty->ContainerPtrToValuePtr<FTimerHandle>(Actor)->IsValid();
    Actor->ProcessEvent(Stop, nullptr);
    Actor->ProcessEvent(Stop, nullptr);
    const bool RepeatStopPassed = !Active->GetPropertyValue_InContainer(Actor) && !Actor->IsActorTickEnabled()
        && ControllerProperty->GetObjectPropertyValue_InContainer(Actor) == nullptr
        && !TimerProperty->ContainerPtrToValuePtr<FTimerHandle>(Actor)->IsValid();
    struct { FVector CurrentMove; } MoveParams{FVector(3.0, 4.0, 0.0)};
    const bool NativeInterfaceAvailable = Character->GetClass()->ImplementsInterface(URespondsToExternalMoveModifiers::StaticClass())
        && Character->GetNativeInterfaceAddress(URespondsToExternalMoveModifiers::StaticClass()) != nullptr;
    // UFunction::Invoke adjusts the UObject to its interface address before
    // invoking this generated native interface thunk. Preserve that direct
    // reflected ABI control and compare the generated Execute dispatch route.
    if (SignaturePassed && NativeInterfaceAvailable) Character->ProcessEvent(Modifier, &MoveParams);
    const bool DirectInOutPassed = SignaturePassed && NativeInterfaceAvailable
        && MoveParams.CurrentMove.Equals(FVector(6.0, 8.0, 0.0), 0.00001);
    FVector ExecuteMove(3.0, 4.0, 0.0);
    if (NativeInterfaceAvailable) IRespondsToExternalMoveModifiers::Execute_ApplyModifiedMove(Character, ExecuteMove);
    const bool ExecuteInOutPassed = NativeInterfaceAvailable && ExecuteMove.Equals(FVector(6.0, 8.0, 0.0), 0.00001);
    const bool CompiledMessagePassed = TestCompiledModifierGraph(World, Character);
    auto* LocalUINotifier = State->FindFunction(TEXT("OnRep_AbilityLocalUIInfos"));
    auto* ChargesNotifier = State->FindFunction(TEXT("OnRep_AbilityChargesInfos"));
    const bool NotifierSignaturePassed = LocalUINotifier && ChargesNotifier
        && LocalUINotifier->ParmsSize == 0 && ChargesNotifier->ParmsSize == 0;
    const int32 LocalUIBefore = State->DebugLocalUICount;
    const int32 ChargesBefore = State->DebugChargesCount;
    if (NotifierSignaturePassed)
    {
        State->ProcessEvent(LocalUINotifier, nullptr);
        State->ProcessEvent(ChargesNotifier, nullptr);
    }
    const bool NotifierPassed = NotifierSignaturePassed && LocalUIBefore == 0 && ChargesBefore == 0
        && State->DebugLocalUICount == 1 && State->DebugChargesCount == 1;
    const bool Passed = SignaturePassed && CDOTickDefaultsPassed && CDODefaultInactivePassed
        && ActorTickDefaultsPassed && DefaultActorTickPassed && DefaultActorInactivePassed
        && NullConfigPassed && RepeatStopPassed && DirectInOutPassed && ExecuteInOutPassed
        && CompiledMessagePassed && NotifierPassed;
    const FString Report = FString::Printf(TEXT("%s: Practice bridge controls signature=%d cdo_tick_defaults=%d cdo_inactive=%d actor_tick_defaults=%d default_actor_tick=%d default_actor_inactive=%d null_config=%d repeat_stop=%d direct_inout=%d execute_inout=%d compiled_message=%d notifier=%d; initial_tick_enabled=%d initial_tick_registered=%d actor_begun_play=%d is_game_world=%d cdo_start_tick=%d actor_start_tick=%d; interface_native=%d vector_size=%d expected_size=%d offset=%d flags=0x%llx direct_move=(%.1f,%.1f,%.1f) execute_move=(%.1f,%.1f,%.1f) notifier_counts=(%d,%d)->(%d,%d). Synthetic editor controls only; live movement/timing/UI remain unproven."),
        Passed ? TEXT("PASS") : TEXT("FAIL"), SignaturePassed, CDOTickDefaultsPassed, CDODefaultInactivePassed,
        ActorTickDefaultsPassed, DefaultActorTickPassed, DefaultActorInactivePassed, NullConfigPassed, RepeatStopPassed,
        DirectInOutPassed, ExecuteInOutPassed, CompiledMessagePassed, NotifierPassed,
        InitialTickEnabled, InitialTickRegistered, InitialBegunPlay, World->IsGameWorld(),
        CDO ? static_cast<int32>(CDO->PrimaryActorTick.bStartWithTickEnabled) : -1,
        static_cast<int32>(Actor->PrimaryActorTick.bStartWithTickEnabled), NativeInterfaceAvailable,
        static_cast<int32>(Modifier->ParmsSize), static_cast<int32>(sizeof(FVector)), VectorParameter->GetOffset_ForUFunction(),
        static_cast<unsigned long long>(VectorParameter->GetPropertyFlags()),
        MoveParams.CurrentMove.X, MoveParams.CurrentMove.Y, MoveParams.CurrentMove.Z,
        ExecuteMove.X, ExecuteMove.Y, ExecuteMove.Z, LocalUIBefore, ChargesBefore,
        State->DebugLocalUICount, State->DebugChargesCount);
    UE_LOG(LogTemp, Display, TEXT("%s"), *Report);
    World->DestroyActor(Actor);
    World->DestroyActor(Character);
    World->DestroyActor(State);
    return Report;
}

// Additive authoring only: the standalone builder/functions above intentionally
// remain unchanged. Both assets may use these event names because self calls
// resolve against the containing generated class, not the other asset.
namespace PartyPracticeBridge
{
constexpr const TCHAR* PartyPackagePath = TEXT("/Game/Mods/OSPlusDebugPartyPracticeBridge/ModActor");
constexpr const TCHAR* PartyObjectPath = TEXT("/Game/Mods/OSPlusDebugPartyPracticeBridge/ModActor.ModActor");
using Builder = PracticeBridge::GraphBuilder;

// Persistent wrappers audited in practice_catalog.lua. The Practice GameMode,
// local authority, owner and current-driver admission checks remain mandatory.
constexpr const TCHAR* SupportedLevels[] = {
    TEXT("GameMapPractice"), TEXT("GameMapAhtenCity"), TEXT("GameMapAtlasLab"),
    TEXT("GameMapClarionCorp"), TEXT("GameMapDigitalWorld"), TEXT("GameMapDrums"),
    TEXT("GameMapMusicStage"), TEXT("GameMapNightMarket"), TEXT("GameMapObscura"),
    TEXT("GameMapOniVillage"), TEXT("GameMapRGM"), TEXT("GameMapSummerSplash")
};
// Accepted pre-catalog asset shape, solely for a predicate-only migration.
constexpr const TCHAR* PreviousLevels[] = {
    TEXT("GameMapPractice"), TEXT("GameMapAhtenCity"), TEXT("GameMapAtlasLab"),
    TEXT("GameMapDigitalWorld"), TEXT("GameMapMusicStage"), TEXT("GameMapNightMarket"), TEXT("GameMapOniVillage")
};

UEdGraphPin* AllowedLevel(Builder& G, UEdGraphPin* Level)
{
    UEdGraphPin* Result = nullptr;
    for (const TCHAR* Name : SupportedLevels)
    {
        auto* Equal = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        auto* A = Equal ? Equal->FindPin(TEXT("A")) : nullptr;
        auto* B = Equal ? Equal->FindPin(TEXT("B")) : nullptr;
        auto* Value = Equal ? Equal->GetReturnValuePin() : nullptr;
        if (!Level || !A || !B || !Value) { G.OK = false; return nullptr; }
        G.Link(Level, A);
        B->DefaultValue = Name;
        if (!Result) Result = Value;
        else
        {
            auto* Or = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BooleanOR"));
            auto* Left = Or ? Or->FindPin(TEXT("A")) : nullptr;
            auto* Right = Or ? Or->FindPin(TEXT("B")) : nullptr;
            auto* Output = Or ? Or->GetReturnValuePin() : nullptr;
            if (!Left || !Right || !Output) { G.OK = false; return nullptr; }
            G.Link(Result, Left); G.Link(Value, Right);
            Result = Output;
        }
    }
    return Result;
}

// Inspect the predicate connected to the live guard, not disconnected literals.
// Legacy mode admits only the exact original three one-name predicates for the
// targeted upgrade; it is never used to validate the saved runtime helper.
bool ReadLevelPredicate(UEdGraphPin* Output, UEdGraphPin* Level,
    TSet<FString>& Names, TSet<UEdGraphNode*>& Seen)
{
    auto* Call = Output ? Cast<UK2Node_CallFunction>(Output->GetOwningNode()) : nullptr;
    if (!Call || Output != Call->GetReturnValuePin() || Seen.Contains(Call)) return false;
    Seen.Add(Call);
    auto* A = Call->FindPin(TEXT("A"));
    auto* B = Call->FindPin(TEXT("B"));
    if (!A || !B || A->LinkedTo.Num() != 1) return false;
    const FName Name = Call->FunctionReference.GetMemberName();
    if (Name == TEXT("EqualEqual_StrStr"))
    {
        if (A->LinkedTo[0] != Level || B->LinkedTo.Num() != 0 || Names.Contains(B->DefaultValue)) return false;
        Names.Add(B->DefaultValue);
        return true;
    }
    return Name == TEXT("BooleanOR") && B->LinkedTo.Num() == 1
        && ReadLevelPredicate(A->LinkedTo[0], Level, Names, Seen)
        && ReadLevelPredicate(B->LinkedTo[0], Level, Names, Seen);
}

bool LevelGuardContract(UBlueprint* BP, bool Legacy = false, bool AbilityUI = false, bool PreviousCatalog = false)
{
    int32 Guards = 0;
    if (!BP) return false;
    for (const auto& Graph : BP->UbergraphPages)
    {
        for (const auto& Node : Graph->Nodes)
        {
            auto* Level = Cast<UK2Node_CallFunction>(Node.Get());
            if (!Level || Level->FunctionReference.GetMemberName() != TEXT("GetCurrentLevelName")) continue;
            auto* Prefix = Level->FindPin(TEXT("bRemovePrefixString"));
            auto* Output = Level->GetReturnValuePin();
            auto* Then = Level->GetThenPin();
            if (!Prefix || Prefix->LinkedTo.Num() || Prefix->DefaultValue != TEXT("true") || !Output
                || !Then || Then->LinkedTo.Num() != 1) return false;
            auto* Branch = Cast<UK2Node_IfThenElse>(Then->LinkedTo[0]->GetOwningNode());
            auto* Condition = Branch ? Branch->GetConditionPin() : nullptr;
            if (!Condition || Condition->LinkedTo.Num() != 1) return false;
            TSet<FString> Names;
            TSet<UEdGraphNode*> Seen;
            if (!ReadLevelPredicate(Condition->LinkedTo[0], Output, Names, Seen)
                || Names.Num() != (Legacy ? 1 : PreviousCatalog ? UE_ARRAY_COUNT(PreviousLevels) : UE_ARRAY_COUNT(SupportedLevels))) return false;
            if (Legacy) { if (!Names.Contains(TEXT("GameMapPractice"))) return false; }
            else if (PreviousCatalog) {for (const TCHAR* Name : PreviousLevels) if (!Names.Contains(Name)) return false;}
            else for (const TCHAR* Name : SupportedLevels) if (!Names.Contains(Name)) return false;
            ++Guards;
        }
    }
    return Guards == (AbilityUI ? 4 : 3);
}

UEdGraphPin* Negate(Builder& G, UEdGraphPin* Value)
{
    auto* Node = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool"));
    G.Link(Value, Node->FindPin(TEXT("A")));
    return Node->GetReturnValuePin();
}

UEdGraphPin* Same(Builder& G, UEdGraphPin* A, UEdGraphPin* B)
{
    auto* Node = G.Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
    G.Link(A, Node->FindPin(TEXT("A")));
    G.Link(B, Node->FindPin(TEXT("B")));
    return Node->GetReturnValuePin();
}

UEdGraphPin* HostContext(Builder& G, UEdGraphPin* Exec, UEdGraphPin* PC, UEdGraphPin* Driver)
{
    Exec = G.Valid(Exec, PC);
    Exec = G.Valid(Exec, Driver);
    auto* CurrentPC = G.Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
    CurrentPC->FindPin(TEXT("PlayerIndex"))->DefaultValue = TEXT("0");
    Exec = G.Guard(Exec, Same(G, PC, CurrentPC->GetReturnValuePin()));
    Exec = G.Guard(Exec, Same(G, PC, G.Call(AActor::StaticClass(), TEXT("GetOwner"), G.Self)->GetReturnValuePin()));
    Exec = G.Guard(Exec, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsServer"))->GetReturnValuePin());
    Exec = G.Guard(Exec, Negate(G, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin()));
    Exec = G.Guard(Exec, Negate(G, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsDedicatedServer"))->GetReturnValuePin()));
    auto* Level = G.Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
    Level->FindPin(TEXT("bRemovePrefixString"))->DefaultValue = TEXT("true");
    Exec = G.Chain(Exec, Level); // Native callable getter is impure.
    Exec = G.Guard(Exec, AllowedLevel(G, Level->GetReturnValuePin()));
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin());
    return G.Guard(Exec, G.Call(APMPlayerControllerGame::StaticClass(), TEXT("IsInPracticeGameMode"), PC)->GetReturnValuePin());
}

UEdGraphPin* LocalState(Builder& G, UEdGraphPin* Exec, UEdGraphPin* PC, UEdGraphPin*& PS)
{
    PS = G.CastObject(G.Get(TEXT("PlayerState"), AController::StaticClass(), PC), APMPlayerState::StaticClass());
    Exec = G.Valid(Exec, PS);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
    return G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin());
}

UEdGraphPin* MovementPrerequisite(Builder& G, UEdGraphPin* Exec, UEdGraphPin* PC, UEdGraphPin* PS,
    UEdGraphPin*& Pawn)
{
    Pawn = G.CastObject(G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin(), APMCharacter::StaticClass());
    // During a character transition there may be no pawn yet. Skip this frame;
    // the configured host, driver and PlayerState are readmitted next frame.
    Exec = G.Valid(Exec, Pawn, false);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APawn::StaticClass(), TEXT("IsLocallyControlled"), Pawn)->GetReturnValuePin());
    Exec = G.Guard(Exec, Same(G, G.Get(TEXT("PlayerState"), APawn::StaticClass(), Pawn), PS), false);
    Exec = G.Guard(Exec, Same(G, G.Call(APawn::StaticClass(), TEXT("GetController"), Pawn)->GetReturnValuePin(), PC), false);
    Exec = G.Guard(Exec, Negate(G, G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin()), false);
    auto* Movement = G.Get(TEXT("CharacterMovement"), ACharacter::StaticClass(), Pawn);
    Exec = G.Valid(Exec, Movement, false);
    auto* BeforeMovement = G.Call(UActorComponent::StaticClass(), TEXT("AddTickPrerequisiteActor"), Movement);
    G.Link(G.Self, BeforeMovement->FindPin(TEXT("PrerequisiteActor")));
    return G.Chain(Exec, BeforeMovement);
}

bool GraphContract(UBlueprint* BP, bool LegacyLevel = false, bool AbilityUI = false, bool PreviousCatalog = false)
{
    TMap<FName, int32> Calls;
    int32 DriverChecks = 0;
    for (const auto& Graph : BP->UbergraphPages)
    {
        for (const auto& Node : Graph->Nodes)
        {
            if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
            {
                const FName Name = Call->FunctionReference.GetMemberName();
                ++Calls.FindOrAdd(Name);
                if (!AbilityUI && (Name.ToString().Contains(TEXT("Timer")) || Name == TEXT("OnRep_AbilityLocalUIInfos")
                    || Name == TEXT("OnRep_AbilityChargesInfos"))) return false;
                if (AbilityUI && Name.ToString().Contains(TEXT("Timer")) && Name != TEXT("K2_SetTimerDelegate")
                    && Name != TEXT("K2_ClearAndInvalidateTimerHandle")) return false;
                if (Name == TEXT("IsValid"))
                {
                    auto* ObjectPin = Call->FindPin(TEXT("Object"));
                    if (ObjectPin) for (auto* Link : ObjectPin->LinkedTo)
                    {
                        if (Link->PinName == TEXT("AdmittedNetDriver") || Link->PinName == TEXT("ConfiguredNetDriver"))
                            ++DriverChecks;
                    }
                }
            }
        }
    }
    // Metadata/control-flow presence checks are not a synthetic listen world.
    // The real world->driver association is owned by the Lua admission/loss
    // observer: World.NetDriver is reflected but not Blueprint-readable in5.1.
    const int32 Contexts = AbilityUI ? 4 : 3;
    return Calls.FindRef(TEXT("IsServer")) == Contexts && Calls.FindRef(TEXT("IsStandalone")) == Contexts
        && Calls.FindRef(TEXT("IsDedicatedServer")) == Contexts && Calls.FindRef(TEXT("IsInPracticeGameMode")) == Contexts
        && Calls.FindRef(TEXT("IsLocalController")) == Contexts && Calls.FindRef(TEXT("IsLocalPlayer")) == Contexts
        && Calls.FindRef(TEXT("GetCurrentLevelName")) == Contexts && DriverChecks == Contexts
        && Calls.FindRef(TEXT("ApplyModifiedMove")) == 1 && Calls.FindRef(TEXT("AddMovementInput")) == 1
        && Calls.FindRef(TEXT("AddTickPrerequisiteActor")) == 3
        && Calls.FindRef(TEXT("RemoveTickPrerequisiteActor")) == 1
        && (!AbilityUI || (Calls.FindRef(TEXT("K2_SetTimerDelegate")) == 1
            && Calls.FindRef(TEXT("K2_ClearAndInvalidateTimerHandle")) == 1
            && Calls.FindRef(TEXT("OnRep_AbilityLocalUIInfos")) == 1 && Calls.FindRef(TEXT("OnRep_AbilityChargesInfos")) == 1))
        && LevelGuardContract(BP, LegacyLevel, AbilityUI, PreviousCatalog);
}

FString UpgradeLevelGuards(UBlueprint* BP)
{
    if (!BP || BP->ParentClass != AActor::StaticClass() || !BP->GeneratedClass)
        return TEXT("ERROR: Existing Party Practice bridge has an unexpected parent/class");
    const bool AbilityUI = BP->GeneratedClass->FindFunctionByName(PracticeBridge::UIName) != nullptr;
    if (GraphContract(BP, false, AbilityUI)) return TEXT("UNCHANGED: Party Practice bridge has all twelve exact persistent-level predicates");
    if (!GraphContract(BP, false, AbilityUI, true) && !( !AbilityUI && GraphContract(BP, true)))
        return TEXT("ERROR: Existing Party Practice movement contract differs; no changes made");
    struct FGuard { UK2Node_CallFunction* Getter; UEdGraphPin* Level; UEdGraphPin* Condition; TSet<UEdGraphNode*> Predicate; };
    TArray<FGuard> Guards;
    for (const auto& Graph : BP->UbergraphPages) for (const auto& Node : Graph->Nodes)
    {
        auto* Level = Cast<UK2Node_CallFunction>(Node.Get());
        if (!Level || Level->FunctionReference.GetMemberName() != TEXT("GetCurrentLevelName")) continue;
        auto* Output = Level->GetReturnValuePin();
        auto* Then = Level->GetThenPin();
        auto* Branch = Then && Then->LinkedTo.Num()==1 ? Cast<UK2Node_IfThenElse>(Then->LinkedTo[0]->GetOwningNode()) : nullptr;
        auto* Condition = Branch ? Branch->GetConditionPin() : nullptr;
        if (!Output || !Condition || Condition->LinkedTo.Num()!=1)
            return TEXT("ERROR: Existing level branch differs; no changes made");
        TSet<FString> Names;TSet<UEdGraphNode*> Predicate;
        if(!ReadLevelPredicate(Condition->LinkedTo[0],Output,Names,Predicate))return TEXT("ERROR: Existing level predicate differs; no changes made");
        for(auto* Link:Output->LinkedTo)if(!Predicate.Contains(Link->GetOwningNode())||Link->PinName!=TEXT("A"))return TEXT("ERROR: Existing level output has foreign consumers; no changes made");
        for(auto* PredicateNode:Predicate)for(auto* Pin:PredicateNode->Pins)if(Pin->Direction==EGPD_Output)for(auto* Link:Pin->LinkedTo)
            if(Link!=Condition&&!Predicate.Contains(Link->GetOwningNode()))return TEXT("ERROR: Existing predicate has foreign consumers; no changes made");
        Guards.Add({Level, Output, Condition, Predicate});
    }
    if (Guards.Num() != (AbilityUI?4:3)) return TEXT("ERROR: Existing level guard count differs; no changes made");
    BP->Modify();
    for (const auto& Guard : Guards)
    {
        auto* Graph = Guard.Getter->GetGraph();
        Builder G{BP, Graph};
        G.NextX = Guard.Getter->NodePosX; G.Y = Guard.Getter->NodePosY + 350;
        auto* Allowed = AllowedLevel(G, Guard.Level);
        if (!G.OK || !Allowed) return TEXT("ERROR: Level allowlist construction failed; inspect unsaved asset");
        Graph->Modify();
        Guard.Condition->BreakAllPinLinks();
        if (!G.Link(Allowed, Guard.Condition))
            return TEXT("ERROR: Level allowlist rewiring failed; inspect unsaved asset");
        for(auto* Node:Guard.Predicate)FBlueprintEditorUtils::RemoveNode(BP,Node,true);
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass || !GraphContract(BP, false, AbilityUI))
        return TEXT("ERROR: Upgraded Party Practice bridge compile/guard check failed; inspect unsaved asset");
    const FString Controls = UOSPlusDebugAuthoringLibrary::TestPartyPracticeBridge();
    if (!Controls.StartsWith(TEXT("PASS"))) return TEXT("ERROR: Unsaved upgraded bridge controls: ") + Controls;
    if(AbilityUI){const FString UIControls=UOSPlusDebugAuthoringLibrary::TestPartyPracticeAbilityUI();if(!UIControls.StartsWith(TEXT("PASS")))return TEXT("ERROR: Unsaved ability UI controls: ")+UIControls;}
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true))
        return TEXT("ERROR: Upgraded Party Practice bridge saving failed");
    return TEXT("UPGRADED: Existing level predicates now admit only GameMapPractice and eleven catalog persistent wrappers; movement and existing ability UI controls pass; all non-predicate graph nodes preserved. Runtime map travel remains unproven.");
}
}

FString UOSPlusDebugAuthoringLibrary::CreatePartyPracticeBridge()
{
    if (FPackageName::DoesPackageExist(PartyPracticeBridge::PartyPackagePath)
        || FindObject<UObject>(nullptr, PartyPracticeBridge::PartyObjectPath))
        return PartyPracticeBridge::UpgradeLevelGuards(LoadObject<UBlueprint>(nullptr, PartyPracticeBridge::PartyObjectPath));
    // Supported native APIs only. No UWorld property flag mutation or runtime
    // custom function is used to expose the non-Blueprint-readable NetDriver.
    if (!APMPlayerControllerGame::StaticClass()->FindFunctionByName(TEXT("IsInPracticeGameMode"))
        || !UKismetSystemLibrary::StaticClass()->FindFunctionByName(TEXT("IsServer"))
        || !UKismetSystemLibrary::StaticClass()->FindFunctionByName(TEXT("IsStandalone"))
        || !UKismetSystemLibrary::StaticClass()->FindFunctionByName(TEXT("IsDedicatedServer")))
        return TEXT("ERROR: Party Practice native context signatures unavailable");
    auto* Package = CreatePackage(PartyPracticeBridge::PartyPackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), FName("OSPlusDebugAuthoring"));
    if (!BP) return TEXT("ERROR: Party Practice Blueprint creation failed");
    BP->BlueprintDescription = TEXT("DEV ONLY. Movement-only local listen-host Practice adapter for twelve exact audited persistent levels. Explicit Configure(Controller,AdmittedNetDriver), native listen/local/authority/Practice guards every Tick. Lua verifies driver is current world.NetDriver and calls Stop on loss/travel. No replication, timers, HUD, automatic start or remote-pawn control.");
    FEdGraphPinType BoolType;
    BoolType.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType VectorType;
    VectorType.PinCategory = UEdGraphSchema_K2::PC_Struct;
    VectorType.PinSubCategoryObject = TBaseStructure<FVector>::Get();
    if (!PracticeBridge::AddVariable(BP, TEXT("ConfiguredController"), PracticeBridge::ObjectType(APMPlayerControllerGame::StaticClass()))
        || !PracticeBridge::AddVariable(BP, TEXT("ConfiguredNetDriver"), PracticeBridge::ObjectType(UNetDriver::StaticClass()))
        || !PracticeBridge::AddVariable(BP, TEXT("BridgeActive"), BoolType, TEXT("false"))
        || !PracticeBridge::AddVariable(BP, TEXT("ModifiedMove"), VectorType))
        return TEXT("ERROR: Party Practice variables unavailable");
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("PartyPracticeMovementGraph"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Configure = PracticeBridge::Event(Graph, PracticeBridge::ConfigureName, 0);
    Configure->CreateUserDefinedPin(TEXT("Controller"), PracticeBridge::ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("AdmittedNetDriver"), PracticeBridge::ObjectType(UNetDriver::StaticClass()), EGPD_Output);
    auto* Stop = PracticeBridge::Event(Graph, PracticeBridge::StopName, 700);
    auto* Prepare = PracticeBridge::Event(Graph, PracticeBridge::PrepareName, 2100);
    FGraphNodeCreator<UK2Node_Event> TickCreator(*Graph);
    auto* Tick = TickCreator.CreateNode();
    Tick->EventReference.SetExternalMember(TEXT("ReceiveTick"), AActor::StaticClass());
    Tick->bOverrideFunction = true;
    Tick->NodePosY = 1400;
    TickCreator.Finalize();
    FGraphNodeCreator<UK2Node_Event> EndCreator(*Graph);
    auto* End = EndCreator.CreateNode();
    End->EventReference.SetExternalMember(TEXT("ReceiveEndPlay"), AActor::StaticClass());
    End->bOverrideFunction = true;
    End->NodePosY = 2800;
    EndCreator.Finalize();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    PartyPracticeBridge::Builder G{BP, Graph};
    G.Self = G.NewNode<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    G.NextX = 300; G.Y = 700;
    auto* Exec = G.Set(Stop->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("BridgeActive"), nullptr, TEXT("false"));
    auto* Disable = G.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), G.Self);
    Disable->FindPin(TEXT("bEnabled"))->DefaultValue = TEXT("false");
    Exec = G.Chain(Exec, Disable);
    Exec = G.Set(Exec, TEXT("ConfiguredNetDriver"));
    Exec = G.Set(Exec, TEXT("ModifiedMove"), nullptr, TEXT("0,0,0"));
    auto* OldPC = G.Get(TEXT("ConfiguredController"));
    auto* IsValid = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
    G.Link(OldPC, IsValid->FindPin(TEXT("Object")));
    auto* Cleanup = G.NewNode<UK2Node_IfThenElse>();
    G.Link(Exec, Cleanup->GetExecPin());
    G.Link(IsValid->GetReturnValuePin(), Cleanup->GetConditionPin());
    auto* RemovePC = G.Call(AActor::StaticClass(), TEXT("RemoveTickPrerequisiteActor"), G.Self);
    G.Link(OldPC, RemovePC->FindPin(TEXT("PrerequisiteActor")));
    G.Set(G.Chain(Cleanup->GetThenPin(), RemovePC), TEXT("ConfiguredController"));
    G.Set(Cleanup->GetElsePin(), TEXT("ConfiguredController"));
    G.NextX = 300; G.Y = 2800;
    G.Chain(End->FindPin(UEdGraphSchema_K2::PN_Then), G.SelfCall(PracticeBridge::StopName));
    G.NextX = 300; G.Y = 0;
    Exec = G.Chain(Configure->FindPin(UEdGraphSchema_K2::PN_Then), G.SelfCall(PracticeBridge::StopName));
    auto* PC = Configure->FindPin(TEXT("Controller"));
    auto* Driver = Configure->FindPin(TEXT("AdmittedNetDriver"));
    Exec = PartyPracticeBridge::HostContext(G, Exec, PC, Driver);
    UEdGraphPin* PS = nullptr;
    Exec = PartyPracticeBridge::LocalState(G, Exec, PC, PS);
    Exec = G.Set(Exec, TEXT("ConfiguredController"), PC);
    Exec = G.Set(Exec, TEXT("ConfiguredNetDriver"), Driver);
    auto* AfterPC = G.Call(AActor::StaticClass(), TEXT("AddTickPrerequisiteActor"), G.Self);
    G.Link(PC, AfterPC->FindPin(TEXT("PrerequisiteActor")));
    Exec = G.Chain(Exec, AfterPC);
    Exec = G.Chain(Exec, G.SelfCall(PracticeBridge::PrepareName));
    // Prepare can Stop on lost admission. Do not re-enable after that nested
    // event returned; a temporarily absent pawn alone leaves these intact.
    Exec = G.Guard(Exec, PartyPracticeBridge::Same(G, G.Get(TEXT("ConfiguredController")), PC));
    Exec = G.Guard(Exec, PartyPracticeBridge::Same(G, G.Get(TEXT("ConfiguredNetDriver")), Driver));
    Exec = G.Set(Exec, TEXT("BridgeActive"), nullptr, TEXT("true"));
    auto* Enable = G.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), G.Self);
    Enable->FindPin(TEXT("bEnabled"))->DefaultValue = TEXT("true");
    G.Chain(Exec, Enable);
    G.NextX = 300; G.Y = 2100;
    PC = G.Get(TEXT("ConfiguredController"));
    Driver = G.Get(TEXT("ConfiguredNetDriver"));
    Exec = PartyPracticeBridge::HostContext(G, Prepare->FindPin(UEdGraphSchema_K2::PN_Then), PC, Driver);
    Exec = PartyPracticeBridge::LocalState(G, Exec, PC, PS);
    UEdGraphPin* Pawn = nullptr;
    PartyPracticeBridge::MovementPrerequisite(G, Exec, PC, PS, Pawn);
    G.NextX = 300; G.Y = 1400;
    Exec = G.Guard(Tick->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("BridgeActive")), false);
    PC = G.Get(TEXT("ConfiguredController"));
    Driver = G.Get(TEXT("ConfiguredNetDriver"));
    Exec = PartyPracticeBridge::HostContext(G, Exec, PC, Driver);
    Exec = PartyPracticeBridge::LocalState(G, Exec, PC, PS);
    Exec = PartyPracticeBridge::MovementPrerequisite(G, Exec, PC, PS, Pawn);
    Exec = G.Set(Exec, TEXT("ModifiedMove"), G.Get(TEXT("CurrentMoveVector"), APMPlayerControllerGame::StaticClass(), PC));
    FGraphNodeCreator<UK2Node_Message> ModifierCreator(*Graph);
    auto* Modifier = ModifierCreator.CreateNode();
    Modifier->SetFromFunction(URespondsToExternalMoveModifiers::StaticClass()->FindFunctionByName(TEXT("ApplyModifiedMove")));
    Modifier->NodePosX = G.NextX; Modifier->NodePosY = G.Y; G.NextX += 260;
    ModifierCreator.Finalize();
    G.Link(Pawn, Modifier->FindPin(UEdGraphSchema_K2::PN_Self));
    G.Link(G.Get(TEXT("ModifiedMove")), Modifier->FindPin(TEXT("CurrentMove")));
    Exec = G.Chain(Exec, Modifier);
    auto* AddInput = G.Call(APawn::StaticClass(), TEXT("AddMovementInput"), Pawn);
    G.Link(G.Get(TEXT("ModifiedMove")), AddInput->FindPin(TEXT("WorldDirection")));
    AddInput->FindPin(TEXT("ScaleValue"))->DefaultValue = TEXT("1.0");
    AddInput->FindPin(TEXT("bForce"))->DefaultValue = TEXT("false");
    G.Chain(Exec, AddInput);
    if (!G.OK || !PartyPracticeBridge::GraphContract(BP))
        return TEXT("ERROR: Party Practice graph wiring/guard metadata failed; inspect unsaved asset");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass)
        return TEXT("ERROR: Party Practice graph compile failed; inspect unsaved asset");
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    if (!CDO) return TEXT("ERROR: Party Practice actor defaults unavailable");
    CDO->PrimaryActorTick.bCanEverTick = true;
    CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    CDO->PrimaryActorTick.TickGroup = TG_PrePhysics;
    CDO->SetReplicates(false);
    // Compilation cached native-property differences before these CDO edits.
    // Refresh actual instance defaults; keep the spawned-actor inactivity test.
    CastChecked<UBlueprintGeneratedClass>(BP->GeneratedClass)->UpdateCustomPropertyListForPostConstruction();
    FAssetRegistryModule::AssetCreated(BP);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true))
        return TEXT("ERROR: Party Practice bridge saving failed");
    return TEXT("CREATED: /Game/Mods/OSPlusDebugPartyPracticeBridge/ModActor. Movement only; Configure(Controller,AdmittedNetDriver), Stop. Lua must admit current driver identity and Stop on driver loss/travel. Build/cook/import/runtime gates remain.");
}

FString UOSPlusDebugAuthoringLibrary::TestPartyPracticeBridge()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PartyPracticeBridge::PartyObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || !World) return TEXT("ERROR: Party Practice bridge/editor world missing");
    auto* Configure = BP->GeneratedClass->FindFunctionByName(PracticeBridge::ConfigureName);
    auto* Stop = BP->GeneratedClass->FindFunctionByName(PracticeBridge::StopName);
    auto* PCParam = Configure ? FindFProperty<FObjectPropertyBase>(Configure, TEXT("Controller")) : nullptr;
    auto* DriverParam = Configure ? FindFProperty<FObjectPropertyBase>(Configure, TEXT("AdmittedNetDriver")) : nullptr;
    auto* Active = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("BridgeActive"));
    auto* PCProperty = FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, TEXT("ConfiguredController"));
    auto* DriverProperty = FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, TEXT("ConfiguredNetDriver"));
    auto* MoveProperty = FindFProperty<FStructProperty>(BP->GeneratedClass, TEXT("ModifiedMove"));
    struct FConfigureParams { APMPlayerControllerGame* Controller; UNetDriver* AdmittedNetDriver; } Params{nullptr, nullptr};
    if (!Configure || !Stop || !PCParam || !DriverParam || !Active || !PCProperty || !DriverProperty || !MoveProperty
        || PCParam->PropertyClass != APMPlayerControllerGame::StaticClass() || DriverParam->PropertyClass != UNetDriver::StaticClass()
        || Configure->ParmsSize != sizeof(Params) || PCParam->GetOffset_ForUFunction() != 0
        || DriverParam->GetOffset_ForUFunction() != sizeof(void*) || Stop->ParmsSize != 0
        || MoveProperty->Struct != TBaseStructure<FVector>::Get())
        return TEXT("ERROR: Party Practice reflected signature mismatch");
    auto* TimerProperty = FindFProperty<FStructProperty>(BP->GeneratedClass, TEXT("AbilityTimer"));
    const bool HasAbilityUI = BP->GeneratedClass->FindFunctionByName(PracticeBridge::UIName) != nullptr;
    const bool GraphMetadata = PartyPracticeBridge::GraphContract(BP, false, HasAbilityUI)
        && (HasAbilityUI ? (TimerProperty && TimerProperty->Struct == FTimerHandle::StaticStruct()
            && TimerProperty->HasAnyPropertyFlags(CPF_Transient)) : !TimerProperty)
        && !Configure->HasAnyFunctionFlags(FUNC_Net) && !Stop->HasAnyFunctionFlags(FUNC_Net);
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    const bool CDODefaults = CDO && CDO->PrimaryActorTick.bCanEverTick
        && !CDO->PrimaryActorTick.bStartWithTickEnabled && CDO->PrimaryActorTick.TickGroup == TG_PrePhysics
        && !CDO->GetIsReplicated() && !Active->GetPropertyValue_InContainer(CDO)
        && PCProperty->GetObjectPropertyValue_InContainer(CDO) == nullptr
        && DriverProperty->GetObjectPropertyValue_InContainer(CDO) == nullptr;
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    auto* Controller = World->SpawnActor<APMPlayerControllerGame>(APMPlayerControllerGame::StaticClass(), Spawn);
    auto* Character = World->SpawnActor<APMCharacter>(APMCharacter::StaticClass(), Spawn);
    if (!Actor || !Controller || !Character)
    {
        if (Actor) World->DestroyActor(Actor);
        if (Controller) World->DestroyActor(Controller);
        if (Character) World->DestroyActor(Character);
        return TEXT("ERROR: Party Practice transient control actors unavailable");
    }
    TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    auto Inactive = [&]() {
        return !Actor->GetIsReplicated() && !Actor->IsActorTickEnabled()
            && !Active->GetPropertyValue_InContainer(Actor)
            && PCProperty->GetObjectPropertyValue_InContainer(Actor) == nullptr
            && DriverProperty->GetObjectPropertyValue_InContainer(Actor) == nullptr;
    };
    const bool InitialInactive = Inactive();
    Actor->ProcessEvent(Configure, &Params);
    const bool NullRejected = Inactive();
    Actor->SetOwner(Controller);
    Params.Controller = Controller;
    Actor->ProcessEvent(Configure, &Params);
    const bool NullDriverRejected = Inactive();
    // A seeded fixture tests Stop ownership, not a fake listen-mode admission.
    const int32 PrerequisitesBefore = Actor->PrimaryActorTick.GetPrerequisites().Num();
    Actor->AddTickPrerequisiteActor(Controller);
    PCProperty->SetObjectPropertyValue_InContainer(Actor, Controller);
    Active->SetPropertyValue_InContainer(Actor, true);
    *MoveProperty->ContainerPtrToValuePtr<FVector>(Actor) = FVector(3,4,0);
    const bool PrerequisiteInstalled = Actor->PrimaryActorTick.GetPrerequisites().Num() == PrerequisitesBefore + 1;
    Actor->ProcessEvent(Stop, nullptr);
    Actor->ProcessEvent(Stop, nullptr);
    const bool RepeatStop = Inactive() && Actor->PrimaryActorTick.GetPrerequisites().Num() == PrerequisitesBefore
        && MoveProperty->ContainerPtrToValuePtr<FVector>(Actor)->IsZero();
    const bool CompiledModifier = PracticeBridge::TestCompiledModifierGraph(World, Character);
    const bool Passed = GraphMetadata && CDODefaults && InitialInactive && NullRejected && NullDriverRejected
        && PrerequisiteInstalled && RepeatStop && CompiledModifier;
    const FString Report = FString::Printf(TEXT("%s: Party Practice movement controls guard_metadata=%d cdo_inactive=%d actor_inactive=%d null_controller=%d null_driver=%d prerequisite_installed=%d repeat_stop_cleanup=%d compiled_modifier=%d; exact twelve-level allowlist on Configure/Prepare/Tick; Configure(PMPlayerControllerGame,NetDriver), ability_ui_extension=%d, no replication; native listen/local/authority/Practice checks on Configure/Prepare/Tick; Lua owns current-world driver association/loss/travel. Synthetic editor controls only; live host movement and guest replication unproven."),
        Passed ? TEXT("PASS") : TEXT("FAIL"), GraphMetadata, CDODefaults, InitialInactive, NullRejected,
        NullDriverRejected, PrerequisiteInstalled, RepeatStop, CompiledModifier, HasAbilityUI);
    UE_LOG(LogTemp, Display, TEXT("%s"), *Report);
    World->DestroyActor(Actor);
    World->DestroyActor(Controller);
    World->DestroyActor(Character);
    return Report;
}

namespace PartyPracticeBridge
{
// The native producer already updates ability and charge data on authority.
// These reviewed callbacks only broadcast the current arrays to the local HUD.
UEdGraphPin* AppendAbilityNotifications(Builder& G, UEdGraphPin* Exec, UEdGraphPin* PS)
{
    Exec = G.Chain(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("OnRep_AbilityLocalUIInfos"), PS));
    return G.Chain(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("OnRep_AbilityChargesInfos"), PS));
}

UK2Node_VariableSet* ActiveSetter(UBlueprint* BP, bool Active)
{
    UK2Node_VariableSet* Result = nullptr;
    for (const auto& Graph : BP->UbergraphPages) for (const auto& N : Graph->Nodes)
    {
        auto* Set = Cast<UK2Node_VariableSet>(N.Get());
        auto* Value = Set ? Set->FindPin(TEXT("BridgeActive")) : nullptr;
        if (!Value || !Value->LinkedTo.IsEmpty() || Value->DefaultValue != (Active ? TEXT("true") : TEXT("false"))) continue;
        if (Result) return nullptr;
        Result = Set;
    }
    return Result;
}

UK2Node_CallFunction* NextCall(UEdGraphPin* Exec, const TCHAR* Function)
{
    auto* Call = Exec && Exec->LinkedTo.Num() == 1 ? Cast<UK2Node_CallFunction>(Exec->LinkedTo[0]->GetOwningNode()) : nullptr;
    return Call && Call->FunctionReference.GetMemberName() == Function ? Call : nullptr;
}

bool AbilityUIContract(UBlueprint* BP)
{
    if (!GraphContract(BP, false, true)) return false;
    auto* Active = ActiveSetter(BP, true); auto* Inactive = ActiveSetter(BP, false);
    auto* Timer = Active ? NextCall(Active->GetThenPin(), TEXT("K2_SetTimerDelegate")) : nullptr;
    auto* Clear = Inactive ? NextCall(Inactive->GetThenPin(), TEXT("K2_ClearAndInvalidateTimerHandle")) : nullptr;
    auto* Time = Timer ? Timer->FindPin(TEXT("Time")) : nullptr;
    auto* Loop = Timer ? Timer->FindPin(TEXT("bLooping")) : nullptr;
    auto* Delegate = Timer ? Timer->FindPin(TEXT("Delegate")) : nullptr;
    auto* Event = Delegate && Delegate->LinkedTo.Num() == 1 ? Cast<UK2Node_CustomEvent>(Delegate->LinkedTo[0]->GetOwningNode()) : nullptr;
    if (!Time || !Time->LinkedTo.IsEmpty() || !FMath::IsNearlyEqual(FCString::Atof(*Time->DefaultValue), 0.1f)
        || !Loop || !Loop->LinkedTo.IsEmpty() || Loop->DefaultValue != TEXT("true")
        || !Event || Event->CustomFunctionName != PracticeBridge::UIName || !Clear) return false;
    auto* Save = Timer->GetThenPin()->LinkedTo.Num() == 1 ? Cast<UK2Node_VariableSet>(Timer->GetThenPin()->LinkedTo[0]->GetOwningNode()) : nullptr;
    auto* SavePin = Save ? Save->FindPin(TEXT("AbilityTimer")) : nullptr;
    auto* Handle = Clear->FindPin(TEXT("Handle"));
    if (!SavePin || SavePin->LinkedTo.Num() != 1 || SavePin->LinkedTo[0] != Timer->GetReturnValuePin()
        || !Handle || Handle->LinkedTo.Num() != 1 || Handle->LinkedTo[0]->PinName != TEXT("AbilityTimer")
        || !NextCall(Save->GetThenPin(), TEXT("SetActorTickEnabled"))
        || !NextCall(Clear->GetThenPin(), TEXT("SetActorTickEnabled"))) return false;
    // Walk the live callback success path. The first inactive gate just skips;
    // every admission/ownership failure after it stops the helper and timer.
    auto* Exec = Event->FindPin(UEdGraphSchema_K2::PN_Then);
    TArray<FName> Calls; int32 Guards = 0; int32 Hops = 0;
    while (Exec && Exec->LinkedTo.Num() == 1 && ++Hops < 40)
    {
        auto* Node = Exec->LinkedTo[0]->GetOwningNode();
        if (auto* Branch = Cast<UK2Node_IfThenElse>(Node))
        {
            if (Guards++ == 0)
            {
                auto* Condition = Branch->GetConditionPin();
                if (!Branch->GetElsePin()->LinkedTo.IsEmpty() || Condition->LinkedTo.Num() != 1
                    || Condition->LinkedTo[0]->PinName != TEXT("BridgeActive")) return false;
            }
            else if (!NextCall(Branch->GetElsePin(), PracticeBridge::StopName)) return false;
            Exec = Branch->GetThenPin();
        }
        else if (auto* Call = Cast<UK2Node_CallFunction>(Node))
        {
            Calls.Add(Call->FunctionReference.GetMemberName()); Exec = Call->GetThenPin();
        }
        else return false; // No property writes or other work in the UI path.
    }
    const TArray<FName> Expected = {TEXT("GetCurrentLevelName"), TEXT("OnRep_AbilityLocalUIInfos"), TEXT("OnRep_AbilityChargesInfos")};
    return Hops < 40 && Guards == 15 && Calls == Expected && Exec && Exec->LinkedTo.IsEmpty();
}

bool CompiledAbilityNotificationControl(UWorld* World)
{
    auto* Package = CreatePackage(*FString::Printf(TEXT("/Temp/OSPlusPartyAbilityUI_%s"), *FGuid::NewGuid().ToString(EGuidFormats::Digits)));
    Package->SetFlags(RF_Transient);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("NotifyFixture"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebugAuthoring"));
    if (!BP) return false;
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("NotificationFixture"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Event = PracticeBridge::Event(Graph, TEXT("Notify"), 0);
    Event->CreateUserDefinedPin(TEXT("State"), PracticeBridge::ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP, Graph}; AppendAbilityNotifications(G, Event->FindPin(UEdGraphSchema_K2::PN_Then), Event->FindPin(TEXT("State")));
    if (!G.OK) return false;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return false;
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Listener = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    auto* PS = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    bool Passed = false;
    if (Listener && PS)
    {
        auto* Notify = Listener->FindFunction(TEXT("Notify")); FStructOnScope Params(Notify);
        auto* Field = FindFProperty<FObjectPropertyBase>(Notify, TEXT("State"));
        if (Field)
        {
            Field->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), PS);
            Listener->ProcessEvent(Notify, Params.GetStructMemory());
            Passed = PS->DebugLocalUICount == 1 && PS->DebugChargesCount == 1;
        }
    }
    if (Listener) World->DestroyActor(Listener);
    if (PS) World->DestroyActor(PS);
    return Passed;
}
}

FString UOSPlusDebugAuthoringLibrary::UpgradePartyPracticeAbilityUI()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PartyPracticeBridge::PartyObjectPath);
    if (!BP || !BP->GeneratedClass || BP->ParentClass != AActor::StaticClass()) return TEXT("ERROR: Saved party bridge unavailable");
    if (PartyPracticeBridge::AbilityUIContract(BP)) return TestPartyPracticeAbilityUI();
    if (!PartyPracticeBridge::GraphContract(BP) || FindFProperty<FProperty>(BP->GeneratedClass, TEXT("AbilityTimer"))
        || BP->GeneratedClass->FindFunctionByName(PracticeBridge::UIName))
        return TEXT("ERROR: Existing party movement contract differs; no changes made");
    auto* Active = PartyPracticeBridge::ActiveSetter(BP, true); auto* Inactive = PartyPracticeBridge::ActiveSetter(BP, false);
    if (!Active || !Inactive || Active->GetGraph() != Inactive->GetGraph()
        || !PartyPracticeBridge::NextCall(Active->GetThenPin(), TEXT("SetActorTickEnabled"))
        || !PartyPracticeBridge::NextCall(Inactive->GetThenPin(), TEXT("SetActorTickEnabled")))
        return TEXT("ERROR: Existing configure/stop insertion points differ; no changes made");
    for (const TCHAR* Name : {TEXT("OnRep_AbilityLocalUIInfos"), TEXT("OnRep_AbilityChargesInfos")})
    {
        auto* Function = APMPlayerState::StaticClass()->FindFunctionByName(Name);
        if (!Function || Function->ParmsSize || Function->HasAnyFunctionFlags(FUNC_BlueprintPure))
            return TEXT("ERROR: Native UI notifier signatures unavailable");
    }
    auto* ConfigureNext = Active->GetThenPin()->LinkedTo[0]; auto* StopNext = Inactive->GetThenPin()->LinkedTo[0];
    auto* Graph = Active->GetGraph(); BP->Modify(); Graph->Modify();
    FEdGraphPinType HandleType; HandleType.PinCategory = UEdGraphSchema_K2::PC_Struct; HandleType.PinSubCategoryObject = FTimerHandle::StaticStruct();
    if (!PracticeBridge::AddVariable(BP, TEXT("AbilityTimer"), HandleType)) return TEXT("ERROR: Could not add transient ability timer");
    auto* UI = PracticeBridge::Event(Graph, PracticeBridge::UIName, 3500);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    PartyPracticeBridge::Builder G{BP, Graph}; G.Y = 3500; G.NextX = 300;
    G.Self = G.NewNode<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Exec = G.Guard(UI->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("BridgeActive")), false);
    auto* PC = G.Get(TEXT("ConfiguredController")); auto* Driver = G.Get(TEXT("ConfiguredNetDriver"));
    Exec = PartyPracticeBridge::HostContext(G, Exec, PC, Driver);
    UEdGraphPin* PS = nullptr; Exec = PartyPracticeBridge::LocalState(G, Exec, PC, PS);
    PartyPracticeBridge::AppendAbilityNotifications(G, Exec, PS);
    G.Y = 3900; G.NextX = 300;
    auto* Timer = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("K2_SetTimerDelegate"));
    G.Link(UI->FindPin(UK2Node_Event::DelegateOutputName), Timer->FindPin(TEXT("Delegate")));
    Timer->FindPin(TEXT("Time"))->DefaultValue = TEXT("0.1"); Timer->FindPin(TEXT("bLooping"))->DefaultValue = TEXT("true");
    Active->GetThenPin()->BreakAllPinLinks();
    Exec = G.Set(G.Chain(Active->GetThenPin(), Timer), TEXT("AbilityTimer"), Timer->GetReturnValuePin()); G.Link(Exec, ConfigureNext);
    G.Y = 4300; G.NextX = 300;
    auto* Clear = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("K2_ClearAndInvalidateTimerHandle"));
    G.Link(G.Get(TEXT("AbilityTimer")), Clear->FindPin(TEXT("Handle")));
    Inactive->GetThenPin()->BreakAllPinLinks(); G.Link(G.Chain(Inactive->GetThenPin(), Clear), StopNext);
    if (!G.OK || !PartyPracticeBridge::AbilityUIContract(BP)) return TEXT("ERROR: Party ability UI wiring validation failed; asset unsaved");
    BP->BlueprintDescription = TEXT("DEV ONLY. Admitted local listen-host Practice movement and authority-local ability UI notifications. Exact twelve persistent wrappers. Existing Configure(Controller,AdmittedNetDriver) starts movement and a 0.1s notifier; callback reacquires current controller/local PlayerState and calls only native OnRep_AbilityLocalUIInfos/OnRep_AbilityChargesInfos. No cooldown/gameplay writes, replication, guest notification or retained pawn. Stop/EndPlay clears the timer. Lua owns current world-driver admission and calls Stop on loss/travel.");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return TEXT("ERROR: Party ability UI compile failed; asset unsaved");
    const FString Controls = TestPartyPracticeAbilityUI();
    if (!Controls.StartsWith(TEXT("PASS"))) return TEXT("ERROR: Party ability UI controls: ") + Controls;
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: Party ability UI save failed");
    return TEXT("UPGRADED: authority-local ability HUD notification timer added to admitted party bridge. ") + Controls;
}

FString UOSPlusDebugAuthoringLibrary::TestPartyPracticeAbilityUI()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PartyPracticeBridge::PartyObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || !World) return TEXT("ERROR: Party ability UI bridge/editor world missing");
    auto* UI = BP->GeneratedClass->FindFunctionByName(PracticeBridge::UIName);
    auto* Stop = BP->GeneratedClass->FindFunctionByName(PracticeBridge::StopName);
    auto* End = BP->GeneratedClass->FindFunctionByName(TEXT("ReceiveEndPlay"));
    auto* TimerProperty = FindFProperty<FStructProperty>(BP->GeneratedClass, TEXT("AbilityTimer"));
    auto* Active = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("BridgeActive"));
    if (!UI || !Stop || !End || !Active || !TimerProperty || TimerProperty->Struct != FTimerHandle::StaticStruct()
        || !TimerProperty->HasAnyPropertyFlags(CPF_Transient) || UI->ParmsSize || UI->HasAnyFunctionFlags(FUNC_Net))
        return TEXT("ERROR: Party ability UI signature mismatch");
    const bool Graph = PartyPracticeBridge::AbilityUIContract(BP);
    const bool BaseControls = TestPartyPracticeBridge().StartsWith(TEXT("PASS"));
    TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) return TEXT("ERROR: Party ability UI transient actor unavailable");
    auto* StoredTimer = TimerProperty->ContainerPtrToValuePtr<FTimerHandle>(Actor);
    const bool DefaultTimer = !StoredTimer->IsValid() && !TimerProperty->ContainerPtrToValuePtr<FTimerHandle>(BP->GeneratedClass->GetDefaultObject())->IsValid();
    Actor->ProcessEvent(UI, nullptr);
    const bool InactiveSkip = !Active->GetPropertyValue_InContainer(Actor) && !StoredTimer->IsValid();
    auto SeedTimer = [&]() {
        FTimerDelegate Delegate; Delegate.BindUFunction(Actor, PracticeBridge::UIName);
        World->GetTimerManager().SetTimer(*StoredTimer, Delegate, 0.1f, true);
        Active->SetPropertyValue_InContainer(Actor, true); return *StoredTimer;
    };
    auto Handle = SeedTimer(); const bool TimerSeeded = World->GetTimerManager().TimerExists(Handle);
    Actor->ProcessEvent(Stop, nullptr); Actor->ProcessEvent(Stop, nullptr);
    const bool StopClears = !StoredTimer->IsValid() && !World->GetTimerManager().TimerExists(Handle) && !Active->GetPropertyValue_InContainer(Actor);
    Handle = SeedTimer(); Actor->ProcessEvent(UI, nullptr);
    const bool LostContextStops = !StoredTimer->IsValid() && !World->GetTimerManager().TimerExists(Handle) && !Active->GetPropertyValue_InContainer(Actor);
    Handle = SeedTimer(); FStructOnScope EndParams(End); Actor->ProcessEvent(End, EndParams.GetStructMemory());
    const bool EndClears = !StoredTimer->IsValid() && !World->GetTimerManager().TimerExists(Handle) && !Active->GetPropertyValue_InContainer(Actor);
    World->GetTimerManager().ClearTimer(*StoredTimer); World->DestroyActor(Actor);
    const bool Notifiers = PartyPracticeBridge::CompiledAbilityNotificationControl(World);
    const bool Passed = Graph && BaseControls && DefaultTimer && InactiveSkip && TimerSeeded && StopClears && LostContextStops && EndClears && Notifiers;
    return FString::Printf(TEXT("%s: Party ability UI graph=%d existing_movement=%d default_timer=%d inactive_skip=%d timer_seeded=%d repeat_stop=%d lost_context_stops=%d endplay_clears=%d compiled_notifiers=%d. One 0.1s timer; guarded current local authority PlayerState reacquired each callback; two native UI broadcasts only; twelve-map admission. Editor controls passed independently of live HUD acceptance."),
        Passed ? TEXT("PASS") : TEXT("FAIL"), Graph, BaseControls, DefaultTimer, InactiveSkip, TimerSeeded, StopClears, LostContextStops, EndClears, Notifiers);
}
