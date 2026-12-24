// Included by EffectsAuthoring.cpp. All new saved nodes are stock pure Kismet
// comparisons; the existing renderer, admission and following lifecycle stay.
namespace PartyPresentation
{
FString DiskHash(const TCHAR* Root);
bool Preserved(UBlueprint* Source, UBlueprint* Copy);
bool RuntimeReferences(UBlueprint* BP);
}

namespace PracticeEffectsDubu
{
constexpr const TCHAR* PartyPath = TEXT("/Game/Mods/OSPlusPartyPracticeEffects/ModActor.ModActor");
constexpr const TCHAR* HostFollowing = TEXT("OSPlusParty_RestoreFollowingEffect");
using PracticeEffects::Builder;
struct FGate
{
    UEdGraph* Graph = nullptr;
    UK2Node_IfThenElse* Branch = nullptr;
    UEdGraphPin* Id = nullptr;
    UEdGraphPin* ClassPath = nullptr;
    UEdGraphPin* Predicate = nullptr;
    // Exact class -> ID: two proven classes may legitimately share one ID.
    TMap<FString,FString> Pairs;
};

TMap<FString,FString> KnownPairs()
{
    TMap<FString,FString> Result;
    Result.Add(PracticeEffects::StrikeClassPath,TEXT("Strike"));
    Result.Add(PracticeEffects::VolleyClassPath,TEXT("VolleyProjectile"));
    Result.Add(PracticeEffects::BarrageClassPath,TEXT("WallProjectile"));
    for (const auto& Pair:PracticeEffects::RosterFollowingPairs) Result.Add(Pair.ClassPath,Pair.Id);
    return Result;
}

int32 PredicateCaseCount()
{
    const auto Pairs=KnownPairs();TSet<FString> Ids;
    for (const auto& Pair:Pairs) Ids.Add(Pair.Value);
    return (Ids.Num()+1)*(Pairs.Num()*2+1);
}

bool ReadPairs(UEdGraphPin* Pin, FGate& Gate, TSet<UEdGraphNode*>& Seen)
{
    auto* Call = Pin ? Cast<UK2Node_CallFunction>(Pin->GetOwningNode()) : nullptr;
    if (!Call || Pin != Call->GetReturnValuePin() || Seen.Contains(Call)) return false;
    Seen.Add(Call);
    auto* A = Call->FindPin(TEXT("A")); auto* B = Call->FindPin(TEXT("B"));
    if (!A || !B || A->LinkedTo.Num()!=1 || B->LinkedTo.Num()!=1) return false;
    const auto Name = Call->FunctionReference.GetMemberName();
    if (Name==TEXT("BooleanOR")) return ReadPairs(A->LinkedTo[0],Gate,Seen) && ReadPairs(B->LinkedTo[0],Gate,Seen);
    if (Name!=TEXT("BooleanAND")) return false;
    auto* IdCall=Cast<UK2Node_CallFunction>(A->LinkedTo[0]->GetOwningNode());
    auto* ClassCall=Cast<UK2Node_CallFunction>(B->LinkedTo[0]->GetOwningNode());
    if (!IdCall || !ClassCall || IdCall->FunctionReference.GetMemberName()!=TEXT("EqualEqual_NameName")
        || ClassCall->FunctionReference.GetMemberName()!=TEXT("EqualEqual_StrStr")) return false;
    auto* IdA=IdCall->FindPin(TEXT("A")); auto* IdB=IdCall->FindPin(TEXT("B"));
    auto* ClassA=ClassCall->FindPin(TEXT("A")); auto* ClassB=ClassCall->FindPin(TEXT("B"));
    if (!IdA || !IdB || !ClassA || !ClassB || IdA->LinkedTo.Num()!=1 || IdA->LinkedTo[0]!=Gate.Id
        || !IdB->LinkedTo.IsEmpty() || ClassA->LinkedTo.Num()!=1 || !ClassB->LinkedTo.IsEmpty()) return false;
    if (Gate.ClassPath && Gate.ClassPath!=ClassA->LinkedTo[0]) return false;
    Gate.ClassPath=ClassA->LinkedTo[0];
    if (Gate.Pairs.Contains(ClassB->DefaultValue)) return false;
    Gate.Pairs.Add(ClassB->DefaultValue,IdB->DefaultValue);
    return true;
}

bool Inspect(UBlueprint* BP,FName Name,FGate& Gate,bool& Extended)
{
    for (const auto& Graph:BP->FunctionGraphs) if (Graph && Graph->GetFName()==Name) Gate.Graph=Graph.Get();
    if (!Gate.Graph) return false;
    int32 Entries=0,Guards=0;
    for (const auto& Node:Gate.Graph->Nodes)
    {
        if (auto* Entry=Cast<UK2Node_FunctionEntry>(Node.Get())) { ++Entries;Gate.Id=Entry->FindPin(TEXT("SystemId")); }
        auto* Set=Cast<UK2Node_VariableSet>(Node.Get());
        auto* Value=Set && Set->VariableReference.GetMemberName()==TEXT("LastResult") ? Set->FindPin(TEXT("LastResult")):nullptr;
        if (!Value || !Value->LinkedTo.IsEmpty() || Value->DefaultValue!=TEXT("55")) continue;
        auto* Exec=Set->GetExecPin();
        if (Exec->LinkedTo.Num()!=1) return false;
        auto* Branch=Cast<UK2Node_IfThenElse>(Exec->LinkedTo[0]->GetOwningNode());
        if (!Branch || Exec->LinkedTo[0]!=Branch->GetElsePin()) return false;
        Gate.Branch=Branch;++Guards;
    }
    if (Entries!=1 || Guards!=1 || !Gate.Id || Gate.Branch->GetConditionPin()->LinkedTo.Num()!=1) return false;
    Gate.Predicate=Gate.Branch->GetConditionPin()->LinkedTo[0];
    TSet<UEdGraphNode*> Seen;
    if (!ReadPairs(Gate.Predicate,Gate,Seen)
        || Gate.Pairs.FindRef(PracticeEffects::StrikeClassPath)!=TEXT("Strike")
        || Gate.Pairs.FindRef(PracticeEffects::VolleyClassPath)!=TEXT("VolleyProjectile")) return false;
    auto* PathCall=Gate.ClassPath ? Cast<UK2Node_CallFunction>(Gate.ClassPath->GetOwningNode()):nullptr;
    if (!PathCall || PathCall->FunctionReference.GetMemberName()!=TEXT("BreakSoftClassPath")
        || Gate.ClassPath->PinName!=TEXT("PathString")) return false;
    const auto Known=KnownPairs();
    for (const auto& Pair:Gate.Pairs) if (!Known.Contains(Pair.Key) || Known.FindRef(Pair.Key)!=Pair.Value) return false;
    Extended=(Gate.Pairs.Num()==3 || Gate.Pairs.Num()==9 || Gate.Pairs.Num()==12 || Gate.Pairs.Num()==14 || Gate.Pairs.Num()==Known.Num())
        && Gate.Pairs.FindRef(PracticeEffects::BarrageClassPath)==TEXT("WallProjectile");
    return Extended || Gate.Pairs.Num()==2;
}

bool HostEntryMetadata(const FGate& Solo,const FGate& Host,bool Repair)
{
    UK2Node_FunctionEntry* Entry=nullptr;
    for (const auto& Node:Host.Graph->Nodes)
    {
        if (auto* E=Cast<UK2Node_FunctionEntry>(Node.Get())) Entry=E;
        if (auto* R=Cast<UK2Node_FunctionResult>(Node.Get()))
        {
            const auto Name=R->FunctionReference.GetMemberName();
            if (Name!=PracticeEffects::RestoreName && Name!=HostFollowing) return false;
            if (!Repair && Name!=HostFollowing) return false;
        }
    }
    if (!Entry) return false;
    const auto Ref=Entry->FunctionReference.GetMemberName(),Generated=Entry->CustomGeneratedFunctionName;
    if ((Ref!=PracticeEffects::RestoreName && Ref!=HostFollowing)
        || (!Generated.IsNone() && Generated!=PracticeEffects::RestoreName && Generated!=HostFollowing)) return false;
    if (!Repair) return Ref==HostFollowing && Generated==HostFollowing
        && Host.Graph->GraphGuid.IsValid() && Host.Graph->GraphGuid!=Solo.Graph->GraphGuid;
    // Old raw graph clones retained the source compiler name and member GUID.
    // Normalize the exact host terminators as the engine's DuplicateGraph does;
    // no signature, gameplay branch, node identity, or pin connection changes.
    if (!Host.Graph->GraphGuid.IsValid() || Host.Graph->GraphGuid==Solo.Graph->GraphGuid)
        Host.Graph->GraphGuid=FGuid::NewGuid();
    Entry->FunctionReference=FMemberReference();Entry->FunctionReference.SetSelfMember(HostFollowing);
    Entry->CustomGeneratedFunctionName=HostFollowing;
    for (const auto& Node:Host.Graph->Nodes) if (auto* R=Cast<UK2Node_FunctionResult>(Node.Get()))
    {
        R->FunctionReference=FMemberReference();R->FunctionReference.SetSelfMember(HostFollowing);
    }
    return true;
}

FString NodeSignature(UEdGraphNode* Node,const TSet<const UEdGraphPin*>& AllowedLinks)
{
    FString Result=Node->GetClass()->GetPathName()+TEXT("|")+Node->NodeGuid.ToString();
    if (auto* Call=Cast<UK2Node_CallFunction>(Node)) Result+=TEXT("|")+Call->FunctionReference.GetMemberName().ToString();
    TArray<FString> Pins;
    for (auto* P:Node->Pins)
    {
        FString Row=FString::Printf(TEXT("%s:%d:%s:%s:%s:%s:%s"),*P->PinName.ToString(),int32(P->Direction),
            *P->PinType.PinCategory.ToString(),*P->PinType.PinSubCategory.ToString(),*P->DefaultValue,
            *GetPathNameSafe(P->DefaultObject),*P->DefaultTextValue.ToString());
        if (!AllowedLinks.Contains(P))
        {
            TArray<FString> Links;
            for (auto* L:P->LinkedTo) Links.Add(L->GetOwningNode()->GetName()+TEXT(".")+L->PinName.ToString());
            Links.Sort();Row+=TEXT("|")+FString::Join(Links,TEXT(","));
        }
        Pins.Add(Row);
    }
    Pins.Sort();return Result+TEXT("|")+FString::Join(Pins,TEXT(";"));
}

using FSnapshot=TMap<FString,FString>;
FSnapshot Snapshot(UBlueprint* BP,const TSet<const UEdGraphPin*>& AllowedLinks)
{
    FSnapshot Result;TArray<UEdGraph*> Graphs;BP->GetAllGraphs(Graphs);
    for (auto* Graph:Graphs) for (const auto& N:Graph->Nodes)
        Result.Add(Graph->GetName()+TEXT("/")+N->GetName(),NodeSignature(N.Get(),AllowedLinks));
    return Result;
}
bool PreservedSnapshot(const FSnapshot& Before,const FSnapshot& After,int32 Added)
{
    if (After.Num()!=Before.Num()+Added) return false;
    for (const auto& Pair:Before) if (After.FindRef(Pair.Key)!=Pair.Value) return false;
    return true;
}

// Re-emit only the inspected saved pure predicate into a transient executable
// control. Native functions, exact literals and topology come from saved nodes.
UEdGraphPin* CopyPredicate(Builder& G,UEdGraphPin* Pin,const FGate& Source,UEdGraphPin* Id,UEdGraphPin* Path,
    TMap<UEdGraphPin*,UEdGraphPin*>& Copies)
{
    if (Pin==Source.Id) return Id;
    if (Pin==Source.ClassPath) return Path;
    if (auto** Existing=Copies.Find(Pin)) return *Existing;
    auto* Call=Cast<UK2Node_CallFunction>(Pin->GetOwningNode());
    auto* Fn=Call ? Call->GetTargetFunction():nullptr;
    if (!Fn) { G.OK=false;return nullptr; }
    auto* Copy=G.Call(Fn->GetOuterUClass(),*Fn->GetName());
    Copies.Add(Pin,Copy->GetReturnValuePin());
    for (const TCHAR* Name:{TEXT("A"),TEXT("B")})
    {
        auto* Input=Call->FindPin(Name);
        if (!Input || Input->LinkedTo.Num()>1) { G.OK=false;return nullptr; }
        if (Input->LinkedTo.Num()==1) G.Link(CopyPredicate(G,Input->LinkedTo[0],Source,Id,Path,Copies),G.Pin(Copy,Name));
        else G.Default(Copy,Name,*Input->DefaultValue);
    }
    return Copy->GetReturnValuePin();
}

bool PredicateControls(const FGate& Source)
{
    auto* World=GEditor ? GEditor->GetEditorWorldContext().World():nullptr;
    if (!World) return false;
    auto* Package=CreatePackage(*FString::Printf(TEXT("/Temp/OSPlusDubuWhitelist_%s"),*FGuid::NewGuid().ToString(EGuidFormats::Digits)));
    Package->SetFlags(RF_Transient);
    auto* BP=FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(),Package,TEXT("WhitelistFixture"),
        BPTYPE_Normal,UBlueprint::StaticClass(),UBlueprintGeneratedClass::StaticClass(),TEXT("OSPlusDebug"));
    if (!BP) return false;
    UEdGraph* Graph=nullptr;auto* Entry=PracticeEffects::Function(BP,TEXT("CheckWhitelist"),Graph);
    if (!Entry) return false;
    FEdGraphPinType NameType;NameType.PinCategory=UEdGraphSchema_K2::PC_Name;
    FEdGraphPinType StringType;StringType.PinCategory=UEdGraphSchema_K2::PC_String;
    FEdGraphPinType BoolType;BoolType.PinCategory=UEdGraphSchema_K2::PC_Boolean;
    auto* Id=Entry->CreateUserDefinedPin(TEXT("SystemId"),NameType,EGPD_Output);
    auto* Path=Entry->CreateUserDefinedPin(TEXT("ClassPath"),StringType,EGPD_Output);
    Builder G{BP,Graph};
    auto* Return=G.Node<UK2Node_FunctionResult>();Return->FunctionReference.SetSelfMember(Graph->GetFName());
    auto* Value=Return->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue,BoolType,EGPD_Input);
    TMap<UEdGraphPin*,UEdGraphPin*> Copies;
    G.Link(CopyPredicate(G,Source.Predicate,Source,Id,Path,Copies),Value);
    G.Link(Entry->FindPin(UEdGraphSchema_K2::PN_Then),Return->FindPin(UEdGraphSchema_K2::PN_Execute));
    if (!G.OK) return false;
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status==BS_Error) return false;
    FActorSpawnParameters Spawn;Spawn.ObjectFlags|=RF_Transient;
    auto* Actor=World->SpawnActor<AActor>(BP->GeneratedClass,Spawn);
    if (!Actor) return false;
    auto* Fn=Actor->FindFunction(TEXT("CheckWhitelist"));
    auto* IdProp=Fn ? FindFProperty<FNameProperty>(Fn,TEXT("SystemId")):nullptr;
    auto* PathProp=Fn ? FindFProperty<FStrProperty>(Fn,TEXT("ClassPath")):nullptr;
    auto* ResultProp=Fn ? FindFProperty<FBoolProperty>(Fn,UEdGraphSchema_K2::PN_ReturnValue):nullptr;
    bool OK=IdProp && PathProp && ResultProp;
    if (OK)
    {
        TGuardValue<bool> ScriptGuard(GAllowActorScriptExecutionInEditor,true);
        TArray<FString> Ids,Paths;
        for (const auto& Pair:KnownPairs())
        {
            Ids.AddUnique(Pair.Value);Paths.Add(Pair.Key);
            FString Leaf;Pair.Key.Split(TEXT("/"),nullptr,&Leaf,ESearchCase::CaseSensitive,ESearchDir::FromEnd);
            Paths.Add(TEXT("/Game/Other/")+Leaf);
        }
        Ids.Add(TEXT("Unlisted"));Paths.Add(TEXT(""));Ids.Sort();Paths.Sort();
        for (const auto& IdValue:Ids) for (const auto& PathValue:Paths)
        {
            FStructOnScope Params(Fn);IdProp->SetPropertyValue_InContainer(Params.GetStructMemory(),FName(*IdValue));
            PathProp->SetPropertyValue_InContainer(Params.GetStructMemory(),PathValue);
            Actor->ProcessEvent(Fn,Params.GetStructMemory());
            const bool Expected=Source.Pairs.Contains(PathValue) && Source.Pairs.FindRef(PathValue)==IdValue;
            OK &= ResultProp->GetPropertyValue_InContainer(Params.GetStructMemory())==Expected;
        }
    }
    World->DestroyActor(Actor);Package->SetDirtyFlag(false);return OK;
}
}

FString UOSPlusDebugAuthoringLibrary::UpgradePracticeEffectsDubu()
{
    using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);
    auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if (!Source || !Party || Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty())
        return TEXT("ERROR: Dubu upgrade requires clean existing source and party Effects assets");
    UBlueprint* Targets[]={Source,Party,Party};FName Names[]={PracticeEffects::RestoreName,PracticeEffects::RestoreName,HostFollowing};
    FGate Gates[3];bool Extended[3]={false,false,false};
    for (int32 I=0;I<3;++I) if (!Inspect(Targets[I],Names[I],Gates[I],Extended[I]))
        return FString::Printf(TEXT("ERROR: existing whitelist graph differs at %d"),I);
    if (Extended[0] && Extended[1] && Extended[2]) return TestPracticeEffectsDubu();
    if (Extended[0] || Extended[1] || Extended[2]) return TEXT("ERROR: partial Dubu whitelist upgrade; no overwrite");
    const FString Baseline=UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticeHostPresentation();
    if (!Baseline.StartsWith(TEXT("PASS"))) return TEXT("ERROR: Dubu baseline: ")+Baseline;
    if (!HostEntryMetadata(Gates[1],Gates[2],true)) return TEXT("ERROR: unexpected host following entry metadata");
    TSet<const UEdGraphPin*> Allowed;
    for (const auto& Gate:Gates)
    {
        Allowed.Add(Gate.Id);Allowed.Add(Gate.ClassPath);Allowed.Add(Gate.Predicate);Allowed.Add(Gate.Branch->GetConditionPin());
    }
    const auto SourceBefore=Snapshot(Source,Allowed),PartyBefore=Snapshot(Party,Allowed);
    for (int32 I=0;I<3;++I)
    {
        auto& Gate=Gates[I];Builder G{Targets[I],Gate.Graph};
        auto* Condition=PracticeEffects::AddDubuPair(G,Gate.Predicate,Gate.Id,Gate.ClassPath);
        Gate.Branch->GetConditionPin()->BreakAllPinLinks();G.Link(Condition,Gate.Branch->GetConditionPin());
        if (!G.OK) return TEXT("ERROR: Dubu whitelist insertion: ")+G.Errors;
    }
    for (auto* BP:{Source,Party})
    {
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error) return TEXT("ERROR: Dubu whitelist compile; assets not saved");
    }
    if (!PreservedSnapshot(SourceBefore,Snapshot(Source,Allowed),4)
        || !PreservedSnapshot(PartyBefore,Snapshot(Party,Allowed),8)
        || !PartyPresentation::Preserved(Source,Party) || !PartyPresentation::RuntimeReferences(Party))
        return TEXT("ERROR: graph outside exact whitelist insertion changed; assets not saved");
    for (int32 I=0;I<3;++I)
    {
        FGate Check;bool IsExtended=false;
        if (!Inspect(Targets[I],Names[I],Check,IsExtended) || !IsExtended || !PredicateControls(Check))
            return FString::Printf(TEXT("ERROR: Dubu whitelist executable graph controls at %d; unsaved"),I);
    }
    Source->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true)) return TEXT("ERROR: Dubu source save failed");
    const FString Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));
    if (Hash.IsEmpty()) return TEXT("ERROR: Dubu source fingerprint unavailable");
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);Party->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true)) return TEXT("ERROR: Dubu party save failed");
    return TestPracticeEffectsDubu();
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeEffectsDubu()
{
    using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);
    auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    UBlueprint* Targets[]={Source,Party,Party};FName Names[]={PracticeEffects::RestoreName,PracticeEffects::RestoreName,HostFollowing};
    int32 PairCount=0;
    for (int32 I=0;I<3;++I)
    {
        FGate Gate;bool Extended=false;
        if (!Targets[I] || Targets[I]->Status==BS_Error || Targets[I]->GetOutermost()->IsDirty()
            || !Inspect(Targets[I],Names[I],Gate,Extended) || !Extended || !PredicateControls(Gate))
            return FString::Printf(TEXT("FAIL: saved following whitelist graph/%d-case control %d"),PredicateCaseCount(),I);
        if (I==0) PairCount=Gate.Pairs.Num();
        else if (Gate.Pairs.Num()!=PairCount) return TEXT("FAIL: partial saved following whitelist upgrade");
    }
    FGate SoloGate,HostGate;bool SoloExtended=false,HostExtended=false;
    if (!Inspect(Party,PracticeEffects::RestoreName,SoloGate,SoloExtended)
        || !Inspect(Party,HostFollowing,HostGate,HostExtended) || !HostEntryMetadata(SoloGate,HostGate,false))
        return TEXT("FAIL: saved host following compiler metadata");
    const FString Existing=TestPracticeEffectsBridge();
    if (!Existing.StartsWith(TEXT("PASS"))) return Existing;
    const FString Host=UOSPlusPracticePresentationAuthoringLibrary::TestPartyPracticeHostPresentation();
    if (!Host.StartsWith(TEXT("PASS"))) return Host;
    return FString::Printf(TEXT("PASS: exact known following whitelist in source, party-solo and party-host graphs; %d executable predicate cases reject crossed IDs/classes and namesake paths; existing admission, renderer, typed managed-array and duplicate controls preserved. Live visuals remain a runtime check."),3*PredicateCaseCount());
}

FString UOSPlusDebugAuthoringLibrary::UpgradePracticeEffectsRoster()
{
    using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);
    auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if (!Source || !Party || Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty())
        return TEXT("ERROR: roster upgrade requires clean existing source and party Effects assets");
    UBlueprint* Targets[]={Source,Party,Party};FName Names[]={PracticeEffects::RestoreName,PracticeEffects::RestoreName,HostFollowing};
    FGate Gates[3];bool Extended[3]={false,false,false};
    for (int32 I=0;I<3;++I) if (!Inspect(Targets[I],Names[I],Gates[I],Extended[I]) || !Extended[I])
        return FString::Printf(TEXT("ERROR: roster baseline graph differs at %d"),I);
    const int32 Count=Gates[0].Pairs.Num();
    if (Gates[1].Pairs.Num()!=Count || Gates[2].Pairs.Num()!=Count) return TEXT("ERROR: partial roster whitelist upgrade; no overwrite");
    if (Count==KnownPairs().Num()) return TestPracticeEffectsRoster();
    if (Count!=3 && Count!=9 && Count!=12 && Count!=14) return TEXT("ERROR: roster upgrade expects saved Dubu, nine-pair, twelve-pair or fourteen-pair roster baseline");
    const FString Baseline=TestPracticeEffectsDubu();
    if (!Baseline.StartsWith(TEXT("PASS"))) return TEXT("ERROR: roster baseline: ")+Baseline;
    if (!HostEntryMetadata(Gates[1],Gates[2],false)) return TEXT("ERROR: host following metadata differs; no repair");
    TSet<const UEdGraphPin*> Allowed;
    for (const auto& Gate:Gates)
    {
        Allowed.Add(Gate.Id);Allowed.Add(Gate.ClassPath);Allowed.Add(Gate.Predicate);Allowed.Add(Gate.Branch->GetConditionPin());
    }
    const auto SourceBefore=Snapshot(Source,Allowed),PartyBefore=Snapshot(Party,Allowed);
    for (int32 I=0;I<3;++I)
    {
        auto& Gate=Gates[I];Builder G{Targets[I],Gate.Graph};
        auto* Condition=PracticeEffects::AddRosterPairs(G,Gate.Predicate,Gate.Id,Gate.ClassPath,&Gate.Pairs);
        Gate.Branch->GetConditionPin()->BreakAllPinLinks();G.Link(Condition,Gate.Branch->GetConditionPin());
        if (!G.OK) return TEXT("ERROR: roster whitelist insertion: ")+G.Errors;
    }
    for (auto* BP:{Source,Party})
    {
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error) return TEXT("ERROR: roster whitelist compile; assets not saved");
    }
    const int32 NodesPerGraph=4*(KnownPairs().Num()-Count);
    if (!PreservedSnapshot(SourceBefore,Snapshot(Source,Allowed),NodesPerGraph)
        || !PreservedSnapshot(PartyBefore,Snapshot(Party,Allowed),NodesPerGraph*2)
        || !PartyPresentation::Preserved(Source,Party) || !PartyPresentation::RuntimeReferences(Party))
        return TEXT("ERROR: graph outside exact roster insertion changed; assets not saved");
    for (int32 I=0;I<3;++I)
    {
        FGate Check;bool IsExtended=false;
        if (!Inspect(Targets[I],Names[I],Check,IsExtended) || !IsExtended
            || Check.Pairs.Num()!=KnownPairs().Num() || !PredicateControls(Check))
            return FString::Printf(TEXT("ERROR: roster whitelist executable graph controls at %d; unsaved"),I);
    }
    Source->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true)) return TEXT("ERROR: roster source save failed");
    const FString Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));
    if (Hash.IsEmpty()) return TEXT("ERROR: roster source fingerprint unavailable");
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);Party->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true)) return TEXT("ERROR: roster party save failed");
    return TestPracticeEffectsRoster();
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeEffectsRoster()
{
    using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);
    auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    UBlueprint* Targets[]={Source,Party,Party};FName Names[]={PracticeEffects::RestoreName,PracticeEffects::RestoreName,HostFollowing};
    for (int32 I=0;I<3;++I)
    {
        FGate Gate;bool Extended=false;
        if (!Targets[I] || !Inspect(Targets[I],Names[I],Gate,Extended) || !Extended || Gate.Pairs.Num()!=KnownPairs().Num())
            return FString::Printf(TEXT("FAIL: exact %d-pair roster whitelist %d"),KnownPairs().Num(),I);
    }
    const auto Controls=TestPracticeEffectsDubu();
    if (!Controls.StartsWith(TEXT("PASS"))) return Controls;
    return FString::Printf(TEXT("PASS: %d exact class/ID pairs in all three saved following graphs; %d executed matrix cases include both BigRocketProj classes and reject crossed IDs, foreign namesakes and empty paths; baseline admission, renderer, managed lifetime and duplicate controls preserved. Live visuals/audio remain runtime checks."),KnownPairs().Num(),3*PredicateCaseCount());
}
