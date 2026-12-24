#include "OSPlusDebugAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "K2Node_CallFunction.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetStringLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/PackageName.h"
#include "Net/UnrealNetwork.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

namespace PracticeControlsAuthoring
{
constexpr const TCHAR* ControlsPackage = TEXT("/Game/Mods/OSPlusDebugPartyPracticeBridge/BP_PracticeControls");
constexpr const TCHAR* ControlsObject = TEXT("/Game/Mods/OSPlusDebugPartyPracticeBridge/BP_PracticeControls.BP_PracticeControls");
constexpr const TCHAR* RequestName = TEXT("OSPlus_ServerRequest");
constexpr const TCHAR* RequestGraph = TEXT("PracticeControlsMailbox");

struct Field
{
    const TCHAR* Name;
    FName Category;
    bool Replicated;
};

const TArray<Field>& Fields()
{
    static const TArray<Field> Values = {
        {TEXT("Epoch"), UEdGraphSchema_K2::PC_String, true},
        {TEXT("ReplySequence"), UEdGraphSchema_K2::PC_Int, true},
        {TEXT("ReplyCode"), UEdGraphSchema_K2::PC_Int, true},
        {TEXT("TravelSerial"), UEdGraphSchema_K2::PC_Int, true},
        {TEXT("TravelMap"), UEdGraphSchema_K2::PC_String, true},
        {TEXT("TravelStage"), UEdGraphSchema_K2::PC_Int, true},
        {TEXT("PendingEpoch"), UEdGraphSchema_K2::PC_String, false},
        {TEXT("PendingSequence"), UEdGraphSchema_K2::PC_Int, false},
        {TEXT("PendingKind"), UEdGraphSchema_K2::PC_Int, false},
        {TEXT("PendingId"), UEdGraphSchema_K2::PC_String, false},
        {TEXT("PendingEnabled"), UEdGraphSchema_K2::PC_Boolean, false},
        {TEXT("RequestPending"), UEdGraphSchema_K2::PC_Boolean, false},
    };
    return Values;
}

FEdGraphPinType PinType(FName Category)
{
    FEdGraphPinType Type;
    Type.PinCategory = Category;
    return Type;
}

bool AddFields(UBlueprint* BP)
{
    for (const auto& Definition : Fields())
    {
        const FString Default = Definition.Category == UEdGraphSchema_K2::PC_Int ? TEXT("0")
            : Definition.Category == UEdGraphSchema_K2::PC_Boolean ? TEXT("false") : TEXT("");
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Definition.Name, PinType(Definition.Category), Default)) return false;
        auto& Variable = BP->NewVariables.Last();
        Variable.PropertyFlags |= CPF_Transient;
        if (Definition.Replicated)
        {
            Variable.PropertyFlags |= CPF_Net;
            Variable.ReplicationCondition = COND_OwnerOnly;
        }
    }
    return true;
}

struct MailboxGraph
{
    UBlueprint* BP;
    UEdGraph* Graph;
    bool OK = true;
    int32 X = 280;

    void Link(UEdGraphPin* Out, UEdGraphPin* In)
    {
        OK &= Out && In && GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Out, In);
    }
    template<class T> T* Node()
    {
        FGraphNodeCreator<T> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        Result->NodePosX = X;
        X += 260;
        Creator.Finalize();
        return Result;
    }
    UK2Node_CallFunction* Call(UClass* Owner, const TCHAR* Name)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
        auto* Result = Creator.CreateNode();
        auto* Function = Owner->FindFunctionByName(Name);
        if (Function) Result->SetFromFunction(Function); else OK = false;
        Result->NodePosX = X;
        Result->NodePosY = 160;
        X += 260;
        Creator.Finalize();
        return Result;
    }
    UEdGraphPin* Get(const TCHAR* Name)
    {
        auto* Result = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(
            FVector2D(X, 160), Graph, Name, BP->SkeletonGeneratedClass);
        X += 260;
        return Result->GetValuePin();
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, bool Expected = true)
    {
        auto* Branch = Node<UK2Node_IfThenElse>();
        Link(Exec, Branch->GetExecPin());
        Link(Condition, Branch->GetConditionPin());
        return Expected ? Branch->GetThenPin() : Branch->GetElsePin();
    }
    UEdGraphPin* Compare(UEdGraphPin* Value, const TCHAR* Function, const TCHAR* Bound)
    {
        auto* CompareNode = Call(UKismetMathLibrary::StaticClass(), Function);
        Link(Value, CompareNode->FindPin(TEXT("A")));
        auto* BoundPin = CompareNode->FindPin(TEXT("B"));
        if (BoundPin) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*BoundPin, Bound); else OK = false;
        return CompareNode->GetReturnValuePin();
    }
    UEdGraphPin* Length(UEdGraphPin* Value)
    {
        auto* Len = Call(UKismetStringLibrary::StaticClass(), TEXT("Len"));
        Link(Value, Len->FindPin(TEXT("S")));
        return Len->GetReturnValuePin();
    }
    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr)
    {
        auto* Result = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(
            FVector2D(X, 0), Graph, Name, BP->SkeletonGeneratedClass);
        X += 260;
        Link(Exec, Result->GetExecPin());
        if (Value) Link(Value, Result->FindPin(Name));
        else GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*Result->FindPin(Name), TEXT("true"));
        return Result->GetThenPin();
    }
};

bool BuildMailbox(UBlueprint* BP)
{
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, RequestGraph, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    FGraphNodeCreator<UK2Node_CustomEvent> Creator(*Graph);
    auto* Event = Creator.CreateNode();
    Event->CustomFunctionName = RequestName;
    Event->FunctionFlags = FUNC_Net | FUNC_NetServer | FUNC_NetReliable | FUNC_BlueprintCallable | FUNC_Public;
    Creator.Finalize();
    Event->CreateUserDefinedPin(TEXT("Epoch"), PinType(UEdGraphSchema_K2::PC_String), EGPD_Output);
    Event->CreateUserDefinedPin(TEXT("Sequence"), PinType(UEdGraphSchema_K2::PC_Int), EGPD_Output);
    Event->CreateUserDefinedPin(TEXT("Kind"), PinType(UEdGraphSchema_K2::PC_Int), EGPD_Output);
    Event->CreateUserDefinedPin(TEXT("Id"), PinType(UEdGraphSchema_K2::PC_String), EGPD_Output);
    Event->CreateUserDefinedPin(TEXT("Enabled"), PinType(UEdGraphSchema_K2::PC_Boolean), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);

    MailboxGraph G{BP, Graph};
    auto* Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Authority = G.Call(AActor::StaticClass(), TEXT("HasAuthority"));
    G.Link(Self, Authority->FindPin(UEdGraphSchema_K2::PN_Self));
    auto* Exec = G.Guard(Event->FindPin(UEdGraphSchema_K2::PN_Then), Authority->GetReturnValuePin());
    auto* Owner = G.Call(AActor::StaticClass(), TEXT("GetOwner"));
    G.Link(Self, Owner->FindPin(UEdGraphSchema_K2::PN_Self));
    FGraphNodeCreator<UK2Node_DynamicCast> CastCreator(*Graph);
    auto* Controller = CastCreator.CreateNode();
    Controller->TargetType = APlayerController::StaticClass();
    Controller->NodePosX = G.X;
    G.X += 260;
    CastCreator.Finalize();
    Controller->SetPurity(true);
    G.Link(Owner->GetReturnValuePin(), Controller->GetCastSourcePin());
    auto* OwnerValid = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
    G.Link(Controller->GetCastResultPin(), OwnerValid->FindPin(TEXT("Object")));
    Exec = G.Guard(Exec, OwnerValid->GetReturnValuePin());
    // A second reliable message cannot overwrite an unconsumed first message.
    // Domain kinds, identity, epoch, ordering and catalog are validated by Lua.
    Exec = G.Guard(Exec, G.Get(TEXT("RequestPending")), false);
    Exec = G.Guard(Exec, G.Compare(G.Length(Event->FindPin(TEXT("Epoch"))), TEXT("Greater_IntInt"), TEXT("0")));
    Exec = G.Guard(Exec, G.Compare(G.Length(Event->FindPin(TEXT("Epoch"))), TEXT("LessEqual_IntInt"), TEXT("128")));
    Exec = G.Guard(Exec, G.Compare(G.Length(Event->FindPin(TEXT("Id"))), TEXT("LessEqual_IntInt"), TEXT("512")));
    Exec = G.Guard(Exec, G.Compare(Event->FindPin(TEXT("Sequence")), TEXT("Greater_IntInt"), TEXT("0")));
    Exec = G.Set(Exec, TEXT("PendingEpoch"), Event->FindPin(TEXT("Epoch")));
    Exec = G.Set(Exec, TEXT("PendingSequence"), Event->FindPin(TEXT("Sequence")));
    Exec = G.Set(Exec, TEXT("PendingKind"), Event->FindPin(TEXT("Kind")));
    Exec = G.Set(Exec, TEXT("PendingId"), Event->FindPin(TEXT("Id")));
    Exec = G.Set(Exec, TEXT("PendingEnabled"), Event->FindPin(TEXT("Enabled")));
    G.Set(Exec, TEXT("RequestPending")); // Publish only after all payload fields.
    return G.OK;
}

bool FieldContract(UBlueprint* BP)
{
    if (!BP || !BP->GeneratedClass || BP->ParentClass != AActor::StaticClass() || BP->NewVariables.Num() != Fields().Num()) return false;
    int32 Replicated = 0;
    for (const auto& Definition : Fields())
    {
        auto* Property = FindFProperty<FProperty>(BP->GeneratedClass, Definition.Name);
        if (!Property || !Property->HasAllPropertyFlags(CPF_Transient)
            || Property->HasAnyPropertyFlags(CPF_Net) != Definition.Replicated
            || Property->HasAnyPropertyFlags(CPF_RepNotify)) return false;
        if ((Definition.Category == UEdGraphSchema_K2::PC_String && !CastField<FStrProperty>(Property))
            || (Definition.Category == UEdGraphSchema_K2::PC_Int && !CastField<FIntProperty>(Property))
            || (Definition.Category == UEdGraphSchema_K2::PC_Boolean && !CastField<FBoolProperty>(Property))) return false;
        const auto* Variable = BP->NewVariables.FindByPredicate([&](const FBPVariableDescription& Value) { return Value.VarName == Definition.Name; });
        if (!Variable || (Definition.Replicated && Variable->ReplicationCondition != COND_OwnerOnly)) return false;
        Replicated += Definition.Replicated ? 1 : 0;
    }
    return Replicated == 6;
}

bool RPCContract(UBlueprint* BP)
{
    auto* Request = BP && BP->GeneratedClass ? BP->GeneratedClass->FindFunctionByName(RequestName) : nullptr;
    if (!Request || !Request->HasAllFunctionFlags(FUNC_Net | FUNC_NetServer | FUNC_NetReliable | FUNC_BlueprintCallable)
        || Request->HasAnyFunctionFlags(FUNC_Native | FUNC_NetClient | FUNC_NetMulticast | FUNC_NetValidate)
        || Request->NumParms != 5) return false;
    const TCHAR* Names[] = {TEXT("Epoch"), TEXT("Sequence"), TEXT("Kind"), TEXT("Id"), TEXT("Enabled")};
    for (int32 Index = 0; Index < 5; ++Index)
    {
        auto* Property = FindFProperty<FProperty>(Request, Names[Index]);
        if (!Property || !Property->HasAllPropertyFlags(CPF_Parm)
            || Property->HasAnyPropertyFlags(CPF_OutParm | CPF_ReturnParm | CPF_ReferenceParm)) return false;
        if ((Index == 0 || Index == 3) ? !CastField<FStrProperty>(Property)
            : Index == 4 ? !CastField<FBoolProperty>(Property) : !CastField<FIntProperty>(Property)) return false;
    }
    return true;
}

bool EngineOnlyGraph(UBlueprint* BP)
{
    auto InvalidNode = [](UEdGraphNode* Node, const TCHAR* Reason)
    {
        UE_LOG(LogTemp, Warning, TEXT("PracticeControls contract: %s at %s (%s)"), Reason,
            *Node->GetPathName(), *Node->GetClass()->GetName());
        return false;
    };
    TArray<UEdGraph*> Graphs;
    BP->GetAllGraphs(Graphs);
    int32 MailboxEvents = 0, Setters = 0, Guards = 0;
    TSet<FName> SetNames;
    for (auto* Graph : Graphs)
    {
        for (UEdGraphNode* Node : Graph->Nodes)
        {
            if (auto* Event = Cast<UK2Node_CustomEvent>(Node))
            {
                if (Event->CustomFunctionName != RequestName) return InvalidNode(Node, TEXT("unexpected event"));
                ++MailboxEvents;
            }
            else if (auto* Call = Cast<UK2Node_CallFunction>(Node))
            {
                auto* Function = Call->GetTargetFunction();
                if (!Function || Function->GetOutermost()->GetName() != TEXT("/Script/Engine")) return InvalidNode(Node, TEXT("non-engine call"));
                const FName Name = Function->GetFName();
                if (Name != TEXT("HasAuthority") && Name != TEXT("GetOwner") && Name != TEXT("IsValid")
                    && Name != TEXT("Len") && Name != TEXT("Greater_IntInt") && Name != TEXT("LessEqual_IntInt")) return InvalidNode(Node, *FString::Printf(TEXT("unexpected call %s"), *Name.ToString()));
            }
            else if (auto* Set = Cast<UK2Node_VariableSet>(Node))
            {
                const FName Name = Set->VariableReference.GetMemberName();
                if (!Name.ToString().StartsWith(TEXT("Pending")) && Name != TEXT("RequestPending")) return InvalidNode(Node, TEXT("unexpected write"));
                SetNames.Add(Name);
                ++Setters;
            }
            else if (auto* Get = Cast<UK2Node_VariableGet>(Node))
            {
                if (Get->VariableReference.GetMemberName() != TEXT("RequestPending")) return InvalidNode(Node, TEXT("unexpected read"));
            }
            else if (auto* CastNode = Cast<UK2Node_DynamicCast>(Node))
            {
                if (CastNode->TargetType != APlayerController::StaticClass()) return InvalidNode(Node, TEXT("unexpected cast"));
            }
            else if (auto* ConstructionEntry = Cast<UK2Node_FunctionEntry>(Node))
            {
                // CreateBlueprint supplies an empty stock construction graph.
                // It must stay empty; the mailbox has no construction behavior.
                auto* Then = ConstructionEntry->FindPin(UEdGraphSchema_K2::PN_Then);
                if (Graph->GetFName() != TEXT("UserConstructionScript") || !Then || !Then->LinkedTo.IsEmpty()) return InvalidNode(Node, TEXT("nonempty construction"));
            }
            else if (Cast<UK2Node_IfThenElse>(Node)) ++Guards;
            else if (!Cast<UK2Node_Self>(Node)) return InvalidNode(Node, TEXT("unexpected node"));
        }
    }
    const bool Counts = MailboxEvents == 1 && Setters == 6 && SetNames.Num() == 6 && Guards == 7;
    if (!Counts) UE_LOG(LogTemp, Warning, TEXT("PracticeControls contract: events=%d setters=%d names=%d guards=%d"), MailboxEvents, Setters, SetNames.Num(), Guards);
    return Counts;
}

bool DefaultsContract(UBlueprint* BP)
{
    auto* DefaultActor = BP && BP->GeneratedClass ? Cast<AActor>(BP->GeneratedClass->GetDefaultObject()) : nullptr;
    return DefaultActor && DefaultActor->GetIsReplicated() && DefaultActor->bOnlyRelevantToOwner
        && !DefaultActor->bAlwaysRelevant && !DefaultActor->bNetUseOwnerRelevancy
        && !DefaultActor->IsReplicatingMovement() && !DefaultActor->GetActorEnableCollision()
        && !DefaultActor->PrimaryActorTick.bCanEverTick && !DefaultActor->PrimaryActorTick.bStartWithTickEnabled
        && !DefaultActor->GetRootComponent() && DefaultActor->GetOwner() == nullptr;
}

bool RunMailboxControls(UBlueprint* BP, UWorld* World, bool& Overflow, bool& Bounds, bool& OwnerGuard, bool& ReplyPreserved)
{
    auto* Request = BP->GeneratedClass->FindFunctionByName(RequestName);
    auto* Pending = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("RequestPending"));
    auto* PendingSequence = FindFProperty<FIntProperty>(BP->GeneratedClass, TEXT("PendingSequence"));
    auto* PendingKind = FindFProperty<FIntProperty>(BP->GeneratedClass, TEXT("PendingKind"));
    auto* PendingEpoch = FindFProperty<FStrProperty>(BP->GeneratedClass, TEXT("PendingEpoch"));
    auto* PendingId = FindFProperty<FStrProperty>(BP->GeneratedClass, TEXT("PendingId"));
    auto* PendingEnabled = FindFProperty<FBoolProperty>(BP->GeneratedClass, TEXT("PendingEnabled"));
    auto* ReplySequence = FindFProperty<FIntProperty>(BP->GeneratedClass, TEXT("ReplySequence"));
    auto* ReplyCode = FindFProperty<FIntProperty>(BP->GeneratedClass, TEXT("ReplyCode"));
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Controller = World->SpawnActor<APlayerController>(APlayerController::StaticClass(), Spawn);
    Spawn.Owner = Controller;
    auto* Mailbox = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Controller || !Mailbox)
    {
        if (Mailbox) World->DestroyActor(Mailbox);
        if (Controller) World->DestroyActor(Controller);
        return false;
    }
    auto Invoke = [&](const FString& Epoch, int32 Sequence, int32 Kind, const FString& Id, bool Enabled)
    {
        FStructOnScope Data(Request);
        auto* Buffer = Data.GetStructMemory();
        FindFProperty<FStrProperty>(Request, TEXT("Epoch"))->SetPropertyValue_InContainer(Buffer, Epoch);
        FindFProperty<FIntProperty>(Request, TEXT("Sequence"))->SetPropertyValue_InContainer(Buffer, Sequence);
        FindFProperty<FIntProperty>(Request, TEXT("Kind"))->SetPropertyValue_InContainer(Buffer, Kind);
        FindFProperty<FStrProperty>(Request, TEXT("Id"))->SetPropertyValue_InContainer(Buffer, Id);
        FindFProperty<FBoolProperty>(Request, TEXT("Enabled"))->SetPropertyValue_InContainer(Buffer, Enabled);
        Mailbox->ProcessEvent(Request, Buffer);
    };
    auto MatchesFirst = [&]()
    {
        return Pending->GetPropertyValue_InContainer(Mailbox)
            && PendingSequence->GetPropertyValue_InContainer(Mailbox) == 1
            && PendingKind->GetPropertyValue_InContainer(Mailbox) == 2
            && PendingEpoch->GetPropertyValue_InContainer(Mailbox) == TEXT("fixture-epoch")
            && PendingId->GetPropertyValue_InContainer(Mailbox) == TEXT("fixture-item")
            && PendingEnabled->GetPropertyValue_InContainer(Mailbox);
    };
    ReplySequence->SetPropertyValue_InContainer(Mailbox, 17);
    ReplyCode->SetPropertyValue_InContainer(Mailbox, -4);
    Invoke(TEXT("fixture-epoch"), 1, 2, TEXT("fixture-item"), true);
    const bool First = MatchesFirst();
    Invoke(TEXT("other-epoch"), 2, 3, TEXT("other-item"), false);
    Overflow = MatchesFirst();
    Pending->SetPropertyValue_InContainer(Mailbox, false); // Host Lua consumption.
    Invoke(TEXT("fixture-epoch"), 2, 90, TEXT(""), false);
    const bool Rearmed = Pending->GetPropertyValue_InContainer(Mailbox)
        && PendingSequence->GetPropertyValue_InContainer(Mailbox) == 2
        && PendingKind->GetPropertyValue_InContainer(Mailbox) == 90
        && PendingId->GetPropertyValue_InContainer(Mailbox).IsEmpty()
        && !PendingEnabled->GetPropertyValue_InContainer(Mailbox);
    Bounds = true;
    auto Rejected = [&](const FString& Epoch, int32 Sequence, const FString& Id)
    {
        Pending->SetPropertyValue_InContainer(Mailbox, false);
        Invoke(Epoch, Sequence, 1, Id, false);
        return !Pending->GetPropertyValue_InContainer(Mailbox)
            && PendingSequence->GetPropertyValue_InContainer(Mailbox) == 2;
    };
    Bounds &= Rejected(TEXT(""), 3, TEXT("item"));
    Bounds &= Rejected(FString::ChrN(129, TEXT('e')), 3, TEXT("item"));
    Bounds &= Rejected(TEXT("epoch"), 3, FString::ChrN(513, TEXT('i')));
    Bounds &= Rejected(TEXT("epoch"), 0, TEXT("item"));
    Mailbox->SetOwner(nullptr);
    OwnerGuard = Rejected(TEXT("epoch"), 3, TEXT("item"));
    ReplyPreserved = ReplySequence->GetPropertyValue_InContainer(Mailbox) == 17
        && ReplyCode->GetPropertyValue_InContainer(Mailbox) == -4;
    World->DestroyActor(Mailbox);
    World->DestroyActor(Controller);
    return First && Rearmed;
}
}

FString UOSPlusDebugAuthoringLibrary::CreatePracticeControls()
{
    using namespace PracticeControlsAuthoring;
    if (FPackageName::DoesPackageExist(ControlsPackage) || FindObject<UObject>(nullptr, ControlsObject))
        return TEXT("ERROR: Practice controls already exist; use TestPracticeControls instead of overwriting");
    auto* Package = CreatePackage(ControlsPackage);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("BP_PracticeControls"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP) return TEXT("ERROR: Practice controls Blueprint creation failed");
    // The actor template adds placeholder BeginPlay/Tick/Overlap events. This
    // inert mailbox owns only its explicit request event, so remove that graph.
    const auto TemplateGraphs = BP->UbergraphPages;
    for (const auto& Graph : TemplateGraphs)
        FBlueprintEditorUtils::RemoveGraph(BP, Graph.Get(), EGraphRemoveFlags::None);
    if (!AddFields(BP) || !BuildMailbox(BP))
        return TEXT("ERROR: Practice controls schema/graph construction failed; asset unsaved");
    BP->BlueprintDescription = TEXT("Private Practice owned command mailbox. Stock Engine.Actor only; host spawns one per Practice controller with owner assigned before replication. Reliable owner-to-server OSPlus_ServerRequest stores one pending bounded message without overwriting. Host Lua validates current world/session/controller, sequence and operation/catalog, consumes RequestPending and publishes replicated owner-only Epoch/ReplySequence/ReplyCode and TravelSerial/TravelMap/TravelStage. No gameplay, travel, tick, timers, collision or automatic spawn. No native plugin dependency.");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass)
        return TEXT("ERROR: Practice controls Blueprint compilation failed; asset unsaved");
    auto* DefaultActor = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    if (!DefaultActor) return TEXT("ERROR: Practice controls default actor unavailable");
    DefaultActor->SetReplicates(true);
    DefaultActor->bOnlyRelevantToOwner = true;
    DefaultActor->bAlwaysRelevant = false;
    DefaultActor->bNetUseOwnerRelevancy = false;
    DefaultActor->SetReplicateMovement(false);
    DefaultActor->SetActorEnableCollision(false);
    DefaultActor->PrimaryActorTick.bCanEverTick = false;
    DefaultActor->PrimaryActorTick.bStartWithTickEnabled = false;
    DefaultActor->NetUpdateFrequency = 10.0f;
    DefaultActor->MinNetUpdateFrequency = 2.0f;
    if (!FieldContract(BP) || !RPCContract(BP) || !EngineOnlyGraph(BP) || !DefaultsContract(BP))
        return FString::Printf(TEXT("ERROR: Practice controls compiled contract failed; fields=%d rpc=%d graph=%d defaults=%d root=%s; asset unsaved"),
            FieldContract(BP), RPCContract(BP), EngineOnlyGraph(BP), DefaultsContract(BP), *GetNameSafe(DefaultActor->GetRootComponent()));
    FAssetRegistryModule::AssetCreated(BP);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true))
        return TEXT("ERROR: Practice controls save failed");
    return TestPracticeControls();
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeControls()
{
    using namespace PracticeControlsAuthoring;
    auto* BP = LoadObject<UBlueprint>(nullptr, ControlsObject);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !World || !BP->GeneratedClass || BP->Status == BS_Error)
        return TEXT("ERROR: Practice controls/editor world unavailable");
    const bool FieldsPassed = FieldContract(BP);
    const bool RPCPassed = RPCContract(BP);
    const bool EngineOnly = EngineOnlyGraph(BP);
    const bool Defaults = DefaultsContract(BP);
    bool Overflow = false, Bounds = false, OwnerGuard = false, Replies = false;
    const bool Roundtrip = FieldsPassed && RPCPassed
        && RunMailboxControls(BP, World, Overflow, Bounds, OwnerGuard, Replies);
    const bool Passed = FieldsPassed && RPCPassed && EngineOnly && Defaults && Roundtrip
        && Overflow && Bounds && OwnerGuard && Replies;
    return FString::Printf(TEXT("%s: Practice controls fields=%d reliable_owner_server_rpc=%d engine_only_graph=%d replicated_inert_defaults=%d compiled_mailbox=%d pending_preserved=%d bounded_request=%d no_owner_rejected=%d replies_untouched=%d. Editor structural/local execution controls only; two-PC owner routing, replication and travel remain untested."),
        Passed ? TEXT("OK") : TEXT("ERROR"), FieldsPassed, RPCPassed, EngineOnly, Defaults, Roundtrip, Overflow, Bounds, OwnerGuard, Replies);
}
