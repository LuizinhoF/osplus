#include "PracticePresentationSchema.h"

namespace PartyHostPresentation
{
UEdGraph* CloneFunction(UBlueprint*, const TCHAR*, const TCHAR*);
bool BuildBotFollowing(UBlueprint*, const TCHAR*, const TCHAR*);
bool HostFollowingContract(UBlueprint*);
}

namespace PracticeBotFollowing
{
using namespace PracticeEffectsDubu;
constexpr const TCHAR* Target = TEXT("OSPlusParty_HasBotEffectTarget");
constexpr const TCHAR* Restore = TEXT("OSPlusParty_RestoreBotFollowingEffect");
struct FVariant { const TCHAR* Human; const TCHAR* Bot; const TCHAR* Succeeded; };
constexpr FVariant Variants[] = {
    {HostFollowing, Restore, TEXT("LastSucceeded")},
    {PracticeProjectileCosmetics::BindName, TEXT("OSPlus_BindBotAtlasHaloDestroyed"), PracticeProjectileCosmetics::Bound},
    {PracticeProjectileMaterials::FunctionName, TEXT("OSPlus_SetBotProjectileTeamColor"), PracticeProjectileMaterials::Success},
    {PracticeVyceTargeting::Name, TEXT("OSPlus_RestoreBotVyceTargeting"), PracticeVyceTargeting::Succeeded}
};

// An individual bot's stale actor, missing skin template or invalid scale
// cannot retire the shared renderer. Keep the failure receipt and exit before
// any append. Admission failures and post-spawn ownership/array faults still
// disarm the bridge to avoid accumulating unmanaged components.
bool BotGuardExits(UBlueprint* BP, bool Rewrite)
{
    UEdGraph* Graph = nullptr;
    for (const auto& Candidate : BP->FunctionGraphs)
        if (Candidate && Candidate->GetFName() == Restore) Graph = Candidate.Get();
    if (!Graph) return false;
    TSet<int32> Local, Shared;
    const auto Nodes = Graph->Nodes;
    for (const auto& Node : Nodes)
    {
        auto* Set = Cast<UK2Node_VariableSet>(Node.Get());
        if (!Set || Set->VariableReference.GetMemberName() != TEXT("LastResult")) continue;
        auto* Value = Set->FindPin(TEXT("LastResult"));
        if (!Value || !Value->LinkedTo.IsEmpty()) return false;
        const int32 Code = FCString::Atoi(*Value->DefaultValue);
        if (Code < 20 || Code == 70) continue;
        auto* Exit = Set->GetThenPin();
        if (!Exit || Exit->LinkedTo.Num() != 1) return false;
        auto* Next = Exit->LinkedTo[0]->GetOwningNode();
        auto* Disarm = Cast<UK2Node_VariableSet>(Next);
        const bool Individual = (Code >= 30 && Code <= 47) || Code == 49
            || (Code >= 55 && Code <= 64) || Code == 66 || Code == 71;
        if (!Rewrite && Individual)
        {
            if (!Cast<UK2Node_FunctionResult>(Next)) return false;
            Local.Add(Code);
            continue;
        }
        if (!Disarm || Disarm->VariableReference.GetMemberName() != TEXT("EffectsActive")
            || Disarm->GetExecPin()->LinkedTo.Num() != 1 || Disarm->GetThenPin()->LinkedTo.Num() != 1) return false;
        auto* Active = Disarm->FindPin(TEXT("EffectsActive"));
        auto* Return = Disarm->GetThenPin()->LinkedTo[0];
        if (!Active || !Active->LinkedTo.IsEmpty() || Active->DefaultValue.ToBool()
            || !Cast<UK2Node_FunctionResult>(Return->GetOwningNode())) return false;
        if (!Individual) { Shared.Add(Code); continue; }
        Disarm->DestroyNode();
        if (!GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(Exit, Return)) return false;
        Local.Add(Code);
    }
    return Local.Num() == 31 && Shared.Contains(22) && Shared.Contains(50)
        && Shared.Contains(72) && Shared.Contains(86);
}

// Keep the saved paths, native material arrays, delegate and receipt fields.
// Replace only the human-only predicate with the bot ownership check.
bool CloneCosmetic(UBlueprint* BP, const FVariant& Variant)
{
    auto* Graph = PartyHostPresentation::CloneFunction(BP, Variant.Human, Variant.Bot);
    if (!Graph) return false;
    Builder G{BP, Graph}; G.Self = G.Node<UK2Node_Self>()->FindPin(UEdGraphSchema_K2::PN_Self);
    UK2Node_FunctionEntry* Entry = nullptr;
    UK2Node_CallFunction* IsBot = nullptr;
    for (const auto& Node : Graph->Nodes)
    {
        if (auto* E = Cast<UK2Node_FunctionEntry>(Node.Get())) Entry = E;
        auto* Call = Cast<UK2Node_CallFunction>(Node.Get());
        if (Call && Call->FunctionReference.GetMemberName() == TEXT("IsABot"))
        {
            if (IsBot) return false;
            IsBot = Call;
        }
    }
    if (!Entry || !IsBot) return false;
    // Local variables are scoped by function name. Cloned material loops
    // must never refer back to the source graph's stack frame.
    for (auto& Local : Entry->LocalVariables)
    {
        Local.VarGuid = FGuid::NewGuid();
        for (const auto& Node : Graph->Nodes)
        {
            auto* Var = Cast<UK2Node_Variable>(Node.Get());
            if (Var && Var->VariableReference.GetMemberScopeName() == Variant.Human
                && Var->VariableReference.GetMemberName() == Local.VarName)
                Var->VariableReference.SetLocalMember(Local.VarName, Graph->GetName(), Local.VarGuid);
        }
    }
    auto* PS = Entry->FindPin(TEXT("PlayerState"));
    auto* In = IsBot->FindPin(UEdGraphSchema_K2::PN_Self);
    auto* Out = IsBot->GetReturnValuePin();
    if (!PS || !In || !In->LinkedTo.Contains(PS) || !Out || Out->LinkedTo.Num() != 1) return false;
    auto* Not = Cast<UK2Node_CallFunction>(Out->LinkedTo[0]->GetOwningNode());
    if (!Not || Not->FunctionReference.GetMemberName() != TEXT("Not_PreBool")
        || Not->GetReturnValuePin()->LinkedTo.Num() != 1) return false;
    auto* Condition = Not->GetReturnValuePin()->LinkedTo[0];
    if (!Cast<UK2Node_IfThenElse>(Condition->GetOwningNode())) return false;
    Not->DestroyNode(); IsBot->DestroyNode();
    auto* Check = G.Call(BP->SkeletonGeneratedClass, Target, G.Self);
    G.Link(PS, G.Pin(Check, TEXT("PlayerState")));
    G.Link(Check->GetReturnValuePin(), Condition);
    return G.OK;
}

bool VariantContract(UBlueprint* BP, const FVariant& Variant)
{
    auto* Human = BP->GeneratedClass->FindFunctionByName(Variant.Human);
    auto* Bot = BP->GeneratedClass->FindFunctionByName(Variant.Bot);
    if (!Human || !Bot || Human == Bot || Bot->HasAnyFunctionFlags(FUNC_Net | FUNC_Native)
        || !Human->IsSignatureCompatibleWith(Bot)) return false;
    UEdGraph* Graph = nullptr;
    for (const auto& Candidate : BP->FunctionGraphs)
        if (Candidate && Candidate->GetFName() == Variant.Bot) Graph = Candidate.Get();
    if (!Graph) return false;
    int32 Checks = 0, AICasts = 0, Renders = 0, Appends = 0;
    for (const auto& Node : Graph->Nodes)
    {
        auto* Var = Cast<UK2Node_Variable>(Node.Get());
        if (Var && Var->VariableReference.GetMemberScopeName() == Variant.Human) return false;
        if (auto* CastNode = Cast<UK2Node_DynamicCast>(Node.Get()))
        {
            if (CastNode->TargetType == APMPlayerControllerGame::StaticClass()) return false;
            if (CastNode->TargetType == APMAIController::StaticClass()) ++AICasts;
        }
        if (auto* Call = Cast<UK2Node_CallFunction>(Node.Get()))
        {
            auto Name = Call->FunctionReference.GetMemberName();
            if (Name == TEXT("IsABot") || Name == TEXT("OSPlusParty_HasHumanEffectTarget")) return false;
            if (Name == Target)
            {
                if (!Call->GetReturnValuePin() || Call->GetReturnValuePin()->LinkedTo.IsEmpty()) return false;
                ++Checks;
            }
            if (Name == TEXT("SpawnNiagaraSystemWithId_Implementation")) ++Renders;
            if (Name == TEXT("Array_Add")) ++Appends;
        }
    }
    if (Checks != 1) return false;
    return Variant.Bot != Restore || (AICasts == 1 && Renders == 1 && Appends == 1);
}

bool InactiveControls(UBlueprint* BP)
{
    auto* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
    if (!World) return false;
    FActorSpawnParameters Spawn; Spawn.ObjectFlags |= RF_Transient;
    auto* Helper = World->SpawnActor<AActor>(BP->GeneratedClass, Spawn);
    if (!Helper) return false;
    TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor, true);
    auto* Receipt = FindFProperty<FObjectPropertyBase>(BP->GeneratedClass, PracticeEffectsFollowingReceipt::Field);
    auto* Component = NewObject<UNiagaraComponent>(Helper, NAME_None, RF_Transient);
    auto* Fn = Helper->FindFunction(Target);
    bool Passed = Receipt && Component && Fn;
    if (Passed)
    {
        FStructOnScope Args(Fn); Helper->ProcessEvent(Fn, Args.GetStructMemory());
        auto* Result = FindFProperty<FBoolProperty>(Fn, UEdGraphSchema_K2::PN_ReturnValue);
        Passed = Result && !Result->GetPropertyValue_InContainer(Args.GetStructMemory());
        Receipt->SetObjectPropertyValue_InContainer(Helper, Component);
        for (const auto& V : Variants)
        {
            auto* Flag = FindFProperty<FBoolProperty>(BP->GeneratedClass, V.Succeeded);
            if (!Flag) { Passed = false; break; }
            Flag->SetPropertyValue_InContainer(Helper, true);
            auto* Call = Helper->FindFunction(V.Bot);
            FStructOnScope Inputs(Call); Helper->ProcessEvent(Call, Inputs.GetStructMemory());
            Passed &= !Flag->GetPropertyValue_InContainer(Helper) && !Receipt->GetObjectPropertyValue_InContainer(Helper);
        }
    }
    World->DestroyActor(Helper);
    return Passed;
}
}

FString UOSPlusDebugAuthoringLibrary::UpgradePracticeBotFollowing()
{
    using namespace PracticeBotFollowing;
    auto* BP = LoadObject<UBlueprint>(nullptr, PartyPath);
    if (!BP || !BP->GeneratedClass || BP->GetOutermost()->IsDirty() || BP->Status == BS_Error
        || !PartyHostPresentation::HostFollowingContract(BP)) return TEXT("ERROR: saved Party Effects baseline");
    if (BP->GeneratedClass->FindFunctionByName(Target)) return TEXT("ERROR: bot target already exists");
    for (const auto& V : Variants)
        if (!BP->GeneratedClass->FindFunctionByName(V.Human) || BP->GeneratedClass->FindFunctionByName(V.Bot))
            return FString::Printf(TEXT("ERROR: missing source or existing variant %s"), V.Bot);
    const auto Before = Snapshot(BP, {});
    if (!PartyHostPresentation::BuildBotFollowing(BP, Target, Restore)) return TEXT("ERROR: following clone");
    if (!BotGuardExits(BP, true)) return TEXT("ERROR: bot failure isolation");
    for (const auto& V : Variants)
        if (V.Bot != Restore && !CloneCosmetic(BP, V)) return FString::Printf(TEXT("ERROR: clone %s"), V.Bot);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return TEXT("ERROR: bot effects compile");
    const auto After = Snapshot(BP, {});
    for (const auto& Pair : Before)
        if (After.FindRef(Pair.Key) != Pair.Value) return TEXT("ERROR: pre-existing node changed ") + Pair.Key;
    const auto Check = TestPracticeBotFollowing();
    if (!Check.StartsWith(TEXT("PASS"))) return Check;
    BP->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true)) return TEXT("ERROR: Party effects save");
    return Check;
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeBotFollowing()
{
    using namespace PracticeBotFollowing;
    auto* BP = LoadObject<UBlueprint>(nullptr, PartyPath);
    if (!BP || !BP->GeneratedClass || BP->Status == BS_Error || !PartyPresentation::RuntimeReferences(BP)
        || !PartyHostPresentation::HostFollowingContract(BP)) return TEXT("FAIL: existing human following or runtime references");
    for (const auto& V : Variants)
        if (!VariantContract(BP, V)) return FString::Printf(TEXT("FAIL: bot variant %s"), V.Bot);
    if (!BotGuardExits(BP, false)) return TEXT("FAIL: bot failure isolation");
    FGate Gate; bool Full = false;
    if (!Inspect(BP, Restore, Gate, Full) || !Full || Gate.Pairs.Num() != KnownPairs().Num()
        || !PredicateControls(Gate)) return TEXT("FAIL: bot following actor/ID pairs");
    PracticeEffectsFollowingReceipt::FSite Site;
    if (!PracticeEffectsFollowingReceipt::Site(BP, Restore, Site)
        || !PracticeEffectsFollowingReceipt::IsSet(Site.Clear, nullptr)
        || !PracticeEffectsFollowingReceipt::IsSet(Site.Publish, Site.Component)
        || !InactiveControls(BP)) return TEXT("FAIL: bot effects inactive dispatch or component receipt");
    return FString::Printf(TEXT("PASS: four non-networked bot effects functions, %d exact class/ID pairs, %d predicate checks, 31 isolated bot rejection codes, inactive guards, managed receipt and existing human renderer."), Gate.Pairs.Num(), PredicateCaseCount());
}
