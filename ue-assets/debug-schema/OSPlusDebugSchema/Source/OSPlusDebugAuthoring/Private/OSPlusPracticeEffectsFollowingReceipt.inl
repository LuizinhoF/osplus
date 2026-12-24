// A typed, transient component receipt; only published after the existing
// renderer, native managed-array readback and initial scale have succeeded.
// It is cleared at every dispatch and Stop, including rejected dispatches.
namespace PracticeEffectsFollowingReceipt
{
constexpr const TCHAR* Field=TEXT("LastFollowingComponent");
using PracticeEffects::Builder;
struct FSite { UEdGraph* Graph=nullptr; UEdGraphPin* Clear=nullptr; UEdGraphPin* Publish=nullptr; UEdGraphPin* Component=nullptr; };

bool Site(UBlueprint* BP,FName Name,FSite& Out)
{
    for(const auto& G:BP->FunctionGraphs)if(G && G->GetFName()==Name)Out.Graph=G.Get();
    if(!Out.Graph)return false;
    int32 Entries=0,Scales=0;
    for(const auto& N:Out.Graph->Nodes)
    {
        if(auto* E=Cast<UK2Node_FunctionEntry>(N.Get())){++Entries;Out.Clear=E->GetThenPin();}
        auto* C=Cast<UK2Node_CallFunction>(N.Get());
        if(C && C->FunctionReference.GetMemberName()==TEXT("SetWorldScale3D"))
        {
            ++Scales;Out.Publish=C->GetThenPin();auto* Target=C->FindPin(UEdGraphSchema_K2::PN_Self);
            if(!Target || Target->LinkedTo.Num()!=1)return false;Out.Component=Target->LinkedTo[0];
        }
    }
    return Entries==1 && Scales==1 && Out.Clear && Out.Clear->LinkedTo.Num()==1
        && Out.Publish && Out.Publish->LinkedTo.Num()==1 && Out.Component;
}
UEdGraphPin* StopAnchor(UBlueprint* BP)
{
    // Keep the established VisualDriverClass clear as Stop's first node.
    auto* Entry=PracticeEffectsRetention::StopEntry(BP);
    auto* Set=Entry && Entry->LinkedTo.Num()==1?Cast<UK2Node_VariableSet>(Entry->LinkedTo[0]->GetOwningNode()):nullptr;
    return Set && Set->VariableReference.GetMemberName()==PracticeEffectsRetention::Field?Set->GetThenPin():nullptr;
}
bool IsSet(UEdGraphPin* Anchor,UEdGraphPin* Value)
{
    auto* N=Anchor && Anchor->LinkedTo.Num()==1?Cast<UK2Node_VariableSet>(Anchor->LinkedTo[0]->GetOwningNode()):nullptr;
    auto* P=N?N->FindPin(Field):nullptr;
    if(!N || N->VariableReference.GetMemberName()!=Field || !P || N->GetThenPin()->LinkedTo.Num()!=1)return false;
    return Value?(P->LinkedTo.Num()==1 && P->LinkedTo[0]==Value)
        :(P->LinkedTo.IsEmpty() && !P->DefaultObject && (P->DefaultValue.IsEmpty() || P->DefaultValue==TEXT("None")));
}
bool Contract(UBlueprint* BP,bool Party)
{
    auto* P=BP && BP->GeneratedClass?FindFProperty<FObjectPropertyBase>(BP->GeneratedClass,Field):nullptr;
    if(!P || P->PropertyClass!=UNiagaraComponent::StaticClass() || !P->HasAnyPropertyFlags(CPF_Transient)
        || P->GetObjectPropertyValue_InContainer(BP->GeneratedClass->GetDefaultObject()) || !IsSet(StopAnchor(BP),nullptr))return false;
    for(const FName Name:{FName(PracticeEffects::RestoreName),Party?FName(PracticeEffectsDubu::HostFollowing):FName(PracticeEffects::RestoreName)})
    { FSite S;if(!Site(BP,Name,S) || !IsSet(S.Clear,nullptr) || !IsSet(S.Publish,S.Component))return false; }
    return true;
}
bool Insert(UBlueprint* BP,UEdGraphPin* Anchor,UEdGraphPin* Value)
{
    if(!Anchor || Anchor->LinkedTo.Num()!=1)return false;
    auto* Next=Anchor->LinkedTo[0];Anchor->BreakAllPinLinks();Builder G{BP,Anchor->GetOwningNode()->GetGraph()};
    G.Link(G.Set(Anchor,Field,Value),Next);return G.OK;
}
}

FString UOSPlusDebugAuthoringLibrary::UpgradePracticeEffectsFollowingReceipt()
{
    using namespace PracticeEffectsFollowingReceipt;
    using namespace PracticeEffectsDubu;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);
    auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if(!Source || !Party || Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty())
        return TEXT("ERROR: following receipt requires clean source and party helpers");
    if(Contract(Source,false) && Contract(Party,true))return TestPracticeEffectsFollowingReceipt();
    if(!TestPracticeEffectsRoster().StartsWith(TEXT("PASS")) || !TestPracticeEffectsVisualDriverRetention().StartsWith(TEXT("PASS")))
        return TEXT("ERROR: following receipt requires current roster and retention controls");
    UBlueprint* Targets[]={Source,Party,Party};FName Names[]={PracticeEffects::RestoreName,PracticeEffects::RestoreName,HostFollowing};
    FSite Sites[3];TSet<const UEdGraphPin*> Allowed;
    for(auto* BP:{Source,Party})
    {
        auto* Stop=StopAnchor(BP);
        if(FindFProperty<FProperty>(BP->GeneratedClass,Field) || !Stop || Stop->LinkedTo.Num()!=1)
            return TEXT("ERROR: partial following receipt baseline; no overwrite");
        Allowed.Add(Stop);Allowed.Add(Stop->LinkedTo[0]);
    }
    for(int32 I=0;I<3;++I)
    {
        if(!Site(Targets[I],Names[I],Sites[I]))return TEXT("ERROR: following receipt renderer topology");
        for(auto* P:{Sites[I].Clear,Sites[I].Publish}){Allowed.Add(P);Allowed.Add(P->LinkedTo[0]);}
        // Publishing adds exactly one read-only consumer of the renderer's
        // result. The data-source pin's outgoing link list changes as well.
        Allowed.Add(Sites[I].Component);
    }
    const auto BeforeSource=Snapshot(Source,Allowed),BeforeParty=Snapshot(Party,Allowed);
    for(auto* BP:{Source,Party})
    {
        if(!PracticeEffects::AddVariable(BP,Field,PracticeEffects::ObjectType(UNiagaraComponent::StaticClass())))return TEXT("ERROR: following receipt field");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if(BP->Status==BS_Error)return TEXT("ERROR: following receipt field compile");
    }
    for(int32 I=0;I<3;++I)
        if(!Insert(Targets[I],Sites[I].Clear,nullptr) || !Insert(Targets[I],Sites[I].Publish,Sites[I].Component))
            return TEXT("ERROR: following receipt insertion");
    for(auto* BP:{Source,Party})
    {
        if(!Insert(BP,StopAnchor(BP),nullptr))return TEXT("ERROR: following receipt Stop insertion");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if(BP->Status==BS_Error || !Contract(BP,BP==Party))return TEXT("ERROR: following receipt compile/contract");
    }
    const bool SourcePreserved=PreservedSnapshot(BeforeSource,Snapshot(Source,Allowed),3);
    const bool PartyPreserved=PreservedSnapshot(BeforeParty,Snapshot(Party,Allowed),5);
    const bool Copied=PartyPresentation::Preserved(Source,Party),Runtime=PartyPresentation::RuntimeReferences(Party);
    if(!SourcePreserved || !PartyPreserved || !Copied || !Runtime)
        return FString::Printf(TEXT("ERROR: following receipt preservation source=%d party=%d copy=%d runtime=%d; unsaved"),SourcePreserved,PartyPreserved,Copied,Runtime);
    const auto Control=TestPracticeEffectsFollowingReceipt();if(!Control.StartsWith(TEXT("PASS")))return Control;
    Source->MarkPackageDirty();if(!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true))return TEXT("ERROR: following receipt source save");
    const auto Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));if(Hash.IsEmpty())return TEXT("ERROR: source receipt fingerprint");
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);Party->MarkPackageDirty();
    if(!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true))return TEXT("ERROR: following receipt party save");
    return TestPracticeEffectsFollowingReceipt();
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeEffectsFollowingReceipt()
{
    using namespace PracticeEffectsFollowingReceipt;
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!World)return TEXT("FAIL: following receipt requires editor world");
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters Params;Params.ObjectFlags|=RF_Transient;
    for(const TCHAR* Root:{TEXT("OSPlusDebugPracticeEffects"),TEXT("OSPlusPartyPracticeEffects")})
    {
        const bool Party=FString(Root)==TEXT("OSPlusPartyPracticeEffects");
        auto* BP=LoadObject<UBlueprint>(nullptr,*FString::Printf(TEXT("/Game/Mods/%s/ModActor.ModActor"),Root));
        if(!Contract(BP,Party))return TEXT("FAIL: following receipt typed field/clear/publish topology");
        auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Params);if(!Helper)return TEXT("FAIL: receipt transient helper");
        auto* P=FindFProperty<FObjectPropertyBase>(BP->GeneratedClass,Field);
        auto* C=NewObject<UNiagaraComponent>(Helper,NAME_None,RF_Transient);bool Passed=C && !P->GetObjectPropertyValue_InContainer(Helper);
        for(const FName Name:{FName(PracticeEffects::RestoreName),Party?FName(PracticeEffectsDubu::HostFollowing):FName(PracticeEffects::RestoreName)})
        {
            auto* Fn=Helper->FindFunction(Name);FStructOnScope Args(Fn);P->SetObjectPropertyValue_InContainer(Helper,C);
            Helper->ProcessEvent(Fn,Args.GetStructMemory());Passed&=!P->GetObjectPropertyValue_InContainer(Helper);
        }
        for(int32 I=0;I<2;++I){P->SetObjectPropertyValue_InContainer(Helper,C);Helper->ProcessEvent(Helper->FindFunction(PracticeEffects::StopName),nullptr);Passed&=!P->GetObjectPropertyValue_InContainer(Helper);}
        World->DestroyActor(Helper);if(!Passed)return TEXT("FAIL: stale following receipt survives rejected dispatch or Stop");
    }
    const auto Arrays=TestPracticeEffectsBridge();if(!Arrays.StartsWith(TEXT("PASS")))return TEXT("FAIL: native managed following baseline: ")+Arrays;
    return TEXT("PASS: exact NiagaraComponent transient receipt; all three saved renderers publish only after managed-array checks and initial scale; rejected dispatch and repeated Stop clear stale receipts; native append/readback/duplicate controls pass. Runtime scaling remains a live check.");
}
