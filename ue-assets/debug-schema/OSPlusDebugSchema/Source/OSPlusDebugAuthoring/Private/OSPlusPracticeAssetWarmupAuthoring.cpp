#include "OSPlusPracticeAssetWarmupAuthoringLibrary.h"

#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/Engine.h"
#include "Engine/DemoNetDriver.h"
#include "Curves/CurveFloat.h"
#include "Engine/LatentActionManager.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/WorldSettings.h"
#include "K2Node_CallArrayFunction.h"
#include "K2Node_CallFunction.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_Event.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetArrayLibrary.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetStringLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "PackageTools.h"
#include "UObject/SavePackage.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

// No native runtime class: this authors a stock Actor containing Engine nodes.
// One immutable scope per actor. Lua owns scope admission, deadlines and actor
// replacement; the BP owns soft references, its latent action and hard refs.
// While a load is pending, stock AActor::Tick advances its latent continuation
// even in a paused world. An empty Tick override preserves the compiler-owned
// can-tick flag; it performs no asset, gameplay or Lua per-frame work.
namespace PracticeAssetWarmup
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugPracticeAssets/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugPracticeAssets/ModActor.ModActor");
constexpr int32 MaxPaths = 4096;

FEdGraphPinType Type(FName Category, UObject* Subtype = nullptr, bool Array = false)
{
    FEdGraphPinType T; T.PinCategory = Category; T.PinSubCategoryObject = Subtype;
    if (Array) T.ContainerType = EPinContainerType::Array;
    return T;
}
FEdGraphPinType Bool() { return Type(UEdGraphSchema_K2::PC_Boolean); }
FEdGraphPinType Int() { return Type(UEdGraphSchema_K2::PC_Int); }
FEdGraphPinType String(bool Array = false) { return Type(UEdGraphSchema_K2::PC_String, nullptr, Array); }
FEdGraphPinType Object(UClass* Class = UObject::StaticClass(), bool Array = false) { return Type(UEdGraphSchema_K2::PC_Object, Class, Array); }

struct Builder
{
    UBlueprint* BP; UEdGraph* Graph; UEdGraphPin* Self = nullptr;
    bool OK = true; FString Error; int32 X = 0;
    UEdGraphPin* Pin(UEdGraphNode* N, FName Name)
    {
        auto* P = N ? N->FindPin(Name) : nullptr;
        if (!P) { OK = false; Error += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(N), *Name.ToString()); }
        return P;
    }
    void Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        if (!A || !B || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A, B))
        { OK = false; Error += FString::Printf(TEXT("Link %s.%s -> %s.%s; "), A ? *A->GetOwningNode()->GetName() : TEXT("null"), A ? *A->PinName.ToString() : TEXT("null"), B ? *B->GetOwningNode()->GetName() : TEXT("null"), B ? *B->PinName.ToString() : TEXT("null")); }
    }
    void Literal(UEdGraphNode* N, FName Name, const TCHAR* Value)
    {
        if (auto* P = Pin(N, Name)) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*P, Value);
    }
    template <class T> T* Node()
    {
        FGraphNodeCreator<T> C(*Graph); auto* N = C.CreateNode(); N->NodePosX = X; X += 240; C.Finalize(); return N;
    }
    UK2Node_CallFunction* Call(UClass* Class, const TCHAR* Name, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> C(*Graph); auto* N = C.CreateNode();
        auto* F = Class ? Class->FindFunctionByName(Name) : nullptr;
        if (F) N->SetFromFunction(F); else { OK = false; Error += FString::Printf(TEXT("No function %s.%s; "), *GetNameSafe(Class), Name); }
        N->NodePosX = X; X += 240; C.Finalize();
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self));
        if (auto* World = N->FindPin(TEXT("WorldContextObject"))) Link(Self, World);
        return N;
    }
    UK2Node_CallArrayFunction* Array(const TCHAR* Name, UEdGraphPin* Target)
    {
        FGraphNodeCreator<UK2Node_CallArrayFunction> C(*Graph); auto* N = C.CreateNode();
        N->SetFromFunction(UKismetArrayLibrary::StaticClass()->FindFunctionByName(Name)); C.Finalize();
        Link(Target, Pin(N, TEXT("TargetArray"))); return N;
    }
    UEdGraphPin* Get(const TCHAR* Name)
    {
        return GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X += 240, 200), Graph, Name, BP->SkeletonGeneratedClass)->GetValuePin();
    }
    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr, const TCHAR* Text = nullptr)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X += 240, 0), Graph, Name, BP->SkeletonGeneratedClass);
        Link(Exec, N->GetExecPin()); if (Value) Link(Value, Pin(N, Name)); if (Text) Literal(N, Name, Text); return N->GetThenPin();
    }
    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* N)
    { Link(Exec, N->GetExecPin()); return N->GetThenPin(); }
    UK2Node_IfThenElse* Branch(UEdGraphPin* Exec, UEdGraphPin* Test)
    {
        auto* N = Node<UK2Node_IfThenElse>(); Link(Exec, N->GetExecPin()); Link(Test, N->GetConditionPin()); return N;
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Test) { return Branch(Exec, Test)->GetThenPin(); }
    UEdGraphPin* Valid(UEdGraphPin* O)
    { auto* N = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(O, Pin(N, TEXT("Object"))); return N->GetReturnValuePin(); }
    UEdGraphPin* Unary(const TCHAR* Name, UEdGraphPin* A)
    { auto* N = Call(UKismetMathLibrary::StaticClass(), Name); Link(A, Pin(N, TEXT("A"))); return N->GetReturnValuePin(); }
    UEdGraphPin* Binary(const TCHAR* Name, UEdGraphPin* A, UEdGraphPin* B = nullptr, const TCHAR* Text = nullptr)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), Name); Link(A, Pin(N, TEXT("A")));
        if (B) Link(B, Pin(N, TEXT("B"))); if (Text) Literal(N, TEXT("B"), Text); return N->GetReturnValuePin();
    }
    UEdGraphPin* Length(UEdGraphPin* A) { return Array(TEXT("Array_Length"), A)->GetReturnValuePin(); }
    UEdGraphPin* Item(UEdGraphPin* A, UEdGraphPin* Index)
    {
        auto* N = Array(TEXT("Array_Get"), A); Link(Index, Pin(N, TEXT("Index"))); return Pin(N, TEXT("Item"));
    }
    UEdGraphPin* Same(UEdGraphPin* A, UEdGraphPin* B) { return Binary(TEXT("EqualEqual_ObjectObject"), A, B); }
    UEdGraphPin* Current(UEdGraphPin* Exec)
    {
        Exec = Guard(Exec, Get(TEXT("Active")));
        Exec = Guard(Exec, Binary(TEXT("EqualEqual_IntInt"), Get(TEXT("Epoch")), Get(TEXT("ConfiguredEpoch"))));
        Exec = Guard(Exec, Valid(Get(TEXT("ConfiguredOwner"))));
        return Guard(Exec, Same(Call(AActor::StaticClass(), TEXT("GetOwner"), Self)->GetReturnValuePin(), Get(TEXT("ConfiguredOwner"))));
    }
    UEdGraphPin* LatentTick(UEdGraphPin* Exec, bool Enabled)
    {
        auto* Tick = Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), Self);
        Literal(Tick, TEXT("bEnabled"), Enabled ? TEXT("true") : TEXT("false"));
        return Chain(Exec, Tick);
    }
    UEdGraphPin* Release(UEdGraphPin* Exec)
    {
        Exec = LatentTick(Exec, false);
        Exec = Set(Exec, TEXT("Active"), nullptr, TEXT("false")); Exec = Set(Exec, TEXT("Ready"), nullptr, TEXT("false"));
        Exec = Set(Exec, TEXT("InFlight"), nullptr, TEXT("false")); Exec = Set(Exec, TEXT("CurrentLoaded"));
        Exec = Chain(Exec, Array(TEXT("Array_Clear"), Get(TEXT("Retained"))));
        return Chain(Exec, Array(TEXT("Array_Clear"), Get(TEXT("RequestedPaths"))));
    }
    void Fail(UEdGraphPin* Exec, UEdGraphPin* FailedPath = nullptr)
    {
        Exec = Set(Exec, TEXT("Failed"), nullptr, TEXT("true"));
        Exec = Set(Exec, TEXT("FailedPath"), FailedPath ? FailedPath : Get(TEXT("PendingPath")));
        Release(Exec);
    }
    void Return(UEdGraphPin* Exec, bool Value)
    {
        FGraphNodeCreator<UK2Node_FunctionResult> C(*Graph); auto* N = C.CreateNode();
        N->FunctionReference.SetSelfMember(Graph->GetFName()); C.Finalize();
        if (!N->FindPin(UEdGraphSchema_K2::PN_ReturnValue)) N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, Bool(), EGPD_Input);
        Literal(N, UEdGraphSchema_K2::PN_ReturnValue, Value ? TEXT("true") : TEXT("false")); Link(Exec, Pin(N, UEdGraphSchema_K2::PN_Execute));
    }
};

UK2Node_CustomEvent* Event(UEdGraph* Graph, const TCHAR* Name)
{
    FGraphNodeCreator<UK2Node_CustomEvent> C(*Graph); auto* N = C.CreateNode(); N->CustomFunctionName = Name;
    N->FunctionFlags = FUNC_Public | FUNC_BlueprintCallable; C.Finalize(); return N;
}

bool AddState(UBlueprint* BP)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& T)
    {
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, T)) return false;
        BP->NewVariables.Last().PropertyFlags |= CPF_Transient; return true;
    };
    for (auto* Name : {TEXT("Configured"), TEXT("Started"), TEXT("Active"), TEXT("Ready"), TEXT("Failed"), TEXT("InFlight")}) if (!Add(Name, Bool())) return false;
    for (auto* Name : {TEXT("Epoch"), TEXT("ConfiguredEpoch"), TEXT("PendingEpoch"), TEXT("LoadedCount"), TEXT("RequestedCount")}) if (!Add(Name, Int())) return false;
    for (auto* Name : {TEXT("FailedPath"), TEXT("PendingPath")}) if (!Add(Name, String())) return false;
    return Add(TEXT("RequestedPaths"), String(true)) && Add(TEXT("Retained"), Object(UObject::StaticClass(), true))
        && Add(TEXT("CurrentLoaded"), Object()) && Add(TEXT("ConfiguredOwner"), Object(APlayerController::StaticClass()));
}

FString Build(UBlueprint* BP)
{
    // CreateBlueprint inserts editor convenience events into its first graph.
    // Replace only the unused Tick stub with an explicit no-op override below;
    // never discard connected behavior.
    for (UEdGraph* ExistingGraph : BP->UbergraphPages)
    {
        TArray<UK2Node_Event*> DefaultWarmupEvents; ExistingGraph->GetNodesOfClass(DefaultWarmupEvents);
        for (auto* EventNode : DefaultWarmupEvents)
        {
            if (EventNode->EventReference.GetMemberName() != TEXT("ReceiveTick")) continue;
            for (auto* EventPin : EventNode->Pins) if (EventPin->LinkedTo.Num() != 0)
                return TEXT("ERROR: fresh warmup asset has connected ReceiveTick behavior");
            FBlueprintEditorUtils::RemoveNode(BP, EventNode, true);
        }
    }
    if (!AddState(BP)) return TEXT("ERROR: state creation failed");
    // KismetCompiler::SetCanEverTick resets stock Actor's flag from its native
    // parent unless ReceiveTick is implemented. This return-only function is
    // the entire override body; AActor::Tick itself owns latent progression.
    auto* TickMarkerGraph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("OSPlus_LatentTickMarker"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, TickMarkerGraph, false, static_cast<UFunction*>(nullptr));
    TArray<UK2Node_FunctionEntry*> TickMarkerEntries; TickMarkerGraph->GetNodesOfClass(TickMarkerEntries);
    if (TickMarkerEntries.Num() != 1) return TEXT("ERROR: no-op tick function entry");
    TickMarkerEntries[0]->AddExtraFlags(FUNC_Private | FUNC_BlueprintCallable);
    FGraphNodeCreator<UK2Node_FunctionResult> TickMarkerReturnCreator(*TickMarkerGraph);
    auto* TickMarkerReturn = TickMarkerReturnCreator.CreateNode();
    TickMarkerReturn->FunctionReference.SetSelfMember(TickMarkerGraph->GetFName()); TickMarkerReturnCreator.Finalize();
    if (!GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(TickMarkerEntries[0]->GetThenPin(), TickMarkerReturn->GetExecPin()))
        return TEXT("ERROR: no-op tick function return");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("AssetPreparation"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Start = Event(Graph, TEXT("OSPlus_Start")); auto* Advance = Event(Graph, TEXT("OSPlus_Advance"));
    auto* Stop = Event(Graph, TEXT("OSPlus_Stop")); auto* Loaded = Event(Graph, TEXT("OSPlus_OnLoaded"));
    Loaded->CreateUserDefinedPin(TEXT("Loaded"), Object(), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP, Graph}; G.Self = G.Pin(G.Node<UK2Node_Self>(), UEdGraphSchema_K2::PN_Self);
    FGraphNodeCreator<UK2Node_Event> TickCreator(*Graph); auto* Tick = TickCreator.CreateNode();
    Tick->EventReference.SetExternalMember(TEXT("ReceiveTick"), AActor::StaticClass()); Tick->bOverrideFunction = true; TickCreator.Finalize();
    G.Chain(G.Pin(Tick, UEdGraphSchema_K2::PN_Then), G.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_LatentTickMarker"), G.Self));

    auto* Exec = G.Guard(G.Pin(Start, UEdGraphSchema_K2::PN_Then), G.Get(TEXT("Configured")));
    Exec = G.Guard(Exec, G.Unary(TEXT("Not_PreBool"), G.Get(TEXT("Started"))));
    Exec = G.Set(Exec, TEXT("Started"), nullptr, TEXT("true")); Exec = G.Set(Exec, TEXT("Active"), nullptr, TEXT("true"));
    G.Chain(Exec, G.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_Advance"), G.Self));

    // Resident references are retained in a normal bounded bytecode loop.
    // Unresolved references leave that loop via exactly one latent request.
    auto* Entry = G.Branch(G.Pin(Advance, UEdGraphSchema_K2::PN_Then), G.Get(TEXT("Active")));
    Exec = G.Current(Entry->GetThenPin()); Exec = G.Guard(Exec, G.Unary(TEXT("Not_PreBool"), G.Get(TEXT("InFlight"))));
    auto* More = G.Branch(Exec, G.Binary(TEXT("Less_IntInt"), G.Get(TEXT("LoadedCount")), G.Get(TEXT("RequestedCount"))));
    Exec = G.Set(More->GetElsePin(), TEXT("Active"), nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("Ready"), nullptr, TEXT("true")); G.LatentTick(Exec, false);
    auto* Requested = G.Item(G.Get(TEXT("RequestedPaths")), G.Get(TEXT("LoadedCount")));
    Exec = G.Set(More->GetThenPin(), TEXT("PendingPath"), Requested);
    auto* SoftPath = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("MakeSoftObjectPath")); G.Link(G.Get(TEXT("PendingPath")), G.Pin(SoftPath, TEXT("PathString")));
    auto* Soft = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("Conv_SoftObjPathToSoftObjRef")); G.Link(SoftPath->GetReturnValuePin(), G.Pin(Soft, TEXT("SoftObjectPath")));
    auto* SoftValid = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidSoftObjectReference")); G.Link(Soft->GetReturnValuePin(), G.Pin(SoftValid, TEXT("SoftObjectReference")));
    auto* PathValid = G.Branch(Exec, SoftValid->GetReturnValuePin()); G.Fail(PathValid->GetElsePin());
    auto* Resolve = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("Conv_SoftObjectReferenceToObject")); G.Link(Soft->GetReturnValuePin(), G.Pin(Resolve, TEXT("SoftObject")));
    auto* Resident = G.Branch(PathValid->GetThenPin(), G.Valid(Resolve->GetReturnValuePin()));
    auto* RetainResident = G.Array(TEXT("Array_AddUnique"), G.Get(TEXT("Retained"))); G.Link(Resolve->GetReturnValuePin(), G.Pin(RetainResident, TEXT("NewItem")));
    Exec = G.Chain(Resident->GetThenPin(), RetainResident);
    Exec = G.Set(Exec, TEXT("LoadedCount"), G.Binary(TEXT("Add_IntInt"), G.Get(TEXT("LoadedCount")), nullptr, TEXT("1")));
    G.Link(Exec, Entry->GetExecPin());

    Exec = G.Set(Resident->GetElsePin(), TEXT("CurrentLoaded"));
    Exec = G.Set(Exec, TEXT("PendingEpoch"), G.Get(TEXT("Epoch")));
    Exec = G.Set(Exec, TEXT("InFlight"), nullptr, TEXT("true"));
    // UWorld skips its global latent pass while paused. Register only this
    // helper for the native pause frame until this one load completes.
    Exec = G.LatentTick(Exec, true);
    auto* Load = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("LoadAsset")); G.Link(Soft->GetReturnValuePin(), G.Pin(Load, TEXT("Asset")));
    G.Link(G.Pin(Loaded, UK2Node_CustomEvent::DelegateOutputName), G.Pin(Load, TEXT("OnLoaded")));
    Exec = G.Chain(Exec, Load);
    Exec = G.LatentTick(Exec, false);
    // This continuation runs after the previous latent action was removed.
    // Do not advance from the delegate itself: that runs inside map iteration.
    Exec = G.Current(Exec); Exec = G.Guard(Exec, G.Get(TEXT("InFlight")));
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_IntInt"), G.Get(TEXT("Epoch")), G.Get(TEXT("PendingEpoch"))));
    auto* Success = G.Branch(Exec, G.Valid(G.Get(TEXT("CurrentLoaded")))); G.Fail(Success->GetElsePin());
    auto* Retain = G.Array(TEXT("Array_AddUnique"), G.Get(TEXT("Retained"))); G.Link(G.Get(TEXT("CurrentLoaded")), G.Pin(Retain, TEXT("NewItem")));
    Exec = G.Chain(Success->GetThenPin(), Retain); Exec = G.Set(Exec, TEXT("CurrentLoaded"));
    Exec = G.Set(Exec, TEXT("InFlight"), nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("LoadedCount"), G.Binary(TEXT("Add_IntInt"), G.Get(TEXT("LoadedCount")), nullptr, TEXT("1")));
    G.Link(Exec, Entry->GetExecPin());

    auto* CallbackExec = G.Current(G.Pin(Loaded, UEdGraphSchema_K2::PN_Then));
    CallbackExec = G.Guard(CallbackExec, G.Get(TEXT("InFlight")));
    CallbackExec = G.Guard(CallbackExec, G.Binary(TEXT("EqualEqual_IntInt"), G.Get(TEXT("Epoch")), G.Get(TEXT("PendingEpoch"))));
    // ResolveObject is nonloading and proves this result belongs to the exact
    // current path. A null result remains null for the failed-load continuation.
    CallbackExec = G.Guard(CallbackExec, G.Same(G.Pin(Loaded, TEXT("Loaded")), Resolve->GetReturnValuePin()));
    G.Set(CallbackExec, TEXT("CurrentLoaded"), G.Pin(Loaded, TEXT("Loaded")));

    Exec = G.Release(G.Pin(Stop, UEdGraphSchema_K2::PN_Then));
    Exec = G.Set(Exec, TEXT("Epoch"), G.Binary(TEXT("Add_IntInt"), G.Get(TEXT("Epoch")), nullptr, TEXT("1")));
    G.Chain(Exec, G.Call(AActor::StaticClass(), TEXT("K2_DestroyActor"), G.Self));
    FGraphNodeCreator<UK2Node_Event> EndCreator(*Graph); auto* End = EndCreator.CreateNode();
    End->EventReference.SetExternalMember(TEXT("ReceiveEndPlay"), AActor::StaticClass()); End->bOverrideFunction = true; EndCreator.Finalize();
    G.Release(G.Pin(End, UEdGraphSchema_K2::PN_Then));
    if (!G.OK) return TEXT("ERROR: event graph: ") + G.Error;

    auto* ConfigureGraph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("OSPlus_Configure"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, ConfigureGraph, false, static_cast<UFunction*>(nullptr));
    TArray<UK2Node_FunctionEntry*> Entries; ConfigureGraph->GetNodesOfClass(Entries); if (Entries.Num() != 1) return TEXT("ERROR: configure entry");
    auto* Configure = Entries[0]; Configure->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
    Configure->CreateUserDefinedPin(TEXT("Paths"), String(true), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("ScopeEpoch"), Int(), EGPD_Output);
    Builder C{BP, ConfigureGraph}; C.Self = C.Pin(C.Node<UK2Node_Self>(), UEdGraphSchema_K2::PN_Self);
    Exec = C.Pin(Configure, UEdGraphSchema_K2::PN_Then);
    auto Guard = [&](UEdGraphPin* Test) { auto* B = C.Branch(Exec, Test); C.Return(B->GetElsePin(), false); Exec = B->GetThenPin(); };
    Guard(C.Unary(TEXT("Not_PreBool"), C.Get(TEXT("Configured"))));
    Guard(C.Call(AActor::StaticClass(), TEXT("HasAuthority"), C.Self)->GetReturnValuePin());
    Guard(C.Unary(TEXT("Not_PreBool"), C.Get(TEXT("bReplicates"))));
    auto* Owner = C.Call(AActor::StaticClass(), TEXT("GetOwner"), C.Self)->GetReturnValuePin();
    FGraphNodeCreator<UK2Node_DynamicCast> CastCreator(*ConfigureGraph); auto* Cast = CastCreator.CreateNode(); Cast->TargetType = APlayerController::StaticClass(); CastCreator.Finalize(); Cast->SetPurity(true); C.Link(Owner, Cast->GetCastSourcePin());
    auto* PC = Cast->GetCastResultPin(); Guard(C.Valid(PC));
    // The owning local PC is nonauthority on a guest. This helper owns only
    // local asset references; authority belongs to its nonreplicated actor.
    Guard(C.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin());
    Guard(C.Binary(TEXT("Greater_IntInt"), C.Pin(Configure, TEXT("ScopeEpoch")), nullptr, TEXT("0")));
    auto* Count = C.Length(C.Pin(Configure, TEXT("Paths")));
    Guard(C.Binary(TEXT("Greater_IntInt"), Count, nullptr, TEXT("0")));
    Guard(C.Binary(TEXT("LessEqual_IntInt"), Count, nullptr, TEXT("4096")));
    Exec = C.Set(Exec, TEXT("ConfiguredOwner"), PC); Exec = C.Set(Exec, TEXT("RequestedPaths"), C.Pin(Configure, TEXT("Paths")));
    Exec = C.Set(Exec, TEXT("RequestedCount"), Count); Exec = C.Set(Exec, TEXT("Epoch"), C.Pin(Configure, TEXT("ScopeEpoch")));
    Exec = C.Set(Exec, TEXT("ConfiguredEpoch"), C.Pin(Configure, TEXT("ScopeEpoch")));
    Exec = C.Set(Exec, TEXT("Configured"), nullptr, TEXT("true")); C.Return(Exec, true);
    if (!C.OK) return TEXT("ERROR: configure graph: ") + C.Error;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return TEXT("ERROR: warmup Blueprint compilation failed");
    auto* CDO = BP->GeneratedClass->GetDefaultObject<AActor>();
    if (!CDO->PrimaryActorTick.bCanEverTick) return TEXT("ERROR: compiler did not preserve the no-op tick override");
    CDO->PrimaryActorTick.bStartWithTickEnabled = false; CDO->PrimaryActorTick.bTickEvenWhenPaused = true;
    CDO->SetReplicates(false);
    // Refresh native-default copy data after these authored CDO changes so
    // same-editor spawned instances match fresh-load and cooked instances.
    CastChecked<UBlueprintGeneratedClass>(BP->GeneratedClass)->UpdateCustomPropertyListForPostConstruction();
    return TEXT("PASS: engine-only owned asynchronous asset preparation authored");
}

bool Flag(UObject* Object, const TCHAR* Name)
{ auto* P = FindFProperty<FBoolProperty>(Object->GetClass(), Name); return P && P->GetPropertyValue_InContainer(Object); }
int32 Number(UObject* Object, const TCHAR* Name)
{ auto* P = FindFProperty<FIntProperty>(Object->GetClass(), Name); return P ? P->GetPropertyValue_InContainer(Object) : -1; }
FString DescribeWarmupTick(AActor* Actor)
{
    if (!Actor) return TEXT("null actor");
    return FString::Printf(TEXT("can=%d start=%d paused=%d enabled=%d registered=%d active=%d inFlight=%d ready=%d failed=%d loaded=%d latent=%d"),
        int32(Actor->PrimaryActorTick.bCanEverTick), int32(Actor->PrimaryActorTick.bStartWithTickEnabled),
        int32(Actor->PrimaryActorTick.bTickEvenWhenPaused), int32(Actor->IsActorTickEnabled()),
        int32(Actor->PrimaryActorTick.IsTickFunctionRegistered()), int32(Flag(Actor, TEXT("Active"))),
        int32(Flag(Actor, TEXT("InFlight"))), int32(Flag(Actor, TEXT("Ready"))), int32(Flag(Actor, TEXT("Failed"))),
        Number(Actor, TEXT("LoadedCount")), Actor->GetWorld() ? Actor->GetWorld()->GetLatentActionManager().GetNumActionsForObject(Actor) : -1);
}
bool Configure(AActor* Actor, const TArray<FString>& Paths, int32 Epoch)
{
    auto* Fn = Actor->FindFunction(TEXT("OSPlus_Configure")); if (!Fn) return false;
    FStructOnScope Params(Fn); auto* Data = Params.GetStructMemory();
    auto* PathsProperty = FindFProperty<FArrayProperty>(Fn, TEXT("Paths")); auto* EpochProperty = FindFProperty<FIntProperty>(Fn, TEXT("ScopeEpoch")); auto* Result = FindFProperty<FBoolProperty>(Fn, TEXT("ReturnValue"));
    if (!PathsProperty || !EpochProperty || !Result) return false;
    FScriptArrayHelper Array(PathsProperty, PathsProperty->ContainerPtrToValuePtr<void>(Data)); Array.Resize(Paths.Num());
    for (int32 I = 0; I < Paths.Num(); ++I) CastFieldChecked<FStrProperty>(PathsProperty->Inner)->SetPropertyValue(Array.GetRawPtr(I), Paths[I]);
    EpochProperty->SetPropertyValue_InContainer(Data, Epoch); Actor->ProcessEvent(Fn, Data); return Result->GetPropertyValue_InContainer(Data);
}

// Isolated editor-only worlds exercise the actual saved Blueprint against
// native PlayerControllers. NextURL selects the engine's pretravel net-mode
// path (no travel, socket, Tick or runtime role mutation is performed).
struct AdmissionFixtureWorld
{
    UWorld* World = nullptr;
    explicit AdmissionFixtureWorld(bool Client)
    {
        if (!GEngine) return;
        UWorld::InitializationValues Values;
        Values.AllowAudioPlayback(false).RequiresHitProxies(false).CreatePhysicsScene(false)
            .CreateNavigation(false).CreateAISystem(false).ShouldSimulatePhysics(false)
            .SetTransactional(false).CreateFXSystem(false);
        World = UWorld::CreateWorld(EWorldType::Game, false, NAME_None, nullptr, true, ERHIFeatureLevel::Num, &Values);
        if (!World) return;
        GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
        World->NextURL = Client ? TEXT("127.0.0.1/OSPlusWarmupFixture") : TEXT("/OSPlusWarmupFixture?listen");
    }
    ~AdmissionFixtureWorld()
    {
        if (!World) return;
        World->NextURL.Empty();
        World->DestroyWorld(false);
        GEngine->DestroyWorldContext(World);
    }
};

// Test-only disk assets live under Saved, never the cooked helper root. They
// prove real asynchronous success, sequential UUID reuse and failed completion.
struct AsyncFixtures
{
    FString Directory = FPaths::ProjectSavedDir() / TEXT("OSPlusAssetWarmupControls") / FGuid::NewGuid().ToString();
    FString Root = TEXT("/OSPlusWarmupControls/");
    TArray<FString> Paths;
    AsyncFixtures() { FPackageName::RegisterMountPoint(Root, Directory + TEXT("/")); }
    ~AsyncFixtures()
    {
        FPackageName::UnRegisterMountPoint(Root, Directory + TEXT("/"));
        IFileManager::Get().DeleteDirectory(*Directory, false, true);
    }
    bool Prepare()
    {
        IFileManager::Get().MakeDirectory(*Directory, true);
        TArray<UPackage*> Packages;
        for (int32 I = 0; I < 6; ++I)
        {
            FString Name = FString::Printf(TEXT("Asset%d"), I);
            auto* Package = CreatePackage(*(Root + Name));
            auto* Asset = NewObject<UCurveFloat>(Package, *Name, RF_Public | RF_Standalone);
            FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone; Args.SaveFlags = SAVE_NoError;
            if (!UPackage::SavePackage(Package, Asset, *(Directory / (Name + TEXT(".uasset"))), Args)) return false;
            Packages.Add(Package); Paths.Add(Root + Name + TEXT(".") + Name);
        }
        if (!UPackageTools::UnloadPackages(Packages)) return false;
        for (const FString& Path : Paths) if (FSoftObjectPath(Path).ResolveObject()) return false;
        return true;
    }
};
}

FString UOSPlusPracticeAssetWarmupAuthoringLibrary::CreatePracticeAssetWarmup()
{
    using namespace PracticeAssetWarmup;
    if (FPackageName::DoesPackageExist(PracticeAssetWarmup::PackagePath) || FindObject<UObject>(nullptr, PracticeAssetWarmup::ObjectPath)) return TEXT("ERROR: warmup asset exists; inspect without overwriting");
    auto* Package = CreatePackage(PracticeAssetWarmup::PackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"), BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP) return TEXT("ERROR: could not create asset preparation BP");
    BP->BlueprintDescription = TEXT("Owned one-shot selected-character asset preparation. Engine async soft-object loads; retains only its own references. Native paused Tick only while a load is pending; its BP override immediately returns. No polling, replication, bundle mutation, effect spawn or audio.");
    auto Result = Build(BP); if (!Result.StartsWith(TEXT("PASS"))) return Result;
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: warmup save failed");
    return Result;
}

FString UOSPlusPracticeAssetWarmupAuthoringLibrary::TestPracticeAssetWarmup()
{
    using namespace PracticeAssetWarmup;
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeAssetWarmup::ObjectPath); auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->ParentClass != AActor::StaticClass() || !World) return TEXT("ERROR: saved compiled stock-Actor warmup and editor world required");
    auto* CDO = BP->GeneratedClass->GetDefaultObject<AActor>();
    if (CDO->GetIsReplicated() || !CDO->PrimaryActorTick.bCanEverTick || CDO->PrimaryActorTick.bStartWithTickEnabled
        || !CDO->PrimaryActorTick.bTickEvenWhenPaused) return TEXT("ERROR: helper requires disabled-by-default native paused latent ticks without replication: ") + DescribeWarmupTick(CDO);
    int32 WarmupTickCount = 0;
    for (UEdGraph* Graph : BP->UbergraphPages)
    {
        TArray<UK2Node_Event*> WarmupEvents; Graph->GetNodesOfClass(WarmupEvents);
        for (auto* EventNode : WarmupEvents) if (EventNode->EventReference.GetMemberName() == TEXT("ReceiveTick"))
        {
            ++WarmupTickCount;
            auto* Then = EventNode->GetThenPin();
            if (!Then || Then->LinkedTo.Num() != 1) return TEXT("ERROR: asset helper tick must call only its no-op marker");
            auto* Marker = Cast<UK2Node_CallFunction>(Then->LinkedTo[0]->GetOwningNode());
            if (!Marker || Marker->FunctionReference.GetMemberName() != TEXT("OSPlus_LatentTickMarker")
                || Marker->GetThenPin()->LinkedTo.Num() != 0 || Marker->GetExecPin()->LinkedTo.Num() != 1)
                return TEXT("ERROR: asset helper tick has work beyond its no-op marker");
            for (auto* Pin : EventNode->Pins) if (Pin != Then && Pin->LinkedTo.Num() != 0)
                return TEXT("ERROR: asset helper tick exposes data or additional execution");
        }
    }
    if (WarmupTickCount != 1) return TEXT("ERROR: exactly one no-op tick override required");
    UEdGraph* TickMarkerGraph = nullptr;
    for (UEdGraph* Graph : BP->FunctionGraphs) if (Graph->GetFName() == TEXT("OSPlus_LatentTickMarker")) TickMarkerGraph = Graph;
    if (!TickMarkerGraph || TickMarkerGraph->Nodes.Num() != 2) return TEXT("ERROR: tick marker must contain only entry and return");
    TArray<UK2Node_FunctionEntry*> TickMarkerEntries; TickMarkerGraph->GetNodesOfClass(TickMarkerEntries);
    TArray<UK2Node_FunctionResult*> TickMarkerReturns; TickMarkerGraph->GetNodesOfClass(TickMarkerReturns);
    if (TickMarkerEntries.Num() != 1 || TickMarkerReturns.Num() != 1
        || TickMarkerEntries[0]->GetThenPin()->LinkedTo.Num() != 1
        || TickMarkerEntries[0]->GetThenPin()->LinkedTo[0] != TickMarkerReturns[0]->GetExecPin())
        return TEXT("ERROR: tick marker is not a direct void return");
    for (auto* Name : {TEXT("OSPlus_Configure"), TEXT("OSPlus_Start"), TEXT("OSPlus_Stop"), TEXT("OSPlus_OnLoaded")}) if (!BP->GeneratedClass->FindFunctionByName(Name)) return TEXT("ERROR: missing saved API");
    for (auto* Name : {TEXT("Retained"), TEXT("RequestedPaths")}) if (!FindFProperty<FArrayProperty>(BP->GeneratedClass, Name)) return TEXT("ERROR: missing typed retention array");
    AsyncFixtures Fixtures;
    if (!Fixtures.Prepare()) return TEXT("ERROR: could not create and unload isolated asynchronous controls");
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* PC = World->SpawnActor<APlayerController>(APlayerController::StaticClass(), Spawn); if (!PC) return TEXT("ERROR: fixture controller unavailable");
    Spawn.Owner = PC; auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) { World->DestroyActor(PC); return TEXT("ERROR: fixture helper unavailable"); }
    FString Failures;
    auto Check = [&Failures](bool Condition, const TCHAR* Label) { if (!Condition) Failures += FString(Label) + TEXT("; "); };
    auto CheckTick = [&Failures](bool Condition, const TCHAR* Label, AActor* CheckedWarmup)
    { if (!Condition) Failures += FString(Label) + TEXT(" [") + DescribeWarmupTick(CheckedWarmup) + TEXT("]; "); };
    // These controls call the saved generated function, never a mock of its
    // Configure return value. In particular the guest must be both local and
    // nonauthority before the positive control is allowed to pass.
    auto CheckAdmission = [&](bool Guest)
    {
        AdmissionFixtureWorld Fixture(Guest);
        if (!Fixture.World) { Check(false, TEXT("admission fixture world")); return; }
        Check(Fixture.World->GetNetMode() == (Guest ? NM_Client : NM_ListenServer), TEXT("admission fixture native net mode"));
        FActorSpawnParameters Params; Params.ObjectFlags |= RF_Transient;
        auto* LocalPC = Fixture.World->SpawnActor<APlayerController>(APlayerController::StaticClass(), Params);
        if (!LocalPC) { Check(false, TEXT("admission fixture local PC")); return; }
        if (Guest) LocalPC->SetRole(ROLE_AutonomousProxy); // Test-only instance, never a runtime helper node.
        else LocalPC->SetAsLocalPlayerController();
        const bool OwnerContract = LocalPC->IsLocalController() && LocalPC->HasAuthority() == !Guest;
        Check(OwnerContract, Guest ? TEXT("guest PC is genuinely local and nonauthority") : TEXT("host PC is local and authority"));
        Params.Owner = LocalPC;
        auto* Local = Fixture.World->SpawnActor<AActor>(BP->GeneratedClass, Params);
        if (!Local) { Check(false, TEXT("admission fixture helper")); return; }
        Check(Local->HasAuthority() && !Local->GetIsReplicated() && Local->GetOwner() == LocalPC
            && Local->GetWorld() == LocalPC->GetWorld(), TEXT("local helper authority ownership and nonreplication"));
        const bool Accepted = Configure(Local, {TEXT("/Script/Engine.Actor")}, 50);
        Check(OwnerContract && Accepted, Guest ? TEXT("guest local nonauthority configure") : TEXT("host local authority configure"));
        if (Accepted)
        {
            Check(!Configure(Local, {TEXT("/Script/Engine.World")}, 51), TEXT("admitted scope cannot be replaced"));
            Local->ProcessEvent(Local->FindFunction(TEXT("OSPlus_Start")), nullptr);
            Check(Flag(Local, TEXT("Ready")) && Number(Local, TEXT("LoadedCount")) == 1,
                Guest ? TEXT("guest start completes resident preparation") : TEXT("host start completes resident preparation"));
            Local->ProcessEvent(Local->FindFunction(TEXT("OSPlus_Stop")), nullptr);
            auto* P = FindFProperty<FArrayProperty>(Local->GetClass(), TEXT("Retained"));
            Check(Local->IsActorBeingDestroyed() && !Flag(Local, TEXT("Active")) && !Flag(Local, TEXT("Ready"))
                && Number(Local, TEXT("Epoch")) == 51 && FScriptArrayHelper(P, P->ContainerPtrToValuePtr<void>(Local)).Num() == 0,
                Guest ? TEXT("guest stop releases exact scope") : TEXT("host stop releases exact scope"));
        }
        else Fixture.World->DestroyActor(Local);

        auto* Replicated = Fixture.World->SpawnActor<AActor>(BP->GeneratedClass, Params);
        if (Replicated)
        {
            Replicated->SetReplicates(true);
            Check(Replicated->GetIsReplicated() && !Configure(Replicated, {TEXT("/Script/Engine.Actor")}, 52)
                && !Flag(Replicated, TEXT("Configured")), TEXT("replicated helper rejected"));
            Fixture.World->DestroyActor(Replicated);
        }
        else Check(false, TEXT("replicated fixture helper"));
        auto* NonAuthority = Fixture.World->SpawnActor<AActor>(BP->GeneratedClass, Params);
        if (NonAuthority)
        {
            NonAuthority->SetRole(ROLE_SimulatedProxy);
            Check(!NonAuthority->HasAuthority() && !Configure(NonAuthority, {TEXT("/Script/Engine.Actor")}, 53), TEXT("nonauthority helper rejected"));
            NonAuthority->SetRole(ROLE_Authority); Fixture.World->DestroyActor(NonAuthority);
        }
        else Check(false, TEXT("nonauthority fixture helper"));
        if (!Guest)
        {
            // AActor::GetNetMode does not use UWorld's NextURL fallback. Without
            // a driver the PC caches itself as local in standalone mode. Supply
            // an inert native server driver only for this isolated remote test;
            // do not initialize networking, attach ticks or create a connection.
            auto* RemoteDriver = NewObject<UDemoNetDriver>(GetTransientPackage(), NAME_None, RF_Transient);
            Fixture.World->NetDriver = RemoteDriver;
            Params.Owner = nullptr;
            auto* RemotePC = Fixture.World->SpawnActor<APlayerController>(APlayerController::StaticClass(), Params);
            Check(RemotePC && RemotePC->HasAuthority()
                && (RemotePC->GetNetMode() == NM_ListenServer || RemotePC->GetNetMode() == NM_DedicatedServer)
                && !RemotePC->IsLocalController(), TEXT("remote PC is genuinely nonlocal"));
            Params.Owner = RemotePC;
            auto* Remote = Fixture.World->SpawnActor<AActor>(BP->GeneratedClass, Params);
            Check(Remote && !Configure(Remote, {TEXT("/Script/Engine.Actor")}, 54) && !Flag(Remote, TEXT("Configured")), TEXT("remote owner rejected"));
            Fixture.World->NetDriver = nullptr;
            if (Remote) Fixture.World->DestroyActor(Remote);
            if (RemotePC) Fixture.World->DestroyActor(RemotePC);
        }
        Fixture.World->DestroyActor(LocalPC);
    };
    CheckAdmission(false); CheckAdmission(true);
    bool OK = !Configure(Actor, {}, 1) && !Configure(Actor, {TEXT("/Script/Engine.Actor")}, 0);
    OK &= Configure(Actor, {TEXT("/Script/Engine.Actor"), TEXT("/Script/Engine.Actor")}, 7);
    OK &= !Configure(Actor, {TEXT("/Script/Engine.World")}, 8);
    Actor->ProcessEvent(Actor->FindFunction(TEXT("OSPlus_Start")), nullptr);
    OK &= Flag(Actor, TEXT("Ready")) && !Flag(Actor, TEXT("Active")) && !Flag(Actor, TEXT("Failed"))
        && !Actor->IsActorTickEnabled() && Number(Actor, TEXT("LoadedCount")) == 2;
    auto* RetainedProperty = FindFProperty<FArrayProperty>(Actor->GetClass(), TEXT("Retained"));
    OK &= FScriptArrayHelper(RetainedProperty, RetainedProperty->ContainerPtrToValuePtr<void>(Actor)).Num() == 1;
    Actor->ProcessEvent(Actor->FindFunction(TEXT("OSPlus_Start")), nullptr); OK &= Number(Actor, TEXT("LoadedCount")) == 2;
    Actor->ProcessEvent(Actor->FindFunction(TEXT("OSPlus_Stop")), nullptr);
    OK &= !Flag(Actor, TEXT("Active")) && Number(Actor, TEXT("Epoch")) == 8;
    OK &= FScriptArrayHelper(RetainedProperty, RetainedProperty->ContainerPtrToValuePtr<void>(Actor)).Num() == 0;
    Check(OK, TEXT("resident/configure/stop"));

    auto Invoke = [](AActor* A, const TCHAR* Name) { A->ProcessEvent(A->FindFunction(Name), nullptr); };
    auto RetainedCount = [](AActor* A) { auto* P = FindFProperty<FArrayProperty>(A->GetClass(), TEXT("Retained")); return FScriptArrayHelper(P, P->ContainerPtrToValuePtr<void>(A)).Num(); };
    auto Pump = [World](AActor* A)
    {
        // Flush is editor-test-only. Runtime uses the ordinary async loader.
        for (int32 I = 0; I < 8 && Flag(A, TEXT("Active")); ++I)
        {
            FlushAsyncLoading(); World->GetLatentActionManager().BeginFrame();
            World->GetLatentActionManager().ProcessLatentActions(A, 0.01f);
        }
    };
    auto* Async = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    Check(Async && Configure(Async, {Fixtures.Paths[0], Fixtures.Paths[1]}, 20), TEXT("async configure"));
    if (Async)
    {
        Invoke(Async, TEXT("OSPlus_Start"));
        CheckTick(Flag(Async, TEXT("InFlight")) && Async->IsActorTickEnabled() && Number(Async, TEXT("LoadedCount")) == 0 && World->GetLatentActionManager().GetNumActionsForObject(Async) == 1, TEXT("one initial async action with native latent tick"), Async);
        Invoke(Async, TEXT("OSPlus_Start")); Invoke(Async, TEXT("OSPlus_Advance"));
        Check(World->GetLatentActionManager().GetNumActionsForObject(Async) == 1, TEXT("reentry does not duplicate pending action"));
        Pump(Async);
        Check(Flag(Async, TEXT("Ready")) && !Flag(Async, TEXT("Failed")) && !Async->IsActorTickEnabled()
            && Number(Async, TEXT("LoadedCount")) == 2 && RetainedCount(Async) == 2, TEXT("two sequential async completions disable native tick"));
        Check(World->GetLatentActionManager().GetNumActionsForObject(Async) == 0, TEXT("completed action released"));
        Invoke(Async, TEXT("OSPlus_Stop")); Check(RetainedCount(Async) == 0, TEXT("async retention released"));
    }
    auto* Failed = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    Check(Failed && Configure(Failed, {TEXT("/Script/Engine.Actor"), Fixtures.Root + TEXT("Missing.Missing")}, 30), TEXT("failure configure"));
    if (Failed)
    {
        Invoke(Failed, TEXT("OSPlus_Start")); Pump(Failed);
        Check(Flag(Failed, TEXT("Failed")) && !Flag(Failed, TEXT("Ready")) && !Flag(Failed, TEXT("Active"))
            && !Failed->IsActorTickEnabled() && RetainedCount(Failed) == 0, TEXT("null completion fails and releases prior references and tick"));
        Invoke(Failed, TEXT("OSPlus_Stop"));
    }
    auto* Cancelled = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    Check(Cancelled && Configure(Cancelled, {Fixtures.Paths[2]}, 40), TEXT("cancel configure"));
    if (Cancelled)
    {
        Invoke(Cancelled, TEXT("OSPlus_Start"));
        Check(Flag(Cancelled, TEXT("InFlight")), TEXT("cancel was pending"));
        Invoke(Cancelled, TEXT("OSPlus_Stop"));
        FlushAsyncLoading(); World->GetLatentActionManager().BeginFrame(); World->GetLatentActionManager().ProcessLatentActions(nullptr, 0.01f);
        Check(Cancelled->IsActorBeingDestroyed() && !Flag(Cancelled, TEXT("Ready")) && !Flag(Cancelled, TEXT("Active")) && Number(Cancelled, TEXT("LoadedCount")) == 0 && Number(Cancelled, TEXT("Epoch")) == 41 && RetainedCount(Cancelled) == 0, TEXT("stop during pending load cannot publish completion"));
        Check(World->GetLatentActionManager().GetNumActionsForObject(Cancelled) == 0, TEXT("destroyed callback action retired"));
    }
    // A separate native game world remains paused throughout this check.
    // FlushAsyncLoading only finishes disk work; UWorld::Tick must dispatch
    // AActor's real pause tick and latent continuation. No direct latent pump
    // is used here, so the old nonticking helper fails the positive control.
    {
        AdmissionFixtureWorld Paused(false);
        if (!Paused.World) Check(false, TEXT("paused fixture world"));
        else
        {
            auto* PW = Paused.World;
            FActorSpawnParameters Params; Params.ObjectFlags |= RF_Transient;
            auto* Owner = PW->SpawnActor<APlayerController>(APlayerController::StaticClass(), Params);
            auto* Pauser = PW->SpawnActor<APlayerState>(APlayerState::StaticClass(), Params);
            auto* Settings = PW->GetWorldSettings();
            if (!Owner || !Pauser || !Settings) Check(false, TEXT("paused fixture owner and state"));
            else
            {
                Owner->SetAsLocalPlayerController(); Settings->SetPauserPlayerState(Pauser);
                Check(PW->IsPaused(), TEXT("native world is actually paused"));
                const double FrozenTime = PW->GetTimeSeconds();
                Params.Owner = Owner;
                auto Make = [&]()
                {
                    auto* A = PW->SpawnActor<AActor>(BP->GeneratedClass, Params);
                    // Isolated worlds have no match BeginPlay. Register the
                    // ordinary actor tick function, as BeginPlay does in game.
                    if (A) A->RegisterAllActorTickFunctions(true, false);
                    return A;
                };
                auto PausedFrame = [&]()
                {
                    FlushAsyncLoading(); PW->Tick(LEVELTICK_All, 0.01f);
                    Check(PW->IsPaused() && PW->GetTimeSeconds() == FrozenTime,
                        TEXT("asset preparation leaves gameplay clock paused"));
                };
                auto* Pending = Make();
                Check(Pending && !Pending->IsActorTickEnabled()
                    && Configure(Pending, {Fixtures.Paths[3], Fixtures.Paths[4]}, 60), TEXT("paused sequential configure with idle tick disabled"));
                if (Pending)
                {
                    Invoke(Pending, TEXT("OSPlus_Start"));
                    CheckTick(Flag(Pending, TEXT("InFlight")) && Pending->IsActorTickEnabled()
                        && Pending->PrimaryActorTick.IsTickFunctionRegistered(), TEXT("paused request enables registered native latent tick"), Pending);
                    Pending->SetActorTickEnabled(false); PausedFrame();
                    Check(Flag(Pending, TEXT("InFlight")) && !Flag(Pending, TEXT("Ready"))
                        && Number(Pending, TEXT("LoadedCount")) == 0,
                        TEXT("negative control: loaded disk asset cannot complete without paused actor tick"));
                    Pending->SetActorTickEnabled(true);
                    for (int32 I = 0; I < 8 && Flag(Pending, TEXT("Active")); ++I) PausedFrame();
                    CheckTick(Flag(Pending, TEXT("Ready")) && !Flag(Pending, TEXT("Failed"))
                        && Number(Pending, TEXT("LoadedCount")) == 2 && RetainedCount(Pending) == 2
                        && !Pending->IsActorTickEnabled() && PW->GetLatentActionManager().GetNumActionsForObject(Pending) == 0,
                        TEXT("paused world completes both async loads and disables latent tick"), Pending);
                    PausedFrame(); CheckTick(Number(Pending, TEXT("LoadedCount")) == 2
                        && !Pending->IsActorTickEnabled(), TEXT("ready helper does no idle tick work"), Pending);
                    Invoke(Pending, TEXT("OSPlus_Stop"));
                }
                auto* Missing = Make();
                Check(Missing && Configure(Missing, {TEXT("/Script/Engine.Actor"), Fixtures.Root + TEXT("PausedMissing.PausedMissing")}, 70),
                    TEXT("paused failure configure"));
                if (Missing)
                {
                    Invoke(Missing, TEXT("OSPlus_Start"));
                    for (int32 I = 0; I < 8 && Flag(Missing, TEXT("Active")); ++I) PausedFrame();
                    CheckTick(Flag(Missing, TEXT("Failed")) && !Flag(Missing, TEXT("Ready"))
                        && !Missing->IsActorTickEnabled() && RetainedCount(Missing) == 0,
                        TEXT("paused failed load disables tick and releases references"), Missing);
                    Invoke(Missing, TEXT("OSPlus_Stop"));
                }
                auto* Stopped = Make();
                Check(Stopped && Configure(Stopped, {Fixtures.Paths[5]}, 80), TEXT("paused cancellation configure"));
                if (Stopped)
                {
                    Invoke(Stopped, TEXT("OSPlus_Start"));
                    CheckTick(Flag(Stopped, TEXT("InFlight")) && Stopped->IsActorTickEnabled(), TEXT("paused cancellation was in flight"), Stopped);
                    Invoke(Stopped, TEXT("OSPlus_Stop")); PausedFrame();
                    Check(Stopped->IsActorBeingDestroyed() && !Stopped->IsActorTickEnabled()
                        && !Flag(Stopped, TEXT("Ready")) && !Flag(Stopped, TEXT("Active"))
                        && Number(Stopped, TEXT("LoadedCount")) == 0 && RetainedCount(Stopped) == 0,
                        TEXT("paused Stop disables tick and cannot publish completion"));
                }
                Settings->SetPauserPlayerState(nullptr);
            }
        }
    }
    World->DestroyActor(PC);
    return Failures.IsEmpty() ? TEXT("PASS: saved native host/guest configure-start-stop; local guest and remote/replicated guards; strict return-only Tick override and no replication; native latent tick only in flight; resident dedup; sequential async completion; paused native world positive and disabled-tick negative controls with frozen gameplay clock; Ready/Failed/Stop disable tick; immutable scopes; reentry; null failure releases refs; Stop rejects completion") : TEXT("ERROR: ") + Failures;
}
