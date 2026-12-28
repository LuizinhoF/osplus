// The behavior controls publish revisioned intents. Only Lua may commit a
// change, switch a bot's mode, or choose a training inventory.
namespace Behavior
{
struct FAction { const TCHAR* Key; int32 Code; const TCHAR* En; const TCHAR* Pt; };
static const FAction Actions[]={
    {TEXT("OverlayOverlap"),15,nullptr,nullptr},
    {TEXT("OverlayScript"),16,TEXT("Sequence"),TEXT("Sequência")},
    {TEXT("OverlayReactive"),16,TEXT("Reactive Strike"),TEXT("Reação ao Núcleo")},
    {TEXT("OverlayFaster"),17,TEXT("-"),TEXT("-")},
    {TEXT("OverlaySlower"),18,TEXT("+"),TEXT("+")},
    {TEXT("OverlayBotPowers"),19,TEXT("Awakenings"),TEXT("Despertares")},
    {TEXT("OverlayReturn"),20,TEXT("Return to me"),TEXT("Devolver para mim")},
    {TEXT("OverlayAngles"),21,TEXT("Mix angles"),TEXT("Variar os ângulos")},
    {TEXT("OverlayReadPlay"),22,TEXT("Read my movement"),TEXT("Ler meu movimento")}
};

bool Tree(UWidgetBlueprint* P,FString& Errors)
{
    auto* T=P->WidgetTree.Get();
    EnsureState(P,TEXT("OverlayAI"),Int());
    EnsureState(P,TEXT("OverlayReactionMs"),Int());
    EnsureState(P,TEXT("OverlayOverlapActive"),Bool());
    EnsureState(P,TEXT("StudioCanOverlap"),Bool());
    EnsureState(P,TEXT("StudioUndoToken"),Str());
    EnsureState(P,TEXT("StudioUndoName"),Str());
    EnsureState(P,TEXT("StudioUndoAllowed"),Bool());
    Declare(P,TEXT("OSPlus_SetStudioUndoRemoval"),{{TEXT("Token"),Str()},{TEXT("Name"),Str()},{TEXT("Enabled"),Bool()}});
    Declare(P,TEXT("OSPlus_SetStudioStepContext"),{{TEXT("CanOverlap"),Bool()},{TEXT("Timing"),Str()}});
    Declare(P,TEXT("OSPlus_SetStudioWait"),{{TEXT("Index"),Int()},{TEXT("Ms"),Int()}});
    EnsureState(P,TEXT("OverlayBehaviorCanChange"),Bool());
    Declare(P,TEXT("OSPlus_SetBotBehavior"),{{TEXT("AI"),Int()},{TEXT("ReactionMs"),Int()},{TEXT("Overlap"),Bool()},{TEXT("CanChange"),Bool()}});
    Declare(P,TEXT("OSPlus_RefreshBehavior"),{});
    auto Make=[&](const TCHAR* Key,int32 Size=13,int32 Pad=7)
    {
        auto* B=Access::Chip(T,Key,Size);
        CastChecked<UButtonSlot>(B->GetContentSlot())->SetPadding(FMargin(Size==17?19:8,Pad));
        auto Style=B->WidgetStyle;
        Style.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(.01f,.17f,.19f),7.f,Training::Mint,1.f));
        B->SetStyle(Style);
        return B;
    };
    auto* Left=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioTriggerFields")));
    auto* Tools=Widget<UHorizontalBox>(T,TEXT("OverlayBotTools"));
    auto* Place=T->FindWidget(TEXT("BotPlace"));
    Place->RemoveFromParent();
    Training::Put(Tools,Place,true);
    Training::Put(Tools,Make(TEXT("OverlayBotPowers"),12,5),true,4);
    CastChecked<UVerticalBoxSlot>(Left->InsertChildAt(1,Tools))->SetPadding({0,2,4,6});
    auto* Body=CastChecked<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));
    auto* Back=Make(TEXT("OverlayBotBack"));
    CastChecked<UVerticalBoxSlot>(Body->InsertChildAt(Body->GetChildIndex(T->FindWidget(TEXT("PickerBody"))),Back))->SetPadding({0,0,0,5});

    auto* Right=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioActions")));
    auto* Tabs=Widget<UHorizontalBox>(T,TEXT("OverlayBehaviorTabs"));
    CastChecked<UVerticalBoxSlot>(Right->InsertChildAt(0,Tabs))->SetPadding({0,2,0,5});
    Training::Put(Tabs,Make(TEXT("OverlayScript"),13,5),true);
    Training::Put(Tabs,Make(TEXT("OverlayReactive"),13,5),true,5);
    auto* Kinds=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioCompactKinds")));
    Training::Put(Kinds,Make(TEXT("OverlayOverlap"),12,6),true,4);
    // The button is the hit target. The check reflects the last accepted
    // recipe, including a rejected change or an Undo, without a second event.
    auto* Face=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("OverlayOverlapFace")));
    auto* Tick=Widget<UCheckBox>(T,TEXT("StudioWaitForArrival"));
    Tick->SetIsChecked(true);
    Tick->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* TickSlot=CastChecked<UHorizontalBoxSlot>(Face->InsertChildAt(0,Tick));
    TickSlot->SetVerticalAlignment(VAlign_Center);
    TickSlot->SetPadding(FMargin(0,0,5,0));

    auto* Reaction=Widget<UVerticalBox>(T,TEXT("OverlayReaction"));
    Left->AddChildToVerticalBox(Reaction)->SetPadding({0,4,4,0});
    auto* Delay=Label(T,TEXT("OverlayDelayName"),TEXT(""),12);
    Delay->SetColorAndOpacity(Training::Snow);
    Reaction->AddChildToVerticalBox(Delay);
    auto* Row=Widget<UHorizontalBox>(T,TEXT("OverlayDelayRow"));
    Reaction->AddChildToVerticalBox(Row)->SetPadding({0,5,0,10});
    Training::Put(Row,Make(TEXT("OverlayFaster"),17,6));
    auto* Value=OverlayInput(T,TEXT("OverlayReactionValue"),TEXT("180"));
    Value->SetJustification(ETextJustify::Center);
    Value->SetClearKeyboardFocusOnCommit(true);
    Training::Put(Row,Value,true,5);
    Training::Put(Row,Make(TEXT("OverlaySlower"),17,6),false,5);
    auto Hint=[&](UVerticalBox* Column,const TCHAR* Key)
    {
        auto* Text=Label(T,Key,TEXT(""),13);
        Text->SetAutoWrapText(true);Text->SetColorAndOpacity(Training::Snow);
        Column->AddChildToVerticalBox(Text)->SetPadding({0,3,5,2});
    };
    Hint(Reaction,TEXT("OverlayReactionTip"));
    auto* Choices=Widget<UVerticalBox>(T,TEXT("OverlayAIChoices"));
    Right->AddChildToVerticalBox(Choices)->SetPadding({0,6,0,0});
    for(auto& Action:Actions)if(Action.Code>=20)
        Choices->AddChildToVerticalBox(Make(Action.Key,14,10))->SetPadding({0,0,0,6});
    Hint(Choices,TEXT("OverlayShotTip"));
    return true;
}

// Navigation and launch author the shared widgets first. Keep the one
// SequenceScroll and its existing drag/drop and bring-into-view ownership.
void FinalizeInspector(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    if(T->FindWidget(TEXT("StudioUndoRemoval")))return;
    auto Take=[&](const TCHAR* Name){
        auto* Child=T->FindWidget(Name);
        Child->RemoveFromParent();
        return Child;
    };
    auto* Tools=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioBotTools")));
    auto* Settings=Take(TEXT("StudioDetailsToggle"));
    auto* SettingsSlot=CastChecked<UHorizontalBoxSlot>(Tools->InsertChildAt(0,Settings));
    SettingsSlot->SetPadding(FMargin(0,0,6,0));
    SettingsSlot->SetVerticalAlignment(VAlign_Center);
    for(int32 I=0;I<6;++I)
    {
        auto* Chip=CastChecked<UHorizontalBox>(T->FindWidget(*RowName(TEXT("StudioBotChip"),I)));
        auto* Size=CastChecked<USizeBox>(T->FindWidget(*RowName(TEXT("StudioBotSize"),I)));
        Size->SetWidthOverride(158);
        Size->SetHeightOverride(40);
        auto* X=Button(T,*RowName(TEXT("StudioDropBot"),I),TEXT("X"),13);
        X->SetVisibility(ESlateVisibility::Collapsed);
        auto Style=X->WidgetStyle;
        Style.SetNormalPadding(FMargin(6,3));Style.SetPressedPadding(FMargin(6,4,6,2));
        Style.SetNormal(Rounded(FLinearColor(.014f,.059f,.088f),FLinearColor::Transparent,0));
        Style.SetHovered(Rounded(FLinearColor(.32f,.045f,.07f),FLinearColor(.96f,.25f,.36f)));
        X->SetStyle(Style);
        Training::Put(Chip,X,false,4);
    }
    const auto Fill=FSlateChildSize(ESlateSizeRule::Fill);
    for(const TCHAR* Name:{TEXT("StudioActionsSurface"),TEXT("StudioPlanSurface")})
    {
        auto* Slot=CastChecked<UHorizontalBoxSlot>(T->FindWidget(Name)->Slot);
        Slot->SetPadding(FMargin(0));Slot->SetSize(Fill);
    }
    // The roster header survives an empty lineup. Swap its caption for Undo
    // without moving the remaining cards or borrowing the step editor's Undo.
    CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioParking")))->AddChildToVerticalBox(Take(TEXT("BotRemove")));
    auto* Header=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioNavGroup")));
    auto* Undo=Button(T,TEXT("StudioUndoRemoval"),TEXT("Undo removal"),12);
    Undo->SetVisibility(ESlateVisibility::Collapsed);
    auto* UndoSlot=CastChecked<UHorizontalBoxSlot>(Header->InsertChildAt(0,Undo));
    UndoSlot->SetSize(Fill);
    UndoSlot->SetVerticalAlignment(VAlign_Center);
    UndoSlot->SetHorizontalAlignment(HAlign_Left);
    auto UndoStyle=Undo->WidgetStyle;
    UndoStyle.SetNormalPadding(FMargin(9,5));UndoStyle.SetPressedPadding(FMargin(9,6,9,4));
    UndoStyle.SetNormal(Rounded(FLinearColor(.014f,.12f,.145f),FLinearColor(.07f,.67f,.64f),1));
    UndoStyle.SetHovered(Rounded(FLinearColor(.038f,.17f,.225f),Training::Mint,1));
    Undo->SetStyle(UndoStyle);

    auto* Right=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioActions")));
    auto* Tabs=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("OverlayBehaviorTabs")));
    // The mode controls and trigger share one row. Range and timing appear
    // together only for trigger types that need them.
    for(const TCHAR* Name:{TEXT("OverlayScript"),TEXT("OverlayReactive")})
        CastChecked<UHorizontalBoxSlot>(T->FindWidget(Name)->Slot)->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
    auto* When=Widget<UHorizontalBox>(T,TEXT("StudioWhen"));
    Training::Put(Tabs,When,true,17);
    CastChecked<UTextBlock>(T->FindWidget(TEXT("OverlayTriggerHeading")))->SetMinDesiredWidth(0);
    Training::Put(When,Take(TEXT("OverlayTriggerHeadingBand")));
    Training::Put(When,Take(TEXT("OverlayTriggerRow")),true,7);
    auto* Each=Label(T,TEXT("StudioEachEntry"),TEXT(""),13);
    Each->SetColorAndOpacity(Training::Snow);Each->SetJustification(ETextJustify::Right);
    Training::Put(Tabs,Each,true,6);
    auto* Trigger=CastChecked<UVerticalBox>(Take(TEXT("StudioTrigger")));
    Right->InsertChildAt(Right->GetChildIndex(Tabs)+1,Trigger);
    T->FindWidget(TEXT("StudioTriggerRule"))->SetVisibility(ESlateVisibility::Collapsed);
    auto* Range=Take(TEXT("OverlayRangeRow"));
    auto* Delay=Take(TEXT("OverlayTimingRow"));
    auto* Timing=Widget<UHorizontalBox>(T,TEXT("StudioWhenDetails"));
    Trigger->InsertChildAt(0,Timing);
    Training::Put(Timing,Range,true);
    Training::Put(Timing,Delay,true,12);
    auto* Status=Take(TEXT("SequenceStatusText"));
    Right->AddChildToVerticalBox(Status)->SetPadding(FMargin(0,3));
    auto* Choices=CastChecked<UVerticalBox>(T->FindWidget(TEXT("OverlayAIChoices")));
    auto* Aims=Widget<UHorizontalBox>(T,TEXT("StudioAimStyles"));
    Choices->InsertChildAt(0,Aims);
    auto* Heading=Label(T,TEXT("StudioAimHeading"),TEXT("Aim"),13);
    Heading->SetColorAndOpacity(Training::Snow);
    Training::Put(Aims,Heading);
    for(auto& Action:Actions)if(Action.Code>=20)
        Training::Put(Aims,Take(Action.Key),true,6);
    Right->AddChildToVerticalBox(Take(TEXT("OverlayReaction")))->SetPadding(FMargin(0,6));
    // The condition is already visible above the controls.
    T->FindWidget(TEXT("OverlayReactionTip"))->SetVisibility(ESlateVisibility::Collapsed);
    T->FindWidget(TEXT("OverlayShotTip"))->SetVisibility(ESlateVisibility::Collapsed);
    auto* Fields=CastChecked<UVerticalBox>(T->FindWidget(TEXT("SequenceEditorFields")));
    auto* Summary=Label(T,TEXT("StudioTimingSummary"),TEXT(""),12);
    Summary->SetVisibility(ESlateVisibility::Collapsed);
    Summary->SetColorAndOpacity(Training::Snow);
    Summary->SetAutoWrapText(true);
    CastChecked<UVerticalBoxSlot>(Fields->InsertChildAt(0,Summary))->SetPadding(FMargin(4,4,4,2));
}

// Restoring the last bot has no current selection. Bind this command to the
// removal token independently of the selected bot and its sequence generation.
UEdGraphPin* HasUndo(Graph& G)
{
    auto* Present=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
    G.Link(G.Get(TEXT("StudioUndoToken")),G.Pin(Present,TEXT("A")));
    G.Lit(Present,TEXT("B"),TEXT(""));
    return Present->GetReturnValuePin();
}
UEdGraphPin* CanUndo(Graph& G)
{
    auto* Allowed=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("StudioUndoAllowed")),HasUndo(G));
    return G.Binary(TEXT("BooleanAND"),Allowed,G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),OverlayIdle(G)));
}
bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetStudioUndoRemoval")));
        auto* E=G.Set(G.Start(),TEXT("StudioUndoToken"),G.In(TEXT("Token")));
        E=G.Set(E,TEXT("StudioUndoName"),G.In(TEXT("Name")));
        E=G.Set(E,TEXT("StudioUndoAllowed"),G.In(TEXT("Enabled")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBehavior"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetStudioStepContext")));
        auto* E=G.Set(G.Start(),TEXT("StudioCanOverlap"),G.In(TEXT("CanOverlap")));
        E=G.SetText(E,TEXT("StudioTimingSummary"),G.FromString(G.In(TEXT("Timing"))));
        auto* NonEmpty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
        G.Link(G.In(TEXT("Timing")),G.Pin(NonEmpty,TEXT("A")));G.Lit(NonEmpty,TEXT("B"),TEXT(""));
        E=Show(G,E,TEXT("StudioTimingSummary"),NonEmpty->GetReturnValuePin());
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBehavior"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetBotBehavior")));
        auto* E=G.Set(G.Start(),TEXT("OverlayAI"),G.In(TEXT("AI")));
        E=G.Set(E,TEXT("OverlayReactionMs"),G.In(TEXT("ReactionMs")));
        E=OverlaySetNumber(G,E,TEXT("OverlayReactionValue"),G.In(TEXT("ReactionMs")));
        E=G.Set(E,TEXT("OverlayOverlapActive"),G.In(TEXT("Overlap")));
        E=G.Set(E,TEXT("OverlayBehaviorCanChange"),G.In(TEXT("CanChange")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBehavior"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshBehavior")));
        auto* Script=Equal(G,G.Get(TEXT("OverlayAI")),0);
        auto* AI=G.Unary(TEXT("Not_PreBool"),Script);
        auto* Allowed=G.Binary(TEXT("BooleanAND"),OverlayIdle(G),G.Get(TEXT("OverlayBehaviorCanChange")));
        auto* E=G.Visible(G.Start(),G.Get(TEXT("StudioWhat")),TEXT("Collapsed"));
        auto* Editing=G.Binary(TEXT("BooleanAND"),Script,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioWaiting"))));
        for(auto* Id:{TEXT("StudioWhen"),TEXT("StudioTrigger"),TEXT("SequenceScroll"),TEXT("SequenceAddActions")})E=Show(G,E,Id,Editing);
        for(auto* Id:{TEXT("OverlayReaction"),TEXT("OverlayAIChoices"),TEXT("StudioEachEntry")})E=Show(G,E,Id,AI);
        auto* Details=G.Get(TEXT("StudioDetailsOpen"));
        E=Show(G,E,TEXT("StudioPlanSurface"),Details);
        E=Show(G,E,TEXT("StudioActionsSurface"),G.Unary(TEXT("Not_PreBool"),Details));
        auto* Undo=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),HasUndo(G));
        E=Show(G,E,TEXT("StudioUndoRemoval"),Undo);
        E=Show(G,E,TEXT("StudioLineupCaption"),G.Unary(TEXT("Not_PreBool"),Undo));
        E=Show(G,E,TEXT("StudioLineupCaptionAccent"),G.Unary(TEXT("Not_PreBool"),Undo));
        E=G.Enabled(E,G.Get(TEXT("StudioUndoRemoval")),CanUndo(G));
        E=G.SetText(E,TEXT("StudioUndoRemovalLabel"),OverlayLocalized(G,TEXT("Undo removal"),TEXT("Desfazer remoção")));
        auto* UndoTip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("StudioUndoRemoval")));
        auto* Restore=G.ToString(OverlayLocalized(G,TEXT("Restore "),TEXT("Restaurar ")));
        G.Link(G.FromString(Concat(G,Restore,G.Get(TEXT("StudioUndoName")))),G.Pin(UndoTip,TEXT("InToolTipText")));
        E=G.Chain(E,UndoTip);
        E=G.SetText(E,TEXT("StudioEachEntry"),OverlayLocalized(G,TEXT("Each Core entry"),TEXT("A cada entrada do Núcleo")));
        E=G.SetText(E,TEXT("StudioAimHeading"),OverlayLocalized(G,TEXT("Aim"),TEXT("Mira")));
        E=G.SetText(E,TEXT("StudioDetailsToggleLabel"),SelectText(G,Details,
            OverlayLocalized(G,TEXT("Back to behavior"),TEXT("Ver comportamento")),
            OverlayLocalized(G,TEXT("Bot settings"),TEXT("Configurar bot"))));
        E=Show(G,E,TEXT("StudioDetailsToggle"),G.Binary(TEXT("Greater_IntInt"),G.Get(TEXT("StudioRosterCount")),InspectorInteger(G,0)));
        E=Show(G,E,TEXT("OverlayOverlap"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("StudioCanOverlap")),Equal(G,OverlayComboIndex(G,TEXT("SequenceKindInput")),2)));
        for(auto& Action:Actions)
        {
            auto* Can=Allowed;
            if(Action.Code==16)Can=G.Binary(TEXT("BooleanAND"),Can,&Action==&Actions[1]?AI:Script);
            if(Action.Code==17||Action.Code==18)Can=G.Binary(TEXT("BooleanAND"),Can,G.Binary(
                Action.Code==17?TEXT("Greater_IntInt"):TEXT("Less_IntInt"),G.Get(TEXT("OverlayReactionMs")),InspectorInteger(G,Action.Code==17?0:1000)));
            if(Action.Code>=20)Can=G.Binary(TEXT("BooleanAND"),Can,G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("OverlayAI")),Action.Code-19)));
            E=G.Enabled(E,G.Get(Action.Key),Can);
            if(Action.En)E=G.SetText(E,*(FString(Action.Key)+TEXT("Label")),OverlayLocalized(G,Action.En,Action.Pt));
        }
        auto* Name=G.Call(UTextBlock::StaticClass(),TEXT("GetText"),G.Get(TEXT("StudioBotName0")));
        auto* Team=Concat(G,G.ToString(OverlayLocalized(G,TEXT("TEAM "),TEXT("TIME "))),G.ToString(NumberText(G,G.Get(TEXT("StudioSelectedTeam")))));
        auto* Custom=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
        G.Link(G.ToString(Name->GetReturnValuePin()),G.Pin(Custom,TEXT("A")));
        G.Link(G.Get(TEXT("StudioCharacterName")),G.Pin(Custom,TEXT("B")));
        auto* WithName=Concat(G,Concat(G,Team,G.ToString(OverlayLocalized(G,TEXT("   ·   "),TEXT("   ·   ")))),G.ToString(Name->GetReturnValuePin()));
        auto* Single=SelectText(G,Custom->GetReturnValuePin(),G.FromString(WithName),G.FromString(Team));
        E=G.SetText(E,TEXT("StudioWho"),SelectText(G,Equal(G,G.Get(TEXT("StudioRosterCount")),1),Single,
            OverlayLocalized(G,TEXT("BOT"),TEXT("BOT"))));
        auto* UpdateCheck=G.Call(UCheckBox::StaticClass(),TEXT("SetIsChecked"),G.Get(TEXT("StudioWaitForArrival")));
        G.Link(G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayOverlapActive"))),G.Pin(UpdateCheck,TEXT("InIsChecked")));
        E=G.SetText(G.Chain(E,UpdateCheck),TEXT("OverlayOverlapLabel"),OverlayLocalized(G,TEXT("Wait for arrival"),TEXT("Aguardar chegada")));
        E=G.SetText(E,TEXT("OverlayDelayName"),OverlayLocalized(G,TEXT("REACTION TIME (ms)"),TEXT("TEMPO DE REAÇÃO (ms)")));
        E=G.Enabled(E,G.Get(TEXT("OverlayReactionValue")),Allowed);
        E=G.SetText(E,TEXT("OverlayReactionTip"),OverlayLocalized(G,TEXT("Strikes from here each time the Core enters reach. A slow reaction can miss."),TEXT("Rebate ao entrar no alcance. Uma reação lenta pode errar o Núcleo.")));
        auto* Tip=SelectText(G,Equal(G,G.Get(TEXT("OverlayAI")),1),
            OverlayLocalized(G,TEXT("Aims at your position when it strikes."),TEXT("Mira na sua posição ao rebater.")),
            SelectText(G,Equal(G,G.Get(TEXT("OverlayAI")),2),
                OverlayLocalized(G,TEXT("Varies the angle to either side of you."),TEXT("Alterna a mira entre os dois lados.")),
                OverlayLocalized(G,TEXT("Looks for an opening opposite your movement."),TEXT("Procura uma brecha contra o seu movimento."))));
        E=G.SetText(E,TEXT("OverlayShotTip"),Tip);
        auto* Hide=G.Branch(E,AI);
        G.End(G.Visible(Hide->GetThenPin(),G.Get(TEXT("StudioStepStrip")),TEXT("Collapsed")));
        G.End(Hide->GetElsePin());
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,OverlayEvents(P,TEXT("PracticeBehaviorEvents")));
        for(int32 I=0;I<6;++I)
        {
            auto* X=Bound(G,*RowName(TEXT("StudioDropBot"),I),TEXT("OnClicked"));
            auto* E=G.Guard(G.Pin(X,UEdGraphSchema_K2::PN_Then),OverlayIdle(G));
            E=G.Guard(E,G.Get(TEXT("OverlayHost")));
            E=G.Guard(E,G.Get(TEXT("StudioCanEdit")));
            E=G.Guard(E,G.Get(TEXT("BotCanRemove")));
            E=G.Guard(E,G.Binary(TEXT("Greater_IntInt"),G.Get(TEXT("StudioRosterCount")),InspectorInteger(G,I)));
            auto* Same=G.Call(UKismetStringLibrary::StaticClass(),TEXT("EqualEqual_StrStr"));
            G.Link(G.Get(*RowName(TEXT("StudioBotToken"),I)),G.Pin(Same,TEXT("A")));
            G.Link(G.Get(TEXT("BotToken")),G.Pin(Same,TEXT("B")));
            E=G.Guard(E,Same->GetReturnValuePin());
            auto* Remove=G.Own(TEXT("OSPlus_BotRequest"));
            G.Lit(Remove,TEXT("Action"),TEXT("8"));G.Chain(E,Remove);
        }
        auto* Undo=Bound(G,TEXT("StudioUndoRemoval"),TEXT("OnClicked"));
        auto* Restore=G.Guard(G.Pin(Undo,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("IsOpen")));
        Restore=G.Guard(Restore,G.IsKind(G.Get(TEXT("ActiveKind")),6));
        Restore=G.Guard(Restore,CanUndo(G));
        Restore=G.Set(Restore,TEXT("BotPendingRevision"),G.Get(TEXT("SessionRevision")));
        Restore=G.Set(Restore,TEXT("BotPendingToken"),G.Get(TEXT("StudioUndoToken")));
        Restore=G.Set(Restore,TEXT("BotPendingAction"),nullptr,TEXT("14"));
        G.Chain(Restore,G.Own(TEXT("OSPlus_NotifyIntent")));
        for(auto& Action:Actions)
        {
            auto* Click=Bound(G,Action.Key,TEXT("OnClicked"));
            auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("OverlayBehaviorCanChange")));
            auto* Request=G.Own(TEXT("OSPlus_SequenceRequest"));
            G.Lit(Request,TEXT("Action"),*FString::FromInt(Action.Code));
            G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(Request,TEXT("Index")));
            G.Link(G.Get(TEXT("SequenceGeneration")),G.Pin(Request,TEXT("Generation")));
            G.Chain(E,Request);
        }
        auto* Change=Bound(G,TEXT("OverlayReactionValue"),TEXT("OnTextCommitted"));
        auto* Eligible=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayBehaviorCanChange")),
            G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("OverlayAI")),0)));
        auto* Changed=G.Guard(G.Pin(Change,UEdGraphSchema_K2::PN_Then),Eligible);
        auto* Valid=G.Branch(Changed,OverlayValidNumber(G,TEXT("OverlayReactionValue"),0,1000));
        OverlaySetNumber(G,Valid->GetElsePin(),TEXT("OverlayReactionValue"),G.Get(TEXT("OverlayReactionMs")));
        Changed=G.Guard(Valid->GetThenPin(),G.Binary(TEXT("NotEqual_IntInt"),
            OverlayNumber(G,TEXT("OverlayReactionValue")),G.Get(TEXT("OverlayReactionMs"))));
        auto* Timing=G.Own(TEXT("OSPlus_SequenceRequest"));
        G.Lit(Timing,TEXT("Action"),TEXT("23"));
        G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(Timing,TEXT("Index")));
        G.Link(G.Get(TEXT("SequenceGeneration")),G.Pin(Timing,TEXT("Generation")));
        G.Chain(Changed,Timing);
        auto* Back=Bound(G,TEXT("OverlayBotBack"),TEXT("OnClicked"));
        auto* E=G.Guard(G.Pin(Back,UEdGraphSchema_K2::PN_Then),OverlayIdle(G));
        auto* Nav=G.Own(TEXT("OSPlus_OverlayRequest"));G.Lit(Nav,TEXT("Action"),TEXT("28"));
        G.Chain(E,Nav);
        if(!Check(G,Errors))return false;
    }
    return true;
}
}
