#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "AssetToolsModule.h"
#include "IAssetTools.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "EdGraphUtilities.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "K2Node_CallFunction.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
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
#include "PracticePresentationSchema.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/SecureHash.h"
#include "Modules/ModuleManager.h"
#include "Serialization/ArchiveReplaceObjectRef.h"
#include "UObject/MetaData.h"
#include "UObject/StructOnScope.h"
#include "UObject/UObjectHash.h"
#include "UObject/UnrealType.h"

namespace PracticeEnergy
{
bool BuildRetirement(UBlueprint* BP);
bool RetirementContract(UBlueprint* BP);
FString TestSavedRetirement(UBlueprint* BP);
}

namespace PartyPresentation
{
constexpr const TCHAR* Admit = TEXT("OSPlusParty_AdmitPresentationContext");
constexpr const TCHAR* Clear = TEXT("OSPlusParty_ClearPresentationContext");
constexpr const TCHAR* HasContext = TEXT("OSPlusParty_HasPresentationContext");
constexpr const TCHAR* Controller = TEXT("PartyPresentationController");
constexpr const TCHAR* Driver = TEXT("PartyPresentationNetDriver");
constexpr const TCHAR* SourceHashKey = TEXT("OSPlusSoloSourceSHA1");
constexpr const TCHAR* Levels[] = {
    TEXT("GameMapPractice"), TEXT("GameMapAhtenCity"), TEXT("GameMapAtlasLab"),
    TEXT("GameMapClarionCorp"), TEXT("GameMapDigitalWorld"), TEXT("GameMapDrums"),
    TEXT("GameMapMusicStage"), TEXT("GameMapNightMarket"), TEXT("GameMapObscura"),
    TEXT("GameMapOniVillage"), TEXT("GameMapRGM"), TEXT("GameMapSummerSplash")
};
constexpr const TCHAR* PreviousLevels[] = {
    TEXT("GameMapPractice"), TEXT("GameMapAhtenCity"), TEXT("GameMapAtlasLab"),
    TEXT("GameMapDigitalWorld"), TEXT("GameMapMusicStage"), TEXT("GameMapNightMarket"), TEXT("GameMapOniVillage")
};
struct FHelper { const TCHAR* Source; const TCHAR* Target; };
constexpr FHelper Helpers[] = {
    {TEXT("/Game/Mods/OSPlusDebugPracticeEffects"), TEXT("/Game/Mods/OSPlusPartyPracticeEffects")},
    {TEXT("/Game/Mods/OSPlusDebugPracticePresentation"), TEXT("/Game/Mods/OSPlusPartyPracticePresentation")},
    {TEXT("/Game/Mods/OSPlusDebugPracticeEnergy"), TEXT("/Game/Mods/OSPlusPartyPracticeEnergy")}
};

FString PartyHelperObjectPath(const TCHAR* Root) { return FString(Root) + TEXT("/ModActor.ModActor"); }
FString DiskHash(const TCHAR* Root)
{
    FString Filename;
    if (!FPackageName::DoesPackageExist(FString(Root) + TEXT("/ModActor"), &Filename)) return {};
    TArray<uint8> Bytes;
    if (!FFileHelper::LoadFileToArray(Bytes, *Filename)) return {};
    FSHAHash Hash; FSHA1::HashBuffer(Bytes.GetData(), Bytes.Num(), Hash.Hash);
    return Hash.ToString();
}
FString Normalize(FString Path)
{
    for (const auto& H : Helpers)
    {
        Path.ReplaceInline(H.Source, H.Target);
    }
    return Path;
}
FEdGraphPinType ObjectType(UClass* Class)
{
    FEdGraphPinType Type; Type.PinCategory = UEdGraphSchema_K2::PC_Object; Type.PinSubCategoryObject = Class; return Type;
}
TArray<UEdGraph*> Graphs(UBlueprint* BP)
{
    TArray<UEdGraph*> Result; BP->GetAllGraphs(Result); return Result;
}
bool IsLevelEqual(UK2Node_CallFunction* Call)
{
    if (!Call || Call->FunctionReference.GetMemberName() != TEXT("EqualEqual_StrStr")) return false;
    auto* A = Call->FindPin(TEXT("A")); auto* B = Call->FindPin(TEXT("B"));
    auto* Level = A && A->LinkedTo.Num() == 1 ? Cast<UK2Node_CallFunction>(A->LinkedTo[0]->GetOwningNode()) : nullptr;
    return B && B->LinkedTo.IsEmpty() && B->DefaultValue == TEXT("GameMapPractice") && Level
        && Level->FunctionReference.GetMemberName() == TEXT("GetCurrentLevelName");
}
bool IsOldGuard(UEdGraphNode* Node)
{
    auto* Call = Cast<UK2Node_CallFunction>(Node);
    return Call && (Call->FunctionReference.GetMemberName() == TEXT("IsStandalone") || IsLevelEqual(Call));
}

struct FBuilder
{
    UBlueprint* BP; UEdGraph* Graph; bool OK = true; int32 X = 0; UEdGraphPin* Self = nullptr;
    UEdGraphPin* Pin(UEdGraphNode* Node, FName Name)
    {
        auto* P = Node ? Node->FindPin(Name) : nullptr; OK &= P != nullptr; if (!P) UE_LOG(LogTemp, Error, TEXT("Party graph %s missing pin %s on %s"), *Graph->GetName(), *Name.ToString(), *GetNameSafe(Node)); return P;
    }
    bool Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        const bool Good = A && B && GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A, B); OK &= Good; if (!Good) UE_LOG(LogTemp, Error, TEXT("Party graph %s failed link %s:%s -> %s:%s"), *Graph->GetName(), A ? *GetNameSafe(A->GetOwningNode()) : TEXT("null"), A ? *A->PinName.ToString() : TEXT("null"), B ? *GetNameSafe(B->GetOwningNode()) : TEXT("null"), B ? *B->PinName.ToString() : TEXT("null")); return Good;
    }
    template<class T> T* Node()
    {
        FGraphNodeCreator<T> C(*Graph); auto* N = C.CreateNode(); N->NodePosX = X; X += 220; C.Finalize(); return N;
    }
    void MakeSelf() { Self = Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self); }
    UK2Node_CallFunction* Call(UClass* Owner, FName Name, UEdGraphPin* Target = nullptr)
    {
        auto* Function = Owner ? Owner->FindFunctionByName(Name) : nullptr;
        if (!Function) { OK = false; return nullptr; }
        FGraphNodeCreator<UK2Node_CallFunction> C(*Graph); auto* N = C.CreateNode(); N->SetFromFunction(Function);
        N->NodePosX = X; X += 220; C.Finalize();
        if (Target) Link(Target, Pin(N, UEdGraphSchema_K2::PN_Self));
        if (auto* World = N->FindPin(TEXT("WorldContextObject"))) Link(Self, World);
        return N;
    }
    UEdGraphPin* Get(const TCHAR* Name)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, 250), Graph, Name, BP->SkeletonGeneratedClass);
        X += 220; return N ? N->GetValuePin() : nullptr;
    }
    UEdGraphPin* Set(UEdGraphPin* Exec, const TCHAR* Name, UEdGraphPin* Value = nullptr)
    {
        auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X, 0), Graph, Name, BP->SkeletonGeneratedClass);
        X += 220; Link(Exec, N ? N->GetExecPin() : nullptr); if (Value) Link(Value, Pin(N, Name));
        return N ? N->GetThenPin() : nullptr;
    }
    UEdGraphPin* Binary(const TCHAR* Name, UEdGraphPin* A, UEdGraphPin* B)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), Name); Link(A, Pin(N, TEXT("A"))); Link(B, Pin(N, TEXT("B")));
        return N ? N->GetReturnValuePin() : nullptr;
    }
    UEdGraphPin* Not(UEdGraphPin* A)
    {
        auto* N = Call(UKismetMathLibrary::StaticClass(), TEXT("Not_PreBool")); Link(A, Pin(N, TEXT("A")));
        return N ? N->GetReturnValuePin() : nullptr;
    }
    UEdGraphPin* Valid(UEdGraphPin* A)
    {
        auto* N = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(A, Pin(N, TEXT("Object")));
        return N ? N->GetReturnValuePin() : nullptr;
    }
    UK2Node_FunctionResult* Result(FName Function, bool Value)
    {
        FGraphNodeCreator<UK2Node_FunctionResult> C(*Graph); auto* N = C.CreateNode(); N->FunctionReference.SetSelfMember(Function); C.Finalize();
        FEdGraphPinType Bool; Bool.PinCategory = UEdGraphSchema_K2::PC_Boolean;
        // Finalize synchronizes later return nodes with the first node. Adding
        // another user pin unconditionally would create ReturnValue_0 there.
        auto* P = N->FindPin(UEdGraphSchema_K2::PN_ReturnValue);
        if (!P) P = N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, Bool, EGPD_Input);
        if (P) P->DefaultValue = Value ? TEXT("true") : TEXT("false"); else OK = false;
        return N;
    }
    UEdGraphPin* Guard(UEdGraphPin* Exec, UEdGraphPin* Condition, UK2Node_FunctionResult* Fail)
    {
        auto* N = Node<UK2Node_IfThenElse>(); Link(Exec, N->GetExecPin()); Link(Condition, N->GetConditionPin());
        Link(N->GetElsePin(), Pin(Fail, UEdGraphSchema_K2::PN_Execute)); return N->GetThenPin();
    }
};
UK2Node_FunctionEntry* Function(UBlueprint* BP, const TCHAR* Name, UEdGraph*& Graph, bool Pure = false)
{
    Graph = FBlueprintEditorUtils::CreateNewGraph(BP, Name, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, Graph, true, static_cast<UFunction*>(nullptr));
    for (const auto& N : Graph->Nodes) if (auto* E = Cast<UK2Node_FunctionEntry>(N.Get()))
    {
        E->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable | (Pure ? FUNC_BlueprintPure : 0)); return E;
    }
    return nullptr;
}

bool AddAdmission(UBlueprint* BP)
{
    for (const auto& Field : {TPair<const TCHAR*, UClass*>(Controller, APMPlayerControllerGame::StaticClass()),
        TPair<const TCHAR*, UClass*>(Driver, UNetDriver::StaticClass())})
    {
        if (!FBlueprintEditorUtils::AddMemberVariable(BP, Field.Key, ObjectType(Field.Value))) return false;
        BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
    }
    UEdGraph *CheckGraph, *AdmitGraph, *ClearGraph;
    auto* Check = Function(BP, HasContext, CheckGraph, true);
    auto* Entry = Function(BP, Admit, AdmitGraph); auto* Reset = Function(BP, Clear, ClearGraph);
    if (!Check || !Entry || !Reset) return false;
    Entry->CreateUserDefinedPin(TEXT("Controller"), ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Entry->CreateUserDefinedPin(TEXT("AdmittedNetDriver"), ObjectType(UNetDriver::StaticClass()), EGPD_Output);
    FBuilder G{BP, CheckGraph}; G.MakeSelf();
    auto* False = G.Result(HasContext, false); auto* True = G.Result(HasContext, true);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    auto* PC = G.Get(Controller);
    auto* Exec = G.Guard(Check->FindPin(UEdGraphSchema_K2::PN_Then), G.Valid(PC), False);
    Exec = G.Guard(Exec, G.Valid(G.Get(Driver)), False);
    auto* Current = G.Call(UGameplayStatics::StaticClass(), TEXT("GetPlayerController"));
    if (auto* P = G.Pin(Current, TEXT("PlayerIndex"))) P->DefaultValue = TEXT("0");
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PC, Current->GetReturnValuePin()), False);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PC, G.Call(AActor::StaticClass(), TEXT("GetOwner"), G.Self)->GetReturnValuePin()), False);
    Exec = G.Guard(Exec, G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsServer"))->GetReturnValuePin(), False);
    Exec = G.Guard(Exec, G.Not(G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsStandalone"))->GetReturnValuePin()), False);
    Exec = G.Guard(Exec, G.Not(G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsDedicatedServer"))->GetReturnValuePin()), False);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin(), False);
    Exec = G.Guard(Exec, G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin(), False);
    Exec = G.Guard(Exec, G.Call(APMPlayerControllerGame::StaticClass(), TEXT("IsInPracticeGameMode"), PC)->GetReturnValuePin(), False);
    G.Link(Exec, G.Pin(True, UEdGraphSchema_K2::PN_Execute));
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder A{BP, AdmitGraph}; A.MakeSelf(); auto* Result = A.Result(Admit, false);
    Exec = A.Set(Entry->FindPin(UEdGraphSchema_K2::PN_Then), Controller, Entry->FindPin(TEXT("Controller")));
    Exec = A.Set(Exec, Driver, Entry->FindPin(TEXT("AdmittedNetDriver")));
    A.Link(Exec, A.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    auto* Test = A.Call(BP->SkeletonGeneratedClass, HasContext, A.Self);
    A.Link(Test ? Test->GetReturnValuePin() : nullptr, A.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    FBuilder R{BP, ClearGraph}; R.Set(R.Set(Reset->FindPin(UEdGraphSchema_K2::PN_Then), Driver), Controller);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    return G.OK && A.OK && R.OK;
}

bool UpgradeGuards(UBlueprint* BP)
{
    int32 ServerGuards = 0, LevelGuards = 0;
    for (auto* Graph : Graphs(BP))
    {
        if (Graph->GetName().StartsWith(TEXT("OSPlusParty_"))) continue;
        TArray<UK2Node_CallFunction*> Old;
        for (const auto& N : Graph->Nodes) if (IsOldGuard(N.Get())) Old.Add(CastChecked<UK2Node_CallFunction>(N.Get()));
        for (auto* Call : Old)
        {
            auto* Output = Call->GetReturnValuePin();
            if (!Output || Output->LinkedTo.Num() != 1 || !Cast<UK2Node_IfThenElse>(Output->LinkedTo[0]->GetOwningNode())) return false;
            auto* Condition = Output->LinkedTo[0];
            FBuilder G{BP, Graph}; G.X = Call->NodePosX; G.MakeSelf();
            UEdGraphPin* Allowed = nullptr;
            if (Call->FunctionReference.GetMemberName() == TEXT("IsStandalone"))
            {
                // Same native world-context signature; preserve the source call's pins and links.
                Call->SetFromFunction(UKismetSystemLibrary::StaticClass()->FindFunctionByName(TEXT("IsServer")));
                auto* Context = G.Call(BP->SkeletonGeneratedClass, HasContext, G.Self);
                Allowed = G.Binary(TEXT("BooleanAND"), Output, Context ? Context->GetReturnValuePin() : nullptr);
                ++ServerGuards;
            }
            else
            {
                auto* Level = Call->FindPin(TEXT("A"))->LinkedTo[0]; Allowed = Output;
                for (int32 I = 1; I < UE_ARRAY_COUNT(Levels); ++I)
                {
                    auto* Eq = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
                    G.Link(Level, G.Pin(Eq, TEXT("A"))); if (auto* B = G.Pin(Eq, TEXT("B"))) B->DefaultValue = Levels[I];
                    Allowed = G.Binary(TEXT("BooleanOR"), Allowed, Eq ? Eq->GetReturnValuePin() : nullptr);
                }
                ++LevelGuards;
            }
            Condition->BreakAllPinLinks(); G.Link(Allowed, Condition);
            if (!G.OK) return false;
        }
    }
    return ServerGuards > 0 && ServerGuards == LevelGuards;
}

// Compare every source graph node and ordinary pin connection after duplication.
// Only the two deliberate guard outputs and their receiving condition pins differ.
bool Preserved(UBlueprint* Source, UBlueprint* Copy)
{
    const bool LocalEnergy = Copy->GeneratedClass && Copy->GeneratedClass->FindFunctionByName(TEXT("OSPlusParty_HasGuestEnergyContext"));
    const auto TargetGraphs = Graphs(Copy);
    for (auto* Graph : Graphs(Source))
    {
        auto* Found = TargetGraphs.FindByPredicate([&](UEdGraph* G) { return G->GetFName() == Graph->GetFName(); });
        if (!Found) return false;
        for (const auto& N : Graph->Nodes)
        {
            const auto* Match = (*Found)->Nodes.FindByPredicate([&](const auto& X) { return X->GetFName() == N->GetFName(); });
            auto* Other = Match ? Match->Get() : nullptr;
            if (!Other || Other->GetClass() != N->GetClass()) return false;
            if (auto* A = Cast<UK2Node_CallFunction>(N.Get()))
            {
                auto* B = CastChecked<UK2Node_CallFunction>(Other);
                auto Expected = A->FunctionReference.GetMemberName(); if (Expected == TEXT("IsStandalone")) Expected = TEXT("IsServer");
                if (B->FunctionReference.GetMemberName() != Expected) return false;
            }
            for (auto* P : N->Pins)
            {
                auto* Q = Other->FindPin(P->PinName, P->Direction);
                if (!Q || Q->PinType.PinCategory != P->PinType.PinCategory || Q->DefaultValue != P->DefaultValue
                    || Normalize(GetPathNameSafe(Q->DefaultObject)) != Normalize(GetPathNameSafe(P->DefaultObject))) return false;
                const auto* SourceCall = Cast<UK2Node_CallFunction>(N.Get());
                if ((IsOldGuard(N.Get()) && P->PinName == UEdGraphSchema_K2::PN_ReturnValue)
                    || (LocalEnergy && SourceCall && SourceCall->FunctionReference.GetMemberName() == TEXT("HasAuthority")
                        && P->PinName == UEdGraphSchema_K2::PN_ReturnValue)
                    || (LocalEnergy && P->LinkedTo.ContainsByPredicate([](UEdGraphPin* L) {
                        auto* C = Cast<UK2Node_CallFunction>(L->GetOwningNode());
                        return C && C->FunctionReference.GetMemberName() == TEXT("HasAuthority") && L->PinName == UEdGraphSchema_K2::PN_ReturnValue;
                    }))
                    || (SourceCall && SourceCall->FunctionReference.GetMemberName() == TEXT("GetCurrentLevelName") && P->PinName == UEdGraphSchema_K2::PN_ReturnValue)
                    || P->LinkedTo.ContainsByPredicate([](UEdGraphPin* L) { return IsOldGuard(L->GetOwningNode()) && L->PinName == UEdGraphSchema_K2::PN_ReturnValue; })) continue;
                TArray<FString> A, B;
                for (auto* L : P->LinkedTo) A.Add(L->GetOwningNode()->GetName() + TEXT(".") + L->PinName.ToString());
                for (auto* L : Q->LinkedTo) B.Add(L->GetOwningNode()->GetName() + TEXT(".") + L->PinName.ToString());
                A.Sort(); B.Sort(); if (A != B) return false;
            }
        }
    }
    return true;
}

bool ReadLevels(UEdGraphPin* Pin, UEdGraphPin* Level, TSet<FString>& Names, TSet<UEdGraphNode*>& Seen)
{
    auto* C = Pin ? Cast<UK2Node_CallFunction>(Pin->GetOwningNode()) : nullptr;
    if (!C || Pin != C->GetReturnValuePin() || Seen.Contains(C)) return false;
    Seen.Add(C); auto* A = C->FindPin(TEXT("A")); auto* B = C->FindPin(TEXT("B"));
    if (!A || !B || A->LinkedTo.Num() != 1) return false;
    if (C->FunctionReference.GetMemberName() == TEXT("EqualEqual_StrStr"))
    {
        if (A->LinkedTo[0] != Level || !B->LinkedTo.IsEmpty() || Names.Contains(B->DefaultValue)) return false;
        Names.Add(B->DefaultValue); return true;
    }
    return C->FunctionReference.GetMemberName() == TEXT("BooleanOR") && B->LinkedTo.Num() == 1
        && ReadLevels(A->LinkedTo[0], Level, Names, Seen) && ReadLevels(B->LinkedTo[0], Level, Names, Seen);
}

struct FMapPredicate
{
    UBlueprint* BP; UEdGraph* Graph; UEdGraphPin* Level; UEdGraphPin* Condition; UEdGraphPin* Root;
};
template<SIZE_T Count> bool ExactLevels(const TSet<FString>& Names, const TCHAR* const (&Expected)[Count])
{
    if (Names.Num() != Count) return false;
    for (const auto* Name : Expected) if (!Names.Contains(Name)) return false;
    return true;
}

// Inspect every connected map predicate, including later host/guest clones.
// The original copier intentionally skips OSPlusParty_* graphs, so replaying
// that copier would miss those guards and risk replacing newer helper logic.
bool CollectMapPredicates(UBlueprint* BP, bool AllowPrevious, TArray<FMapPredicate>& Pending, int32& Count)
{
    Count = 0;
    for (auto* Graph : Graphs(BP)) for (const auto& Node : Graph->Nodes)
    {
        auto* Call = Cast<UK2Node_CallFunction>(Node.Get());
        if (!Call || Call->FunctionReference.GetMemberName() != TEXT("GetCurrentLevelName")) continue;
        auto* Exec = Call->GetThenPin(); auto* Prefix = Call->FindPin(TEXT("bRemovePrefixString"));
        auto* Branch = Exec && Exec->LinkedTo.Num() == 1 ? Cast<UK2Node_IfThenElse>(Exec->LinkedTo[0]->GetOwningNode()) : nullptr;
        auto* Condition = Branch ? Branch->GetConditionPin() : nullptr;
        auto* Root = Condition && Condition->LinkedTo.Num() == 1 ? Condition->LinkedTo[0] : nullptr;
        TSet<FString> Names; TSet<UEdGraphNode*> Seen;
        if (!Prefix || !Prefix->LinkedTo.IsEmpty() || Prefix->DefaultValue != TEXT("true") || !Root
            || Root->LinkedTo.Num() != 1 || Root->LinkedTo[0] != Condition
            || !ReadLevels(Root, Call->GetReturnValuePin(), Names, Seen)) return false;
        if (!ExactLevels(Names, Levels))
        {
            if (!AllowPrevious || !ExactLevels(Names, PreviousLevels)) return false;
            Pending.Add({BP, Graph, Call->GetReturnValuePin(), Condition, Root});
        }
        ++Count;
    }
    return Count > 0;
}

struct FMapPinReceipt
{
    UEdGraphPin* Pin; FEdGraphPinType Type; FString Default; UObject* Object; FString Text;
    TArray<UEdGraphPin*> Links; bool CompareLinks;
};
struct FMapNodeReceipt
{
    UEdGraph* Graph; UEdGraphNode* Node; UClass* Class; FGuid Guid; FName Function;
    TArray<FMapPinReceipt> Pins;
};
TArray<FMapNodeReceipt> CaptureMapMigration(UBlueprint* BP, const TArray<FMapPredicate>& Pending)
{
    TSet<UEdGraphPin*> ChangedLinks;
    for (const auto& P : Pending) if (P.BP == BP)
    {
        ChangedLinks.Add(P.Level); ChangedLinks.Add(P.Condition); ChangedLinks.Add(P.Root);
    }
    TArray<FMapNodeReceipt> Result;
    for (auto* Graph : Graphs(BP)) for (const auto& Node : Graph->Nodes)
    {
        FMapNodeReceipt R; R.Graph = Graph; R.Node = Node.Get(); R.Class = Node->GetClass(); R.Guid = Node->NodeGuid;
        if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get())) R.Function = Call->FunctionReference.GetMemberName();
        for (auto* Pin : Node->Pins)
            R.Pins.Add({Pin, Pin->PinType, Pin->DefaultValue, Pin->DefaultObject, Pin->DefaultTextValue.ToString(), Pin->LinkedTo, !ChangedLinks.Contains(Pin)});
        Result.Add(MoveTemp(R));
    }
    return Result;
}
bool PreservedMapMigration(const TArray<FMapNodeReceipt>& Before)
{
    for (const auto& R : Before)
    {
        if (!R.Graph->Nodes.ContainsByPredicate([&](const auto& Node) { return Node.Get() == R.Node; })
            || R.Node->GetClass() != R.Class || R.Node->NodeGuid != R.Guid || R.Node->Pins.Num() != R.Pins.Num()) return false;
        if (auto* Call = Cast<UK2Node_CallFunction>(R.Node)) if (Call->FunctionReference.GetMemberName() != R.Function) return false;
        for (const auto& P : R.Pins)
            if (!R.Node->Pins.Contains(P.Pin) || P.Pin->PinType != P.Type || P.Pin->DefaultValue != P.Default
                || P.Pin->DefaultObject != P.Object || P.Pin->DefaultTextValue.ToString() != P.Text
                || (P.CompareLinks && P.Pin->LinkedTo != P.Links)) return false;
    }
    return true;
}

// Saved guest reaction clones predate CloneFunction's terminator-name repair.
// Their graph names and call sites are already guest-specific, but the compiler
// prefers the copied entry override and reports five duplicate source functions.
bool GuestCloneNames(UBlueprint* BP, bool AllowPrevious, bool Apply, bool& NeedsChange)
{
    constexpr const TCHAR* Pairs[][2] = {
        {TEXT("OSPlusParty_HasPresentationContext"), TEXT("OSPlusParty_HasGuestReactionsContext")},
        {TEXT("BeginReactions"), TEXT("OSPlusParty_GuestBeginReactions")},
        {TEXT("AppendReaction"), TEXT("OSPlusParty_GuestAppendReaction")},
        {TEXT("CommitReactions"), TEXT("OSPlusParty_GuestCommitReactions")},
        {TEXT("AbortReactions"), TEXT("OSPlusParty_GuestAbortReactions")}
    };
    struct FClone { UEdGraph* Graph; UEdGraph* Source; UK2Node_FunctionEntry* Entry; TArray<UK2Node_FunctionResult*> Results; FName Name; };
    TArray<FClone> Clones; NeedsChange = false;
    const auto AllGraphs = Graphs(BP);
    for (const auto& Pair : Pairs)
    {
        UEdGraph* Graph = nullptr; UEdGraph* Source = nullptr; int32 Found = 0, SourcesFound = 0;
        for (auto* Candidate : AllGraphs)
        {
            if (Candidate->GetFName() == Pair[0]) { Source = Candidate; ++SourcesFound; }
            if (Candidate->GetFName() == Pair[1]) { Graph = Candidate; ++Found; }
        }
        if (!Graph) continue;
        if (Found != 1 || SourcesFound != 1) return false;
        FClone Clone{Graph, Source, nullptr, {}, FName(Pair[1])}; int32 Entries = 0;
        for (const auto& Node : Graph->Nodes)
        {
            if (auto* Entry = Cast<UK2Node_FunctionEntry>(Node.Get())) { Clone.Entry = Entry; ++Entries; }
            if (auto* Result = Cast<UK2Node_FunctionResult>(Node.Get())) Clone.Results.Add(Result);
        }
        if (Entries != 1 || Clone.Results.IsEmpty()) return false;
        const auto Ref = Clone.Entry->FunctionReference.GetMemberName();
        const auto Generated = Clone.Entry->CustomGeneratedFunctionName;
        if ((Ref != Pair[1] && (!AllowPrevious || Ref != Pair[0]))
            || (Generated != Pair[1] && (!AllowPrevious || (!Generated.IsNone() && Generated != Pair[0])))) return false;
        NeedsChange |= Ref != Pair[1] || Generated != Pair[1]
            || !Graph->GraphGuid.IsValid() || Graph->GraphGuid == Source->GraphGuid;
        if (!AllowPrevious && (!Graph->GraphGuid.IsValid() || Graph->GraphGuid == Source->GraphGuid)) return false;
        for (auto* Result : Clone.Results)
        {
            const auto Name = Result->FunctionReference.GetMemberName();
            if (Name != Pair[1] && (!AllowPrevious || Name != Pair[0])) return false;
            NeedsChange |= Name != Pair[1];
        }
        Clones.Add(MoveTemp(Clone));
    }
    if (Clones.IsEmpty()) return !BP->GeneratedClass->FindFunctionByName(TEXT("OSPlusParty_AdmitGuestReactionsContext"));
    if (Clones.Num() != UE_ARRAY_COUNT(Pairs)) return false;
    if (!Apply || !NeedsChange) return true;
    for (const auto& Clone : Clones)
    {
        UE_LOG(LogTemp, Display, TEXT("Party guest clone metadata %s: entry=%s override=%s -> %s; body unchanged"),
            *Clone.Graph->GetName(), *Clone.Entry->FunctionReference.GetMemberName().ToString(),
            *Clone.Entry->CustomGeneratedFunctionName.ToString(), *Clone.Name.ToString());
        if (!Clone.Graph->GraphGuid.IsValid() || Clone.Graph->GraphGuid == Clone.Source->GraphGuid) Clone.Graph->GraphGuid = FGuid::NewGuid();
        Clone.Entry->FunctionReference = FMemberReference(); Clone.Entry->FunctionReference.SetSelfMember(Clone.Name);
        Clone.Entry->CustomGeneratedFunctionName = Clone.Name;
        for (auto* Result : Clone.Results)
        {
            Result->FunctionReference = FMemberReference(); Result->FunctionReference.SetSelfMember(Clone.Name);
        }
    }
    return true;
}

bool ExtendMapPredicates(const TArray<FMapPredicate>& Pending)
{
    for (const auto& P : Pending)
    {
        FBuilder G{P.BP, P.Graph}; G.X = P.Root->GetOwningNode()->NodePosX + 220;
        auto* Allowed = P.Root;
        for (const auto* Name : Levels)
        {
            bool Existing = false; for (const auto* Previous : PreviousLevels) Existing |= FCString::Strcmp(Name, Previous) == 0;
            if (Existing) continue;
            auto* Equal = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
            G.Link(P.Level, G.Pin(Equal, TEXT("A"))); if (auto* B = G.Pin(Equal, TEXT("B"))) B->DefaultValue = Name;
            Allowed = G.Binary(TEXT("BooleanOR"), Allowed, Equal ? Equal->GetReturnValuePin() : nullptr);
        }
        if (!G.OK) return false;
        P.Condition->BreakAllPinLinks(); G.Link(Allowed, P.Condition);
        if (!G.OK) return false;
    }
    return true;
}

bool Guards(UBlueprint* BP)
{
    int32 LevelsFound = 0, ContextCalls = 0, ServerCalls = 0;
    for (auto* Graph : Graphs(BP)) for (const auto& N : Graph->Nodes)
    {
        auto* C = Cast<UK2Node_CallFunction>(N.Get()); if (!C) continue;
        const auto Name = C->FunctionReference.GetMemberName();
        if (Graph->GetName().StartsWith(TEXT("OSPlusParty_"))) continue;
        if (Name == TEXT("IsStandalone")) return false;
        if (Name == HasContext) ++ContextCalls;
        if (Name == TEXT("IsServer"))
        {
            ++ServerCalls; auto* Out = C->GetReturnValuePin();
            auto* And = Out && Out->LinkedTo.Num() == 1 ? Cast<UK2Node_CallFunction>(Out->LinkedTo[0]->GetOwningNode()) : nullptr;
            auto* B = And ? And->FindPin(TEXT("B")) : nullptr;
            auto* Check = B && B->LinkedTo.Num() == 1 ? Cast<UK2Node_CallFunction>(B->LinkedTo[0]->GetOwningNode()) : nullptr;
            if (!And || And->FunctionReference.GetMemberName() != TEXT("BooleanAND") || !Check || Check->FunctionReference.GetMemberName() != HasContext) return false;
        }
        if (Name != TEXT("GetCurrentLevelName")) continue;
        auto* Then = C->GetThenPin(); auto* Prefix = C->FindPin(TEXT("bRemovePrefixString"));
        auto* Branch = Then && Then->LinkedTo.Num() == 1 ? Cast<UK2Node_IfThenElse>(Then->LinkedTo[0]->GetOwningNode()) : nullptr;
        auto* Condition = Branch ? Branch->GetConditionPin() : nullptr;
        if (!Prefix || !Prefix->LinkedTo.IsEmpty() || Prefix->DefaultValue != TEXT("true") || !Condition || Condition->LinkedTo.Num() != 1) return false;
        TSet<FString> Names; TSet<UEdGraphNode*> Seen;
        if (!ReadLevels(Condition->LinkedTo[0], C->GetReturnValuePin(), Names, Seen) || Names.Num() != UE_ARRAY_COUNT(Levels)) return false;
        for (const auto* Level : Levels) if (!Names.Contains(Level)) return false;
        ++LevelsFound;
    }
    return LevelsFound > 0 && ContextCalls == LevelsFound && ServerCalls == LevelsFound;
}

bool AdmissionGuards(UBlueprint* BP)
{
    UEdGraph* Graph = nullptr;
    for (auto* G : Graphs(BP)) if (G->GetFName() == HasContext) Graph = G;
    if (!Graph) return false;
    UK2Node_FunctionEntry* Entry = nullptr; TMap<FName, int32> Calls;
    for (const auto& N : Graph->Nodes)
    {
        if (auto* E = Cast<UK2Node_FunctionEntry>(N.Get())) Entry = E;
        if (auto* C = Cast<UK2Node_CallFunction>(N.Get())) ++Calls.FindOrAdd(C->FunctionReference.GetMemberName());
    }
    auto* Exec = Entry ? Entry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
    for (int32 I = 0; I < 10; ++I)
    {
        auto* Branch = Exec && Exec->LinkedTo.Num() == 1 ? Cast<UK2Node_IfThenElse>(Exec->LinkedTo[0]->GetOwningNode()) : nullptr;
        auto* Condition = Branch ? Branch->GetConditionPin() : nullptr;
        auto* Fail = Branch && Branch->GetElsePin()->LinkedTo.Num() == 1
            ? Cast<UK2Node_FunctionResult>(Branch->GetElsePin()->LinkedTo[0]->GetOwningNode()) : nullptr;
        auto* Return = Fail ? Fail->FindPin(UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
        if (!Condition || Condition->LinkedTo.Num() != 1 || !Return || !Return->LinkedTo.IsEmpty() || Return->DefaultValue != TEXT("false")) return false;
        Exec = Branch->GetThenPin();
    }
    auto* Success = Exec && Exec->LinkedTo.Num() == 1 ? Cast<UK2Node_FunctionResult>(Exec->LinkedTo[0]->GetOwningNode()) : nullptr;
    auto* Return = Success ? Success->FindPin(UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
    return Return && Return->LinkedTo.IsEmpty() && Return->DefaultValue == TEXT("true")
        && Calls.FindRef(TEXT("IsValid")) == 2 && Calls.FindRef(TEXT("EqualEqual_ObjectObject")) == 2
        && Calls.FindRef(TEXT("IsServer")) == 1 && Calls.FindRef(TEXT("IsStandalone")) == 1
        && Calls.FindRef(TEXT("IsDedicatedServer")) == 1 && Calls.FindRef(TEXT("Not_PreBool")) == 2
        && Calls.FindRef(TEXT("HasAuthority")) == 1 && Calls.FindRef(TEXT("IsLocalController")) == 1
        && Calls.FindRef(TEXT("IsInPracticeGameMode")) == 1 && Calls.FindRef(TEXT("GetOwner")) == 1
        && Calls.FindRef(TEXT("GetPlayerController")) == 1;
}

bool RuntimeReferences(UBlueprint* BP)
{
    // Inspect generated runtime objects, not editor graph node classes. Cooked
    // pak import validation remains an independent packaging check.
    TArray<UObject*> Objects; GetObjectsWithOuter(BP->GeneratedClass, Objects, true);
    Objects.Add(BP->GeneratedClass); Objects.Add(BP->GeneratedClass->GetDefaultObject());
    for (auto* Object : Objects)
    {
        TArray<UObject*> References; FReferenceFinder Finder(References, nullptr, false, true, false, false); Finder.FindReferences(Object);
        for (auto* Ref : References)
        {
            if (!Ref) continue;
            const FString Package = Ref->GetOutermost()->GetName();
            if (Package == TEXT("/Script/OSPlusDebugAuthoring")) return false;
            for (const auto& H : Helpers) if (Package.StartsWith(H.Source)) return false;
        }
    }
    return true;
}

FString CheckOne(UBlueprint* Source, UBlueprint* BP, const FHelper& H)
{
    if (!Source || !BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->ParentClass != Source->ParentClass) return TEXT("class/compile");
    if (!Preserved(Source, BP)) return TEXT("original graph semantics");
    if (!Guards(BP) || !AdmissionGuards(BP)) return TEXT("connected listen/map predicates");
    if (!RuntimeReferences(BP)) return TEXT("runtime source/editor imports");
    auto* A = BP->GeneratedClass->FindFunctionByName(Admit); auto* C = BP->GeneratedClass->FindFunctionByName(Clear);
    auto* HCtx = BP->GeneratedClass->FindFunctionByName(HasContext);
    auto* PC = FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, Controller);
    auto* ND = FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, Driver);
    auto* Return = A ? FindFProperty<FBoolProperty>(A, UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
    if (!A || !C || !HCtx || !PC || !ND || !Return || !PC->HasAnyPropertyFlags(CPF_Transient) || !ND->HasAnyPropertyFlags(CPF_Transient)) return TEXT("admission signatures");
    auto* Defaults = BP->GeneratedClass->GetDefaultObject();
    if (PC->GetObjectPropertyValue_InContainer(Defaults) || ND->GetObjectPropertyValue_InContainer(Defaults)) return TEXT("admission defaults");
    const FString ExpectedHash = BP->GetOutermost()->GetMetaData()->GetValue(BP, SourceHashKey);
    if (ExpectedHash.IsEmpty() || ExpectedHash != DiskHash(H.Source)) return TEXT("source file changed");
    return {};
}

bool NullAdmissionControl(UBlueprint* BP)
{
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!World) return false;
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Actor) return false;
    TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    auto* Function = Actor->FindFunction(Admit); FStructOnScope Params(Function);
    Actor->ProcessEvent(Function, Params.GetStructMemory());
    const bool Rejected = !FindFProperty<FBoolProperty>(Function, UEdGraphSchema_K2::PN_ReturnValue)->GetPropertyValue_InContainer(Params.GetStructMemory());
    Actor->ProcessEvent(Actor->FindFunction(Clear), nullptr); Actor->ProcessEvent(Actor->FindFunction(Clear), nullptr);
    const bool Cleared = !FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, Controller)->GetObjectPropertyValue_InContainer(Actor)
        && !FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, Driver)->GetObjectPropertyValue_InContainer(Actor);
    World->DestroyActor(Actor);
    return Rejected && Cleared;
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::CreatePartyPracticePresentationHelpers()
{
    using namespace PartyPresentation;
    TArray<UBlueprint*> Sources, Copies; TArray<FString> Hashes;
    int32 Existing = 0;
    for (const auto& H : Helpers)
    {
        auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(H.Source)); const FString Hash = DiskHash(H.Source);
        if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->GetOutermost()->IsDirty() || Hash.IsEmpty())
            return FString::Printf(TEXT("ERROR: Source must be compiled, saved and clean: %s"), H.Source);
        Sources.Add(BP); Hashes.Add(Hash);
        if (FPackageName::DoesPackageExist(FString(H.Target) + TEXT("/ModActor")) || FindObject<UBlueprint>(nullptr, *PartyHelperObjectPath(H.Target))) ++Existing;
    }
    if (Existing == UE_ARRAY_COUNT(Helpers))
    {
        TArray<FMapPredicate> Pending;
        TArray<TArray<FMapNodeReceipt>> Before;
        for (const auto& H : Helpers)
        {
            auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(H.Target)); int32 Count = 0;
            if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->GetOutermost()->IsDirty()
                || !CollectMapPredicates(BP, true, Pending, Count))
                return FString::Printf(TEXT("ERROR: Existing party helper has an unknown/dirty map predicate: %s; no edits"), H.Target);
            Copies.Add(BP);
        }
        bool NormalizeGuestNames = false;
        if (!GuestCloneNames(Copies[1], true, false, NormalizeGuestNames))
            return TEXT("ERROR: Existing guest reaction clone metadata differs from the five inspected copies; no edits");
        if (Pending.IsEmpty() && !NormalizeGuestNames) return TestPartyPracticePresentationHelpers();
        if (NormalizeGuestNames)
        {
            const TArray<FMapPredicate> NoChangedLinks;
            const auto GuestBody = CaptureMapMigration(Copies[1], NoChangedLinks); bool Changed = false;
            if (!GuestCloneNames(Copies[1], true, true, Changed) || !PreservedMapMigration(GuestBody)
                || !GuestCloneNames(Copies[1], false, false, Changed) || Changed)
                return TEXT("ERROR: Guest clone naming normalization changed body graphs or left stale metadata; unsaved");
        }
        for (auto* BP : Copies) Before.Add(CaptureMapMigration(BP, Pending));
        if (!ExtendMapPredicates(Pending)) return TEXT("ERROR: Party map predicate extension failed; unsaved");
        for (int32 I = 0; I < Copies.Num(); ++I)
        {
            TArray<FMapPredicate> Unexpected; int32 Count = 0;
            if (!PreservedMapMigration(Before[I]) || !CollectMapPredicates(Copies[I], false, Unexpected, Count))
                return TEXT("ERROR: Party map migration changed existing graph semantics or missed a predicate; unsaved");
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(Copies[I]); FKismetEditorUtilities::CompileBlueprint(Copies[I]);
            const auto Problem = CheckOne(Sources[I], Copies[I], Helpers[I]);
            if (!Problem.IsEmpty()) return TEXT("ERROR: Party map migration compile/contract: ") + Problem + TEXT("; unsaved");
        }
        for (int32 I = 0; I < Sources.Num(); ++I)
            if (Sources[I]->GetOutermost()->IsDirty() || DiskHash(Helpers[I].Source) != Hashes[I])
                return TEXT("ERROR: Original source changed during map migration; unsaved");
        TArray<UPackage*> Packages;
        for (auto* BP : Copies) { BP->MarkPackageDirty(); Packages.Add(BP->GetOutermost()); }
        if (!UEditorLoadingAndSavingUtils::SavePackages(Packages, true)) return TEXT("ERROR: Party map migration save failed");
        UE_LOG(LogTemp, Display, TEXT("Party map migration extended %d connected predicates to twelve wrappers; existing nodes, defaults and non-predicate links preserved"), Pending.Num());
        return TestPartyPracticePresentationHelpers();
    }
    if (Existing) return TEXT("ERROR: Partial party helper set exists; no overwrite attempted");
    auto& Assets = FModuleManager::LoadModuleChecked<FAssetToolsModule>(TEXT("AssetTools")).Get();
    for (int32 I = 0; I < UE_ARRAY_COUNT(Helpers); ++I)
    {
        auto* BP = Cast<UBlueprint>(Assets.DuplicateAsset(TEXT("ModActor"), Helpers[I].Target, Sources[I]));
        if (!BP) return TEXT("ERROR: Supported AssetTools duplication failed; inspect unsaved copies");
        Copies.Add(BP);
    }
    TMap<UObject*, UObject*> Remap;
    for (int32 I = 0; I < Copies.Num(); ++I)
    {
        Remap.Add(Sources[I], Copies[I]); Remap.Add(Sources[I]->GeneratedClass, Copies[I]->GeneratedClass);
        Remap.Add(Sources[I]->SkeletonGeneratedClass, Copies[I]->SkeletonGeneratedClass);
        Remap.Add(Sources[I]->GeneratedClass->GetDefaultObject(), Copies[I]->GeneratedClass->GetDefaultObject());
    }
    for (int32 I = 0; I < Copies.Num(); ++I)
    {
        auto* BP = Copies[I];
        // AssetTools already repairs same-BP self references; this additionally
        // redirects any cross-helper class references inside the copied package.
        FArchiveReplaceObjectRef<UObject> Replace(BP->GetOutermost(), Remap, EArchiveReplaceObjectFlags::IgnoreOuterRef | EArchiveReplaceObjectFlags::IgnoreArchetypeRef);
        if (!AddAdmission(BP) || !UpgradeGuards(BP)) return TEXT("ERROR: Party admission/guard graph construction failed; copies not saved");
        BP->BlueprintDescription += TEXT(" Party copy: explicit admitted local listen-host context, twelve finite arena wrappers; Lua verifies current world.NetDriver and zero-peer solo scope, stops and clears on loss/travel. Original native presentation graphs preserved.");
        BP->GetOutermost()->GetMetaData()->SetValue(BP, SourceHashKey, *Hashes[I]);
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
        const FString Error = CheckOne(Sources[I], BP, Helpers[I]);
        if (!Error.IsEmpty()) return FString::Printf(TEXT("ERROR: %s: %s; copies not saved"), Helpers[I].Target, *Error);
    }
    for (int32 I = 0; I < Copies.Num(); ++I)
        if (Sources[I]->GetOutermost()->IsDirty() || DiskHash(Helpers[I].Source) != Hashes[I]) return TEXT("ERROR: Original source changed during authoring; copies not saved");
    TArray<UPackage*> Packages; for (auto* BP : Copies) { BP->MarkPackageDirty(); Packages.Add(BP->GetOutermost()); }
    if (!UEditorLoadingAndSavingUtils::SavePackages(Packages, true)) return TEXT("ERROR: Party helper save failed");
    return TestPartyPracticePresentationHelpers();
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticePresentationHelpers()
{
    using namespace PartyPresentation;
    for (const auto& H : Helpers)
    {
        auto* Source = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(H.Source)); auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(H.Target));
        const FString Error = CheckOne(Source, BP, H);
        if (!Error.IsEmpty()) return FString::Printf(TEXT("FAIL: %s: %s"), H.Target, *Error);
        TArray<FMapPredicate> Pending; int32 Count = 0;
        if (!CollectMapPredicates(BP, false, Pending, Count) || !Pending.IsEmpty())
            return FString::Printf(TEXT("FAIL: %s does not have exact twelve-wrapper predicates in every base/host/guest graph"), H.Target);
        bool StaleGuestNames = false;
        if (FCString::Strcmp(H.Target, Helpers[1].Target) == 0
            && (!GuestCloneNames(BP, false, false, StaleGuestNames) || StaleGuestNames))
            return TEXT("FAIL: guest reaction entry/result names or graph identities differ from their existing guest graphs");
        UE_LOG(LogTemp, Display, TEXT("Party map contract %s: %d predicates, exactly twelve wrappers each; all other names rejected"), H.Target, Count);
        if (BP->GetOutermost()->IsDirty()) return FString::Printf(TEXT("FAIL: %s is not saved"), H.Target);
        if (!NullAdmissionControl(BP)) return FString::Printf(TEXT("FAIL: %s null admission/repeated clear"), H.Target);
    }
    return TEXT("PASS: three saved party helper copies; original graph semantics and source file hashes preserved; connected native listen/admission and exact twelve-wrapper predicates in every base/host/guest graph; transient inactive defaults; null admission rejected and repeated clear; bool admission API; no source-helper or editor runtime imports. Cooked imports and live behavior still require validation.");
}

namespace PartyHostPresentation
{
using namespace PartyPresentation;
constexpr const TCHAR* HostAdmit = TEXT("OSPlusParty_AdmitHostPresentationContext");
constexpr const TCHAR* HostMode = TEXT("OSPlusPartyHostPresentation");
constexpr const TCHAR* RemoteNameplate = TEXT("OSPlusParty_ResolveRemotePlayerNameplateClass");

UEdGraphPin* HostRead(FBuilder& G, UClass* Class, const TCHAR* Field, UEdGraphPin* Target)
{
    auto* N = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(G.X, 250), G.Graph, Field, Class);
    G.X += 220; G.Link(Target, G.Pin(N, UEdGraphSchema_K2::PN_Self)); return N->GetValuePin();
}
UEdGraphPin* HostCast(FBuilder& G, UEdGraphPin* Value, UClass* Class)
{
    FGraphNodeCreator<UK2Node_DynamicCast> C(*G.Graph); auto* N = C.CreateNode(); N->TargetType = Class;
    N->NodePosX = G.X; G.X += 220; C.Finalize(); N->SetPurity(true);
    G.Link(Value, N->GetCastSourcePin()); return N->GetCastResultPin();
}
UEdGraphPin* HostChain(FBuilder& G, UEdGraphPin* Exec, UK2Node_CallFunction* Call)
{
    if (!Call || !Call->GetExecPin()) return Exec;
    G.Link(Exec, Call->GetExecPin()); return Call->GetThenPin();
}
UK2Node_FunctionEntry* HostEntry(UBlueprint* BP, const TCHAR* Name, UEdGraph*& Graph)
{
    for (auto* G : Graphs(BP)) if (G->GetFName() == Name)
    {
        Graph = G;
        for (const auto& N : G->Nodes) if (auto* E = Cast<UK2Node_FunctionEntry>(N.Get())) return E;
    }
    return nullptr;
}
UEdGraph* CloneFunction(UBlueprint* BP, const TCHAR* SourceName, const TCHAR* NewName)
{
    UEdGraph* Source = nullptr; if (!HostEntry(BP, SourceName, Source)) return nullptr;
    auto* Copy = FEdGraphUtilities::CloneGraph(Source, BP, nullptr, false);
    if (!Copy || !Copy->Rename(NewName, BP, REN_DontCreateRedirectors | REN_NonTransactional)) return nullptr;
    // Match the engine's DuplicateGraph handling: distinct graph identity and
    // fresh terminator references, so their copied member GUID cannot alias.
    Copy->GraphGuid = FGuid::NewGuid();
    for (const auto& Node : Copy->Nodes)
    {
        if (auto* E = Cast<UK2Node_FunctionEntry>(Node.Get()))
        {
            E->FunctionReference = FMemberReference();
            E->FunctionReference.SetSelfMember(NewName);
            // The compiler prefers this copied override to FunctionReference.
            // Raw UObject graph Rename does not update the entry metadata.
            E->CustomGeneratedFunctionName = NewName;
        }
        if (auto* R = Cast<UK2Node_FunctionResult>(Node.Get()))
        {
            R->FunctionReference = FMemberReference();
            R->FunctionReference.SetSelfMember(NewName);
        }
    }
    BP->FunctionGraphs.Add(Copy);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    return Copy;
}
bool ResetModeAtEntry(UBlueprint* BP, const TCHAR* Name)
{
    UEdGraph* Graph = nullptr; auto* Entry = HostEntry(BP, Name, Graph);
    auto* Exec = Entry ? Entry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
    if (!Exec || Exec->LinkedTo.Num() != 1) return false;
    auto* Next = Exec->LinkedTo[0]; Exec->BreakAllPinLinks();
    FBuilder G{BP, Graph}; G.Link(G.Set(Exec, HostMode), Next); return G.OK;
}
bool BuildHostAdmission(UBlueprint* BP)
{
    FEdGraphPinType Bool; Bool.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    if (!FBlueprintEditorUtils::AddMemberVariable(BP, HostMode, Bool, TEXT("false"))) return false;
    BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    if (!ResetModeAtEntry(BP, Admit) || !ResetModeAtEntry(BP, Clear)) return false;
    UEdGraph* Graph = nullptr; auto* Entry = Function(BP, HostAdmit, Graph);
    if (!Entry) return false;
    Entry->CreateUserDefinedPin(TEXT("Controller"), ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    Entry->CreateUserDefinedPin(TEXT("AdmittedNetDriver"), ObjectType(UNetDriver::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder G{BP, Graph}; G.MakeSelf(); auto* Result = G.Result(HostAdmit, false);
    auto* Call = G.Call(BP->SkeletonGeneratedClass, Admit, G.Self);
    G.Link(Entry->FindPin(TEXT("Controller")), G.Pin(Call, TEXT("Controller")));
    G.Link(Entry->FindPin(TEXT("AdmittedNetDriver")), G.Pin(Call, TEXT("AdmittedNetDriver")));
    auto* Exec = HostChain(G, Entry->FindPin(UEdGraphSchema_K2::PN_Then), Call);
    Exec = G.Set(Exec, HostMode, Call->GetReturnValuePin());
    G.Link(Exec, G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    G.Link(Call->GetReturnValuePin(), G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    return G.OK;
}
UK2Node_FunctionResult* NameplateResult(FBuilder& G)
{
    FGraphNodeCreator<UK2Node_FunctionResult> C(*G.Graph); auto* N = C.CreateNode();
    N->FunctionReference.SetSelfMember(RemoteNameplate); C.Finalize();
    FEdGraphPinType Type; Type.PinCategory = UEdGraphSchema_K2::PC_Class; Type.PinSubCategoryObject = UObject::StaticClass();
    if (!N->FindPin(UEdGraphSchema_K2::PN_ReturnValue)) N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, Type, EGPD_Input);
    return N;
}
bool BuildRemoteNameplate(UBlueprint* BP)
{
    UEdGraph* Graph = nullptr; auto* Entry = Function(BP, RemoteNameplate, Graph);
    if (!Entry) return false;
    Entry->CreateUserDefinedPin(TEXT("Pawn"), ObjectType(APMCharacter::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder G{BP, Graph}; G.MakeSelf();
    auto* Fail = NameplateResult(G); auto* Result = NameplateResult(G);
    auto* Exec = G.Guard(Entry->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(HostMode), Fail);
    Exec = G.Guard(Exec, G.Call(BP->SkeletonGeneratedClass, HasContext, G.Self)->GetReturnValuePin(), Fail);
    auto* Level = G.Call(UGameplayStatics::StaticClass(), TEXT("GetCurrentLevelName"));
    G.Pin(Level, TEXT("bRemovePrefixString"))->DefaultValue = TEXT("true");
    Exec = HostChain(G, Exec, Level);
    UEdGraphPin* Allowed = nullptr;
    for (const auto* Name : Levels)
    {
        auto* Match = G.Call(UKismetStringLibrary::StaticClass(), TEXT("EqualEqual_StrStr"));
        G.Link(Level->GetReturnValuePin(), G.Pin(Match, TEXT("A"))); G.Pin(Match, TEXT("B"))->DefaultValue = Name;
        Allowed = Allowed ? G.Binary(TEXT("BooleanOR"), Allowed, Match->GetReturnValuePin()) : Match->GetReturnValuePin();
    }
    Exec = G.Guard(Exec, Allowed, Fail);
    auto* Pawn = Entry->FindPin(TEXT("Pawn"));
    Exec = G.Guard(Exec, G.Valid(Pawn), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin()), Fail);
    auto* PS = HostCast(G, HostRead(G, APawn::StaticClass(), TEXT("PlayerState"), Pawn), APMPlayerState::StaticClass());
    Exec = G.Guard(Exec, G.Valid(PS), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin()), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APlayerState::StaticClass(), TEXT("IsABot"), PS)->GetReturnValuePin()), Fail);
    auto* PC = HostCast(G, G.Call(APawn::StaticClass(), TEXT("GetController"), Pawn)->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
    Exec = G.Guard(Exec, G.Valid(PC), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin()), Fail);
    Exec = G.Guard(Exec, G.Call(APMPlayerControllerGame::StaticClass(), TEXT("IsInPracticeGameMode"), PC)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PC, G.Call(AActor::StaticClass(), TEXT("GetOwner"), PS)->GetReturnValuePin()), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PS, HostRead(G, AController::StaticClass(), TEXT("PlayerState"), PC)), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), Pawn, G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin()), Fail);
    auto* PSPawn = G.Call(APlayerState::StaticClass(), TEXT("GetPawn"), PS); Exec = HostChain(G, Exec, PSPawn);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), Pawn, PSPawn->GetReturnValuePin()), Fail);
    auto* Skin = G.Call(APMCharacter::StaticClass(), TEXT("GetSkinData"), Pawn)->GetReturnValuePin();
    Exec = G.Guard(Exec, G.Valid(Skin), Fail);
    auto* SoftClass = HostRead(G, UPMSkinData::StaticClass(), TEXT("CharacterNameplateClass"), Skin);
    auto* HasClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidSoftClassReference"));
    G.Link(SoftClass, G.Pin(HasClass, TEXT("SoftClassReference"))); Exec = G.Guard(Exec, HasClass->GetReturnValuePin(), Fail);
    auto* Load = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("LoadClassAsset_Blocking"));
    G.Link(SoftClass, G.Pin(Load, TEXT("AssetClass"))); Exec = HostChain(G, Exec, Load);
    auto* ValidClass = G.Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValidClass"));
    G.Link(Load->GetReturnValuePin(), G.Pin(ValidClass, TEXT("Class"))); Exec = G.Guard(Exec, ValidClass->GetReturnValuePin(), Fail);
    auto* Child = G.Call(UKismetMathLibrary::StaticClass(), TEXT("ClassIsChildOf"));
    G.Link(Load->GetReturnValuePin(), G.Pin(Child, TEXT("TestClass")));
    GetDefault<UEdGraphSchema_K2>()->TrySetDefaultObject(*G.Pin(Child, TEXT("ParentClass")), UPMCharacterNameplate::StaticClass());
    Exec = G.Guard(Exec, Child->GetReturnValuePin(), Fail);
    G.Link(Exec, G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    G.Link(Load->GetReturnValuePin(), G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    return G.OK;
}

constexpr const TCHAR* HostFollowing = TEXT("OSPlusParty_RestoreFollowingEffect");
constexpr const TCHAR* HostTarget = TEXT("OSPlusParty_HasHumanEffectTarget");
bool BuildHostFollowing(UBlueprint* BP)
{
    UEdGraph* Graph = nullptr; auto* Entry = Function(BP, HostTarget, Graph, true);
    Entry->CreateUserDefinedPin(TEXT("PlayerState"), ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder G{BP, Graph}; G.MakeSelf(); auto* Fail = G.Result(HostTarget, false); auto* Pass = G.Result(HostTarget, true);
    auto* Exec = G.Guard(Entry->FindPin(UEdGraphSchema_K2::PN_Then), G.Get(HostMode), Fail);
    Exec = G.Guard(Exec, G.Call(BP->SkeletonGeneratedClass, HasContext, G.Self)->GetReturnValuePin(), Fail);
    auto* PS = Entry->FindPin(TEXT("PlayerState"));
    Exec = G.Guard(Exec, G.Valid(PS), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APlayerState::StaticClass(), TEXT("IsABot"), PS)->GetReturnValuePin()), Fail);
    auto* PC = HostCast(G, G.Call(AActor::StaticClass(), TEXT("GetOwner"), PS)->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
    Exec = G.Guard(Exec, G.Valid(PC), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PC)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Call(APMPlayerControllerGame::StaticClass(), TEXT("IsInPracticeGameMode"), PC)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PS, HostRead(G, AController::StaticClass(), TEXT("PlayerState"), PC)), Fail);
    auto* Pawn = HostCast(G, G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), PC)->GetReturnValuePin(), APMCharacter::StaticClass());
    Exec = G.Guard(Exec, G.Valid(Pawn), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin()), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PS, HostRead(G, APawn::StaticClass(), TEXT("PlayerState"), Pawn)), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PC, G.Call(APawn::StaticClass(), TEXT("GetController"), Pawn)->GetReturnValuePin()), Fail);
    auto* PSPawn = G.Call(APlayerState::StaticClass(), TEXT("GetPawn"), PS); Exec = HostChain(G, Exec, PSPawn);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), Pawn, PSPawn->GetReturnValuePin()), Fail);
    auto* IsHost = G.Binary(TEXT("EqualEqual_ObjectObject"), PC, G.Get(Controller));
    auto* LocalPC = G.Call(AController::StaticClass(), TEXT("IsLocalController"), PC)->GetReturnValuePin();
    auto* LocalPS = G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin();
    auto* LocalPawn = G.Call(APawn::StaticClass(), TEXT("IsLocallyControlled"), Pawn)->GetReturnValuePin();
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_BoolBool"), IsHost, LocalPC), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_BoolBool"), IsHost, LocalPS), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_BoolBool"), IsHost, LocalPawn), Fail);
    auto* GS = G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"))->GetReturnValuePin();
    Exec = G.Guard(Exec, G.Valid(GS), Fail);
    for (auto* Object : {PS, PC, Pawn})
    {
        auto* TheirGS = G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"));
        auto* WorldPin = G.Pin(TheirGS, TEXT("WorldContextObject")); WorldPin->BreakAllPinLinks(); G.Link(Object, WorldPin);
        Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), GS, TheirGS->GetReturnValuePin()), Fail);
    }
    G.Link(Exec, G.Pin(Pass, UEdGraphSchema_K2::PN_Execute));
    if (!G.OK) return false;
    auto* Copy = CloneFunction(BP, TEXT("OSPlusDebug_RestoreFollowingEffect"), HostFollowing);
    if (!Copy) return false;
    FBuilder C{BP, Copy}; C.MakeSelf(); UEdGraph* Ignored = nullptr; auto* CopyEntry = HostEntry(BP, HostFollowing, Ignored);
    auto* TargetPS = CopyEntry->FindPin(TEXT("PlayerState"));
    auto* TargetPC = HostCast(C, C.Call(AActor::StaticClass(), TEXT("GetOwner"), TargetPS)->GetReturnValuePin(), APMPlayerControllerGame::StaticClass());
    auto* Check = C.Call(BP->SkeletonGeneratedClass, HostTarget, C.Self); C.Link(TargetPS, C.Pin(Check, TEXT("PlayerState")));
    int32 Changed = 0, PawnChanged = 0;
    const auto Nodes = Copy->Nodes;
    for (const auto& Node : Nodes)
    {
        auto* Call = Cast<UK2Node_CallFunction>(Node.Get()); if (!Call || Call == Check) continue;
        const auto Name = Call->FunctionReference.GetMemberName();
        bool Replace = Name == TEXT("IsLocalPlayer") || Name == TEXT("IsLocallyControlled");
        if (Name == TEXT("EqualEqual_ObjectObject"))
        {
            auto* A = Call->FindPin(TEXT("A")); auto* B = Call->FindPin(TEXT("B"));
            auto* Other = A && A->LinkedTo.Contains(TargetPS) ? B : (B && B->LinkedTo.Contains(TargetPS) ? A : nullptr);
            auto* Read = Other && Other->LinkedTo.Num() == 1 ? Cast<UK2Node_VariableGet>(Other->LinkedTo[0]->GetOwningNode()) : nullptr;
            auto* SelfPin = Read ? Read->FindPin(UEdGraphSchema_K2::PN_Self) : nullptr;
            auto* Config = SelfPin && SelfPin->LinkedTo.Num() == 1 ? Cast<UK2Node_VariableGet>(SelfPin->LinkedTo[0]->GetOwningNode()) : nullptr;
            Replace = Config && Config->VariableReference.GetMemberName() == TEXT("ConfiguredController");
        }
        if (Replace)
        {
            auto* Out = Call->GetReturnValuePin(); const auto Dest = Out->LinkedTo; Out->BreakAllPinLinks();
            for (auto* To : Dest) C.Link(Check->GetReturnValuePin(), To); ++Changed;
        }
        if (Name == TEXT("K2_GetPawn"))
        {
            auto* SelfPin = Call->FindPin(UEdGraphSchema_K2::PN_Self); SelfPin->BreakAllPinLinks(); C.Link(TargetPC, SelfPin); ++PawnChanged;
        }
    }
    // Only target identity changes. Renderer, authored orientation, managed
    // FollowingNiagaraComponents, lifetime, exact Strike/Volley IDs and dedupe
    // remain cloned verbatim. Lua additionally verifies current native roster,
    // ready pawn and reciprocal NetConnection ownership before this call.
    if (!C.OK || Changed != 3 || PawnChanged != 1) UE_LOG(LogTemp, Error, TEXT("Host following rewrite checks OK=%d changed=%d pawn=%d"), C.OK, Changed, PawnChanged);
    return C.OK && Changed == 3 && PawnChanged == 1;
}
bool HostFollowingContract(UBlueprint* BP)
{
    UEdGraph* Graph = nullptr; if (!HostEntry(BP, HostFollowing, Graph)) return false;
    auto* Fn = BP->GeneratedClass->FindFunctionByName(HostFollowing);
    if (!Fn || Fn->HasAnyFunctionFlags(FUNC_Net | FUNC_Native)) return false;
    int32 Target = 0, Renderer = 0, Append = 0; TSet<FString> Maps;
    for (const auto& Node : Graph->Nodes)
    {
        if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
        {
            const auto Name = Call->FunctionReference.GetMemberName();
            if (Name == HostTarget) ++Target;
            if (Name == TEXT("SpawnNiagaraSystemWithId_Implementation")) ++Renderer;
            if (Name == TEXT("Array_Add")) ++Append;
            if (Name == TEXT("EqualEqual_StrStr")) Maps.Add(Call->FindPin(TEXT("B"))->DefaultValue);
        }
    }
    if (Target != 1 || Renderer != 1 || Append != 1) return false;
    for (const auto* Level : Levels) if (!Maps.Contains(Level)) return false;
    if (!HostEntry(BP, HostTarget, Graph)) return false;
    int32 GuardsFound = 0; for (const auto& Node : Graph->Nodes) if (Cast<UK2Node_IfThenElse>(Node.Get())) ++GuardsFound;
    return GuardsFound == 22;
}

// A training bot owns its projectiles through its AI controller and PlayerState.
// Use the same admitted Party world in solo and in multiplayer. The host's
// human predicate, including its NetDriver mode requirement, stays untouched.
bool BuildBotFollowing(UBlueprint* BP, const TCHAR* BotTarget, const TCHAR* BotFollowing)
{
    UEdGraph* Graph = nullptr;
    auto* Entry = Function(BP, BotTarget, Graph, true);
    if (!Entry) return false;
    Entry->CreateUserDefinedPin(TEXT("PlayerState"), ObjectType(APMPlayerState::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder G{BP, Graph}; G.MakeSelf();
    auto* Fail = G.Result(BotTarget, false);
    auto* Pass = G.Result(BotTarget, true);
    auto* Exec = G.Guard(Entry->GetThenPin(), G.Call(BP->SkeletonGeneratedClass, HasContext, G.Self)->GetReturnValuePin(), Fail);
    auto* PS = Entry->FindPin(TEXT("PlayerState"));
    Exec = G.Guard(Exec, G.Valid(PS), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), PS)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Call(APlayerState::StaticClass(), TEXT("IsABot"), PS)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APMPlayerState::StaticClass(), TEXT("IsLocalPlayer"), PS)->GetReturnValuePin()), Fail);
    auto* AI = HostCast(G, G.Call(AActor::StaticClass(), TEXT("GetOwner"), PS)->GetReturnValuePin(), APMAIController::StaticClass());
    Exec = G.Guard(Exec, G.Valid(AI), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), AI)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PS, HostRead(G, AController::StaticClass(), TEXT("PlayerState"), AI)), Fail);
    auto* Pawn = HostCast(G, G.Call(AController::StaticClass(), TEXT("K2_GetPawn"), AI)->GetReturnValuePin(), APMCharacter::StaticClass());
    Exec = G.Guard(Exec, G.Valid(Pawn), Fail);
    Exec = G.Guard(Exec, G.Call(AActor::StaticClass(), TEXT("HasAuthority"), Pawn)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Call(APMCharacter::StaticClass(), TEXT("IsFullyInitialized"), Pawn)->GetReturnValuePin(), Fail);
    Exec = G.Guard(Exec, G.Not(G.Call(APMCharacter::StaticClass(), TEXT("IsDead"), Pawn)->GetReturnValuePin()), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), PS, HostRead(G, APawn::StaticClass(), TEXT("PlayerState"), Pawn)), Fail);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), AI, G.Call(APawn::StaticClass(), TEXT("GetController"), Pawn)->GetReturnValuePin()), Fail);
    auto* FromPS = G.Call(APlayerState::StaticClass(), TEXT("GetPawn"), PS);
    Exec = HostChain(G, Exec, FromPS);
    Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), Pawn, FromPS->GetReturnValuePin()), Fail);
    auto* GS = G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"))->GetReturnValuePin();
    Exec = G.Guard(Exec, G.Valid(GS), Fail);
    for (auto* Object : {PS, AI, Pawn})
    {
        auto* Other = G.Call(UGameplayStatics::StaticClass(), TEXT("GetGameState"));
        auto* World = G.Pin(Other, TEXT("WorldContextObject")); World->BreakAllPinLinks(); G.Link(Object, World);
        Exec = G.Guard(Exec, G.Binary(TEXT("EqualEqual_ObjectObject"), GS, Other->GetReturnValuePin()), Fail);
    }
    G.Link(Exec, G.Pin(Pass, UEdGraphSchema_K2::PN_Execute));
    if (!G.OK) return false;

    // Clone the current saved renderer so later whitelist and transient
    // component receipt migrations are included. Swap exactly two nodes.
    auto* Copy = CloneFunction(BP, HostFollowing, BotFollowing);
    if (!Copy) return false;
    FBuilder C{BP, Copy};
    int32 GuardsReplaced = 0, ControllersReplaced = 0;
    const auto Nodes = Copy->Nodes;
    for (const auto& Node : Nodes)
    {
        if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
        {
            if (Call->FunctionReference.GetMemberName() != HostTarget) continue;
            auto* Check = BP->SkeletonGeneratedClass->FindFunctionByName(BotTarget);
            if (!Check) return false;
            Call->SetFromFunction(Check);
            ++GuardsReplaced;
        }
        else if (auto* CastNode = Cast<UK2Node_DynamicCast>(Node.Get()))
        {
            if (CastNode->TargetType != APMPlayerControllerGame::StaticClass()) continue;
            auto* Source = CastNode->GetCastSourcePin();
            auto* Result = CastNode->GetCastResultPin();
            if (!Source || Source->LinkedTo.Num() != 1 || !Result || Result->LinkedTo.Num() != 1) return false;
            auto* In = Source->LinkedTo[0];
            auto* Out = Result->LinkedTo[0];
            auto* PawnCall = Cast<UK2Node_CallFunction>(Out->GetOwningNode());
            if (!PawnCall || PawnCall->FunctionReference.GetMemberName() != TEXT("K2_GetPawn")) return false;
            CastNode->DestroyNode();
            C.Link(HostCast(C, In, APMAIController::StaticClass()), Out);
            ++ControllersReplaced;
        }
    }
    return C.OK && GuardsReplaced == 1 && ControllersReplaced == 1;
}
bool HostContract(UBlueprint* BP, bool Presentation)
{
    auto* Mode = BP && BP->GeneratedClass ? FindFProperty<FBoolProperty>(BP->GeneratedClass, HostMode) : nullptr;
    auto* Fn = BP && BP->GeneratedClass ? BP->GeneratedClass->FindFunctionByName(HostAdmit) : nullptr;
    if (!Mode || !Mode->HasAllPropertyFlags(CPF_Transient) || Mode->HasAnyPropertyFlags(CPF_Net)
        || Mode->GetPropertyValue_InContainer(BP->GeneratedClass->GetDefaultObject()) || !Fn
        || Fn->HasAnyFunctionFlags(FUNC_Net | FUNC_Native) || !FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)) return false;
    for (const auto* Name : {Admit, Clear})
    {
        UEdGraph* Graph = nullptr; auto* Entry = HostEntry(BP, Name, Graph);
        auto* Exec = Entry ? Entry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
        bool FoundReset = false;
        for (int32 I = 0; I < 2 && Exec && Exec->LinkedTo.Num() == 1; ++I)
        {
            auto* Set = Cast<UK2Node_VariableSet>(Exec->LinkedTo[0]->GetOwningNode());
            if (!Set) break;
            auto* Value = Set->FindPin(HostMode);
            if (Value) { FoundReset = Value->LinkedTo.IsEmpty() && Value->DefaultValue == TEXT("false"); break; }
            Exec = Set->GetThenPin();
        }
        if (!FoundReset) return false;
    }
    if (Presentation)
    {
        auto* Remote = BP->GeneratedClass->FindFunctionByName(RemoteNameplate);
        auto* Return = Remote ? FindFProperty<FClassProperty>(Remote, UEdGraphSchema_K2::PN_ReturnValue) : nullptr;
        if (!Remote || !Return || Return->MetaClass != UObject::StaticClass()
            || Remote->HasAnyFunctionFlags(FUNC_Net | FUNC_Native)) return false;
        UEdGraph* Graph = nullptr; auto* Entry = HostEntry(BP, RemoteNameplate, Graph);
        if (!Entry) return false;
        int32 GuardsFound = 0; TSet<FString> MapsFound; TMap<FName,int32> Calls;
        for (const auto& Node : Graph->Nodes)
        {
            if (Cast<UK2Node_IfThenElse>(Node.Get())) ++GuardsFound;
            if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
            {
                ++Calls.FindOrAdd(Call->FunctionReference.GetMemberName());
                if (Call->FunctionReference.GetMemberName() == TEXT("EqualEqual_StrStr")) MapsFound.Add(Call->FindPin(TEXT("B"))->DefaultValue);
            }
        }
        if (GuardsFound != 22 || MapsFound.Num() != UE_ARRAY_COUNT(Levels) || Calls.FindRef(HasContext) != 1
            || Calls.FindRef(TEXT("IsABot")) != 1 || Calls.FindRef(TEXT("IsLocalPlayer")) != 1
            || Calls.FindRef(TEXT("IsLocalController")) != 1 || Calls.FindRef(TEXT("HasAuthority")) != 3
            || Calls.FindRef(TEXT("LoadClassAsset_Blocking")) != 1) return false;
        for (const auto* Name : Levels) if (!MapsFound.Contains(Name)) return false;
    }
    return (Presentation || HostFollowingContract(BP)) && AdmissionGuards(BP) && Guards(BP) && RuntimeReferences(BP);
}
bool HostNullControls(UBlueprint* BP, bool Presentation)
{
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!World) return false;
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn); if (!Actor) return false;
    auto* Mode = FindFProperty<FBoolProperty>(BP->GeneratedClass, HostMode);
    bool Passed = true; TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    for (const auto* Name : {HostAdmit, Admit})
    {
        Mode->SetPropertyValue_InContainer(Actor, true);
        auto* Fn = Actor->FindFunction(Name); FStructOnScope Args(Fn); Actor->ProcessEvent(Fn, Args.GetStructMemory());
        Passed &= !Mode->GetPropertyValue_InContainer(Actor)
            && !FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)->GetPropertyValue_InContainer(Args.GetStructMemory());
    }
    Mode->SetPropertyValue_InContainer(Actor, true);
    Actor->ProcessEvent(Actor->FindFunction(Clear), nullptr); Actor->ProcessEvent(Actor->FindFunction(Clear), nullptr);
    Passed &= !Mode->GetPropertyValue_InContainer(Actor);
    if (Presentation)
    {
        auto* Fn = Actor->FindFunction(RemoteNameplate); FStructOnScope Args(Fn); Actor->ProcessEvent(Fn, Args.GetStructMemory());
        Passed &= !FindFProperty<FClassProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)->GetObjectPropertyValue_InContainer(Args.GetStructMemory());
    }
    World->DestroyActor(Actor); return Passed;
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePartyPracticeHostPresentation()
{
    using namespace PartyHostPresentation;
    TArray<UBlueprint*> Targets;
    for (int32 Index = 0; Index < 2; ++Index)
    {
        auto* Source = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[Index].Source));
        auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[Index].Target));
        const auto Problem = CheckOne(Source, BP, Helpers[Index]);
        if (!Problem.IsEmpty()) return TEXT("ERROR: host extension preflight: ") + Problem;
        Targets.Add(BP);
    }
    const bool FirstExists = Targets[0]->GeneratedClass->FindFunctionByName(HostAdmit) != nullptr;
    const bool SecondExists = Targets[1]->GeneratedClass->FindFunctionByName(HostAdmit) != nullptr;
    if (FirstExists && SecondExists) return TestPartyPracticeHostPresentation();
    if (FirstExists || SecondExists) return TEXT("ERROR: partial host presentation extension; no overwrite");
    TArray<UPackage*> Packages;
    for (int32 Index = 0; Index < Targets.Num(); ++Index)
    {
        auto* BP = Targets[Index];
        if (!BuildHostAdmission(BP)) return TEXT("ERROR: host admission wiring; unsaved");
        if (Index == 0 && !BuildHostFollowing(BP)) return TEXT("ERROR: host following wiring; unsaved");
        if (Index == 1 && !BuildRemoteNameplate(BP)) return TEXT("ERROR: host nameplate wiring; unsaved");
        BP->BlueprintDescription += TEXT(" Explicit multiplayer-host admission is separate and clears on solo admission/Stop. Host-only remote-human nameplate resolver validates native controller/pawn/PlayerState identity, authority, nonbot/nonlocal predicates and twelve arena wrappers. No remote gameplay writes or client RPCs; Lua validates current world/roster.");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status == BS_Error || !HostContract(BP, Index == 1)) return FString::Printf(TEXT("ERROR: host presentation compile/contract index=%d; unsaved"), Index);
        auto* Source = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[Index].Source));
        if (!CheckOne(Source, BP, Helpers[Index]).IsEmpty()) return TEXT("ERROR: original helper semantics changed; unsaved");
        BP->MarkPackageDirty(); Packages.Add(BP->GetOutermost());
    }
    if (!UEditorLoadingAndSavingUtils::SavePackages(Packages, true)) return TEXT("ERROR: host presentation save failed");
    return TestPartyPracticeHostPresentation();
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticeHostPresentation()
{
    using namespace PartyHostPresentation;
    for (int32 Index = 0; Index < 2; ++Index)
    {
        auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[Index].Target));
        if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->GetOutermost()->IsDirty()
            || !HostContract(BP, Index == 1) || !HostNullControls(BP, Index == 1))
            return FString::Printf(TEXT("FAIL: host presentation structural/null/clear controls index=%d"), Index);
    }
    const auto Existing = TestPartyPracticePresentationHelpers();
    if (!Existing.StartsWith(TEXT("PASS"))) return Existing;
    return TEXT("PASS: separate host admission and transient mode; old admission/clear revoke host mode; null requests rejected; local Effects/native graphs and all original solo sources preserved; host-only remote-human typed nameplate resolver has 22 guards and twelve finite arena wrappers; no client RPC or gameplay writes. Saved editor controls only; two-PC presentation remains untested.");
}

namespace PartyGuestReactions
{
using namespace PartyHostPresentation;
constexpr const TCHAR* GuestMode = TEXT("OSPlusPartyGuestReactions");
constexpr const TCHAR* GuestAdmit = TEXT("OSPlusParty_AdmitGuestReactionsContext");
constexpr const TCHAR* GuestHas = TEXT("OSPlusParty_HasGuestReactionsContext");
constexpr const TCHAR* ReactionNames[] = {TEXT("BeginReactions"), TEXT("AppendReaction"), TEXT("CommitReactions"), TEXT("AbortReactions")};
FString GuestName(const TCHAR* Name) { return FString(TEXT("OSPlusParty_Guest")) + Name; }

bool InvertCallOutput(FBuilder& G, UK2Node_CallFunction* Call)
{
    auto* Output = Call->GetReturnValuePin(); if (!Output || Output->LinkedTo.IsEmpty()) return false;
    const auto Destinations = Output->LinkedTo; Output->BreakAllPinLinks();
    auto* Negative = G.Not(Output); for (auto* Target : Destinations) G.Link(Negative, Target);
    return G.OK;
}
bool BuildGuestContext(UBlueprint* BP)
{
    FEdGraphPinType Bool; Bool.PinCategory = UEdGraphSchema_K2::PC_Boolean;
    if (!FBlueprintEditorUtils::AddMemberVariable(BP, GuestMode, Bool, TEXT("false"))) return false;
    BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    for (const auto* Name : {Admit, Clear})
    {
        UEdGraph* Graph = nullptr; auto* Entry = HostEntry(BP, Name, Graph);
        auto* Exec = Entry ? Entry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
        if (!Exec || Exec->LinkedTo.Num() != 1) return false;
        auto* Next = Exec->LinkedTo[0]; Exec->BreakAllPinLinks(); FBuilder G{BP, Graph};
        G.Link(G.Set(Exec, GuestMode), Next); if (!G.OK) return false;
    }
    auto* CheckGraph = CloneFunction(BP, HasContext, GuestHas); if (!CheckGraph) return false;
    FBuilder Check{BP, CheckGraph}; Check.MakeSelf();
    UK2Node_FunctionResult* Fail = nullptr; UK2Node_FunctionEntry* Entry = nullptr;
    const auto OriginalNodes = CheckGraph->Nodes;
    for (const auto& Node : OriginalNodes)
    {
        if (auto* E = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = E;
        if (auto* R = Cast<UK2Node_FunctionResult>(Node.Get()))
            if (R->FindPin(UEdGraphSchema_K2::PN_ReturnValue)->DefaultValue == TEXT("false")) Fail = R;
        if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
            if (Call->FunctionReference.GetMemberName() == TEXT("IsServer") || Call->FunctionReference.GetMemberName() == TEXT("HasAuthority"))
                if (!InvertCallOutput(Check, Call)) return false;
    }
    auto* Exec = Entry ? Entry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
    if (!Exec || Exec->LinkedTo.Num() != 1 || !Fail) return false;
    auto* Next = Exec->LinkedTo[0]; Exec->BreakAllPinLinks();
    Check.Link(Check.Guard(Exec, Check.Get(GuestMode), Fail), Next);
    UEdGraph* AdmitGraph = nullptr; auto* AdmitEntry = Function(BP, GuestAdmit, AdmitGraph);
    AdmitEntry->CreateUserDefinedPin(TEXT("Controller"), ObjectType(APMPlayerControllerGame::StaticClass()), EGPD_Output);
    AdmitEntry->CreateUserDefinedPin(TEXT("AdmittedNetDriver"), ObjectType(UNetDriver::StaticClass()), EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder G{BP, AdmitGraph}; G.MakeSelf(); auto* Result = G.Result(GuestAdmit, false);
    Exec = G.Set(AdmitEntry->FindPin(UEdGraphSchema_K2::PN_Then), HostMode);
    Exec = G.Set(Exec, Controller, AdmitEntry->FindPin(TEXT("Controller")));
    Exec = G.Set(Exec, Driver, AdmitEntry->FindPin(TEXT("AdmittedNetDriver")));
    auto* Set = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0), AdmitGraph, GuestMode, BP->SkeletonGeneratedClass);
    G.Link(Exec, Set->GetExecPin()); Set->FindPin(GuestMode)->DefaultValue = TEXT("true"); Exec = Set->GetThenPin();
    auto* Allowed = G.Call(BP->SkeletonGeneratedClass, GuestHas, G.Self);
    Exec = G.Set(Exec, GuestMode, Allowed->GetReturnValuePin());
    G.Link(Exec, G.Pin(Result, UEdGraphSchema_K2::PN_Execute));
    G.Link(G.Get(GuestMode), G.Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    return G.OK && Check.OK;
}
bool BuildGuestTransactions(UBlueprint* BP)
{
    for (const auto* SourceName : ReactionNames)
    {
        const auto Name = GuestName(SourceName); auto* Graph = CloneFunction(BP, SourceName, *Name);
        if (!Graph) return false;
        FBuilder G{BP, Graph}; G.MakeSelf(); const auto OriginalNodes = Graph->Nodes;
        int32 Authorities = 0, Contexts = 0, Servers = 0;
        for (const auto& Node : OriginalNodes)
        {
            auto* Call = Cast<UK2Node_CallFunction>(Node.Get()); if (!Call) continue;
            const auto FunctionName = Call->FunctionReference.GetMemberName();
            if (FunctionName == TEXT("HasAuthority")) { if (!InvertCallOutput(G, Call)) return false; ++Authorities; }
            if (FunctionName == HasContext || FunctionName == TEXT("IsServer"))
            {
                auto* Output = Call->GetReturnValuePin(); const auto Destinations = Output->LinkedTo;
                Output->BreakAllPinLinks(); auto* Guest = G.Call(BP->SkeletonGeneratedClass, GuestHas, G.Self);
                for (auto* Target : Destinations) G.Link(Guest->GetReturnValuePin(), Target);
                if (FunctionName == HasContext) ++Contexts; else ++Servers;
            }
        }
        const bool Abort = FString(SourceName) == TEXT("AbortReactions");
        if (!G.OK || (!Abort && (Authorities != 3 || Contexts != 1 || Servers != 1))) return false;
    }
    return true;
}
bool GuestContract(UBlueprint* BP)
{
    auto* Mode = BP && BP->GeneratedClass ? FindFProperty<FBoolProperty>(BP->GeneratedClass, GuestMode) : nullptr;
    if (!Mode || !Mode->HasAllPropertyFlags(CPF_Transient) || Mode->HasAnyPropertyFlags(CPF_Net)
        || Mode->GetPropertyValue_InContainer(BP->GeneratedClass->GetDefaultObject())) return false;
    for (const auto* Name : {GuestAdmit, GuestHas})
    {
        auto* Fn = BP->GeneratedClass->FindFunctionByName(Name);
        if (!Fn || Fn->HasAnyFunctionFlags(FUNC_Net | FUNC_Native)
            || !FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)) return false;
    }
    for (const auto* SourceName : ReactionNames)
    {
        UEdGraph* Graph = nullptr; const auto Name = GuestName(SourceName);
        if (!HostEntry(BP, *Name, Graph)) return false;
        auto* Fn = BP->GeneratedClass->FindFunctionByName(*Name);
        if (!Fn || Fn->HasAnyFunctionFlags(FUNC_Net | FUNC_Native)) return false;
        int32 AuthorityChecks = 0, LocalContext = 0, Commits = 0;
        for (const auto& Node : Graph->Nodes)
        {
            if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
            {
                if (Call->FunctionReference.GetMemberName() == TEXT("HasAuthority"))
                {
                    auto* Out = Call->GetReturnValuePin();
                    auto* Not = Out && Out->LinkedTo.Num() == 1 ? Cast<UK2Node_CallFunction>(Out->LinkedTo[0]->GetOwningNode()) : nullptr;
                    if (!Not || Not->FunctionReference.GetMemberName() != TEXT("Not_PreBool")) return false;
                    ++AuthorityChecks;
                }
                if (Call->FunctionReference.GetMemberName() == GuestHas) ++LocalContext;
                if (Call->FunctionReference.GetMemberName() == TEXT("OnOwnerOnlyRep_EquippedReactions")) ++Commits;
                auto* Target = Call->GetTargetFunction(); if (Target && Target->HasAnyFunctionFlags(FUNC_Net)) return false;
            }
            if (auto* Set = Cast<UK2Node_VariableSet>(Node.Get()))
            {
                const FString Field = Set->VariableReference.GetMemberName().ToString();
                if (!Field.StartsWith(TEXT("Reactions")) && Field != TEXT("EquippedReactions")) return false;
            }
        }
        const bool Abort = FString(SourceName) == TEXT("AbortReactions");
        if ((!Abort && (AuthorityChecks != 3 || LocalContext != 2))
            || Commits != (FString(SourceName) == TEXT("CommitReactions") ? 1 : 0)) return false;
    }
    return RuntimeReferences(BP);
}
bool GuestNullControls(UBlueprint* BP)
{
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr; if (!World) return false;
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Actor = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn); if (!Actor) return false;
    bool Passed = true; TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    auto* Mode = FindFProperty<FBoolProperty>(BP->GeneratedClass, GuestMode);
    for (const auto* Name : {GuestAdmit, Admit, HostAdmit})
    {
        Mode->SetPropertyValue_InContainer(Actor, true);
        auto* Fn = Actor->FindFunction(Name); FStructOnScope Args(Fn); Actor->ProcessEvent(Fn, Args.GetStructMemory());
        Passed &= !Mode->GetPropertyValue_InContainer(Actor)
            && !FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)->GetPropertyValue_InContainer(Args.GetStructMemory());
    }
    for (const auto* Name : {TEXT("BeginReactions"), TEXT("AppendReaction"), TEXT("CommitReactions")})
    {
        auto* Fn = Actor->FindFunction(*GuestName(Name)); FStructOnScope Args(Fn); Actor->ProcessEvent(Fn, Args.GetStructMemory());
        Passed &= !FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue)->GetPropertyValue_InContainer(Args.GetStructMemory());
    }
    Mode->SetPropertyValue_InContainer(Actor, true); Actor->ProcessEvent(Actor->FindFunction(Clear), nullptr);
    Passed &= !Mode->GetPropertyValue_InContainer(Actor);
    World->DestroyActor(Actor); return Passed;
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePartyPracticeGuestReactions()
{
    using namespace PartyGuestReactions;
    auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[1].Target));
    if (!BP || !BP->GeneratedClass || !HostContract(BP, true)) return TEXT("ERROR: guest reactions require saved host presentation extension");
    if (BP->GeneratedClass->FindFunctionByName(GuestAdmit)) return TestPartyPracticeGuestReactions();
    if (!BuildGuestContext(BP) || !BuildGuestTransactions(BP)) return TEXT("ERROR: guest reaction graph wiring; unsaved");
    BP->BlueprintDescription += TEXT(" Dedicated guest reaction display transaction: explicit current local nonauthority owner admission, native client checks, typed locally equipped reaction IDs + native RepNotify only. Native ShowReaction asset RPC and server cooldown validation stay unchanged; no authority/replication flags are modified.");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error || !GuestContract(BP) || !HostContract(BP, true)) return TEXT("ERROR: guest reaction compile/contract; unsaved");
    BP->MarkPackageDirty(); if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: guest reaction save failed");
    return TestPartyPracticeGuestReactions();
}
FString UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticeGuestReactions()
{
    using namespace PartyGuestReactions;
    auto* BP = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[1].Target));
    if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || BP->GetOutermost()->IsDirty()
        || !GuestContract(BP) || !GuestNullControls(BP)) return TEXT("FAIL: guest reaction field/graph/null/clear controls");
    const auto Host = TestPartyPracticeHostPresentation(); if (!Host.StartsWith(TEXT("PASS"))) return Host;
    return TEXT("PASS: separate guest context/typed Begin/Append/Commit/Abort; three native nonauthority checks per transaction, local ownership and twelve-wrapper guards preserved; only local EquippedReactions and native display RepNotify; no RPC or role/replication writes; null/absent context rejected and all admission modes clear correctly. Saved editor controls only; live guest emotes require acceptance.");
}

namespace PartyLocalEnergy
{
using namespace PartyHostPresentation;
constexpr const TCHAR* Mode = TEXT("OSPlusPartyGuestEnergy");
constexpr const TCHAR* GuestHas = TEXT("OSPlusParty_HasGuestEnergyContext");
constexpr const TCHAR* GuestAdmit = TEXT("OSPlusParty_AdmitGuestEnergyContext");
bool NormalizeGuestEntry(UBlueprint* BP)
{
    UEdGraph* Graph = nullptr; auto* Entry = HostEntry(BP, GuestHas, Graph);
    UEdGraph* HostGraph = nullptr;
    if (!Entry || !Graph || !HostEntry(BP, HasContext, HostGraph)) return false;
    int32 EntryCount = 0;
    for (const auto& Node : Graph->Nodes) if (Cast<UK2Node_FunctionEntry>(Node.Get())) ++EntryCount;
    const FName Ref = Entry->FunctionReference.GetMemberName();
    const FName Generated = Entry->CustomGeneratedFunctionName;
    if (EntryCount != 1 || (Ref != GuestHas && Ref != HasContext)
        || (!Generated.IsNone() && Generated != GuestHas && Generated != HasContext)) return false;
    // Repair only the inspected copied-function naming metadata. No admission
    // branch, call, signature, or connected pin changes are involved.
    if (!Graph->GraphGuid.IsValid() || Graph->GraphGuid == HostGraph->GraphGuid) Graph->GraphGuid = FGuid::NewGuid();
    Entry->FunctionReference = FMemberReference();
    Entry->FunctionReference.SetSelfMember(GuestHas);
    Entry->CustomGeneratedFunctionName = GuestHas;
    for (const auto& Node : Graph->Nodes) if (auto* Result = Cast<UK2Node_FunctionResult>(Node.Get()))
    {
        const FName Name = Result->FunctionReference.GetMemberName();
        if (Name != HasContext && Name != GuestHas) return false;
        Result->FunctionReference = FMemberReference();
        Result->FunctionReference.SetSelfMember(GuestHas);
    }
    return true;
}
bool Build(UBlueprint* BP)
{
    FEdGraphPinType Bool; Bool.PinCategory=UEdGraphSchema_K2::PC_Boolean;
    if (!FBlueprintEditorUtils::AddMemberVariable(BP, Mode, Bool, TEXT("false"))) return false;
    BP->NewVariables.Last().PropertyFlags|=CPF_Transient;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    for (const auto* Name : {Admit, Clear})
    {
        UEdGraph* Graph=nullptr; auto* Entry=HostEntry(BP,Name,Graph);
        auto* Exec=Entry ? Entry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
        if (!Exec || Exec->LinkedTo.Num()!=1) return false;
        auto* Next=Exec->LinkedTo[0]; Exec->BreakAllPinLinks(); FBuilder G{BP,Graph};
        G.Link(G.Set(Exec,Mode),Next); if (!G.OK) return false;
    }
    auto* CheckGraph=CloneFunction(BP,HasContext,GuestHas); if (!CheckGraph) return false;
    FBuilder Check{BP,CheckGraph}; Check.MakeSelf(); UK2Node_FunctionResult* Fail=nullptr;
    UK2Node_FunctionEntry* CheckEntry=nullptr; const auto Original=CheckGraph->Nodes;
    for (const auto& Node : Original)
    {
        if (auto* E=Cast<UK2Node_FunctionEntry>(Node.Get())) CheckEntry=E;
        if (auto* R=Cast<UK2Node_FunctionResult>(Node.Get()))
            if (R->FindPin(UEdGraphSchema_K2::PN_ReturnValue)->DefaultValue==TEXT("false")) Fail=R;
        if (auto* C=Cast<UK2Node_CallFunction>(Node.Get()))
            if (C->FunctionReference.GetMemberName()==TEXT("IsServer") || C->FunctionReference.GetMemberName()==TEXT("HasAuthority"))
                if (!PartyGuestReactions::InvertCallOutput(Check,C)) return false;
    }
    auto* Exec=CheckEntry ? CheckEntry->FindPin(UEdGraphSchema_K2::PN_Then) : nullptr;
    if (!Exec || Exec->LinkedTo.Num()!=1 || !Fail) return false;
    auto* Next=Exec->LinkedTo[0]; Exec->BreakAllPinLinks();
    Check.Link(Check.Guard(Exec,Check.Get(Mode),Fail),Next);
    UEdGraph* Graph=nullptr; auto* Entry=Function(BP,GuestAdmit,Graph);
    Entry->CreateUserDefinedPin(TEXT("Controller"),ObjectType(APMPlayerControllerGame::StaticClass()),EGPD_Output);
    Entry->CreateUserDefinedPin(TEXT("AdmittedNetDriver"),ObjectType(UNetDriver::StaticClass()),EGPD_Output);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FBuilder G{BP,Graph}; G.MakeSelf(); auto* Result=G.Result(GuestAdmit,false);
    Exec=G.Set(Entry->FindPin(UEdGraphSchema_K2::PN_Then),Controller,Entry->FindPin(TEXT("Controller")));
    Exec=G.Set(Exec,Driver,Entry->FindPin(TEXT("AdmittedNetDriver")));
    auto* Set=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),Graph,Mode,BP->SkeletonGeneratedClass);
    G.Link(Exec,Set->GetExecPin()); Set->FindPin(Mode)->DefaultValue=TEXT("true"); Exec=Set->GetThenPin();
    auto* Allowed=G.Call(BP->SkeletonGeneratedClass,GuestHas,G.Self);
    Exec=G.Set(Exec,Mode,Allowed->GetReturnValuePin());
    G.Link(Exec,G.Pin(Result,UEdGraphSchema_K2::PN_Execute)); G.Link(G.Get(Mode),G.Pin(Result,UEdGraphSchema_K2::PN_ReturnValue));
    if (!G.OK || !Check.OK) return false;
    int32 Authorities=0,Contexts=0;
    for (auto* Body : Graphs(BP))
    {
        if (Body->GetName().StartsWith(TEXT("OSPlusParty_"))) continue;
        const auto Nodes=Body->Nodes; FBuilder B{BP,Body}; B.MakeSelf();
        for (const auto& Node : Nodes)
        {
            auto* Call=Cast<UK2Node_CallFunction>(Node.Get()); if (!Call) continue;
            auto* Output=Call->GetReturnValuePin(); const auto Name=Call->FunctionReference.GetMemberName();
            if (Name==TEXT("IsServer"))
            {
                auto* And=Output && Output->LinkedTo.Num()==1 ? Cast<UK2Node_CallFunction>(Output->LinkedTo[0]->GetOwningNode()) : nullptr;
                if (!And || And->FunctionReference.GetMemberName()!=TEXT("BooleanAND")) return false;
                Output=And->GetReturnValuePin(); ++Contexts;
            }
            else if (Name==TEXT("HasAuthority")) ++Authorities;
            else continue;
            if (!Output || Output->LinkedTo.Num()!=1) return false;
            auto* Target=Output->LinkedTo[0]; Output->BreakAllPinLinks();
            auto* Guest=B.Call(BP->SkeletonGeneratedClass,GuestHas,B.Self);
            B.Link(B.Binary(TEXT("BooleanOR"),Output,Guest->GetReturnValuePin()),Target);
        }
        if (!B.OK) return false;
    }
    return Authorities==6 && Contexts==3;
}
bool Wrapped(UEdGraphPin* Output)
{
    auto* Or=Output && Output->LinkedTo.Num()==1 ? Cast<UK2Node_CallFunction>(Output->LinkedTo[0]->GetOwningNode()) : nullptr;
    if (!Or || Or->FunctionReference.GetMemberName()!=TEXT("BooleanOR") || Or->FindPin(TEXT("A"))->LinkedTo.Num()!=1
        || Or->FindPin(TEXT("A"))->LinkedTo[0]!=Output) return false;
    auto* B=Or->FindPin(TEXT("B")); auto* Guest=B && B->LinkedTo.Num()==1 ? Cast<UK2Node_CallFunction>(B->LinkedTo[0]->GetOwningNode()) : nullptr;
    return Guest && Guest->FunctionReference.GetMemberName()==GuestHas && Or->GetReturnValuePin()->LinkedTo.Num()==1;
}
bool Contract(UBlueprint* BP)
{
    auto* Flag=FindFProperty<FBoolProperty>(BP->GeneratedClass,Mode);
    if (!Flag || !Flag->HasAllPropertyFlags(CPF_Transient) || Flag->HasAnyPropertyFlags(CPF_Net)
        || Flag->GetPropertyValue_InContainer(BP->GeneratedClass->GetDefaultObject())) return false;
    UEdGraph* CheckGraph=nullptr; auto* CheckEntry=HostEntry(BP,GuestHas,CheckGraph);
    if (!CheckEntry || CheckEntry->FunctionReference.GetMemberName()!=GuestHas
        || (!CheckEntry->CustomGeneratedFunctionName.IsNone() && CheckEntry->CustomGeneratedFunctionName!=GuestHas)) return false;
    UEdGraph* HostGraph=nullptr;
    if (!HostEntry(BP,HasContext,HostGraph) || !CheckGraph->GraphGuid.IsValid() || CheckGraph->GraphGuid==HostGraph->GraphGuid) return false;
    int32 Negated=0,Authority=0,Context=0;
    for (const auto& Node : CheckGraph->Nodes) if (auto* Call=Cast<UK2Node_CallFunction>(Node.Get()))
    {
        const auto Name=Call->FunctionReference.GetMemberName(); if (Name!=TEXT("IsServer") && Name!=TEXT("HasAuthority")) continue;
        auto* O=Call->GetReturnValuePin(); auto* Not=O && O->LinkedTo.Num()==1 ? Cast<UK2Node_CallFunction>(O->LinkedTo[0]->GetOwningNode()) : nullptr;
        if (!Not || Not->FunctionReference.GetMemberName()!=TEXT("Not_PreBool")) return false;
        ++Negated;
    }
    for (auto* Graph : Graphs(BP))
    {
        if (Graph->GetName().StartsWith(TEXT("OSPlusParty_"))) continue;
        for (const auto& Node : Graph->Nodes) if (auto* Call=Cast<UK2Node_CallFunction>(Node.Get()))
        {
            const auto Name=Call->FunctionReference.GetMemberName(); auto* O=Call->GetReturnValuePin();
            if (Name==TEXT("HasAuthority")) { if (!Wrapped(O)) return false; ++Authority; }
            if (Name==TEXT("IsServer"))
            {
                auto* And=O && O->LinkedTo.Num()==1 ? Cast<UK2Node_CallFunction>(O->LinkedTo[0]->GetOwningNode()) : nullptr;
                if (!And || And->FunctionReference.GetMemberName()!=TEXT("BooleanAND") || !Wrapped(And->GetReturnValuePin())) return false;
                ++Context;
            }
        }
    }
    return Negated==2 && Authority==6 && Context==3 && RuntimeReferences(BP);
}
bool NullControls(UBlueprint* BP)
{
    auto* World=GEditor ? GEditor->GetEditorWorldContext().World() : nullptr; if (!World) return false;
    FActorSpawnParameters Spawn; Spawn.ObjectFlags|=RF_Transient;
    auto* Actor=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn); if (!Actor) return false;
    TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor,true); bool Passed=true;
    auto* Flag=FindFProperty<FBoolProperty>(BP->GeneratedClass,Mode);
    for (const auto* Name : {GuestAdmit,Admit})
    {
        Flag->SetPropertyValue_InContainer(Actor,true); auto* Fn=Actor->FindFunction(Name);
        FStructOnScope Params(Fn); Actor->ProcessEvent(Fn,Params.GetStructMemory());
        Passed &= !Flag->GetPropertyValue_InContainer(Actor)
            && !FindFProperty<FBoolProperty>(Fn,UEdGraphSchema_K2::PN_ReturnValue)->GetPropertyValue_InContainer(Params.GetStructMemory());
    }
    Flag->SetPropertyValue_InContainer(Actor,true); Actor->ProcessEvent(Actor->FindFunction(Clear),nullptr);
    Passed &= !Flag->GetPropertyValue_InContainer(Actor); World->DestroyActor(Actor); return Passed;
}
}
FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePartyPracticeLocalEnergy()
{
    using namespace PartyLocalEnergy;
    auto* BP=LoadObject<UBlueprint>(nullptr,*PartyHelperObjectPath(Helpers[2].Target));
    if (!BP || !BP->GeneratedClass) return TEXT("ERROR: local energy requires the saved party energy helper");
    if (BP->GeneratedClass->FindFunctionByName(GuestAdmit)) return TestPartyPracticeLocalEnergy();
    if (!Build(BP)) return TEXT("ERROR: local energy admission wiring; unsaved");
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP); FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status==BS_Error || !Contract(BP)) return TEXT("ERROR: local energy compile/contract; unsaved");
    BP->BlueprintDescription+=TEXT(" Local-player energy filter supports admitted listen host or guest. Guest receipt verifies local client controller; existing exact widget/PlayerState ownership, equal-value filtering and original delegate restoration remain. No gameplay/replication/remote-widget writes.");
    BP->MarkPackageDirty(); if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()},true)) return TEXT("ERROR: local energy save failed");
    return TestPartyPracticeLocalEnergy();
}
FString UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticeLocalEnergy()
{
    using namespace PartyLocalEnergy;
    auto* BP=LoadObject<UBlueprint>(nullptr,*PartyHelperObjectPath(Helpers[2].Target));
    if (!BP || !BP->GeneratedClass || BP->Status==BS_Error || BP->GetOutermost()->IsDirty()
        || !Contract(BP) || !NullControls(BP)) return TEXT("FAIL: local energy guest admission/connected guards/null/clear controls");
    auto* Source=LoadObject<UBlueprint>(nullptr,*PartyHelperObjectPath(Helpers[2].Source));
    const auto Error=CheckOne(Source,BP,Helpers[2]); if (!Error.IsEmpty()) return TEXT("FAIL: local energy ")+Error;
    return TEXT("PASS: local energy guest receipt uses native client/nonauthority/local-controller ownership; exactly six authority and three context guards admit only that receipt; all twelve arena wrappers and original binding/filter/forward/restore graphs preserved; null admission and clear revoke receipt. Native delegate synthetic controls and live two-client sound acceptance remain separate checks.");
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePartyPracticeEnergyRetirement()
{
    using namespace PartyPresentation;
    auto* Source = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[2].Source));
    auto* Party = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[2].Target));
    if (!Source || !Party || !Source->GeneratedClass || !Party->GeneratedClass
        || Source->Status == BS_Error || Party->Status == BS_Error
        || Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty())
        return TEXT("ERROR: retirement requires clean, compiled source and party energy helpers");
    const bool SourceHas = Source->GeneratedClass->FindFunctionByName(TEXT("OSPlusDebug_RetireEnergy")) != nullptr;
    const bool PartyHas = Party->GeneratedClass->FindFunctionByName(TEXT("OSPlusDebug_RetireEnergy")) != nullptr;
    if (SourceHas && PartyHas) return TestPartyPracticeEnergyRetirement();
    if (SourceHas || PartyHas) return TEXT("ERROR: partial energy retirement upgrade; inspect both assets before retrying");
    const FString Before = CheckOne(Source, Party, Helpers[2]);
    if (!Before.IsEmpty()) return TEXT("ERROR: energy retirement baseline: ") + Before;
    // Normalize before BuildRetirement's structural regeneration can compile a
    // stale clone override as a second HasPresentationContext function.
    if (!PartyLocalEnergy::NormalizeGuestEntry(Party))
        return TEXT("ERROR: energy retirement guest function naming metadata differs from the inspected clone");
    for (auto* BP : {Source, Party})
    {
        if (!PracticeEnergy::BuildRetirement(BP)) return TEXT("ERROR: retirement wiring; inspect unsaved assets");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
        FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status == BS_Error || !PracticeEnergy::RetirementContract(BP))
            return TEXT("ERROR: retirement compile/contract; inspect unsaved assets");
        const FString Control = PracticeEnergy::TestSavedRetirement(BP);
        if (!Control.StartsWith(TEXT("PASS"))) return Control;
        BP->BlueprintDescription += TEXT(" Explicit nameplate retirement removes captured outgoing-widget and helper energy listeners without restoring the outgoing widget. Normal Stop retains its captured-original restoration. Lua must prove a different current widget before retirement.");
        BP->MarkPackageDirty();
    }
    // The identical additive source graph is present in the copied helper;
    // every preexisting source graph and its allowed admission differences stay.
    if (!Preserved(Source, Party) || !RuntimeReferences(Party))
        return TEXT("ERROR: retirement source preservation/runtime references; unsaved");
    if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()}, true))
        return TEXT("ERROR: retirement source save failed");
    const FString SourceHash = DiskHash(Helpers[2].Source);
    if (SourceHash.IsEmpty()) return TEXT("ERROR: retirement saved source fingerprint unavailable");
    Party->GetOutermost()->GetMetaData()->SetValue(Party, SourceHashKey, *SourceHash);
    Party->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()}, true))
        return TEXT("ERROR: retirement party save failed");
    return TestPartyPracticeEnergyRetirement();
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticeEnergyRetirement()
{
    using namespace PartyPresentation;
    auto* Source = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[2].Source));
    auto* Party = LoadObject<UBlueprint>(nullptr, *PartyHelperObjectPath(Helpers[2].Target));
    if (!Source || !Party || Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty())
        return TEXT("FAIL: saved energy retirement assets unavailable or dirty");
    const FString Invariants = CheckOne(Source, Party, Helpers[2]);
    if (!Invariants.IsEmpty()) return TEXT("FAIL: energy retirement source contract: ") + Invariants;
    const FString Solo = PracticeEnergy::TestSavedRetirement(Source);
    const FString Multi = PracticeEnergy::TestSavedRetirement(Party);
    if (!Solo.StartsWith(TEXT("PASS")) || !Multi.StartsWith(TEXT("PASS"))) return Solo + TEXT("\n") + Multi;
    return TEXT("PASS: original and party energy helpers; ") + Solo + TEXT("\n") + Multi;
}
