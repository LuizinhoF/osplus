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
#include "K2Node_AddDelegate.h"
#include "K2Node_CallFunction.h"
#include "K2Node_CustomEvent.h"
#include "K2Node_RemoveDelegate.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/PackageName.h"
#include "Modules/ModuleManager.h"
#include "PMMatchmakingModel.h"
#include "UObject/UnrealType.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, OSPlusDebugAuthoring)

namespace
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugObserver/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugObserver/ModActor.ModActor");
const TCHAR* Delegates[] = {
    TEXT("StartMatchmakingV2RequestCompleted"),
    TEXT("GetMatchmakingStatusV2RequestCompleted"),
    TEXT("StopMatchmakingV2RequestCompleted")
};
const TCHAR* Events[] = {
    TEXT("OSPlusDebug_StartCompleted"), TEXT("OSPlusDebug_StatusCompleted"), TEXT("OSPlusDebug_StopCompleted")
};
const TCHAR* Counters[] = { TEXT("StartCount"), TEXT("StatusCount"), TEXT("StopCount") };

bool Link(UEdGraphPin* Output, UEdGraphPin* Input)
{
    return Output && Input && GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Output, Input);
}

UK2Node_CustomEvent* ModelEvent(UEdGraph* Graph, const TCHAR* Name, int32 Y)
{
    FGraphNodeCreator<UK2Node_CustomEvent> Creator(*Graph);
    auto* Event = Creator.CreateNode();
    Event->CustomFunctionName = Name;
    Event->NodePosY = Y;
    Creator.Finalize();
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Object;
    Type.PinSubCategoryObject = UPMMatchmakingModel::StaticClass();
    Event->CreateUserDefinedPin(TEXT("Model"), Type, EGPD_Output);
    return Event;
}

bool AddCounter(UBlueprint* BP, UEdGraph* Graph, UK2Node_CustomEvent* Event, int32 Index)
{
    const auto* Schema = GetDefault<UEdGraphSchema_K2>();
    const int32 Y = 700 + Index * 350;
    auto* Get = Schema->SpawnVariableGetNode(FVector2D(300, Y+150), Graph, Counters[Index], BP->SkeletonGeneratedClass);
    auto* Set = Schema->SpawnVariableSetNode(FVector2D(850, Y), Graph, Counters[Index], BP->SkeletonGeneratedClass);
    FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
    auto* Add = Creator.CreateNode();
    Add->SetFromFunction(UKismetMathLibrary::StaticClass()->FindFunctionByName(TEXT("Add_IntInt")));
    Add->NodePosX = 550;
    Add->NodePosY = Y+150;
    Creator.Finalize();
    Add->FindPinChecked(TEXT("B"))->DefaultValue = TEXT("1");
    return Link(Event->FindPin(UEdGraphSchema_K2::PN_Then), Set->GetExecPin())
        && Link(Get->GetValuePin(), Add->FindPin(TEXT("A")))
        && Link(Add->GetReturnValuePin(), Set->FindPin(Counters[Index]));
}
}

FString UOSPlusDebugAuthoringLibrary::CreateMatchmakingObserver()
{
    // Deliberately create-only: never overwrite a contributor's existing Blueprint.
    if (FPackageName::DoesPackageExist(PackagePath) || FindObject<UObject>(nullptr, ObjectPath))
        return TEXT("ERROR: observer already exists; inspect it instead of overwriting");

    auto* Package = CreatePackage(PackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP) return TEXT("ERROR: could not create observer");
    BP->BlueprintDescription = TEXT("DEV ONLY. Typed native completion listener; no networking, UI, or matchmaking actions. Lua registers the three OSPlusDebug_*Completed events.");
    FEdGraphPinType IntType;
    IntType.PinCategory = UEdGraphSchema_K2::PC_Int;
    for (const auto* Name : Counters)
    {
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, IntType, TEXT("0")))
            return TEXT("ERROR: counter creation failed");
        BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, TEXT("ObserverGraph"), UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP, Graph);
    auto* Bind = ModelEvent(Graph, TEXT("OSPlusDebug_Bind"), 0);
    auto* Unbind = ModelEvent(Graph, TEXT("OSPlusDebug_Unbind"), 300);
    UEdGraphPin* BindExec = Bind->FindPin(UEdGraphSchema_K2::PN_Then);
    UEdGraphPin* UnbindExec = Unbind->FindPin(UEdGraphSchema_K2::PN_Then);

    for (int32 Index = 0; Index < 3; ++Index)
    {
        auto* Property = FindFProperty<FMulticastDelegateProperty>(UPMMatchmakingModel::StaticClass(), Delegates[Index]);
        if (!Property || !Property->SignatureFunction) return TEXT("ERROR: native delegate schema missing");
        auto* Event = UK2Node_CustomEvent::CreateFromFunction(FVector2D(0, 700+Index*350), Graph,
            Events[Index], Property->SignatureFunction, false);
        if (!Event || !AddCounter(BP, Graph, Event, Index)) return TEXT("ERROR: callback graph wiring failed");

        FGraphNodeCreator<UK2Node_AddDelegate> AddCreator(*Graph);
        auto* Add = AddCreator.CreateNode();
        Add->SetFromProperty(Property, false, UPMMatchmakingModel::StaticClass());
        Add->NodePosX = 350 + Index*400;
        AddCreator.Finalize();
        FGraphNodeCreator<UK2Node_RemoveDelegate> RemoveCreator(*Graph);
        auto* Remove = RemoveCreator.CreateNode();
        Remove->SetFromProperty(Property, false, UPMMatchmakingModel::StaticClass());
        Remove->NodePosX = 350 + Index*400;
        Remove->NodePosY = 300;
        RemoveCreator.Finalize();

        if (!Link(BindExec, Add->GetExecPin()) || !Link(UnbindExec, Remove->GetExecPin())
            || !Link(Bind->FindPin(TEXT("Model")), Add->FindPin(UEdGraphSchema_K2::PN_Self))
            || !Link(Unbind->FindPin(TEXT("Model")), Remove->FindPin(UEdGraphSchema_K2::PN_Self))
            || !Link(Event->FindPin(UK2Node_Event::DelegateOutputName), Add->GetDelegatePin())
            || !Link(Event->FindPin(UK2Node_Event::DelegateOutputName), Remove->GetDelegatePin()))
            return TEXT("ERROR: delegate graph wiring failed");
        BindExec = Add->GetThenPin();
        UnbindExec = Remove->GetThenPin();
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return TEXT("ERROR: Blueprint compilation failed; inspect compiler log");
    FAssetRegistryModule::AssetCreated(BP);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: saving failed");
    return TEXT("OK: created and compiled /Game/Mods/OSPlusDebugObserver/ModActor");
}

FString UOSPlusDebugAuthoringLibrary::TestMatchmakingObserver()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, ObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || !World) return TEXT("ERROR: observer/editor world missing");
    auto* Bind = BP->GeneratedClass->FindFunctionByName(TEXT("OSPlusDebug_Bind"));
    auto* Unbind = BP->GeneratedClass->FindFunctionByName(TEXT("OSPlusDebug_Unbind"));
    if (!Bind || !Unbind) return TEXT("ERROR: observer functions missing");
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) return TEXT("ERROR: transient observer spawn failed");
    auto* Model = NewObject<UPMMatchmakingModel>(Actor);
    struct { UPMMatchmakingModel* Model; } Params{Model};
    // Permit BP execution only inside this bounded editor test; restores on return.
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor, true);
    Actor->ProcessEvent(Bind, &Params);
    Actor->ProcessEvent(Bind, &Params); // Rebinding must not duplicate a callback.
    FMatchmakingStatusV2Union Status;
    Status.State = EMatchmakingStateV2::Idle;
    FErrorResponseV1 Error;
    Error.code = EErrorResponseV1Code::NoError;
    Model->StartMatchmakingV2RequestCompleted.Broadcast(true, TEXT("editor-synthetic"), Status, Error);
    Model->GetMatchmakingStatusV2RequestCompleted.Broadcast(true, TEXT("editor-synthetic"), Status, Error);
    Model->StopMatchmakingV2RequestCompleted.Broadcast(false, TEXT("editor-synthetic"), Status, Error);
    bool Passed = true;
    for (const auto* Name : Counters)
    {
        auto* Counter = FindFProperty<FIntProperty>(Actor->GetClass(), Name);
        Passed &= Counter && Counter->GetPropertyValue_InContainer(Actor) == 1;
    }
    Actor->ProcessEvent(Unbind, &Params);
    Model->StartMatchmakingV2RequestCompleted.Broadcast(true, TEXT("editor-synthetic"), Status, Error);
    Model->GetMatchmakingStatusV2RequestCompleted.Broadcast(true, TEXT("editor-synthetic"), Status, Error);
    Model->StopMatchmakingV2RequestCompleted.Broadcast(true, TEXT("editor-synthetic"), Status, Error);
    for (const auto* Name : Counters)
    {
        auto* Counter = FindFProperty<FIntProperty>(Actor->GetClass(), Name);
        Passed &= Counter && Counter->GetPropertyValue_InContainer(Actor) == 1;
    }
    World->DestroyActor(Actor);
    return Passed ? TEXT("PASS: 3 typed callbacks, duplicate binding suppressed, targeted unbinding verified (synthetic editor test only)")
                  : TEXT("FAIL: callback counters or unbinding failed");
}
