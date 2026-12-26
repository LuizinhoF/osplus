// Editor only. Include from OSPlusEditorBridgeLibrary.cpp after its Blueprint
// helpers. Migrate takes the uncooked OSPlus widgets from a scratch project.
namespace OSPlusEmoteFeedback
{
static constexpr auto EventName = TEXT("OSPlus_UIFeedback");
static constexpr auto OldSound = TEXT("OSPlus_PlayOptionalUiSound");

static bool InsertAfter(UEdGraphNode* Source, int32 Cue)
{
    UEdGraphPin* From = Source->FindPin(UEdGraphSchema_K2::PN_Then);
    if (!From || From->LinkedTo.Num() > 1) return false;
    UEdGraphPin* Next = From->LinkedTo.IsEmpty() ? nullptr : From->LinkedTo[0];
    auto* Call = SpawnSelfCall(Source->GetGraph(), EventName, Source->NodePosX + 310, Source->NodePosY + 150);
    UEdGraphPin* Value = Call ? Call->FindPin(TEXT("Cue")) : nullptr;
    if (!Value) return false;
    const auto* Schema = GetDefault<UEdGraphSchema_K2>();
    Schema->TrySetDefaultValue(*Value, FString::FromInt(Cue));
    if (Next) From->BreakLinkTo(Next);
    return Value->DefaultValue == FString::FromInt(Cue) &&
        Schema->TryCreateConnection(From, Call->FindPin(UEdGraphSchema_K2::PN_Execute)) &&
        (!Next || Schema->TryCreateConnection(Call->FindPin(UEdGraphSchema_K2::PN_Then), Next));
}

static bool BindHover(UWidgetBlueprint* BP, UEdGraph* Graph, FName Button)
{
    FObjectProperty* Prop = FindObjectPropertyOnBlueprint(BP, Button);
    auto* Delegate = Prop ? FindFProperty<FMulticastDelegateProperty>(Prop->PropertyClass, TEXT("OnHovered")) : nullptr;
    if (!Delegate || FKismetEditorUtilities::FindBoundEventForComponent(BP, TEXT("OnHovered"), Button)) return false;
    FGraphNodeCreator<UK2Node_ComponentBoundEvent> Creator(*Graph);
    auto* Node = Creator.CreateNode(false);
    Node->NodePosY = -650;
    Node->InitializeComponentBoundEventParams(Prop, Delegate);
    Creator.Finalize();
    return InsertAfter(Node, 1);
}

// Preserve the visual and input chains around the old synchronous sound loads.
static bool RetireSounds(UWidgetBlueprint* BP, int32 Expected)
{
    auto* Old = FindBlueprintGraphByName(BP, OldSound);
    if (!Old) return false;
    TArray<UEdGraph*> Graphs;
    BP->GetAllGraphs(Graphs);
    int32 Removed = 0;
    for (UEdGraph* Graph : Graphs)
    {
        const auto Nodes = Graph->Nodes;
        for (UEdGraphNode* Node : Nodes)
        {
            auto* Call = Cast<UK2Node_CallFunction>(Node);
            if (!Call || Call->FunctionReference.GetMemberName() != OldSound) continue;
            auto* In = Call->FindPin(UEdGraphSchema_K2::PN_Execute);
            auto* Out = Call->FindPin(UEdGraphSchema_K2::PN_Then);
            if (!In || !Out || In->LinkedTo.Num() != 1 || Out->LinkedTo.Num() != 1) return false;
            auto* From = In->LinkedTo[0];
            auto* To = Out->LinkedTo[0];
            Call->DestroyNode();
            if (!GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(From, To)) return false;
            ++Removed;
        }
    }
    if (Expected != Removed) return false;
    FBlueprintEditorUtils::RemoveGraph(BP, Old);
    return true;
}

static void AddFeedbackFunction(UWidgetBlueprint* BP)
{
    const auto* Schema = GetDefault<UEdGraphSchema_K2>();
    UEdGraph* Feedback = FBlueprintEditorUtils::CreateNewGraph(BP, EventName, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph<UFunction>(BP, Feedback, true, nullptr);
    Schema->AddExtraFunctionFlags(Feedback, FUNC_BlueprintCallable | FUNC_Public);
    Schema->MarkFunctionEntryAsEditable(Feedback, true);
    for (UEdGraphNode* Node : Feedback->Nodes)
    {
        if (auto* Entry = Cast<UK2Node_FunctionEntry>(Node))
        {
            FEdGraphPinType Int;
            Int.PinCategory = UEdGraphSchema_K2::PC_Int;
            Entry->CreateUserDefinedPin(TEXT("Cue"), Int, EGPD_Output);
            Entry->ReconstructNode();
        }
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
}

static FString Update(UWidgetBlueprint* BP)
{
    const bool Tile = BP->GetFName() == TEXT("WBP_OSPlusEmoteTile");
    const bool Loadout = BP->GetFName() == TEXT("WBP_OSPlusEmoteLoadout");
    const bool Chip = BP->GetFName() == TEXT("WBP_OSPlusFilterChip");
    const bool Card = BP->GetFName() == TEXT("WBP_OSPlusSlotPickerCard");
    if (!Tile && !Loadout && !Chip && !Card) return TEXT("Unexpected widget");
    if (FindBlueprintGraphByName(BP, EventName)) return TEXT("ok");
    // The picker card derives from the tile and inherits its entry point.
    if (Card)
    {
        auto* Hover = FKismetEditorUtilities::FindBoundEventForComponent(BP, TEXT("OnHovered"), TEXT("HitButton"));
        if (Hover && EventAlreadyCallsFunction(Hover, EventName)) return TEXT("ok");
    }
    BP->Modify();
    if ((Tile || Loadout) && !RetireSounds(BP, Tile ? 1 : 3)) return TEXT("Unexpected sound wiring");
    if (!Card) AddFeedbackFunction(BP);
    auto* Events = FindBlueprintGraphByName(BP, TEXT("EventGraph"));
    if (!Events || BP->Status == BS_Error) return TEXT("Invalid event graph");
    if (Tile)
    {
        // The only tile Tick path was a hover poll. Remove its execution edge
        // and let the UButton track pointer entry instead.
        int32 Polls = 0;
        for (UEdGraphNode* Node : Events->Nodes)
        {
            if (auto* Branch = Cast<UK2Node_IfThenElse>(Node))
            {
                if (ExecPinDirectlySetsVariable(Branch->GetThenPin(), TEXT("OSPlusWasHovered")) &&
                    ExecPinDirectlySetsVariable(Branch->GetElsePin(), TEXT("OSPlusWasHovered")))
                {
                    Branch->FindPin(UEdGraphSchema_K2::PN_Execute)->BreakAllPinLinks();
                    ++Polls;
                }
            }
        }
        if (Polls != 1 || !BindHover(BP, Events, TEXT("TileButton"))) return TEXT("Unexpected tile hover");
    }
    if (Card && !BindHover(BP, Events, TEXT("HitButton"))) return TEXT("Invalid card button");
    if (Chip)
    {
        auto* Click = const_cast<UK2Node_ComponentBoundEvent*>(
            FKismetEditorUtilities::FindBoundEventForComponent(BP, TEXT("OnClicked"), TEXT("Button_41")));
        if (!Click || !InsertAfter(Click, 2) || !BindHover(BP, Events, TEXT("Button_41"))) return TEXT("Invalid chip button");
    }
    if (Loadout)
    {
        // Feedback belongs to the click branches, never to rendering the
        // selected item. Double-click equip bypasses the single-click setter.
        auto* Picker = FindBlueprintGraphByName(BP, TEXT("OSPlus_HandleFooterSlotPickerTick"));
        if (!Picker) return TEXT("Missing picker");
        int32 Clicks = 0;
        for (UEdGraph* Graph : {Events, Picker})
        {
            const auto Nodes = Graph->Nodes;
            for (UEdGraphNode* Node : Nodes)
            {
                auto* Set = Cast<UK2Node_VariableSet>(Node);
                if (!Set) continue;
                const FName Name = Set->GetVarName();
                const bool Selection = Graph == Events &&
                    (Name == TEXT("SelectedSlotIndex") || Name == TEXT("OSPlusLastOwnedClickEmoteId"));
                const bool Open = Graph == Picker && Name == TEXT("SlotPickerOpen") &&
                    Set->FindPin(Name) && Set->FindPin(Name)->DefaultValue.ToBool();
                if (!Selection && !Open) continue;
                if (!InsertAfter(Set, 2)) return TEXT("Invalid selection branch");
                ++Clicks;
            }
        }
        if (Clicks != 3) return TEXT("Unexpected selection wiring");
    }
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return TEXT("Feedback compile failed");
    BP->MarkPackageDirty();
    return UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()}, true) ? TEXT("ok") : TEXT("Save failed");
}

// Load parents before children so that inherited function pins resolve.
inline FString Migrate()
{
    for (auto* Name : {TEXT("EmoteTile"), TEXT("FilterChip"), TEXT("SlotPickerCard"), TEXT("EmoteLoadout")})
    {
        FString Path = FString(TEXT("/Game/Mods/OSPlus/UI/WBP_OSPlus")) + Name;
        auto* BP = Cast<UWidgetBlueprint>(LoadBlueprint(Path));
        if (!BP) return FString::Printf(TEXT("Missing Blueprint %s"), *Path);
        FString Result = Update(BP);
        if (Result != TEXT("ok")) return Path + TEXT(" - ") + Result;
    }
    return TEXT("ok");
}
}
