#include "OSPlusDebugAuthoringLibrary.h"

#include "CoreHitSchema.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "K2Node_AddDelegate.h"
#include "K2Node_CallFunction.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_Event.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_RemoveDelegate.h"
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
#include "NiagaraComponent.h"
#include "PracticeEffectsSchema.h"
#include "UObject/UnrealType.h"

namespace PracticeCore
{
constexpr const TCHAR* EffectsObject = TEXT("/Game/Mods/OSPlusDebugPracticeEffects/ModActor.ModActor");
constexpr const TCHAR* ConfigureName = TEXT("OSPlusDebug_ConfigureCore");
constexpr const TCHAR* ConfigureTrailName = TEXT("OSPlusDebug_ConfigureCoreTrail");
constexpr const TCHAR* StopName = TEXT("OSPlusDebug_StopCore");
constexpr const TCHAR* HitName = TEXT("OSPlusDebug_CoreKnockedBack");
constexpr const TCHAR* InvulnerabilityName = TEXT("OSPlusDebug_CoreInvulnerabilityChanged");
constexpr const TCHAR* InvulnerabilityForwardName = TEXT("OSPlusDebug_CoreInvulnerabilityCosmetic");
constexpr const TCHAR* EndPlayName = TEXT("OSPlusDebug_CoreEndPlay");
constexpr const TCHAR* EndPlayForwardName = TEXT("OSPlusDebug_CoreEndPlayCosmetic");
constexpr const TCHAR* GraphName = TEXT("OSPlusDebugCoreGraph");

struct TeleportEvent
{
    const TCHAR* Property;
    const TCHAR* Handler;
    const TCHAR* Forward;
    const TCHAR* CounterPrefix;
    bool HasTransform;
};
const TeleportEvent TeleportEvents[] = {
    {TEXT("OnBeginTeleport"), TEXT("OSPlusDebug_CoreBeginTeleport"), TEXT("OSPlusDebug_CoreBeginTeleportCosmetic"), TEXT("CoreBeginTeleport"), true},
    {TEXT("OnTeleportSucceeded"), TEXT("OSPlusDebug_CoreTeleportSucceeded"), TEXT("OSPlusDebug_CoreTeleportSucceededCosmetic"), TEXT("CoreTeleportSucceeded"), false},
    {TEXT("OnTeleportFailed"), TEXT("OSPlusDebug_CoreTeleportFailed"), TEXT("OSPlusDebug_CoreTeleportFailedCosmetic"), TEXT("CoreTeleportFailed"), true},
};

FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Object;
    Type.PinSubCategoryObject = Class;
    return Type;
}

bool AddState(UBlueprint* BP, bool ControlOnly)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& Type, const TCHAR* Default = TEXT(""))
    {
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, Type, Default)) return false;
        BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
        return true;
    };
    FEdGraphPinType Bool; Bool.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType Int; Int.PinCategory = UEdGraphSchema_K2::PC_Int;
    if (!Add(TEXT("CoreController"), ObjectType(APMPlayerControllerGame::StaticClass()))
        || !Add(TEXT("ConfiguredCore"), ObjectType(APMRockCharacter::StaticClass()))
        || !Add(TEXT("CoreTrailComponent"), ObjectType(UNiagaraComponent::StaticClass()))
        || !Add(TEXT("CoreActive"), Bool, TEXT("false"))
        || !Add(TEXT("CoreTrailActive"), Bool, TEXT("false"))
        || !Add(TEXT("CoreInvulnerabilityBusy"), Bool, TEXT("false"))
        || !Add(TEXT("CoreTeleportBusy"), Bool, TEXT("false"))
        || !Add(TEXT("CoreBusy"), Bool, TEXT("false"))) return false;
    for (const auto* Name : {TEXT("CoreConfigureCount"), TEXT("CoreStopCount"), TEXT("CoreCallbackCount"),
        TEXT("CoreAttemptCount"), TEXT("CoreSuccessCount"), TEXT("CoreReentrySkips"), TEXT("CoreLastResult"),
        TEXT("CoreTrailConfigureCount"), TEXT("CoreTrailUpdateCount"),
        TEXT("CoreInvulnerabilityCallbackCount"), TEXT("CoreInvulnerabilityAttemptCount"),
        TEXT("CoreInvulnerabilityForwardCount"), TEXT("CoreInvulnerabilityReentrySkips")})
        if (!Add(Name, Int, TEXT("0"))) return false;
    if (!Add(TEXT("CoreEndPlayCallbackCount"), Int, TEXT("0")) || !Add(TEXT("CoreEndPlayForwardCount"), Int, TEXT("0"))) return false;
    for (const auto& Definition : TeleportEvents)
        for (const auto* Suffix : {TEXT("CallbackCount"), TEXT("AttemptCount"), TEXT("ForwardCount"), TEXT("ReentrySkips")})
            if (!Add(*(FString(Definition.CounterPrefix) + Suffix), Int, TEXT("0"))) return false;
    if (ControlOnly)
    {
        FEdGraphPinType Enum; Enum.PinCategory = UEdGraphSchema_K2::PC_Byte;
        Enum.PinSubCategoryObject = StaticEnum<ECoreInvulnerabilityType>();
        if (!Add(TEXT("ControlInvulnerabilityType"), Enum)
            || !Add(TEXT("ControlInvulnerabilityPlayer"), ObjectType(APMPlayerState::StaticClass()))
            || !Add(TEXT("ControlInvulnerabilityCore"), ObjectType(APMRockCharacter::StaticClass()))) return false;
        FEdGraphPinType Vector; Vector.PinCategory = UEdGraphSchema_K2::PC_Struct; Vector.PinSubCategoryObject = TBaseStructure<FVector>::Get();
        FEdGraphPinType Rotator; Rotator.PinCategory = UEdGraphSchema_K2::PC_Struct; Rotator.PinSubCategoryObject = TBaseStructure<FRotator>::Get();
        if (!Add(TEXT("ControlTeleportLocation"), Vector) || !Add(TEXT("ControlTeleportRotation"), Rotator)
            || !Add(TEXT("ControlTeleportInstigator"), ObjectType(AActor::StaticClass()))
            || !Add(TEXT("ControlTeleportCore"), ObjectType(APMRockCharacter::StaticClass()))) return false;
    }
    return true;
}

// Only engine graph nodes are emitted. The test uses this same binding and
// forwarding builder in an unsaved transient Blueprint, without world guards.
// The saved extension always passes GuardWorld=true.
struct Builder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    bool OK = true;
    FString Errors;
    int32 X = 200;
    int32 Y = 0;
    UEdGraphPin* Self = nullptr;

    template<class T> T* Node()
    {
        FGraphNodeCreator<T> Creator(*Graph);
        auto* Value = Creator.CreateNode();
        Value->NodePosX = X; Value->NodePosY = Y; X += 240;
        Creator.Finalize();
        return Value;
    }
    UEdGraphPin* Pin(UEdGraphNode* NodeValue, FName Name)
    {
        auto* Value = NodeValue ? NodeValue->FindPin(Name) : nullptr;
        if (!Value) { OK = false; Errors += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(NodeValue), *Name.ToString()); }
        return Value;
    }
    void Link(UEdGraphPin* Out, UEdGraphPin* In)
    {
        if (!Out || !In || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Out, In))
        {
            OK = false;
            Errors += FString::Printf(TEXT("Link %s.%s -> %s.%s; "),
                Out ? *GetNameSafe(Out->GetOwningNode()) : TEXT("null"), Out ? *Out->PinName.ToString() : TEXT("null"),
                In ? *GetNameSafe(In->GetOwningNode()) : TEXT("null"), In ? *In->PinName.ToString() : TEXT("null"));
        }
    }
    UK2Node_CallFunction* Call(UClass* Owner, const TCHAR* Name, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
        auto* Value = Creator.CreateNode();
        auto* Fn = Owner->FindFunctionByName(Name);
        if (Fn) Value->SetFromFunction(Fn);
        else { OK = false; Errors += FString::Printf(TEXT("Missing function %s.%s; "), *Owner->GetName(), Name); }
        Value->NodePosX = X; Value->NodePosY = Y; X += 240;
        Creator.Finalize();
        if (Target) Link(Target, Pin(Value, UEdGraphSchema_K2::PN_Self));
        if (auto* World = Value->FindPin(TEXT("WorldContextObject"))) Link(Self, World);
        return Value;
    }
    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* CallNode)
    {
        Link(Exec, CallNode->GetExecPin()); return CallNode->GetThenPin();
    }
    UEdGraphPin* Get(const TCHAR* Name, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* Value = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, Y+180), Graph,
            Name, Owner ? Owner : BP->SkeletonGeneratedClass);
        X += 240;
        if (Target) Link(Target, Pin(Value, UEdGraphSchema_K2::PN_Self));
        return Value->GetValuePin();
    }
    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Source = nullptr, const TCHAR* Literal = nullptr)
    {
        auto* Value = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X, Y), Graph, Name, BP->SkeletonGeneratedClass);
        X += 240; Link(Exec, Value->GetExecPin());
        if (Source) Link(Source, Pin(Value, Name));
        if (Literal) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*Pin(Value, Name), Literal);
        return Value->GetThenPin();
    }
    UEdGraphPin* Increment(UEdGraphPin* Exec, const TCHAR* Name)
    {
        auto* Add = Call(UKismetMathLibrary::StaticClass(), TEXT("Add_IntInt"));
        Link(Get(Name), Pin(Add, TEXT("A"))); Pin(Add, TEXT("B"))->DefaultValue = TEXT("1");
        return Set(Exec, Name, Add->GetReturnValuePin());
    }
    UEdGraphPin* Equal(UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* Fn = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
        Link(A, Pin(Fn, TEXT("A"))); Link(B, Pin(Fn, TEXT("B"))); return Fn->GetReturnValuePin();
    }
    UEdGraphPin* CastObject(UEdGraphPin* Object, UClass* Class)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> Creator(*Graph);
        auto* Cast = Creator.CreateNode(); Cast->TargetType = Class;
        Cast->NodePosX = X; Cast->NodePosY = Y+180; X += 240;
        Creator.Finalize(); Cast->SetPurity(true);
        Link(Object, Cast->GetCastSourcePin()); return Cast->GetCastResultPin();
    }
    UK2Node_IfThenElse* Branch(UEdGraphPin* Exec, UEdGraphPin* Condition)
    {
        auto* Value = Node<UK2Node_IfThenElse>(); Link(Exec, Value->GetExecPin());
        Link(Condition, Value->GetConditionPin()); return Value;
    }
    UEdGraphPin* IsValid(UEdGraphPin* Object)
    {
        auto* Fn = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
        Link(Object, Pin(Fn, TEXT("Object"))); return Fn->GetReturnValuePin();
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, int32 Code)
    {
        auto* Check = Branch(Exec, Condition);
        auto* Fail = Set(Check->GetElsePin(), TEXT("CoreLastResult"), nullptr, *FString::FromInt(Code));
        Chain(Fail, Call(BP->SkeletonGeneratedClass, StopName, Self));
        return Check->GetThenPin();
    }
    UEdGraphPin* LocalCore(UEdGraphPin* Exec, UEdGraphPin* PC, UEdGraphPin* Core)
    {
        Exec = Guard(Exec, IsValid(PC), 10);
        auto* Current = Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
        Pin(Current, TEXT("PlayerIndex"))->DefaultValue = TEXT("0");
        Exec = Guard(Exec, Equal(PC, Current->GetReturnValuePin()), 11);
        Exec = Guard(Exec, Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin(), 12);
        auto* Level = Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
        Pin(Level, TEXT("bRemovePrefixString"))->DefaultValue = TEXT("true"); Exec = Chain(Exec, Level);
        auto* Name = Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        Link(Level->GetReturnValuePin(), Pin(Name, TEXT("A"))); Pin(Name, TEXT("B"))->DefaultValue = TEXT("GameMapPractice");
        Exec = Guard(Exec, Name->GetReturnValuePin(), 13);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin(), 14);
        Exec = Guard(Exec, Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin(), 15);
        auto* PS = CastObject(Get(TEXT("PlayerState"), AController::StaticClass(), PC), APMPlayerState::StaticClass());
        Exec = Guard(Exec, IsValid(PS), 16);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin(), 17);
        Exec = Guard(Exec, Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin(), 18);
        Exec = Guard(Exec, IsValid(Core), 20);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), Core)->GetReturnValuePin(), 21);
        auto* GS = CastObject(Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"))->GetReturnValuePin(), APMGameState::StaticClass());
        Exec = Guard(Exec, IsValid(GS), 22);
        return Guard(Exec, Equal(Core, Get(TEXT("CurrentRock"), APMGameState::StaticClass(), GS)), 23);
    }
};

UK2Node_CustomEvent* Event(UEdGraph* Graph, const TCHAR* Name, int32 Y)
{
    FGraphNodeCreator<UK2Node_CustomEvent> Creator(*Graph);
    auto* Value = Creator.CreateNode(); Value->CustomFunctionName = Name; Value->NodePosY = Y;
    Creator.Finalize(); return Value;
}

bool BuildGraph(UBlueprint* BP, bool GuardWorld, FString& Error)
{
    if (!AddState(BP, !GuardWorld)) { Error = TEXT("Core state variables could not be added"); return false; }
    auto* Property = FindFProperty<FMulticastDelegateProperty>(APMRockCharacter::StaticClass(), TEXT("OnRockKnockedBack"));
    auto* InvulnerabilityProperty = FindFProperty<FMulticastDelegateProperty>(APMRockCharacter::StaticClass(), TEXT("OnInvulnerabilityStateChanged"));
    auto* EndPlayProperty = FindFProperty<FMulticastDelegateProperty>(AActor::StaticClass(), TEXT("OnEndPlay"));
    if (!Property || !Property->SignatureFunction || !InvulnerabilityProperty || !InvulnerabilityProperty->SignatureFunction)
        { Error = TEXT("Native core delegate schemas missing"); return false; }
    if (!EndPlayProperty || !EndPlayProperty->SignatureFunction) { Error = TEXT("Native actor EndPlay signature missing"); return false; }
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, GraphName, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Configure = Event(Graph, ConfigureName, 0);
    Configure->CreateUserDefinedPin(TEXT("Controller"), ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("Core"), ObjectType(APMRockCharacter::StaticClass()), EGPD_Output);
    auto* Stop = Event(Graph, StopName, 800);
    auto* ConfigureTrail = Event(Graph, ConfigureTrailName, 2400);
    ConfigureTrail->CreateUserDefinedPin(TEXT("Component"), ObjectType(UNiagaraComponent::StaticClass()), EGPD_Output);
    FGraphNodeCreator<UK2Node_Event> TickCreator(*Graph);
    auto* Tick = TickCreator.CreateNode();
    Tick->EventReference.SetExternalMember(TEXT("ReceiveTick"), AActor::StaticClass());
    Tick->bOverrideFunction = true; Tick->NodePosY = 3200;
    TickCreator.Finalize();
    auto* Hit = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 1600), Graph, HitName, Property->SignatureFunction, false);
    auto* Invulnerability = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 4000), Graph,
        InvulnerabilityName, InvulnerabilityProperty->SignatureFunction, false);
    auto* InvulnerabilityForward = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 4800), Graph,
        InvulnerabilityForwardName, InvulnerabilityProperty->SignatureFunction, false);
    if (!Hit || !Invulnerability || !InvulnerabilityForward) { Error = TEXT("Typed core events could not be created"); return false; }
    // Exact original enum + const PS first, then the admitted source core. No
    // FHitData crosses this helper event and no game BP function is imported.
    InvulnerabilityForward->CreateUserDefinedPin(TEXT("Core"), ObjectType(APMRockCharacter::StaticClass()), EGPD_Output);
    auto* EndPlay = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 10400), Graph, EndPlayName, EndPlayProperty->SignatureFunction, false);
    auto* EndPlayForward = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 11200), Graph, EndPlayForwardName, EndPlayProperty->SignatureFunction, false);
    if (!EndPlay || !EndPlayForward) { Error = TEXT("Typed EndPlay events missing"); return false; }
    FGraphNodeCreator<UK2Node_AddDelegate> EndAddCreator(*Graph);
    auto* EndAdd = EndAddCreator.CreateNode(); EndAdd->SetFromProperty(EndPlayProperty, false, AActor::StaticClass()); EndAddCreator.Finalize();
    FGraphNodeCreator<UK2Node_RemoveDelegate> EndRemoveCreator(*Graph);
    auto* EndRemove = EndRemoveCreator.CreateNode(); EndRemove->SetFromProperty(EndPlayProperty, false, AActor::StaticClass()); EndRemoveCreator.Finalize();
    struct TeleportNodes { UK2Node_CustomEvent* Handler; UK2Node_CustomEvent* Forward; UK2Node_AddDelegate* Add; UK2Node_RemoveDelegate* Remove; };
    TArray<TeleportNodes> Teleports;
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(TeleportEvents); ++Index)
    {
        const auto& Definition = TeleportEvents[Index];
        auto* TeleportProperty = FindFProperty<FMulticastDelegateProperty>(APMRockCharacter::StaticClass(), Definition.Property);
        if (!TeleportProperty || !TeleportProperty->SignatureFunction) { Error = TEXT("Native teleport signature missing"); return false; }
        auto* Handler = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 5600 + Index * 1600), Graph, Definition.Handler, TeleportProperty->SignatureFunction, false);
        auto* Forward = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 6400 + Index * 1600), Graph, Definition.Forward, TeleportProperty->SignatureFunction, false);
        if (!Handler || !Forward) { Error = TEXT("Typed teleport events missing"); return false; }
        Forward->CreateUserDefinedPin(TEXT("Core"), ObjectType(APMRockCharacter::StaticClass()), EGPD_Output);
        FGraphNodeCreator<UK2Node_AddDelegate> AddCreator(*Graph);
        auto* Add = AddCreator.CreateNode(); Add->SetFromProperty(TeleportProperty, false, APMRockCharacter::StaticClass()); AddCreator.Finalize();
        FGraphNodeCreator<UK2Node_RemoveDelegate> RemoveCreator(*Graph);
        auto* Remove = RemoveCreator.CreateNode(); Remove->SetFromProperty(TeleportProperty, false, APMRockCharacter::StaticClass()); RemoveCreator.Finalize();
        Teleports.Add({Handler, Forward, Add, Remove});
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP, Graph}; G.Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);

    FGraphNodeCreator<UK2Node_AddDelegate> AddCreator(*Graph);
    auto* Add = AddCreator.CreateNode(); Add->SetFromProperty(Property, false, APMRockCharacter::StaticClass());
    Add->NodePosX = 7200; AddCreator.Finalize();
    FGraphNodeCreator<UK2Node_RemoveDelegate> RemoveCreator(*Graph);
    auto* Remove = RemoveCreator.CreateNode(); Remove->SetFromProperty(Property, false, APMRockCharacter::StaticClass());
    Remove->NodePosX = 1400; Remove->NodePosY = 800; RemoveCreator.Finalize();
    G.Link(Hit->FindPin(UK2Node_Event::DelegateOutputName), Add->GetDelegatePin());
    G.Link(Hit->FindPin(UK2Node_Event::DelegateOutputName), Remove->GetDelegatePin());
    FGraphNodeCreator<UK2Node_AddDelegate> InvAddCreator(*Graph);
    auto* InvAdd = InvAddCreator.CreateNode(); InvAdd->SetFromProperty(InvulnerabilityProperty, false, APMRockCharacter::StaticClass());
    InvAdd->NodePosX = 7500; InvAddCreator.Finalize();
    FGraphNodeCreator<UK2Node_RemoveDelegate> InvRemoveCreator(*Graph);
    auto* InvRemove = InvRemoveCreator.CreateNode(); InvRemove->SetFromProperty(InvulnerabilityProperty, false, APMRockCharacter::StaticClass());
    InvRemove->NodePosX = 1650; InvRemove->NodePosY = 800; InvRemoveCreator.Finalize();
    G.Link(Invulnerability->FindPin(UK2Node_Event::DelegateOutputName), InvAdd->GetDelegatePin());
    G.Link(Invulnerability->FindPin(UK2Node_Event::DelegateOutputName), InvRemove->GetDelegatePin());
    G.Link(EndPlay->FindPin(UK2Node_Event::DelegateOutputName), EndAdd->GetDelegatePin());
    G.Link(EndPlay->FindPin(UK2Node_Event::DelegateOutputName), EndRemove->GetDelegatePin());
    for (const auto& Nodes : Teleports)
    {
        G.Link(Nodes.Handler->FindPin(UK2Node_Event::DelegateOutputName), Nodes.Add->GetDelegatePin());
        G.Link(Nodes.Handler->FindPin(UK2Node_Event::DelegateOutputName), Nodes.Remove->GetDelegatePin());
    }

    auto* Exec = G.Chain(Configure->FindPin(UEdGraphSchema_K2::PN_Then), G.Call(BP->SkeletonGeneratedClass, StopName, G.Self));
    auto* PC = Configure->FindPin(TEXT("Controller")); auto* Core = Configure->FindPin(TEXT("Core"));
    if (GuardWorld) Exec = G.LocalCore(Exec, PC, Core);
    else Exec = G.Guard(Exec, G.IsValid(Core), 20);
    Exec = G.Set(Exec, TEXT("CoreController"), PC); Exec = G.Set(Exec, TEXT("ConfiguredCore"), Core);
    G.Link(Exec, Add->GetExecPin()); G.Link(Core, Add->FindPin(UEdGraphSchema_K2::PN_Self));
    G.Link(Add->GetThenPin(), InvAdd->GetExecPin()); G.Link(Core, InvAdd->FindPin(UEdGraphSchema_K2::PN_Self));
    Exec = InvAdd->GetThenPin();
    for (const auto& Nodes : Teleports)
    {
        G.Link(Exec, Nodes.Add->GetExecPin()); G.Link(Core, Nodes.Add->FindPin(UEdGraphSchema_K2::PN_Self)); Exec = Nodes.Add->GetThenPin();
    }
    G.Link(Exec, EndAdd->GetExecPin()); G.Link(Core, EndAdd->FindPin(UEdGraphSchema_K2::PN_Self)); Exec = EndAdd->GetThenPin();
    Exec = G.Set(Exec, TEXT("CoreActive"), nullptr, TEXT("true"));
    Exec = G.Increment(Exec, TEXT("CoreConfigureCount")); G.Set(Exec, TEXT("CoreLastResult"), nullptr, TEXT("0"));

    G.X = 200; G.Y = 800;
    Exec = G.Set(Stop->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("CoreActive"), nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("CoreTrailActive"), nullptr, TEXT("false"));
    auto* DisableTick = G.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), G.Self);
    G.Pin(DisableTick, TEXT("bEnabled"))->DefaultValue = TEXT("false");
    Exec = G.Chain(Exec, DisableTick);
    Exec = G.Set(Exec, TEXT("CoreTrailComponent"));
    Exec = G.Set(Exec, TEXT("CoreInvulnerabilityBusy"), nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("CoreTeleportBusy"), nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("CoreBusy"), nullptr, TEXT("false")); Exec = G.Increment(Exec, TEXT("CoreStopCount"));
    Core = G.Get(TEXT("ConfiguredCore")); auto* HaveCore = G.Branch(Exec, G.IsValid(Core));
    G.Link(HaveCore->GetThenPin(), Remove->GetExecPin()); G.Link(Core, Remove->FindPin(UEdGraphSchema_K2::PN_Self));
    G.Link(Remove->GetThenPin(), InvRemove->GetExecPin()); G.Link(Core, InvRemove->FindPin(UEdGraphSchema_K2::PN_Self));
    auto* RemoveTail = InvRemove->GetThenPin();
    for (const auto& Nodes : Teleports)
    {
        G.Link(RemoveTail, Nodes.Remove->GetExecPin()); G.Link(Core, Nodes.Remove->FindPin(UEdGraphSchema_K2::PN_Self)); RemoveTail = Nodes.Remove->GetThenPin();
    }
    G.Link(RemoveTail, EndRemove->GetExecPin()); G.Link(Core, EndRemove->FindPin(UEdGraphSchema_K2::PN_Self)); RemoveTail = EndRemove->GetThenPin();
    for (auto* Tail : {RemoveTail, HaveCore->GetElsePin()})
        G.Set(G.Set(Tail, TEXT("ConfiguredCore")), TEXT("CoreController"));

    G.X = 200; G.Y = 1600;
    Exec = G.Increment(Hit->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("CoreCallbackCount"));
    Exec = G.Branch(Exec, G.Get(TEXT("CoreActive")))->GetThenPin();
    auto* Reentry = G.Branch(Exec, G.Get(TEXT("CoreBusy")));
    G.Increment(Reentry->GetThenPin(), TEXT("CoreReentrySkips")); Exec = Reentry->GetElsePin();
    Core = G.Get(TEXT("ConfiguredCore")); PC = G.Get(TEXT("CoreController"));
    Exec = G.Guard(Exec, G.Equal(Hit->FindPin(TEXT("Core")), Core), 30);
    if (GuardWorld) Exec = G.LocalCore(Exec, PC, Core);
    else Exec = G.Guard(Exec, G.IsValid(Core), 20);
    Exec = G.Set(Exec, TEXT("CoreBusy"), nullptr, TEXT("true"));
    Exec = G.Increment(Exec, TEXT("CoreAttemptCount"));
    auto* Restore = G.Call(APMRockCharacter::StaticClass(), TEXT("SpawnHitEffects"), Core);
    G.Link(Hit->FindPin(TEXT("InstigatingActor")), G.Pin(Restore, TEXT("InstigatingActor")));
    G.Link(Hit->FindPin(TEXT("Data")), G.Pin(Restore, TEXT("HitData")));
    G.Link(Hit->FindPin(TEXT("KnockBackType")), G.Pin(Restore, TEXT("KnockBackType")));
    Exec = G.Chain(Exec, Restore);
    Exec = G.Set(Exec, TEXT("CoreBusy"), nullptr, TEXT("false"));
    Exec = G.Increment(Exec, TEXT("CoreSuccessCount")); G.Set(Exec, TEXT("CoreLastResult"), nullptr, TEXT("1"));

    // The native OnRep broadcasts this delegate even on authority. We consume
    // that existing notification; never replay OnRep or its gameplay effects.
    G.X = 200; G.Y = 4000;
    Exec = G.Increment(Invulnerability->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("CoreInvulnerabilityCallbackCount"));
    Exec = G.Branch(Exec, G.Get(TEXT("CoreActive")))->GetThenPin();
    auto* InvReentry = G.Branch(Exec, G.Get(TEXT("CoreInvulnerabilityBusy")));
    G.Increment(InvReentry->GetThenPin(), TEXT("CoreInvulnerabilityReentrySkips")); Exec = InvReentry->GetElsePin();
    Core = G.Get(TEXT("ConfiguredCore")); PC = G.Get(TEXT("CoreController"));
    if (GuardWorld) Exec = G.LocalCore(Exec, PC, Core);
    else Exec = G.Guard(Exec, G.IsValid(Core), 20);
    Exec = G.Set(Exec, TEXT("CoreInvulnerabilityBusy"), nullptr, TEXT("true"));
    Exec = G.Increment(Exec, TEXT("CoreInvulnerabilityAttemptCount"));
    auto* Forward = G.Call(BP->SkeletonGeneratedClass, InvulnerabilityForwardName, G.Self);
    G.Link(Invulnerability->FindPin(TEXT("Type")), G.Pin(Forward, TEXT("Type")));
    G.Link(Invulnerability->FindPin(TEXT("InstigatingPlayer")), G.Pin(Forward, TEXT("InstigatingPlayer")));
    G.Link(Core, G.Pin(Forward, TEXT("Core")));
    Exec = G.Chain(Exec, Forward);
    G.Set(Exec, TEXT("CoreInvulnerabilityBusy"), nullptr, TEXT("false"));

    G.X = 200; G.Y = 4800;
    Exec = G.Increment(InvulnerabilityForward->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("CoreInvulnerabilityForwardCount"));
    if (!GuardWorld)
    {
        // Unsaved editor-only payload fixture. Saved graphs retain no extra
        // instigator field; runtime delivery is the exact /Game POST callback.
        Exec = G.Set(Exec, TEXT("ControlInvulnerabilityType"), InvulnerabilityForward->FindPin(TEXT("Type")));
        Exec = G.Set(Exec, TEXT("ControlInvulnerabilityPlayer"), InvulnerabilityForward->FindPin(TEXT("InstigatingPlayer")));
        G.Set(Exec, TEXT("ControlInvulnerabilityCore"), InvulnerabilityForward->FindPin(TEXT("Core")));
    }

    for (int32 Index = 0; Index < Teleports.Num(); ++Index)
    {
        const auto& Nodes = Teleports[Index]; const auto& Definition = TeleportEvents[Index];
        const FString Prefix = Definition.CounterPrefix;
        G.X = 200; G.Y = 5600 + Index * 1600;
        Exec = G.Increment(Nodes.Handler->FindPin(UEdGraphSchema_K2::PN_Then), *(Prefix + TEXT("CallbackCount")));
        Exec = G.Branch(Exec, G.Get(TEXT("CoreActive")))->GetThenPin();
        auto* TeleportReentry = G.Branch(Exec, G.Get(TEXT("CoreTeleportBusy")));
        G.Increment(TeleportReentry->GetThenPin(), *(Prefix + TEXT("ReentrySkips"))); Exec = TeleportReentry->GetElsePin();
        Core = G.Get(TEXT("ConfiguredCore")); PC = G.Get(TEXT("CoreController"));
        if (GuardWorld) Exec = G.LocalCore(Exec, PC, Core); else Exec = G.Guard(Exec, G.IsValid(Core), 20);
        Exec = G.Set(Exec, TEXT("CoreTeleportBusy"), nullptr, TEXT("true"));
        Exec = G.Increment(Exec, *(Prefix + TEXT("AttemptCount")));
        auto* TeleportForward = G.Call(BP->SkeletonGeneratedClass, Definition.Forward, G.Self);
        G.Link(Nodes.Handler->FindPin(TEXT("TeleportInstigator")), G.Pin(TeleportForward, TEXT("TeleportInstigator")));
        G.Link(Core, G.Pin(TeleportForward, TEXT("Core")));
        if (Definition.HasTransform)
            for (const auto* Field : {TEXT("IntendedLocation"), TEXT("IntendedRotation")})
                G.Link(Nodes.Handler->FindPin(Field), G.Pin(TeleportForward, Field));
        Exec = G.Chain(Exec, TeleportForward); G.Set(Exec, TEXT("CoreTeleportBusy"), nullptr, TEXT("false"));
        G.X = 200; G.Y = 6400 + Index * 1600;
        Exec = G.Increment(Nodes.Forward->FindPin(UEdGraphSchema_K2::PN_Then), *(Prefix + TEXT("ForwardCount")));
        if (!GuardWorld)
        {
            Exec = G.Set(Exec, TEXT("ControlTeleportInstigator"), Nodes.Forward->FindPin(TEXT("TeleportInstigator")));
            Exec = G.Set(Exec, TEXT("ControlTeleportCore"), Nodes.Forward->FindPin(TEXT("Core")));
            if (Definition.HasTransform)
            {
                Exec = G.Set(Exec, TEXT("ControlTeleportLocation"), Nodes.Forward->FindPin(TEXT("IntendedLocation")));
                G.Set(Exec, TEXT("ControlTeleportRotation"), Nodes.Forward->FindPin(TEXT("IntendedRotation")));
            }
        }
    }

    // EndPlay is before core garbage marking. Only this exact recorded actor
    // may reach cleanup while destroying; no live-current-core guard here.
    G.X = 200; G.Y = 10400;
    Exec = G.Increment(EndPlay->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("CoreEndPlayCallbackCount"));
    Exec = G.Branch(Exec, G.Get(TEXT("CoreActive")))->GetThenPin();
    Exec = G.Guard(Exec, G.Equal(EndPlay->FindPin(TEXT("Actor")), G.Get(TEXT("ConfiguredCore"))), 60);
    auto* EndForward = G.Call(BP->SkeletonGeneratedClass, EndPlayForwardName, G.Self);
    G.Link(EndPlay->FindPin(TEXT("Actor")), G.Pin(EndForward, TEXT("Actor")));
    G.Link(EndPlay->FindPin(TEXT("EndPlayReason")), G.Pin(EndForward, TEXT("EndPlayReason")));
    Exec = G.Chain(Exec, EndForward); G.Chain(Exec, G.Call(BP->SkeletonGeneratedClass, StopName, G.Self));
    G.X = 200; G.Y = 11200;
    G.Increment(EndPlayForward->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("CoreEndPlayForwardCount"));

    // VFX_Energized is a Rock_Base Blueprint member, never a native schema
    // field. Lua supplies its existing component once; BP owns frame updates.
    G.X = 200; G.Y = 2400;
    Exec = G.Guard(ConfigureTrail->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("CoreActive")), 40);
    Core = G.Get(TEXT("ConfiguredCore")); PC = G.Get(TEXT("CoreController"));
    if (GuardWorld) Exec = G.LocalCore(Exec, PC, Core);
    else Exec = G.Guard(Exec, G.IsValid(Core), 20);
    auto* Component = ConfigureTrail->FindPin(TEXT("Component"));
    Exec = G.Guard(Exec, G.IsValid(Component), 41);
    Exec = G.Guard(Exec, G.Equal(G.Call(UActorComponent::StaticClass(), TEXT("GetOwner"), Component)->GetReturnValuePin(), Core), 42);
    Exec = G.Set(Exec, TEXT("CoreTrailComponent"), Component);
    Exec = G.Set(Exec, TEXT("CoreTrailActive"), nullptr, TEXT("true"));
    auto* EnableTick = G.Call(AActor::StaticClass(), TEXT("SetActorTickEnabled"), G.Self);
    G.Pin(EnableTick, TEXT("bEnabled"))->DefaultValue = TEXT("true");
    Exec = G.Chain(Exec, EnableTick);
    Exec = G.Increment(Exec, TEXT("CoreTrailConfigureCount"));
    G.Set(Exec, TEXT("CoreLastResult"), nullptr, TEXT("0"));

    G.X = 200; G.Y = 3200;
    Exec = G.Guard(Tick->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("CoreActive")), 40);
    Exec = G.Guard(Exec, G.Get(TEXT("CoreTrailActive")), 43);
    Core = G.Get(TEXT("ConfiguredCore")); PC = G.Get(TEXT("CoreController"));
    if (GuardWorld) Exec = G.LocalCore(Exec, PC, Core);
    else Exec = G.Guard(Exec, G.IsValid(Core), 20);
    Component = G.Get(TEXT("CoreTrailComponent"));
    Exec = G.Guard(Exec, G.IsValid(Component), 41);
    Exec = G.Guard(Exec, G.Equal(G.Call(UActorComponent::StaticClass(), TEXT("GetOwner"), Component)->GetReturnValuePin(), Core), 42);
    auto* Velocity = G.Call(AActor::StaticClass(), TEXT("GetVelocity"), Core);
    auto* Normal = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Normal"));
    G.Link(Velocity->GetReturnValuePin(), G.Pin(Normal, TEXT("A")));
    G.Pin(Normal, TEXT("Tolerance"))->DefaultValue = TEXT("0.0001");
    auto* Reverse = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Multiply_VectorVector"));
    G.Link(Normal->GetReturnValuePin(), G.Pin(Reverse, TEXT("A")));
    G.Pin(Reverse, TEXT("B"))->DefaultValue = TEXT("-1.0,-1.0,-1.0");
    auto* Rotation = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Conv_VectorToRotator"));
    G.Link(Reverse->GetReturnValuePin(), G.Pin(Rotation, TEXT("InVec")));
    auto* Rotate = G.Call(USceneComponent::StaticClass(), TEXT("K2_SetWorldRotation"), Component);
    G.Link(Rotation->GetReturnValuePin(), G.Pin(Rotate, TEXT("NewRotation")));
    G.Pin(Rotate, TEXT("bSweep"))->DefaultValue = TEXT("false");
    G.Pin(Rotate, TEXT("bTeleport"))->DefaultValue = TEXT("false");
    Exec = G.Chain(Exec, Rotate);
    G.Increment(Exec, TEXT("CoreTrailUpdateCount"));
    Error = G.Errors; return G.OK;
}

void SetTickDefaults(UBlueprint* BP)
{
    auto* CDO = CastChecked<AActor>(BP->GeneratedClass->GetDefaultObject());
    CDO->PrimaryActorTick.bCanEverTick = true;
    CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    CDO->PrimaryActorTick.TickGroup = TG_PostPhysics;
    // Compilation cached native-default differences before these CDO edits.
    // Refresh that list so fresh transient instances receive the same defaults
    // that a saved/reloaded class rebuilds during PostLoad.
    CastChecked<UBlueprintGeneratedClass>(BP->GeneratedClass)->UpdateCustomPropertyListForPostConstruction();
}

int32 Counter(AActor* Actor, const TCHAR* Name)
{
    auto* Value = FindFProperty<FIntProperty>(Actor->GetClass(), Name);
    return Value ? Value->GetPropertyValue_InContainer(Actor) : -1;
}
}

FString UOSPlusDebugAuthoringLibrary::AddPracticeCoreBridge()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeCore::EffectsObject);
    if (!BP || !BP->GeneratedClass) return TEXT("ERROR: existing Practice effects Blueprint missing");
    // Add-only extension; refuse every repeat/partial extension, preserving the
    // inspected following-effects graphs and any contributor changes.
    if (BP->GeneratedClass->FindFunctionByName(PracticeCore::ConfigureName)
        || FindFProperty<FProperty>(BP->GeneratedClass, TEXT("CoreActive")))
        return TEXT("ERROR: core extension already exists; inspect before changing it");
    for (const auto& Graph : BP->UbergraphPages)
        if (Graph && Graph->GetName() == PracticeCore::GraphName) return TEXT("ERROR: core graph already exists");
    FString Error;
    if (!PracticeCore::BuildGraph(BP, true, Error)) return TEXT("ERROR: unsaved core graph: ") + Error;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return TEXT("ERROR: core extension did not compile; inspect unsaved graph");
    PracticeCore::SetTickDefaults(BP);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: core extension save failed");
    return TEXT("OK: added ConfigureCore/ConfigureCoreTrail/StopCore, typed hit/invulnerability bindings, scalar invulnerability event and guarded PostPhysics trail rotation; inactive until configured; live parity untested");
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeCoreBridge()
{
    using namespace PracticeCore;
    auto* Saved = LoadObject<UBlueprint>(nullptr, EffectsObject);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!Saved || !Saved->GeneratedClass || !World) return TEXT("ERROR: saved effects Blueprint/editor world missing");
    auto* Stop = Saved->GeneratedClass->FindFunctionByName(StopName);
    auto* Configure = Saved->GeneratedClass->FindFunctionByName(ConfigureName);
    auto* ConfigureTrail = Saved->GeneratedClass->FindFunctionByName(ConfigureTrailName);
    auto* InvulnerabilityForward = Saved->GeneratedClass->FindFunctionByName(InvulnerabilityForwardName);
    auto* Active = FindFProperty<FBoolProperty>(Saved->GeneratedClass, TEXT("CoreActive"));
    auto* TrailActive = FindFProperty<FBoolProperty>(Saved->GeneratedClass, TEXT("CoreTrailActive"));
    auto* InvulnerabilityBusy = FindFProperty<FBoolProperty>(Saved->GeneratedClass, TEXT("CoreInvulnerabilityBusy"));
    auto* CoreProperty = FindFProperty<FObjectPropertyBase>(Saved->GeneratedClass, TEXT("ConfiguredCore"));
    auto* TrailProperty = FindFProperty<FObjectPropertyBase>(Saved->GeneratedClass, TEXT("CoreTrailComponent"));
    auto* Hit = APMRockCharacter::StaticClass()->FindFunctionByName(TEXT("SpawnHitEffects"));
    auto* HitArg = Hit ? FindFProperty<FStructProperty>(Hit, TEXT("HitData")) : nullptr;
    if (!Stop || !Configure || !ConfigureTrail || !InvulnerabilityForward || !InvulnerabilityBusy
        || !Active || !TrailActive || !CoreProperty || !TrailProperty
        || !HitArg || HitArg->Struct != FHitData::StaticStruct())
        return TEXT("ERROR: saved core contract or native HitData type missing");
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(Saved->GeneratedClass, Spawn);
    if (!Actor) return TEXT("ERROR: transient saved actor spawn failed");
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor, true);
    struct FConfigureParams { APMPlayerControllerGame* Controller; APMRockCharacter* Core; } Params{nullptr, nullptr};
    struct FTrailParams { UNiagaraComponent* Component; } TrailParams{nullptr};
    const auto* CDO = Cast<AActor>(Saved->GeneratedClass->GetDefaultObject());
    const bool TickDefaults = CDO && CDO->PrimaryActorTick.bCanEverTick
        && !CDO->PrimaryActorTick.bStartWithTickEnabled && CDO->PrimaryActorTick.TickGroup == TG_PostPhysics;
    const bool DefaultInactive = !Active->GetPropertyValue_InContainer(Actor) && !CoreProperty->GetObjectPropertyValue_InContainer(Actor)
        && !TrailActive->GetPropertyValue_InContainer(Actor) && !TrailProperty->GetObjectPropertyValue_InContainer(Actor)
        && !InvulnerabilityBusy->GetPropertyValue_InContainer(Actor) && !Actor->IsActorTickEnabled();
    Actor->ProcessEvent(Configure, &Params); Actor->ProcessEvent(ConfigureTrail, &TrailParams);
    Actor->ProcessEvent(Stop, nullptr); Actor->ProcessEvent(Stop, nullptr);
    const bool RejectAndStop = !Active->GetPropertyValue_InContainer(Actor) && !CoreProperty->GetObjectPropertyValue_InContainer(Actor)
        && !TrailActive->GetPropertyValue_InContainer(Actor) && !TrailProperty->GetObjectPropertyValue_InContainer(Actor)
        && !InvulnerabilityBusy->GetPropertyValue_InContainer(Actor) && !Actor->IsActorTickEnabled();
    World->DestroyActor(Actor);

    // Positive binding/struct-copy control lives only in this transient BP.
    auto* TestBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(),
        MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("OSPlusCoreControl")),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    FString Error;
    if (!TestBP || !BuildGraph(TestBP, false, Error)) return TEXT("ERROR: transient core control graph: ") + Error;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(TestBP); FKismetEditorUtilities::CompileBlueprint(TestBP);
    if (TestBP->Status == BS_Error) return TEXT("ERROR: transient core control compile failed");
    SetTickDefaults(TestBP);
    auto* Listener = World->SpawnActor<AActor>(TestBP->GeneratedClass, Spawn);
    auto* CoreA = World->SpawnActor<APMRockCharacter>(APMRockCharacter::StaticClass(), Spawn);
    auto* CoreB = World->SpawnActor<APMRockCharacter>(APMRockCharacter::StaticClass(), Spawn);
    if (!Listener || !CoreA || !CoreB)
    {
        if (Listener) World->DestroyActor(Listener); if (CoreA) World->DestroyActor(CoreA); if (CoreB) World->DestroyActor(CoreB);
        return TEXT("ERROR: transient core test actors missing");
    }
    auto* TestConfigure = Listener->FindFunction(ConfigureName); auto* TestStop = Listener->FindFunction(StopName);
    auto* TestConfigureTrail = Listener->FindFunction(ConfigureTrailName); auto* TestTick = Listener->FindFunction(TEXT("ReceiveTick"));
    auto* TestTrailActive = FindFProperty<FBoolProperty>(Listener->GetClass(), TEXT("CoreTrailActive"));
    auto* TestTrailProperty = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("CoreTrailComponent"));
    const bool TransientTickDefault = !Listener->IsActorTickEnabled()
        && !Listener->PrimaryActorTick.bStartWithTickEnabled && Listener->PrimaryActorTick.TickGroup == TG_PostPhysics;
    Params.Core = CoreA; Listener->ProcessEvent(TestConfigure, &Params); Listener->ProcessEvent(TestConfigure, &Params);
    FHitData Data; Data.NormalizedDirection = FVector(1, 2, 3); Data.Amount = 37.5f;
    Data.RawHitTuning.Damage.PowerRatio = 2.5f; Data.FXId = TEXT("OSPlusCoreEditorControl");
    Data.PredictionKey.Current = 123; Data.AbilitySlot = EAbilitySlot::Ability4;
    // Force native array storage without registering any invented gameplay tag.
    Data.HitTags.AddTagFast(FGameplayTag());
    CoreA->OnRockKnockedBack.Broadcast(CoreA, Data, nullptr, CoreA, EKnockBackType::Redirect);
    const bool TypedCopy = CoreA->DebugHitEffectsCount == 1 && CoreA->DebugLastHitData.NormalizedDirection == Data.NormalizedDirection
        && CoreA->DebugLastHitData.Amount == Data.Amount && CoreA->DebugLastHitData.RawHitTuning.Damage.PowerRatio == 2.5f
        && CoreA->DebugLastHitData.FXId == Data.FXId && CoreA->DebugLastHitData.PredictionKey.Current == 123
        && CoreA->DebugLastHitData.AbilitySlot == EAbilitySlot::Ability4 && CoreA->DebugLastHitData.HitTags.Num() == 1;
    const bool DuplicateBind = Counter(Listener, TEXT("CoreCallbackCount")) == 1 && Counter(Listener, TEXT("CoreSuccessCount")) == 1;

    auto* InvPlayer = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    auto* TestInvBusy = FindFProperty<FBoolProperty>(Listener->GetClass(), TEXT("CoreInvulnerabilityBusy"));
    auto* PayloadPlayer = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("ControlInvulnerabilityPlayer"));
    auto* PayloadCore = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("ControlInvulnerabilityCore"));
    auto PayloadType = [Listener]() -> int32
    {
        auto* Property = FindFProperty<FProperty>(Listener->GetClass(), TEXT("ControlInvulnerabilityType"));
        if (auto* Enum = CastField<FEnumProperty>(Property))
            return static_cast<int32>(Enum->GetUnderlyingProperty()->GetUnsignedIntPropertyValue(Enum->ContainerPtrToValuePtr<void>(Listener)));
        if (auto* Byte = CastField<FByteProperty>(Property)) return Byte->GetPropertyValue_InContainer(Listener);
        return -1;
    };
    CoreA->OnInvulnerabilityStateChanged.Broadcast(ECoreInvulnerabilityType::Self, InvPlayer);
    const bool InvTypedPayload = InvPlayer && PayloadPlayer && PayloadCore && TestInvBusy
        && PayloadPlayer->GetObjectPropertyValue_InContainer(Listener) == InvPlayer
        && PayloadCore->GetObjectPropertyValue_InContainer(Listener) == CoreA && PayloadType() == 4
        && Counter(Listener, TEXT("CoreInvulnerabilityCallbackCount")) == 1
        && Counter(Listener, TEXT("CoreInvulnerabilityForwardCount")) == 1;
    CoreA->OnInvulnerabilityStateChanged.Broadcast(ECoreInvulnerabilityType::None, nullptr);
    const bool InvNullPayload = PayloadPlayer && !PayloadPlayer->GetObjectPropertyValue_InContainer(Listener)
        && PayloadType() == 0 && Counter(Listener, TEXT("CoreInvulnerabilityForwardCount")) == 2;
    if (TestInvBusy) TestInvBusy->SetPropertyValue_InContainer(Listener, true);
    CoreA->OnInvulnerabilityStateChanged.Broadcast(ECoreInvulnerabilityType::All, InvPlayer);
    const bool InvReentry = Counter(Listener, TEXT("CoreInvulnerabilityCallbackCount")) == 3
        && Counter(Listener, TEXT("CoreInvulnerabilityReentrySkips")) == 1
        && Counter(Listener, TEXT("CoreInvulnerabilityForwardCount")) == 2;
    if (TestInvBusy) TestInvBusy->SetPropertyValue_InContainer(Listener, false);

    auto* TeleportPlayer = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("ControlTeleportInstigator"));
    auto* TeleportCore = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("ControlTeleportCore"));
    auto* TeleportLocation = FindFProperty<FStructProperty>(Listener->GetClass(), TEXT("ControlTeleportLocation"));
    auto* TeleportRotation = FindFProperty<FStructProperty>(Listener->GetClass(), TEXT("ControlTeleportRotation"));
    auto* TestTeleportBusy = FindFProperty<FBoolProperty>(Listener->GetClass(), TEXT("CoreTeleportBusy"));
    const FVector BeginLocation(101, 202, 303), FailedLocation(-7, 8, -9);
    const FRotator BeginRotation(11, 22, 33), FailedRotation(40, 50, 60);
    auto TransformMatches = [&](const FVector& Location, const FRotator& Rotation)
    {
        return TeleportLocation && TeleportRotation
            && TeleportLocation->Struct == TBaseStructure<FVector>::Get() && TeleportRotation->Struct == TBaseStructure<FRotator>::Get()
            && *TeleportLocation->ContainerPtrToValuePtr<FVector>(Listener) == Location
            && *TeleportRotation->ContainerPtrToValuePtr<FRotator>(Listener) == Rotation;
    };
    CoreA->OnBeginTeleport.Broadcast(BeginLocation, BeginRotation, CoreB);
    const bool TeleportBeginPayload = TeleportPlayer && TeleportCore && TransformMatches(BeginLocation, BeginRotation)
        && TeleportPlayer->GetObjectPropertyValue_InContainer(Listener) == CoreB
        && TeleportCore->GetObjectPropertyValue_InContainer(Listener) == CoreA && Counter(Listener, TEXT("CoreBeginTeleportForwardCount")) == 1;
    CoreA->OnTeleportFailed.Broadcast(FailedLocation, FailedRotation, CoreB);
    const bool TeleportFailedPayload = TeleportPlayer && TransformMatches(FailedLocation, FailedRotation)
        && TeleportPlayer->GetObjectPropertyValue_InContainer(Listener) == CoreB && Counter(Listener, TEXT("CoreTeleportFailedForwardCount")) == 1;
    CoreA->OnTeleportSucceeded.Broadcast(CoreB);
    const bool TeleportSuccessPayload = TeleportPlayer && TeleportPlayer->GetObjectPropertyValue_InContainer(Listener) == CoreB
        && Counter(Listener, TEXT("CoreTeleportSucceededForwardCount")) == 1;
    if (TestTeleportBusy) TestTeleportBusy->SetPropertyValue_InContainer(Listener, true);
    CoreA->OnBeginTeleport.Broadcast(BeginLocation, BeginRotation, CoreB);
    const bool TeleportReentry = Counter(Listener, TEXT("CoreBeginTeleportReentrySkips")) == 1
        && Counter(Listener, TEXT("CoreBeginTeleportForwardCount")) == 1;
    if (TestTeleportBusy) TestTeleportBusy->SetPropertyValue_InContainer(Listener, false);

    auto* TrailA = NewObject<UNiagaraComponent>(CoreA, NAME_None, RF_Transient);
    TrailA->bAutoActivate = false; TrailA->SetupAttachment(CoreA->GetRootComponent()); TrailA->RegisterComponent();
    auto* TrailB = NewObject<UNiagaraComponent>(CoreB, NAME_None, RF_Transient);
    TrailB->bAutoActivate = false; TrailB->SetupAttachment(CoreB->GetRootComponent()); TrailB->RegisterComponent();
    TrailParams.Component = TrailA; Listener->ProcessEvent(TestConfigureTrail, &TrailParams);
    const bool TrailConfigured = TestTrailActive->GetPropertyValue_InContainer(Listener) && Listener->IsActorTickEnabled()
        && TestTrailProperty->GetObjectPropertyValue_InContainer(Listener) == TrailA
        && Counter(Listener, TEXT("CoreTrailConfigureCount")) == 1;
    struct FTickParams { float DeltaSeconds; } TickParams{0.016f};
    CoreA->GetCharacterMovement()->Velocity = FVector(3, 4, 0);
    Listener->ProcessEvent(TestTick, &TickParams);
    const FRotator Expected = (-FVector(3, 4, 0).GetSafeNormal(0.0001f)).Rotation();
    const bool NonzeroRotation = CoreA->GetVelocity().Equals(FVector(3, 4, 0))
        && TrailA->GetComponentRotation().Equals(Expected, 0.001f) && Counter(Listener, TEXT("CoreTrailUpdateCount")) == 1;
    CoreA->GetCharacterMovement()->Velocity = FVector::ZeroVector;
    Listener->ProcessEvent(TestTick, &TickParams);
    const bool ZeroRotation = TrailA->GetComponentRotation().Equals(FRotator::ZeroRotator, 0.001f)
        && Counter(Listener, TEXT("CoreTrailUpdateCount")) == 2;
    // A component from another core must never drive this core's presentation.
    TrailParams.Component = TrailB; Listener->ProcessEvent(TestConfigureTrail, &TrailParams);
    const bool WrongOwnerRejected = !TestTrailActive->GetPropertyValue_InContainer(Listener) && !Listener->IsActorTickEnabled()
        && !TestTrailProperty->GetObjectPropertyValue_InContainer(Listener) && Counter(Listener, TEXT("CoreLastResult")) == 42;
    // Re-admit CoreA after the deliberate rejection. Rebinding must still be
    // targeted and the original hit/copy checks remain independently required.
    Listener->ProcessEvent(TestConfigure, &Params);
    TrailParams.Component = TrailA; Listener->ProcessEvent(TestConfigureTrail, &TrailParams);
    Params.Core = CoreB; Listener->ProcessEvent(TestConfigure, &Params);
    const bool ReplacedTrailStopped = !TestTrailActive->GetPropertyValue_InContainer(Listener) && !Listener->IsActorTickEnabled()
        && !TestTrailProperty->GetObjectPropertyValue_InContainer(Listener);
    CoreA->OnRockKnockedBack.Broadcast(CoreA, Data, nullptr, CoreA, EKnockBackType::Redirect);
    CoreB->OnRockKnockedBack.Broadcast(CoreB, Data, nullptr, CoreB, EKnockBackType::Redirect);
    const bool Replaced = CoreA->DebugHitEffectsCount == 1 && CoreB->DebugHitEffectsCount == 1
        && Counter(Listener, TEXT("CoreCallbackCount")) == 2;
    CoreA->OnInvulnerabilityStateChanged.Broadcast(ECoreInvulnerabilityType::All, InvPlayer);
    CoreB->OnInvulnerabilityStateChanged.Broadcast(ECoreInvulnerabilityType::AllButSelf, InvPlayer);
    const bool InvReplaced = PayloadCore && PayloadCore->GetObjectPropertyValue_InContainer(Listener) == CoreB && PayloadType() == 5
        && Counter(Listener, TEXT("CoreInvulnerabilityCallbackCount")) == 4
        && Counter(Listener, TEXT("CoreInvulnerabilityForwardCount")) == 3;
    CoreA->OnBeginTeleport.Broadcast(BeginLocation, BeginRotation, CoreB);
    CoreA->OnTeleportFailed.Broadcast(FailedLocation, FailedRotation, CoreB);
    CoreA->OnTeleportSucceeded.Broadcast(CoreB);
    CoreB->OnBeginTeleport.Broadcast(BeginLocation, BeginRotation, CoreA);
    CoreB->OnTeleportFailed.Broadcast(FailedLocation, FailedRotation, CoreA);
    CoreB->OnTeleportSucceeded.Broadcast(CoreA);
    const bool TeleportReplaced = TeleportCore && TeleportCore->GetObjectPropertyValue_InContainer(Listener) == CoreB
        && Counter(Listener, TEXT("CoreBeginTeleportForwardCount")) == 2
        && Counter(Listener, TEXT("CoreTeleportFailedForwardCount")) == 2
        && Counter(Listener, TEXT("CoreTeleportSucceededForwardCount")) == 2;
    // A second listener proves that Stop removes only our delegate binding.
    auto* OtherListener = World->SpawnActor<AActor>(TestBP->GeneratedClass, Spawn);
    if (OtherListener) OtherListener->ProcessEvent(TestConfigure, &Params);
    TrailParams.Component = TrailB; Listener->ProcessEvent(TestConfigureTrail, &TrailParams);
    Listener->ProcessEvent(TestStop, nullptr); Listener->ProcessEvent(TestStop, nullptr);
    CoreB->OnRockKnockedBack.Broadcast(CoreB, Data, nullptr, CoreB, EKnockBackType::Redirect);
    const bool Unbound = OtherListener && CoreB->DebugHitEffectsCount == 2 && Counter(Listener, TEXT("CoreCallbackCount")) == 2
        && Counter(OtherListener, TEXT("CoreCallbackCount")) == 1;
    CoreB->OnInvulnerabilityStateChanged.Broadcast(ECoreInvulnerabilityType::None, nullptr);
    const bool InvTargetedStop = OtherListener && Counter(OtherListener, TEXT("CoreInvulnerabilityForwardCount")) == 1
        && Counter(Listener, TEXT("CoreInvulnerabilityCallbackCount")) == 4
        && Counter(Listener, TEXT("CoreInvulnerabilityForwardCount")) == 3
        && TestInvBusy && !TestInvBusy->GetPropertyValue_InContainer(Listener);
    CoreB->OnBeginTeleport.Broadcast(BeginLocation, BeginRotation, CoreA);
    CoreB->OnTeleportFailed.Broadcast(FailedLocation, FailedRotation, CoreA);
    CoreB->OnTeleportSucceeded.Broadcast(CoreA);
    const bool TeleportTargetedStop = OtherListener && Counter(Listener, TEXT("CoreBeginTeleportForwardCount")) == 2
        && Counter(Listener, TEXT("CoreTeleportFailedForwardCount")) == 2 && Counter(Listener, TEXT("CoreTeleportSucceededForwardCount")) == 2
        && Counter(OtherListener, TEXT("CoreBeginTeleportForwardCount")) == 1
        && Counter(OtherListener, TEXT("CoreTeleportFailedForwardCount")) == 1
        && Counter(OtherListener, TEXT("CoreTeleportSucceededForwardCount")) == 1;
    const bool TrailStopped = !TestTrailActive->GetPropertyValue_InContainer(Listener) && !Listener->IsActorTickEnabled()
        && !TestTrailProperty->GetObjectPropertyValue_InContainer(Listener) && Counter(Listener, TEXT("CoreTrailUpdateCount")) == 2;
    Listener->ProcessEvent(TestConfigure, &Params);
    CoreA->OnEndPlay.Broadcast(CoreA, EEndPlayReason::Destroyed);
    const bool OldEndPlayIgnored = Counter(Listener, TEXT("CoreEndPlayForwardCount")) == 0;
    CoreB->OnEndPlay.Broadcast(CoreB, EEndPlayReason::Destroyed);
    CoreB->OnEndPlay.Broadcast(CoreB, EEndPlayReason::Destroyed);
    const bool EndPlayTargeted = OtherListener && OldEndPlayIgnored && Counter(Listener, TEXT("CoreEndPlayCallbackCount")) == 1
        && Counter(Listener, TEXT("CoreEndPlayForwardCount")) == 1 && Counter(OtherListener, TEXT("CoreEndPlayForwardCount")) == 1
        && !FindFProperty<FBoolProperty>(Listener->GetClass(), TEXT("CoreActive"))->GetPropertyValue_InContainer(Listener)
        && !Listener->IsActorTickEnabled();
    if (OtherListener) { OtherListener->ProcessEvent(TestStop, nullptr); World->DestroyActor(OtherListener); }
    if (InvPlayer) World->DestroyActor(InvPlayer);
    World->DestroyActor(Listener); World->DestroyActor(CoreA); World->DestroyActor(CoreB);
    const bool Passed = TickDefaults && DefaultInactive && RejectAndStop && TypedCopy && DuplicateBind && Replaced && Unbound
        && TransientTickDefault && TrailConfigured && NonzeroRotation && ZeroRotation && WrongOwnerRejected && ReplacedTrailStopped && TrailStopped
        && InvTypedPayload && InvNullPayload && InvReentry && InvReplaced && InvTargetedStop
        && TeleportBeginPayload && TeleportFailedPayload && TeleportSuccessPayload && TeleportReentry && TeleportReplaced && TeleportTargetedStop && EndPlayTargeted;
    return FString::Printf(TEXT("%s: core controls tick_defaults=%d default_inactive=%d null_rejected_repeat_stop=%d typed_nontrivial_copy=%d duplicate_bind=%d replace=%d targeted_unbind=%d transient_tick_default=%d trail_configure=%d nonzero_rotation=%d zero_rotation=%d wrong_owner_rejected=%d replace_trail_stop=%d trail_stop=%d inv_typed_payload=%d inv_null_payload=%d inv_reentry=%d inv_replace=%d inv_targeted_stop=%d teleport_begin_payload=%d teleport_failed_payload=%d teleport_success_payload=%d teleport_reentry=%d teleport_replace=%d teleport_targeted_stop=%d end_play_targeted=%d; editor HitData size=%d; synthetic controls only, runtime guard admission and actual VFX/audio untested"),
        Passed ? TEXT("PASS") : TEXT("FAIL"), TickDefaults, DefaultInactive, RejectAndStop, TypedCopy, DuplicateBind, Replaced, Unbound,
        TransientTickDefault, TrailConfigured, NonzeroRotation, ZeroRotation, WrongOwnerRejected, ReplacedTrailStopped, TrailStopped,
        InvTypedPayload, InvNullPayload, InvReentry, InvReplaced, InvTargetedStop,
        TeleportBeginPayload, TeleportFailedPayload, TeleportSuccessPayload, TeleportReentry, TeleportReplaced, TeleportTargetedStop, EndPlayTargeted,
        static_cast<int32>(sizeof(FHitData)));
}
