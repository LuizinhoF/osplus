#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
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
#include "Misc/PackageName.h"
#include "PracticePresentationSchema.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"

namespace PracticePresentation
{
constexpr const TCHAR* PackagePath = TEXT("/Game/Mods/OSPlusDebugPracticePresentation/ModActor");
constexpr const TCHAR* ObjectPath = TEXT("/Game/Mods/OSPlusDebugPracticePresentation/ModActor.ModActor");
constexpr const TCHAR* ResolveName = TEXT("ResolveNameplateClass");
constexpr const TCHAR* ResolveBotName = TEXT("ResolveBotNameplateClass");

FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Object;
    Type.PinSubCategoryObject = Class;
    return Type;
}

FEdGraphPinType ClassType()
{
    FEdGraphPinType Type;
    Type.PinCategory = UEdGraphSchema_K2::PC_Class;
    Type.PinSubCategoryObject = UObject::StaticClass();
    return Type;
}

// Every graph node references stock Engine functions or the real Prometheus
// schema. No authoring function, nameplate fallback, role write, or timer is
// emitted. False guards return a null class before evaluating the next stage.
struct Builder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    UEdGraphPin* Self = nullptr;
    bool OK = true;
    int32 X = 300;
    const TCHAR* FunctionName = ResolveName;

    UEdGraphPin* Pin(UEdGraphNode* Node, FName Name)
    {
        auto* Result = Node ? Node->FindPin(Name) : nullptr;
        OK &= Result != nullptr;
        return Result;
    }

    void Link(UEdGraphPin* Out, UEdGraphPin* In)
    {
        OK &= Out && In && GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Out, In);
    }

    void Default(UEdGraphNode* Node, const TCHAR* Name, const TCHAR* Value)
    {
        if (auto* P = Pin(Node, Name)) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*P, Value);
    }

    UK2Node_CallFunction* Call(UClass* Class, const TCHAR* Name, UEdGraphPin* Target = nullptr, UEdGraphPin* WorldContext = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        auto* Function = Class->FindFunctionByName(Name);
        if (Function) Node->SetFromFunction(Function); else OK = false;
        Node->NodePosX = X; X += 260;
        Creator.Finalize();
        if (Target) Link(Target, Pin(Node, UEdGraphSchema_K2::PN_Self));
        if (auto* Context = Node->FindPin(TEXT("WorldContextObject"))) Link(WorldContext ? WorldContext : Self, Context);
        return Node;
    }

    UEdGraphPin* Get(UClass* Class, const TCHAR* Name, UEdGraphPin* Target)
    {
        auto* Node = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, 200), Graph, Name, Class);
        X += 260;
        Link(Target, Pin(Node, UEdGraphSchema_K2::PN_Self));
        return Node->GetValuePin();
    }

    UEdGraphPin* CastObject(UEdGraphPin* Value, UClass* Class)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        Node->TargetType = Class;
        Node->NodePosX = X; Node->NodePosY = 200; X += 260;
        Creator.Finalize();
        // PostPlacedNewNode inside Finalize applies the editor preference.
        // Set the required purity after it and before linking pins.
        Node->SetPurity(true);
        Link(Value, Node->GetCastSourcePin());
        return Node->GetCastResultPin();
    }

    UK2Node_FunctionResult* Result()
    {
        FGraphNodeCreator<UK2Node_FunctionResult> Creator(*Graph);
        auto* Node = Creator.CreateNode();
        Node->FunctionReference.SetSelfMember(FunctionName);
        Node->NodePosX = X; Node->NodePosY = 400; X += 260;
        Creator.Finalize();
        if (!Node->FindPin(UEdGraphSchema_K2::PN_ReturnValue))
            Node->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, ClassType(), EGPD_Input);
        return Node;
    }

    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition)
    {
        FGraphNodeCreator<UK2Node_IfThenElse> Creator(*Graph);
        auto* Branch = Creator.CreateNode();
        Branch->NodePosX = X; X += 260;
        Creator.Finalize();
        Link(Exec, Branch->GetExecPin());
        Link(Condition, Branch->GetConditionPin());
        Link(Branch->GetElsePin(), Pin(Result(), UEdGraphSchema_K2::PN_Execute));
        return Branch->GetThenPin();
    }

    UEdGraphPin* Valid(UEdGraphPin* Exec, UEdGraphPin* Object)
    {
        auto* Check = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid"));
        Link(Object, Pin(Check, TEXT("Object")));
        return Guard(Exec, Check->GetReturnValuePin());
    }

    UEdGraphPin* EqualObject(UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* Check = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject"));
        Link(A, Pin(Check, TEXT("A"))); Link(B, Pin(Check, TEXT("B")));
        return Check->GetReturnValuePin();
    }

    UEdGraphPin* Not(UEdGraphPin* Value)
    {
        auto* Check = Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool"));
        Link(Value, Pin(Check, TEXT("A"))); return Check->GetReturnValuePin();
    }

    UEdGraphPin* Sequence(UEdGraphPin* Exec, UK2Node_CallFunction* Node)
    {
        if (!Node->GetExecPin()) return Exec;
        Link(Exec, Node->GetExecPin()); return Node->GetThenPin();
    }
};

// Shared by the saved bot resolver and its unsaved compiled ownership control.
// Native current-world/local-player admission surrounds this block only in the
// saved resolver; the control does not alter or weaken the saved graph.
UEdGraphPin* BotOwnership(Builder& G, UEdGraphPin* Exec, UEdGraphPin* Pawn,
    UEdGraphPin*& PS, UEdGraphPin*& Controller)
{
    Exec = G.Valid(Exec, Pawn);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Not(G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin()));
    PS = G.CastObject(G.Get(APawn::StaticClass(), TEXT("PlayerState"), Pawn), APMPlayerState::StaticClass());
    Exec = G.Valid(Exec, PS);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APlayerState::StaticClass(), TEXT("IsABot"), PS)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APawn::StaticClass(), TEXT("IsBotControlled"), Pawn)->GetReturnValuePin());
    Controller = G.CastObject(G.Call(APawn::StaticClass(), TEXT("GetController"), Pawn)->GetReturnValuePin(), APMAIController::StaticClass());
    Exec = G.Valid(Exec, Controller);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Controller)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.EqualObject(PS, G.Get(AController::StaticClass(), TEXT("PlayerState"), Controller)));
    Exec = G.Guard(Exec, G.EqualObject(Pawn, G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), Controller)->GetReturnValuePin()));
    auto* GetPawn = G.Call(APlayerState::StaticClass(), TEXT("GetPawn"), PS);
    Exec = G.Sequence(Exec, GetPawn);
    Exec = G.Guard(Exec, G.EqualObject(Pawn, GetPawn->GetReturnValuePin()));
    return G.Guard(Exec, G.EqualObject(Controller, G.Call(AActor::StaticClass(), TEXT("GetOwner"), PS)->GetReturnValuePin()));
}

bool BuildBotResolver(UBlueprint* BP, bool OwnershipControlOnly)
{
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, ResolveBotName, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
    UK2Node_FunctionEntry* Entry = nullptr;
    for (const auto& Node : Graph->Nodes) if (auto* Value = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = Value;
    if (!Entry) return false;
    Entry->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
    Entry->CreateUserDefinedPin(TEXT("Pawn"), ObjectType(APMCharacter::StaticClass()), EGPD_Output);
    Builder G{BP, Graph}; G.FunctionName = ResolveBotName;
    auto* Result = G.Result();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FGraphNodeCreator<UK2Node_Self> SelfCreator(*Graph);
    auto* Self = SelfCreator.CreateNode(); SelfCreator.Finalize(); G.Self = Self->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Pawn = G.Pin(Entry, TEXT("Pawn"));
    auto* Exec = G.Valid(G.Pin(Entry, UEdGraphSchema_K2::PN_Then), Pawn);
    UEdGraphPin* PC = nullptr;
    UEdGraphPin* LocalPS = nullptr;
    UEdGraphPin* GS = nullptr;
    if (!OwnershipControlOnly)
    {
        Exec = G.Guard(Exec, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin());
        auto* Level = G.Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
        G.Default(Level, TEXT("bRemovePrefixString"), TEXT("true")); Exec = G.Sequence(Exec, Level);
        auto* CorrectMap = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        G.Link(Level->GetReturnValuePin(), G.Pin(CorrectMap, TEXT("A"))); G.Default(CorrectMap, TEXT("B"), TEXT("GameMapPractice"));
        Exec = G.Guard(Exec, CorrectMap->GetReturnValuePin());
        auto* GetPC = G.Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController")); G.Default(GetPC, TEXT("PlayerIndex"), TEXT("0"));
        PC = G.CastObject(GetPC->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
        Exec = G.Valid(Exec, PC);
        Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin());
        Exec = G.Guard(Exec, G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin());
        LocalPS = G.CastObject(G.Get(AController::StaticClass(), TEXT("PlayerState"), PC), APMPlayerState::StaticClass());
        Exec = G.Valid(Exec, LocalPS);
        Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), LocalPS)->GetReturnValuePin());
        Exec = G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), LocalPS)->GetReturnValuePin());
        GS = G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"))->GetReturnValuePin();
        Exec = G.Valid(Exec, GS);
    }
    UEdGraphPin* PS = nullptr; UEdGraphPin* Controller = nullptr;
    Exec = BotOwnership(G, Exec, Pawn, PS, Controller);
    if (OwnershipControlOnly)
    {
        G.Link(Exec, G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
        GetDefault<UEdGraphSchema_K2>()->TrySetDefaultObject(*G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue), UPMCharacterNameplate::StaticClass());
        return G.OK;
    }
    Exec = G.Guard(Exec, G.Not(G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin()));
    Exec = G.Guard(Exec, G.Not(G.EqualObject(PS, LocalPS)));
    Exec = G.Guard(Exec, G.Not(G.EqualObject(Controller, PC)));
    // GameplayStatics obtains the native actor world, including streamed levels.
    // Comparing the current GameState avoids UE4SS actor outer-world semantics.
    for (auto* Object : {Pawn, PS, Controller})
        Exec = G.Guard(Exec, G.EqualObject(GS, G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"), nullptr, Object)->GetReturnValuePin()));
    auto* Skin = G.Call(APMCharacter::StaticClass(), TEXT("GetSkinData"), Pawn)->GetReturnValuePin();
    Exec = G.Valid(Exec, Skin);
    auto* SoftClass = G.Get(UPMSkinData::StaticClass(), TEXT("CharacterNameplateClass"), Skin);
    auto* HasClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidSoftClassReference"));
    G.Link(SoftClass, G.Pin(HasClass, TEXT("SoftClassReference"))); Exec = G.Guard(Exec, HasClass->GetReturnValuePin());
    auto* Load = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("LoadClassAsset_Blocking"));
    G.Link(SoftClass, G.Pin(Load, TEXT("AssetClass"))); Exec = G.Sequence(Exec, Load);
    auto* IsClassValid = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidClass"));
    G.Link(Load->GetReturnValuePin(), G.Pin(IsClassValid, TEXT("Class"))); Exec = G.Guard(Exec, IsClassValid->GetReturnValuePin());
    auto* IsNameplate = G.Call(UKismetMathLibrary::StaticClass(), TEXT("ClassIsChildOf"));
    G.Link(Load->GetReturnValuePin(), G.Pin(IsNameplate, TEXT("TestClass")));
    GetDefault<UEdGraphSchema_K2>()->TrySetDefaultObject(*G.Pin(IsNameplate, TEXT("ParentClass")), UPMCharacterNameplate::StaticClass());
    Exec = G.Guard(Exec, IsNameplate->GetReturnValuePin());
    G.Link(Exec, G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    G.Link(Load->GetReturnValuePin(), G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    return G.OK;
}

// Exercise the typed property -> stock soft-class validation/load path in an
// unsaved graph. The cooked resolver's local-Practice guards remain intact.
bool TestCompiledSoftClassPath(UWorld* World)
{
    auto* ControlBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(),
        MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("PracticePresentationControl")),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!ControlBP) return false;
    ControlBP->SetFlags(RF_Transient);
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(ControlBP, ResolveName,
        UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(ControlBP, Graph, true, static_cast<UFunction*>(nullptr));
    UK2Node_FunctionEntry* Entry = nullptr;
    for (const auto& Node : Graph->Nodes) if (auto* Candidate = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = Candidate;
    if (!Entry) return false;
    Entry->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
    Entry->CreateUserDefinedPin(TEXT("Skin"), ObjectType(UPMSkinData::StaticClass()), EGPD_Output);
    Builder G{ControlBP, Graph};
    auto* Result = G.Result();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(ControlBP);
    auto* Skin = G.Pin(Entry, TEXT("Skin"));
    auto* Exec = G.Valid(G.Pin(Entry, UEdGraphSchema_K2::PN_Then), Skin);
    auto* SoftClass = G.Get(UPMSkinData::StaticClass(), TEXT("CharacterNameplateClass"), Skin);
    auto* HasClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidSoftClassReference"));
    G.Link(SoftClass, G.Pin(HasClass, TEXT("SoftClassReference")));
    Exec = G.Guard(Exec, HasClass->GetReturnValuePin());
    auto* Load = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("LoadClassAsset_Blocking"));
    G.Link(SoftClass, G.Pin(Load, TEXT("AssetClass")));
    G.Link(Exec, Load->GetExecPin());
    G.Link(Load->GetThenPin(), G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    G.Link(Load->GetReturnValuePin(), G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    if (!G.OK) return false;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(ControlBP);
    FKismetEditorUtilities::CompileBlueprint(ControlBP);
    if (ControlBP->Status == BS_Error || !ControlBP->GeneratedClass) return false;
    auto* Function = ControlBP->GeneratedClass->FindFunctionByName(ResolveName);
    auto* Input = Function ? FindFProperty<FObjectPropertyBase>(Function, TEXT("Skin")) : nullptr;
    auto* Output = Function ? FindFProperty<FClassProperty>(Function, UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
    if (!Function || !Input || !Output) return false;
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(ControlBP->GeneratedClass, Spawn);
    if (!Actor) return false;
    Actor->SetActorTickEnabled(false);
    auto* Fixture = NewObject<UPMSkinData>(GetTransientPackage(), NAME_None, RF_Transient);
    Fixture->CharacterNameplateClass = UPMCharacterNameplate::StaticClass();
    FStructOnScope Params(Function);
    Input->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Fixture);
    Actor->ProcessEvent(Function, Params.GetStructMemory());
    bool Passed = Output->GetObjectPropertyValue_InContainer(Params.GetStructMemory()) == UPMCharacterNameplate::StaticClass();
    Fixture->CharacterNameplateClass.Reset();
    Actor->ProcessEvent(Function, Params.GetStructMemory());
    Passed &= Output->GetObjectPropertyValue_InContainer(Params.GetStructMemory()) == nullptr;
    World->DestroyActor(Actor);
    return Passed;
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::CreateLocalPracticePresentation()
{
    if (FPackageName::DoesPackageExist(PracticePresentation::PackagePath)
        || FindObject<UObject>(nullptr, PracticePresentation::ObjectPath))
        return TEXT("ERROR: Practice presentation asset exists; inspect it instead of overwriting");
    auto* Package = CreatePackage(PracticePresentation::PackagePath);
    auto* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, TEXT("ModActor"),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!BP) return TEXT("ERROR: could not create Practice presentation asset");
    BP->BlueprintDescription = TEXT("DEV ONLY. No automatic behavior. ResolveNameplateClass(Pawn) validates current local authoritative standalone Practice, reads the pawn's real skin soft class and returns its loaded nameplate class. Lua owns the already-tested one-time widget attachment/owner binding. No default-skin fallback.");
    auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, PracticePresentation::ResolveName,
        UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
    UK2Node_FunctionEntry* Entry = nullptr;
    for (const auto& Node : Graph->Nodes) if (auto* Candidate = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = Candidate;
    if (!Entry) return TEXT("ERROR: nameplate resolver function entry missing");
    Entry->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
    Entry->CreateUserDefinedPin(TEXT("Pawn"), PracticePresentation::ObjectType(APMCharacter::StaticClass()), EGPD_Output);
    PracticePresentation::Builder G{BP, Graph};
    auto* FinalResult = G.Result();
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FGraphNodeCreator<UK2Node_Self> SelfCreator(*Graph);
    auto* SelfNode = SelfCreator.CreateNode(); SelfCreator.Finalize();
    G.Self = SelfNode->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Pawn = G.Pin(Entry, TEXT("Pawn"));
    auto* Exec = G.Valid(G.Pin(Entry, UEdGraphSchema_K2::PN_Then), Pawn);
    Exec = G.Guard(Exec, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin());
    auto* Level = G.Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
    G.Default(Level, TEXT("bRemovePrefixString"), TEXT("true"));
    G.Link(Exec, Level->GetExecPin());
    Exec = Level->GetThenPin();
    auto* CorrectMap = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
    G.Link(Level->GetReturnValuePin(), G.Pin(CorrectMap, TEXT("A")));
    G.Default(CorrectMap, TEXT("B"), TEXT("GameMapPractice"));
    Exec = G.Guard(Exec, CorrectMap->GetReturnValuePin());
    auto* GetPC = G.Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
    G.Default(GetPC, TEXT("PlayerIndex"), TEXT("0"));
    auto* PC = G.CastObject(GetPC->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
    Exec = G.Valid(Exec, PC);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.EqualObject(Pawn, G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin()));
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APawn::StaticClass(), TEXT("IsLocallyControlled"), Pawn)->GetReturnValuePin());
    auto* PS = G.CastObject(G.Get(AController::StaticClass(), TEXT("PlayerState"), PC), APMPlayerState::StaticClass());
    Exec = G.Valid(Exec, PS);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin());
    Exec = G.Guard(Exec, G.EqualObject(PS, G.Get(APawn::StaticClass(), TEXT("PlayerState"), Pawn)));
    auto* Skin = G.Call(APMCharacter::StaticClass(), TEXT("GetSkinData"), Pawn)->GetReturnValuePin();
    Exec = G.Valid(Exec, Skin);
    auto* SoftClass = G.Get(UPMSkinData::StaticClass(), TEXT("CharacterNameplateClass"), Skin);
    auto* HasClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidSoftClassReference"));
    G.Link(SoftClass, G.Pin(HasClass, TEXT("SoftClassReference")));
    Exec = G.Guard(Exec, HasClass->GetReturnValuePin());
    auto* Load = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("LoadClassAsset_Blocking"));
    G.Link(SoftClass, G.Pin(Load, TEXT("AssetClass")));
    G.Link(Exec, Load->GetExecPin());
    auto* IsClassValid = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidClass"));
    G.Link(Load->GetReturnValuePin(), G.Pin(IsClassValid, TEXT("Class")));
    Exec = G.Guard(Load->GetThenPin(), IsClassValid->GetReturnValuePin());
    auto* IsNameplate = G.Call(UKismetMathLibrary::StaticClass(), TEXT("ClassIsChildOf"));
    G.Link(Load->GetReturnValuePin(), G.Pin(IsNameplate, TEXT("TestClass")));
    if (auto* ParentPin = G.Pin(IsNameplate, TEXT("ParentClass")))
        GetDefault<UEdGraphSchema_K2>()->TrySetDefaultObject(*ParentPin, UPMCharacterNameplate::StaticClass());
    Exec = G.Guard(Exec, IsNameplate->GetReturnValuePin());
    G.Link(Exec, G.Pin(FinalResult, UEdGraphSchema_K2::PN_Execute));
    G.Link(Load->GetReturnValuePin(), G.Pin(FinalResult, UEdGraphSchema_K2::PN_ReturnValue));
    if (!G.OK) return TEXT("ERROR: nameplate resolver graph wiring failed; inspect unsaved asset");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return TEXT("ERROR: nameplate resolver compile failed; inspect compiler log");
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    CDO->PrimaryActorTick.bCanEverTick = false;
    CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    CDO->SetReplicates(false);
    FAssetRegistryModule::AssetCreated(BP);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Package}, true)) return TEXT("ERROR: saving nameplate resolver failed");
    return TEXT("OK: created /Game/Mods/OSPlusDebugPracticePresentation/ModActor; explicit guarded soft-class resolver only, runtime skin parity untested");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestLocalPracticePresentation()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticePresentation::ObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!BP || !BP->GeneratedClass || !World) return TEXT("ERROR: presentation asset/editor world missing");
    auto* Function = BP->GeneratedClass->FindFunctionByName(PracticePresentation::ResolveName);
    auto* Input = Function ? FindFProperty<FObjectPropertyBase>(Function, TEXT("Pawn")) : nullptr;
    auto* Output = Function ? FindFProperty<FClassProperty>(Function, UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
    auto* SoftClass = FindFProperty<FSoftClassProperty>(UPMSkinData::StaticClass(), TEXT("CharacterNameplateClass"));
    auto* Getter = APMCharacter::StaticClass()->FindFunctionByName(TEXT("GetSkinData"));
    auto* GetterResult = Getter ? CastField<FObjectPropertyBase>(Getter->GetReturnProperty()) : nullptr;
    if (!Function || !Input || !Output || !SoftClass || !GetterResult)
        return TEXT("ERROR: presentation reflected function/soft-class contract incomplete");
    bool Passed = SoftClass->MetaClass == UPMCharacterNameplate::StaticClass()
        && GetterResult->PropertyClass == UPMSkinData::StaticClass();
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) return TEXT("ERROR: transient presentation actor unavailable");
    Passed &= !Actor->IsActorTickEnabled() && !Actor->PrimaryActorTick.bCanEverTick;
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor, true);
    FStructOnScope Params(Function);
    Input->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), nullptr);
    Actor->ProcessEvent(Function, Params.GetStructMemory());
    Passed &= Output->GetObjectPropertyValue_InContainer(Params.GetStructMemory()) == nullptr;
    Actor->ProcessEvent(Function, Params.GetStructMemory());
    Passed &= Output->GetObjectPropertyValue_InContainer(Params.GetStructMemory()) == nullptr && !Actor->IsActorTickEnabled();
    World->DestroyActor(Actor);
    const bool SoftClassPathPassed = PracticePresentation::TestCompiledSoftClassPath(World);
    Passed &= SoftClassPathPassed;
    return Passed
        ? TEXT("PASS: no automatic tick, exact typed skin/soft-nameplate schema, compiled null-pawn resolver returns None repeatedly, transient compiled typed soft-class load/empty controls pass (synthetic only; real per-skin loading and attachment untested)")
        : FString::Printf(TEXT("FAIL: presentation tick, schema type, null-pawn or typed soft-class control differed; compiled_soft_class=%s"), SoftClassPathPassed ? TEXT("passed") : TEXT("failed"));
}

FString UOSPlusPracticePresentationAuthoringLibrary::AddPracticeBotNameplateResolver()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticePresentation::ObjectPath);
    if (!BP || !BP->GeneratedClass || !BP->GeneratedClass->FindFunctionByName(PracticePresentation::ResolveName))
        return TEXT("ERROR: existing local nameplate resolver missing");
    if (BP->GeneratedClass->FindFunctionByName(PracticePresentation::ResolveBotName))
        return TEXT("ERROR: bot resolver already exists; inspect rather than overwrite");
    for (const auto& Graph : BP->FunctionGraphs)
        if (Graph && Graph->GetName() == PracticePresentation::ResolveBotName)
            return TEXT("ERROR: partial bot resolver graph exists; inspect unsaved asset");
    if (!PracticePresentation::BuildBotResolver(BP, false))
        return TEXT("ERROR: bot resolver wiring failed; inspect unsaved graph");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !BP->GeneratedClass) return TEXT("ERROR: bot resolver compile failed");
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    CDO->PrimaryActorTick.bCanEverTick = false;
    CDO->PrimaryActorTick.bStartWithTickEnabled = false;
    CDO->SetReplicates(false);
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: bot resolver save failed");
    return TEXT("OK: added guarded ResolveBotNameplateClass(Pawn); local resolver preserved, no automatic behavior; runtime bot widget parity untested");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeBotNameplateResolver()
{
    using namespace PracticePresentation;
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticePresentation::ObjectPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    auto* Function = BP && BP->GeneratedClass ? BP->GeneratedClass->FindFunctionByName(ResolveBotName) : nullptr;
    auto* Input = Function ? FindFProperty<FObjectPropertyBase>(Function, TEXT("Pawn")) : nullptr;
    auto* Output = Function ? FindFProperty<FClassProperty>(Function, UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
    if (!World || !Input || Input->PropertyClass != APMCharacter::StaticClass() || !Output)
        return TEXT("ERROR: saved bot resolver/schema/editor world missing");
    FActorSpawnParameters Spawn;
    Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    auto* Unrelated = World->SpawnActor<APMCharacter>(APMCharacter::StaticClass(), Spawn);
    if (!Actor || !Unrelated)
    {
        if (Actor) World->DestroyActor(Actor); if (Unrelated) World->DestroyActor(Unrelated);
        return TEXT("ERROR: transient saved bot control actors missing");
    }
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor, true);
    const bool Inactive = !Actor->PrimaryActorTick.bCanEverTick && !Actor->IsActorTickEnabled() && !Actor->GetIsReplicated();
    auto Invoke = [](AActor* Target, UFunction* Fn, APMCharacter* Pawn) -> UObject*
    {
        FStructOnScope Params(Fn);
        FindFProperty<FObjectPropertyBase>(Fn, TEXT("Pawn"))->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Pawn);
        Target->ProcessEvent(Fn, Params.GetStructMemory());
        return FindFProperty<FClassProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)->GetObjectPropertyValue_InContainer(Params.GetStructMemory());
    };
    const bool NullRejected = Invoke(Actor, Function, nullptr) == nullptr && Invoke(Actor, Function, nullptr) == nullptr;
    const bool UnrelatedRejected = Invoke(Actor, Function, Unrelated) == nullptr;
    World->DestroyActor(Actor);

    // Same bot-ownership graph, compiled only in an unsaved control. The saved
    // resolver still retains all local-PC/Practice/world/nonlocal-PS guards.
    auto* ControlBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(),
        MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("PracticeBotOwnershipControl")),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    if (!ControlBP || !BuildBotResolver(ControlBP, true))
    {
        World->DestroyActor(Unrelated); return TEXT("ERROR: transient bot ownership graph failed");
    }
    ControlBP->SetFlags(RF_Transient);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(ControlBP);
    FKismetEditorUtilities::CompileBlueprint(ControlBP);
    if (ControlBP->Status == BS_Error || !ControlBP->GeneratedClass)
    {
        World->DestroyActor(Unrelated); return TEXT("ERROR: transient bot ownership graph compile failed");
    }
    auto* Control = World->SpawnActor<AActor>(ControlBP->GeneratedClass, Spawn);
    auto* Bot = World->SpawnActor<APMCharacter>(APMCharacter::StaticClass(), Spawn);
    auto* AI = World->SpawnActor<APMAIController>(APMAIController::StaticClass(), Spawn);
    auto* PS = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    bool NativeBotAccepted = false, NonBotRejected = false, WrongOwnerRejected = false, OtherPawnRejected = false;
    if (Control && Bot && AI && PS)
    {
        PS->SetIsABot(true); PS->SetOwner(AI); AI->PlayerState = PS; AI->Possess(Bot);
        Bot->SetPlayerState(PS);
        auto* Fn = Control->FindFunction(ResolveBotName);
        NativeBotAccepted = Invoke(Control, Fn, Bot) == UPMCharacterNameplate::StaticClass();
        PS->SetIsABot(false); NonBotRejected = Invoke(Control, Fn, Bot) == nullptr;
        PS->SetIsABot(true); PS->SetOwner(Unrelated); WrongOwnerRejected = Invoke(Control, Fn, Bot) == nullptr;
        PS->SetOwner(AI); OtherPawnRejected = Invoke(Control, Fn, Unrelated) == nullptr;
    }
    for (AActor* Target : {Control, static_cast<AActor*>(Bot), static_cast<AActor*>(AI), static_cast<AActor*>(PS), static_cast<AActor*>(Unrelated)})
        if (Target) World->DestroyActor(Target);
    const bool LocalPreserved = TestLocalPracticePresentation().StartsWith(TEXT("PASS:"));
    const bool Passed = Inactive && NullRejected && UnrelatedRejected && NativeBotAccepted
        && NonBotRejected && WrongOwnerRejected && OtherPawnRejected && LocalPreserved;
    return FString::Printf(TEXT("%s: bot resolver inactive=%d saved_null=%d saved_unrelated=%d compiled_native_bot=%d nonbot_rejected=%d wrong_owner_rejected=%d unrelated_pawn_rejected=%d existing_local_controls=%d; synthetic controls only, runtime bot skin/attachment untested"),
        Passed ? TEXT("PASS") : TEXT("FAIL"), Inactive, NullRejected, UnrelatedRejected, NativeBotAccepted,
        NonBotRejected, WrongOwnerRejected, OtherPawnRejected, LocalPreserved);
}
