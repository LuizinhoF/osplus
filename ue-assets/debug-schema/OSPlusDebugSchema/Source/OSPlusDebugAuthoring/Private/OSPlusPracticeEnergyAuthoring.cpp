#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "K2Node_AddDelegate.h"
#include "K2Node_CallFunction.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_Event.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_OSPlusEnergyDelegate.h"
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
#include "Misc/PackageName.h"
#include "OSPlusEnergyFilterTestWidget.h"
#include "PracticeEnergySchema.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

void UOSPlusEnergyFilterTestWidget::UpdateEnergy(float OldValue, float NewValue)
{
    ++EnergyCalls; LastOld = OldValue; LastNew = NewValue;
}
void UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy(float OldValue, float NewValue)
{
    ++MaxEnergyCalls; LastOld = OldValue; LastNew = NewValue;
}

namespace PracticeEnergy
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugPracticeEnergy/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugPracticeEnergy/ModActor.ModActor");
constexpr const TCHAR* ConfigureName = TEXT("OSPlusDebug_ConfigureEnergy");
constexpr const TCHAR* StopName = TEXT("OSPlusDebug_StopEnergy");
constexpr const TCHAR* RetireName = TEXT("OSPlusDebug_RetireEnergy");
struct Channel
{
    const TCHAR* Property;
    const TCHAR* Handler;
    const TCHAR* Forward;
    const TCHAR* OriginalFlag;
    const TCHAR* InputFlag;
    const TCHAR* Prefix;
};
const Channel Channels[] = {
    {TEXT("OnEnergyChanged"), TEXT("OSPlusDebug_EnergyChanged"), TEXT("OSPlusDebug_EnergyChangedCosmetic"),
        TEXT("EnergyOriginalBound"), TEXT("bOriginalEnergyBound"), TEXT("Energy")},
    {TEXT("OnMaxEnergyChanged"), TEXT("OSPlusDebug_MaxEnergyChanged"), TEXT("OSPlusDebug_MaxEnergyChangedCosmetic"),
        TEXT("MaxEnergyOriginalBound"), TEXT("bOriginalMaxEnergyBound"), TEXT("MaxEnergy")},
};
FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType Type; Type.PinCategory = UEdGraphSchema_K2::PC_Object; Type.PinSubCategoryObject = Class; return Type;
}
bool AddState(UBlueprint* BP, bool ControlOnly)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& Type, const TCHAR* Default = TEXT(""))
    {
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, Type, Default)) return false;
        BP->NewVariables.Last().PropertyFlags |= CPF_Transient; return true;
    };
    FEdGraphPinType Bool; Bool.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    FEdGraphPinType Int; Int.PinCategory = UEdGraphSchema_K2::PC_Int;
    FEdGraphPinType Float; Float.PinCategory = UEdGraphSchema_K2::PC_Real; Float.PinSubCategory = UEdGraphSchema_K2::PC_Float;
    if (!Add(TEXT("EnergyController"), ObjectType(APMPlayerControllerGame::StaticClass()))
        || !Add(TEXT("EnergyPlayerState"), ObjectType(APMPlayerState::StaticClass()))
        || !Add(TEXT("EnergyWidget"), ObjectType(UPMCharacterNameplate::StaticClass()))) return false;
    for (auto* Name : {TEXT("EnergyActive"), TEXT("EnergyOwnsBindings"), TEXT("EnergyOriginalBound"),
        TEXT("MaxEnergyOriginalBound"), TEXT("EnergyBusy")}) if (!Add(Name, Bool, TEXT("false"))) return false;
    for (auto* Name : {TEXT("EnergyConfigureCount"), TEXT("EnergyStopCount"), TEXT("EnergyLastResult"), TEXT("EnergyReentrySkips")})
        if (!Add(Name, Int, TEXT("0"))) return false;
    for (const auto& Definition : Channels)
        for (auto* Suffix : {TEXT("CallbackCount"), TEXT("EqualSkipped"), TEXT("ForwardCount")})
            if (!Add(*(FString(Definition.Prefix) + Suffix), Int, TEXT("0"))) return false;
    if (ControlOnly)
    {
        for (auto* Name : {TEXT("ControlOldValue"), TEXT("ControlNewValue")}) if (!Add(Name, Float, TEXT("0"))) return false;
        if (!Add(TEXT("ControlWidget"), ObjectType(UPMCharacterNameplate::StaticClass()))
            || !Add(TEXT("ControlPlayerState"), ObjectType(APMPlayerState::StaticClass()))) return false;
    }
    return true;
}

struct Builder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    bool OK = true;
    FString Errors;
    int32 X = 250;
    int32 Y = 0;
    UEdGraphPin* Self = nullptr;
    template<class T> T* Node()
    {
        FGraphNodeCreator<T> Creator(*Graph); auto* Value = Creator.CreateNode();
        Value->NodePosX = X; Value->NodePosY = Y; X += 240; Creator.Finalize(); return Value;
    }
    UEdGraphPin* Pin(UEdGraphNode* Value, FName Name)
    {
        auto* Result = Value ? Value->FindPin(Name) : nullptr;
        if (!Result) { OK = false; Errors += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(Value), *Name.ToString()); }
        return Result;
    }
    void Link(UEdGraphPin* Out, UEdGraphPin* In)
    {
        if (!Out || !In || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Out, In))
        {
            OK = false; Errors += FString::Printf(TEXT("Link %s.%s -> %s.%s; "),
                Out ? *GetNameSafe(Out->GetOwningNode()) : TEXT("null"), Out ? *Out->PinName.ToString() : TEXT("null"),
                In ? *GetNameSafe(In->GetOwningNode()) : TEXT("null"), In ? *In->PinName.ToString() : TEXT("null"));
        }
    }
    UK2Node_CallFunction* Call(UClass* Owner, const TCHAR* Name, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph); auto* Value = Creator.CreateNode();
        if (auto* Function = Owner->FindFunctionByName(Name)) Value->SetFromFunction(Function);
        else { OK = false; Errors += FString::Printf(TEXT("Missing function %s.%s; "), *Owner->GetName(), Name); }
        Value->NodePosX = X; Value->NodePosY = Y; X += 240; Creator.Finalize();
        if (Target) Link(Target, Pin(Value, UEdGraphSchema_K2::PN_Self));
        if (auto* World = Value->FindPin(TEXT("WorldContextObject"))) Link(Self, World);
        return Value;
    }
    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* Value)
    {
        Link(Exec, Value->GetExecPin()); return Value->GetThenPin();
    }
    UEdGraphPin* Get(const TCHAR* Name, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* Value = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, Y+180), Graph,
            Name, Owner ? Owner : BP->SkeletonGeneratedClass); X += 240;
        if (Target) Link(Target, Pin(Value, UEdGraphSchema_K2::PN_Self)); return Value->GetValuePin();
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
        auto* Sum = Call(UKismetMathLibrary::StaticClass(), TEXT("Add_IntInt"));
        Link(Get(Name), Pin(Sum, TEXT("A"))); Pin(Sum, TEXT("B"))->DefaultValue = TEXT("1");
        return Set(Exec, Name, Sum->GetReturnValuePin());
    }
    UK2Node_IfThenElse* Branch(UEdGraphPin* Exec, UEdGraphPin* Condition)
    {
        auto* Value = Node<UK2Node_IfThenElse>(); Link(Exec, Value->GetExecPin()); Link(Condition, Value->GetConditionPin()); return Value;
    }
    UEdGraphPin* Valid(UEdGraphPin* Object)
    {
        auto* Value = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(Object, Pin(Value, TEXT("Object"))); return Value->GetReturnValuePin();
    }
    UEdGraphPin* Equal(UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* Value = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
        Link(A, Pin(Value, TEXT("A"))); Link(B, Pin(Value, TEXT("B"))); return Value->GetReturnValuePin();
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, int32 Code)
    {
        auto* Check = Branch(Exec, Condition);
        auto* Fail = Set(Check->GetElsePin(), TEXT("EnergyLastResult"), nullptr, *FString::FromInt(Code));
        Chain(Fail, Call(BP->SkeletonGeneratedClass, StopName, Self)); return Check->GetThenPin();
    }
    UEdGraphPin* Context(UEdGraphPin* Exec, UEdGraphPin* PC, UEdGraphPin* PS, UEdGraphPin* Widget, bool GuardWorld)
    {
        Exec = Guard(Exec, Valid(PS), 10); Exec = Guard(Exec, Valid(Widget), 11);
        Exec = Guard(Exec, Equal(PS, Call(UPMBaseWidget::StaticClass(), TEXT("GetNetOwnerPMPlayerState"), Widget)->GetReturnValuePin()), 12);
        if (!GuardWorld) return Exec;
        Exec = Guard(Exec, Valid(PC), 13);
        auto* Current = Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
        Pin(Current, TEXT("PlayerIndex"))->DefaultValue = TEXT("0");
        Exec = Guard(Exec, Equal(PC, Current->GetReturnValuePin()), 14);
        Exec = Guard(Exec, Equal(PS, Get(TEXT("PlayerState"), AController::StaticClass(), PC)), 15);
        Exec = Guard(Exec, Equal(PC, Call(UUserWidget::StaticClass(), TEXT("GetOwningPlayer"), Widget)->GetReturnValuePin()), 16);
        Exec = Guard(Exec, Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin(), 17);
        auto* Level = Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
        Pin(Level, TEXT("bRemovePrefixString"))->DefaultValue = TEXT("true"); Exec = Chain(Exec, Level);
        auto* CorrectMap = Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        Link(Level->GetReturnValuePin(), Pin(CorrectMap, TEXT("A"))); Pin(CorrectMap, TEXT("B"))->DefaultValue = TEXT("GameMapPractice");
        Exec = Guard(Exec, CorrectMap->GetReturnValuePin(), 18);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin(), 19);
        Exec = Guard(Exec, Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin(), 20);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin(), 21);
        return Guard(Exec, Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin(), 22);
    }
    template<class T> T* DelegateNode(FMulticastDelegateProperty* Property, UEdGraphPin* Target, UEdGraphPin* EventPin)
    {
        FGraphNodeCreator<T> Creator(*Graph); auto* Value = Creator.CreateNode();
        Value->SetFromProperty(Property, false, APMPlayerState::StaticClass());
        Value->NodePosX = X; Value->NodePosY = Y; X += 240; Creator.Finalize();
        Link(Target, Pin(Value, UEdGraphSchema_K2::PN_Self)); Link(EventPin, Value->GetDelegatePin()); return Value;
    }
    UEdGraphPin* OriginalDelegate(UEdGraphPin* Widget, bool Max)
    {
        FGraphNodeCreator<UK2Node_OSPlusEnergyDelegate> Creator(*Graph); auto* Value = Creator.CreateNode();
        Value->bMaxEnergy = Max; Value->NodePosX = X; Value->NodePosY = Y+180; X += 240; Creator.Finalize();
        Link(Widget, Pin(Value, TEXT("Widget"))); return Pin(Value, TEXT("Delegate"));
    }
};

UK2Node_CustomEvent* Event(UEdGraph* Graph, const TCHAR* Name, int32 Y)
{
    FGraphNodeCreator<UK2Node_CustomEvent> Creator(*Graph); auto* Value = Creator.CreateNode();
    Value->CustomFunctionName = Name; Value->NodePosY = Y; Creator.Finalize(); return Value;
}

bool BuildGraph(UBlueprint* BP, bool GuardWorld, FString& Error)
{
    if (!AddState(BP, !GuardWorld)) { Error = TEXT("Energy state variables unavailable"); return false; }
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("OSPlusDebugEnergyGraph"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Configure = Event(Graph, ConfigureName, 0); auto* Stop = Event(Graph, StopName, 1500);
    Configure->CreateUserDefinedPin(TEXT("Controller"), ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("PlayerState"), ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
    Configure->CreateUserDefinedPin(TEXT("Widget"), ObjectType(UPMCharacterNameplate::StaticClass()), EGPD_Output);
    FEdGraphPinType Bool; Bool.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    for (const auto& Definition : Channels) Configure->CreateUserDefinedPin(Definition.InputFlag, Bool, EGPD_Output);
    struct Nodes { FMulticastDelegateProperty* Property; UK2Node_CustomEvent* Handler; UK2Node_CustomEvent* Forward; };
    TArray<Nodes> ChannelNodes;
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Channels); ++Index)
    {
        const auto& Definition = Channels[Index];
        auto* Property = FindFProperty<FMulticastDelegateProperty>(APMPlayerState::StaticClass(), Definition.Property);
        if (!Property || !Property->SignatureFunction) { Error = TEXT("Native energy delegate missing"); return false; }
        auto* HandlerEvent = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 3000+Index*2000), Graph, Definition.Handler, Property->SignatureFunction, false);
        auto* ForwardEvent = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 4000+Index*2000), Graph, Definition.Forward, Property->SignatureFunction, false);
        if (!HandlerEvent || !ForwardEvent) { Error = TEXT("Native typed energy events missing"); return false; }
        ForwardEvent->CreateUserDefinedPin(TEXT("Widget"), ObjectType(UPMCharacterNameplate::StaticClass()), EGPD_Output);
        ForwardEvent->CreateUserDefinedPin(TEXT("PlayerState"), ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
        ChannelNodes.Add({Property, HandlerEvent, ForwardEvent});
    }
    FGraphNodeCreator<UK2Node_Event> EndCreator(*Graph); auto* EndPlay = EndCreator.CreateNode();
    EndPlay->EventReference.SetExternalMember(TEXT("ReceiveEndPlay"), AActor::StaticClass());
    EndPlay->bOverrideFunction = true; EndPlay->NodePosY = 7200; EndCreator.Finalize();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP, Graph}; G.Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);

    auto* Exec = G.Chain(Configure->FindPin(UEdGraphSchema_K2::PN_Then), G.Call(BP->SkeletonGeneratedClass, StopName, G.Self));
    auto* PC = Configure->FindPin(TEXT("Controller")); auto* PS = Configure->FindPin(TEXT("PlayerState"));
    auto* Widget = Configure->FindPin(TEXT("Widget"));
    Exec = G.Context(Exec, PC, PS, Widget, GuardWorld);
    auto* Either = G.Call(UKismetMathLibrary::StaticClass(), TEXT("BooleanOR"));
    G.Link(Configure->FindPin(Channels[0].InputFlag), G.Pin(Either, TEXT("A")));
    G.Link(Configure->FindPin(Channels[1].InputFlag), G.Pin(Either, TEXT("B")));
    Exec = G.Guard(Exec, Either->GetReturnValuePin(), 23);
    Exec = G.Set(Exec, TEXT("EnergyController"), PC); Exec = G.Set(Exec, TEXT("EnergyPlayerState"), PS);
    Exec = G.Set(Exec, TEXT("EnergyWidget"), Widget);
    for (const auto& Definition : Channels) Exec = G.Set(Exec, Definition.OriginalFlag, Configure->FindPin(Definition.InputFlag));
    Exec = G.Set(Exec, TEXT("EnergyOwnsBindings"), nullptr, TEXT("true"));
    for (int32 Index = 0; Index < ChannelNodes.Num(); ++Index)
    {
        const auto& Values = ChannelNodes[Index]; const auto& Definition = Channels[Index];
        auto* Take = G.Branch(Exec, G.Get(Definition.OriginalFlag));
        auto* Remove = G.DelegateNode<UK2Node_RemoveDelegate>(Values.Property, PS, G.OriginalDelegate(Widget, Index == 1));
        auto* Add = G.DelegateNode<UK2Node_AddDelegate>(Values.Property, PS, Values.Handler->FindPin(UK2Node_Event::DelegateOutputName));
        G.Link(Take->GetThenPin(), Remove->GetExecPin()); G.Link(Remove->GetThenPin(), Add->GetExecPin());
        // Both paths converge without evaluating an invalid target or restoring
        // a callback whose captured presence flag was false.
        auto* Continue = G.Node<UK2Node_IfThenElse>(); Continue->GetConditionPin()->DefaultValue = TEXT("true");
        G.Link(Add->GetThenPin(), Continue->GetExecPin()); G.Link(Take->GetElsePin(), Continue->GetExecPin()); Exec = Continue->GetThenPin();
    }
    Exec = G.Set(Exec, TEXT("EnergyActive"), nullptr, TEXT("true"));
    Exec = G.Increment(Exec, TEXT("EnergyConfigureCount")); G.Set(Exec, TEXT("EnergyLastResult"), nullptr, TEXT("0"));

    G.X = 250; G.Y = 1500;
    Exec = G.Set(Stop->FindPin(UEdGraphSchema_K2::PN_Then), TEXT("EnergyActive"), nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("EnergyBusy"), nullptr, TEXT("false")); Exec = G.Increment(Exec, TEXT("EnergyStopCount"));
    auto* Own = G.Branch(Exec, G.Get(TEXT("EnergyOwnsBindings")));
    PS = G.Get(TEXT("EnergyPlayerState")); Widget = G.Get(TEXT("EnergyWidget")); PC = G.Get(TEXT("EnergyController"));
    auto* HavePS = G.Branch(Own->GetThenPin(), G.Valid(PS)); Exec = HavePS->GetThenPin();
    for (const auto& Values : ChannelNodes)
    {
        auto* Remove = G.DelegateNode<UK2Node_RemoveDelegate>(Values.Property, PS, Values.Handler->FindPin(UK2Node_Event::DelegateOutputName));
        G.Link(Exec, Remove->GetExecPin()); Exec = Remove->GetThenPin();
    }
    auto* HaveWidget = G.Branch(Exec, G.Valid(Widget));
    auto* SameOwner = G.Branch(HaveWidget->GetThenPin(), G.Equal(PS, G.Call(UPMBaseWidget::StaticClass(), TEXT("GetNetOwnerPMPlayerState"), Widget)->GetReturnValuePin()));
    Exec = SameOwner->GetThenPin();
    TArray<UEdGraphPin*> ClearPaths{Own->GetElsePin(), HavePS->GetElsePin(), HaveWidget->GetElsePin(), SameOwner->GetElsePin()};
    if (GuardWorld)
    {
        auto* HavePC = G.Branch(Exec, G.Valid(PC));
        auto* SamePC = G.Branch(HavePC->GetThenPin(), G.Equal(PC, G.Call(UUserWidget::StaticClass(), TEXT("GetOwningPlayer"), Widget)->GetReturnValuePin()));
        ClearPaths.Add(HavePC->GetElsePin()); ClearPaths.Add(SamePC->GetElsePin()); Exec = SamePC->GetThenPin();
    }
    for (int32 Index = 0; Index < ChannelNodes.Num(); ++Index)
    {
        auto* Restore = G.Branch(Exec, G.Get(Channels[Index].OriginalFlag));
        auto* Add = G.DelegateNode<UK2Node_AddDelegate>(ChannelNodes[Index].Property, PS, G.OriginalDelegate(Widget, Index == 1));
        G.Link(Restore->GetThenPin(), Add->GetExecPin());
        auto* Continue = G.Node<UK2Node_IfThenElse>(); Continue->GetConditionPin()->DefaultValue = TEXT("true");
        G.Link(Add->GetThenPin(), Continue->GetExecPin()); G.Link(Restore->GetElsePin(), Continue->GetExecPin()); Exec = Continue->GetThenPin();
    }
    ClearPaths.Add(Exec);
    auto* Clear = G.Node<UK2Node_IfThenElse>(); Clear->GetConditionPin()->DefaultValue = TEXT("true");
    for (auto* Tail : ClearPaths) G.Link(Tail, Clear->GetExecPin());
    Exec = G.Set(Clear->GetThenPin(), TEXT("EnergyOwnsBindings"), nullptr, TEXT("false"));
    for (const auto& Definition : Channels) Exec = G.Set(Exec, Definition.OriginalFlag, nullptr, TEXT("false"));
    Exec = G.Set(Exec, TEXT("EnergyWidget")); Exec = G.Set(Exec, TEXT("EnergyPlayerState")); G.Set(Exec, TEXT("EnergyController"));

    for (int32 Index = 0; Index < ChannelNodes.Num(); ++Index)
    {
        G.X = 250; G.Y = 3000 + Index*2000;
        const auto& Values = ChannelNodes[Index]; const auto& Definition = Channels[Index]; const FString Prefix = Definition.Prefix;
        Exec = G.Increment(Values.Handler->FindPin(UEdGraphSchema_K2::PN_Then), *(Prefix + TEXT("CallbackCount")));
        Exec = G.Branch(Exec, G.Get(TEXT("EnergyActive")))->GetThenPin();
        // UE5.1 reflects the double comparator; widening the two native floats
        // preserves exact equality. Do not use the non-reflected legacy API or
        // a tolerance that would discard genuine small energy changes.
        auto* SameValue = G.Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_DoubleDouble"));
        G.Link(Values.Handler->FindPin(TEXT("OldValue")), G.Pin(SameValue, TEXT("A")));
        G.Link(Values.Handler->FindPin(TEXT("NewValue")), G.Pin(SameValue, TEXT("B")));
        auto* EqualBranch = G.Branch(Exec, SameValue->GetReturnValuePin());
        G.Increment(EqualBranch->GetThenPin(), *(Prefix + TEXT("EqualSkipped"))); Exec = EqualBranch->GetElsePin();
        auto* Busy = G.Branch(Exec, G.Get(TEXT("EnergyBusy")));
        G.Increment(Busy->GetThenPin(), TEXT("EnergyReentrySkips")); Exec = Busy->GetElsePin();
        PS = G.Get(TEXT("EnergyPlayerState")); Widget = G.Get(TEXT("EnergyWidget")); PC = G.Get(TEXT("EnergyController"));
        Exec = G.Context(Exec, PC, PS, Widget, GuardWorld);
        Exec = G.Set(Exec, TEXT("EnergyBusy"), nullptr, TEXT("true"));
        auto* ForwardCall = G.Call(BP->SkeletonGeneratedClass, Definition.Forward, G.Self);
        for (auto* Name : {TEXT("OldValue"), TEXT("NewValue")}) G.Link(Values.Handler->FindPin(Name), G.Pin(ForwardCall, Name));
        G.Link(Widget, G.Pin(ForwardCall, TEXT("Widget"))); G.Link(PS, G.Pin(ForwardCall, TEXT("PlayerState")));
        Exec = G.Chain(Exec, ForwardCall); G.Set(Exec, TEXT("EnergyBusy"), nullptr, TEXT("false"));
        G.X = 250; G.Y = 4000 + Index*2000;
        Exec = G.Increment(Values.Forward->FindPin(UEdGraphSchema_K2::PN_Then), *(Prefix + TEXT("ForwardCount")));
        if (!GuardWorld)
        {
            Exec = G.Set(Exec, TEXT("ControlOldValue"), Values.Forward->FindPin(TEXT("OldValue")));
            Exec = G.Set(Exec, TEXT("ControlNewValue"), Values.Forward->FindPin(TEXT("NewValue")));
            Exec = G.Set(Exec, TEXT("ControlWidget"), Values.Forward->FindPin(TEXT("Widget")));
            G.Set(Exec, TEXT("ControlPlayerState"), Values.Forward->FindPin(TEXT("PlayerState")));
        }
    }
    G.Chain(EndPlay->FindPin(UEdGraphSchema_K2::PN_Then), G.Call(BP->SkeletonGeneratedClass, StopName, G.Self));
    Error = G.Errors; return G.OK;
}

void Defaults(UBlueprint* BP)
{
    if (auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject()))
    {
        CDO->SetReplicates(false);
        CDO->PrimaryActorTick.bCanEverTick = false;
        CDO->PrimaryActorTick.bStartWithTickEnabled = false;
        CastChecked<UBlueprintGeneratedClass>(BP->GeneratedClass)->UpdateCustomPropertyListForPostConstruction();
    }
}
int32 Count(UObject* Object, const TCHAR* Name)
{
    auto* Value = FindFProperty<FIntProperty>(Object->GetClass(), Name); return Value ? Value->GetPropertyValue_InContainer(Object) : -1;
}
bool Flag(UObject* Object, const TCHAR* Name)
{
    auto* Value = FindFProperty<FBoolProperty>(Object->GetClass(), Name); return Value && Value->GetPropertyValue_InContainer(Object);
}
bool Configure(UObject* Object, APMPlayerState* PS, UPMCharacterNameplate* Widget, bool Energy, bool Max)
{
    auto* Function = Object->FindFunction(ConfigureName); if (!Function) return false;
    auto* PSInput = FindFProperty<FObjectPropertyBase>(Function, TEXT("PlayerState"));
    auto* WidgetInput = FindFProperty<FObjectPropertyBase>(Function, TEXT("Widget"));
    auto* EnergyInput = FindFProperty<FBoolProperty>(Function, Channels[0].InputFlag);
    auto* MaxInput = FindFProperty<FBoolProperty>(Function, Channels[1].InputFlag);
    if (!PSInput || !WidgetInput || !EnergyInput || !MaxInput) return false;
    FStructOnScope Params(Function);
    PSInput->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), PS);
    WidgetInput->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Widget);
    EnergyInput->SetPropertyValue_InContainer(Params.GetStructMemory(), Energy);
    MaxInput->SetPropertyValue_InContainer(Params.GetStructMemory(), Max);
    Object->ProcessEvent(Function, Params.GetStructMemory()); return Flag(Object, TEXT("EnergyActive"));
}
void Stop(UObject* Object)
{
    if (auto* Function = Object->FindFunction(StopName)) Object->ProcessEvent(Function, nullptr);
}
bool Contract(UClass* Class)
{
    auto* Function = Class->FindFunctionByName(ConfigureName);
    if (!Function || Function->NumParms != 5 || !Class->FindFunctionByName(StopName)
        || !Class->FindFunctionByName(TEXT("ReceiveEndPlay"))
        || !FindFProperty<FBoolProperty>(Class, TEXT("EnergyActive"))
        || !FindFProperty<FBoolProperty>(Class, TEXT("EnergyOwnsBindings"))
        || !FindFProperty<FBoolProperty>(Class, TEXT("EnergyBusy"))) return false;
    for (auto* Name : {TEXT("Controller"), TEXT("PlayerState"), TEXT("Widget")})
        if (!FindFProperty<FObjectPropertyBase>(Function, Name)) return false;
    for (const auto& Definition : Channels)
    {
        if (!FindFProperty<FBoolProperty>(Function, Definition.InputFlag)) return false;
        auto* Forward = Class->FindFunctionByName(Definition.Forward);
        if (!Forward || Forward->NumParms != 4 || !FindFProperty<FFloatProperty>(Forward, TEXT("OldValue"))
            || !FindFProperty<FFloatProperty>(Forward, TEXT("NewValue"))
            || !FindFProperty<FObjectPropertyBase>(Forward, TEXT("Widget"))
            || !FindFProperty<FObjectPropertyBase>(Forward, TEXT("PlayerState"))) return false;
    }
    return true;
}

// The owner has observed a different current nameplate. Restoring the replaced
// widget would subscribe its hidden UpdateEnergy again to the same PlayerState.
// Remove only captured original pairs (including a native rebind), then reuse
// Stop's helper removal and state clearing without its optional restoration.
bool BuildRetirement(UBlueprint* BP)
{
    if (!BP || !BP->GeneratedClass || !Contract(BP->GeneratedClass)
        || BP->GeneratedClass->FindFunctionByName(RetireName)) return false;
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("OSPlusDebugEnergyRetirement"),
        UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Retire = Event(Graph, RetireName, 0);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    Builder G{BP, Graph}; G.Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* PS = G.Get(TEXT("EnergyPlayerState")); auto* Widget = G.Get(TEXT("EnergyWidget"));
    auto* Own = G.Branch(Retire->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(TEXT("EnergyOwnsBindings")));
    auto* HavePS = G.Branch(Own->GetThenPin(), G.Valid(PS));
    auto* HaveWidget = G.Branch(HavePS->GetThenPin(), G.Valid(Widget));
    auto* Exec = HaveWidget->GetThenPin();
    TArray<UEdGraphPin*> ClearPaths{Own->GetElsePin(), HavePS->GetElsePin(), HaveWidget->GetElsePin()};
    for (int32 Index = 0; Index < UE_ARRAY_COUNT(Channels); ++Index)
    {
        const auto& Definition = Channels[Index];
        auto* Property = FindFProperty<FMulticastDelegateProperty>(APMPlayerState::StaticClass(), Definition.Property);
        if (!Property) return false;
        auto* Captured = G.Branch(Exec, G.Get(Definition.OriginalFlag));
        auto* Remove = G.DelegateNode<UK2Node_RemoveDelegate>(Property, PS, G.OriginalDelegate(Widget, Index == 1));
        G.Link(Captured->GetThenPin(), Remove->GetExecPin());
        auto* Next = G.Node<UK2Node_IfThenElse>(); Next->GetConditionPin()->DefaultValue = TEXT("true");
        G.Link(Captured->GetElsePin(), Next->GetExecPin()); G.Link(Remove->GetThenPin(), Next->GetExecPin());
        Exec = Next->GetThenPin();
    }
    ClearPaths.Add(Exec);
    auto* Clear = G.Node<UK2Node_IfThenElse>(); Clear->GetConditionPin()->DefaultValue = TEXT("true");
    for (auto* Tail : ClearPaths) G.Link(Tail, Clear->GetExecPin());
    Exec = Clear->GetThenPin();
    for (const auto& Definition : Channels) Exec = G.Set(Exec, Definition.OriginalFlag, nullptr, TEXT("false"));
    G.Chain(Exec, G.Call(BP->SkeletonGeneratedClass, StopName, G.Self));
    return G.OK;
}

bool RetirementContract(UBlueprint* BP)
{
    if (!BP || !BP->GeneratedClass || !Contract(BP->GeneratedClass)) return false;
    const auto* Fn = BP->GeneratedClass->FindFunctionByName(RetireName);
    if (!Fn || Fn->NumParms != 0 || Fn->HasAnyFunctionFlags(FUNC_Net)) return false;
    UEdGraph* Graph = nullptr;
    for (const auto& Page : BP->UbergraphPages) if (Page->GetFName() == TEXT("OSPlusDebugEnergyRetirement"))
    {
        if (Graph) return false;
        Graph = Page.Get();
    }
    if (!Graph) return false;
    int32 RetirementEvents = 0, Stops = 0, Removes = 0, Clears = 0;
    for (const auto& Node : Graph->Nodes)
    {
        if (auto* E = Cast<UK2Node_CustomEvent>(Node.Get()))
        {
            if (E->CustomFunctionName != RetireName || E->FindPin(UEdGraphSchema_K2::PN_Then)->LinkedTo.Num() != 1) return false;
            ++RetirementEvents;
        }
        if (auto* C = Cast<UK2Node_CallFunction>(Node.Get()))
            if (C->FunctionReference.GetMemberName() == StopName) ++Stops;
        if (Cast<UK2Node_AddDelegate>(Node.Get())) return false;
        if (Cast<UK2Node_RemoveDelegate>(Node.Get())) ++Removes;
        if (auto* S = Cast<UK2Node_VariableSet>(Node.Get()))
        {
            const auto Name = S->VariableReference.GetMemberName();
            if (Name != Channels[0].OriginalFlag && Name != Channels[1].OriginalFlag) return false;
            auto* Value = S->FindPin(Name);
            if (!Value || !Value->LinkedTo.IsEmpty() || Value->DefaultValue != TEXT("false")) return false;
            ++Clears;
        }
    }
    return RetirementEvents == 1 && Stops == 1 && Removes == 2 && Clears == 2;
}

FString TestSavedRetirement(UBlueprint* BP)
{
    if (!RetirementContract(BP)) return TEXT("FAIL: retirement contract");
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!World) return TEXT("FAIL: editor world missing");
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    auto* Helper = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    auto* PS = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    auto* RemotePS = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    auto* PC = World->SpawnActor<APMPlayerControllerGame>(APMPlayerControllerGame::StaticClass(), Spawn);
    auto* Player = NewObject<ULocalPlayer>(GEditor, NAME_None, RF_Transient);
    auto Cleanup = [&]()
    {
        if (Helper) { Stop(Helper); World->DestroyActor(Helper); }
        if (PC) { World->RemoveController(PC); PC->Player = nullptr; }
        if (Player) Player->PlayerController = nullptr;
        for (AActor* A : {static_cast<AActor*>(PC), static_cast<AActor*>(PS), static_cast<AActor*>(RemotePS)})
            if (A) World->DestroyActor(A);
    };
    if (!Helper || !PS || !RemotePS || !PC || !Player) { Cleanup(); return TEXT("FAIL: retirement actor fixture"); }
    PC->Player = Player; Player->PlayerController = PC; PC->PlayerState = PS;
    // Editor actors do not run gameplay PostInitializeComponents. Local-player
    // resolution uses World's controller iterator, not PlayerController alone.
    World->AddController(PC);
    auto Widget = [&]()
    {
        auto* W = NewObject<UOSPlusEnergyFilterTestWidget>(World, NAME_None, RF_Transient);
        W->DebugEnergyOwnerState = PS; W->SetOwningLocalPlayer(Player); return W;
    };
    auto* Old = Widget(); auto* Current = Widget(); auto* Other = Widget(); auto* Remote = Widget();
    const bool Ownership = Old->GetOwningPlayer() == PC && Old->GetNetOwnerPMPlayerState() == PS;
    if (!Ownership)
    {
        const FString Failure = FString::Printf(TEXT("FAIL: retirement fixture ownership widget_pc=%s expected_pc=%s widget_ps=%s expected_ps=%s local_lookup=%s widget_world=%s expected_world=%s"),
            *GetNameSafe(Old->GetOwningPlayer()), *GetNameSafe(PC), *GetNameSafe(Old->GetNetOwnerPMPlayerState()),
            *GetNameSafe(PS), *GetNameSafe(Player->GetPlayerController(World)), *GetNameSafe(Old->GetWorld()), *GetNameSafe(World));
        Cleanup(); return Failure;
    }
    auto SetBool = [&](const TCHAR* Name, bool Value)
    {
        auto* P = FindFProperty<FBoolProperty>(Helper->GetClass(), Name);
        if (P) P->SetPropertyValue_InContainer(Helper, Value);
        return P != nullptr;
    };
    auto SetObject = [&](const TCHAR* Name, UObject* Value)
    {
        auto* P = FindFProperty<FObjectPropertyBase>(Helper->GetClass(), Name);
        if (P) P->SetObjectPropertyValue_InContainer(Helper, Value);
        return P != nullptr;
    };
    // Seed only the admitted receipt. The saved Stop/Retire bytecode and native
    // multicast operations run unmodified; Configure admission is tested apart.
    auto Capture = [&](UOSPlusEnergyFilterTestWidget* W, bool Energy, bool Max)
    {
        bool OK = SetObject(TEXT("EnergyController"), PC) && SetObject(TEXT("EnergyPlayerState"), PS)
            && SetObject(TEXT("EnergyWidget"), W) && SetBool(TEXT("EnergyOwnsBindings"), true)
            && SetBool(TEXT("EnergyActive"), false) && SetBool(Channels[0].OriginalFlag, Energy)
            && SetBool(Channels[1].OriginalFlag, Max);
        if (Energy)
        {
            PS->OnEnergyChanged.RemoveDynamic(W, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
            FScriptDelegate D; D.BindUFunction(Helper, Channels[0].Handler); PS->OnEnergyChanged.AddUnique(D);
        }
        if (Max)
        {
            PS->OnMaxEnergyChanged.RemoveDynamic(W, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
            FScriptDelegate D; D.BindUFunction(Helper, Channels[1].Handler); PS->OnMaxEnergyChanged.AddUnique(D);
        }
        return OK;
    };
    auto Retire = [&]() { Helper->ProcessEvent(Helper->FindFunction(RetireName), nullptr); };
    auto HelperRemoved = [&]()
    {
        return !PS->OnEnergyChanged.Contains(Helper, Channels[0].Handler)
            && !PS->OnMaxEnergyChanged.Contains(Helper, Channels[1].Handler)
            && !Flag(Helper, TEXT("EnergyOwnsBindings")) && !Flag(Helper, TEXT("EnergyActive"));
    };
    auto Emit = [&]() { PS->OnEnergyChanged.Broadcast(25, 100); PS->OnMaxEnergyChanged.Broadcast(100, 100); };
    PS->OnEnergyChanged.AddDynamic(Old, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PS->OnMaxEnergyChanged.AddDynamic(Old, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    PS->OnEnergyChanged.AddDynamic(Other, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PS->OnMaxEnergyChanged.AddDynamic(Other, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    RemotePS->OnEnergyChanged.AddDynamic(Remote, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    const bool Captured = Capture(Old, true, true);
    Stop(Helper); Stop(Helper); Emit();
    const bool NormalRestore = Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 1 && HelperRemoved();
    Capture(Old, true, true);
    PS->OnEnergyChanged.AddDynamic(Current, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PS->OnMaxEnergyChanged.AddDynamic(Current, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    Retire(); Emit();
    const bool Retired = HelperRemoved() && Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 1
        && Current->EnergyCalls == 1 && Current->MaxEnergyCalls == 1 && Other->EnergyCalls == 2 && Other->MaxEnergyCalls == 2;
    Retire(); Stop(Helper); Emit();
    const bool Repeat = Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 1 && Current->EnergyCalls == 2;
    // Simulate native reattachment to the outgoing widget just before refresh.
    Capture(Old, true, true);
    PS->OnEnergyChanged.AddDynamic(Old, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PS->OnMaxEnergyChanged.AddDynamic(Old, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    Retire(); Emit();
    const bool ReboundRetired = HelperRemoved() && Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 1
        && Current->EnergyCalls == 3 && Current->MaxEnergyCalls == 3;
    // Repeated Strikes at full energy and later spend/regain must not reach Old.
    for (int32 I = 0; I < 3; ++I) PS->OnEnergyChanged.Broadcast(100, 100);
    PS->OnEnergyChanged.Broadcast(100, 0); PS->OnEnergyChanged.Broadcast(0, 100);
    const bool NoHiddenCalls = Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 1
        && Current->EnergyCalls == 8 && Other->EnergyCalls == 9;
    Capture(Current, true, true); Retire();
    PS->OnEnergyChanged.AddDynamic(Current, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PS->OnMaxEnergyChanged.AddDynamic(Current, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    Capture(Current, true, true); Stop(Helper); Emit();
    const bool CurrentRestored = HelperRemoved() && Current->EnergyCalls == 9 && Current->MaxEnergyCalls == 4
        && Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 1;
    // The uncaptured channel is outside our receipt, even on the old widget.
    Capture(Old, true, false);
    PS->OnEnergyChanged.AddDynamic(Old, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PS->OnMaxEnergyChanged.AddDynamic(Old, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    Retire(); Emit(); RemotePS->OnEnergyChanged.Broadcast(0, 100);
    const bool UncapturedPreserved = Old->EnergyCalls == 1 && Old->MaxEnergyCalls == 2
        && Current->EnergyCalls == 10 && Current->MaxEnergyCalls == 5
        && Other->EnergyCalls == 11 && Other->MaxEnergyCalls == 6 && Remote->EnergyCalls == 1;
    SetBool(Channels[0].OriginalFlag, true); SetBool(Channels[1].OriginalFlag, true);
    Retire();
    const bool EmptySafe = HelperRemoved() && !Flag(Helper, Channels[0].OriginalFlag) && !Flag(Helper, Channels[1].OriginalFlag);
    Cleanup();
    const bool Passed = Ownership && Captured && NormalRestore && Retired && Repeat && ReboundRetired
        && NoHiddenCalls && CurrentRestored && UncapturedPreserved && EmptySafe;
    return FString::Printf(TEXT("%s: saved energy retirement ownership=%d capture=%d normal_restore=%d retire=%d repeat=%d rebound=%d hidden_quiet=%d current_restore=%d uncaptured_independent_remote=%d empty=%d; exact saved Stop/Retire graphs with synthetic admitted binding receipts; audible gameplay remains a runtime check"),
        Passed ? TEXT("PASS") : TEXT("FAIL"), Ownership, Captured, NormalRestore, Retired, Repeat, ReboundRetired,
        NoHiddenCalls, CurrentRestored, UncapturedPreserved, EmptySafe);
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::CreatePracticeEnergyFilter()
{
    if (FPackageName::DoesPackageExist(PracticeEnergy::PackagePath) || FindObject<UObject>(nullptr, PracticeEnergy::ObjectPath))
        return TEXT("ERROR: Practice energy asset already exists; inspect before replacing");
    auto* Package = CreatePackage(PracticeEnergy::PackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    FString Error;
    if (!BP || !PracticeEnergy::BuildGraph(BP, true, Error)) return TEXT("ERROR: unsaved energy graph: ") + Error;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return TEXT("ERROR: energy graph did not compile; inspect unsaved asset");
    PracticeEnergy::Defaults(BP); FAssetRegistryModule::AssetCreated(BP); Package->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: energy asset save failed");
    return TEXT("OK: separate inactive Practice nameplate energy filter saved; exact original callbacks replaced only with captured presence flags; runtime Lua forwarding/cooked import controls pending");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeEnergyFilter()
{
    using namespace PracticeEnergy;
    auto* Saved = LoadObject<UBlueprint>(nullptr, PracticeEnergy::ObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!Saved || !Saved->GeneratedClass || !World) return TEXT("ERROR: saved energy helper/editor world missing");
    if (!Contract(Saved->GeneratedClass)) return TEXT("ERROR: saved energy API or native float forwarding signature missing");
    const auto* CDO = Cast<AActor>(Saved->GeneratedClass->GetDefaultObject());
    const bool DefaultInactive = CDO && !CDO->GetIsReplicated() && !CDO->PrimaryActorTick.bCanEverTick
        && !CDO->PrimaryActorTick.bStartWithTickEnabled && !Flag(CDO->GetClass()->GetDefaultObject(), TEXT("EnergyActive"))
        && !Flag(CDO->GetClass()->GetDefaultObject(), TEXT("EnergyOwnsBindings"));
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    TGuardValue<bool> AllowScript(GAllowActorScriptExecutionInEditor, true);
    auto* SavedActor = World->SpawnActor<AActor>(Saved->GeneratedClass, Spawn);
    if (!SavedActor) return TEXT("ERROR: saved energy actor fixture failed");
    const bool RejectNull = !Configure(SavedActor, nullptr, nullptr, true, true);
    Stop(SavedActor); Stop(SavedActor);
    const bool RepeatStop = !Flag(SavedActor, TEXT("EnergyActive")) && !Flag(SavedActor, TEXT("EnergyOwnsBindings"));
    World->DestroyActor(SavedActor);

    auto* ControlBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(),
        MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("PracticeEnergyControl")),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    FString Error;
    if (!ControlBP || !BuildGraph(ControlBP, false, Error)) return TEXT("ERROR: transient energy graph: ") + Error;
    ControlBP->SetFlags(RF_Transient); FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(ControlBP);
    FKismetEditorUtilities::CompileBlueprint(ControlBP);
    if (ControlBP->Status == BS_Error || !ControlBP->GeneratedClass) return TEXT("ERROR: transient energy compile failed");
    if (!Contract(ControlBP->GeneratedClass)) return TEXT("ERROR: transient energy API or native float forwarding signature missing");
    Defaults(ControlBP);
    auto* Listener = World->SpawnActor<AActor>(ControlBP->GeneratedClass, Spawn);
    auto* PSA = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    auto* PSB = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    if (!Listener || !PSA || !PSB) return TEXT("ERROR: transient energy fixtures unavailable");
    auto* WidgetA = NewObject<UOSPlusEnergyFilterTestWidget>(World, NAME_None, RF_Transient);
    auto* WidgetB = NewObject<UOSPlusEnergyFilterTestWidget>(World, NAME_None, RF_Transient);
    auto* Other = NewObject<UOSPlusEnergyFilterTestWidget>(World, NAME_None, RF_Transient);
    WidgetA->DebugEnergyOwnerState = PSA; WidgetB->DebugEnergyOwnerState = PSB;
    PSA->OnEnergyChanged.AddDynamic(WidgetA, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PSA->OnMaxEnergyChanged.AddDynamic(WidgetA, &UOSPlusEnergyFilterTestWidget::UpdateMaxEnergy);
    PSA->OnEnergyChanged.AddDynamic(Other, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    PSB->OnEnergyChanged.AddDynamic(WidgetB, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    const bool Configured = Configure(Listener, PSA, WidgetA, true, true);
    Configure(Listener, PSA, WidgetA, true, true);
    PSA->OnEnergyChanged.Broadcast(100, 100); PSA->OnMaxEnergyChanged.Broadcast(100, 100);
    const bool EqualSkipped = Count(Listener, TEXT("EnergyCallbackCount")) == 1 && Count(Listener, TEXT("EnergyEqualSkipped")) == 1
        && Count(Listener, TEXT("MaxEnergyCallbackCount")) == 1 && Count(Listener, TEXT("MaxEnergyEqualSkipped")) == 1
        && Count(Listener, TEXT("EnergyForwardCount")) == 0 && WidgetA->EnergyCalls == 0 && WidgetA->MaxEnergyCalls == 0;
    PSA->OnEnergyChanged.Broadcast(10.25f, 99.75f);
    const auto* Old = FindFProperty<FFloatProperty>(Listener->GetClass(), TEXT("ControlOldValue"));
    const auto* New = FindFProperty<FFloatProperty>(Listener->GetClass(), TEXT("ControlNewValue"));
    const auto* ForwardWidget = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("ControlWidget"));
    const auto* ForwardPS = FindFProperty<FObjectPropertyBase>(Listener->GetClass(), TEXT("ControlPlayerState"));
    const bool EnergyPayload = Old && New && ForwardWidget && ForwardPS
        && Old->GetPropertyValue_InContainer(Listener) == 10.25f && New->GetPropertyValue_InContainer(Listener) == 99.75f
        && ForwardWidget->GetObjectPropertyValue_InContainer(Listener) == WidgetA
        && ForwardPS->GetObjectPropertyValue_InContainer(Listener) == PSA;
    PSA->OnMaxEnergyChanged.Broadcast(100, 125);
    const bool TypedPayload = EnergyPayload && Old->GetPropertyValue_InContainer(Listener) == 100
        && New->GetPropertyValue_InContainer(Listener) == 125 && Count(Listener, TEXT("EnergyForwardCount")) == 1
        && Count(Listener, TEXT("MaxEnergyForwardCount")) == 1;
    const bool DuplicateAndIndependent = Count(Listener, TEXT("EnergyCallbackCount")) == 2 && Other->EnergyCalls == 2
        && WidgetA->EnergyCalls == 0 && WidgetA->MaxEnergyCalls == 0;
    auto* BusyProperty = FindFProperty<FBoolProperty>(Listener->GetClass(), TEXT("EnergyBusy"));
    BusyProperty->SetPropertyValue_InContainer(Listener, true);
    PSA->OnEnergyChanged.Broadcast(20, 30);
    const bool ReentrySkipped = Count(Listener, TEXT("EnergyReentrySkips")) == 1
        && Count(Listener, TEXT("EnergyForwardCount")) == 1;
    BusyProperty->SetPropertyValue_InContainer(Listener, false);
    Stop(Listener); Stop(Listener);
    PSA->OnEnergyChanged.Broadcast(1, 2); PSA->OnMaxEnergyChanged.Broadcast(3, 4);
    const bool RestoredOnce = WidgetA->EnergyCalls == 1 && WidgetA->MaxEnergyCalls == 1 && Other->EnergyCalls == 4
        && Count(Listener, TEXT("EnergyCallbackCount")) == 3;
    const bool WrongOwnerRejected = !Configure(Listener, PSA, WidgetB, true, true)
        && Count(Listener, TEXT("EnergyLastResult")) == 12;
    Configure(Listener, PSA, WidgetA, true, true);
    const bool Replaced = Configure(Listener, PSB, WidgetB, true, false);
    PSA->OnEnergyChanged.Broadcast(2, 3); PSB->OnEnergyChanged.Broadcast(5, 6); PSB->OnMaxEnergyChanged.Broadcast(100, 200);
    const bool ReplacementPayload = Replaced && WidgetA->EnergyCalls == 2 && WidgetB->EnergyCalls == 0
        && WidgetB->MaxEnergyCalls == 0 && Count(Listener, TEXT("EnergyCallbackCount")) == 4
        && Count(Listener, TEXT("MaxEnergyCallbackCount")) == 2;
    Stop(Listener); PSB->OnEnergyChanged.Broadcast(7, 8); PSB->OnMaxEnergyChanged.Broadcast(200, 300);
    const bool AbsentNotRestored = WidgetB->EnergyCalls == 1 && WidgetB->MaxEnergyCalls == 0;
    const bool BothAbsentRejected = !Configure(Listener, PSB, WidgetB, false, false)
        && Count(Listener, TEXT("EnergyLastResult")) == 23;
    Configure(Listener, PSB, WidgetB, true, false);
    WidgetB->DebugEnergyOwnerState = PSA; Stop(Listener); PSB->OnEnergyChanged.Broadcast(8, 9);
    const bool ChangedOwnerNotRestored = WidgetB->EnergyCalls == 1 && !Flag(Listener, TEXT("EnergyOwnsBindings"));
    // EndPlay executes our same targeted Stop path; it does not globally clear.
    WidgetB->DebugEnergyOwnerState = PSB;
    PSB->OnEnergyChanged.AddDynamic(WidgetB, &UOSPlusEnergyFilterTestWidget::UpdateEnergy);
    Configure(Listener, PSB, WidgetB, true, false);
    auto* EndFunction = Listener->FindFunction(TEXT("ReceiveEndPlay"));
    FStructOnScope EndParams(EndFunction);
    Listener->ProcessEvent(EndFunction, EndParams.GetStructMemory());
    PSB->OnEnergyChanged.Broadcast(9, 10);
    const bool EndPlayRestored = WidgetB->EnergyCalls == 2 && !Flag(Listener, TEXT("EnergyActive"));
    World->DestroyActor(Listener); World->DestroyActor(PSA); World->DestroyActor(PSB);
    const bool Passed = DefaultInactive && RejectNull && RepeatStop && Configured && EqualSkipped && TypedPayload
        && DuplicateAndIndependent && ReentrySkipped && RestoredOnce && WrongOwnerRejected && ReplacementPayload && AbsentNotRestored
        && BothAbsentRejected && ChangedOwnerNotRestored && EndPlayRestored;
    return FString::Printf(TEXT("%s: energy controls defaults=%d null=%d repeat_stop=%d configure=%d equal_skipped=%d typed_payload=%d duplicate_independent=%d reentry=%d restore_once=%d wrong_owner=%d replacement=%d absent_not_restored=%d both_absent=%d changed_owner=%d end_play=%d; synthetic delegate controls only; live binding snapshot, Lua forwarding and sound gate remain runtime checks"),
        Passed ? TEXT("PASS") : TEXT("FAIL"), DefaultInactive, RejectNull, RepeatStop, Configured, EqualSkipped, TypedPayload,
        DuplicateAndIndependent, ReentrySkipped, RestoredOnce, WrongOwnerRejected, ReplacementPayload, AbsentNotRestored,
        BothAbsentRejected, ChangedOwnerNotRestored, EndPlayRestored);
}
