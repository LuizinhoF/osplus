#include "OSPlusPracticeBotRulesAuthoringLibrary.h"

#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "FileHelpers.h"
#include "K2Node_CallFunction.h"
#include "K2Node_AddDelegate.h"
#include "K2Node_CastByteToEnum.h"
#include "K2Node_CreateDelegate.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_Event.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_MakeStruct.h"
#include "K2Node_Message.h"
#include "K2Node_RemoveDelegate.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "LocalPracticeSchema.h"
#include "Misc/PackageName.h"
#include "TimerManager.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

// A stock Actor with Engine + existing Prometheus calls only. Lua owns rule
// semantics/permissions, exact roster identity and epoch cancellation. This BP
// owns only validated native parameter marshaling and one cancellable timer.
namespace PracticeBotRules
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugPracticeBotRules/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugPracticeBotRules/ModActor.ModActor");
constexpr const TCHAR* TimerFunction = TEXT("OSPlus_InternalTimer");

FEdGraphPinType Type(FName Category, UObject* Subtype = nullptr)
{ FEdGraphPinType T; T.PinCategory = Category; T.PinSubCategoryObject = Subtype; return T; }
FEdGraphPinType Object(UClass* C) { return Type(UEdGraphSchema_K2::PC_Object, C); }
FEdGraphPinType Bool() { return Type(UEdGraphSchema_K2::PC_Boolean); }
FEdGraphPinType Int() { return Type(UEdGraphSchema_K2::PC_Int); }
FEdGraphPinType Real()
{ auto T = Type(UEdGraphSchema_K2::PC_Real); T.PinSubCategory = UEdGraphSchema_K2::PC_Double; return T; }

struct Builder
{
    UBlueprint* BP; UEdGraph* Graph; UEdGraphPin* Self = nullptr; bool OK = true; FString Error; int32 X = 0;
    UEdGraphPin* Pin(UEdGraphNode* N, FName Name)
    {
        auto* P = N ? N->FindPin(Name) : nullptr;
        if (!P) { OK = false; Error += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(N), *Name.ToString()); }
        return P;
    }
    void Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        if (!A || !B || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A, B))
        { OK = false; Error += FString::Printf(TEXT("Link %s -> %s; "), A ? *A->PinName.ToString() : TEXT("null"), B ? *B->PinName.ToString() : TEXT("null")); }
    }
    void Literal(UEdGraphNode* N, FName Name, const TCHAR* Value)
    { if (auto* P = Pin(N, Name)) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*P, Value); }
    template<class T> T* Node()
    { FGraphNodeCreator<T> C(*Graph); auto* N = C.CreateNode(); N->NodePosX = X; X += 220; C.Finalize(); return N; }
    void MakeSelf() { Self = Pin(Node<UK2Node_Self>(), UEdGraphSchema_K2::PN_Self); }
    UK2Node_CallFunction* Call(UClass* C, const TCHAR* Name, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph); auto* N = Creator.CreateNode();
        auto* F = C ? C->FindFunctionByName(Name) : nullptr;
        if (F) N->SetFromFunction(F); else { OK = false; Error += FString::Printf(TEXT("No function %s.%s; "), *GetNameSafe(C), Name); }
        N->NodePosX = X; X += 220; Creator.Finalize();
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self));
        if (auto* World = N->FindPin(TEXT("WorldContextObject"))) Link(Self, World);
        return N;
    }
    UEdGraphPin* Get(const TCHAR* Name, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X += 220, 180), Graph, Name, Owner ? Owner : BP->SkeletonGeneratedClass);
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self)); return N->GetValuePin();
    }
    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr, const TCHAR* Text = nullptr)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X += 220, 0), Graph, Name, BP->SkeletonGeneratedClass);
        if (Exec) Link(Exec, N->GetExecPin()); if (Value) Link(Value, Pin(N, Name)); if (Text) Literal(N, Name, Text); return N->GetThenPin();
    }
    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* N)
    { Link(Exec, N->GetExecPin()); return N->GetThenPin(); }
    UEdGraphPin* Binary(const TCHAR* Name, UEdGraphPin* A, UEdGraphPin* B = nullptr, const TCHAR* Text = nullptr)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), Name); Link(A, Pin(N, TEXT("A")));
        if (B) Link(B, Pin(N, TEXT("B"))); if (Text) Literal(N, TEXT("B"), Text); return N->GetReturnValuePin();
    }
    UEdGraphPin* Not(UEdGraphPin* A)
    { auto* N = Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool")); Link(A, Pin(N, TEXT("A"))); return N->GetReturnValuePin(); }
    UEdGraphPin* Valid(UEdGraphPin* O)
    { auto* N = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(O, Pin(N, TEXT("Object"))); return N->GetReturnValuePin(); }
    UK2Node_FunctionResult* Result(bool Value, UEdGraphPin* ReturnValue = nullptr)
    {
        FGraphNodeCreator<UK2Node_FunctionResult> C(*Graph); auto* N = C.CreateNode(); N->FunctionReference.SetSelfMember(Graph->GetFName()); C.Finalize();
        if (!N->FindPin(UEdGraphSchema_K2::PN_ReturnValue)) N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, Bool(), EGPD_Input);
        Literal(N, UEdGraphSchema_K2::PN_ReturnValue, Value ? TEXT("true") : TEXT("false"));
        if (ReturnValue) Link(ReturnValue, Pin(N, UEdGraphSchema_K2::PN_ReturnValue)); return N;
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, UK2Node_FunctionResult* Fail = nullptr)
    {
        auto* N = Node<UK2Node_IfThenElse>(); Link(Exec, N->GetExecPin()); Link(Condition, N->GetConditionPin());
        if (Fail) Link(N->GetElsePin(), Pin(Fail, UEdGraphSchema_K2::PN_Execute)); return N->GetThenPin();
    }
    UEdGraphPin* Current(UEdGraphPin* Exec, UK2Node_FunctionResult* Fail = nullptr)
    {
        Exec = Guard(Exec, Get(TEXT("Configured")), Fail);
        auto* PC = Get(TEXT("ConfiguredController")); auto* Bot = Get(TEXT("ConfiguredBot"));
        Exec = Guard(Exec, Valid(PC), Fail); Exec = Guard(Exec, Valid(Bot), Fail);
        Exec = Guard(Exec, Binary(TEXT("EqualEqual_ObjectObject"), PC, Call(AActor::StaticClass(), TEXT("GetOwner"), Self)->GetReturnValuePin()), Fail);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin(), Fail);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), Bot)->GetReturnValuePin(), Fail);
        Exec = Guard(Exec, Call(APawn::StaticClass(), TEXT("IsBotControlled"), Bot)->GetReturnValuePin(), Fail);
        Exec = Guard(Exec, Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin(), Fail);
        Exec = Guard(Exec, Call(APMPlayerControllerGame::StaticClass(), TEXT("IsInPracticeGameMode"), PC)->GetReturnValuePin(), Fail);
        Exec = Guard(Exec, Binary(TEXT("EqualEqual_ObjectObject"), Call(AActor::StaticClass(), TEXT("GetLevel"), Bot)->GetReturnValuePin(), Call(AActor::StaticClass(), TEXT("GetLevel"), Self)->GetReturnValuePin()), Fail);
        return Exec;
    }
    UEdGraphPin* BotReady(UEdGraphPin* Exec, UK2Node_FunctionResult* Fail)
    {
        auto* Bot = Get(TEXT("ConfiguredBot"));
        Exec = Guard(Exec, Call(APMCharacter::StaticClass(), TEXT("IsFullyInitialized"), Bot)->GetReturnValuePin(), Fail);
        return Guard(Exec, Not(Call(APMCharacter::StaticClass(), TEXT("IsDead"), Bot)->GetReturnValuePin()), Fail);
    }
    UEdGraphPin* Bounded(UEdGraphPin* Exec, UEdGraphPin* Value, const TCHAR* Min, const TCHAR* Max, UK2Node_FunctionResult* Fail)
    {
        Exec = Guard(Exec, Binary(TEXT("GreaterEqual_DoubleDouble"), Value, nullptr, Min), Fail);
        return Guard(Exec, Binary(TEXT("LessEqual_DoubleDouble"), Value, nullptr, Max), Fail);
    }
    UEdGraphPin* Vector(UK2Node_FunctionEntry* Entry, const TCHAR* Prefix)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), TEXT("MakeVector"));
        for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Link(Pin(Entry, FName(FString(Prefix) + Axis)), Pin(N, Axis));
        return N->GetReturnValuePin();
    }
    UEdGraphPin* Enum(UEdGraphPin* Number, UEnum* E)
    {
        auto* Byte = Call(UKismetMathLibrary::StaticClass(), TEXT("Conv_IntToByte")); Link(Number, Pin(Byte, TEXT("InInt")));
        FGraphNodeCreator<UK2Node_CastByteToEnum> C(*Graph); auto* N = C.CreateNode(); N->Enum = E; N->bSafe = true; C.Finalize();
        // UE5.1 K2Node_CastByteToEnum.cpp defines ByteInputPinName as "Byte",
        // but that static data symbol is not exported by BlueprintGraph.
        Link(Byte->GetReturnValuePin(), Pin(N, TEXT("Byte"))); return Pin(N, UEdGraphSchema_K2::PN_ReturnValue);
    }
    UEdGraphPin* ClearTimer(UEdGraphPin* Exec)
    {
        auto* Clear = Call(UKismetSystemLibrary::StaticClass(), TEXT("K2_ClearTimer")); Link(Self, Pin(Clear, TEXT("Object"))); Literal(Clear, TEXT("FunctionName"), TimerFunction);
        return Set(Chain(Exec, Clear), TEXT("TimerPending"), nullptr, TEXT("false"));
    }
};

UK2Node_FunctionEntry* Function(UBlueprint* BP, const TCHAR* Name, UEdGraph*& Graph)
{
    Graph = FBlueprintEditorUtils::CreateNewGraph(BP, Name, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
    TArray<UK2Node_FunctionEntry*> Entries; Graph->GetNodesOfClass(Entries);
    if (Entries.Num() != 1) return nullptr; Entries[0]->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable); return Entries[0];
}
UK2Node_CustomEvent* Event(UEdGraph* Graph, const TCHAR* Name)
{
    FGraphNodeCreator<UK2Node_CustomEvent> C(*Graph); auto* N = C.CreateNode(); N->CustomFunctionName = Name;
    N->FunctionFlags = FUNC_Public | FUNC_BlueprintCallable; C.Finalize(); return N;
}

#include "OSPlusPracticeBotRange.inl"
#include "OSPlusPracticeBotMove.inl"

FString Build(UBlueprint* BP)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& T)
    { if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, T)) return false; BP->NewVariables.Last().PropertyFlags |= CPF_Transient; return true; };
    for (auto* N : {TEXT("Configured"), TEXT("LastCastAccepted"), TEXT("LastPlaceSucceeded"), TEXT("TimerPending")}) if (!Add(N, Bool())) return TEXT("ERROR: bool fields");
    for (auto* N : {TEXT("Epoch"), TEXT("CastCount"), TEXT("PlaceCount"), TEXT("TimerFireCount"), TEXT("ScheduledGeneration"), TEXT("LastTimerGeneration")}) if (!Add(N, Int())) return TEXT("ERROR: integer fields");
    if (!Add(TEXT("ConfiguredController"), Object(APMPlayerControllerGame::StaticClass())) || !Add(TEXT("ConfiguredBot"), Object(APMCharacter::StaticClass()))) return TEXT("ERROR: context fields");
    if (!AddRangeState(BP)) return TEXT("ERROR: range observer fields");
    if (!AddMoveState(BP)) return TEXT("ERROR: walking fields");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    UEdGraph *ConfigureGraph, *CastGraph, *PlaceGraph, *ScheduleGraph, *CancelGraph;
    auto* Configure = Function(BP, TEXT("OSPlus_Configure"), ConfigureGraph);
    auto* Cast = Function(BP, TEXT("OSPlus_Cast"), CastGraph);
    auto* Place = Function(BP, TEXT("OSPlus_Place"), PlaceGraph);
    auto* Schedule = Function(BP, TEXT("OSPlus_Schedule"), ScheduleGraph);
    auto* Cancel = Function(BP, TEXT("OSPlus_Cancel"), CancelGraph);
    if (!Configure || !Cast || !Place || !Schedule || !Cancel) return TEXT("ERROR: functions");
    Configure->CreateUserDefinedPin(TEXT("Controller"), Object(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("Bot"), Object(APMCharacter::StaticClass()), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("ScopeEpoch"), Int(), EGPD_Output);
    Cast->CreateUserDefinedPin(TEXT("Slot"), Int(), EGPD_Output);
    for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Cast->CreateUserDefinedPin(FName(FString(TEXT("Aim")) + Axis), Real(), EGPD_Output);
    Cast->CreateUserDefinedPin(TEXT("Target"), Object(AActor::StaticClass()), EGPD_Output);
    Cast->CreateUserDefinedPin(TEXT("InputEvent"), Int(), EGPD_Output);
    Cast->CreateUserDefinedPin(TEXT("IsRecast"), Bool(), EGPD_Output);
    Cast->CreateUserDefinedPin(TEXT("Combo"), Int(), EGPD_Output);
    for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Place->CreateUserDefinedPin(Axis, Real(), EGPD_Output);
    Place->CreateUserDefinedPin(TEXT("Yaw"), Real(), EGPD_Output);
    Schedule->CreateUserDefinedPin(TEXT("Seconds"), Real(), EGPD_Output);
    Schedule->CreateUserDefinedPin(TEXT("Generation"), Int(), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    const auto RangeBuild = BuildRange(BP);
    if (!RangeBuild.IsEmpty()) return TEXT("ERROR: range graph: ") + RangeBuild;
    const auto MoveBuild = BuildMove(BP);
    if (!MoveBuild.IsEmpty()) return TEXT("ERROR: walking graph: ") + MoveBuild;

    Builder C{BP, ConfigureGraph}; C.MakeSelf(); auto* CFail = C.Result(false); auto* CPreconditionFail = C.Result(false); auto* CSuccess = C.Result(true);
    auto* Exec = C.Guard(C.Pin(Configure, UEdGraphSchema_K2::PN_Then), C.Not(C.Get(TEXT("Configured"))), CPreconditionFail);
    Exec = C.Guard(Exec, C.Binary(TEXT("Greater_IntInt"), C.Pin(Configure, TEXT("ScopeEpoch")), nullptr, TEXT("0")), CPreconditionFail);
    Exec = C.Set(Exec, TEXT("ConfiguredController"), C.Pin(Configure, TEXT("Controller")));
    Exec = C.Set(Exec, TEXT("ConfiguredBot"), C.Pin(Configure, TEXT("Bot"))); Exec = C.Set(Exec, TEXT("Epoch"), C.Pin(Configure, TEXT("ScopeEpoch")));
    Exec = C.Set(Exec, TEXT("Configured"), nullptr, TEXT("true")); Exec = C.Current(Exec, CFail);
    C.Link(Exec, C.Pin(CSuccess, UEdGraphSchema_K2::PN_Execute));
    // Failed initial admission must release its staged references and allow a
    // later valid Configure. That cleanup is attached to the rejection result.
    auto* FailureInput = C.Pin(CFail, UEdGraphSchema_K2::PN_Execute); auto FailureEdges = FailureInput->LinkedTo; FailureInput->BreakAllPinLinks();
    auto* Cleanup = C.Set(nullptr, TEXT("Configured"), nullptr, TEXT("false"));
    auto* CleanupStart = Cleanup->GetOwningNode()->FindPin(UEdGraphSchema_K2::PN_Execute);
    for (auto* Edge : FailureEdges) C.Link(Edge, CleanupStart);
    Cleanup = C.Set(Cleanup, TEXT("ConfiguredController")); Cleanup = C.Set(Cleanup, TEXT("ConfiguredBot")); C.Link(Cleanup, FailureInput);

    Builder A{BP, CastGraph}; A.MakeSelf(); auto* AFail = A.Result(false);
    Exec = A.Set(A.Pin(Cast, UEdGraphSchema_K2::PN_Then), TEXT("LastCastAccepted"), nullptr, TEXT("false"));
    Exec = A.BotReady(A.Current(Exec, AFail), AFail);
    Exec = A.Guard(Exec, A.Binary(TEXT("GreaterEqual_IntInt"), A.Pin(Cast, TEXT("Slot")), nullptr, TEXT("1")), AFail);
    Exec = A.Guard(Exec, A.Binary(TEXT("LessEqual_IntInt"), A.Pin(Cast, TEXT("Slot")), nullptr, TEXT("5")), AFail);
    Exec = A.Guard(Exec, A.Binary(TEXT("GreaterEqual_IntInt"), A.Pin(Cast, TEXT("InputEvent")), nullptr, TEXT("1")), AFail);
    Exec = A.Guard(Exec, A.Binary(TEXT("LessEqual_IntInt"), A.Pin(Cast, TEXT("InputEvent")), nullptr, TEXT("3")), AFail);
    Exec = A.Guard(Exec, A.Binary(TEXT("GreaterEqual_IntInt"), A.Pin(Cast, TEXT("Combo")), nullptr, TEXT("0")), AFail);
    Exec = A.Guard(Exec, A.Binary(TEXT("LessEqual_IntInt"), A.Pin(Cast, TEXT("Combo")), nullptr, TEXT("32")), AFail);
    for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Exec = A.Bounded(Exec, A.Pin(Cast, FName(FString(TEXT("Aim")) + Axis)), TEXT("-20000"), TEXT("20000"), AFail);
    auto* Aim = A.Vector(Cast, TEXT("Aim")); auto* Bot = A.Get(TEXT("ConfiguredBot"));
    auto* Origin = A.Call(AActor::StaticClass(), TEXT("K2_GetActorLocation"), Bot)->GetReturnValuePin();
    // The arena is planar. Preserve the chosen world point in GlobalCastPosition,
    // but never let differing Core/capsule heights pitch the native cast heading.
    auto* OriginAxes = A.Call(UKismetMathLibrary::StaticClass(), TEXT("BreakVector")); A.Link(Origin, A.Pin(OriginAxes, TEXT("InVec")));
    auto* PlanarAim = A.Call(UKismetMathLibrary::StaticClass(), TEXT("MakeVector"));
    A.Link(A.Pin(Cast, TEXT("AimX")), A.Pin(PlanarAim, TEXT("X"))); A.Link(A.Pin(Cast, TEXT("AimY")), A.Pin(PlanarAim, TEXT("Y"))); A.Link(A.Pin(OriginAxes, TEXT("Z")), A.Pin(PlanarAim, TEXT("Z")));
    auto* Direction = A.Call(UKismetMathLibrary::StaticClass(), TEXT("GetDirectionUnitVector")); A.Link(Origin, A.Pin(Direction, TEXT("From"))); A.Link(PlanarAim->GetReturnValuePin(), A.Pin(Direction, TEXT("To")));
    FGraphNodeCreator<UK2Node_MakeStruct> MakeCreator(*CastGraph); auto* Data = MakeCreator.CreateNode(); Data->StructType = FPMAbilityCastTargetData::StaticStruct(); MakeCreator.Finalize();
    auto* Slot = A.Enum(A.Pin(Cast, TEXT("Slot")), StaticEnum<EAbilitySlot>());
    A.Link(Direction->GetReturnValuePin(), A.Pin(Data, TEXT("NormalizedCastDirection"))); A.Link(Aim, A.Pin(Data, TEXT("GlobalCastPosition")));
    A.Link(Origin, A.Pin(Data, TEXT("CastOrigin"))); A.Link(A.Pin(Cast, TEXT("IsRecast")), A.Pin(Data, TEXT("bIsRecast")));
    A.Link(A.Pin(Cast, TEXT("Combo")), A.Pin(Data, TEXT("CurrentComboCount"))); A.Link(Slot, A.Pin(Data, TEXT("AbilitySlot")));
    A.Link(A.Enum(A.Pin(Cast, TEXT("InputEvent")), StaticEnum<EAbilityInputEvent>()), A.Pin(Data, TEXT("InputEvent")));
    auto* Native = A.Call(APMCharacter::StaticClass(), TEXT("AITryToActivateAbilityInSlot"), Bot);
    A.Link(Slot, A.Pin(Native, TEXT("Slot"))); A.Link(A.Pin(Data, TEXT("PMAbilityCastTargetData")), A.Pin(Native, TEXT("CastData")));
    A.Link(A.Pin(Cast, TEXT("Target")), A.Pin(Native, TEXT("SelectedTarget"))); Exec = A.Chain(Exec, Native);
    Exec = A.Set(Exec, TEXT("LastCastAccepted"), Native->GetReturnValuePin()); Exec = A.Set(Exec, TEXT("CastCount"), A.Binary(TEXT("Add_IntInt"), A.Get(TEXT("CastCount")), nullptr, TEXT("1")));
    A.Link(Exec, A.Pin(A.Result(false, A.Get(TEXT("LastCastAccepted"))), UEdGraphSchema_K2::PN_Execute));

    Builder P{BP, PlaceGraph}; P.MakeSelf(); auto* PFail = P.Result(false);
    Exec = P.Set(P.Pin(Place, UEdGraphSchema_K2::PN_Then), TEXT("LastPlaceSucceeded"), nullptr, TEXT("false"));
    Exec = P.BotReady(P.Current(Exec, PFail), PFail);
    for (auto* Axis : {TEXT("X"), TEXT("Y"), TEXT("Z")}) Exec = P.Bounded(Exec, P.Pin(Place, Axis), TEXT("-20000"), TEXT("20000"), PFail);
    Exec = P.Bounded(Exec, P.Pin(Place, TEXT("Yaw")), TEXT("-360"), TEXT("360"), PFail);
    auto* Rotation = P.Call(UKismetMathLibrary::StaticClass(), TEXT("MakeRotator")); P.Link(P.Pin(Place, TEXT("Yaw")), P.Pin(Rotation, TEXT("Yaw")));
    auto* Teleport = P.Call(AActor::StaticClass(), TEXT("K2_TeleportTo"), P.Get(TEXT("ConfiguredBot")));
    P.Link(P.Vector(Place, TEXT("")), P.Pin(Teleport, TEXT("DestLocation"))); P.Link(Rotation->GetReturnValuePin(), P.Pin(Teleport, TEXT("DestRotation")));
    Exec = P.Chain(Exec, Teleport); Exec = P.Set(Exec, TEXT("LastPlaceSucceeded"), Teleport->GetReturnValuePin());
    Exec = P.Set(Exec, TEXT("PlaceCount"), P.Binary(TEXT("Add_IntInt"), P.Get(TEXT("PlaceCount")), nullptr, TEXT("1")));
    Exec = P.Guard(Exec, P.Get(TEXT("LastPlaceSucceeded")), PFail);
    Exec = P.Chain(Exec, P.Call(AActor::StaticClass(), TEXT("ForceNetUpdate"), P.Get(TEXT("ConfiguredBot"))));
    P.Link(Exec, P.Pin(P.Result(false, P.Get(TEXT("LastPlaceSucceeded"))), UEdGraphSchema_K2::PN_Execute));

    Builder S{BP, ScheduleGraph}; S.MakeSelf(); auto* SFail = S.Result(false);
    Exec = S.Current(S.Pin(Schedule, UEdGraphSchema_K2::PN_Then), SFail);
    // Bot Studio exposes whole milliseconds up to 60000. Zero-duration
    // steps advance directly in the sequence engine without a native timer.
    Exec = S.Bounded(Exec, S.Pin(Schedule, TEXT("Seconds")), TEXT("0.001"), TEXT("60"), SFail);
    Exec = S.Guard(Exec, S.Binary(TEXT("Greater_IntInt"), S.Pin(Schedule, TEXT("Generation")), nullptr, TEXT("0")), SFail);
    Exec = S.ClearTimer(Exec); Exec = S.Set(Exec, TEXT("ScheduledGeneration"), S.Pin(Schedule, TEXT("Generation")));
    Exec = S.Set(Exec, TEXT("TimerPending"), nullptr, TEXT("true"));
    auto* Timer = S.Call(UKismetSystemLibrary::StaticClass(), TEXT("K2_SetTimer")); S.Link(S.Self, S.Pin(Timer, TEXT("Object")));
    S.Literal(Timer, TEXT("FunctionName"), TimerFunction); S.Link(S.Pin(Schedule, TEXT("Seconds")), S.Pin(Timer, TEXT("Time"))); S.Literal(Timer, TEXT("bLooping"), TEXT("false"));
    Exec = S.Chain(Exec, Timer); S.Link(Exec, S.Pin(S.Result(true), UEdGraphSchema_K2::PN_Execute));
    Builder R{BP, CancelGraph}; R.MakeSelf(); Exec = R.ClearTimer(R.Pin(Cancel, UEdGraphSchema_K2::PN_Then)); Exec = R.Chain(Exec, R.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopRange"), R.Self)); Exec = R.Chain(Exec, R.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopMove"), R.Self)); R.Link(Exec, R.Pin(R.Result(true), UEdGraphSchema_K2::PN_Execute));

    auto* RuleEvents = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("BotRuleTimer"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass()); FBlueprintEditorUtils::AddUbergraphPage(BP, RuleEvents);
    auto* Internal = Event(RuleEvents, TimerFunction); auto* Elapsed = Event(RuleEvents, TEXT("OSPlus_TimerElapsed")); Elapsed->CreateUserDefinedPin(TEXT("Generation"), Int(), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder E{BP, RuleEvents}; E.MakeSelf(); Exec = E.Guard(E.Pin(Internal, UEdGraphSchema_K2::PN_Then), E.Get(TEXT("TimerPending")));
    Exec = E.Set(Exec, TEXT("TimerPending"), nullptr, TEXT("false")); Exec = E.Current(Exec);
    auto* Emit = E.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_TimerElapsed"), E.Self); E.Link(E.Get(TEXT("ScheduledGeneration")), E.Pin(Emit, TEXT("Generation"))); E.Chain(Exec, Emit);
    Exec = E.Set(E.Pin(Elapsed, UEdGraphSchema_K2::PN_Then), TEXT("LastTimerGeneration"), E.Pin(Elapsed, TEXT("Generation")));
    E.Set(Exec, TEXT("TimerFireCount"), E.Binary(TEXT("Add_IntInt"), E.Get(TEXT("TimerFireCount")), nullptr, TEXT("1")));
    FGraphNodeCreator<UK2Node_Event> EndCreator(*RuleEvents); auto* End = EndCreator.CreateNode(); End->EventReference.SetExternalMember(TEXT("ReceiveEndPlay"), AActor::StaticClass()); End->bOverrideFunction = true; EndCreator.Finalize();
    Exec = E.ClearTimer(E.Pin(End, UEdGraphSchema_K2::PN_Then)); Exec = E.Chain(Exec, E.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopRange"), E.Self)); Exec = E.Chain(Exec, E.Call(BP->SkeletonGeneratedClass, TEXT("OSPlus_StopMove"), E.Self)); Exec = E.Set(Exec, TEXT("Configured"), nullptr, TEXT("false")); Exec = E.Set(Exec, TEXT("ConfiguredBot")); E.Set(Exec, TEXT("ConfiguredController"));
    for (auto* G : {&C, &A, &P, &S, &R, &E}) if (!G->OK) return TEXT("ERROR: graph: ") + G->Error;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return TEXT("ERROR: bot rules Blueprint compilation failed");
    auto* CDO = BP->GeneratedClass->GetDefaultObject<AActor>(); CDO->PrimaryActorTick.bCanEverTick = true; CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    auto* Replication = FindFProperty<FBoolProperty>(AActor::StaticClass(), TEXT("bReplicates")); if (!Replication) return TEXT("ERROR: actor replication property"); Replication->SetPropertyValue_InContainer(CDO, false);
    CastChecked<UBlueprintGeneratedClass>(BP->GeneratedClass)->UpdateCustomPropertyListForPostConstruction();
    return TEXT("PASS: native bot cast/place and one-shot cancellable timer authored; live native gameplay pending");
}

bool Flag(UObject* O, const TCHAR* Name)
{ auto* P = FindFProperty<FBoolProperty>(O->GetClass(), Name); return P && P->GetPropertyValue_InContainer(O); }
int32 Number(UObject* O, const TCHAR* Name)
{ auto* P = FindFProperty<FIntProperty>(O->GetClass(), Name); return P ? P->GetPropertyValue_InContainer(O) : -1; }
bool Invoke(UObject* O, const TCHAR* Name, TFunctionRef<void(UFunction*, uint8*)> Fill)
{
    auto* F = O->FindFunction(Name); if (!F) return false; FStructOnScope Params(F); Fill(F, Params.GetStructMemory()); O->ProcessEvent(F, Params.GetStructMemory());
    auto* P = FindFProperty<FBoolProperty>(F, TEXT("ReturnValue")); return P && P->GetPropertyValue_InContainer(Params.GetStructMemory());
}
void Integer(UFunction* F, uint8* Data, const TCHAR* Name, int32 Value)
{ if (auto* P = FindFProperty<FIntProperty>(F, Name)) P->SetPropertyValue_InContainer(Data, Value); }
void ObjectParam(UFunction* F, uint8* Data, const TCHAR* Name, UObject* Value)
{ if (auto* P = FindFProperty<FObjectPropertyBase>(F, Name)) P->SetObjectPropertyValue_InContainer(Data, Value); }
void Double(UFunction* F, uint8* Data, const TCHAR* Name, double Value)
{ if (auto* P = FindFProperty<FDoubleProperty>(F, Name)) P->SetPropertyValue_InContainer(Data, Value); }
}

FString UOSPlusPracticeBotRulesAuthoringLibrary::CreatePracticeBotRules()
{
    using namespace PracticeBotRules;
    if (FPackageName::DoesPackageExist(PracticeBotRules::PackagePath) || FindObject<UObject>(nullptr, PracticeBotRules::ObjectPath)) return TEXT("ERROR: bot rules asset exists; inspect without overwriting");
    auto* Package = CreatePackage(PracticeBotRules::PackagePath); auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"), BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP) return TEXT("ERROR: stock Actor asset creation failed"); const auto Result = Build(BP); if (!Result.StartsWith(TEXT("PASS:"))) return Result;
    BP->MarkPackageDirty(); if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: bot rules save failed"); return Result;
}

FString UOSPlusPracticeBotRulesAuthoringLibrary::TestPracticeBotRules()
{
    using namespace PracticeBotRules;
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeBotRules::ObjectPath);
    if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->ParentClass != AActor::StaticClass()) return TEXT("ERROR: saved compiled stock Actor required");
    auto* CDO = BP->GeneratedClass->GetDefaultObject<AActor>();
    if (CDO->GetIsReplicated() || !CDO->PrimaryActorTick.bCanEverTick || CDO->PrimaryActorTick.bStartWithTickEnabled) return TEXT("ERROR: helper must be nonreplicated with movement tick initially disabled");
    FString Failures; auto Check = [&Failures](bool OK, const TCHAR* Label) { if (!OK) Failures += FString(Label) + TEXT("; "); };
    for (auto* Name : {TEXT("OSPlus_Configure"), TEXT("OSPlus_Cast"), TEXT("OSPlus_Place"), TEXT("OSPlus_Schedule"), TEXT("OSPlus_Cancel"), TEXT("OSPlus_InternalTimer"), TEXT("OSPlus_TimerElapsed"), TEXT("OSPlus_ArmRange"), TEXT("OSPlus_StopRange"), TEXT("OSPlus_RangeContains"), TEXT("OSPlus_RangeUpdate"), TEXT("OSPlus_RangeEvent"), TEXT("OSPlus_RangeCoreMoved"), TEXT("OSPlus_RangeBotMoved")}) Check(BP->GeneratedClass->FindFunctionByName(Name) != nullptr, Name);
    // UE4SS callbacks receive UFunction parameters in reflected order. Keep
    // this saved-asset contract paired with the Lua hook-dispatch fixtures.
    TArray<FName> RangeParameters;
    if (auto* RangeEvent = BP->GeneratedClass->FindFunctionByName(TEXT("OSPlus_RangeEvent")))
        for (TFieldIterator<FProperty> It(RangeEvent); It; ++It)
            if (It->HasAnyPropertyFlags(CPF_Parm) && !It->HasAnyPropertyFlags(CPF_ReturnParm)) RangeParameters.Add(It->GetFName());
    const TArray<FName> ExpectedRangeParameters{TEXT("Generation"), TEXT("Episode"), TEXT("Edge"), TEXT("Revision"), TEXT("Core")};
    Check(RangeParameters == ExpectedRangeParameters, TEXT("range event reflected parameter order matches Lua hook"));
    for(auto* Name:{TEXT("OSPlus_StartMove"),TEXT("OSPlus_StopMove"),TEXT("OSPlus_MoveTick"),TEXT("OSPlus_FinishMove"),TEXT("OSPlus_MoveFinished")}) Check(BP->GeneratedClass->FindFunctionByName(Name)!=nullptr,Name);
    TArray<FName> MoveParameters;
    if(auto* MoveEvent=BP->GeneratedClass->FindFunctionByName(TEXT("OSPlus_MoveFinished")))
        for(TFieldIterator<FProperty> It(MoveEvent);It;++It)if(It->HasAnyPropertyFlags(CPF_Parm)&&!It->HasAnyPropertyFlags(CPF_ReturnParm))MoveParameters.Add(It->GetFName());
    Check(MoveParameters==TArray<FName>{TEXT("Generation"),TEXT("Result")},TEXT("move event reflected parameter order matches Lua hook"));
    UWorld::InitializationValues Values; Values.AllowAudioPlayback(false).RequiresHitProxies(false).CreatePhysicsScene(false).CreateNavigation(false).CreateAISystem(false).ShouldSimulatePhysics(false).SetTransactional(false).CreateFXSystem(false);
    auto* World = UWorld::CreateWorld(EWorldType::Game, false, NAME_None, nullptr, true, ERHIFeatureLevel::Num, &Values);
    if (!World || !GEngine) return TEXT("ERROR: isolated test world unavailable"); GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* PC = World->SpawnActor<APMPlayerControllerGame>(Spawn); auto* Bot = World->SpawnActor<APMCharacter>(Spawn);
    auto* BotState = World->SpawnActor<APMPlayerState>(Spawn);
    if (!PC || !Bot || !BotState) { World->DestroyWorld(false); GEngine->DestroyWorldContext(World); return TEXT("ERROR: fixture actors missing"); }
    BotState->SetIsABot(true); Bot->SetPlayerState(BotState);
    PC->SetAsLocalPlayerController(); PC->DebugInPractice = true; Bot->SetActorLocation(FVector(100, 200, 90)); Spawn.Owner = PC;
    auto* Helper = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Helper) { World->DestroyWorld(false); GEngine->DestroyWorldContext(World); return TEXT("ERROR: fixture helper missing"); }
    auto Configure = [&](int32 Epoch) { return Invoke(Helper, TEXT("OSPlus_Configure"), [&](UFunction* F, uint8* D) { ObjectParam(F, D, TEXT("Controller"), PC); ObjectParam(F, D, TEXT("Bot"), Bot); Integer(F, D, TEXT("ScopeEpoch"), Epoch); }); };
    Check(!Configure(0) && !Flag(Helper, TEXT("Configured")), TEXT("epoch rejection"));
    PC->DebugInPractice = false; Check(!Configure(10) && !Flag(Helper, TEXT("Configured")), TEXT("native practice predicate rejection"));
    PC->DebugInPractice = true; Check(Configure(10), TEXT("host admission")); Check(!Configure(11) && Flag(Helper, TEXT("Configured")), TEXT("immutable configured scope"));
    auto Cast = [&](int32 Slot) { return Invoke(Helper, TEXT("OSPlus_Cast"), [&](UFunction* F, uint8* D) { Integer(F, D, TEXT("Slot"), Slot); Integer(F, D, TEXT("InputEvent"), 1); Double(F, D, TEXT("AimX"), 400); Double(F, D, TEXT("AimY"), 200); Double(F, D, TEXT("AimZ"), -60); ObjectParam(F, D, TEXT("Target"), PC); }); };
    Check(Cast(1) && Bot->DebugBotCast.Calls == 1, TEXT("native cast execution"));
    Check(Bot->DebugBotCast.Data.CastOrigin.Equals(FVector(100, 200, 90)) && Bot->DebugBotCast.Data.GlobalCastPosition.Equals(FVector(400, 200, -60)) && Bot->DebugBotCast.Data.NormalizedCastDirection.Equals(FVector(1, 0, 0)) && Bot->DebugBotCast.Data.InputEvent == EAbilityInputEvent::Press && Bot->DebugBotCast.Data.AbilitySlot == EAbilitySlot::Ability1 && Bot->DebugBotCast.Target == PC, TEXT("complete native target-data copy with planar heading"));
    Check(!Cast(0) && Bot->DebugBotCast.Calls == 1 && !Flag(Helper, TEXT("LastCastAccepted")), TEXT("invalid slot rejects before native cast"));
    Bot->DebugBotCast.Accept = false; Check(!Cast(2) && Number(Helper, TEXT("CastCount")) == 2 && !Flag(Helper, TEXT("LastCastAccepted")), TEXT("native false result preserved"));
    PC->SetRole(ROLE_AutonomousProxy); Check(!Cast(1) && Bot->DebugBotCast.Calls == 2, TEXT("guest controller authority rejection")); PC->SetRole(ROLE_Authority);
    auto Schedule = [&](int32 Generation, double Seconds = 0.05) { return Invoke(Helper, TEXT("OSPlus_Schedule"), [&](UFunction* F, uint8* D) { Double(F, D, TEXT("Seconds"), Seconds); Integer(F, D, TEXT("Generation"), Generation); }); };
    // FTimerManager suppresses a second Tick in the same engine frame. The
    // isolated synchronous editor fixture advances/restores only that guard;
    // no editor/game World tick or gameplay role is changed by the cooked BP.
    const uint64 SavedFrameCounter = GFrameCounter;
    auto AdvanceTimer = [&](float Delta = 0.2f) { ++GFrameCounter; World->GetTimerManager().Tick(Delta); };
    Check(Schedule(7) && Flag(Helper, TEXT("TimerPending")), TEXT("scoped one-shot scheduled"));
    Invoke(Helper, TEXT("OSPlus_Cancel"), [](UFunction*, uint8*) {}); AdvanceTimer(); Check(Number(Helper, TEXT("TimerFireCount")) == 0 && !Flag(Helper, TEXT("TimerPending")), TEXT("cancelled timer does not emit"));
    Check(Schedule(8), TEXT("reschedule")); AdvanceTimer(); AdvanceTimer(); Check(Number(Helper, TEXT("TimerFireCount")) == 1 && Number(Helper, TEXT("LastTimerGeneration")) == 8 && !Flag(Helper, TEXT("TimerPending")), TEXT("one-shot exact generation receipt"));
    Check(Schedule(9) && Schedule(10), TEXT("replacement schedule")); AdvanceTimer(); AdvanceTimer(); Check(Number(Helper, TEXT("TimerFireCount")) == 2 && Number(Helper, TEXT("LastTimerGeneration")) == 10, TEXT("replacement cancels old generation"));
    Check(Schedule(12, 0.300), TEXT("300 ms studio wait accepted"));
    AdvanceTimer(0.299f);
    Check(Flag(Helper, TEXT("TimerPending")) && Number(Helper, TEXT("TimerFireCount")) == 2, TEXT("300 ms wait still pending at 299 ms"));
    AdvanceTimer(0.002f);
    Check(!Flag(Helper, TEXT("TimerPending")) && Number(Helper, TEXT("TimerFireCount")) == 3 && Number(Helper, TEXT("LastTimerGeneration")) == 12, TEXT("300 ms wait emits once by 301 ms"));
    Check(Schedule(13, 30.001) && Schedule(14, 60.0), TEXT("long waits through 60000 ms accepted"));
    Check(!Schedule(15, 60.001) && !Schedule(16, 0), TEXT("out-of-range native waits rejected"));
    AdvanceTimer(59.999f);
    Check(Flag(Helper, TEXT("TimerPending")) && Number(Helper, TEXT("TimerFireCount")) == 3, TEXT("long wait remains pending through 59999 ms"));
    AdvanceTimer(0.002f);
    Check(!Flag(Helper, TEXT("TimerPending")) && Number(Helper, TEXT("TimerFireCount")) == 4 && Number(Helper, TEXT("LastTimerGeneration")) == 14, TEXT("maximum wait fires once with preserved generation"));
    GFrameCounter = SavedFrameCounter;
    // Native Character movement delegate fixture, not a manual callback call:
    // the saved BP must really bind/unbind the two admitted actor delegates.
    auto* Core = World->SpawnActor<APMRockCharacter>();
    Check(Core != nullptr, TEXT("range fixture Core"));
    if (Core)
    {
        Bot->SetActorLocation(FVector(100, 200, 90)); Core->SetActorLocation(FVector(500, 200, 140));
        auto Arm = [&](int32 Shape, double X, double Y, double Offset, double Lead, int32 Generation)
        { return Invoke(Helper, TEXT("OSPlus_ArmRange"), [&](UFunction* F, uint8* D) { ObjectParam(F, D, TEXT("Core"), Core); Integer(F,D,TEXT("Generation"),Generation); Integer(F,D,TEXT("NativeSlot"),1); Integer(F,D,TEXT("Shape"),Shape); Double(F,D,TEXT("SizeX"),X); Double(F,D,TEXT("SizeY"),Y); Double(F,D,TEXT("ForwardOffset"),Offset); Double(F,D,TEXT("LeadSeconds"),Lead); }); };
        auto Move = [&](FVector Position)
        { const auto Old = Core->GetActorLocation(); Core->SetActorLocation(Position); Core->OnCharacterMovementUpdated.Broadcast(0.016f,Old,Core->GetVelocity()); };
        auto StopRange = [&]() { return Invoke(Helper,TEXT("OSPlus_StopRange"),[](UFunction*,uint8*){}); };
        Check(!Arm(1,-5,0,0,0,21) && !Flag(Helper,TEXT("RangeActive")), TEXT("invalid prepared radius rejected"));
        Check(!Arm(2,100,181,0,0,21), TEXT("invalid arc half-angle rejected"));
        Check(Arm(1,250,0,0,0.5,21) && Flag(Helper,TEXT("RangeActive")) && !Flag(Helper,TEXT("RangeInside")) && Number(Helper,TEXT("RangeEventCount"))==0, TEXT("outside baseline has no entry"));
        Check(Core->OnCharacterMovementUpdated.IsBound() && Bot->OnCharacterMovementUpdated.IsBound(),TEXT("both native movement delegates bound"));
        Move(FVector(300,200,200));
        Check(Flag(Helper,TEXT("RangeInside")) && Number(Helper,TEXT("LastRangeEdge"))==1 && Number(Helper,TEXT("RangeEpisode"))==1 && Number(Helper,TEXT("RangeCoreMovementCount"))==1,TEXT("fresh planar Core entry edge"));
        Core->GetCharacterMovement()->Velocity=FVector(400,0,0); Move(Core->GetActorLocation());
        Check(Number(Helper,TEXT("LastRangeEdge"))==2 && Flag(Helper,TEXT("RangeWarning")),TEXT("current-velocity projected exit warning"));
        const auto WarnCount=Number(Helper,TEXT("RangeEventCount")); Move(Core->GetActorLocation()); Check(Number(Helper,TEXT("RangeEventCount"))==WarnCount,TEXT("no repeated warning while same forecast holds"));
        const auto BeforeRedirectRevision = Number(Helper,TEXT("RangeRevision")); Core->OnRockKnockedBack.Broadcast(Core,FHitData(),nullptr,nullptr,EKnockBackType::Redirect);
        Check(Number(Helper,TEXT("LastRangeEdge"))==4 && Number(Helper,TEXT("RangeRevision"))>BeforeRedirectRevision && !Flag(Helper,TEXT("RangeWarning")),TEXT("native redirect notification always invalidates forecast"));
        Move(Core->GetActorLocation()); Check(Number(Helper,TEXT("LastRangeEdge"))==2,TEXT("new trajectory can produce a fresh warning"));
        Core->GetCharacterMovement()->Velocity=FVector(-400,0,0); Move(Core->GetActorLocation());
        Check(Number(Helper,TEXT("LastRangeEdge"))==4 && Flag(Helper,TEXT("RangeActive")) && !Flag(Helper,TEXT("RangeWarning")),TEXT("redirect invalidates forecast without retiring observer"));
        Move(FVector(600,200,80)); Check(!Flag(Helper,TEXT("RangeInside")) && Number(Helper,TEXT("LastRangeEdge"))==3,TEXT("actual departure edge"));
        Core->GetCharacterMovement()->Velocity=FVector::ZeroVector;
        Check(StopRange() && !Core->OnCharacterMovementUpdated.IsBound() && !Core->OnRockKnockedBack.IsBound() && !Bot->OnCharacterMovementUpdated.IsBound() && !Flag(Helper,TEXT("RangeActive")),TEXT("only owned range bindings removed"));
        const auto StoppedEvents=Number(Helper,TEXT("RangeEventCount")); Move(FVector(300,200,80)); Check(Number(Helper,TEXT("RangeEventCount"))==StoppedEvents,TEXT("stopped sensor has no callbacks or synthetic retirement"));
        Check(Arm(1,250,0,0,0,22) && Flag(Helper,TEXT("RangeInside")) && Number(Helper,TEXT("RangeEpisode"))==1 && Number(Helper,TEXT("RangeEventCount"))==StoppedEvents,TEXT("inside baseline has no synthetic entry"));
        Bot->OnCharacterMovementUpdated.Broadcast(0.016f,Bot->GetActorLocation(),FVector::ZeroVector); Check(Number(Helper,TEXT("RangeBotMovementCount"))==1,TEXT("native bot movement binding fires"));
        StopRange();
        // Shape math is exercised separately with a fixed direction. A narrow
        // rectangle/arc must reject side/back points that a radial proxy admits.
        auto ContainsPoint = [&](FVector Point)
        { return Invoke(Helper,TEXT("OSPlus_RangeContains"),[&](UFunction* F,uint8* D) { auto V=[&](const TCHAR* N,FVector Value) { auto* P=FindFProperty<FStructProperty>(F,N); if(P && P->Struct==TBaseStructure<FVector>::Get()) *P->ContainerPtrToValuePtr<FVector>(D)=Value; }; V(TEXT("Position"),Point); V(TEXT("Origin"),FVector::ZeroVector); V(TEXT("Direction"),FVector(1,0,0)); }); };
        Check(Arm(0,100,30,40,0,23),TEXT("rectangle admitted"));
        Check(ContainsPoint(FVector(120,20,500)) && !ContainsPoint(FVector(120,31,0)) && !ContainsPoint(FVector(-61,0,0)),TEXT("rectangle dimensions offset and planar height honored")); StopRange();
        Check(Arm(2,100,30,0,0,24),TEXT("arc admitted")); Check(ContainsPoint(FVector(80,20,0)) && !ContainsPoint(FVector(0,80,0)) && !ContainsPoint(FVector(-80,0,0)),TEXT("arc angular aperture honored"));
        Check(Schedule(11),TEXT("timer while range armed")); Check(StopRange() && Flag(Helper,TEXT("TimerPending")),TEXT("range stop preserves action timer"));
        Invoke(Helper,TEXT("OSPlus_Cancel"),[](UFunction*,uint8*){});
        Check(Arm(1,250,0,0,0,25),TEXT("range arm for all cancellation")); Invoke(Helper,TEXT("OSPlus_Cancel"),[](UFunction*,uint8*){}); Check(!Flag(Helper,TEXT("RangeActive")) && !Core->OnCharacterMovementUpdated.IsBound() && !Bot->OnCharacterMovementUpdated.IsBound(),TEXT("Cancel removes range bindings"));
    }
    auto* BotOwner=World->SpawnActor<APMPlayerControllerGame>(Spawn);BotOwner->Possess(Bot);Bot->SetPlayerState(BotState);
    auto Walk=[&](int32 Generation,double X,double Y){return Invoke(Helper,TEXT("OSPlus_StartMove"),[&](UFunction* Fn,uint8* D){Integer(Fn,D,TEXT("Generation"),Generation);Double(Fn,D,TEXT("X"),X);Double(Fn,D,TEXT("Y"),Y);Double(Fn,D,TEXT("Z"),0);});};
    auto TickWalk=[&](double Delta){return Invoke(Helper,TEXT("OSPlus_MoveTick"),[&](UFunction* Fn,uint8* D){Double(Fn,D,TEXT("DeltaSeconds"),Delta);});};
    Check(!Walk(0,800,200)&&!Helper->IsActorTickEnabled(),TEXT("walking generation guard"));
    Check(Walk(101,800,200)&&Flag(Helper,TEXT("MoveActive"))&&Helper->IsActorTickEnabled(),TEXT("walking enables native tick"));
    Check(!Walk(102,200,200),TEXT("walking cannot replace pending command"));
    TickWalk(.1);Check(Bot->GetPendingMovementInputVector().X>1.99&&FMath::Abs(Bot->GetPendingMovementInputVector().Z)<.001,TEXT("walking uses native modifier and planar movement input"));
    Check(Bot->GetActorLocation().Equals(FVector(100,200,90),.01),TEXT("walking does not teleport"));
    Bot->SetActorLocation(FVector(780,200,90));TickWalk(.1);
    Check(!Flag(Helper,TEXT("MoveActive"))&&!Helper->IsActorTickEnabled()&&Number(Helper,TEXT("LastMoveResult"))==1&&Number(Helper,TEXT("LastMoveGeneration"))==101,TEXT("walking completes only within arrival radius"));
    Check(Bot->GetPendingMovementInputVector().IsNearlyZero(),TEXT("arrival consumes stale movement input"));
    Check(Walk(103,1500,200),TEXT("walking restart after arrival"));TickWalk(2.01);
    Check(Number(Helper,TEXT("LastMoveResult"))==2&&!Helper->IsActorTickEnabled(),TEXT("walking blocked deadline stops tick"));
    Check(Walk(104,-1500,200),TEXT("walking timeout setup"));TickWalk(20.01);
    Check(Number(Helper,TEXT("LastMoveResult"))==3&&!Helper->IsActorTickEnabled(),TEXT("walking total deadline stops tick"));
    Check(Walk(105,-1500,200),TEXT("walking cancellation setup"));TickWalk(.1);Invoke(Helper,TEXT("OSPlus_Cancel"),[](UFunction*,uint8*){});
    Check(!Flag(Helper,TEXT("MoveActive"))&&!Helper->IsActorTickEnabled()&&Bot->GetPendingMovementInputVector().IsNearlyZero(),TEXT("cancel stops walking and clears input"));
    Check(Walk(106,-1500,200),TEXT("walking authority setup"));PC->DebugInPractice=false;TickWalk(.1);
    Check(Number(Helper,TEXT("LastMoveResult"))==4&&!Helper->IsActorTickEnabled(),TEXT("walking scope loss stops tick"));PC->DebugInPractice=true;
    Check(!Helper->IsActorTickEnabled(), TEXT("no idle actor tick"));
    World->DestroyWorld(false); GEngine->DestroyWorldContext(World);
    return Failures.IsEmpty() ? TEXT("PASS: saved BP authority guards, planar cast ABI, cancellable timer, exact-shape range math and scoped native movement bindings; live gameplay pending") : TEXT("ERROR: ") + Failures;
}
