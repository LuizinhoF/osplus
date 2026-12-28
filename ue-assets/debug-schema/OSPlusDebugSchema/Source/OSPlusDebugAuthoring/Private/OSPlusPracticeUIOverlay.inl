// Final, additive presentation migration. Lua owns sessions and recipes. These
// cooked widgets own drafts, focus and revisioned intents only; no native DLL is
// needed by the game. Run after the catalog, bot and scenario authorers.
namespace PracticeBotUI {
UEdGraph* OverlayGraph(UBlueprint* P,const TCHAR* Name,std::initializer_list<Arg> Args={})
{ if(!FindGraph(P,Name))return Declare(P,Name,Args);return Reset(P,Name); }
UEdGraph* OverlayEvents(UBlueprint* P,const TCHAR* Name)
{
    UEdGraph* Result=nullptr;for(auto& G:P->UbergraphPages)if(G->GetFName()==Name)Result=G;
    if(!Result){Result=FBlueprintEditorUtils::CreateNewGraph(P,Name,UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());FBlueprintEditorUtils::AddUbergraphPage(P,Result);}
    const auto Nodes=Result->Nodes;for(auto& N:Nodes)FBlueprintEditorUtils::RemoveNode(P,N.Get(),true);return Result;
}
void OverlayMove(UWidgetTree* T,const TCHAR* Name,UVerticalBox* To,float Padding=4)
{ if(auto* W=T->FindWidget(Name)){W->RemoveFromParent();To->AddChildToVerticalBox(W)->SetPadding(FMargin(0,Padding));} }
USizeBox* OverlayColumn(UWidgetTree* T,const TCHAR* Name,UHorizontalBox* Row,float Width,UVerticalBox*& Body)
{
    auto* Size=Widget<USizeBox>(T,Name);Size->SetWidthOverride(Width);Size->SetClipping(EWidgetClipping::ClipToBounds);
    auto* Slot=Row->AddChildToHorizontalBox(Size);Slot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Slot->SetPadding(FMargin(8,0));
    Body=Widget<UVerticalBox>(T,*(FString(Name)+TEXT("Body")));Size->AddChild(Body);return Size;
}
UEditableTextBox* OverlayInput(UWidgetTree* T,const TCHAR* Name,const TCHAR* Initial)
{
    auto* W=Widget<UEditableTextBox>(T,Name);W->SetText(FText::FromString(Initial));if(FString(Name)==TEXT("SequenceNameInput"))W->SetHintText(FText::FromString(TEXT("Bot name")));W->SetClearKeyboardFocusOnCommit(false);
    auto S=W->WidgetStyle;S.SetFont(Font(14));S.SetPadding(FMargin(9,7));
    S.SetBackgroundImageNormal(Rounded(FLinearColor(.012f,.025f,.042f),FLinearColor(.16f,.28f,.36f)));
    S.SetBackgroundImageHovered(Rounded(FLinearColor(.025f,.06f,.085f),FLinearColor(.21f,.52f,.57f)));
    S.SetBackgroundImageFocused(Rounded(FLinearColor(.018f,.045f,.065f),FLinearColor(.2f,.85f,.74f),2));
    S.SetForegroundColor(FLinearColor(.91f,.96f,1));S.SetFocusedForegroundColor(FLinearColor(.91f,.96f,1));W->WidgetStyle=S;return W;
}
void OverlayOptions(UComboBoxString* W,std::initializer_list<const TCHAR*> Options)
{
    // AddOption alone updates only the transient Slate-facing array. The
    // template must also retain DefaultOptions for cooked/duplicated widgets.
    auto* Property=FindFProperty<FArrayProperty>(UComboBoxString::StaticClass(),TEXT("DefaultOptions"));check(Property);auto* Inner=CastFieldChecked<FStrProperty>(Property->Inner);FScriptArrayHelper Values(Property,Property->ContainerPtrToValuePtr<void>(W));Values.EmptyValues();W->ClearOptions();
    for(const TCHAR* O:Options){const int32 Index=Values.AddValue();Inner->SetPropertyValue(Values.GetRawPtr(Index),O);W->AddOption(O);}W->SetSelectedIndex(0);
}
UComboBoxString* OverlayCombo(UWidgetTree* T,const TCHAR* Name,std::initializer_list<const TCHAR*> Options)
{
    auto* W=Widget<UComboBoxString>(T,Name);W->Font=Font(14);W->ContentPadding=FMargin(9,7);W->MaxListHeight=280;W->EnableGamepadNavigationMode=true;
    auto Style=W->WidgetStyle;auto ButtonStyle=Style.ComboButtonStyle.ButtonStyle;
    ButtonStyle.SetNormal(Rounded(FLinearColor(.022f,.037f,.059f),FLinearColor(.075f,.12f,.17f)));
    ButtonStyle.SetHovered(Rounded(FLinearColor(.035f,.10f,.13f),FLinearColor(.16f,.85f,.74f),2));
    ButtonStyle.SetPressed(Rounded(FLinearColor(.028f,.16f,.17f),FLinearColor(.3f,1,.83f),2));
    ButtonStyle.SetDisabled(Rounded(FLinearColor(.013f,.023f,.038f),FLinearColor(.035f,.055f,.08f)));
    Style.ComboButtonStyle.SetButtonStyle(ButtonStyle);Style.ComboButtonStyle.SetMenuBorderBrush(Rounded(FLinearColor(.013f,.026f,.045f),FLinearColor(.20f,.34f,.42f)));W->WidgetStyle=Style;W->ForegroundColor=FLinearColor(.91f,.96f,1);
    auto Item=W->ItemStyle;Item.SetEvenRowBackgroundBrush(Rounded(FLinearColor(.013f,.026f,.045f),FLinearColor::Transparent,0));Item.SetOddRowBackgroundBrush(Item.EvenRowBackgroundBrush);Item.SetEvenRowBackgroundHoveredBrush(Rounded(FLinearColor(.035f,.10f,.13f),FLinearColor::Transparent,0));Item.SetOddRowBackgroundHoveredBrush(Item.EvenRowBackgroundHoveredBrush);Item.SetActiveBrush(Rounded(FLinearColor(.025f,.12f,.13f),FLinearColor(.10f,.72f,.65f)));Item.SetInactiveBrush(Item.ActiveBrush);W->ItemStyle=Item;
    OverlayOptions(W,Options);return W;
}
UEdGraphPin* OverlayText(Graph& G,UEdGraphPin* E,const TCHAR* Name,const TCHAR* Value)
{ auto* C=G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.Get(Name));G.Lit(C,TEXT("InText"),Value);return G.Chain(E,C); }
UEdGraphPin* OverlayNumber(Graph& G,const TCHAR* WidgetName)
{ auto* Get=G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(WidgetName));auto* N=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Conv_StringToInt"));G.Link(G.ToString(Get->GetReturnValuePin()),G.Pin(N,TEXT("InString")));return N->GetReturnValuePin(); }
UEdGraphPin* OverlayComboIndex(Graph& G,const TCHAR* WidgetName)
{ return G.Call(UComboBoxString::StaticClass(),TEXT("GetSelectedIndex"),G.Get(WidgetName))->GetReturnValuePin(); }
UEdGraphPin* OverlayValidNumber(Graph& G,const TCHAR* Name,int32 Minimum,UEdGraphPin* Maximum)
{
    auto* Text=G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(Name));auto* Trim=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Trim"));G.Link(G.ToString(Text->GetReturnValuePin()),G.Pin(Trim,TEXT("SourceString")));auto* Tail=G.Call(UKismetStringLibrary::StaticClass(),TEXT("TrimTrailing"));G.Link(Trim->GetReturnValuePin(),G.Pin(Tail,TEXT("SourceString")));
    auto* Numeric=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsNumeric"));G.Link(Tail->GetReturnValuePin(),G.Pin(Numeric,TEXT("SourceString")));auto* Decimal=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Contains"));G.Link(Tail->GetReturnValuePin(),G.Pin(Decimal,TEXT("SearchIn")));G.Lit(Decimal,TEXT("Substring"),TEXT("."));
    auto* Length=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Len"));G.Link(Tail->GetReturnValuePin(),G.Pin(Length,TEXT("S")));auto* Short=G.Call(UKismetMathLibrary::StaticClass(),TEXT("LessEqual_IntInt"));G.Link(Length->GetReturnValuePin(),G.Pin(Short,TEXT("A")));G.Lit(Short,TEXT("B"),TEXT("9"));
    auto* Value=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Conv_StringToInt"));G.Link(Tail->GetReturnValuePin(),G.Pin(Value,TEXT("InString")));auto* Min=G.Call(UKismetMathLibrary::StaticClass(),TEXT("GreaterEqual_IntInt"));G.Link(Value->GetReturnValuePin(),G.Pin(Min,TEXT("A")));G.Lit(Min,TEXT("B"),*FString::FromInt(Minimum));auto* Max=G.Binary(TEXT("LessEqual_IntInt"),Value->GetReturnValuePin(),Maximum);
    return G.Binary(TEXT("BooleanAND"),G.Binary(TEXT("BooleanAND"),Numeric->GetReturnValuePin(),G.Unary(TEXT("Not_PreBool"),Decimal->GetReturnValuePin())),G.Binary(TEXT("BooleanAND"),Short->GetReturnValuePin(),G.Binary(TEXT("BooleanAND"),Min->GetReturnValuePin(),Max)));
}
UEdGraphPin* OverlayValidNumber(Graph& G,const TCHAR* Name,int32 Minimum,int32 Maximum)
{auto* Max=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Lit(Max,TEXT("A"),*FString::FromInt(Maximum));G.Lit(Max,TEXT("B"),TEXT("0"));return OverlayValidNumber(G,Name,Minimum,Max->GetReturnValuePin());}
UEdGraphPin* OverlaySetNumber(Graph& G,UEdGraphPin* E,const TCHAR* WidgetName,UEdGraphPin* Value)
{ auto* C=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(WidgetName));G.Link(NumberText(G,Value),G.Pin(C,TEXT("InText")));return G.Chain(E,C); }
UEdGraphPin* OverlaySetCombo(Graph& G,UEdGraphPin* E,const TCHAR* WidgetName,UEdGraphPin* Value)
{ auto* C=G.Call(UComboBoxString::StaticClass(),TEXT("SetSelectedIndex"),G.Get(WidgetName));G.Link(Value,G.Pin(C,TEXT("Index")));return G.Chain(E,C); }
UEdGraphPin* OverlayPage(Graph& G)
{return G.Binary(TEXT("BooleanOR"),G.IsKind(G.Get(TEXT("ActiveKind")),3),G.IsKind(G.Get(TEXT("ActiveKind")),6));}
namespace PracticeNav
{
struct FSetupTab
{
    const TCHAR* Key;
    uint8 Kind;
    int32 Intent;
    int32 Mark;
    const TCHAR* En;
    const TCHAR* Pt;
};
const FSetupTab Tabs[]={
    {TEXT("StudioTabArena"),3,41,12,TEXT("Arena"),TEXT("Arena")},
    {TEXT("StudioTabBots"),6,42,1,TEXT("Bots"),TEXT("Bots")},
    {TEXT("StudioTabDrills"),7,43,8,TEXT("Drills"),TEXT("Exercícios")},
    {TEXT("StudioTabSaved"),8,44,-1,TEXT("Saved"),TEXT("Salvos")}
};
// Saved details, name entry and confirmations have their own Back route.
// Do not let a delayed tab click abandon a draft or a picker operation.
UEdGraphPin* HasTabs(Graph& G)
{
    auto* Kind=G.Get(TEXT("ActiveKind"));
    auto* Library=G.Binary(TEXT("BooleanAND"),G.IsKind(Kind,8),G.Get(TEXT("OverlayBrowsing")));
    auto* Page=G.Binary(TEXT("BooleanOR"),OverlayPage(G),G.Binary(TEXT("BooleanOR"),G.IsKind(Kind,7),Library));
    auto* Host=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),G.Get(TEXT("IsOpen")));
    return G.Binary(TEXT("BooleanAND"),Page,Host);
}
}
UK2Node_SetFieldsInStruct* OverlayFields(Graph& G,UScriptStruct* Struct,std::initializer_list<const TCHAR*> Members)
{
    FGraphNodeCreator<UK2Node_SetFieldsInStruct> NC(*G.G);auto* N=NC.CreateNode();N->StructType=Struct;NC.Finalize();
    for(auto& P:N->ShowPinForProperties){P.bShowPin=false;for(const TCHAR* M:Members)if(P.PropertyName==M)P.bShowPin=true;}N->ReconstructNode();return N;
}
UEdGraphPin* OverlayField(Graph& G,UScriptStruct* Struct,UEdGraphPin* Value,const TCHAR* Field)
{FGraphNodeCreator<UK2Node_BreakStruct> NC(*G.G);auto* N=NC.CreateNode();N->StructType=Struct;NC.Finalize();G.Link(Value,G.Pin(N,Struct->GetFName()));return G.Pin(N,Field);}
UEdGraphPin* OverlayFont(Graph& G,UEdGraphPin* E,UEdGraphPin* Original,UEdGraphPin*& Result)
{
    auto* F=OverlayFields(G,FSlateFontInfo::StaticStruct(),{TEXT("FontObject"),TEXT("TypefaceFontName")});G.Link(E,G.Pin(F,UEdGraphSchema_K2::PN_Execute));G.Link(Original,G.Pin(F,TEXT("StructRef")));G.Link(G.Get(TEXT("BodyFont")),G.Pin(F,TEXT("FontObject")));G.Lit(F,TEXT("TypefaceFontName"),TEXT("None"));Result=G.Pin(F,TEXT("StructOut"));return G.Pin(F,UEdGraphSchema_K2::PN_Then);
}
UEdGraphPin* OverlayInputFont(Graph& G,UEdGraphPin* E,const TCHAR* Name)
{
    auto* W=G.Get(Name);auto* Original=G.Get(TEXT("WidgetStyle"),UEditableTextBox::StaticClass(),W);auto* TextStyle=OverlayField(G,FEditableTextBoxStyle::StaticStruct(),Original,TEXT("TextStyle"));UEdGraphPin* Font=nullptr;E=OverlayFont(G,E,OverlayField(G,FTextBlockStyle::StaticStruct(),TextStyle,TEXT("Font")),Font);
    auto* Text=OverlayFields(G,FTextBlockStyle::StaticStruct(),{TEXT("Font")});G.Link(E,G.Pin(Text,UEdGraphSchema_K2::PN_Execute));G.Link(TextStyle,G.Pin(Text,TEXT("StructRef")));G.Link(Font,G.Pin(Text,TEXT("Font")));
    auto* Style=OverlayFields(G,FEditableTextBoxStyle::StaticStruct(),{TEXT("TextStyle")});G.Link(G.Pin(Text,UEdGraphSchema_K2::PN_Then),G.Pin(Style,UEdGraphSchema_K2::PN_Execute));G.Link(Original,G.Pin(Style,TEXT("StructRef")));G.Link(G.Pin(Text,TEXT("StructOut")),G.Pin(Style,TEXT("TextStyle")));return G.Set(G.Pin(Style,UEdGraphSchema_K2::PN_Then),TEXT("WidgetStyle"),G.Pin(Style,TEXT("StructOut")),nullptr,UEditableTextBox::StaticClass(),W);
}

bool OverlayTree(UWidgetBlueprint* P,FString& Errors)
{
    auto* T=P->WidgetTree.Get();auto* Canvas=Cast<UCanvasPanel>(T->FindWidget(TEXT("DesktopRoot")));
    auto* Body=Cast<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));auto* Setup=Cast<UVerticalBox>(T->FindWidget(TEXT("SetupPanel")));
    auto* Bots=Cast<UVerticalBox>(T->FindWidget(TEXT("BotRulesPanel")));auto* Original=Cast<UVerticalBox>(T->FindWidget(TEXT("PracticeRoot")));
    if(!Canvas||!Body||!Setup||!Bots||!Original||!T->FindWidget(TEXT("ScenarioControls"))){Errors+=TEXT("complete saved Practice UI required; ");return false;}
    if(auto* CloseLabel=Cast<UTextBlock>(T->FindWidget(TEXT("CloseButtonLabel"))))CloseLabel->SetText(FText::FromString(TEXT("X")));
    for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("SequenceUpLabel"),TEXT("UP")),{TEXT("SequenceDownLabel"),TEXT("DOWN")}})if(auto* Text=Cast<UTextBlock>(T->FindWidget(Pair.Key)))Text->SetText(FText::FromString(Pair.Value));
    if(T->FindWidget(TEXT("OverlayHUD")))
    {
        if(auto* DockLabel=Cast<UTextBlock>(T->FindWidget(TEXT("OverlayDockLabel")))){DockLabel->SetText(FText::FromString(TEXT("LEFT")));DockLabel->SetFont(Font(11));}
        OverlayOptions(CastChecked<UComboBoxString>(T->FindWidget(TEXT("OverlayTriggerInput"))),{TEXT("Start"),TEXT("After delay"),TEXT("When I Strike"),TEXT("When I use Primary"),TEXT("When I use Secondary"),TEXT("When I use Special"),TEXT("Core enters range"),TEXT("Core about to leave")});
        for(const TCHAR* N:{TEXT("OverlayRangeInput"),TEXT("SequenceActionInput")})OverlayOptions(CastChecked<UComboBoxString>(T->FindWidget(N)),{TEXT("Strike"),TEXT("Primary"),TEXT("Secondary"),TEXT("Special")});
        OverlayOptions(CastChecked<UComboBoxString>(T->FindWidget(TEXT("SequenceKindInput"))),{TEXT("Action"),TEXT("Wait"),TEXT("Move")});OverlayOptions(CastChecked<UComboBoxString>(T->FindWidget(TEXT("SequenceTargetInput"))),{TEXT("Me"),TEXT("Core"),TEXT("Marked point")});return true;
    }
    Canvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    auto* HUD=Widget<UHorizontalBox>(T,TEXT("OverlayHUD"));HUD->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    auto* H=Canvas->AddChildToCanvas(HUD);H->SetAnchors(FAnchors(1,0));H->SetAlignment(FVector2D(1,0));H->SetPosition(FVector2D(-24,24));H->SetAutoSize(true);H->SetZOrder(4);
    auto* Entry=T->FindWidget(TEXT("EntryButton"));Entry->RemoveFromParent();HUD->AddChildToHorizontalBox(Entry)->SetPadding(FMargin(3,0));
    for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("OverlayEdit"),TEXT("SET UP")),{TEXT("OverlayStart"),TEXT("START")},{TEXT("OverlayRetry"),TEXT("RETRY")},{TEXT("OverlayQueue"),TEXT("QUEUE")},{TEXT("OverlayFriends"),TEXT("FRIENDS")}})
        HUD->AddChildToHorizontalBox(Button(T,Pair.Key,Pair.Value,12))->SetPadding(FMargin(3,0));
    auto* Phase=Label(T,TEXT("OverlayPhaseText"),TEXT("PRACTICE"),16);Phase->SetFont(Font(16,true));Phase->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* PH=Canvas->AddChildToCanvas(Phase);PH->SetPosition(FVector2D(26,28));PH->SetAutoSize(true);PH->SetZOrder(3);
    auto* PhaseStatus=Label(T,TEXT("OverlayStatusText"),TEXT(""),11);PhaseStatus->SetAutoWrapText(true);PhaseStatus->SetColorAndOpacity(FLinearColor(.7f,.86f,.91f));PhaseStatus->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* StatusSize=Widget<USizeBox>(T,TEXT("OverlayStatusSize"));StatusSize->SetWidthOverride(350);StatusSize->SetVisibility(ESlateVisibility::HitTestInvisible);StatusSize->AddChild(PhaseStatus);auto* PS=Canvas->AddChildToCanvas(StatusSize);PS->SetPosition(FVector2D(26,53));PS->SetAutoSize(true);PS->SetZOrder(3);
    auto* Warmup=Widget<UHorizontalBox>(T,TEXT("OverlayWarmup"));Warmup->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    auto* WS=Canvas->AddChildToCanvas(Warmup);WS->SetAnchors(FAnchors(1,1));WS->SetAlignment(FVector2D(1,1));WS->SetPosition(FVector2D(-24,-24));WS->SetAutoSize(true);WS->SetZOrder(4);
    for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("OverlayCooldowns"),TEXT("RESET COOLDOWNS")),{TEXT("OverlayEnergy"),TEXT("FILL ENERGY")},{TEXT("OverlayCore"),TEXT("RESPAWN CORE")}})
        Warmup->AddChildToHorizontalBox(Button(T,Pair.Key,Pair.Value,10))->SetPadding(FMargin(3,0));
    auto* RootSlot=CastChecked<UCanvasPanelSlot>(Original->Slot);RootSlot->SetPosition(FVector2D(-24,76));RootSlot->SetZOrder(2);
    auto* Popover=CastChecked<UBorder>(T->FindWidget(TEXT("Popover")));Popover->SetPadding(FMargin(16,12));Popover->SetBrush(Rounded(FLinearColor(.013f,.026f,.045f,.985f),FLinearColor(.20f,.34f,.42f)));
    auto* Header=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("Header")));auto* Close=T->FindWidget(TEXT("CloseButton"));Close->RemoveFromParent();
    Header->AddChildToHorizontalBox(Button(T,TEXT("OverlayDock"),TEXT("LEFT"),11))->SetPadding(FMargin(4,0));Header->AddChildToHorizontalBox(Close);
    auto* Height=Widget<USizeBox>(T,TEXT("OverlayWorkspaceSize"));Height->SetHeightOverride(440);Height->SetVisibility(ESlateVisibility::Collapsed);
    auto* Work=Widget<UHorizontalBox>(T,TEXT("OverlayWorkspace"));Height->AddChild(Work);Body->InsertChildAt(Body->GetChildIndex(Setup),Height);
    Setup->RemoveFromParent();Bots->RemoveFromParent();
    auto* RosterSize=Widget<USizeBox>(T,TEXT("OverlayRosterSize"));RosterSize->SetWidthOverride(280);Work->AddChildToHorizontalBox(RosterSize)->SetPadding(FMargin(0,0,16,0));RosterSize->AddChild(Setup);
    auto* BotSlot=Work->AddChildToHorizontalBox(Bots);BotSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* ListSize=CastChecked<USizeBox>(T->FindWidget(TEXT("SetupListSize")));ListSize->SetMaxDesiredHeight(330);ListSize->SetMinDesiredHeight(180);
    CastChecked<UVerticalBoxSlot>(ListSize->Slot)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* RosterHeader=Label(T,TEXT("OverlayRosterHeading"),TEXT("PLAYERS & BOTS"),14);Setup->InsertChildAt(0,RosterHeader);
    auto* Overtime=T->FindWidget(TEXT("SetupOvertime"));Overtime->RemoveFromParent();Setup->AddChildToVerticalBox(Overtime)->SetPadding(FMargin(0,8,0,0));
    // Resolve old controls before detaching: FindWidget follows attached trees.
    TMap<FName,UWidget*> Old;TArray<UWidget*> All;T->GetAllWidgets(All);for(auto* W:All)Old.Add(W->GetFName(),W);
    const auto BotChildren=Bots->GetAllChildren();Bots->ClearChildren();
    auto* Columns=Widget<UHorizontalBox>(T,TEXT("SequenceColumns"));
    Bots->AddChildToVerticalBox(Columns)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    UVerticalBox* Sequence=nullptr;UVerticalBox* Editor=nullptr;OverlayColumn(T,TEXT("SequenceColumn"),Columns,350,Sequence);auto* EditorSize=OverlayColumn(T,TEXT("SequenceEditorColumn"),Columns,330,Editor);
    Editor->RemoveFromParent();auto* EditorScroll=Widget<UScrollBox>(T,TEXT("SequenceEditorScroll"));EditorScroll->SetScrollbarThickness(FVector2D(4,4));EditorSize->AddChild(EditorScroll);EditorScroll->AddChild(Editor);
    auto MoveOld=[&](const TCHAR* Name,UVerticalBox* To,float Padding=3){if(auto* W=Old.FindRef(Name)){W->RemoveFromParent();To->AddChildToVerticalBox(W)->SetPadding(FMargin(0,Padding));}};
    MoveOld(TEXT("BotRulesName"),Sequence,0);
    auto* Trigger=Widget<UHorizontalBox>(T,TEXT("OverlayTriggerRow"));Sequence->AddChildToVerticalBox(Trigger)->SetPadding(FMargin(0,8,0,5));Trigger->AddChildToHorizontalBox(Label(T,TEXT("OverlayTriggerHeading"),TEXT("WHEN"),11))->SetVerticalAlignment(VAlign_Center);auto* TriggerSlot=Trigger->AddChildToHorizontalBox(OverlayCombo(T,TEXT("OverlayTriggerInput"),{TEXT("Start"),TEXT("After delay"),TEXT("When I Strike"),TEXT("When I use Primary"),TEXT("When I use Secondary"),TEXT("When I use Special"),TEXT("Core enters range"),TEXT("Core about to leave")}));TriggerSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TriggerSlot->SetPadding(FMargin(10,0,0,0));
    auto* Range=Widget<UHorizontalBox>(T,TEXT("OverlayRangeRow"));Sequence->AddChildToVerticalBox(Range)->SetPadding(FMargin(0,3));Range->AddChildToHorizontalBox(Label(T,TEXT("OverlayRangeHeading"),TEXT("RANGE"),11))->SetVerticalAlignment(VAlign_Center);auto* RangeSlot=Range->AddChildToHorizontalBox(OverlayCombo(T,TEXT("OverlayRangeInput"),{TEXT("Strike"),TEXT("Primary"),TEXT("Secondary"),TEXT("Special")}));RangeSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));RangeSlot->SetPadding(FMargin(10,0,0,0));
    auto* Timing=Widget<UHorizontalBox>(T,TEXT("OverlayTimingRow"));Sequence->AddChildToVerticalBox(Timing)->SetPadding(FMargin(0,3));Timing->AddChildToHorizontalBox(Label(T,TEXT("OverlayTimingHeading"),TEXT("DELAY (ms)"),11))->SetVerticalAlignment(VAlign_Center);auto* TimingSlot=Timing->AddChildToHorizontalBox(OverlayInput(T,TEXT("OverlayTimingInput"),TEXT("0")));TimingSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TimingSlot->SetPadding(FMargin(10,0,0,0));
    MoveOld(TEXT("BotRangeStatus"),Sequence,2);
    Sequence->AddChildToVerticalBox(Label(T,TEXT("SequenceHeading"),TEXT("SEQUENCE"),12))->SetPadding(FMargin(0,8,0,5));
    auto* SeqScroll=Widget<UScrollBox>(T,TEXT("SequenceScroll"));SeqScroll->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible);SeqScroll->SetScrollbarThickness(FVector2D(5,5));
    Sequence->AddChildToVerticalBox(SeqScroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* SeqRows=Widget<UVerticalBox>(T,TEXT("SequenceRows"));SeqScroll->AddChild(SeqRows);
    auto* Add=Widget<UHorizontalBox>(T,TEXT("SequenceAddActions"));Sequence->AddChildToVerticalBox(Add)->SetPadding(FMargin(0,7,0,4));
    for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("SequenceAddAction"),TEXT("+ ACTION")),{TEXT("SequenceAddWait"),TEXT("+ WAIT")},{TEXT("SequenceUndo"),TEXT("UNDO")}}){auto* S=Add->AddChildToHorizontalBox(Button(T,Pair.Key,Pair.Value,11));S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));S->SetPadding(FMargin(2,0));}
    auto* SeqStatus=Label(T,TEXT("SequenceStatusText"),TEXT(""),11);SeqStatus->SetAutoWrapText(true);SeqStatus->SetColorAndOpacity(FLinearColor(.66f,.83f,.88f));Sequence->AddChildToVerticalBox(SeqStatus)->SetPadding(FMargin(0,4));
    auto* Naming=Widget<UHorizontalBox>(T,TEXT("SequenceNameRow"));Editor->AddChildToVerticalBox(Naming)->SetPadding(FMargin(0,0,0,12));Naming->AddChildToHorizontalBox(OverlayInput(T,TEXT("SequenceNameInput"),TEXT("Training bot")))->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Naming->AddChildToHorizontalBox(Button(T,TEXT("SequenceRename"),TEXT("RENAME"),10))->SetPadding(FMargin(6,0,0,0));
    Editor->AddChildToVerticalBox(Label(T,TEXT("SequenceEditorTitle"),TEXT("SELECT A STEP"),15))->SetPadding(FMargin(0,0,0,10));
    auto* Fields=Widget<UVerticalBox>(T,TEXT("SequenceEditorFields"));Editor->AddChildToVerticalBox(Fields);
    auto Field=[&](const TCHAR* Name,const TCHAR* Text,UWidget* Input){Fields->AddChildToVerticalBox(Label(T,Name,Text,11))->SetPadding(FMargin(0,6,0,4));Fields->AddChildToVerticalBox(Input);};
    Field(TEXT("SequenceKindHeading"),TEXT("TYPE"),OverlayCombo(T,TEXT("SequenceKindInput"),{TEXT("Action"),TEXT("Wait"),TEXT("Move")}));
    Field(TEXT("SequenceActionHeading"),TEXT("ACTION"),OverlayCombo(T,TEXT("SequenceActionInput"),{TEXT("Strike"),TEXT("Primary"),TEXT("Secondary"),TEXT("Special")}));
    Field(TEXT("SequenceTargetHeading"),TEXT("AIM"),OverlayCombo(T,TEXT("SequenceTargetInput"),{TEXT("Me"),TEXT("Core"),TEXT("Marked point")}));
    Field(TEXT("SequenceDurationHeading"),TEXT("WAIT (ms)"),OverlayInput(T,TEXT("SequenceDurationInput"),TEXT("250")));
    auto* WaitNote=Label(T,TEXT("SequenceWaitNote"),TEXT("Wait after the previous action starts"),10);WaitNote->SetAutoWrapText(true);WaitNote->SetColorAndOpacity(FLinearColor(.6f,.75f,.82f));Fields->AddChildToVerticalBox(WaitNote)->SetPadding(FMargin(0,4));
    Fields->AddChildToVerticalBox(Button(T,TEXT("SequenceApply"),TEXT("APPLY STEP"),12))->SetPadding(FMargin(0,8));
    auto* RowActions=Widget<UHorizontalBox>(T,TEXT("SequenceRowActions"));Editor->AddChildToVerticalBox(RowActions);
    for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("SequenceUp"),TEXT("UP")),{TEXT("SequenceDown"),TEXT("DOWN")},{TEXT("SequenceDuplicate"),TEXT("DUPLICATE")},{TEXT("SequenceRemove"),TEXT("REMOVE")}}){auto* S=RowActions->AddChildToHorizontalBox(Button(T,Pair.Key,Pair.Value,10));S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));S->SetPadding(FMargin(2,0));}
    auto* Position=Widget<UHorizontalBox>(T,TEXT("SequencePositionRow"));Editor->AddChildToVerticalBox(Position)->SetPadding(FMargin(0,8));
    Position->AddChildToHorizontalBox(Label(T,TEXT("SequencePositionLabel"),TEXT("POSITION"),10))->SetVerticalAlignment(VAlign_Center);
    auto* IndexSize=Widget<USizeBox>(T,TEXT("SequencePositionSize"));IndexSize->SetWidthOverride(60);IndexSize->AddChild(OverlayInput(T,TEXT("SequencePositionInput"),TEXT("1")));Position->AddChildToHorizontalBox(IndexSize)->SetPadding(FMargin(8,0));
    Position->AddChildToHorizontalBox(Button(T,TEXT("SequenceMove"),TEXT("MOVE"),10))->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    MoveOld(TEXT("BotPlacementActions"),Editor,8);MoveOld(TEXT("BotTeamControls"),Editor,5);MoveOld(TEXT("BotRunActions"),Editor,3);
    // Keep old named controls serialized for their existing graph/font contracts.
    auto* Legacy=Widget<UVerticalBox>(T,TEXT("OverlayLegacy"));Legacy->SetVisibility(ESlateVisibility::Collapsed);Body->AddChildToVerticalBox(Legacy);
    for(auto* W:BotChildren)if(!W->GetParent())Legacy->AddChildToVerticalBox(W);
    for(const TCHAR* N:{TEXT("SetupHelp"),TEXT("SetupBindingsHint"),TEXT("CloseHint"),TEXT("SetupActions"),TEXT("SetupArena")})if(auto* W=T->FindWidget(N))W->SetVisibility(ESlateVisibility::Collapsed);
    auto* Scenario=T->FindWidget(TEXT("ScenarioControls"));Scenario->RemoveFromParent();Legacy->AddChildToVerticalBox(Scenario);
    auto* Footer=Widget<UHorizontalBox>(T,TEXT("OverlayFooter"));Body->AddChildToVerticalBox(Footer)->SetPadding(FMargin(0,10,0,0));
    for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("OverlaySave"),TEXT("SAVE STARTING STATE")),{TEXT("OverlayStartFooter"),TEXT("START")},{TEXT("OverlayRetryFooter"),TEXT("RETRY")}}){auto* S=Footer->AddChildToHorizontalBox(Button(T,Pair.Key,Pair.Value,12));S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));S->SetPadding(FMargin(3,0));}
    return true;
}

void DeclareOverlay(UWidgetBlueprint* P)
{
    for(const TCHAR* N:{TEXT("OverlayHost"),TEXT("OverlayPaused"),TEXT("OverlayCanEdit"),TEXT("OverlayCanStart"),TEXT("OverlayCanRetry"),TEXT("OverlayCanSave"),TEXT("OverlayBusy"),TEXT("OverlayPortuguese"),TEXT("OverlayDockLeft"),TEXT("OverlayPublishing"),TEXT("SequenceCanEdit"),TEXT("SequenceCanUndo"),TEXT("SequencePublishing")})EnsureState(P,N,Bool());
    for(const TCHAR* N:{TEXT("OverlayPendingAction"),TEXT("OverlayPendingRevision"),TEXT("SequenceCount"),TEXT("SequenceSelectedIndex"),TEXT("SequenceGeneration"),TEXT("SequenceKind"),TEXT("SequenceActionSlot"),TEXT("SequenceTarget"),TEXT("SequenceDurationMs"),TEXT("SequencePendingAction"),TEXT("SequencePendingRevision"),TEXT("SequencePendingGeneration"),TEXT("SequencePendingIndex"),TEXT("SequencePendingKind"),TEXT("SequencePendingActionSlot"),TEXT("SequencePendingTarget"),TEXT("SequencePendingDurationMs"),TEXT("SequencePendingDestinationIndex")})EnsureState(P,N,Int());
    for(const TCHAR* N:{TEXT("OverlayPhase"),TEXT("OverlayQueueValue"),TEXT("OverlayStatus"),TEXT("SequenceToken"),TEXT("SequencePendingToken"),TEXT("SequencePendingName")})EnsureState(P,N,Str());
    if(!FindGraph(P,TEXT("OSPlus_SetOverlayState")))Declare(P,TEXT("OSPlus_SetOverlayState"),{{TEXT("Host"),Bool()},{TEXT("Paused"),Bool()},{TEXT("CanEdit"),Bool()},{TEXT("CanStart"),Bool()},{TEXT("CanRetry"),Bool()},{TEXT("CanSave"),Bool()},{TEXT("Busy"),Bool()},{TEXT("Phase"),Str()},{TEXT("QueueLabel"),Str()},{TEXT("Status"),Str()},{TEXT("Portuguese"),Bool()}});
    if(!FindGraph(P,TEXT("OSPlus_OverlayRequest")))Declare(P,TEXT("OSPlus_OverlayRequest"),{{TEXT("Action"),Int()}});
    if(!FindGraph(P,TEXT("OSPlus_OverlayRuleChoice")))Declare(P,TEXT("OSPlus_OverlayRuleChoice"),{{TEXT("Kind"),Int()}});
    if(!FindGraph(P,TEXT("OSPlus_OverlayGenerateChoice"))){auto Result=Obj(UWidget::StaticClass());Declare(P,TEXT("OSPlus_OverlayGenerateChoice"),{{TEXT("Item"),Str()}},&Result);}
    if(!FindGraph(P,TEXT("OSPlus_BeginSequence")))Declare(P,TEXT("OSPlus_BeginSequence"),{{TEXT("Token"),Str()},{TEXT("Name"),Str()},{TEXT("CanEdit"),Bool()},{TEXT("Count"),Int()},{TEXT("SelectedIndex"),Int()},{TEXT("Status"),Str()},{TEXT("Generation"),Int()}});
    if(!FindGraph(P,TEXT("OSPlus_AddSequenceStep")))Declare(P,TEXT("OSPlus_AddSequenceStep"),{{TEXT("Index"),Int()},{TEXT("Label"),Str()},{TEXT("Detail"),Str()},{TEXT("Selected"),Bool()},{TEXT("Executing"),Bool()}});
    if(!FindGraph(P,TEXT("OSPlus_SetSequenceEditor")))Declare(P,TEXT("OSPlus_SetSequenceEditor"),{{TEXT("Index"),Int()},{TEXT("Kind"),Int()},{TEXT("ActionSlot"),Int()},{TEXT("Target"),Int()},{TEXT("DurationMs"),Int()},{TEXT("CanEdit"),Bool()},{TEXT("CanUndo"),Bool()}});
    if(!FindGraph(P,TEXT("OSPlus_SetSequenceProgress")))Declare(P,TEXT("OSPlus_SetSequenceProgress"),{{TEXT("Index"),Int()},{TEXT("Status"),Str()}});
    if(!FindGraph(P,TEXT("OSPlus_SequenceRequest")))Declare(P,TEXT("OSPlus_SequenceRequest"),{{TEXT("Action"),Int()},{TEXT("Index"),Int()},{TEXT("Generation"),Int()}});
    for(const TCHAR* N:{TEXT("OSPlus_RefreshOverlay"),TEXT("OSPlus_ClearOverlayIntent"),TEXT("OSPlus_ClearSequenceIntent"),TEXT("OSPlus_RefreshSequenceEditor"),TEXT("OSPlus_OverlayFonts")})if(!FindGraph(P,N))Declare(P,N,{});
    for(bool Left:{false,true})
    {
        const FName Name=Left?TEXT("OverlayLeftAnchors"):TEXT("OverlayRightAnchors");bool Exists=false;for(const auto& V:P->NewVariables)if(V.VarName==Name)Exists=true;
        if(!Exists){const FAnchors A(Left?0.f:1.f,0.f);FAnchors Default;FString Export;FAnchors::StaticStruct()->ExportText(Export,&A,&Default,nullptr,PPF_None,nullptr);FBlueprintEditorUtils::AddMemberVariable(P,Name,Type(UEdGraphSchema_K2::PC_Struct,FAnchors::StaticStruct()),Export);}
    }
}
UEdGraphPin* OverlayLocalized(Graph& G,const TCHAR* En,const TCHAR* Pt)
{auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Lit(C,TEXT("A"),Pt);G.Lit(C,TEXT("B"),En);G.Link(G.Get(TEXT("OverlayPortuguese")),G.Pin(C,TEXT("bPickA")));return G.FromString(C->GetReturnValuePin());}
UEdGraphPin* OverlayIdle(Graph& G)
{
    auto* Result=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanOpen")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayBusy"))));
    for(auto* Id:{TEXT("PendingBusy"),TEXT("OverlayPresetBusy")})
        Result=G.Binary(TEXT("BooleanAND"),Result,G.Unary(TEXT("Not_PreBool"),G.Get(Id)));
    for(const TCHAR* N:{TEXT("OverlayPendingAction"),TEXT("SequencePendingAction"),TEXT("SetupPendingAction"),TEXT("BotPendingAction"),TEXT("ScenarioPendingAction")})Result=G.Binary(TEXT("BooleanAND"),Result,Equal(G,G.Get(N),0));
    Result=G.Binary(TEXT("BooleanAND"),Result,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioWaiting"))));
    Result=G.Binary(TEXT("BooleanAND"),Result,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotPlacing"))));return Result;
}
UEdGraphPin* InspectorInteger(Graph& G,int32 Value);
namespace SequenceDrag { void RowLayout(UWidgetBlueprint* P,UWidgetBlueprint* R); }
#include "OSPlusPracticeUIFeedback.inl"
bool SequenceRow(UWidgetBlueprint* P,UWidgetBlueprint* R,FString& Errors)
{
    auto* T=R->WidgetTree.Get();
    if(!T->RootWidget)
    {
        auto* RowRoot=Widget<USizeBox>(T,TEXT("SequenceRowSize"));RowRoot->SetMinDesiredHeight(58);T->RootWidget=RowRoot;
        auto* B=Button(T,TEXT("SequenceRowButton"),TEXT(""));B->ClearChildren();RowRoot->AddChild(B);
        auto* Row=Widget<UHorizontalBox>(T,TEXT("SequenceRowBody"));B->AddChild(Row);
        auto* Num=Label(T,TEXT("SequenceRowNumber"),TEXT("1"),14);Num->SetMinDesiredWidth(25);auto* N=Row->AddChildToHorizontalBox(Num);N->SetVerticalAlignment(VAlign_Center);N->SetPadding(FMargin(0,0,9,0));
        auto* Text=Widget<UVerticalBox>(T,TEXT("SequenceRowTexts"));Row->AddChildToHorizontalBox(Text)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        auto* Title=Label(T,TEXT("SequenceRowTitle"),TEXT("Strike"),14);Title->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);Text->AddChildToVerticalBox(Title);
        auto* Detail=Label(T,TEXT("SequenceRowDetail"),TEXT("Toward Core"),11);Detail->SetColorAndOpacity(FLinearColor(.62f,.79f,.86f));Detail->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);Text->AddChildToVerticalBox(Detail)->SetPadding(FMargin(0,3,0,0));
        auto* Mark=Label(T,TEXT("SequenceRowMark"),TEXT(""),13);Mark->SetColorAndOpacity(FLinearColor(.45f,1,.72f));auto* M=Row->AddChildToHorizontalBox(Mark);M->SetVerticalAlignment(VAlign_Center);M->SetPadding(FMargin(8,0));
    }
    SequenceDrag::RowLayout(P,R);
    for(bool Selected:{false,true}){auto Style=CastChecked<UButton>(T->FindWidget(TEXT("SequenceRowButton")))->WidgetStyle;Style.Normal=Rounded(FLinearColor(.018f,.039f,.065f),FLinearColor::Transparent,0);Style.Hovered=Rounded(FLinearColor(.038f,.104f,.15f),FLinearColor(.15f,.74f,.78f),1);if(Selected){Style.Normal=Rounded(FLinearColor(.025f,.13f,.14f),FLinearColor(.12f,1,.88f),2);Style.Hovered=Rounded(FLinearColor(.04f,.19f,.20f),FLinearColor(.3f,1,.92f),2);}const TCHAR* Name=Selected?TEXT("RowSelectedStyle"):TEXT("RowIdleStyle");FButtonStyle Defaults;FString Export;FButtonStyle::StaticStruct()->ExportText(Export,&Style,&Defaults,nullptr,PPF_None,nullptr);EnsureState(R,Name,Type(UEdGraphSchema_K2::PC_Struct,FButtonStyle::StaticStruct()),*Export);for(auto& V:R->NewVariables)if(V.VarName==Name)V.DefaultValue=Export;}
    for(const TCHAR* N:{TEXT("RowIndex"),TEXT("RowGeneration")})EnsureState(R,N,Int());for(const TCHAR* N:{TEXT("RowSelected"),TEXT("RowExecuting")})EnsureState(R,N,Bool());EnsureState(R,TEXT("RowParent"),Obj(UUserWidget::StaticClass()));EnsureState(R,TEXT("BodyFont"),Obj(UObject::StaticClass()));
    if(!FindGraph(R,TEXT("OSPlus_SetSequenceRow")))Declare(R,TEXT("OSPlus_SetSequenceRow"),{{TEXT("Parent"),Obj(UUserWidget::StaticClass())},{TEXT("Index"),Int()},{TEXT("Generation"),Int()},{TEXT("Label"),Str()},{TEXT("Detail"),Str()},{TEXT("Selected"),Bool()},{TEXT("Executing"),Bool()},{TEXT("FontObject"),Obj(UObject::StaticClass())}});
    if(!FindGraph(R,TEXT("OSPlus_SequenceRowProgress")))Declare(R,TEXT("OSPlus_SequenceRowProgress"),{{TEXT("Index"),Int()}});
    if(!FindGraph(R,TEXT("OSPlus_RefreshSequenceRow")))Declare(R,TEXT("OSPlus_RefreshSequenceRow"),{});
    if(!FindGraph(R,PracticeFeedback::Endpoint))Declare(R,PracticeFeedback::Endpoint,{{TEXT("Cue"),Int()}});
    if(!Compile(R,Errors))return false;
    {
        Graph G(R,Reset(R,TEXT("OSPlus_RefreshSequenceRow")));auto* E=G.Start();
        auto* Current=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Lit(Current,TEXT("A"),TEXT(""));G.Lit(Current,TEXT("B"),TEXT(""));G.Link(G.Get(TEXT("RowSelected")),G.Pin(Current,TEXT("bPickA")));
        auto* Playing=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Lit(Playing,TEXT("A"),TEXT("RUN"));G.Link(Current->GetReturnValuePin(),G.Pin(Playing,TEXT("B")));G.Link(G.Get(TEXT("RowExecuting")),G.Pin(Playing,TEXT("bPickA")));
        E=G.SetText(E,TEXT("SequenceRowMark"),G.FromString(Playing->GetReturnValuePin()));auto* Selected=G.Branch(E,G.Get(TEXT("RowSelected")));for(bool Active:{false,true}){auto* Style=G.Call(UButton::StaticClass(),TEXT("SetStyle"),G.Get(TEXT("SequenceRowButton")));G.Link(G.Get(Active?TEXT("RowSelectedStyle"):TEXT("RowIdleStyle")),G.Pin(Style,TEXT("InStyle")));auto* Styled=G.Chain(Active?Selected->GetThenPin():Selected->GetElsePin(),Style);for(const TCHAR* Name:{TEXT("SequenceRowNumber"),TEXT("SequenceRowTitle")}){auto* Tint=G.Call(UTextBlock::StaticClass(),TEXT("SetColorAndOpacity"),G.Get(Name));G.Lit(Tint,TEXT("InColorAndOpacity"),Active?TEXT("(SpecifiedColor=(R=.12,G=1,B=.88,A=1),ColorUseRule=UseColor_Specified)"):TEXT("(SpecifiedColor=(R=1,G=1,B=1,A=1),ColorUseRule=UseColor_Specified)"));Styled=G.Chain(Styled,Tint);}if(T->FindWidget(TEXT("StepChevron"))){
            auto* Turn=G.Call(UWidget::StaticClass(),TEXT("SetRenderTransformAngle"),G.Get(TEXT("StepChevron")));
            G.Lit(Turn,TEXT("Angle"),Active?TEXT("90"):TEXT("0"));
            Styled=G.Chain(Styled,Turn);
        }
        G.End(Styled);}if(!Check(G,Errors))return false;
    }
    {
        Graph G(R,Reset(R,TEXT("OSPlus_SetSequenceRow")));auto* E=G.Set(G.Start(),TEXT("RowParent"),G.In(TEXT("Parent")));
        for(const TCHAR* N:{TEXT("Index"),TEXT("Generation"),TEXT("Selected"),TEXT("Executing")})E=G.Set(E,*(FString(TEXT("Row"))+N),G.In(N));
        E=G.SetText(E,TEXT("SequenceRowNumber"),NumberText(G,G.In(TEXT("Index"))));E=G.SetText(E,TEXT("SequenceRowTitle"),G.FromString(G.In(TEXT("Label"))));E=G.SetText(E,TEXT("SequenceRowDetail"),G.FromString(G.In(TEXT("Detail"))));
        auto* Owner=G.CastTo(G.In(TEXT("Parent")),P->GeneratedClass);
        auto* UseGrip=G.Branch(E,G.Valid(Owner));
        auto* Grip=G.Get(TEXT("StepGrip"));
        auto* Mutable=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SequenceCanEdit"),P->GeneratedClass,Owner),
            G.Binary(TEXT("Greater_IntInt"),G.Get(TEXT("SequenceCount"),P->GeneratedClass,Owner),InspectorInteger(G,1)));
        auto* GripState=G.Branch(UseGrip->GetThenPin(),Mutable);
        auto* HideGrip=G.Call(UWidget::StaticClass(),TEXT("SetVisibility"),Grip);
        G.Lit(HideGrip,TEXT("InVisibility"),TEXT("Collapsed"));
        G.Link(UseGrip->GetElsePin(),HideGrip->GetExecPin());
        G.Link(GripState->GetElsePin(),HideGrip->GetExecPin());
        auto* JoinFont=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("BodyFont"),R->SkeletonGeneratedClass);
        G.Link(GripState->GetThenPin(),JoinFont->GetExecPin());G.Link(HideGrip->GetThenPin(),JoinFont->GetExecPin());
        G.Link(G.In(TEXT("FontObject")),G.Pin(JoinFont,TEXT("BodyFont")));
        E=JoinFont->GetThenPin();auto* B=G.Branch(E,G.Valid(G.In(TEXT("FontObject"))));auto* FontE=B->GetThenPin();
        for(const TCHAR* N:{TEXT("SequenceRowNumber"),TEXT("SequenceRowTitle"),TEXT("SequenceRowDetail"),
            TEXT("SequenceRowMark"),TEXT("StepWaitMinusLabel"),TEXT("StepWaitPlusLabel")})FontE=SetFont(G,FontE,N);
        auto* Refresh=G.Own(TEXT("OSPlus_RefreshSequenceRow"));G.Link(FontE,Refresh->GetExecPin());G.Link(B->GetElsePin(),Refresh->GetExecPin());G.End(Refresh->GetThenPin());if(!Check(G,Errors))return false;
    }
    {
        Graph G(R,Reset(R,TEXT("OSPlus_SequenceRowProgress")));auto* E=G.Set(G.Start(),TEXT("RowExecuting"),G.Binary(TEXT("EqualEqual_IntInt"),G.In(TEXT("Index")),G.Get(TEXT("RowIndex"))));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshSequenceRow"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(R,OverlayEvents(R,TEXT("SequenceRowEvents")));auto* Click=Bound(G,TEXT("SequenceRowButton"),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Valid(G.Get(TEXT("RowParent"))));
        auto* Parent=G.CastTo(G.Get(TEXT("RowParent")),P->GeneratedClass);E=G.Guard(E,G.Valid(Parent));auto* Request=G.Call(P->GeneratedClass,TEXT("OSPlus_SequenceRequest"),Parent);G.Lit(Request,TEXT("Action"),TEXT("1"));G.Link(G.Get(TEXT("RowIndex")),G.Pin(Request,TEXT("Index")));G.Link(G.Get(TEXT("RowGeneration")),G.Pin(Request,TEXT("Generation")));G.Chain(E,Request);if(!Check(G,Errors))return false;
    }
    return Compile(R,Errors)&&Save(R);
}

bool OverlayChoiceItem(UWidgetBlueprint* C,FString& Errors)
{
    auto* T=C->WidgetTree.Get();if(!T->RootWidget){auto* Text=Label(T,TEXT("ChoiceLabel"),TEXT(""),14);Text->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);T->RootWidget=Text;}
    EnsureState(C,TEXT("BodyFont"),Obj(UObject::StaticClass()));
    if(!FindGraph(C,TEXT("OSPlus_SetChoice")))Declare(C,TEXT("OSPlus_SetChoice"),{{TEXT("Item"),Str()},{TEXT("FontObject"),Obj(UObject::StaticClass())}});
    if(!Compile(C,Errors))return false;
    Graph G(C,Reset(C,TEXT("OSPlus_SetChoice")));auto* E=G.SetText(G.Start(),TEXT("ChoiceLabel"),G.FromString(G.In(TEXT("Item"))));E=G.Set(E,TEXT("BodyFont"),G.In(TEXT("FontObject")));auto* Branch=G.Branch(E,G.Valid(G.Get(TEXT("BodyFont"))));G.End(SetFont(G,Branch->GetThenPin(),TEXT("ChoiceLabel")));G.End(Branch->GetElsePin());return Check(G,Errors)&&Compile(C,Errors);
}

bool OverlayFunctions(UWidgetBlueprint* P,UWidgetBlueprint* R,UWidgetBlueprint* ChoiceBP,FString& Errors)
{
    {
        // ComboBox retains only Slate. A UserWidget supplies SObjectWidget's GC
        // ownership; a bare TextBlock would leave its StrikeBrush dangling.
        Graph G(P,Reset(P,TEXT("OSPlus_OverlayGenerateChoice")));auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create"));G.Lit(Create,TEXT("WidgetType"),*ChoiceBP->GeneratedClass->GetPathName());G.Link(G.Get(TEXT("SessionPC")),G.Pin(Create,TEXT("OwningPlayer")));auto* E=G.Chain(G.Start(),Create);auto* W=G.CastTo(Create->GetReturnValuePin(),ChoiceBP->GeneratedClass);E=G.Guard(E,G.Valid(W));auto* Set=G.Call(ChoiceBP->GeneratedClass,TEXT("OSPlus_SetChoice"),W);G.Link(G.In(TEXT("Item")),G.Pin(Set,TEXT("Item")));G.Link(G.Get(TEXT("BodyFont")),G.Pin(Set,TEXT("FontObject")));G.End(G.Chain(E,Set),W);if(!Check(G,Errors))return false;
    }
    {
        // Marked aim belongs to the selected action, not to the trigger range.
        Graph G(P,Reset(P,TEXT("OSPlus_BeginBotPlacement")));auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),6));E=G.Guard(E,RuleAllowed(G));auto* Spawn=Equal(G,G.In(TEXT("Kind")),6);E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),Spawn,G.Get(TEXT("BotSpawnMode"))),G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),Spawn),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotSpawnMode"))))));
        auto* AimStep=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SequenceCanEdit")),G.Binary(TEXT("BooleanAND"),Equal(G,G.Get(TEXT("SequenceKind")),1),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("SequenceSelectedIndex")),0))));E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Kind")),5)),AimStep));
        E=G.Set(E,TEXT("BotPlacementKind"),G.In(TEXT("Kind")));E=G.Set(E,TEXT("BotPlacing"),nullptr,TEXT("true"));E=G.Visible(E,G.Get(TEXT("Popover")),TEXT("Collapsed"));E=G.Visible(E,G.Get(TEXT("OutsideDismiss")),TEXT("Collapsed"));E=G.Visible(E,G.Get(TEXT("BotPlacementSurface")),TEXT("Visible"));E=G.Visible(E,G.Get(TEXT("BotPlacementHint")),TEXT("HitTestInvisible"));auto* Focus=G.Call(UWidget::StaticClass(),TEXT("SetUserFocus"),G.Get(TEXT("BotPlacementSurface")));G.Link(G.Get(TEXT("SessionPC")),G.Pin(Focus,TEXT("PlayerController")));G.End(G.Chain(E,Focus));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetOverlayState")));auto* E=G.Start();
        for(const TCHAR* N:{TEXT("Host"),TEXT("Paused"),TEXT("CanEdit"),TEXT("CanStart"),TEXT("CanRetry"),TEXT("CanSave"),TEXT("Busy"),TEXT("Phase"),TEXT("Status"),TEXT("Portuguese")})E=G.Set(E,*(FString(TEXT("Overlay"))+N),G.In(N));E=G.Set(E,TEXT("OverlayQueueValue"),G.In(TEXT("QueueLabel")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_ClearOverlayIntent")));auto* E=G.Set(G.Start(),TEXT("OverlayBackKind"),nullptr,TEXT("0"));E=G.Set(E,TEXT("OverlayPendingAction"),nullptr,TEXT("0"));E=G.Set(E,TEXT("OverlayPendingRevision"),nullptr,TEXT("0"));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_OverlayRequest")));auto* E=G.Guard(G.Start(),OverlayIdle(G));auto* Action=G.In(TEXT("Action"));
        auto* Allowed=G.Binary(TEXT("BooleanAND"),Equal(G,Action,1),G.Get(TEXT("OverlayCanEdit")));
        // A repeated Retry (including its shortcut) can never confirm a discard.
        auto* Confirm=G.Get(TEXT("StudioRetryConfirm"));
        auto* Host=G.Get(TEXT("OverlayHost"));
        auto* Playback=G.Binary(TEXT("BooleanAND"),Host,G.Unary(TEXT("Not_PreBool"),Confirm));
        for(const auto& Pair:{TPair<int32,const TCHAR*>(2,TEXT("OverlayCanStart")),{3,TEXT("OverlayCanRetry")}})
        {
            auto* Permitted=G.Binary(TEXT("BooleanAND"),Equal(G,Action,Pair.Key),G.Get(Pair.Value));
            Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Playback,Permitted));
        }
        auto* Answer=G.Binary(TEXT("BooleanOR"),Equal(G,Action,29),Equal(G,Action,30));
        Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Answer,G.Binary(TEXT("BooleanAND"),Host,Confirm)));
        auto* CanSwitch=G.Binary(TEXT("BooleanAND"),PracticeNav::HasTabs(G),G.Unary(TEXT("Not_PreBool"),Confirm));
        for(const auto& Tab:PracticeNav::Tabs)
        {
            auto* Different=G.Unary(TEXT("Not_PreBool"),G.IsKind(G.Get(TEXT("ActiveKind")),Tab.Kind));
            auto* Requested=G.Binary(TEXT("BooleanAND"),Different,Equal(G,Action,Tab.Intent));
            Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),CanSwitch,Requested));
        }
        // Inspecting Friends and filling local resources are available to guests.
        for(int32 I:{10,11,12,13,14,15})Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Equal(G,Action,I),Host));
        auto* Files=G.Binary(TEXT("BooleanAND"),Host,G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),G.IsKind(G.Get(TEXT("ActiveKind")),8)));
        auto* Copy=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayCanCopy")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayBrowsing"))));
        Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Equal(G,Action,19),G.Binary(TEXT("BooleanAND"),Files,Copy)));
        for(int32 I:{16,17,18,20,21,22,23,24,31,32,33,34,35,36,37,38,39,40})
            Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Equal(G,Action,I),Files));
        for(int32 I:{5,6,7,25,26,27})Allowed=G.Binary(TEXT("BooleanOR"),Allowed,Equal(G,Action,I));
        Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Equal(G,Action,8),G.Get(TEXT("OverlayHost"))));
        Allowed=G.Binary(TEXT("BooleanOR"),Allowed,G.Binary(TEXT("BooleanAND"),Equal(G,Action,28),
            G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayCanBack")),G.Get(TEXT("IsOpen")))));
        E=G.Guard(E,Allowed);
        E=G.Set(E,TEXT("OverlayBackKind"),G.Get(TEXT("ActiveKind")));
        E=G.Set(E,TEXT("OverlayPendingRevision"),G.Get(TEXT("SessionRevision")));E=G.Set(E,TEXT("OverlayPendingAction"),Action);G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_OverlayRuleChoice")));auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),6));E=G.Guard(E,RuleAllowed(G));for(const TCHAR* N:{TEXT("OverlayPublishing"),TEXT("SequencePublishing"),TEXT("BotSpawnMode")})E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(N)));E=G.Guard(E,Equal(G,G.Get(TEXT("SequencePendingAction")),0));
        auto* Exit=Equal(G,G.Get(TEXT("BotTrigger")),4);auto* Valid=G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),Exit,OverlayValidNumber(G,TEXT("OverlayTimingInput"),25,10000)),G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),Exit),OverlayValidNumber(G,TEXT("OverlayTimingInput"),0,10000)));auto* NumericGate=G.Branch(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Kind")),2)),Valid));G.End(G.SetText(NumericGate->GetElsePin(),TEXT("SequenceStatusText"),SelectText(G,Exit,OverlayLocalized(G,TEXT("Enter a whole number from 25 to 10000 ms."),TEXT("Insira um número inteiro de 25 a 10000 ms.")),OverlayLocalized(G,TEXT("Enter a whole number from 0 to 10000 ms."),TEXT("Insira um número inteiro de 0 a 10000 ms.")))));E=NumericGate->GetThenPin();
        // Opening WHEN can first commit the unchanged time field on focus
        // loss. Do not occupy the only bot request slot with that non-edit.
        auto* AcceptedTime=SelectNumber(G,Exit,G.Get(TEXT("BotExitLeadMs")),G.Get(TEXT("BotReactionMs")));
        auto* TimeChanged=G.Binary(TEXT("NotEqual_IntInt"),OverlayNumber(G,TEXT("OverlayTimingInput")),AcceptedTime);
        auto* UsesTime=G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),0));
        E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Kind")),2)),
            G.Binary(TEXT("BooleanAND"),UsesTime,TimeChanged)));
        auto* Trigger=G.Branch(E,Equal(G,G.In(TEXT("Kind")),0));auto* A=G.Set(Trigger->GetThenPin(),TEXT("BotTriggerChoice"),OverlayComboIndex(G,TEXT("OverlayTriggerInput")));
        auto* Reactive=G.Call(UKismetMathLibrary::StaticClass(),TEXT("GreaterEqual_IntInt"));G.Link(G.Get(TEXT("BotTriggerChoice")),G.Pin(Reactive,TEXT("A")));G.Lit(Reactive,TEXT("B"),TEXT("2"));auto* Value=SelectNumber(G,Reactive->GetReturnValuePin(),2,G.Get(TEXT("BotTriggerChoice")));Value=SelectNumber(G,Equal(G,G.Get(TEXT("BotTriggerChoice")),6),3,Value);Value=SelectNumber(G,Equal(G,G.Get(TEXT("BotTriggerChoice")),7),4,Value);A=G.Set(A,TEXT("BotTrigger"),Value);
        auto* Minus=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Subtract_IntInt"));G.Link(G.Get(TEXT("BotTriggerChoice")),G.Pin(Minus,TEXT("A")));G.Lit(Minus,TEXT("B"),TEXT("2"));auto* ClampSlot=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));G.Link(Minus->GetReturnValuePin(),G.Pin(ClampSlot,TEXT("Value")));G.Lit(ClampSlot,TEXT("Min"),TEXT("0"));G.Lit(ClampSlot,TEXT("Max"),TEXT("3"));A=G.Set(A,TEXT("BotTriggerSlot"),ClampSlot->GetReturnValuePin());A=G.Set(A,TEXT("BotTarget"),SelectNumber(G,IsRange(G),1,G.Get(TEXT("BotTarget"))));
        auto* NoDelay=G.Binary(TEXT("BooleanOR"),Equal(G,G.Get(TEXT("BotTrigger")),0),Equal(G,G.Get(TEXT("BotTrigger")),4));
        A=G.Set(A,TEXT("BotReactionMs"),SelectNumber(G,NoDelay,0,G.Get(TEXT("BotReactionMs"))));
        auto* Range=G.Branch(Trigger->GetElsePin(),Equal(G,G.In(TEXT("Kind")),1));auto* B=G.Set(Range->GetThenPin(),TEXT("BotActionSlot"),OverlayComboIndex(G,TEXT("OverlayRangeInput")));B=G.Set(B,TEXT("BotCoreEnterAvailable"),nullptr,TEXT("true"));B=G.Set(B,TEXT("BotCoreExitAvailable"),nullptr,TEXT("true"));B=G.Set(B,TEXT("BotRangeStatusValue"),G.ToString(OverlayLocalized(G,TEXT("Checking range…"),TEXT("Verificando alcance…"))));
        auto* Timing=G.Branch(Range->GetElsePin(),Equal(G,G.Get(TEXT("BotTrigger")),4));auto* Clamp=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));G.Link(OverlayNumber(G,TEXT("OverlayTimingInput")),G.Pin(Clamp,TEXT("Value")));G.Lit(Clamp,TEXT("Min"),TEXT("25"));G.Lit(Clamp,TEXT("Max"),TEXT("10000"));auto* C=G.Set(Timing->GetThenPin(),TEXT("BotExitLeadMs"),Clamp->GetReturnValuePin());
        auto* ClampReaction=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));G.Link(OverlayNumber(G,TEXT("OverlayTimingInput")),G.Pin(ClampReaction,TEXT("Value")));G.Lit(ClampReaction,TEXT("Min"),TEXT("0"));G.Lit(ClampReaction,TEXT("Max"),TEXT("10000"));auto* D=G.Set(Timing->GetElsePin(),TEXT("BotReactionMs"),ClampReaction->GetReturnValuePin());
        auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("BotDelay"),P->SkeletonGeneratedClass);for(auto* Pin:{A,B,C,D})G.Link(Pin,Join->GetExecPin());G.Link(Seconds(G,G.Get(TEXT("BotReactionMs"))),G.Pin(Join,TEXT("BotDelay")));auto* Request=G.Own(TEXT("OSPlus_BotRequest"));G.Lit(Request,TEXT("Action"),TEXT("1"));G.End(G.Chain(Join->GetThenPin(),Request));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshOverlay")));auto* E=G.Set(G.Start(),TEXT("OverlayPublishing"),nullptr,TEXT("true"));auto* Idle=OverlayIdle(G);auto* Open=G.Get(TEXT("IsOpen"));auto* BotPage=G.IsKind(G.Get(TEXT("ActiveKind")),6);auto* SetupPage=OverlayPage(G);
        E=G.SetText(E,TEXT("OverlayPhaseText"),G.FromString(G.Get(TEXT("OverlayPhase"))));E=G.SetText(E,TEXT("OverlayStatusText"),G.FromString(G.Get(TEXT("OverlayStatus"))));E=G.SetText(E,TEXT("OverlayQueueLabel"),G.FromString(G.Get(TEXT("OverlayQueueValue"))));
        const TCHAR* Widgets[]={TEXT("EntryButtonLabel"),TEXT("OverlayEditLabel"),TEXT("OverlayStartLabel"),TEXT("OverlayStartFooterLabel"),TEXT("OverlayRetryLabel"),TEXT("OverlayRetryFooterLabel"),TEXT("OverlayFriendsLabel"),TEXT("OverlayCooldownsLabel"),TEXT("OverlayEnergyLabel"),TEXT("OverlayCoreLabel"),TEXT("OverlayRosterHeading"),TEXT("SequenceHeading"),TEXT("SequenceAddActionLabel"),TEXT("SequenceAddWaitLabel"),TEXT("SequenceUndoLabel"),TEXT("SequenceApplyLabel"),TEXT("SequenceDuplicateLabel"),TEXT("SequenceRemoveLabel"),TEXT("SequencePositionLabel"),TEXT("SequenceMoveLabel"),TEXT("SequenceWaitNote")};
        const TCHAR* English[]={TEXT("My striker"),TEXT("Bots"),TEXT("Start"),TEXT("START"),TEXT("Retry"),TEXT("RETRY"),TEXT("Friends"),TEXT("Cooldowns"),TEXT("Energy"),TEXT("Core"),TEXT("PLAYERS & BOTS"),TEXT("SEQUENCE"),TEXT("+ ACTION"),TEXT("+ WAIT"),TEXT("UNDO"),TEXT("APPLY STEP"),TEXT("DUPLICATE"),TEXT("REMOVE"),TEXT("POSITION"),TEXT("MOVE"),TEXT("Wait after the previous action starts")};
        const TCHAR* Portuguese[]={TEXT("Meu personagem"),TEXT("Bots"),TEXT("Iniciar"),TEXT("INICIAR"),TEXT("Repetir"),TEXT("REPETIR"),TEXT("Amigos"),TEXT("Recargas"),TEXT("Energia"),TEXT("Núcleo"),TEXT("JOGADORES E BOTS"),TEXT("SEQUÊNCIA"),TEXT("+ AÇÃO"),TEXT("+ ESPERA"),TEXT("DESFAZER"),TEXT("APLICAR ETAPA"),TEXT("DUPLICAR"),TEXT("REMOVER"),TEXT("POSIÇÃO"),TEXT("MOVER"),TEXT("Aguarde após o início da ação anterior")};
        for(int I=0;I<UE_ARRAY_COUNT(Widgets);++I)E=G.SetText(E,Widgets[I],OverlayLocalized(G,English[I],Portuguese[I]));
        E=OverlayText(G,E,TEXT("CloseButtonLabel"),TEXT("X"));E=G.SetText(E,TEXT("OverlayDockLabel"),OverlayLocalized(G,TEXT("Move panel"),TEXT("Mover painel")));E=G.SetText(E,TEXT("SequenceUpLabel"),OverlayLocalized(G,TEXT("UP"),TEXT("SUBIR")));E=G.SetText(E,TEXT("SequenceDownLabel"),OverlayLocalized(G,TEXT("DOWN"),TEXT("DESCER")));
        E=G.Enabled(E,G.Get(TEXT("EntryButton")),Idle);
        E=Show(G,E,TEXT("OverlayEdit"),G.Get(TEXT("OverlayHost")));E=Show(G,E,TEXT("OverlayStart"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),G.Get(TEXT("OverlayPaused"))));
        E=Show(G,E,TEXT("OverlayRetry"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),G.Get(TEXT("OverlayCanRetry"))));E=Show(G,E,TEXT("OverlayCore"),G.Get(TEXT("OverlayHost")));
        for(const auto& Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("OverlayEdit"),TEXT("OverlayCanEdit")),{TEXT("OverlayStart"),TEXT("OverlayCanStart")},{TEXT("OverlayStartFooter"),TEXT("OverlayCanStart")},{TEXT("OverlayRetry"),TEXT("OverlayCanRetry")},{TEXT("OverlayRetryFooter"),TEXT("OverlayCanRetry")}})E=G.Enabled(E,G.Get(Pair.Key),G.Binary(TEXT("BooleanAND"),Idle,G.Get(Pair.Value)));
        for(const TCHAR* N:{TEXT("OverlayFriends"),TEXT("OverlayCooldowns"),TEXT("OverlayEnergy"),TEXT("OverlayQueue")})E=G.Enabled(E,G.Get(N),Idle);
        E=G.Enabled(E,G.Get(TEXT("OverlayQueue")),Idle);
        E=G.Enabled(E,G.Get(TEXT("OverlayCore")),G.Binary(TEXT("BooleanAND"),Idle,G.Get(TEXT("OverlayHost"))));
        E=Show(G,E,TEXT("OverlayWorkspaceSize"),SetupPage);E=Show(G,E,TEXT("SetupPanel"),SetupPage);E=Show(G,E,TEXT("BotRulesPanel"),BotPage);
        E=Show(G,E,TEXT("OverlayFooter"),G.Binary(TEXT("BooleanAND"),SetupPage,G.Get(TEXT("OverlayHost"))));
        for(const TCHAR* N:{TEXT("SetupHelp"),TEXT("SetupBindingsHint"),TEXT("CloseHint"),TEXT("SetupActions"),TEXT("SetupArena"),TEXT("ScenarioControls"),TEXT("BotRulesHelp"),TEXT("BotRuleHint"),TEXT("BotOptionRow0"),TEXT("BotOptionRow1"),TEXT("BotOptionRow2"),TEXT("BotDelayRow"),TEXT("BotLeadRow")})E=G.Visible(E,G.Get(N),TEXT("Collapsed"));
        E=Show(G,E,TEXT("OverlayRangeRow"),IsRange(G));E=Show(G,E,TEXT("OverlayTimingRow"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),0)));E=OverlaySetCombo(G,E,TEXT("OverlayTriggerInput"),G.Get(TEXT("BotTriggerChoice")));E=OverlaySetCombo(G,E,TEXT("OverlayRangeInput"),G.Get(TEXT("BotActionSlot")));
        E=OverlaySetNumber(G,E,TEXT("OverlayTimingInput"),SelectNumber(G,Equal(G,G.Get(TEXT("BotTrigger")),4),G.Get(TEXT("BotExitLeadMs")),G.Get(TEXT("BotReactionMs"))));
        E=G.SetText(E,TEXT("OverlayTimingHeading"),SelectText(G,Equal(G,G.Get(TEXT("BotTrigger")),4),OverlayLocalized(G,TEXT("BEFORE EXIT (ms)"),TEXT("ANTES DE SAIR (ms)")),OverlayLocalized(G,TEXT("DELAY (ms)"),TEXT("REAÇÃO (ms)"))));
        auto* RuleEditAllowed=G.Binary(TEXT("BooleanAND"),RuleAllowed(G),G.Binary(TEXT("BooleanAND"),Equal(G,G.Get(TEXT("SequencePendingAction")),0),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotSpawnMode")))));
        for(const TCHAR* N:{TEXT("OverlayTriggerInput"),TEXT("OverlayRangeInput"),TEXT("OverlayTimingInput")})E=G.Enabled(E,G.Get(N),RuleEditAllowed);
        E=Show(G,E,TEXT("SetupOvertime"),G.Binary(TEXT("BooleanAND"),SetupPage,G.Get(TEXT("OverlayHost"))));
        auto* ActionAim=G.Binary(TEXT("BooleanAND"),RuleEditAllowed,G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SequenceCanEdit")),Equal(G,OverlayComboIndex(G,TEXT("SequenceKindInput")),0)));E=G.Enabled(E,G.Get(TEXT("BotAimPoint")),ActionAim);
        E=G.Enabled(E,G.Get(TEXT("BotPlace")),RuleEditAllowed);E=G.Enabled(E,G.Get(TEXT("BotStop")),RuleEditAllowed);E=G.Enabled(E,G.Get(TEXT("BotRun")),G.Binary(TEXT("BooleanAND"),RuleEditAllowed,RangeReady(G)));E=G.Enabled(E,G.Get(TEXT("BotTeamButton")),G.Binary(TEXT("BooleanAND"),RuleEditAllowed,G.Get(TEXT("BotCanChangeTeam"))));E=G.Enabled(E,G.Get(TEXT("BotRemove")),G.Binary(TEXT("BooleanAND"),RuleEditAllowed,G.Get(TEXT("BotCanRemove"))));
        for(int32 I=0;I<12;++I){E=Show(G,E,*RowName(TEXT("SetupLevelSize"),I),G.Unary(TEXT("Not_PreBool"),BotPage));E=Show(G,E,*RowName(TEXT("SetupCharacter"),I),G.Binary(TEXT("BooleanAND"),G.Get(*RowName(TEXT("SetupBot"),I)),G.Unary(TEXT("Not_PreBool"),BotPage)));}
        // The inspector sets the final width once for every destination.
        auto* HeightBranch=G.Branch(E,BotPage);auto* SetHeight=G.Call(USizeBox::StaticClass(),TEXT("SetHeightOverride"),G.Get(TEXT("OverlayWorkspaceSize")));G.Lit(SetHeight,TEXT("InHeightOverride"),TEXT("440"));auto* Fixed=G.Chain(HeightBranch->GetThenPin(),SetHeight);auto* Auto=G.Chain(HeightBranch->GetElsePin(),G.Call(USizeBox::StaticClass(),TEXT("ClearHeightOverride"),G.Get(TEXT("OverlayWorkspaceSize"))));auto* Minimum=G.Call(USizeBox::StaticClass(),TEXT("SetMinDesiredHeight"),G.Get(TEXT("SetupListSize")));G.Link(Fixed,Minimum->GetExecPin());G.Link(Auto,Minimum->GetExecPin());auto* MinValue=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat"));G.Link(BotPage,G.Pin(MinValue,TEXT("bPickA")));G.Lit(MinValue,TEXT("A"),TEXT("180"));G.Lit(MinValue,TEXT("B"),TEXT("0"));G.Link(MinValue->GetReturnValuePin(),G.Pin(Minimum,TEXT("InMinDesiredHeight")));E=Minimum->GetThenPin();
        E=Show(G,E,TEXT("BotRun"),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayPaused"))));
        auto* B=G.Branch(E,BotPage);auto* On=G.SetText(B->GetThenPin(),TEXT("Title"),OverlayLocalized(G,TEXT("BOTS"),TEXT("BOTS")));auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("OverlayPublishing"),P->SkeletonGeneratedClass);G.Link(On,Join->GetExecPin());G.Link(B->GetElsePin(),Join->GetExecPin());G.Lit(Join,TEXT("OverlayPublishing"),TEXT("false"));G.End(Join->GetThenPin());if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_BeginSequence")));auto* E=G.Set(G.Start(),TEXT("SequencePublishing"),nullptr,TEXT("true"));
        for(const TCHAR* N:{TEXT("Token"),TEXT("CanEdit"),TEXT("Count"),TEXT("SelectedIndex"),TEXT("Generation")})E=G.Set(E,*(FString(TEXT("Sequence"))+N),G.In(N));
        E=G.SetText(E,TEXT("BotRulesName"),G.FromString(G.In(TEXT("Name"))));auto* SetName=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(TEXT("SequenceNameInput")));G.Link(G.FromString(G.In(TEXT("Name"))),G.Pin(SetName,TEXT("InText")));E=G.Chain(E,SetName);E=G.SetText(E,TEXT("SequenceStatusText"),G.FromString(G.In(TEXT("Status"))));auto* CancelScroll=G.Call(UScrollBox::StaticClass(),TEXT("ScrollWidgetIntoView"),G.Get(TEXT("SequenceScroll")));G.Lit(CancelScroll,TEXT("WidgetToFind"),TEXT("None"));G.Lit(CancelScroll,TEXT("AnimateScroll"),TEXT("false"));E=G.Chain(E,CancelScroll);E=G.Chain(E,G.Call(UPanelWidget::StaticClass(),TEXT("ClearChildren"),G.Get(TEXT("SequenceRows"))));G.End(E);if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_AddSequenceStep")));auto* E=G.Guard(G.Start(),G.Get(TEXT("SequencePublishing")));
        auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create"));G.Lit(Create,TEXT("WidgetType"),*R->GeneratedClass->GetPathName());G.Link(G.Get(TEXT("SessionPC")),G.Pin(Create,TEXT("OwningPlayer")));E=G.Chain(E,Create);
        auto* Row=G.CastTo(Create->GetReturnValuePin(),R->GeneratedClass);E=G.Guard(E,G.Valid(Row));auto* Set=G.Call(R->GeneratedClass,TEXT("OSPlus_SetSequenceRow"),Row);G.Link(G.Self,G.Pin(Set,TEXT("Parent")));G.Link(G.Get(TEXT("SequenceGeneration")),G.Pin(Set,TEXT("Generation")));G.Link(G.Get(TEXT("BodyFont")),G.Pin(Set,TEXT("FontObject")));
        for(const TCHAR* N:{TEXT("Index"),TEXT("Label"),TEXT("Detail"),TEXT("Selected"),TEXT("Executing")})G.Link(G.In(N),G.Pin(Set,N));E=G.Chain(E,Set);
        auto* Add=G.Call(UVerticalBox::StaticClass(),TEXT("AddChildToVerticalBox"),G.Get(TEXT("SequenceRows")));G.Link(Row,G.Pin(Add,TEXT("Content")));G.End(G.Chain(E,Add));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetSequenceEditor")));auto* E=G.Set(G.Start(),TEXT("SequenceSelectedIndex"),G.In(TEXT("Index")));
        for(const TCHAR* N:{TEXT("Kind"),TEXT("ActionSlot"),TEXT("Target"),TEXT("DurationMs"),TEXT("CanEdit"),TEXT("CanUndo")})E=G.Set(E,*(FString(TEXT("Sequence"))+N),G.In(N));
        auto* Kind=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Subtract_IntInt"));G.Link(G.In(TEXT("Kind")),G.Pin(Kind,TEXT("A")));G.Lit(Kind,TEXT("B"),TEXT("1"));E=OverlaySetCombo(G,E,TEXT("SequenceKindInput"),Kind->GetReturnValuePin());
        E=OverlaySetCombo(G,E,TEXT("SequenceActionInput"),G.In(TEXT("ActionSlot")));E=OverlaySetCombo(G,E,TEXT("SequenceTargetInput"),G.In(TEXT("Target")));E=OverlaySetNumber(G,E,TEXT("SequenceDurationInput"),G.In(TEXT("DurationMs")));E=OverlaySetNumber(G,E,TEXT("SequencePositionInput"),G.In(TEXT("Index")));
        E=G.Set(E,TEXT("SequencePublishing"),nullptr,TEXT("false"));E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshSequenceEditor")));auto* Empty=G.Branch(E,G.Binary(TEXT("BooleanOR"),Equal(G,G.Get(TEXT("SequenceCount")),0),Equal(G,G.Get(TEXT("SequenceSelectedIndex")),1)));auto* ScrollTop=G.Call(UScrollBox::StaticClass(),TEXT("SetScrollOffset"),G.Get(TEXT("SequenceScroll")));G.Lit(ScrollTop,TEXT("NewScrollOffset"),TEXT("0"));G.End(G.Chain(Empty->GetThenPin(),ScrollTop));E=Empty->GetElsePin();auto* HasStep=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Greater_IntInt"));G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(HasStep,TEXT("A")));G.Lit(HasStep,TEXT("B"),TEXT("0"));E=G.Guard(E,HasStep->GetReturnValuePin());
        // The rebuilt row might not have a cached Slate widget yet. Scroll
        // to the end after layout for the last step, even on a full rebind.
        auto* FinalStep=G.Branch(E,G.Binary(TEXT("EqualEqual_IntInt"),G.Get(TEXT("SequenceSelectedIndex")),G.Get(TEXT("SequenceCount"))));
        G.End(G.Chain(FinalStep->GetThenPin(),G.Call(UScrollBox::StaticClass(),TEXT("ScrollToEnd"),G.Get(TEXT("SequenceScroll")))));
        E=FinalStep->GetElsePin();
        auto* Minus=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Subtract_IntInt"));G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(Minus,TEXT("A")));G.Lit(Minus,TEXT("B"),TEXT("1"));auto* Child=G.Call(UPanelWidget::StaticClass(),TEXT("GetChildAt"),G.Get(TEXT("SequenceRows")));G.Link(Minus->GetReturnValuePin(),G.Pin(Child,TEXT("Index")));E=G.Guard(E,G.Valid(Child->GetReturnValuePin()));auto* Scroll=G.Call(UScrollBox::StaticClass(),TEXT("ScrollWidgetIntoView"),G.Get(TEXT("SequenceScroll")));G.Link(Child->GetReturnValuePin(),G.Pin(Scroll,TEXT("WidgetToFind")));G.Lit(Scroll,TEXT("AnimateScroll"),TEXT("false"));G.End(G.Chain(E,Scroll));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetSequenceProgress")));auto* E=G.SetText(G.Start(),TEXT("SequenceStatusText"),G.FromString(G.In(TEXT("Status"))));auto* Loop=G.ForEach(E,G.Children(TEXT("SequenceRows")));auto* Row=G.CastTo(G.Pin(Loop,TEXT("Array Element")),R->GeneratedClass);auto* Update=G.Call(R->GeneratedClass,TEXT("OSPlus_SequenceRowProgress"),Row);G.Link(G.In(TEXT("Index")),G.Pin(Update,TEXT("Index")));G.Chain(G.Pin(Loop,TEXT("LoopBody")),Update);G.End(G.Pin(Loop,TEXT("Completed")));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_ClearSequenceIntent")));auto* E=G.Set(G.Start(),TEXT("SequencePendingAction"),nullptr,TEXT("0"));E=G.Set(E,TEXT("SequencePendingToken"),nullptr,TEXT(""));E=G.Set(E,TEXT("SequencePendingGeneration"),nullptr,TEXT("0"));E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRules")));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshSequenceEditor"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshSequenceEditor")));auto* E=G.Start();auto* HasStep=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Greater_IntInt"));G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(HasStep,TEXT("A")));G.Lit(HasStep,TEXT("B"),TEXT("0"));
        auto* Allowed=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SequenceCanEdit")),G.Binary(TEXT("BooleanAND"),Equal(G,G.Get(TEXT("SequencePendingAction")),0),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("SequencePublishing")))));auto* Edit=G.Binary(TEXT("BooleanAND"),Allowed,HasStep->GetReturnValuePin());
        for(const TCHAR* N:{TEXT("SequenceEditorFields"),TEXT("SequenceApply"),TEXT("SequenceDuplicate"),TEXT("SequencePositionRow")})E=G.Enabled(E,G.Get(N),Edit);
        for(const TCHAR* N:{TEXT("SequenceAddAction"),TEXT("SequenceAddWait"),TEXT("SequenceNameRow")})E=G.Enabled(E,G.Get(N),Allowed);
        E=G.Enabled(E,G.Get(TEXT("SequenceUndo")),G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("SequenceCanUndo"))));
        E=G.Enabled(E,G.Get(TEXT("SequenceRemove")),Edit);
        auto* Up=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Greater_IntInt"));G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(Up,TEXT("A")));G.Lit(Up,TEXT("B"),TEXT("1"));E=G.Enabled(E,G.Get(TEXT("SequenceUp")),G.Binary(TEXT("BooleanAND"),Edit,Up->GetReturnValuePin()));E=G.Enabled(E,G.Get(TEXT("SequenceDown")),G.Binary(TEXT("BooleanAND"),Edit,G.Binary(TEXT("Less_IntInt"),G.Get(TEXT("SequenceSelectedIndex")),G.Get(TEXT("SequenceCount")))));
        auto* Wait=Equal(G,OverlayComboIndex(G,TEXT("SequenceKindInput")),1);
        for(const TCHAR* N:{TEXT("SequenceDurationHeading"),TEXT("SequenceDurationInput"),TEXT("SequenceWaitNote")})E=Show(G,E,N,Wait);
        for(const TCHAR* N:{TEXT("SequenceActionHeading"),TEXT("SequenceActionInput"),TEXT("SequenceTargetHeading"),TEXT("SequenceTargetInput")})E=Show(G,E,N,G.Unary(TEXT("Not_PreBool"),Wait));
        auto* Heading=Concat(G,G.ToString(OverlayLocalized(G,TEXT("STEP "),TEXT("ETAPA "))),G.ToString(NumberText(G,G.Get(TEXT("SequenceSelectedIndex")))));E=G.SetText(E,TEXT("SequenceEditorTitle"),SelectText(G,HasStep->GetReturnValuePin(),G.FromString(Heading),OverlayLocalized(G,TEXT("SELECT A STEP"),TEXT("SELECIONE UMA ETAPA"))));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SequenceRequest")));auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),6));E=G.Guard(E,G.Get(TEXT("CanOpen")));E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("SequencePublishing"))));for(const TCHAR* N:{TEXT("SequencePendingAction"),TEXT("BotPendingAction"),TEXT("SetupPendingAction"),TEXT("OverlayPendingAction")})E=G.Guard(E,Equal(G,G.Get(N),0));E=G.Guard(E,G.Binary(TEXT("EqualEqual_IntInt"),G.In(TEXT("Generation")),G.Get(TEXT("SequenceGeneration"))));
        E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioWaiting"))));
        auto* Action=G.In(TEXT("Action"));auto* Select=Equal(G,Action,1);E=G.Guard(E,G.Binary(TEXT("BooleanOR"),Select,G.Get(TEXT("SequenceCanEdit"))));
        auto* EditWait=G.Binary(TEXT("BooleanAND"),Equal(G,Action,2),Equal(G,OverlayComboIndex(G,TEXT("SequenceKindInput")),1));auto* WaitGate=G.Branch(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),EditWait),OverlayValidNumber(G,TEXT("SequenceDurationInput"),0,60000)));G.End(G.SetText(WaitGate->GetElsePin(),TEXT("SequenceStatusText"),OverlayLocalized(G,TEXT("Enter a whole number from 0 to 60000 ms."),TEXT("Insira um número inteiro de 0 a 60000 ms."))));E=WaitGate->GetThenPin();
        auto* MoveGate=G.Branch(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,Action,7)),OverlayValidNumber(G,TEXT("SequencePositionInput"),1,G.Get(TEXT("SequenceCount")))));G.End(G.SetText(MoveGate->GetElsePin(),TEXT("SequenceStatusText"),OverlayLocalized(G,TEXT("Choose a position within this sequence."),TEXT("Escolha uma posição dentro desta sequência."))));E=MoveGate->GetThenPin();
        auto* Positive=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Greater_IntInt"));G.Link(G.In(TEXT("Index")),G.Pin(Positive,TEXT("A")));G.Lit(Positive,TEXT("B"),TEXT("0"));
        auto* Within=G.Binary(TEXT("BooleanAND"),Positive->GetReturnValuePin(),G.Binary(TEXT("LessEqual_IntInt"),G.In(TEXT("Index")),G.Get(TEXT("SequenceCount"))));
        // Mode, timing and inventory apply to the bot even without a first step.
        auto* BehaviorAction=Equal(G,Action,16);
        for(int32 Code=17;Code<=23;++Code)BehaviorAction=G.Binary(TEXT("BooleanOR"),BehaviorAction,Equal(G,Action,Code));
        Within=G.Binary(TEXT("BooleanOR"),Within,BehaviorAction);
        auto* Append=G.Binary(TEXT("BooleanOR"),Equal(G,Action,3),Equal(G,Action,4));auto* Undo=G.Binary(TEXT("BooleanAND"),Equal(G,Action,8),G.Get(TEXT("SequenceCanUndo")));E=G.Guard(E,G.Binary(TEXT("BooleanOR"),Within,G.Binary(TEXT("BooleanOR"),Equal(G,Action,9),G.Binary(TEXT("BooleanOR"),Append,Undo))));

        E=G.Set(E,TEXT("SequencePendingRevision"),G.Get(TEXT("SessionRevision")));E=G.Set(E,TEXT("SequencePendingGeneration"),G.In(TEXT("Generation")));E=G.Set(E,TEXT("SequencePendingToken"),G.Get(TEXT("SequenceToken")));E=G.Set(E,TEXT("SequencePendingIndex"),G.In(TEXT("Index")));
        auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(OverlayComboIndex(G,TEXT("SequenceKindInput")),G.Pin(Add,TEXT("A")));G.Lit(Add,TEXT("B"),TEXT("1"));E=G.Set(E,TEXT("SequencePendingKind"),Add->GetReturnValuePin());
        E=G.Set(E,TEXT("SequencePendingActionSlot"),OverlayComboIndex(G,TEXT("SequenceActionInput")));E=G.Set(E,TEXT("SequencePendingTarget"),OverlayComboIndex(G,TEXT("SequenceTargetInput")));E=G.Set(E,TEXT("SequencePendingDurationMs"),SelectNumber(G,Equal(G,Action,23),OverlayNumber(G,TEXT("OverlayReactionValue")),OverlayNumber(G,TEXT("SequenceDurationInput"))));E=G.Set(E,TEXT("SequencePendingDestinationIndex"),SelectNumber(G,Equal(G,Action,24),G.Get(TEXT("SequenceDropIndex")),OverlayNumber(G,TEXT("SequencePositionInput"))));E=G.Set(E,TEXT("SequencePendingName"),G.ToString(G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(TEXT("SequenceNameInput")))->GetReturnValuePin()));E=G.Set(E,TEXT("SequencePendingAction"),Action);G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshSequenceEditor"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_OverlayFonts")));auto* E=G.Guard(G.Start(),G.Valid(G.Get(TEXT("BodyFont"))));TArray<UWidget*> Widgets;P->WidgetTree->GetAllWidgets(Widgets);
        for(auto* W:Widgets)if(W->GetName().StartsWith(TEXT("Overlay"))||W->GetName().StartsWith(TEXT("Sequence"))){if(Cast<UTextBlock>(W))E=SetFont(G,E,*W->GetName());else if(Cast<UEditableTextBox>(W))E=OverlayInputFont(G,E,*W->GetName());}G.End(E);if(!Check(G,Errors))return false;
    }
    return true;
}

bool OverlayBindings(UWidgetBlueprint* P,FString& Errors)
{
    for(const TCHAR* Name:{TEXT("OverlayTriggerInput"),TEXT("OverlayRangeInput"),TEXT("SequenceKindInput"),TEXT("SequenceActionInput"),TEXT("SequenceTargetInput")})
    {
        FDelegateEditorBinding B;B.ObjectName=Name;B.PropertyName=TEXT("OnGenerateWidgetEvent");B.FunctionName=TEXT("OSPlus_OverlayGenerateChoice");B.Kind=EBindingKind::Function;P->Bindings.Remove(B);P->Bindings.Add(B);
    }
    Graph G(P,OverlayEvents(P,TEXT("PracticeOverlayEvents")));
    // The personal shortcut must still work when a host has paused swaps.
    // Route through the existing guarded request so the catalog ownership and
    // controller checks are identical to opening it from the native tabs.
    UK2Node_CallFunction* OpenPersonal=nullptr;
    UK2Node_CallFunction* CharacterTab=nullptr;
    for(const auto& Page:P->UbergraphPages)for(auto& Node:Page->Nodes)
    {
        auto* Event=Cast<UK2Node_ComponentBoundEvent>(Node.Get());
        if(!Event||Event->DelegatePropertyName!=TEXT("OnClicked"))continue;
        bool Tab=Event->ComponentPropertyName==TEXT("CharacterButton");
        if(!Tab&&Event->ComponentPropertyName!=TEXT("EntryButton"))continue;
        auto* Then=Event->FindPin(UEdGraphSchema_K2::PN_Then);
        auto* First=PracticeFeedback::FirstCall(Then);
        if(First && First->FunctionReference.GetMemberName()==PracticeFeedback::Dispatch)
            First=PracticeFeedback::FirstCall(First->GetThenPin());
        (Tab?CharacterTab:OpenPersonal)=First;
    }
    if(!OpenPersonal||OpenPersonal->FunctionReference.GetMemberName()!=TEXT("OSPlus_RequestOpen"))
    { Errors+=TEXT("Missing personal picker request binding. ");return false; }
    // Returning to the personal character tab after leaving a bot catalog
    // must retire the old bot target, even for two clicks in one Lua frame.
    if(!CharacterTab){ Errors+=TEXT("Missing striker tab binding. ");return false; }
    if(CharacterTab->FunctionReference.GetMemberName()==TEXT("OSPlus_Navigate")||CharacterTab->FunctionReference.GetMemberName()==TEXT("OSPlus_RequestOpen"))
    {
        CharacterTab->SetFromFunction(P->SkeletonGeneratedClass->FindFunctionByName(TEXT("OSPlus_PersonalTab")));
        CharacterTab->ReconstructNode();
    }
    if(CharacterTab->FunctionReference.GetMemberName()!=TEXT("OSPlus_PersonalTab"))
    { Errors+=TEXT("Unexpected striker tab binding. ");return false; }
    G.Lit(CharacterTab,TEXT("Kind"),TEXT("1"));
    auto* Destination=OpenPersonal->FindPin(TEXT("Kind"));
    if(!Destination){ Errors+=TEXT("Missing personal picker destination. ");return false; }
    if(!Destination->LinkedTo.Num())
    {
        Graph Nav(P,OpenPersonal->GetGraph());
        auto* Fallback=Nav.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));
        Nav.Link(Nav.Get(TEXT("CanChooseAwakening")),Nav.Pin(Fallback,TEXT("bPickA")));
        Nav.Lit(Fallback,TEXT("A"),TEXT("2")); Nav.Lit(Fallback,TEXT("B"),TEXT("3"));
        auto* AsByte=Nav.Call(UKismetMathLibrary::StaticClass(),TEXT("Conv_IntToByte"));
        Nav.Link(SelectNumber(Nav,Nav.Get(TEXT("CanChooseCharacter")),1,Fallback->GetReturnValuePin()),Nav.Pin(AsByte,TEXT("InInt")));
        Nav.Link(AsByte->GetReturnValuePin(),Destination);
        if(!Check(Nav,Errors))return false;
    }
    for(const auto& Tab:PracticeNav::Tabs)
    {
        auto* Click=Bound(G,Tab.Key,TEXT("OnClicked"));
        auto* Request=G.Own(TEXT("OSPlus_OverlayRequest"));
        G.Lit(Request,TEXT("Action"),*FString::FromInt(Tab.Intent));
        G.Chain(G.Pin(Click,UEdGraphSchema_K2::PN_Then),Request);
    }
    const TPair<const TCHAR*,int32> HUD[]={
        {TEXT("OverlayEdit"),1},{TEXT("OverlayStart"),2},{TEXT("OverlayRetry"),3},
        {TEXT("OverlayFriends"),5},{TEXT("OverlayCooldowns"),6},{TEXT("OverlayEnergy"),7},{TEXT("OverlayCore"),8},
        {TEXT("OverlayStartFooter"),2},{TEXT("OverlayRetryFooter"),3},{TEXT("OverlayBrowse"),10},
        {TEXT("OverlayRally"),11},{TEXT("OverlayDefend"),12},{TEXT("OverlayRead"),13},{TEXT("OverlayArena"),14},
        {TEXT("StudioRetryDiscard"),29},{TEXT("StudioRetryCancel"),30},
        {TEXT("StudioFieldDiscard"),29},{TEXT("StudioFieldCancel"),30}
    };
    for(const auto& Entry:HUD)
    {
        auto* Click=Bound(G,Entry.Key,TEXT("OnClicked"));
        auto* E=G.Pin(Click,UEdGraphSchema_K2::PN_Then);
        if(Entry.Value==29||Entry.Value==30)
        {
            auto* InEditor=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),OverlayPage(G));
            E=G.Guard(E,FString(Entry.Key).StartsWith(TEXT("StudioField"))?G.Unary(TEXT("Not_PreBool"),InEditor):InEditor);
        }
        auto* Request=G.Own(TEXT("OSPlus_OverlayRequest"));
        G.Lit(Request,TEXT("Action"),*FString::FromInt(Entry.Value));
        G.Chain(E,Request);
    }
    {
        auto* Click=Bound(G,TEXT("OverlayQueue"),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),OverlayIdle(G));auto* Branch=G.Branch(E,G.Get(TEXT("IsOpen")));
        auto* Navigate=G.Own(TEXT("OSPlus_Navigate"));G.Lit(Navigate,TEXT("Kind"),TEXT("5"));G.Chain(Branch->GetThenPin(),Navigate);
        auto* Open=G.Own(TEXT("OSPlus_RequestOpen"));G.Lit(Open,TEXT("Kind"),TEXT("5"));G.Chain(Branch->GetElsePin(),Open);
    }
    {
        auto* Click=Bound(G,TEXT("OverlayDock"),TEXT("OnClicked"));auto* E=G.Set(G.Pin(Click,UEdGraphSchema_K2::PN_Then),TEXT("OverlayDockLeft"),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayDockLeft"))));auto* Branch=G.Branch(E,G.Get(TEXT("OverlayDockLeft")));
        for(bool Left:{false,true})
        {
            auto* Slot=G.Call(UWidgetLayoutLibrary::StaticClass(),TEXT("SlotAsScaleBoxSlot"));
            G.Link(G.Get(TEXT("PracticeRoot")),G.Pin(Slot,TEXT("Widget")));
            auto* Align=G.Call(UScaleBoxSlot::StaticClass(),TEXT("SetHorizontalAlignment"),Slot->GetReturnValuePin());
            G.Lit(Align,TEXT("InHorizontalAlignment"),Left?TEXT("HAlign_Left"):TEXT("HAlign_Right"));
            G.Chain(G.Chain(Left?Branch->GetThenPin():Branch->GetElsePin(),Align),G.Own(TEXT("OSPlus_RefreshOverlay")));
        }
    }
    const TCHAR* Buttons[]={TEXT("SequenceApply"),TEXT("SequenceAddAction"),TEXT("SequenceAddWait"),TEXT("SequenceDuplicate"),TEXT("SequenceRemove"),TEXT("SequenceMove"),TEXT("SequenceUndo"),TEXT("SequenceUp"),TEXT("SequenceDown"),TEXT("SequenceRename")};
    const int32 Kinds[]={2,3,4,5,6,7,8,7,7,9};
    for(int I=0;I<UE_ARRAY_COUNT(Buttons);++I)
    {
        auto* Click=Bound(G,Buttons[I],TEXT("OnClicked"));auto* E=G.Pin(Click,UEdGraphSchema_K2::PN_Then);
        if(I==7||I==8){auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(Add,TEXT("A")));G.Lit(Add,TEXT("B"),I==7?TEXT("-1"):TEXT("1"));E=OverlaySetNumber(G,E,TEXT("SequencePositionInput"),Add->GetReturnValuePin());}
        auto* Request=G.Own(TEXT("OSPlus_SequenceRequest"));G.Lit(Request,TEXT("Action"),*FString::FromInt(Kinds[I]));G.Link(G.Get(TEXT("SequenceSelectedIndex")),G.Pin(Request,TEXT("Index")));G.Link(G.Get(TEXT("SequenceGeneration")),G.Pin(Request,TEXT("Generation")));G.Chain(E,Request);
    }
    {
        auto* Choice=Bound(G,TEXT("SequenceKindInput"),TEXT("OnSelectionChanged"));auto* E=G.Guard(G.Pin(Choice,UEdGraphSchema_K2::PN_Then),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("SequencePublishing"))));G.Chain(E,G.Own(TEXT("OSPlus_RefreshSequenceEditor")));
    }
    for(int32 I=0;I<3;++I){auto* Changed=Bound(G,I==0?TEXT("OverlayTriggerInput"):I==1?TEXT("OverlayRangeInput"):TEXT("OverlayTimingInput"),I<2?TEXT("OnSelectionChanged"):TEXT("OnTextCommitted"));auto* Update=G.Own(TEXT("OSPlus_OverlayRuleChoice"));G.Lit(Update,TEXT("Kind"),*FString::FromInt(I));G.Chain(G.Pin(Changed,UEdGraphSchema_K2::PN_Then),Update);}
    if(!Check(G,Errors))return false;
    // Existing rules/roster actions remain revisioned; the studio is another
    // presentation of the same roster, not a second bot list owned by BP.
    for(const TCHAR* Name:{TEXT("OSPlus_SetupRequest")})
    {
        auto* F=FindGraph(P,Name);if(!F)continue;
        for(const auto& Node:F->Nodes)if(auto* C=Cast<UK2Node_CallFunction>(Node.Get()))if(C->FunctionReference.GetMemberName()==TEXT("EqualEqual_ByteByte"))
        {
            auto* A=C->FindPin(TEXT("A"));auto* B=C->FindPin(TEXT("B"));if(!A||!B||B->DefaultValue!=TEXT("3")||A->LinkedTo.Num()!=1)continue;
            auto* Variable=Cast<UK2Node_VariableGet>(A->LinkedTo[0]->GetOwningNode());if(!Variable||Variable->GetVarName()!=TEXT("ActiveKind"))continue;
            Graph Patch(P,F);auto* Out=C->GetReturnValuePin();auto Links=Out->LinkedTo;Out->BreakAllPinLinks();auto* Either=Patch.Binary(TEXT("BooleanOR"),Out,Patch.IsKind(Patch.Get(TEXT("ActiveKind")),6));for(auto* Link:Links)Patch.Link(Either,Link);if(!Check(Patch,Errors))return false;break;
        }
    }
    // The saved BotStudioEvents include the same page check before each row.
    for(const auto& Page:P->UbergraphPages)
    {
        if(Page->GetFName()==TEXT("PracticeOverlayEvents"))continue;
        const auto Nodes=Page->Nodes;
        for(const auto& Node:Nodes)if(auto* C=Cast<UK2Node_CallFunction>(Node.Get()))if(C->FunctionReference.GetMemberName()==TEXT("EqualEqual_ByteByte"))
        {
            auto* A=C->FindPin(TEXT("A"));auto* B=C->FindPin(TEXT("B"));if(!A||!B||B->DefaultValue!=TEXT("3")||A->LinkedTo.Num()!=1)continue;
            auto* Variable=Cast<UK2Node_VariableGet>(A->LinkedTo[0]->GetOwningNode());if(!Variable||Variable->GetVarName()!=TEXT("ActiveKind"))continue;
            Graph Patch(P,Page);auto* Out=C->GetReturnValuePin();auto Links=Out->LinkedTo;Out->BreakAllPinLinks();auto* Either=Patch.Binary(TEXT("BooleanOR"),Out,Patch.IsKind(Patch.Get(TEXT("ActiveKind")),6));for(auto* Link:Links)Patch.Link(Either,Link);if(!Check(Patch,Errors))return false;
        }
    }
    // Cross-mailbox guard prevents a trigger edit racing a sequence reorder.
    for(const TCHAR* Name:{TEXT("OSPlus_BotRequest"),TEXT("OSPlus_BeginBotPlacement")})
    {
        auto* F=FindGraph(P,Name);Graph Patch(P,F);auto* Start=Patch.Start();if(!Start||Start->LinkedTo.Num()!=1){Errors+=TEXT("bot request entry seam unavailable; ");return false;}
        auto* Next=Start->LinkedTo[0];Start->BreakLinkTo(Next);auto* E=Patch.Guard(Start,Equal(Patch,Patch.Get(TEXT("SequencePendingAction")),0));E=Patch.Guard(E,Patch.Unary(TEXT("Not_PreBool"),Patch.Get(TEXT("SequencePublishing"))));Patch.Link(E,Next);if(!Check(Patch,Errors))return false;
    }
    return Append(P,TEXT("OSPlus_RefreshDesktop"),TEXT("OSPlus_RefreshOverlay"),Errors)
        &&Append(P,TEXT("OSPlus_RefreshSetup"),TEXT("OSPlus_RefreshOverlay"),Errors)
        &&Append(P,TEXT("OSPlus_RefreshBotRules"),TEXT("OSPlus_RefreshOverlay"),Errors)
        &&Append(P,TEXT("OSPlus_SetFonts"),TEXT("OSPlus_OverlayFonts"),Errors)
        &&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ClearSequenceIntent"),Errors)
        &&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ClearOverlayIntent"),Errors);
}
}

#include "OSPlusPracticeUIInspector.inl"
namespace PracticeBotUI {
#include "OSPlusPracticeUIMarks.inl"
#include "OSPlusPracticeUIDock.inl"
#include "OSPlusPracticeUITraining.inl"
#include "OSPlusPracticeUITiles.inl"
#include "OSPlusPracticeUIAccess.inl"
#include "OSPlusPracticeUIBehavior.inl"
#include "OSPlusPracticeUISequenceDrag.inl"
#include "OSPlusPracticeUINavigation.inl"
#include "OSPlusPracticeUICards.inl"
#include "OSPlusPracticeUILaunch.inl"
#include "OSPlusPracticeUIInput.inl"
#include "OSPlusPracticeUIPlayHint.inl"
}

FString UOSPlusPracticeBotUIAuthoringLibrary::AddPracticeOverlayUI()
{
    using namespace PracticeBotUI;auto* P=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker"));
    if(!P)return TEXT("ERROR: saved Practice picker unavailable");FString Errors;
    auto* R=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeSequenceRow.WBP_PracticeSequenceRow"));if(!R)R=Cast<UWidgetBlueprint>(Make(TEXT("WBP_PracticeSequenceRow"),true));
    auto* C=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeChoiceItem.WBP_PracticeChoiceItem"));if(!C)C=Cast<UWidgetBlueprint>(Make(TEXT("WBP_PracticeChoiceItem"),true));
    if(!R||!C||!OverlayTree(P,Errors)||!InspectorTree(P,Errors)||!InspectorPolishTree(P,Errors))return TEXT("ERROR overlay tree: ")+Errors;DeclareOverlay(P);DeclareInspector(P);
    if(!PracticeDockTree(P,Errors)||!Training::Tree(P,Errors)||!Access::Tree(P,Errors)||!Behavior::Tree(P,Errors))return TEXT("ERROR Practice dock: ")+Errors;
    SequenceDrag::Layout(P);
    PracticeNav::Tree(P);
    PresetCards::Tree(P);
    TrialLaunch::Tree(P);
    Behavior::FinalizeInspector(P);
    PracticeNav::FinalizeShell(P);
    PlayHint::Tree(P);
    for(const TCHAR* N:{TEXT("MarkerPoint"),TEXT("MarkerFrom")})EnsureState(C,N,Type(UEdGraphSchema_K2::PC_Struct,TBaseStructure<FVector>::Get()));EnsureState(C,TEXT("MarkerKind"),Int());EnsureState(C,TEXT("MarkerStepIndex"),Int());
    auto* Tile=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeTile.WBP_PracticeTile"));
    if(!Tile||!Compile(P,Errors)||!PracticeDockTiles(P,Tile,Errors)||!SequenceRow(P,R,Errors)||!InspectorRow(R,Errors)||!SequenceDrag::Build(P,R,Errors)||!OverlayChoiceItem(C,Errors)||!Compile(C,Errors)||!OverlayFunctions(P,R,C,Errors)||!OverlayBindings(P,Errors)||!InspectorFunctions(P,R,C,Errors)||!InspectorBindings(P,C,Errors)||!PracticeDockGraphs(P,Errors)||!Training::Graphs(P,Errors)||!Access::Graphs(P,Tile,Errors)||!Behavior::Graphs(P,Errors)||!PracticeNav::Graphs(P,Errors)||!PresetCards::Graphs(P,Errors)||!TrialLaunch::Graphs(P,Errors)||!PlayHint::Graphs(P,Errors)||!Compile(P,Errors))return TEXT("ERROR overlay graphs: ")+Errors;
    if(!PracticeInput::Build(P,Tile,Errors))return TEXT("ERROR Practice input: ")+Errors;
    if(!PracticeFeedback::Build(Tile,Errors)||!PracticeFeedback::Build(R,Errors)||!PracticeFeedback::Build(P,Errors))return TEXT("ERROR Practice feedback: ")+Errors;
    const FString Tested=TestPracticeOverlayUI();if(!Tested.StartsWith(TEXT("PASS")))return Tested;
    if(!Save(P)||!Save(R)||!Save(C)||!Save(Tile))return TEXT("ERROR saving Practice overlay widgets");return TEXT("PASS: floating Practice HUD, shared setup roster and generation-safe sequence editor saved; ")+Tested;
}

FString UOSPlusPracticeBotUIAuthoringLibrary::TestPracticeOverlayUI()
{
    using namespace PracticeBotUI;auto* P=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker"));auto* R=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeSequenceRow.WBP_PracticeSequenceRow"));
    if(!P||!R||!P->GeneratedClass||!R->GeneratedClass)return TEXT("ERROR overlay assets absent");FString Errors;int32 Passed=0;
    auto* FeedbackTile=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeTile.WBP_PracticeTile"));
    auto* FeedbackHome=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeHomeHint.WBP_PracticeHomeHint"));
    for(auto* WidgetBP:{P,R,FeedbackTile,FeedbackHome})
        if(!PracticeFeedback::Verify(WidgetBP,Errors))return TEXT("ERROR Practice feedback readback: ")+Errors;
    auto Check=[&](bool Value,const TCHAR* Message){if(Value)++Passed;else Errors+=FString(Message)+TEXT("; ");};
    PracticeInput::Verify(P,FeedbackTile,Check);
    auto* W=NewObject<UUserWidget>(GetTransientPackage(),P->GeneratedClass);if(!W||!W->Initialize())return TEXT("ERROR overlay fixture initialization");
    PlayHint::Verify(W,Check);
    auto B=[&](const TCHAR* N,bool V){auto* F=FindFProperty<FBoolProperty>(P->GeneratedClass,N);if(F)F->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing bool "))+N;};
    auto I=[&](const TCHAR* N,int32 V){auto* F=FindFProperty<FIntProperty>(P->GeneratedClass,N);if(F)F->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing int "))+N;};
    auto Get=[&](const TCHAR* N){auto* F=FindFProperty<FIntProperty>(P->GeneratedClass,N);return F?F->GetPropertyValue_InContainer(W):-1;};
    auto Call=[&](const TCHAR* N){auto* F=W->FindFunction(N);if(!F){Errors+=FString(TEXT("missing function "))+N;return;}FStructOnScope Params(F);W->ProcessEvent(F,Params.GetStructMemory());};
    auto Click=[&](const TCHAR* N){auto* Btn=Cast<UButton>(W->WidgetTree->FindWidget(N));if(Btn)Btn->OnClicked.Broadcast();else Errors+=FString(TEXT("missing button "))+N;};
    auto Enabled=[&](const TCHAR* N){auto* Widget=W->WidgetTree->FindWidget(N);return Widget&&Widget->GetIsEnabled();};
    auto Visible=[&](const TCHAR* N){auto* Widget=W->WidgetTree->FindWidget(N);return Widget&&Widget->GetVisibility()!=ESlateVisibility::Collapsed;};
    Check(W->WidgetTree->RootWidget->IsA<UCanvasPanel>()&&W->WidgetTree->RootWidget->GetVisibility()==ESlateVisibility::SelfHitTestInvisible,TEXT("full-view transparent canvas retained"));
    Check(W->WidgetTree->FindWidget(TEXT("OverlayHUD"))&&W->WidgetTree->FindWidget(TEXT("OverlayWarmup"))&&W->WidgetTree->FindWidget(TEXT("SequenceRows")),TEXT("persistent HUD and dynamic sequence surface exist"));
    B(TEXT("CanOpen"),true);B(TEXT("OverlayHost"),true);B(TEXT("OverlayCanEdit"),true);B(TEXT("OverlayCanStart"),true);B(TEXT("OverlayCanRetry"),true);B(TEXT("OverlayCanSave"),true);B(TEXT("OverlayPaused"),true);I(TEXT("SessionRevision"),37);Call(TEXT("OSPlus_RefreshOverlay"));
    Check(Visible(TEXT("OverlayStart"))&&Enabled(TEXT("OverlayStart"))&&!Visible(TEXT("BotRun")),TEXT("paused host has persistent Start and no legacy Run"));
    Click(TEXT("OverlayStart"));Check(Get(TEXT("OverlayPendingAction"))==2&&Get(TEXT("OverlayPendingRevision"))==37,TEXT("closed-panel Start publishes revisioned intent"));Click(TEXT("OverlayRetry"));Check(Get(TEXT("OverlayPendingAction"))==2,TEXT("HUD mailbox is not overwritten"));Call(TEXT("OSPlus_ClearOverlayIntent"));
    B(TEXT("OverlayHost"),false);B(TEXT("OverlayCanStart"),false);B(TEXT("OverlayCanEdit"),false);B(TEXT("OverlayCanSave"),false);B(TEXT("OverlayCanRetry"),false);Call(TEXT("OSPlus_RefreshOverlay"));Click(TEXT("OverlayCore"));Check(Get(TEXT("OverlayPendingAction"))==0&&!Visible(TEXT("OverlayCore")),TEXT("guest cannot respawn shared Core"));Click(TEXT("OverlayEnergy"));Check(Get(TEXT("OverlayPendingAction"))==7,TEXT("guest can fill own energy"));Call(TEXT("OSPlus_ClearOverlayIntent"));
    Check(!Visible(TEXT("OverlayEdit"))&&!Visible(TEXT("StudioPlaceCore"))&&!Visible(TEXT("OverlayStart")),TEXT("guest has no host setup or placement actions"));
    {
        auto* Session=FindFProperty<FObjectPropertyBase>(P->GeneratedClass,TEXT("SessionPC"));
        // RequestOpen checks validity only. Never run Open or input on this sentinel.
        Session->SetObjectPropertyValue_InContainer(W,GetMutableDefault<APlayerController>());
        auto Personal=[&](bool Character,bool Awakening,bool Open,uint8 Expected)
        {
            B(TEXT("CanChooseCharacter"),Character); B(TEXT("CanChooseAwakening"),Awakening); B(TEXT("IsOpen"),Open);
            B(TEXT("OpenRequestReady"),false);
            FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,Open?5:0);
            Call(TEXT("OSPlus_RefreshOverlay")); Click(TEXT("EntryButton"));
            return Enabled(TEXT("EntryButton"))&&FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("OpenRequestReady"))->GetPropertyValue_InContainer(W)&&
                FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("OpenRequestKind"))->GetPropertyValue_InContainer(W)==Expected;
        };
        Check(Personal(false,true,false,2),TEXT("paused guest can open awakenings without character permission"));
        Check(Personal(false,true,true,2),TEXT("paused guest can return to awakenings from queue"));
        Check(Personal(false,false,false,3),TEXT("roster remains reachable when both personal catalogs are unavailable"));
        Check(Personal(true,true,false,1),TEXT("personal picker prefers striker when swaps are allowed"));
        B(TEXT("IsOpen"),true);B(TEXT("OpenRequestReady"),false);
        FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,2);
        Click(TEXT("CharacterButton"));
        Check(FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("OpenRequestReady"))->GetPropertyValue_InContainer(W)&&
            FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("OpenRequestKind"))->GetPropertyValue_InContainer(W)==1,TEXT("return from another tab explicitly requests the personal character catalog"));
        FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,1);
        auto* Availability=W->FindFunction(TEXT("OSPlus_SetAvailability"));
        FStructOnScope Args(Availability);
        for(auto* Field:{TEXT("CanOpen"),TEXT("CanChooseCharacter"),TEXT("CanChooseAwakening")})
            FindFProperty<FBoolProperty>(Availability,Field)->SetPropertyValue_InContainer(Args.GetStructMemory(),true);
        W->ProcessEvent(Availability,Args.GetStructMemory());
        B(TEXT("OpenRequestReady"),false);
        Click(TEXT("CharacterButton"));
        Check(Enabled(TEXT("CharacterButton"))&&Enabled(TEXT("EntryButton"))&&!FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("OpenRequestReady"))->GetPropertyValue_InContainer(W),
            TEXT("active character tab retains its style and cannot redirect a pending bot choice to the player"));
        Session->SetObjectPropertyValue_InContainer(W,nullptr);
        B(TEXT("OpenRequestReady"),false); B(TEXT("CanChooseCharacter"),false); B(TEXT("CanChooseAwakening"),false);
    }
    B(TEXT("IsOpen"),true);FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,6);I(TEXT("SequenceGeneration"),4);I(TEXT("SequenceSelectedIndex"),1);I(TEXT("SequenceCount"),3);B(TEXT("SequenceCanEdit"),true);B(TEXT("SequenceCanUndo"),true);Call(TEXT("OSPlus_RefreshOverlay"));Call(TEXT("OSPlus_RefreshSequenceEditor"));
    auto* Width=Cast<USizeBox>(W->WidgetTree->FindWidget(TEXT("PopoverSize")));Check(Width&&Width->GetWidthOverride()==660&&!Visible(TEXT("StudioBoard"))&&!Visible(TEXT("OverlayRosterSize"))&&Visible(TEXT("BotRulesPanel"))&&!Visible(TEXT("DesktopNavigation")),TEXT("bot inspector is compact with no permanent roster or general tabs"));
    {
        auto* Page=FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"));
        Click(TEXT("StudioTabArena"));
        Check(!Visible(TEXT("StudioTabs"))&&!Get(TEXT("OverlayPendingAction")),TEXT("guests cannot select a setup tab"));
        Page->SetPropertyValue_InContainer(W,7);
        B(TEXT("CanChooseCharacter"),true); B(TEXT("OverlayHost"),true); B(TEXT("OverlayCanEdit"),true);
        Call(TEXT("OSPlus_RefreshOverlay"));
        Check(Visible(TEXT("OverlayLibrary"))&&!Visible(TEXT("PickerBody"))&&!Visible(TEXT("DesktopNavigation"))&&
            !Visible(TEXT("OverlayWorkspaceSize")),TEXT("drill library is the only page and never pauses through a native tab"));
        for(const auto& Tab:PracticeNav::Tabs)
        {
            const uint8 Source=Tab.Kind==7?3:7;
            Page->SetPropertyValue_InContainer(W,Source);
            Call(TEXT("OSPlus_RefreshOverlay"));
            Check(Visible(TEXT("StudioTabs"))&&Enabled(TEXT("StudioTabs")),TEXT("host can switch setup tabs"));
            Click(Tab.Key);Click(TEXT("StudioTabBots"));
            Check(Get(TEXT("OverlayPendingAction"))==Tab.Intent&&Get(TEXT("OverlayPendingRevision"))==37&&
                Page->GetPropertyValue_InContainer(W)==Source,TEXT("a tab publishes one session intent and waits for the host"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
            Page->SetPropertyValue_InContainer(W,Tab.Kind);
            B(TEXT("OverlayBrowsing"),Tab.Kind==8);
            Call(TEXT("OSPlus_RefreshOverlay"));Click(Tab.Key);
            Check(Visible(TEXT("StudioTabs"))&&!Get(TEXT("OverlayPendingAction")),TEXT("reselecting a tab preserves its draft"));
        }
        Page->SetPropertyValue_InContainer(W,8);
        B(TEXT("OverlayBrowsing"),false);
        Call(TEXT("OSPlus_RefreshOverlay"));Click(TEXT("StudioTabArena"));
        Check(!Visible(TEXT("StudioTabs"))&&!Get(TEXT("OverlayPendingAction")),TEXT("preset details retain their own navigation"));
        for(auto& Tool:Access::Tools)
        {
            if(Tool.Code==19)continue; // Requires a real code in the detail fixture.
            Click(Tool.Key);
            Check(Get(TEXT("OverlayPendingAction"))==Tool.Code&&Get(TEXT("OverlayPendingRevision"))==37,TEXT("shared and local tools publish distinct revisioned intents"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
        }
        Page->SetPropertyValue_InContainer(W,7);
        for(auto& Destination:Access::Pages)
        {
            B(Destination.Gate,true); Click(Destination.Key);
            Check(Page->GetPropertyValue_InContainer(W)==Destination.Kind,TEXT("context destination opens without intermediate pages"));
            if(Destination.Kind==1||Destination.Kind==2)
            {
                auto* Grid=CastChecked<USizeBox>(W->WidgetTree->FindWidget(TEXT("GridMaximum")));
                auto* Info=CastChecked<USizeBox>(W->WidgetTree->FindWidget(TEXT("InspectionSize")));
                Check(Visible(TEXT("OverlaySelf"))&&Grid->GetHeightOverride()+Info->GetHeightOverride()==420,
                    TEXT("personal tabs share one fixed envelope and player controls"));
            }
        }
        auto BackAvailable=[&](bool Available){
            auto* Fn=W->FindFunction(TEXT("OSPlus_SetBackAvailable"));
            FStructOnScope Args(Fn);
            FindFProperty<FBoolProperty>(Fn,TEXT("Available"))->SetPropertyValue_InContainer(Args.GetStructMemory(),Available);
            W->ProcessEvent(Fn,Args.GetStructMemory());
        };
        auto Escape=[&](bool Repeat=false,FKey Key=EKeys::Escape){
            auto* Fn=W->FindFunction(TEXT("OnPreviewKeyDown"));
            FStructOnScope Args(Fn);
            auto* Input=FindFProperty<FStructProperty>(Fn,TEXT("InKeyEvent"));
            *Input->ContainerPtrToValuePtr<FKeyEvent>(Args.GetStructMemory())=FKeyEvent(Key,FModifierKeysState(),0,Repeat,0,0);
            W->ProcessEvent(Fn,Args.GetStructMemory());
            return CastFieldChecked<FStructProperty>(Fn->GetReturnProperty())->ContainerPtrToValuePtr<FEventReply>(
                Args.GetStructMemory())->NativeReply.IsEventHandled();
        };
        auto* Origin=FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("OverlayBackKind"));
        Page->SetPropertyValue_InContainer(W,8);BackAvailable(true);
        B(TEXT("OverlayBrowsing"),true);
        {
            Click(TEXT("OverlayCopyCode"));
            Check(!Get(TEXT("OverlayPendingAction")),TEXT("the library cannot copy a stale code"));
            auto* Field=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("OverlayLibrarySearch")));
            auto Before=Get(TEXT("OverlayLibraryQueryRevision"));
            Field->OnTextChanged.Broadcast(FText::FromString(TEXT("Juliette")));
            Check(Get(TEXT("OverlayLibraryQueryRevision"))==Before+1&&Get(TEXT("OverlayPendingAction"))==0&&
                FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("OverlayLibraryQuery"))->GetPropertyValue_InContainer(W)==TEXT("Juliette"),
                TEXT("search publishes a separate query revision without consuming click intent"));
            for(int32 Slot=0;Slot<6;++Slot)
            {
                Click(*RowName(TEXT("OverlayLibraryRow"),Slot));
                Check(Get(TEXT("OverlayPendingAction"))==35+Slot,TEXT("setup row publishes the correct page offset"));
                Call(TEXT("OSPlus_ClearOverlayIntent"));
            }
            B(TEXT("OverlayHost"),false);
            Click(TEXT("OverlayLibraryRow0"));
            Check(!Get(TEXT("OverlayPendingAction")),TEXT("guests cannot pick a saved setup"));
            B(TEXT("OverlayHost"),true);
            B(TEXT("OverlayLibraryCanNext"),true); B(TEXT("OverlayLibraryCanPrev"),false);
            Check(!Escape(false,EKeys::PageUp)&&!Escape(true,EKeys::PageDown)&&!Get(TEXT("OverlayPendingAction")),TEXT("no navigation before first page or on repeat"));
            Check(Escape(false,EKeys::PageDown)&&Get(TEXT("OverlayPendingAction"))==17,TEXT("next page key on setup library"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
            B(TEXT("OverlayLibraryCanPrev"),true);
            Check(Escape(false,EKeys::PageUp)&&Get(TEXT("OverlayPendingAction"))==16,TEXT("previous page key on setup library"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
            B(TEXT("OverlayBrowsing"),false);
            Check(!Escape(false,EKeys::PageDown)&&!Get(TEXT("OverlayPendingAction")),TEXT("detail keeps normal key behavior"));
            Check(Escape()&&Get(TEXT("OverlayPendingAction"))==28&&Origin->GetPropertyValue_InContainer(W)==8,TEXT("setup details return through managed Back"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
        }
        Page->SetPropertyValue_InContainer(W,3);BackAvailable(false);
        {
            auto Gate=[&](bool State){
                for(auto* Name:{TEXT("OverlayHost"),TEXT("OverlayCanStart"),TEXT("OverlayCanRetry"),TEXT("SetupAllowed"),TEXT("SetupShared")})B(Name,State);
            };
            Gate(true);
            auto* Fn=W->FindFunction(TEXT("OSPlus_SetTrialKeys"));FStructOnScope Keys(Fn);
            *FindFProperty<FStructProperty>(Fn,TEXT("StartKey"))->ContainerPtrToValuePtr<FInputChord>(Keys.GetStructMemory())=FInputChord(EKeys::F8);
            *FindFProperty<FStructProperty>(Fn,TEXT("RetryKey"))->ContainerPtrToValuePtr<FInputChord>(Keys.GetStructMemory())=FInputChord(EKeys::F9);
            W->ProcessEvent(Fn,Keys.GetStructMemory());
            Check(Escape(false,EKeys::F8)&&Get(TEXT("OverlayPendingAction"))==2,TEXT("Setup handles Start chord"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
            Escape(true,EKeys::F9);
            Check(Get(TEXT("OverlayPendingAction"))==0,TEXT("no repeated Retry on held key"));
            Click(TEXT("StudioCoreAim"));
            Check(Get(TEXT("SetupPendingAction"))==11,TEXT("Core direction starts placement"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            auto* Speed=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("StudioSpeedInput")));
            auto EnterSpeed=[&](const TCHAR* Value){
                Speed->SetText(FText::FromString(Value));
                Speed->OnTextCommitted.Broadcast(Speed->GetText(),ETextCommit::OnUserMovedFocus);
            };
            I(TEXT("StudioCoreSpeed"),1200);
            for(auto* Invalid:{TEXT("-1"),TEXT("3001"),TEXT("12.5"),TEXT(""),TEXT("eleven")})
            {
                EnterSpeed(Invalid);
                Check(Get(TEXT("SetupPendingAction"))==0&&Speed->GetText().ToString()==TEXT("1200"),TEXT("invalid speed restores last accepted value"));
            }
            EnterSpeed(TEXT("1200"));
            Check(Get(TEXT("SetupPendingAction"))==0,TEXT("unchanged speed does not block Start"));
            EnterSpeed(TEXT("1250"));
            Check(Get(TEXT("SetupPendingAction"))==12&&Get(TEXT("SetupPendingValue"))==1250,TEXT("custom speed commits on focus loss"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            I(TEXT("StudioCoreSpeed"),2980);Click(TEXT("StudioFaster"));
            Check(Get(TEXT("SetupPendingAction"))==12&&Get(TEXT("SetupPendingValue"))==3000,TEXT("Core speed increment saturates"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            Click(TEXT("StudioLaunchReset"));
            Check(Get(TEXT("SetupPendingAction"))==13,TEXT("reset Core plan"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            auto PublishSave=[&](bool Value){
                auto* Setter=W->FindFunction(TEXT("OSPlus_SetSetupSaveEnabled"));
                if(!Setter){Errors+=TEXT("Missing setup Save API. ");return;}
                FStructOnScope Args(Setter);
                FindFProperty<FBoolProperty>(Setter,TEXT("Allowed"))->SetPropertyValue_InContainer(Args.GetStructMemory(),Value);
                W->ProcessEvent(Setter,Args.GetStructMemory());
            };
            const auto* SaveId=TEXT("StudioSetupSave");
            PublishSave(false);Click(SaveId);
            Check(Visible(SaveId)&&!Enabled(SaveId)&&Get(TEXT("SetupPendingAction"))==0,TEXT("clean setup shows an inert Save"));
            PublishSave(true);Click(SaveId);Click(TEXT("StudioRetryMode"));
            Check(!Enabled(SaveId)&&Get(TEXT("SetupPendingAction"))==15&&Get(TEXT("SetupPendingValue"))==0&&
                Get(TEXT("SetupPendingRevision"))==Get(TEXT("SessionRevision")),TEXT("Save queues one revisioned setup request"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            B(TEXT("StudioRetryConfirm"),true);Call(TEXT("OSPlus_RefreshOverlay"));Click(SaveId);
            Check(!Enabled(SaveId)&&Get(TEXT("SetupPendingAction"))==0,TEXT("Save cannot bypass discard confirmation"));
            Click(TEXT("StudioTabSaved"));
            Check(!Enabled(TEXT("StudioTabs"))&&!Get(TEXT("OverlayPendingAction")),TEXT("tab changes cannot bypass discard confirmation"));
            B(TEXT("StudioRetryConfirm"),false);
            Page->SetPropertyValue_InContainer(W,6);
            Call(TEXT("OSPlus_RefreshOverlay"));Click(SaveId);
            Check(Get(TEXT("SetupPendingAction"))==15,TEXT("Bots shares the setup Save request"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            Check(Escape(false,EKeys::F9)&&Get(TEXT("OverlayPendingAction"))==3,TEXT("Bots handles Retry chord"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
            Click(TEXT("StudioRetryMode"));
            Check(Get(TEXT("SetupPendingAction"))==14,TEXT("Retry preference in Bots"));
            Call(TEXT("OSPlus_ClearSetupIntent"));
            Page->SetPropertyValue_InContainer(W,3);Gate(false);
            Call(TEXT("OSPlus_RefreshOverlay"));Click(SaveId);
            Check(!Visible(SaveId)&&!Enabled(SaveId)&&Get(TEXT("SetupPendingAction"))==0,TEXT("guests cannot save the host setup"));
            PublishSave(false);
            Click(TEXT("StudioCoreAim"));Escape(false,EKeys::F8);
            Check(Get(TEXT("SetupPendingAction"))==0&&Get(TEXT("OverlayPendingAction"))==0,TEXT("no guest launch edits or Start"));
            B(TEXT("OverlayHost"),true);I(TEXT("StudioCoreSpeed"),0);
        }
        Click(TEXT("OverlayMapsQuick"));
        Check(Visible(TEXT("OverlayBotBack"))&&Escape()&&Get(TEXT("OverlayPendingAction"))==28&&
            Origin->GetPropertyValue_InContainer(W)==4,TEXT("map card supports immediate Escape before the session pump"));
        Call(TEXT("OSPlus_ClearOverlayIntent"));
        auto IsOpen=[&](){return FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("IsOpen"))->GetPropertyValue_InContainer(W);};
        FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("OverlayBotTarget"))->SetPropertyValue_InContainer(W,TEXT("Juliette"));
        for(uint8 Kind:{1,2,4,6,7,8})
        {
            Page->SetPropertyValue_InContainer(W,Kind);
            Call(TEXT("OSPlus_RefreshOverlay"));BackAvailable(true);
            Check(Visible(TEXT("OverlayBotBack"))&&Enabled(TEXT("OverlayBotBack"))&&!Visible(TEXT("OverlaySelf"))&&
                !Visible(TEXT("StudioArena"))&&!Visible(TEXT("OverlayArena"))&&!Visible(TEXT("OverlayToBots")),
                TEXT("a child has one way back and never exposes personal controls"));
            Check(Escape(true)&&Get(TEXT("OverlayPendingAction"))==0&&IsOpen(),TEXT("held Escape cannot back out twice"));
            if(Kind==1)
            {
                Click(TEXT("OverlayDock"));
                Check(Page->GetPropertyValue_InContainer(W)==Kind&&Visible(TEXT("OverlayBotBack"))&&
                    Get(TEXT("OverlayPendingAction"))==0,TEXT("moving the panel preserves the open picker and route"));
                Click(TEXT("OverlayDock"));
            }
            if(Kind%2)Click(TEXT("OverlayBotBack"));else Check(Escape(),TEXT("child Escape consumed"));
            Check(Get(TEXT("OverlayPendingAction"))==28&&Get(TEXT("OverlayPendingRevision"))==37&&
                Origin->GetPropertyValue_InContainer(W)==Kind&&IsOpen()&&!Enabled(TEXT("OverlayBotBack")),
                TEXT("Back preserves picker and publishes revision and origin once"));
            Click(TEXT("StudioArena"));
            Check(Page->GetPropertyValue_InContainer(W)==Kind,TEXT("stale navigation cannot race Back"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));
        }
        Page->SetPropertyValue_InContainer(W,6);
        B(TEXT("BotPlacing"),true);B(TEXT("StudioDetailsOpen"),true);
        Check(Escape()&&IsOpen()&&!FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotPlacing"))->GetPropertyValue_InContainer(W)&&
            Get(TEXT("OverlayPendingAction"))==0&&Visible(TEXT("OverlayBotBack")),TEXT("placement Escape cancels only the draft"));
        B(TEXT("StudioDetailsOpen"),false);
        B(TEXT("PendingBusy"),true);Click(TEXT("OverlayBotBack"));
        Check(Escape()&&IsOpen()&&Get(TEXT("OverlayPendingAction"))==0,TEXT("busy controls do not interrupt pending edits"));
        B(TEXT("PendingBusy"),false);Click(TEXT("CloseButton"));
        Check(!IsOpen()&&!Visible(TEXT("OverlayBotBack"))&&Get(TEXT("OverlayPendingAction"))==0,
            TEXT("X closes all levels and clears Back"));
        B(TEXT("IsOpen"),true);Call(TEXT("OSPlus_RefreshOverlay"));
        Check(!Visible(TEXT("OverlayBotBack"))&&Escape()&&!IsOpen()&&!Escape(),TEXT("root Escape closes once and releases to game"));
        B(TEXT("IsOpen"),true);BackAvailable(false);
        FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("OverlayBotTarget"))->SetPropertyValue_InContainer(W,TEXT(""));
        Page->SetPropertyValue_InContainer(W,7);
        Call(TEXT("OSPlus_RefreshOverlay"));
        int32 Index=11;
        for(auto& Card:Training::Cards)
        {
            Click(Card.ID);Check(Get(TEXT("OverlayPendingAction"))==Index,TEXT("drill button submits the intended template"));
            Call(TEXT("OSPlus_ClearOverlayIntent"));++Index;
        }
        FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("StudioToken"))->SetPropertyValue_InContainer(W,TEXT("bot1"));
        Page->SetPropertyValue_InContainer(W,6);Call(TEXT("OSPlus_RefreshOverlay"));
        Check(Width->GetWidthOverride()==660&&Visible(TEXT("StudioBoard"))&&!Visible(TEXT("OverlayLibrary")),
            TEXT("bot details and sequence use the shared setup width"));
        FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("StudioToken"))->SetPropertyValue_InContainer(W,TEXT(""));
        B(TEXT("OverlayHost"),false); B(TEXT("OverlayCanEdit"),false); Call(TEXT("OSPlus_RefreshOverlay"));
    }
    auto* PhaseBadge=W->WidgetTree->FindWidget(TEXT("StudioPhaseBadge"));
    auto* PhaseSlot=PhaseBadge?Cast<UCanvasPanelSlot>(PhaseBadge->Slot):nullptr;
    auto* Fit=CastChecked<UScaleBox>(W->WidgetTree->FindWidget(TEXT("DockFit")));
    auto* Panel=CastChecked<UScaleBoxSlot>(W->WidgetTree->FindWidget(TEXT("PracticeRoot"))->Slot);
    Check(Fit->GetVisibility()==ESlateVisibility::SelfHitTestInvisible&&Panel->GetHorizontalAlignment()==HAlign_Right,TEXT("panel leaves the arena interactive outside its bounds"));
    Click(TEXT("OverlayDock"));
    Check(Panel->GetHorizontalAlignment()==HAlign_Left,TEXT("panel follows the left dock"));

    Check(PhaseSlot&&PhaseSlot->GetAnchors().Minimum.X==1&&PhaseSlot->GetAlignment().X==1&&PhaseSlot->GetPosition().Y>=84&&
        PhaseBadge->GetVisibility()==ESlateVisibility::SelfHitTestInvisible,TEXT("left inspector leaves the status visible below the right action bar"));
    B(TEXT("IsOpen"),false);Call(TEXT("OSPlus_RefreshOverlay"));
    Check(PhaseSlot&&PhaseSlot->GetAnchors().Minimum.X==0&&PhaseSlot->GetPosition().X>0,TEXT("closing the inspector restores the gameplay badge"));
    B(TEXT("OverlayHost"),true);B(TEXT("OverlayPaused"),false);B(TEXT("StudioTrialActive"),true);
    Call(TEXT("OSPlus_RefreshOverlay"));
    Check(Visible(TEXT("StudioTransport"))&&Visible(TEXT("OverlayStart"))&&Visible(TEXT("OverlayRetry"))&&
        !Enabled(TEXT("OverlayRetry")),TEXT("running drill retains both buttons without a checkpoint"));
    B(TEXT("StudioTrialActive"),false);B(TEXT("OverlayPaused"),true);B(TEXT("OverlayHost"),false);
    Call(TEXT("OSPlus_RefreshOverlay"));
    B(TEXT("IsOpen"),true);Click(TEXT("OverlayDock"));
    Check(Panel->GetHorizontalAlignment()==HAlign_Right,TEXT("panel returns to the right dock"));
    Check(PhaseSlot&&PhaseSlot->GetAlignment().X==0&&PhaseSlot->GetPosition().Y==86,TEXT("right inspector restores the left status"));
    auto PublishRetryPrompt=[&](bool Value,bool Pt=false)
    {
        auto* Fn=W->FindFunction(TEXT("OSPlus_SetRetryPending"));
        if(!Fn){Errors+=TEXT("Missing retry confirmation API. ");return;}
        FStructOnScope Params(Fn);
        FindFProperty<FBoolProperty>(Fn,TEXT("Pending"))->SetPropertyValue_InContainer(Params.GetStructMemory(),Value);
        FindFProperty<FBoolProperty>(Fn,TEXT("Portuguese"))->SetPropertyValue_InContainer(Params.GetStructMemory(),Pt);
        W->ProcessEvent(Fn,Params.GetStructMemory());
    };
    B(TEXT("StudioTrialAvailable"),true);B(TEXT("OverlayCanStart"),true);B(TEXT("OverlayCanSave"),true);
    Call(TEXT("OSPlus_RefreshOverlay"));PublishRetryPrompt(true);Click(TEXT("StudioRetryDiscard"));Click(TEXT("OverlayStartFooter"));
    Check(!Visible(TEXT("StudioRetryPrompt"))&&!Visible(TEXT("StudioFieldPrompt"))&&Get(TEXT("OverlayPendingAction"))==0,TEXT("guest cannot start or confirm a destructive retry"));
    PublishRetryPrompt(false);B(TEXT("OverlayHost"),true);B(TEXT("StudioWaiting"),true);Call(TEXT("OSPlus_RefreshOverlay"));
    Click(TEXT("OverlayStartFooter"));Click(TEXT("SequenceDuplicate"));
    Check(Visible(TEXT("StudioPendingLabel"))&&!Visible(TEXT("SequenceScroll"))&&!Enabled(TEXT("StudioBotTools"))&&
        Get(TEXT("SequencePendingAction"))==0&&Get(TEXT("OverlayPendingAction"))==0,TEXT("pending bot hides stale editor and rejects competing edits"));
    B(TEXT("StudioWaiting"),false);Call(TEXT("OSPlus_RefreshOverlay"));Click(TEXT("StudioSaveStart"));Click(TEXT("OverlaySave"));
    Check(!Visible(TEXT("OverlaySave"))&&!Visible(TEXT("StudioSaveStart"))&&Get(TEXT("OverlayPendingAction"))==0,TEXT("legacy checkpoint buttons stay retired"));
    Click(TEXT("OverlayStartFooter"));
    Check(Visible(TEXT("StudioFooterActions"))&&Visible(TEXT("OverlayRetryFooter"))&&!Enabled(TEXT("OverlayRetryFooter"))&&Get(TEXT("OverlayPendingAction"))==2,TEXT("Start alone begins a first trial"));
    Call(TEXT("OSPlus_ClearOverlayIntent"));B(TEXT("StudioSaved"),true);B(TEXT("OverlayCanRetry"),true);Call(TEXT("OSPlus_RefreshOverlay"));
    PublishRetryPrompt(true);Click(TEXT("OverlayRetryFooter"));Click(TEXT("OverlayStartFooter"));Click(TEXT("StudioFieldDiscard"));
    Check(Visible(TEXT("StudioRetryPrompt"))&&!Visible(TEXT("StudioFooterActions"))&&!Visible(TEXT("StudioFieldPrompt"))&&Get(TEXT("OverlayPendingAction"))==0,TEXT("the inline retry prompt replaces playback and rejects a second Retry"));
    Click(TEXT("StudioRetryCancel"));Click(TEXT("StudioRetryDiscard"));
    Check(Get(TEXT("OverlayPendingAction"))==30,TEXT("Cancel wins over a subsequent discard"));
    Call(TEXT("OSPlus_ClearOverlayIntent"));PublishRetryPrompt(false);Click(TEXT("StudioRetryDiscard"));
    Check(Visible(TEXT("StudioFooterActions"))&&!Visible(TEXT("StudioRetryPrompt"))&&Get(TEXT("OverlayPendingAction"))==0,TEXT("stale discard is inert"));
    B(TEXT("IsOpen"),false);Call(TEXT("OSPlus_RefreshOverlay"));PublishRetryPrompt(true,true);Click(TEXT("StudioRetryDiscard"));
    Check(Visible(TEXT("StudioPhaseBadge"))&&Visible(TEXT("StudioFieldPrompt"))&&!Visible(TEXT("StudioTransport"))&&
        CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("StudioFieldCancelLabel")))->GetText().ToString()==TEXT("Cancelar")&&
        Get(TEXT("OverlayPendingAction"))==0,TEXT("field retry prompt is localized and independent of the editor"));
    Click(TEXT("StudioFieldDiscard"));
    Check(Get(TEXT("OverlayPendingAction"))==29,TEXT("explicit field discard requests confirmation"));
    Call(TEXT("OSPlus_ClearOverlayIntent"));PublishRetryPrompt(false);B(TEXT("IsOpen"),true);B(TEXT("OverlayCanRetry"),false);
    B(TEXT("StudioTrialAvailable"),false);B(TEXT("StudioSaved"),false);B(TEXT("SetupSpawnAllowed"),true);Call(TEXT("OSPlus_RefreshOverlay"));
    I(TEXT("SetupSpawnTeam"),2);Click(TEXT("StudioSpawnSide"));
    Check(Get(TEXT("SetupSpawnTeam"))==1&&CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("StudioSpawnSideLabel")))->GetText().ToString().Contains(TEXT("1")),
        TEXT("next bot team can be changed in Studio without navigation"));
    B(TEXT("SetupSpawnAllowed"),false);
    B(TEXT("OverlayHost"),false);B(TEXT("OverlayCanStart"),false);B(TEXT("OverlayCanSave"),false);Call(TEXT("OSPlus_RefreshOverlay"));
    Click(TEXT("StudioPrevStep"));Check(Get(TEXT("SequencePendingAction"))==0,TEXT("cannot select before step one"));
    Click(TEXT("StudioNextStep"));Check(Get(TEXT("SequencePendingAction"))==1&&Get(TEXT("SequencePendingIndex"))==2&&Get(TEXT("SequencePendingGeneration"))==4,TEXT("next step targets current sequence"));
    Call(TEXT("OSPlus_ClearSequenceIntent"));I(TEXT("SequenceSelectedIndex"),3);
    Click(TEXT("StudioNextStep"));Check(Get(TEXT("SequencePendingAction"))==0,TEXT("cannot select after last step"));
    Click(TEXT("StudioPrevStep"));Check(Get(TEXT("SequencePendingAction"))==1&&Get(TEXT("SequencePendingIndex"))==2,TEXT("previous step from last row"));
    Call(TEXT("OSPlus_ClearSequenceIntent"));I(TEXT("SequenceSelectedIndex"),1);
    Click(TEXT("SequenceDuplicate"));Check(Get(TEXT("SequencePendingAction"))==5&&Get(TEXT("SequencePendingIndex"))==1&&Get(TEXT("SequencePendingGeneration"))==4,TEXT("duplicate keeps selected index and generation"));Call(TEXT("OSPlus_ClearSequenceIntent"));
    I(TEXT("BotPendingAction"),1);Click(TEXT("SequenceRemove"));Check(Get(TEXT("SequencePendingAction"))==0,TEXT("pending bot change excludes sequence changes"));I(TEXT("BotPendingAction"),0);
    // Broadcast the saved child delegates with an empty recipe (including
    // a zero step index), then exercise the step-only Move option separately.
    B(TEXT("OverlayBehaviorCanChange"),true);
    I(TEXT("SequenceCount"),0);I(TEXT("SequenceSelectedIndex"),0);
    for(auto& Act:Behavior::Actions)
    {
        Click(Act.Key);
        Check(Get(TEXT("SequencePendingAction"))==(Act.Code==15?0:Act.Code),TEXT("behavior action retains its code without a selected step"));
        Call(TEXT("OSPlus_ClearSequenceIntent"));
    }
    I(TEXT("OverlayAI"),3);I(TEXT("OverlayReactionMs"),180);Call(TEXT("OSPlus_RefreshInspector"));
    Check(Visible(TEXT("OverlayAIChoices"))&&!Visible(TEXT("StudioTrigger"))&&!Visible(TEXT("SequenceScroll")),TEXT("reactive choices replace trigger and sequence"));
    auto* ReactionBox=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("OverlayReactionValue")));
    for(auto* Input:{TEXT("180"),TEXT("-1"),TEXT("1001"),TEXT("bad")})
    {
        ReactionBox->SetText(FText::FromString(Input));
        ReactionBox->OnTextCommitted.Broadcast(ReactionBox->GetText(),ETextCommit::OnUserMovedFocus);
        Check(Get(TEXT("SequencePendingAction"))==0&&ReactionBox->GetText().ToString()==TEXT("180"),TEXT("invalid or unchanged reaction preserves the accepted time"));
    }
    ReactionBox->SetText(FText::FromString(TEXT("127")));
    ReactionBox->OnTextCommitted.Broadcast(ReactionBox->GetText(),ETextCommit::OnEnter);
    Check(Get(TEXT("SequencePendingAction"))==23&&Get(TEXT("SequencePendingDurationMs"))==127,TEXT("exact reaction time uses a revisioned bot intent"));
    Call(TEXT("OSPlus_ClearSequenceIntent"));
    I(TEXT("OverlayAI"),0);I(TEXT("SequenceCount"),3);I(TEXT("SequenceSelectedIndex"),1);
    Click(TEXT("OverlayOverlap"));
    Check(Get(TEXT("SequencePendingAction"))==15&&Get(TEXT("SequencePendingIndex"))==1,TEXT("overlap intent belongs to the selected step"));
    Call(TEXT("OSPlus_ClearSequenceIntent"));
    B(TEXT("OverlayBehaviorCanChange"),false);Click(TEXT("OverlayReactive"));
    Check(Get(TEXT("SequencePendingAction"))==0,TEXT("read only bot ignores behavior edits"));
    I(TEXT("SequenceCount"),1);Click(TEXT("SequenceRemove"));Check(Get(TEXT("SequencePendingAction"))==6,TEXT("remove the final step to return to a stationary bot"));Call(TEXT("OSPlus_ClearSequenceIntent"));I(TEXT("SequenceCount"),3);
    auto* Kind=CastChecked<UComboBoxString>(W->WidgetTree->FindWidget(TEXT("SequenceKindInput")));auto* Duration=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("SequenceDurationInput")));Check(Kind->GetOptionCount()==3&&CastChecked<UComboBoxString>(W->WidgetTree->FindWidget(TEXT("OverlayTriggerInput")))->GetOptionCount()==8,TEXT("dropdown choices survive widget duplication"));B(TEXT("SequencePublishing"),true);Kind->SetSelectedIndex(1);B(TEXT("SequencePublishing"),false);Check(Kind->GetSelectedIndex()==1,TEXT("wait selection is a real dropdown option"));I(TEXT("SequenceKind"),2);I(TEXT("SequenceDurationMs"),400);Duration->SetText(FText::FromString(TEXT("later")));Duration->OnTextCommitted.Broadcast(Duration->GetText(),ETextCommit::OnEnter);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("invalid wait text cannot become immediate execution"));Duration->SetText(FText::FromString(TEXT("1.5")));Duration->OnTextCommitted.Broadcast(Duration->GetText(),ETextCommit::OnEnter);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("fractional wait rejected without truncation"));Duration->SetText(FText::FromString(TEXT("60001")));Duration->OnTextCommitted.Broadcast(Duration->GetText(),ETextCommit::OnEnter);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("wait over one minute rejected"));Duration->SetText(FText::FromString(TEXT("0")));Duration->OnTextCommitted.Broadcast(Duration->GetText(),ETextCommit::OnEnter);Check(Get(TEXT("SequencePendingAction"))==2&&Get(TEXT("SequencePendingDurationMs"))==0,TEXT("explicit zero wait remains valid"));Call(TEXT("OSPlus_ClearSequenceIntent"));B(TEXT("SequencePublishing"),true);Kind->SetSelectedIndex(0);B(TEXT("SequencePublishing"),false);
    // These are real focus-loss delegates, not direct command calls. Native
    // Slate fires them even when the accepted text was never changed.
    auto* NameInput=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("SequenceNameInput")));FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("BotName"))->SetPropertyValue_InContainer(W,TEXT("Ação Bot"));NameInput->SetText(FText::FromString(TEXT("Ação Bot")));NameInput->OnTextCommitted.Broadcast(NameInput->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("unchanged accented name focus loss leaves command mailbox free"));
    NameInput->SetText(FText::FromString(TEXT("ação Bot")));NameInput->OnTextCommitted.Broadcast(NameInput->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SequencePendingAction"))==9&&FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("SequencePendingName"))->GetPropertyValue_InContainer(W)==TEXT("ação Bot"),TEXT("case-only accented rename remains an explicit edit"));Call(TEXT("OSPlus_ClearSequenceIntent"));
    auto* NoOpPosition=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("SequencePositionInput")));NoOpPosition->SetText(FText::FromString(TEXT("1")));NoOpPosition->OnTextCommitted.Broadcast(NoOpPosition->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("unchanged step position does not reorder on focus loss"));NoOpPosition->SetText(FText::FromString(TEXT("2")));NoOpPosition->OnTextCommitted.Broadcast(NoOpPosition->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SequencePendingAction"))==7&&Get(TEXT("SequencePendingDestinationIndex"))==2,TEXT("changed step position still commits on focus loss"));Call(TEXT("OSPlus_ClearSequenceIntent"));
    B(TEXT("SequencePublishing"),true);Kind->SetSelectedIndex(1);B(TEXT("SequencePublishing"),false);I(TEXT("SequenceKind"),2);I(TEXT("SequenceDurationMs"),400);Duration->SetText(FText::FromString(TEXT("400")));Duration->OnTextCommitted.Broadcast(Duration->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("unchanged wait does not publish a step edit"));Duration->SetText(FText::FromString(TEXT("450")));Duration->OnTextCommitted.Broadcast(Duration->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SequencePendingAction"))==2&&Get(TEXT("SequencePendingDurationMs"))==450,TEXT("changed wait still commits on focus loss"));Call(TEXT("OSPlus_ClearSequenceIntent"));B(TEXT("SequencePublishing"),true);Kind->SetSelectedIndex(0);B(TEXT("SequencePublishing"),false);
    auto* LevelInput=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("StudioLevelInput")));B(TEXT("SetupAllowed"),true);I(TEXT("StudioLevel"),4);I(TEXT("StudioMinLevel"),0);I(TEXT("StudioMaxLevel"),10);for(const TCHAR* Invalid:{TEXT("11"),TEXT(""),TEXT("abc")})
    {
        LevelInput->SetText(FText::FromString(Invalid));
        LevelInput->OnTextCommitted.Broadcast(LevelInput->GetText(),ETextCommit::OnEnter);
        Check(LevelInput->GetText().ToString()==TEXT("4")&&Get(TEXT("SetupPendingAction"))==0,TEXT("invalid level restores the accepted value without applying"));
    }
    LevelInput->SetText(FText::FromString(TEXT("4")));LevelInput->OnTextCommitted.Broadcast(LevelInput->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SetupPendingAction"))==0,TEXT("unchanged bot level leaves setup mailbox free"));LevelInput->SetText(FText::FromString(TEXT("5")));LevelInput->OnTextCommitted.Broadcast(LevelInput->GetText(),ETextCommit::OnUserMovedFocus);Check(Get(TEXT("SetupPendingAction"))==1&&Get(TEXT("SetupPendingValue"))==5,TEXT("changed bot level still commits on focus loss"));Call(TEXT("OSPlus_ClearSetupIntent"));
    Check(Kind->GetOptionAtIndex(2)==TEXT("Move"),TEXT("compact movement kind label preserves index two"));
    auto* PositionSize=CastChecked<USizeBox>(W->WidgetTree->FindWidget(TEXT("SequencePositionSize")));auto* PositionInput=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("SequencePositionInput")));PositionInput->SetText(FText::FromString(TEXT("10")));Check(PositionSize->GetWidthOverride()>=55&&PositionInput->GetText().ToString()==TEXT("10"),TEXT("late-step position retains both digits in a bounded wider field"));
    B(TEXT("SequencePublishing"),true);Kind->SetSelectedIndex(2);B(TEXT("OverlayPortuguese"),true);Call(TEXT("OSPlus_RefreshInspector"));Check(Kind->GetOptionAtIndex(0)==TEXT("Ação")&&Kind->GetOptionAtIndex(1)==TEXT("Espera")&&Kind->GetOptionAtIndex(2)==TEXT("Mover")&&Kind->GetSelectedIndex()==2&&FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("SequencePublishing"))->GetPropertyValue_InContainer(W),TEXT("Portuguese kind labels preserve indices and enclosing publication"));
    B(TEXT("SequencePublishing"),false);B(TEXT("OverlayPortuguese"),false);Call(TEXT("OSPlus_RefreshInspector"));Check(Kind->GetSelectedIndex()==2&&Kind->GetOptionAtIndex(2)==TEXT("Move")&&Get(TEXT("SequencePendingAction"))==0&&!FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotPlacing"))->GetPropertyValue_InContainer(W),TEXT("language changes never emit a step edit or placement intent"));B(TEXT("SequencePublishing"),true);Kind->SetSelectedIndex(0);B(TEXT("SequencePublishing"),false);
    B(TEXT("OverlayHost"),true);B(TEXT("BotAllowed"),true);B(TEXT("BotShared"),true);I(TEXT("SequenceKind"),1);I(TEXT("SequenceActionSlot"),0);I(TEXT("SequenceTarget"),1);I(TEXT("SequenceDurationMs"),400);Click(TEXT("StudioAddMove"));
    Check(FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotPlacing"))->GetPropertyValue_InContainer(W)&&Get(TEXT("StudioPlacementIndex"))==0&&Get(TEXT("StudioPlacementGeneration"))==4&&!Visible(TEXT("Popover"))&&!Visible(TEXT("OutsideDismiss")),TEXT("adding Move folds inspector and captures append generation without a recipe mutation"));
    auto DockHidden=[&](){return !Visible(TEXT("DockPractice"))&&!Visible(TEXT("OverlayHUD"))&&!Visible(TEXT("OverlayWarmup"))&&!Visible(TEXT("StudioPhaseBadge"));};
    Check(DockHidden(),TEXT("Move placement hides both header groups, shortcuts and paused badge"));
    auto* PlacementHint=CastChecked<UTextBlock>(W->WidgetTree->FindWidget(TEXT("BotPlacementHintLabel")));Check(PlacementHint->GetText().ToString().StartsWith(TEXT("Ação Bot · Step 4: Move destination")),TEXT("append Move hint identifies the bot and next step"));
    const FString CapturedHint=PlacementHint->GetText().ToString();FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("BotName"))->SetPropertyValue_InContainer(W,TEXT("Other bot"));I(TEXT("SequenceSelectedIndex"),2);I(TEXT("SequenceCount"),12);Call(TEXT("OSPlus_RefreshOverlay"));Check(PlacementHint->GetText().ToString()==CapturedHint,TEXT("placement hint keeps captured identity through provider refresh"));FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("BotName"))->SetPropertyValue_InContainer(W,TEXT("Ação Bot"));I(TEXT("SequenceSelectedIndex"),1);I(TEXT("SequenceCount"),3);
    B(TEXT("OverlayCanStart"),true);Call(TEXT("OSPlus_RefreshOverlay"));Check(!Visible(TEXT("Popover")),TEXT("provider refresh cannot unfold a placement draft"));Click(TEXT("OverlayStart"));Check(!Enabled(TEXT("OverlayStart"))&&!Enabled(TEXT("OverlayStartFooter"))&&Get(TEXT("OverlayPendingAction"))==0,TEXT("placement excludes Start visually and at the command boundary"));Call(TEXT("OSPlus_StudioCancel"));Check(Get(TEXT("SequencePendingAction"))==0&&Get(TEXT("BotPendingAction"))==0&&Kind->GetSelectedIndex()==0&&Visible(TEXT("Popover")),TEXT("cancel restores accepted kind without a command"));
    Check(Visible(TEXT("DockPractice"))&&Visible(TEXT("OverlayHUD"))&&Visible(TEXT("OverlayWarmup")),TEXT("cancelling placement restores HUD controls"));
    Check(Visible(TEXT("StudioTrigger"))&&Visible(TEXT("OverlayTriggerRow")),TEXT("WHEN is exposed directly without a toggle"));
    I(TEXT("SequenceSelectedIndex"),2);Click(TEXT("StudioMovePoint"));Check(PlacementHint->GetText().ToString().StartsWith(TEXT("Ação Bot · Step 2: Move destination")),TEXT("editing a middle Move names its actual step rather than appending"));Call(TEXT("OSPlus_StudioCancel"));
    auto BeginPlacement=[&](int32 PlacementKind){auto* Fn=W->FindFunction(TEXT("OSPlus_BeginBotPlacement"));FStructOnScope Params(Fn);FindFProperty<FIntProperty>(Fn,TEXT("Kind"))->SetPropertyValue_InContainer(Params.GetStructMemory(),PlacementKind);W->ProcessEvent(Fn,Params.GetStructMemory());};
    B(TEXT("OverlayPortuguese"),true);BeginPlacement(5);Check(PlacementHint->GetText().ToString()==TEXT("Ação Bot · Etapa 2: Mira · Clique para definir · Esc para cancelar"),TEXT("marked aim retains localized exact bot and step identity"));Call(TEXT("OSPlus_StudioCancel"));B(TEXT("OverlayPortuguese"),false);
    BeginPlacement(13);Check(PlacementHint->GetText().ToString()==TEXT("Core position · Click to place · Esc to cancel"),TEXT("Core placement never inherits bot or sequence identity"));Call(TEXT("OSPlus_StudioCancel"));BeginPlacement(12);Check(PlacementHint->GetText().ToString()==TEXT("Choose a position · Click to place · Esc to cancel"),TEXT("participant placement retains its separate hint"));Call(TEXT("OSPlus_StudioCancel"));I(TEXT("SequenceSelectedIndex"),1);
    B(TEXT("SequenceCanEdit"),false);Click(TEXT("SequenceAddWait"));Check(Get(TEXT("SequencePendingAction"))==0,TEXT("guest cannot append sequence steps"));
    auto Request=[&](int32 Action,int32 Index,int32 Generation){auto* Fn=W->FindFunction(TEXT("OSPlus_SequenceRequest"));FStructOnScope Params(Fn);auto* V=Params.GetStructMemory();FindFProperty<FIntProperty>(Fn,TEXT("Action"))->SetPropertyValue_InContainer(V,Action);FindFProperty<FIntProperty>(Fn,TEXT("Index"))->SetPropertyValue_InContainer(V,Index);FindFProperty<FIntProperty>(Fn,TEXT("Generation"))->SetPropertyValue_InContainer(V,Generation);W->ProcessEvent(Fn,V);};
    Request(1,2,3);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("stale row generation rejected"));Request(1,2,4);Check(Get(TEXT("SequencePendingAction"))==1&&Get(TEXT("SequencePendingIndex"))==2,TEXT("guest can inspect a current sequence row"));Call(TEXT("OSPlus_ClearSequenceIntent"));
    B(TEXT("SequencePublishing"),true);Request(1,1,4);Check(Get(TEXT("SequencePendingAction"))==0,TEXT("publication cannot generate a draft command"));
    B(TEXT("SequencePublishing"),false);B(TEXT("StudioCanEdit"),true);B(TEXT("SetupSpawnAllowed"),false);Call(TEXT("OSPlus_RefreshInspector"));Click(TEXT("StudioDuplicateBot"));Check(!Enabled(TEXT("StudioDuplicateBot"))&&!FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotPlacing"))->GetPropertyValue_InContainer(W),TEXT("full roster rejects duplicate before entering placement"));
    FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(W,5);B(TEXT("CanManageQueue"),false);Call(TEXT("OSPlus_RefreshQueuePage"));Call(TEXT("OSPlus_QueueRequest"));Check(Visible(TEXT("QueuePanel"))&&!Enabled(TEXT("QueueCancel"))&&FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("QueuePendingAction"))->GetPropertyValue_InContainer(W)==0,TEXT("guest sees queue state without mutation authority"));
    auto* PlacementSlot=Cast<UCanvasPanelSlot>(W->WidgetTree->FindWidget(TEXT("StudioPlacementActions"))->Slot);Check(PlacementSlot&&PlacementSlot->GetAnchors().Minimum.Y==0&&PlacementSlot->GetPosition().Y<120,TEXT("placement Cancel stays near its hint above the arena"));
    auto* AddBar=W->WidgetTree->FindWidget(TEXT("SequenceAddActions"));Check(AddBar&&AddBar->GetParent()==W->WidgetTree->FindWidget(TEXT("StudioActions")),TEXT("add steps remains pinned outside the sequence scroll"));
    B(TEXT("BotPlacing"),true);I(TEXT("BotPlacementKind"),13);Call(TEXT("OSPlus_RefreshInspector"));Call(TEXT("OSPlus_SetStudioPlacementContext"));Check(!Visible(TEXT("StudioRoute"))&&!Visible(TEXT("StudioGhost"))&&!FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("StudioHasPortrait"))->GetPropertyValue_InContainer(W),TEXT("Core placement suppresses saved bot markers and a missing portrait frame"));B(TEXT("BotPlacing"),false);
    auto* Mark=CastChecked<UImage>(W->WidgetTree->FindWidget(TEXT("DockOverlayEditMark")));
    Check(Cast<UTexture2D>(Mark->Brush.GetResourceObject())&&static_cast<FBox2f>(Mark->Brush.GetUVRegion()).bIsValid,TEXT("the saved icon uses its own region of the Practice atlas"));
    // Exercise the materialized widgets too. The transient mailbox fixture
    // above cannot catch faults in real row construction or ComboBox factories.
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;if(!World)return TEXT("ERROR overlay Slate fixture requires editor world");
    {
        auto* Class=LoadClass<UUserWidget>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeHomeHint.WBP_PracticeHomeHint_C"));
        for(bool Picker:{false,true})
        {
            auto* Home=Class?CreateWidget<UUserWidget>(World,TSubclassOf<UUserWidget>(Class)):nullptr;
            if(!Home)return TEXT("ERROR missing Free Practice entry");
            auto Widget=Home->TakeWidget();
            auto* Clickable=CastChecked<UButton>(Home->WidgetTree->FindWidget(TEXT("HomeTraining")));
            auto* Requested=FindFProperty<FBoolProperty>(Class,TEXT("HomePracticeRequested"));
            // Stand-in brushes, same slots as the shipping lobby widgets. Set
            // distinct values so using a pressed or selected brush cannot pass.
            auto* Native=NewObject<UImage>();
            auto* Role=NewObject<UCheckBox>();
            auto* Title=NewObject<UTextBlock>();
            auto* Typeface=LoadObject<UFont>(nullptr,TEXT("/Engine/EngineFonts/Roboto.Roboto"));
            FSlateFontInfo FontTemplate(Typeface,Picker?20:48,Picker?TEXT("BoldItalic"):TEXT("BlackItalic"));
            FontTemplate.OutlineSettings.OutlineSize=2;
            FontTemplate.OutlineSettings.OutlineColor=Picker?FLinearColor(.013f,.014f,.024f):FLinearColor::White;
            Title->SetFont(FontTemplate);
            Title->SetColorAndOpacity(Picker?FLinearColor(.847f,.855f,.888f):FLinearColor(.672f,.0086f,.184f));
            FSlateBrush Background=FSlateRoundedBoxBrush(FLinearColor(.78f,.84f,.93f),6.f,FLinearColor::White,2.f);
            Background.ImageSize=FVector2D(542,251);
            Native->SetBrush(Background);Native->SetIsEnabled(false);
            auto RoleStyle=Role->GetWidgetStyle();
            RoleStyle.UncheckedImage=FSlateRoundedBoxBrush(FLinearColor(.29f,.33f,.39f),4.f,FLinearColor::White,2.f);
            RoleStyle.UncheckedHoveredImage=FSlateRoundedBoxBrush(FLinearColor(.4f,.48f,.55f),4.f);
            RoleStyle.UncheckedPressedImage=FSlateRoundedBoxBrush(FLinearColor(.52f,.64f,.78f),4.f);
            Role->SetWidgetStyle(RoleStyle);Role->SetIsChecked(true);
            auto* StyleFn=Home->FindFunction(Picker?TEXT("OSPlus_SetModeStyle"):TEXT("OSPlus_SetLobbyStyle"));
            if(!StyleFn)return TEXT("ERROR missing entry style function");
            FStructOnScope Args(StyleFn);
            FindFProperty<FObjectPropertyBase>(StyleFn,TEXT("StyleSource"))->SetObjectPropertyValue_InContainer(Args.GetStructMemory(),
                Picker?static_cast<UWidget*>(Role):static_cast<UWidget*>(Native));
            FindFProperty<FObjectPropertyBase>(StyleFn,TEXT("CaptionSource"))->SetObjectPropertyValue_InContainer(Args.GetStructMemory(),Title);
            Home->ProcessEvent(StyleFn,Args.GetStructMemory());
            auto* Bounds=Home->WidgetTree->FindWidget(TEXT("HomeBounds"));
            const auto& Applied=Clickable->WidgetStyle;
            Check(Applied.Normal==(Picker?RoleStyle.UncheckedImage:Background)&&
                Applied.Hovered==(Picker?RoleStyle.UncheckedHoveredImage:Background)&&
                Applied.Pressed==(Picker?RoleStyle.UncheckedPressedImage:Background)&&
                Applied.Disabled==Applied.Normal,TEXT("native entry brush states"));
            Check(Bounds&&Clickable->GetRenderTransform().Scale.X==1&&Bounds->GetRenderTransform().Scale.X==1&&
                Bounds->GetRenderTransform().Translation.X==(Picker?0:7),TEXT("native angle and caption center"));
            Check(Clickable->GetRenderTransformPivot().Equals(FVector2D(1,1)),TEXT("entry grows away from Mode and Play"));
            for(bool Pt:{true,false})
            {
                auto* Fn=Home->FindFunction(TEXT("OSPlus_SetHomeTraining"));FStructOnScope Params(Fn);
                FindFProperty<FBoolProperty>(Fn,TEXT("Portuguese"))->SetPropertyValue_InContainer(Params.GetStructMemory(),Pt);
                Home->ProcessEvent(Fn,Params.GetStructMemory()); Widget->SlatePrepass(1.f);
                auto* LabelText=CastChecked<UTextBlock>(Home->WidgetTree->FindWidget(TEXT("HomeTrainingLabel")));
                Check(LabelText->GetFont()==Title->GetFont()&&LabelText->GetColorAndOpacity()==Title->GetColorAndOpacity(),
                    TEXT("native caption font, outline and ink"));
                Check(LabelText->GetText().ToString()==(Pt?TEXT("Treino livre"):TEXT("Free Practice"))&&
                    !Home->WidgetTree->FindWidget(TEXT("Keycap"))&&Clickable->GetIsEnabled()&&
                    !Clickable->IsFocusable&&!Requested->GetPropertyValue_InContainer(Home),
                    TEXT("Home training leaves input and entry to the player"));
                if(Widget->GetDesiredSize().X>206 || Widget->GetDesiredSize().Y>54)
                    Errors+=FString::Printf(TEXT("Home size %.2f x %.2f; "),Widget->GetDesiredSize().X,Widget->GetDesiredSize().Y);
                FString Directory;
                if(FParse::Value(FCommandLine::Get(),TEXT("-PracticeRender="),Directory))
                {
                    FWidgetRenderer Renderer(false,true);
                    if(!Renderer.GetSlateRenderer())return TEXT("ERROR Practice entry rendering requires RHI");
                    // The mode heading sizes its children to content. Home gives the
                    // same widget an explicit canvas rectangle. Exercise both paths.
                    const FVector2D Size=Picker?Widget->GetDesiredSize():FVector2D(244,95);
                    TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size,TF_Bilinear,true));
                    if(!Target.IsValid())return TEXT("ERROR missing entry render target");
                    TSharedRef<SVirtualWindow> Window=SNew(SVirtualWindow).Size(Size);
                    TUniquePtr<FHittestGrid> Grid=MakeUnique<FHittestGrid>();
                    auto OldParent=Widget->GetParentWidget();
                    Window->SetContent(Widget);
                    Window->Resize(Size);
                    for(int Pass=0;Pass<2;++Pass)
                    {
                        Renderer.DrawWindow(Target.Get(),*Grid,Window,1.f,Size,0.f,false);
                        FSlateApplication::Get().GetRenderer()->FlushCommands();
                    }
                    int Hits=0;
                    for(double X:{.04,.16,.35,.5,.65,.84,.96})
                    for(double Y:{.15,.5,.85})
                    {
                        const auto Path=Grid->GetBubblePath(FVector2D(X*Size.X,Y*Size.Y),0,false);
                        if(Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==Clickable->GetCachedWidget();}))++Hits;
                    }
                    Check(Hits==21&&Size.Y>=40,TEXT("Free Practice responds across caption and edges"));
                    UE_LOG(LogTemp,Display,TEXT("Practice entry %s %s %s hits=%d/21"),Picker?TEXT("mode"):TEXT("home"),Pt?TEXT("pt"):TEXT("en"),*Size.ToString(),Hits);
                    if(OldParent.IsValid())Widget->AssignParentWidget(OldParent);
                    FImage Pixels;
                    FString Output=FPaths::Combine(Directory,TEXT("entry"),Picker?TEXT("mode"):TEXT("home"),Pt?TEXT("pt.png"):TEXT("en.png"));
                    if(!IFileManager::Get().MakeDirectory(*FPaths::GetPath(Output),true))return TEXT("ERROR creating entry render directory");
                    if(!FImageUtils::GetRenderTargetImage(Target.Get(),Pixels)||
                        !FImageUtils::SaveImageByExtension(*Output,Pixels))Errors+=TEXT("Free Practice readback failed ");
                }
                Clickable->OnHovered.Broadcast();
                const auto Hover=Clickable->GetRenderTransform().Scale;
                Check(FMath::IsNearlyEqual(Hover.X,Picker?1.f:1.06f,.0001f)&&Hover.X==Hover.Y,TEXT("only Home scales on hover"));
                Clickable->OnPressed.Broadcast();
                Check(Clickable->GetRenderTransform().Scale==Hover&&
                     (Clickable->BackgroundColor==FLinearColor::White)==Picker,TEXT("press keeps original target"));
                Clickable->OnReleased.Broadcast();
                Clickable->OnUnhovered.Broadcast();
                Check(Clickable->GetRenderTransform().Scale.X==1&&Clickable->BackgroundColor==FLinearColor::White&&
                      !Requested->GetPropertyValue_InContainer(Home),TEXT("cancelled press restores visuals without starting"));
                Clickable->OnClicked.Broadcast();
                Check(Requested->GetPropertyValue_InContainer(Home)&&!Clickable->GetIsEnabled()&&
                      LabelText->GetText().ToString()==(Pt?TEXT("Iniciando…"):TEXT("Starting…")),
                      TEXT("Free Practice acknowledges the click and locks repeat requests"));
            }
            Check(Role->IsChecked()&&!Native->GetIsEnabled()&&Native->Brush==Background&&
                Role->GetWidgetStyle().CheckedImage==RoleStyle.CheckedImage,TEXT("native selection and source controls stay intact"));
        }
    }
    auto* Live=CreateWidget<UUserWidget>(World,TSubclassOf<UUserWidget>(P->GeneratedClass.Get()));auto* NativeFont=LoadObject<UFont>(nullptr,TEXT("/Engine/EngineFonts/Roboto.Roboto"));if(!Live||!NativeFont)return TEXT("ERROR overlay Slate fixture widget/font unavailable");
    auto Invoke=[&](const TCHAR* Name,TFunctionRef<void(UFunction*,void*)> Fill){auto* Fn=Live->FindFunction(Name);FStructOnScope Params(Fn);Fill(Fn,Params.GetStructMemory());Live->ProcessEvent(Fn,Params.GetStructMemory());};
    auto SetInt=[](UFunction* Fn,void* Params,const TCHAR* Name,int32 Value){FindFProperty<FIntProperty>(Fn,Name)->SetPropertyValue_InContainer(Params,Value);};
    auto SetString=[](UFunction* Fn,void* Params,const TCHAR* Name,const TCHAR* Value){FindFProperty<FStrProperty>(Fn,Name)->SetPropertyValue_InContainer(Params,Value);};
    auto SetBool=[](UFunction* Fn,void* Params,const TCHAR* Name,bool Value){FindFProperty<FBoolProperty>(Fn,Name)->SetPropertyValue_InContainer(Params,Value);};
    Invoke(TEXT("OSPlus_SetFonts"),[&](UFunction* Fn,void* Params){for(const TCHAR* Name:{TEXT("BodyFont"),TEXT("HeadingFont")})FindFProperty<FObjectPropertyBase>(Fn,Name)->SetObjectPropertyValue_InContainer(Params,NativeFont);});
    UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: materialize picker"));const auto LiveSlate=Live->TakeWidget();Check(LiveSlate->GetVisibility().IsVisible(),TEXT("world-owned picker materializes with native font"));
    FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->SetPropertyValue_InContainer(Live,6);FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("IsOpen"))->SetPropertyValue_InContainer(Live,true);
    Invoke(TEXT("OSPlus_BeginStudioRoster"),[](UFunction*,void*){});
    for(int32 Index=0;Index<6;++Index)Invoke(TEXT("OSPlus_AddStudioBot"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),Index);SetString(Fn,Params,TEXT("Token"),*FString::Printf(TEXT("fixture_bot_%d"),Index));SetString(Fn,Params,TEXT("Name"),*FString::Printf(TEXT("Sparring %d - a deliberately long distinct bot name"),Index+1));SetBool(Fn,Params,TEXT("Selected"),Index==4);});
    Invoke(TEXT("OSPlus_DescribeStudioBot"),[&](UFunction* Fn,void* Params){
        SetInt(Fn,Params,TEXT("Index"),2);SetString(Fn,Params,TEXT("Name"),TEXT("Juliette"));SetInt(Fn,Params,TEXT("Level"),10);SetInt(Fn,Params,TEXT("Team"),2);});
    auto* Meta=CastChecked<UTextBlock>(Live->WidgetTree->FindWidget(*RowName(TEXT("StudioBotMeta"),2)));
    Check(Meta->GetText().ToString().Contains(TEXT("10"))&&Meta->GetText().ToString().Contains(TEXT("T2")),TEXT("team and level visible on the roster"));
    auto* RosterGrid=Cast<UUniformGridPanel>(Live->WidgetTree->FindWidget(TEXT("StudioRosterGrid")));bool RosterFits=RosterGrid&&RosterGrid->GetChildrenCount()==6;
    for(int32 Index=0;Index<6&&RosterFits;++Index){auto* Bot=Live->WidgetTree->FindWidget(*RowName(TEXT("StudioBot"),Index));auto* Slot=Bot?Cast<UUniformGridSlot>(Bot->Slot):nullptr;auto* Name=Cast<UTextBlock>(Live->WidgetTree->FindWidget(*RowName(TEXT("StudioBotName"),Index)));RosterFits=Slot&&Slot->GetRow()==Index/3&&Slot->GetColumn()==Index%3&&Bot->GetVisibility()==ESlateVisibility::Visible&&Bot->GetClipping()==EWidgetClipping::ClipToBoundsAlways&&Name&&Name->GetClipping()==EWidgetClipping::ClipToBoundsAlways;}
    LiveSlate->SlatePrepass(1.f);Check(RosterFits&&RosterGrid->GetDesiredSize().X<=794&&RosterGrid->GetDesiredSize().Y<=120,TEXT("six named bots remain visible in two bounded rows without text overflow"));
    auto* LiveScroll=CastChecked<UScrollBox>(Live->WidgetTree->FindWidget(TEXT("SequenceScroll")));LiveScroll->SetScrollOffset(250);Invoke(TEXT("OSPlus_BeginSequence"),[&](UFunction* Fn,void* Params){SetString(Fn,Params,TEXT("Token"),TEXT("empty_bot"));SetInt(Fn,Params,TEXT("Count"),0);});Invoke(TEXT("OSPlus_SetSequenceEditor"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),0);SetInt(Fn,Params,TEXT("Kind"),1);});Check(FMath::IsNearlyZero(LiveScroll->GetScrollOffset()),TEXT("empty bot does not inherit the previous recipe scroll"));
    UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: begin sequence"));
    Invoke(TEXT("OSPlus_BeginSequence"),[&](UFunction* Fn,void* Params){SetString(Fn,Params,TEXT("Token"),TEXT("fixture_bot"));SetString(Fn,Params,TEXT("Name"),TEXT("Training bot"));SetString(Fn,Params,TEXT("Status"),TEXT("Ready"));SetBool(Fn,Params,TEXT("CanEdit"),true);SetInt(Fn,Params,TEXT("Count"),3);SetInt(Fn,Params,TEXT("SelectedIndex"),1);SetInt(Fn,Params,TEXT("Generation"),1);});
    for(int32 Index=1;Index<=3;++Index){UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: add row %d"),Index);Invoke(TEXT("OSPlus_AddSequenceStep"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),Index);SetString(Fn,Params,TEXT("Label"),Index==2?TEXT("Wait 400 ms"):TEXT("Strike"));SetString(Fn,Params,TEXT("Detail"),TEXT("Toward Core"));SetBool(Fn,Params,TEXT("Selected"),Index==1);});}
    auto* LiveRows=CastChecked<UVerticalBox>(Live->WidgetTree->FindWidget(TEXT("SequenceRows")));Check(LiveRows->GetChildrenCount()==3,TEXT("real sequence row widgets are constructed"));
    for(int32 Index=0;Index<LiveRows->GetChildrenCount();++Index)
    {
        auto* Row=CastChecked<UUserWidget>(LiveRows->GetChildAt(Index));Row->TakeWidget();
        for(const TCHAR* Name:{TEXT("SequenceRowTitle"),TEXT("StepWaitMinusLabel"),TEXT("StepWaitPlusLabel")})
            Check(CastChecked<UTextBlock>(Row->WidgetTree->FindWidget(Name))->GetFont().FontObject==NativeFont,
                TEXT("sequence row and wait adjustments receive native font"));
    }
    UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: publish editor"));Invoke(TEXT("OSPlus_SetSequenceEditor"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),1);SetInt(Fn,Params,TEXT("Kind"),1);SetInt(Fn,Params,TEXT("ActionSlot"),0);SetInt(Fn,Params,TEXT("Target"),1);SetInt(Fn,Params,TEXT("DurationMs"),400);SetBool(Fn,Params,TEXT("CanEdit"),true);SetBool(Fn,Params,TEXT("CanUndo"),true);});
    auto* SelectedRow=CastChecked<UUserWidget>(LiveRows->GetChildAt(0));auto* SelectedButton=CastChecked<UButton>(SelectedRow->WidgetTree->FindWidget(TEXT("SequenceRowButton")));const auto SelectedColor=CastChecked<UTextBlock>(SelectedRow->WidgetTree->FindWidget(TEXT("SequenceRowTitle")))->GetColorAndOpacity().GetSpecifiedColor();Check(SelectedButton->WidgetStyle.Normal.OutlineSettings.Width>=2&&SelectedColor.G>.9f&&SelectedColor.R<.5f,TEXT("selected row has a strong cyan outline and matching title"));
    auto* LiveKindProperty=FindFProperty<FObjectProperty>(P->GeneratedClass,TEXT("SequenceKindInput"));auto* LiveKind=LiveKindProperty?Cast<UComboBoxString>(LiveKindProperty->GetObjectPropertyValue_InContainer(Live)):nullptr;if(!LiveKind){Errors+=TEXT("inline editor generated widget property missing; ");return TEXT("ERROR: ")+Errors;}LiveKind->SetSelectedIndex(1);LiveKind->SetSelectedIndex(0);Check(LiveRows->GetChildrenCount()==3,TEXT("live combo callbacks preserve sequence rows"));
    UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: progress"));Invoke(TEXT("OSPlus_SetSequenceProgress"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),2);SetString(Fn,Params,TEXT("Status"),TEXT("Waiting"));});
    auto* Second=Cast<UUserWidget>(LiveRows->GetChildAt(1));Check(Second&&FindFProperty<FBoolProperty>(R->GeneratedClass,TEXT("RowExecuting"))->GetPropertyValue_InContainer(Second),TEXT("live progress highlights existing row"));
    // Exercise prefix selection using the real generated marker/widget types.
    // Aimed points must not move the sequence origin, and editing an earlier
    // step must not borrow the route's final destination.
    auto* PreviewActor=World->SpawnActor<AActor>();if(!PreviewActor)return TEXT("ERROR draft origin fixture actor");
    FindFProperty<FObjectPropertyBase>(P->GeneratedClass,TEXT("StudioPlacementPawn"))->SetObjectPropertyValue_InContainer(Live,PreviewActor);
    Invoke(TEXT("OSPlus_ClearStudioStepPoints"),[](UFunction*,void*){});
    const FVector WaypointA(100,200,0),AimMark(900,900,0),WaypointB(300,400,0),WaypointC(500,600,0);
    auto AddMarker=[&](int32 Index,int32 Kind,const FVector& Point){Invoke(TEXT("OSPlus_SetStudioStepPoint"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),Index);SetInt(Fn,Params,TEXT("Kind"),Kind);FindFProperty<FDoubleProperty>(Fn,TEXT("X"))->SetPropertyValue_InContainer(Params,Point.X);FindFProperty<FDoubleProperty>(Fn,TEXT("Y"))->SetPropertyValue_InContainer(Params,Point.Y);FindFProperty<FDoubleProperty>(Fn,TEXT("Z"))->SetPropertyValue_InContainer(Params,Point.Z);});};
    AddMarker(1,3,WaypointA);AddMarker(2,1,AimMark);AddMarker(4,3,WaypointB);AddMarker(7,3,WaypointC);
    auto* FirstMarker=CastChecked<UUserWidget>(CastChecked<UCanvasPanel>(Live->WidgetTree->FindWidget(TEXT("StudioRoute")))->GetChildAt(0));const auto MarkerColor=CastChecked<UTextBlock>(FirstMarker->WidgetTree->FindWidget(TEXT("ChoiceLabel")))->GetColorAndOpacity().GetSpecifiedColor();Check(MarkerColor.G>.9f&&MarkerColor.R<.5f,TEXT("selected waypoint uses the same cyan as its sequence row"));
    Invoke(TEXT("OSPlus_SelectSequenceStep"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),2);});
    Invoke(TEXT("OSPlus_SetSequenceEditor"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),2);SetInt(Fn,Params,TEXT("Kind"),2);SetInt(Fn,Params,TEXT("DurationMs"),300);});
    Check(CastChecked<UTextBlock>(Live->WidgetTree->FindWidget(TEXT("SequenceHeading")))->GetText().ToString().EndsWith(TEXT("2 / 3")),
        TEXT("pinned sequence position tracks selection after a row switch"));
    auto* SelectedFlag=FindFProperty<FBoolProperty>(R->GeneratedClass,TEXT("RowSelected"));
    auto* RoutePanel=CastChecked<UCanvasPanel>(Live->WidgetTree->FindWidget(TEXT("StudioRoute")));
    // The editor now belongs to a nested row tree. Resolve the picker's
    // generated reference, as for SequenceKindInput above.
    auto* EditorField=FindFProperty<FObjectPropertyBase>(P->GeneratedClass,TEXT("StudioStepEditor"));
    auto* InlineEditor=EditorField?Cast<UWidget>(EditorField->GetObjectPropertyValue_InContainer(Live)):nullptr;
    Check(InlineEditor&&SelectedFlag&&Second&&LiveRows->GetChildAt(0)==SelectedRow&&LiveRows->GetChildAt(1)==Second&&!SelectedFlag->GetPropertyValue_InContainer(SelectedRow)&&
        SelectedFlag->GetPropertyValue_InContainer(Second)&&InlineEditor->GetParent()&&InlineEditor->GetParent()==Second->WidgetTree->FindWidget(TEXT("StudioInlineSlot")),
        TEXT("select updates the same rows and moves the editor"));
    Check(RoutePanel->GetChildrenCount()==4&&RoutePanel->GetChildAt(0)==FirstMarker&&
        CastChecked<UTextBlock>(FirstMarker->WidgetTree->FindWidget(TEXT("ChoiceLabel")))->GetColorAndOpacity().GetSpecifiedColor().R>.5f,
        TEXT("selection retains existing marker geometry and changes the highlighted waypoint"));
    auto DraftOrigin=[&](int32 Kind,int32 Index){FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("BotPlacementKind"))->SetPropertyValue_InContainer(Live,Kind);FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("StudioPlacementIndex"))->SetPropertyValue_InContainer(Live,Index);Invoke(TEXT("OSPlus_UpdateStudioDraftOrigin"),[](UFunction*,void*){});return *FindFProperty<FStructProperty>(P->GeneratedClass,TEXT("StudioDraftOrigin"))->ContainerPtrToValuePtr<FVector>(Live);};
    Check(DraftOrigin(10,0).Equals(WaypointC),TEXT("appended Move preview starts at final movement waypoint"));
    Check(DraftOrigin(10,4).Equals(WaypointA),TEXT("middle Move preview uses preceding movement not its old or later destination"));
    Check(DraftOrigin(10,1).Equals(PreviewActor->GetActorLocation()),TEXT("first Move preview starts at selected actor"));
    Check(DraftOrigin(5,3).Equals(WaypointA)&&DraftOrigin(5,5).Equals(WaypointB),TEXT("marked aim previews follow preceding Moves and ignore other aim marks"));
    Check(DraftOrigin(4,5).Equals(PreviewActor->GetActorLocation())&&DraftOrigin(13,5).Equals(PreviewActor->GetActorLocation()),TEXT("actor and Core placement do not inherit sequence route"));
    Check(FindFProperty<FStructProperty>(P->GeneratedClass,TEXT("StudioRouteTail"))->ContainerPtrToValuePtr<FVector>(Live)->Equals(WaypointC),TEXT("draft preview leaves accepted route tail unchanged"));
    Invoke(TEXT("OSPlus_ClearStudioStepPoints"),[](UFunction*,void*){});FindFProperty<FObjectPropertyBase>(P->GeneratedClass,TEXT("StudioPlacementPawn"))->SetObjectPropertyValue_InContainer(Live,nullptr);PreviewActor->Destroy();
    TWeakObjectPtr<UUserWidget> ChoiceObject;TSharedPtr<SWidget> ChoiceSlate;
    {
        auto* Fn=Live->FindFunction(TEXT("OSPlus_OverlayGenerateChoice"));FStructOnScope Params(Fn);SetString(Fn,Params.GetStructMemory(),TEXT("Item"),TEXT("Core enters range"));Live->ProcessEvent(Fn,Params.GetStructMemory());auto* Choice=Cast<UUserWidget>(FindFProperty<FObjectPropertyBase>(Fn,UEdGraphSchema_K2::PN_ReturnValue)->GetObjectPropertyValue_InContainer(Params.GetStructMemory()));
        if(!Choice)return TEXT("ERROR choice factory must return a UserWidget with owned text");ChoiceObject=Choice;ChoiceSlate=Choice->TakeWidget();auto* ChoiceText=CastChecked<UTextBlock>(Choice->WidgetTree->FindWidget(TEXT("ChoiceLabel")));Check(ChoiceText->GetFont().FontObject==NativeFont,TEXT("generated dropdown item uses native font"));
    }
    Live->WidgetTree->FindWidget(TEXT("BotRulesPanel"))->SetVisibility(ESlateVisibility::Collapsed);
    UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: garbage collect while studio hidden"));CollectGarbage(RF_NoFlags,true);Check(ChoiceObject.IsValid(),TEXT("Slate retains generated choice UObject through garbage collection"));
    Live->WidgetTree->FindWidget(TEXT("BotRulesPanel"))->SetVisibility(ESlateVisibility::Visible);ChoiceSlate->SlatePrepass(1.f);LiveSlate->SlatePrepass(1.f);LiveKind->SetSelectedIndex(1);LiveKind->SetSelectedIndex(0);LiveSlate->SlatePrepass(1.f);Check(LiveRows->GetChildrenCount()==3,TEXT("hidden studio reopens and dropdown changes after garbage collection"));
    ChoiceSlate.Reset();CollectGarbage(RF_NoFlags,true);Check(!ChoiceObject.IsValid(),TEXT("discarded dropdown item is collected without retained-widget accumulation"));
    // Drive the materialized ComboBox delegate, then project exactly the
    // trigger and slot that an accepting provider would return.
    {
        auto StudioBool=[&](const TCHAR* N,bool V){FindFProperty<FBoolProperty>(P->GeneratedClass,N)->SetPropertyValue_InContainer(Live,V);};
        auto StudioInt=[&](const TCHAR* N){return FindFProperty<FIntProperty>(P->GeneratedClass,N)->GetPropertyValue_InContainer(Live);};
        auto ClearBot=[&](){Invoke(TEXT("OSPlus_ClearBotIntent"),[](UFunction*,void*){});};
        auto Echo=[&](int32 Trigger,int32 Slot){
            Invoke(TEXT("OSPlus_SetBotState"),[&](UFunction* Fn,void* Params){
                SetString(Fn,Params,TEXT("Token"),TEXT("fixture_bot"));SetString(Fn,Params,TEXT("Name"),TEXT("Training bot"));
                SetBool(Fn,Params,TEXT("Allowed"),true);SetBool(Fn,Params,TEXT("Shared"),true);
                SetInt(Fn,Params,TEXT("Trigger"),Trigger);SetInt(Fn,Params,TEXT("TriggerSlot"),Slot);
            });
        };
        StudioBool(TEXT("CanOpen"),true);StudioBool(TEXT("OverlayHost"),true);StudioBool(TEXT("StudioTriggerOpen"),true);
        Invoke(TEXT("OSPlus_ClearSequenceIntent"),[](UFunction*,void*){});
        ClearBot();Echo(0,0);
        auto* When=CastChecked<UComboBoxString>(Live->WidgetTree->FindWidget(TEXT("OverlayTriggerInput")));
        auto* TimingInput=CastChecked<UEditableTextBox>(Live->WidgetTree->FindWidget(TEXT("OverlayTimingInput")));
        for(int32 Choice:{1,2,3,4,5,6,7,0})
        {
            const int32 Trigger=Choice<2?Choice:Choice<6?2:Choice-3;
            const int32 Slot=FMath::Clamp(Choice-2,0,3);
            When->SetSelectedIndex(Choice);
            Check(StudioInt(TEXT("BotPendingAction"))==1&&StudioInt(TEXT("BotPendingTrigger"))==Trigger&&
                StudioInt(TEXT("BotPendingTriggerSlot"))==Slot,TEXT("WHEN menu sends the selected condition and slot"));
            ClearBot();Echo(Trigger,Slot);
            Check(StudioInt(TEXT("BotPendingAction"))==0&&When->GetSelectedIndex()==Choice,
                TEXT("WHEN survives provider refresh without emitting a second edit"));
        }
        Echo(1,0);
        TimingInput->OnTextCommitted.Broadcast(TimingInput->GetText(),ETextCommit::OnUserMovedFocus);
        Check(StudioInt(TEXT("BotPendingAction"))==0,TEXT("unchanged reaction time leaves WHEN editable"));
        TimingInput->SetText(FText::FromString(TEXT("275")));
        TimingInput->OnTextCommitted.Broadcast(TimingInput->GetText(),ETextCommit::OnUserMovedFocus);
        Check(StudioInt(TEXT("BotPendingAction"))==1&&StudioInt(TEXT("BotPendingReactionMs"))==275,
            TEXT("changed delay still commits on focus loss"));
        ClearBot();When->SetSelectedIndex(0);
        Check(StudioInt(TEXT("BotPendingAction"))==1&&StudioInt(TEXT("BotPendingTrigger"))==0&&
            StudioInt(TEXT("BotPendingReactionMs"))==0,TEXT("Start clears the previous hidden delay"));
        ClearBot();
        Invoke(TEXT("OSPlus_SetStudioBotDetails"),[&](UFunction* Fn,void* Params){
            SetString(Fn,Params,TEXT("Token"),TEXT("fixture_bot"));
            SetString(Fn,Params,TEXT("CharacterName"),TEXT("Juliette"));
            SetInt(Fn,Params,TEXT("Team"),2);SetInt(Fn,Params,TEXT("Level"),3);
            SetInt(Fn,Params,TEXT("MinLevel"),1);SetInt(Fn,Params,TEXT("MaxLevel"),10);
            SetBool(Fn,Params,TEXT("CanEdit"),true);
        });
        auto Fold=[&](int32 Index){
            Invoke(TEXT("OSPlus_SelectSequenceStep"),[&](UFunction* Fn,void* Params){SetInt(Fn,Params,TEXT("Index"),Index);});
            Invoke(TEXT("OSPlus_SetSequenceEditor"),[&](UFunction* Fn,void* Params){
                SetInt(Fn,Params,TEXT("Index"),Index);SetInt(Fn,Params,TEXT("Kind"),1);
                SetBool(Fn,Params,TEXT("CanEdit"),true);SetBool(Fn,Params,TEXT("CanUndo"),true);
            });
        };
        auto* LastRow=CastChecked<UUserWidget>(LiveRows->GetChildAt(2));
        for(int32 Index:{0,2,0})
        {
            Fold(Index);
            Check(LiveRows->GetChildrenCount()==3&&LiveRows->GetChildAt(0)==SelectedRow&&LiveRows->GetChildAt(2)==LastRow&&
                SelectedFlag->GetPropertyValue_InContainer(Second)==(Index==2)&&!SelectedFlag->GetPropertyValue_InContainer(SelectedRow)&&
                !SelectedFlag->GetPropertyValue_InContainer(LastRow)&&InlineEditor->GetParent()==(Index?
                    Second->WidgetTree->FindWidget(TEXT("StudioInlineSlot")):Live->WidgetTree->FindWidget(TEXT("StudioParking"))),
                TEXT("overview and reopen preserve row identity and park the form"));
            Check((Live->WidgetTree->FindWidget(TEXT("StudioStepStrip"))->GetVisibility()==ESlateVisibility::Collapsed)==(Index==0),
                TEXT("step navigation visible only with an expanded step"));
        }
        const FGeometry Geo=FGeometry::MakeRoot(FVector2D(240,60),FSlateLayoutTransform(1.5f,FVector2D(100,120)));
        auto PointerAt=[](FVector2D XY,FKey Key=EKeys::LeftMouseButton){
            return FPointerEvent(0,XY,XY-FVector2D(1,1),TSet<FKey>{Key},Key,0.f,FModifierKeysState());
        };
        const auto Upper=PointerAt({180,130}),Lower=PointerAt({180,190});
        UDragDropOperation* Op=nullptr;
        StudioBool(TEXT("OverlayHost"),false);
        SelectedRow->OnDragDetected(Geo,Upper,Op);
        Check(!Op,TEXT("guest cannot start a drag"));
        StudioBool(TEXT("OverlayHost"),true);
        SelectedRow->OnDragDetected(Geo,Upper,Op);
        Check(Op&&Op->Payload==SelectedRow&&Op->DefaultDragVisual&&Op->DefaultDragVisual!=SelectedRow,
            TEXT("drag payload identifies the source and carries a separate visual"));
        auto* Above=Second->WidgetTree->FindWidget(TEXT("StepBefore"));
        auto* Below=Second->WidgetTree->FindWidget(TEXT("StepAfter"));
        auto Pending=[&](){return StudioInt(TEXT("SequencePendingAction"));};
        auto ClearDrop=[&](){Invoke(TEXT("OSPlus_ClearSequenceIntent"),[](UFunction*,void*){});};
        auto BodyVisible=[](UUserWidget* Item){
            return Item->WidgetTree->FindWidget(TEXT("StudioRowBody"))->GetVisibility()==ESlateVisibility::SelfHitTestInvisible;
        };
        if(Op)
        {
            auto* DragRow=Cast<UUserWidget>(Op->DefaultDragVisual);
            auto* DragSize=DragRow?Cast<USizeBox>(DragRow->GetRootWidget()):nullptr;
            Check(DragSize&&FMath::IsNearlyEqual(DragSize->GetWidthOverride(),240.f),TEXT("lift preserves 240 local width"));
            Check(DragRow&&DragRow->GetRenderTransform().Scale.Equals(FVector2D(1.5,1.5),.01),TEXT("lift preserves 1.5 panel scale"));
            Check(DragRow&&DragRow->GetRenderTransformPivot().IsNearlyZero()&&
                Op->Pivot==EDragPivot::MouseDown&&Op->Offset.IsNearlyZero(),TEXT("lift keeps pointer anchor"));
            Check(DragRow&&DragRow->GetVisibility()==ESlateVisibility::HitTestInvisible,TEXT("lift cannot intercept input"));
            Check(DragRow&&!SelectedFlag->GetPropertyValue_InContainer(DragRow),TEXT("lift keeps collapsed appearance"));
            // Before TakeWidget(), IsVisible() has no Slate widget to query.
            auto* LiftGrip=DragRow?DragRow->WidgetTree->FindWidget(TEXT("StepGrip")):nullptr;
            Check(LiftGrip&&LiftGrip->GetVisibility()==ESlateVisibility::HitTestInvisible,TEXT("lift retains original grip"));
            Check(SelectedRow->WidgetTree->FindWidget(TEXT("StudioRowBody"))->GetVisibility()==ESlateVisibility::Hidden&&
                SelectedRow->GetRootWidget()->GetVisibility()==ESlateVisibility::Visible&&LiveRows->GetChildAt(0)==SelectedRow,
                TEXT("source reserves space with a hit-testable empty slot"));
            Check(Second->OnDragOver(Geo,Upper,Op)&&Above->GetRenderOpacity()==0&&Below->GetRenderOpacity()==0&&
                Second->OnDrop(Geo,Upper,Op)&&Pending()==0,TEXT("adjacent unchanged gap has no cue or edit"));
            Op->Drop(Upper);
            Check(BodyVisible(SelectedRow)&&!Second->OnDrop(Geo,Lower,Op)&&Pending()==0,
                TEXT("unchanged drop restores the row and retires the operation"));
            auto* PreviousOp=Op;
            Op=nullptr;
            SelectedRow->OnDragDetected(Geo,Upper,Op);
            if(!Op)return TEXT("ERROR: cannot drag the same row after dropping in place");
            PreviousOp->DragCancelled(Upper);
            Check(!BodyVisible(SelectedRow),TEXT("retired drag cannot clear a new lift"));
            Check(Second->OnDragOver(Geo,Lower,Op)&&Above->GetRenderOpacity()==0&&Below->GetRenderOpacity()==1&&Pending()==0,
                TEXT("lower half shows insertion feedback without committing"));
            Second->OnDragLeave(Lower,Op);
            Check(Below->GetRenderOpacity()==0&&Pending()==0&&!BodyVisible(SelectedRow),TEXT("leaving clears the gap without ending the drag"));
            StudioBool(TEXT("OverlayBusy"),true);
            Check(!Second->OnDrop(Geo,Lower,Op)&&Pending()==0,TEXT("busy drop refused"));
            Op->DragCancelled(Lower);
            Check(BodyVisible(SelectedRow)&&Pending()==0,TEXT("rejected drop restores the source during a busy transition"));
            StudioBool(TEXT("OverlayBusy"),false);
            Op=nullptr;
            SelectedRow->OnDragDetected(Geo,Upper,Op);
            if(!Op)return TEXT("ERROR: drag after rejected drop");
            auto* Generation=FindFProperty<FIntProperty>(R->GeneratedClass,TEXT("RowGeneration"));
            const int32 PreviousGen=Generation->GetPropertyValue_InContainer(SelectedRow);
            Generation->SetPropertyValue_InContainer(SelectedRow,PreviousGen+1);
            Check(!Second->OnDrop(Geo,Lower,Op)&&Pending()==0,TEXT("old source generation refused"));
            Generation->SetPropertyValue_InContainer(SelectedRow,PreviousGen);
            Check(!Second->OnDrop(Geo,Lower,NewObject<UDragDropOperation>())&&Pending()==0,TEXT("foreign payload refused"));
            Check(!Second->OnDrop(Geo,PointerAt({180,190},EKeys::RightMouseButton),Op)&&Pending()==0,
                TEXT("non-left release never commits a reorder"));
            Check(Second->GetRootWidget()->GetVisibility()==ESlateVisibility::Visible,
                TEXT("row remains hittable over the drop indicator itself"));
            Check(Second->OnDragOver(Geo,Lower,Op)&&Second->OnDrop(Geo,Lower,Op)&&Pending()==24&&
                StudioInt(TEXT("SequencePendingIndex"))==1&&StudioInt(TEXT("SequencePendingDestinationIndex"))==2&&
                Below->GetRenderOpacity()==0,TEXT("drop after second row resolves final position at scaled DPI"));
            Check(!LastRow->OnDrop(Geo,Lower,Op)&&StudioInt(TEXT("SequencePendingDestinationIndex"))==2,
                TEXT("second drop cannot overwrite a pending move"));
            Op->Drop(Lower);
            Check(BodyVisible(SelectedRow),TEXT("accepted move clears its placeholder before republishing"));
            ClearDrop();
            Op=nullptr;
            LastRow->OnDragDetected(Geo,Lower,Op);
            Check(Op&&SelectedRow->OnDrop(Geo,Upper,Op)&&Pending()==24&&StudioInt(TEXT("SequencePendingIndex"))==3&&
                StudioInt(TEXT("SequencePendingDestinationIndex"))==1,TEXT("drop before first row moves third to first"));
            if(Op)Op->Drop(Upper);
            ClearDrop();
            Fold(2);
            Op=nullptr;
            Second->OnDragDetected(Geo,Upper,Op);
            auto* Lift=Op?Cast<UUserWidget>(Op->DefaultDragVisual):nullptr;
            Check(Lift&&SelectedFlag->GetPropertyValue_InContainer(Lift)&&
                !BodyVisible(Second)&&InlineEditor->GetParent()==Second->WidgetTree->FindWidget(TEXT("StudioInlineSlot"))&&
                CastChecked<UVerticalBox>(Lift->WidgetTree->FindWidget(TEXT("StudioInlineSlot")))->GetChildrenCount()==0,
                TEXT("expanded action keeps its selected header and parks its draft in place"));
            if(Op)Op->DragCancelled(Upper);
            Check(BodyVisible(Second)&&SelectedFlag->GetPropertyValue_InContainer(Second)&&Pending()==0&&
                InlineEditor->GetParent()==Second->WidgetTree->FindWidget(TEXT("StudioInlineSlot")),
                TEXT("cancel restores the expanded action without replacing the live editor"));
            Fold(0);
        }
        // Exercise the actual card and roster header delegates. A pending
        // removal cannot be overwritten by a second click after reselection.
        auto* DropButton=CastChecked<UButton>(Live->WidgetTree->FindWidget(*RowName(TEXT("StudioDropBot"),4)));
        auto* UndoButton=CastChecked<UButton>(Live->WidgetTree->FindWidget(TEXT("StudioUndoRemoval")));
        auto* LineupCaption=Live->WidgetTree->FindWidget(TEXT("StudioLineupCaption"));
        auto* PendingToken=FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("BotPendingToken"));
        auto PublishUndo=[&](const TCHAR* Token,bool Allowed){
            Invoke(TEXT("OSPlus_SetStudioUndoRemoval"),[&](UFunction* Fn,void* Params){
                SetString(Fn,Params,TEXT("Token"),Token);SetString(Fn,Params,TEXT("Name"),TEXT("Kai"));
                SetBool(Fn,Params,TEXT("Enabled"),Allowed);
            });
        };
        StudioBool(TEXT("BotCanRemove"),true);
        DropButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==0,TEXT("X rejects a stale roster selection"));
        FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("BotToken"))->SetPropertyValue_InContainer(Live,TEXT("fixture_bot_4"));
        DropButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==8&&PendingToken->GetPropertyValue_InContainer(Live)==TEXT("fixture_bot_4"),
            TEXT("X directly requests removal of the selected bot"));
        PublishUndo(TEXT("older"),true);
        UndoButton->OnClicked.Broadcast();DropButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==8&&PendingToken->GetPropertyValue_InContainer(Live)==TEXT("fixture_bot_4"),
            TEXT("rapid clicks leave the first removal intact"));
        ClearBot();
        PublishUndo(TEXT("removed_4"),true);
        UndoButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==14&&PendingToken->GetPropertyValue_InContainer(Live)==TEXT("removed_4")&&Pending()==0,
            TEXT("roster Undo uses the removed token independently of the selected bot and step"));
        ClearBot();
        Invoke(TEXT("OSPlus_BeginStudioRoster"),[](UFunction*,void*){});
        StudioBool(TEXT("BotAllowed"),false);StudioBool(TEXT("StudioCanEdit"),false);
        StudioBool(TEXT("OverlayPortuguese"),true);
        PublishUndo(TEXT("removed_4"),false);UndoButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==0&&!UndoButton->GetIsEnabled(),TEXT("busy roster Undo is disabled"));
        PublishUndo(TEXT("removed_4"),true);
        Check(UndoButton->GetVisibility()==ESlateVisibility::Visible&&UndoButton->GetIsEnabled()&&
            LineupCaption->GetVisibility()==ESlateVisibility::Collapsed&&
            CastChecked<UTextBlock>(Live->WidgetTree->FindWidget(TEXT("StudioUndoRemovalLabel")))->GetText().ToString()==TEXT("Desfazer remoção")&&
            UndoButton->GetToolTipText().ToString()==TEXT("Restaurar Kai"),TEXT("empty roster retains a localized named Undo"));
        UndoButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==14&&PendingToken->GetPropertyValue_InContainer(Live)==TEXT("removed_4")&&
            StudioInt(TEXT("BotPendingRevision"))==StudioInt(TEXT("SessionRevision")),TEXT("last bot can be restored without a selection"));
        ClearBot();PublishUndo(TEXT(""),false);UndoButton->OnClicked.Broadcast();
        Check(StudioInt(TEXT("BotPendingAction"))==0&&UndoButton->GetVisibility()==ESlateVisibility::Collapsed&&
            LineupCaption->GetVisibility()==ESlateVisibility::Visible,TEXT("consumed Undo returns the lineup heading"));
    }
    #include "OSPlusPracticeUIRender.inl"
    UE_LOG(LogTemp,Display,TEXT("OSPlus overlay Slate fixture: complete"));
    return Errors.IsEmpty()?FString::Printf(TEXT("PASS: %d overlay interaction checks"),Passed):TEXT("ERROR overlay fixtures: ")+Errors;
}
