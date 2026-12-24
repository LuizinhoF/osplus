// Included after EffectsDubu.inl: one transient native class reference and one
// stock variable-set node in Stop. No renderer, admission or following changes.
namespace PracticeEffectsRetention
{
constexpr const TCHAR* Field=TEXT("VisualDriverClass");

UEdGraphPin* StopEntry(UBlueprint* BP)
{
    for (const auto& G:BP->FunctionGraphs) if (G && G->GetFName()==PracticeEffects::StopName)
        for (const auto& N:G->Nodes) if (auto* E=Cast<UK2Node_FunctionEntry>(N.Get())) return E->GetThenPin();
    return nullptr;
}

bool Contract(UBlueprint* BP)
{
    auto* P=BP && BP->GeneratedClass?FindFProperty<FClassProperty>(BP->GeneratedClass,Field):nullptr;
    auto* Entry=BP?StopEntry(BP):nullptr;
    auto* Set=Entry && Entry->LinkedTo.Num()==1?Cast<UK2Node_VariableSet>(Entry->LinkedTo[0]->GetOwningNode()):nullptr;
    auto* Value=Set?Set->FindPin(Field):nullptr;
    return P && P->MetaClass==AActor::StaticClass() && P->HasAnyPropertyFlags(CPF_Transient)
        && !P->GetObjectPropertyValue_InContainer(BP->GeneratedClass->GetDefaultObject())
        && Set && Set->VariableReference.GetMemberName()==Field && Value && Value->LinkedTo.IsEmpty()
        && !Value->DefaultObject && (Value->DefaultValue.IsEmpty() || Value->DefaultValue==TEXT("None"))
        && Set->GetThenPin()->LinkedTo.Num()==1;
}
}

FString UOSPlusDebugAuthoringLibrary::UpgradePracticeEffectsVisualDriverRetention()
{
    using namespace PracticeEffectsDubu;
    using namespace PracticeEffectsRetention;
    auto* Source=LoadObject<UBlueprint>(nullptr,PracticeEffects::ObjectPath);
    auto* Party=LoadObject<UBlueprint>(nullptr,PartyPath);
    if (!Source || !Party || Source->GetOutermost()->IsDirty() || Party->GetOutermost()->IsDirty())
        return TEXT("ERROR: driver retention upgrade requires clean source and party Effects assets");
    if (Contract(Source) && Contract(Party)) return TestPracticeEffectsVisualDriverRetention();
    for (auto* BP:{Source,Party})
        if (FindFProperty<FProperty>(BP->GeneratedClass,Field) || !StopEntry(BP) || StopEntry(BP)->LinkedTo.Num()!=1)
            return TEXT("ERROR: partial or unexpected driver retention baseline; no overwrite");
    const FString Baseline=TestPracticeEffectsRoster();
    if (!Baseline.StartsWith(TEXT("PASS"))) return TEXT("ERROR: driver retention baseline: ")+Baseline;
    TSet<const UEdGraphPin*> Allowed;
    for (auto* BP:{Source,Party}) {Allowed.Add(StopEntry(BP));Allowed.Add(StopEntry(BP)->LinkedTo[0]);}
    const auto SourceBefore=Snapshot(Source,Allowed),PartyBefore=Snapshot(Party,Allowed);
    FEdGraphPinType ClassType;ClassType.PinCategory=UEdGraphSchema_K2::PC_Class;ClassType.PinSubCategoryObject=AActor::StaticClass();
    for (auto* BP:{Source,Party})
    {
        if (!PracticeEffects::AddVariable(BP,Field,ClassType)) return TEXT("ERROR: native driver Class property creation failed; unsaved");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error) return TEXT("ERROR: native driver Class property compile failed; unsaved");
        auto* Entry=StopEntry(BP);auto* Next=Entry->LinkedTo[0];auto* Graph=Entry->GetOwningNode()->GetGraph();
        Entry->BreakAllPinLinks();Builder G{BP,Graph};
        // An unlinked Class pin has a native null default. Lua's pinned nil
        // class-property assignment is a no-op; Stop must clear it natively.
        auto* Clear=G.Set(Entry,Field);G.Link(Clear,Next);
        if (!G.OK) return TEXT("ERROR: native driver Class clear wiring: ")+G.Errors;
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if (BP->Status==BS_Error || !Contract(BP)) return TEXT("ERROR: native driver retention compile/contract failed; unsaved");
    }
    if (!PreservedSnapshot(SourceBefore,Snapshot(Source,Allowed),1)
        || !PreservedSnapshot(PartyBefore,Snapshot(Party,Allowed),1)
        || !PartyPresentation::Preserved(Source,Party) || !PartyPresentation::RuntimeReferences(Party))
        return TEXT("ERROR: driver retention changed unrelated saved graphs; unsaved");
    const auto Controls=TestPracticeEffectsVisualDriverRetention();
    if (!Controls.StartsWith(TEXT("PASS"))) return Controls;
    Source->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Source->GetOutermost()},true)) return TEXT("ERROR: driver retention source save failed");
    const auto Hash=PartyPresentation::DiskHash(TEXT("/Game/Mods/OSPlusDebugPracticeEffects"));
    if (Hash.IsEmpty()) return TEXT("ERROR: driver retention source fingerprint unavailable");
    Party->GetOutermost()->GetMetaData()->SetValue(Party,TEXT("OSPlusSoloSourceSHA1"),*Hash);Party->MarkPackageDirty();
    if (!UEditorLoadingAndSavingUtils::SavePackages({Party->GetOutermost()},true)) return TEXT("ERROR: driver retention party save failed");
    return TestPracticeEffectsVisualDriverRetention();
}

FString UOSPlusDebugAuthoringLibrary::TestPracticeEffectsVisualDriverRetention()
{
    using namespace PracticeEffectsRetention;
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if (!World) return TEXT("FAIL: driver retention editor world missing");
    TGuardValue<bool> Guard(GAllowActorScriptExecutionInEditor,true);
    for (const TCHAR* Root:{TEXT("OSPlusDebugPracticeEffects"),TEXT("OSPlusPartyPracticeEffects")})
    {
        auto* BP=LoadObject<UBlueprint>(nullptr,*FString::Printf(TEXT("/Game/Mods/%s/ModActor.ModActor"),Root));
        if (!Contract(BP)) return TEXT("FAIL: driver retention class/Stop graph schema");
        auto* Driver=LoadClass<AActor>(nullptr,*FString::Printf(TEXT("/Game/Mods/%s/VisualScaleDriver.VisualScaleDriver_C"),Root));
        if (!Driver) return TEXT("FAIL: exact cooked-root driver class unavailable");
        FActorSpawnParameters Params;Params.ObjectFlags|=RF_Transient;
        auto* Helper=World->SpawnActor<AActor>(BP->GeneratedClass,Params);
        if (!Helper) return TEXT("FAIL: transient retention helper unavailable");
        auto* Property=FindFProperty<FClassProperty>(BP->GeneratedClass,Field);
        if (!Property) {World->DestroyActor(Helper);return TEXT("FAIL: native retention property missing");}
        auto ReferencesDriver=[&]()
        {
            TArray<UObject*> References;
            FReferenceFinder Finder(References,nullptr,false,true,false,false);
            Finder.FindReferences(Helper);
            return References.Contains(Driver);
        };
        bool Passed=!Property->GetObjectPropertyValue_InContainer(Helper) && !ReferencesDriver();
        Property->SetObjectPropertyValue_InContainer(Helper,Driver);
        Passed&=Property->GetObjectPropertyValue_InContainer(Helper)==Driver && ReferencesDriver();
        Helper->ProcessEvent(Helper->FindFunction(PracticeEffects::StopName),nullptr);
        Passed&=!Property->GetObjectPropertyValue_InContainer(Helper) && !ReferencesDriver();
        Helper->ProcessEvent(Helper->FindFunction(PracticeEffects::StopName),nullptr);
        Passed&=!Property->GetObjectPropertyValue_InContainer(Helper);
        World->DestroyActor(Helper);
        if (!Passed) return TEXT("FAIL: native Class assignment/readback/repeated Stop clear");
    }
    return TEXT("PASS: source and party transient Actor Class references; native reference collector sees driver only while assigned; exact readback and native Stop clears twice; no gameplay graph changed. Editor roots prevent a conclusive forced-GC survival test; live class residency remains a runtime check.");
}
