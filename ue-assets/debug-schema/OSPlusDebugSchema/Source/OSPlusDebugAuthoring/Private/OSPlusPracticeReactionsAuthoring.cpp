#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/AssetManager.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Curves/CurveFloat.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "K2Node_CallArrayFunction.h"
#include "K2Node_CallFunction.h"
#include "K2Node_DynamicCast.h"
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
#include "LocalPracticeSchema.h"
#include "UObject/StructOnScope.h"
#include "AssetRegistry/AssetBundleData.h"
#include "UObject/UnrealType.h"

// Additive authoring only: the saved actor remains stock AActor, with no Tick,
// editor-library calls, synthetic asset IDs, loadout persistence or RPCs.
// Lua resolves the actual character's native catalog slots and passes each
// asset synchronously. Null preserves an empty slot; a non-null object whose
// native GetPrimaryAssetId is invalid rejects the entire pending transaction.
namespace PracticeReactions
{
constexpr const TCHAR* AssetPath = TEXT("/Game/Mods/OSPlusDebugPracticePresentation/ModActor.ModActor");
constexpr const TCHAR* BeginName = TEXT("BeginReactions");
constexpr const TCHAR* AppendName = TEXT("AppendReaction");
constexpr const TCHAR* CommitName = TEXT("CommitReactions");
constexpr const TCHAR* AbortName = TEXT("AbortReactions");

FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType T; T.PinCategory = UEdGraphSchema_K2::PC_Object; T.PinSubCategoryObject = Class; return T;
}
FEdGraphPinType BoolType()
{
    FEdGraphPinType T; T.PinCategory = UEdGraphSchema_K2::PC_Boolean; return T;
}
FEdGraphPinType IdType(bool Array = false)
{
    FEdGraphPinType T; T.PinCategory = UEdGraphSchema_K2::PC_Struct;
    T.PinSubCategoryObject = TBaseStructure<FPrimaryAssetId>::Get();
    if (Array) T.ContainerType = EPinContainerType::Array;
    return T;
}
bool AddState(UBlueprint* BP)
{
    auto Add = [BP](const TCHAR* Name, const FEdGraphPinType& Type)
    {
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, Type)) return false;
        BP->NewVariables.Last().PropertyFlags |= CPF_Transient; return true;
    };
    return Add(TEXT("ReactionsPending"), BoolType())
        && Add(TEXT("ReactionsDispatching"), BoolType())
        && Add(TEXT("ReactionsPlayerState"), ObjectType(APMPlayerState::StaticClass()))
        && Add(TEXT("ReactionsPawn"), ObjectType(APMCharacter::StaticClass()))
        && Add(TEXT("ReactionsBuffer"), IdType(true));
}

struct GraphBuilder
{
    UBlueprint* BP;
    UEdGraph* Graph;
    UEdGraphPin* Self = nullptr;
    bool OK = true;
    FString Errors;
    int32 X = 240;

    UEdGraphPin* Pin(UEdGraphNode* Node, FName Name)
    {
        auto* P = Node ? Node->FindPin(Name) : nullptr;
        if (!P) { OK = false; Errors += FString::Printf(TEXT("Missing %s.%s; "), *GetNameSafe(Node), *Name.ToString()); }
        return P;
    }
    FString Describe(UEdGraphPin* P)
    {
        if (!P) return TEXT("null");
        auto* N = P->GetOwningNode();
        auto* C = Cast<UK2Node_CallFunction>(N);
        return FString::Printf(TEXT("%s{%s}.%s:%s/%s[%d]"), *N->GetName(),
            C ? *C->FunctionReference.GetMemberName().ToString() : TEXT(""), *P->PinName.ToString(),
            *P->PinType.PinCategory.ToString(), *GetPathNameSafe(P->PinType.PinSubCategoryObject.Get()),
            static_cast<int32>(P->PinType.ContainerType));
    }
    void Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        if (!A || !B || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A, B))
        { OK = false; Errors += FString::Printf(TEXT("%s: %s -> %s; "), *Graph->GetName(), *Describe(A), *Describe(B)); }
    }
    void Literal(UEdGraphNode* N, FName Name, const TCHAR* Value)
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
        N->NodePosX = X; X += 230; C.Finalize();
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self));
        if (auto* P = N->FindPin(TEXT("WorldContextObject"))) Link(Self, P);
        return N;
    }
    UK2Node_CallArrayFunction* Array(const TCHAR* Name, UEdGraphPin* Target)
    {
        FGraphNodeCreator<UK2Node_CallArrayFunction> C(*Graph); auto* N = C.CreateNode();
        auto* F = UKismetArrayLibrary::StaticClass()->FindFunctionByName(Name);
        if (F) N->SetFromFunction(F); else OK = false;
        N->NodePosX = X; X += 230; C.Finalize(); Link(Target, Pin(N, TEXT("TargetArray"))); return N;
    }
    UEdGraphPin* Chain(UEdGraphPin* Exec, UK2Node_CallFunction* N)
    {
        if (!N->GetExecPin()) return Exec;
        Link(Exec, N->GetExecPin()); return N->GetThenPin();
    }
    UEdGraphPin* Get(const TCHAR* Name, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, 200), Graph, Name, Owner ? Owner : BP->SkeletonGeneratedClass);
        X += 230; if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self)); return N->GetValuePin();
    }
    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr,
        const TCHAR* Text = nullptr, UClass* Owner = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X, 0), Graph, Name, Owner ? Owner : BP->SkeletonGeneratedClass);
        X += 230; Link(Exec, N->GetExecPin());
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self));
        if (Value) Link(Value, Pin(N, Name)); if (Text) Literal(N, Name, Text);
        return N->GetThenPin();
    }
    UEdGraphPin* Clear(UEdGraphPin* Exec)
    {
        Exec = Set(Exec, TEXT("ReactionsPending"), nullptr, TEXT("false"));
        Exec = Set(Exec, TEXT("ReactionsPlayerState")); Exec = Set(Exec, TEXT("ReactionsPawn"));
        return Chain(Exec, Array(TEXT("Array_Clear"), Get(TEXT("ReactionsBuffer"))));
    }
    void Return(UEdGraphPin* Exec, bool Success = false)
    {
        FGraphNodeCreator<UK2Node_FunctionResult> C(*Graph); auto* N = C.CreateNode();
        N->FunctionReference.SetSelfMember(Graph->GetFName()); N->NodePosX = X; X += 230; C.Finalize();
        if (Graph->GetName() != AbortName)
        {
            if (!N->FindPin(UEdGraphSchema_K2::PN_ReturnValue)) N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, BoolType(), EGPD_Input);
            Literal(N, UEdGraphSchema_K2::PN_ReturnValue, Success ? TEXT("true") : TEXT("false"));
        }
        Link(Exec, Pin(N, UEdGraphSchema_K2::PN_Execute));
    }
    UK2Node_IfThenElse* Branch(UEdGraphPin* Exec, UEdGraphPin* Condition)
    {
        FGraphNodeCreator<UK2Node_IfThenElse> C(*Graph); auto* N = C.CreateNode(); N->NodePosX = X; X += 230; C.Finalize();
        Link(Exec, N->GetExecPin()); Link(Condition, N->GetConditionPin()); return N;
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, bool ClearFailure = true)
    {
        auto* B = Branch(Exec, Condition); auto* Fail = B->GetElsePin();
        if (ClearFailure) Fail = Clear(Fail); Return(Fail); return B->GetThenPin();
    }
    UEdGraphPin* Valid(UEdGraphPin* Exec, UEdGraphPin* Object)
    {
        auto* N = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(Object, Pin(N, TEXT("Object"))); return Guard(Exec, N->GetReturnValuePin());
    }
    UEdGraphPin* Not(UEdGraphPin* Value)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool")); Link(Value, Pin(N, TEXT("A"))); return N->GetReturnValuePin();
    }
    UEdGraphPin* Same(UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ObjectObject")); Link(A, Pin(N, TEXT("A")));
        if (B) Link(B, Pin(N, TEXT("B"))); return N->GetReturnValuePin();
    }
    UEdGraphPin* CastObject(UEdGraphPin* Object, UClass* Class)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> C(*Graph); auto* N = C.CreateNode(); N->TargetType = Class;
        N->NodePosX = X; X += 230; C.Finalize(); N->SetPurity(true); Link(Object, N->GetCastSourcePin()); return N->GetCastResultPin();
    }
    UEdGraphPin* Context(UEdGraphPin* Exec, UEdGraphPin* PS, bool Control, UEdGraphPin*& Pawn)
    {
        Exec = Valid(Exec, PS);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin());
        Exec = Guard(Exec, Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin());
        auto* PC = CastObject(Call(AActor::StaticClass(), TEXT("GetOwner"), PS)->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
        Exec = Valid(Exec, PC);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin());
        Exec = Guard(Exec, Same(PS, Get(TEXT("PlayerState"), AController::StaticClass(), PC)));
        if (!Control)
        {
            Exec = Guard(Exec, Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin());
            Exec = Guard(Exec, Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin());
            auto* Current = Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController")); Literal(Current, TEXT("PlayerIndex"), TEXT("0"));
            Exec = Guard(Exec, Same(PC, Current->GetReturnValuePin()));
            auto* Level = Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName")); Literal(Level, TEXT("bRemovePrefixString"), TEXT("true"));
            Exec = Chain(Exec, Level);
            auto* Compare = Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
            Link(Level->GetReturnValuePin(), Pin(Compare, TEXT("A"))); Literal(Compare, TEXT("B"), TEXT("GameMapPractice"));
            Exec = Guard(Exec, Compare->GetReturnValuePin());
        }
        Pawn = CastObject(Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin(), APMCharacter::StaticClass());
        Exec = Valid(Exec, Pawn);
        Exec = Guard(Exec, Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin());
        Exec = Guard(Exec, Same(Get(TEXT("PlayerState"), APawn::StaticClass(), Pawn), PS));
        auto* GetPawn = Call(APlayerState::StaticClass(), TEXT("GetPawn"), PS); Exec = Chain(Exec, GetPawn);
        Exec = Guard(Exec, Same(Pawn, GetPawn->GetReturnValuePin()));
        return Guard(Exec, Same(PC, Call(APawn::StaticClass(), TEXT("GetController"), Pawn)->GetReturnValuePin()));
    }
};

bool Build(UBlueprint* BP, bool Control, FString& Errors)
{
    if (!AddState(BP)) { Errors = TEXT("Reaction state already exists or could not be added"); return false; }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    for (const TCHAR* Name : {BeginName, AppendName, CommitName, AbortName})
    {
        auto* Graph = FBlueprintEditorUtils::CreateNewGraph(BP, Name, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
        FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
        UK2Node_FunctionEntry* Entry = nullptr;
        for (const auto& Node : Graph->Nodes) if (auto* E = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = E;
        if (!Entry) { Errors = TEXT("Missing reaction function entry"); return false; }
        Entry->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
        if (Name == BeginName) Entry->CreateUserDefinedPin(TEXT("PlayerState"), ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
        if (Name == AppendName) Entry->CreateUserDefinedPin(TEXT("DataAsset"), ObjectType(UObject::StaticClass()), EGPD_Output);
        GraphBuilder G{BP, Graph};
        // Declare the result before skeleton refresh so all return nodes share
        // one exact public bool signature, including early guard failures.
        FGraphNodeCreator<UK2Node_FunctionResult> RC(*Graph); auto* Decl = RC.CreateNode();
        Decl->FunctionReference.SetSelfMember(Graph->GetFName()); RC.Finalize();
        if (Name != AbortName) Decl->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, BoolType(), EGPD_Input);
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
        FGraphNodeCreator<UK2Node_Self> SC(*Graph); auto* Self = SC.CreateNode(); SC.Finalize(); G.Self = G.Pin(Self, UEdGraphSchema_K2::PN_Self);
        auto* Exec = G.Guard(G.Pin(Entry, UEdGraphSchema_K2::PN_Then), G.Not(G.Get(TEXT("ReactionsDispatching"))), false);
        if (Name == AbortName) G.Return(G.Clear(Exec));
        else if (Name == BeginName)
        {
            Exec = G.Clear(Exec);
            auto* PS = G.Pin(Entry, TEXT("PlayerState")); UEdGraphPin* Pawn = nullptr;
            Exec = G.Context(Exec, PS, Control, Pawn);
            Exec = G.Set(Exec, TEXT("ReactionsPlayerState"), PS); Exec = G.Set(Exec, TEXT("ReactionsPawn"), Pawn);
            G.Return(G.Set(Exec, TEXT("ReactionsPending"), nullptr, TEXT("true")), true);
        }
        else
        {
            Exec = G.Guard(Exec, G.Get(TEXT("ReactionsPending")));
            auto* PS = G.Get(TEXT("ReactionsPlayerState")); UEdGraphPin* Pawn = nullptr;
            Exec = G.Context(Exec, PS, Control, Pawn); Exec = G.Guard(Exec, G.Same(Pawn, G.Get(TEXT("ReactionsPawn"))));
            if (Name == AppendName)
            {
                auto* Len = G.Array(TEXT("Array_Length"), G.Get(TEXT("ReactionsBuffer")));
                auto* Less = G.Call(UKismetMathLibrary::StaticClass(), TEXT("Less_IntInt"));
                G.Link(Len->GetReturnValuePin(), G.Pin(Less, TEXT("A"))); G.Literal(Less, TEXT("B"), TEXT("10"));
                Exec = G.Guard(Exec, Less->GetReturnValuePin());
                auto* Asset = G.Pin(Entry, TEXT("DataAsset")); auto* IsNull = G.Branch(Exec, G.Same(Asset, nullptr));
                auto* Empty = G.Array(TEXT("Array_Add"), G.Get(TEXT("ReactionsBuffer")));
                G.Return(G.Chain(IsNull->GetThenPin(), Empty), true); // default struct is the native empty ID
                Exec = G.Valid(IsNull->GetElsePin(), Asset);
                auto* Id = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("GetPrimaryAssetIdFromObject")); G.Link(Asset, G.Pin(Id, TEXT("Object")));
                auto* ValidId = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidPrimaryAssetId"));
                G.Link(Id->GetReturnValuePin(), G.Pin(ValidId, TEXT("PrimaryAssetId"))); Exec = G.Guard(Exec, ValidId->GetReturnValuePin());
                auto* Add = G.Array(TEXT("Array_Add"), G.Get(TEXT("ReactionsBuffer"))); G.Link(Id->GetReturnValuePin(), G.Pin(Add, TEXT("NewItem")));
                G.Return(G.Chain(Exec, Add), true);
            }
            else
            {
                // Disarm before broadcasting the game's existing notifier.
                // Reentrant public calls return false without clearing this
                // transaction while the native UI delegates are dispatching.
                Exec = G.Set(Exec, TEXT("ReactionsDispatching"), nullptr, TEXT("true"));
                Exec = G.Set(Exec, TEXT("ReactionsPending"), nullptr, TEXT("false"));
                Exec = G.Set(Exec, TEXT("EquippedReactions"), G.Get(TEXT("ReactionsBuffer")), nullptr, APMPlayerState::StaticClass(), PS);
                Exec = G.Chain(Exec, G.Call(APMPlayerState::StaticClass(), TEXT("OnOwnerOnlyRep_EquippedReactions"), PS));
                Exec = G.Clear(Exec); Exec = G.Set(Exec, TEXT("ReactionsDispatching"), nullptr, TEXT("false")); G.Return(Exec, true);
            }
        }
        // The declaration node is deliberately unused and has no behavior.
        if (!G.OK) { Errors += G.Errors; return false; }
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    return BP->Status != BS_Error && BP->GeneratedClass;
}

struct Calls
{
    UFunction* Begin = nullptr; UFunction* Append = nullptr; UFunction* Commit = nullptr; UFunction* Abort = nullptr;
    bool Init(UClass* Class)
    {
        Begin = Class->FindFunctionByName(BeginName); Append = Class->FindFunctionByName(AppendName);
        Commit = Class->FindFunctionByName(CommitName); Abort = Class->FindFunctionByName(AbortName);
        const auto* PS = Begin ? FindFProperty<FObjectPropertyBase>(Begin, TEXT("PlayerState")) : nullptr;
        const auto* Asset = Append ? FindFProperty<FObjectPropertyBase>(Append, TEXT("DataAsset")) : nullptr;
        return PS && PS->PropertyClass == APMPlayerState::StaticClass() && Asset && Asset->PropertyClass == UObject::StaticClass()
            && Commit && Abort && FindFProperty<FBoolProperty>(Begin, UEdGraphSchema_K2::PN_ReturnValue)
            && FindFProperty<FBoolProperty>(Append, UEdGraphSchema_K2::PN_ReturnValue)
            && FindFProperty<FBoolProperty>(Commit, UEdGraphSchema_K2::PN_ReturnValue);
    }
    bool Run(AActor* Actor, UFunction* Fn, UObject* Object = nullptr, const TCHAR* Arg = nullptr)
    {
        FStructOnScope Params(Fn);
        if (Arg) FindFProperty<FObjectPropertyBase>(Fn, Arg)->SetObjectPropertyValue_InContainer(Params.GetStructMemory(), Object);
        Actor->ProcessEvent(Fn, Params.GetStructMemory());
        const auto* Result = FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue);
        return Result && Result->GetPropertyValue_InContainer(Params.GetStructMemory());
    }
};
}

FString UOSPlusPracticePresentationAuthoringLibrary::AddPracticeReactions()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeReactions::AssetPath);
    if (!BP || !BP->GeneratedClass || !BP->GeneratedClass->FindFunctionByName(TEXT("ResolveNameplateClass"))
        || !BP->GeneratedClass->FindFunctionByName(TEXT("ResolveBotNameplateClass")))
        return TEXT("ERROR: existing local/bot presentation resolvers required");
    for (const TCHAR* Name : {PracticeReactions::BeginName, PracticeReactions::AppendName, PracticeReactions::CommitName, PracticeReactions::AbortName})
    {
        if (BP->GeneratedClass->FindFunctionByName(Name)) return TEXT("ERROR: reaction API already exists; inspect rather than overwrite");
        for (const auto& Graph : BP->FunctionGraphs) if (Graph && Graph->GetName() == Name)
            return TEXT("ERROR: partial reaction graph exists; inspect unsaved asset");
    }
    FString Errors;
    if (!PracticeReactions::Build(BP, false, Errors)) return TEXT("ERROR: reaction graph wiring/compile: ") + Errors;
    auto* CDO = Cast<AActor>(BP->GeneratedClass->GetDefaultObject());
    if (!CDO || CDO->PrimaryActorTick.bCanEverTick || CDO->GetIsReplicated())
        return TEXT("ERROR: existing presentation actor unexpectedly active/replicated");
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: reaction extension save failed");
    return TEXT("OK: added BeginReactions/AppendReaction/CommitReactions/AbortReactions; native BP PrimaryAssetId transaction and exact native notifier, existing resolvers preserved; runtime loadout/HUD/input untested");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeReactions()
{
    auto* BP = LoadObject<UBlueprint>(nullptr, PracticeReactions::AssetPath);
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    auto* Manager = UAssetManager::GetIfValid();
    PracticeReactions::Calls Saved;
    if (!BP || !BP->GeneratedClass || !World || !Saved.Init(BP->GeneratedClass) || !Manager)
        return TEXT("ERROR: saved reaction API/editor world/AssetManager required");
    auto* Property = FindFProperty<FArrayProperty>(APMPlayerState::StaticClass(), TEXT("EquippedReactions"));
    auto* Inner = Property ? CastField<FStructProperty>(Property->Inner) : nullptr;
    if (!Inner || Inner->Struct != TBaseStructure<FPrimaryAssetId>::Get()) return TEXT("ERROR: native reaction array schema differs");
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    auto* PS = World->SpawnActor<APMPlayerState>(APMPlayerState::StaticClass(), Spawn);
    auto* PC = World->SpawnActor<APMPlayerControllerGame>(APMPlayerControllerGame::StaticClass(), Spawn);
    auto* Pawn = World->SpawnActor<APMCharacter>(APMCharacter::StaticClass(), Spawn);
    auto* Other = World->SpawnActor<APMCharacter>(APMCharacter::StaticClass(), Spawn);
    AActor* Control = nullptr;
    const FPrimaryAssetType FixtureType(FName(*(TEXT("OSPlusDebugReactionFixture_") + FGuid::NewGuid().ToString(EGuidFormats::Digits))));
    bool Registered = false;
    auto Cleanup = [&]()
    {
        // This type is unique to this control and was never saved. Stock bulk
        // scan completion rebuilds the reverse path map after removal.
        if (Registered)
        {
            Manager->PushBulkScanning(); Manager->RemovePrimaryAssetType(FixtureType); Manager->PopBulkScanning(); Registered = false;
        }
        for (AActor* A : {Actor, static_cast<AActor*>(PS), static_cast<AActor*>(PC), static_cast<AActor*>(Pawn), static_cast<AActor*>(Other), Control}) if (A) World->DestroyActor(A);
    };
    if (!Actor || !PS || !PC || !Pawn || !Other) { Cleanup(); return TEXT("ERROR: reaction control actors missing"); }
    TGuardValue<bool> Allow(GAllowActorScriptExecutionInEditor, true);
    PS->SetOwner(PC); PC->PlayerState = PS; PC->Possess(Pawn); Pawn->SetPlayerState(PS);
    const bool Inactive = !Actor->PrimaryActorTick.bCanEverTick && !Actor->IsActorTickEnabled() && !Actor->GetIsReplicated();
    const bool SavedRejected = !Saved.Run(Actor, Saved.Begin, nullptr, TEXT("PlayerState"))
        && !Saved.Run(Actor, Saved.Begin, PS, TEXT("PlayerState")) && PS->DebugReactionsNotifyCount == 0;
    auto* TestBP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), GetTransientPackage(),
        MakeUniqueObjectName(GetTransientPackage(), UBlueprint::StaticClass(), TEXT("PracticeReactionsControl")),
        BPTYPE_Normal, UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass(), TEXT("OSPlusDebug"));
    FString Errors;
    if (!TestBP || !PracticeReactions::Build(TestBP, true, Errors)) { Cleanup(); return TEXT("ERROR: transient reaction control: ") + Errors; }
    TestBP->SetFlags(RF_Transient); Control = World->SpawnActor<AActor>(TestBP->GeneratedClass, Spawn);
    PracticeReactions::Calls C;
    if (!Control || !C.Init(TestBP->GeneratedClass)) { Cleanup(); return TEXT("ERROR: transient reaction API shape differs"); }
    // Concrete stock objects: PrimaryDataAsset and UObject are abstract and
    // trigger an editor ensure even if the synthetic control continues.
    // The converter tests registered paths, so it does not require a native
    // primary-data-asset subclass. The third curve stays unregistered.
    if (UCurveFloat::StaticClass()->HasAnyClassFlags(CLASS_Abstract))
    { Cleanup(); return TEXT("ERROR: concrete reaction fixture class unavailable"); }
    auto* A = NewObject<UCurveFloat>(GetTransientPackage(), NAME_None, RF_Transient);
    auto* B = NewObject<UCurveFloat>(GetTransientPackage(), NAME_None, RF_Transient);
    auto* Invalid = NewObject<UCurveFloat>(GetTransientPackage(), NAME_None, RF_Transient);
    const FPrimaryAssetId AId(FixtureType, TEXT("First")), BId(FixtureType, TEXT("Second"));
    // GetPrimaryAssetIdFromObject deliberately reads AssetManager's registered
    // path map, not UObject::GetPrimaryAssetId. Register only these temporary
    // fixture objects through stock APIs; the saved graph is unchanged.
    Manager->PushBulkScanning(); Registered = true;
    const bool RegisteredA = Manager->AddDynamicAsset(AId, FSoftObjectPath(A), FAssetBundleData());
    const bool RegisteredB = Manager->AddDynamicAsset(BId, FSoftObjectPath(B), FAssetBundleData());
    Manager->PopBulkScanning();
    const bool RegisteredIds = RegisteredA && RegisteredB
        && UKismetSystemLibrary::GetPrimaryAssetIdFromObject(A) == AId
        && UKismetSystemLibrary::GetPrimaryAssetIdFromObject(B) == BId
        && !UKismetSystemLibrary::GetPrimaryAssetIdFromObject(Invalid).IsValid();
    if (!RegisteredIds) { Cleanup(); return TEXT("ERROR: temporary reaction fixture registration/readback failed"); }
    const TArray<FPrimaryAssetId> Expected = {AId, FPrimaryAssetId(), BId};
    auto Begin = [&]() { return C.Run(Control, C.Begin, PS, TEXT("PlayerState")); };
    auto Append = [&](UObject* Value) { return C.Run(Control, C.Append, Value, TEXT("DataAsset")); };
    auto Commit = [&]() { return C.Run(Control, C.Commit); };
    auto Abort = [&]() { C.Run(Control, C.Abort); };
    const bool Order = Begin() && Append(A) && Append(nullptr) && Append(B) && PS->EquippedReactions.IsEmpty()
        && Commit() && PS->EquippedReactions == Expected && PS->DebugReactionsNotifyCount == 1 && !Commit();
    const bool Repeat = Begin() && Append(A) && Append(nullptr) && Append(B) && Commit()
        && PS->EquippedReactions == Expected && PS->DebugReactionsNotifyCount == 2;
    const bool InvalidRejected = Begin() && Append(A) && !Append(Invalid) && !Commit()
        && PS->EquippedReactions == Expected && PS->DebugReactionsNotifyCount == 2;
    bool Aborted = Begin() && Append(B); Abort(); Aborted &= !Commit() && PS->EquippedReactions == Expected;
    bool Limit = Begin(); for (int32 I = 0; I < 10; ++I) Limit &= Append(A);
    Limit &= !Append(B) && !Commit() && PS->EquippedReactions == Expected;
    bool Replaced = Begin() && Append(B); PC->Possess(Other); Other->SetPlayerState(PS);
    Replaced &= !Commit() && PS->EquippedReactions == Expected; PC->Possess(Pawn); Pawn->SetPlayerState(PS);
    PS->SetOwner(Other); const bool WrongOwner = !Begin(); PS->SetOwner(PC);
    const bool Empty = Begin() && Commit() && PS->EquippedReactions.IsEmpty() && PS->DebugReactionsNotifyCount == 3;
    auto* Pending = FindFProperty<FBoolProperty>(Control->GetClass(), TEXT("ReactionsPending"));
    auto* Target = FindFProperty<FObjectPropertyBase>(Control->GetClass(), TEXT("ReactionsPlayerState"));
    const bool Cleared = Pending && Target && !Pending->GetPropertyValue_InContainer(Control)
        && !Target->GetObjectPropertyValue_InContainer(Control);
    Cleanup();
    const bool RegistryCleared = !UKismetSystemLibrary::GetPrimaryAssetIdFromObject(A).IsValid()
        && !UKismetSystemLibrary::GetPrimaryAssetIdFromObject(B).IsValid();
    const bool Preserved = TestLocalPracticePresentation().StartsWith(TEXT("PASS:")) && TestPracticeBotNameplateResolver().StartsWith(TEXT("PASS:"));
    const bool Passed = Inactive && SavedRejected && Order && Repeat && InvalidRejected && Aborted && Limit && Replaced && WrongOwner && Empty && Cleared && RegistryCleared && Preserved;
    return FString::Printf(TEXT("%s: reactions inactive=%d saved_admission_rejected=%d native_id_order_empty_slot=%d repeated_refresh=%d invalid_asset_rejected=%d abort=%d ten_slot_limit=%d pawn_replacement_rejected=%d wrong_owner_rejected=%d empty_commit=%d references_cleared=%d fixture_registry_cleared=%d existing_resolvers=%d; synthetic compiled controls only; native catalog/loadout/HUD/input require runtime acceptance"),
        Passed ? TEXT("PASS") : TEXT("FAIL"), Inactive, SavedRejected, Order, Repeat, InvalidRejected, Aborted, Limit, Replaced, WrongOwner, Empty, Cleared, RegistryCleared, Preserved);
}
