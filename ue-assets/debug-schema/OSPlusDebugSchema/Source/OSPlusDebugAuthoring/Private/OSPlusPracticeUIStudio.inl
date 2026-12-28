// Generated UMG controls shared by Setup and the Bot Studio inspector.
// No phase transitions or recipe state are owned here. Lua publishes those.
void StudioSurface(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    auto* Inspector=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioInspector")));
    if(!T->FindWidget(TEXT("StudioPendingLabel")))
    {
        auto* Pending=Label(T,TEXT("StudioPendingLabel"),TEXT(""),14);
        Pending->SetColorAndOpacity(FLinearColor(.34f,1,.91f));
        Pending->SetAutoWrapText(true);
        Pending->SetVisibility(ESlateVisibility::Collapsed);
        Inspector->InsertChildAt(2,Pending);
        CastChecked<UVerticalBoxSlot>(Pending->Slot)->SetPadding(FMargin(6,8));
        auto* Tools=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioBotTools")));
        Tools->InsertChildAt(0,Button(T,TEXT("StudioSpawnSide"),TEXT("TEAM 2"),11));
        auto* Row=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("SequenceRowActions")));
        auto* Position=T->FindWidget(TEXT("SequencePositionSize"));
        Position->RemoveFromParent();
        auto* Order=Row->AddChildToHorizontalBox(Label(T,TEXT("StudioOrderLabel"),TEXT("#"),12));
        Order->SetPadding(FMargin(4,0));
        Order->SetVerticalAlignment(VAlign_Center);
        Row->AddChildToHorizontalBox(Position);
        auto* Footer=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioFooterActions")));
        auto* Both=Button(T,TEXT("StudioSaveStart"),TEXT("SAVE & START"),12);
        Footer->AddChildToHorizontalBox(Both)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        Both->SetVisibility(ESlateVisibility::Collapsed);
    }
    for(int32 I=0;I<6;++I)
    {
        auto* Name=CastChecked<UTextBlock>(T->FindWidget(*RowName(TEXT("StudioBotName"),I)));
        Name->SetAutoWrapText(false);
        Name->SetJustification(ETextJustify::Left);
        if(!T->FindWidget(*RowName(TEXT("StudioBotMeta"),I)))
        {
            auto* Chip=CastChecked<UHorizontalBox>(T->FindWidget(*RowName(TEXT("StudioBotChip"),I)));
            Name->RemoveFromParent();
            auto* Text=Widget<UVerticalBox>(T,*RowName(TEXT("StudioBotText"),I));
            auto* Slot=Chip->AddChildToHorizontalBox(Text);
            Slot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            Slot->SetVerticalAlignment(VAlign_Center);
            Slot->SetPadding(FMargin(5,0,0,0));
            Text->AddChildToVerticalBox(Name);
            auto* Meta=Label(T,*RowName(TEXT("StudioBotMeta"),I),TEXT(""),10);
            Meta->SetJustification(ETextJustify::Left);
            Meta->SetClipping(EWidgetClipping::ClipToBoundsAlways);
            Text->AddChildToVerticalBox(Meta);
        }
    }
    // Leave the arena clickable, including the entire area behind the phase badge.
    if(!T->FindWidget(TEXT("StudioPhaseBadge")))
    {
        auto* Badge=Widget<UBorder>(T,TEXT("StudioPhaseBadge"));
        auto* Stack=Widget<UVerticalBox>(T,TEXT("StudioPhaseStack"));
        Badge->SetBrush(Rounded(FLinearColor(.008f,.017f,.036f,.93f),FLinearColor::Transparent,0));
        Badge->SetPadding(FMargin(14,7));
        Badge->SetVisibility(ESlateVisibility::HitTestInvisible);
        Badge->AddChild(Stack);
        auto* Canvas=CastChecked<UCanvasPanel>(T->FindWidget(TEXT("DesktopRoot")));
        auto* Slot=Canvas->AddChildToCanvas(Badge);
        Slot->SetPosition(FVector2D(24,34));
        Slot->SetAutoSize(true);
        Slot->SetZOrder(3);
        auto* Phase=CastChecked<UTextBlock>(T->FindWidget(TEXT("OverlayPhaseText")));
        auto* Status=CastChecked<USizeBox>(T->FindWidget(TEXT("OverlayStatusSize")));
        Phase->RemoveFromParent(); Status->RemoveFromParent();
        Phase->SetColorAndOpacity(FLinearColor(.31f,.99f,.94f));
        Status->ClearWidthOverride(); Status->SetMaxDesiredWidth(336);
        Stack->AddChildToVerticalBox(Phase);
        Stack->AddChildToVerticalBox(Status);
        auto* Header=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("Header")));
        for(int32 J=0;J<2;++J)
        {
            auto* Slash=Widget<UBorder>(T,*RowName(TEXT("StudioSlash"),J));
            Slash->SetBrushColor(J?FLinearColor(1,.61f,.035f):FLinearColor(.1f,.98f,.87f));
            Slash->SetPadding(FMargin(2.5f,11));
            Slash->SetRenderShear(FVector2D(-14,0));
            Slash->SetVisibility(ESlateVisibility::HitTestInvisible);
            Header->InsertChildAt(J,Slash);
            auto* H=CastChecked<UHorizontalBoxSlot>(Slash->Slot);
            H->SetVerticalAlignment(VAlign_Center);
            H->SetPadding(FMargin(J?1:4,0,J?10:2,0));
        }
    }

    CastChecked<UBorder>(T->FindWidget(TEXT("Popover")))->SetBrush(
        Rounded(FLinearColor(.009f,.018f,.039f,.985f),FLinearColor(.09f,.19f,.26f,.85f),1));
    for(const TCHAR* Name:{TEXT("StudioSaveStart"),TEXT("OverlayRetryFooter")})
        CastChecked<UHorizontalBoxSlot>(T->FindWidget(Name)->Slot)->SetPadding(FMargin(6,0,0,0));

    TArray<UWidget*> All;
    T->GetAllWidgets(All);
    for(auto* W:All)
    {
        auto* B=Cast<UButton>(W);
        if(!B)continue;
        const FString N=B->GetName();
        const bool HUD=N==TEXT("EntryButton")||N.StartsWith(TEXT("Overlay"));
        if(!HUD&&!N.StartsWith(TEXT("Studio"))&&!N.StartsWith(TEXT("Sequence"))&&
            !N.StartsWith(TEXT("Setup"))&&!N.StartsWith(TEXT("Bot"))&&N!=TEXT("CloseButton"))continue;
        if(N==TEXT("BotPlacementSurface")||N.StartsWith(TEXT("SetupRowButton")))continue;
        const bool Primary=N==TEXT("OverlayStart")||N==TEXT("OverlayStartFooter")||N==TEXT("StudioPlacementConfirm");
        const bool Accent=N==TEXT("StudioAddBot")||N==TEXT("StudioSaveStart")||N==TEXT("OverlayRetryFooter")||N==TEXT("OverlayRetry");
        const bool Remove=N==TEXT("SequenceRemove")||N==TEXT("BotRemove")||N==TEXT("StudioPlacementCancel");
        auto Style=B->WidgetStyle;
        Style.Normal=Rounded(HUD?FLinearColor(.017f,.037f,.067f,.97f):FLinearColor(.028f,.056f,.091f,.95f),FLinearColor::Transparent,0);
        Style.Hovered=Rounded(FLinearColor(.038f,.17f,.225f),FLinearColor(.13f,.86f,.9f),1);
        Style.Pressed=Rounded(FLinearColor(.012f,.096f,.14f),FLinearColor(.13f,.96f,.93f),1);
        Style.Disabled=Rounded(FLinearColor(.02f,.031f,.05f,.65f),FLinearColor::Transparent,0);
        if(Accent)Style.Normal=Rounded(FLinearColor(.014f,.18f,.19f),FLinearColor(.07f,.67f,.64f),1);
        if(Remove)Style.Hovered=Rounded(FLinearColor(.31f,.04f,.07f),FLinearColor(1,.26f,.31f),1);
        if(Primary)
        {
            Style.Normal=Rounded(FLinearColor(1,.61f,.035f),FLinearColor(1,.79f,.19f),1);
            Style.Hovered=Rounded(FLinearColor(1,.78f,.10f),FLinearColor(1,.92f,.52f),1);
            Style.Pressed=Rounded(FLinearColor(.89f,.42f,.02f),FLinearColor::Transparent,0);
            Style.Disabled=Rounded(FLinearColor(.42f,.44f,.46f),FLinearColor::Transparent,0);
            if(auto* L=Cast<UTextBlock>(T->FindWidget(*(N+TEXT("Label")))))L->SetColorAndOpacity(FLinearColor(.007f,.019f,.04f));
        }
        B->SetStyle(Style);
        if(N==TEXT("StudioSpawnSide")||N==TEXT("StudioDuplicateBot")||N==TEXT("StudioArena")||N==TEXT("StudioAddBot")||N.StartsWith(TEXT("Sequence")))
            if(auto* Slot=Cast<UButtonSlot>(B->GetContentSlot()))Slot->SetPadding(FMargin(5,6));
    }
}

void DeclareStudioInspector(UWidgetBlueprint* P)
{
    EnsureState(P,TEXT("StudioWaiting"),Bool());
    EnsureState(P,TEXT("StudioSaved"),Bool());
    if(!FindGraph(P,TEXT("OSPlus_SetStudioCheckpoint")))Declare(P,TEXT("OSPlus_SetStudioCheckpoint"),{{TEXT("Saved"),Bool()}});
    EnsureState(P,TEXT("StudioTrialAvailable"),Bool());
    for(const TCHAR* N:{TEXT("OSPlus_NotifyIntent"),TEXT("OSPlus_RefreshTrial")})
        if(!FindGraph(P,N))Declare(P,N,{});
    if(!FindGraph(P,TEXT("OSPlus_SetStudioPending")))Declare(P,TEXT("OSPlus_SetStudioPending"),{{TEXT("Message"),Str()}});
    if(!FindGraph(P,TEXT("OSPlus_SetTrialShortcut")))Declare(P,TEXT("OSPlus_SetTrialShortcut"),{{TEXT("Available"),Bool()}});
    if(!FindGraph(P,TEXT("OSPlus_SelectSequenceStep")))Declare(P,TEXT("OSPlus_SelectSequenceStep"),{{TEXT("Index"),Int()},{TEXT("Status"),Str()}});
    if(!FindGraph(P,TEXT("OSPlus_DescribeStudioBot")))Declare(P,TEXT("OSPlus_DescribeStudioBot"),
        {{TEXT("Index"),Int()},{TEXT("Team"),Int()},{TEXT("Level"),Int()},{TEXT("Name"),Str()}});
    auto* T=P->WidgetTree.Get();
    for(bool Selected:{false,true})
    {
        auto Style=CastChecked<UButton>(T->FindWidget(*RowName(TEXT("StudioBot"),0)))->WidgetStyle;
        if(Selected)
        {
            Style.Normal=Rounded(FLinearColor(.02f,.119f,.145f),FLinearColor(.12f,.96f,.87f),2);
            Style.Hovered=Rounded(FLinearColor(.03f,.16f,.19f),FLinearColor(.32f,1,.95f),2);
        }
        const TCHAR* Name=Selected?TEXT("StudioSelectedStyle"):TEXT("StudioIdleStyle");
        FButtonStyle Defaults; FString Export;
        FButtonStyle::StaticStruct()->ExportText(Export,&Style,&Defaults,nullptr,PPF_None,nullptr);
        EnsureState(P,Name,Type(UEdGraphSchema_K2::PC_Struct,FButtonStyle::StaticStruct()),*Export);
        for(auto& V:P->NewVariables)if(V.VarName==Name)V.DefaultValue=Export;
    }
}

void StudioHighlight(Graph& G, UEdGraphPin* E,int32 Index)
{
    auto* X=G.Get(*RowName(TEXT("StudioDropBot"),Index));
    auto* Tip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),X);
    auto* Prefix=G.ToString(OverlayLocalized(G,TEXT("Remove "),TEXT("Remover ")));
    G.Link(G.FromString(Concat(G,Prefix,G.In(TEXT("Name")))),G.Pin(Tip,TEXT("InToolTipText")));
    E=G.Chain(E,Tip);
    auto* Pick=G.Branch(E,G.In(TEXT("Selected")));
    for(bool Active:{false,true})
    {
        auto* Style=G.Call(UButton::StaticClass(),TEXT("SetStyle"),G.Get(*RowName(TEXT("StudioBot"),Index)));
        G.Link(G.Get(Active?TEXT("StudioSelectedStyle"):TEXT("StudioIdleStyle")),G.Pin(Style,TEXT("InStyle")));
        auto* Styled=G.Chain(Active?Pick->GetThenPin():Pick->GetElsePin(),Style);
        G.End(G.Visible(Styled,X,Active?TEXT("Visible"):TEXT("Collapsed")));
    }
}

bool StudioGraphs(UWidgetBlueprint* P,UWidgetBlueprint* R,UWidgetBlueprint* Choice,FString& Errors)
{
    {
        // A wait has sibling controls outside the draggable header. Publish
        // them only for editable waits, never for a move or a read-only row.
        Graph G(P,Reset(P,TEXT("OSPlus_SetStudioWait")));
        auto* E=G.Guard(G.Start(),G.Binary(TEXT("Greater_IntInt"),G.In(TEXT("Index")),InspectorInteger(G,0)));
        E=G.Guard(E,G.Binary(TEXT("LessEqual_IntInt"),G.In(TEXT("Index")),G.Get(TEXT("SequenceCount"))));
        auto* Child=G.Call(UPanelWidget::StaticClass(),TEXT("GetChildAt"),G.Get(TEXT("SequenceRows")));
        G.Link(G.Binary(TEXT("Subtract_IntInt"),G.In(TEXT("Index")),InspectorInteger(G,1)),G.Pin(Child,TEXT("Index")));
        auto* Row=G.CastTo(Child->GetReturnValuePin(),R->GeneratedClass);
        E=G.Guard(E,G.Valid(Row));
        E=G.Visible(E,G.Get(TEXT("StepWaitTools"),R->GeneratedClass,Row),TEXT("SelfHitTestInvisible"));
        E=G.Enabled(E,G.Get(TEXT("StepWaitMinus"),R->GeneratedClass,Row),G.Binary(TEXT("Greater_IntInt"),G.In(TEXT("Ms")),InspectorInteger(G,0)));
        E=G.Enabled(E,G.Get(TEXT("StepWaitPlus"),R->GeneratedClass,Row),G.Binary(TEXT("Less_IntInt"),G.In(TEXT("Ms")),InspectorInteger(G,60000)));
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_NotifyIntent")));
        G.End(G.Start());
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetStudioPending")));
        auto* Busy=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
        G.Link(G.In(TEXT("Message")),G.Pin(Busy,TEXT("A"))); G.Lit(Busy,TEXT("B"),TEXT(""));
        auto* E=G.Set(G.Start(),TEXT("StudioWaiting"),Busy->GetReturnValuePin());
        E=G.SetText(E,TEXT("StudioPendingLabel"),G.FromString(G.In(TEXT("Message"))));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetStudioCheckpoint")));
        auto* E=G.Set(G.Start(),TEXT("StudioSaved"),G.In(TEXT("Saved")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetTrialShortcut")));
        auto* E=G.Set(G.Start(),TEXT("StudioTrialAvailable"),G.In(TEXT("Available")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshTrial")));
        auto* E=G.Start();
        E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshPracticeDock")));
        E=Show(G,E,TEXT("OverlayRetryFooter"),G.Get(TEXT("OverlayHost")));
        E=G.SetText(E,TEXT("StudioLevelLabel"),OverlayLocalized(G,TEXT("LEVEL"),TEXT("NÍVEL")));
        E=G.SetText(E,TEXT("SequenceTargetHeading"),OverlayLocalized(G,TEXT("AIM"),TEXT("MIRA")));
        E=G.SetText(E,TEXT("SequenceDurationHeading"),OverlayLocalized(G,TEXT("DURATION (ms)"),TEXT("DURAÇÃO (ms)")));
        E=G.SetText(E,TEXT("OverlayRangeHeading"),OverlayLocalized(G,TEXT("RANGE"),TEXT("ALCANCE")));
        E=G.SetText(E,TEXT("OverlayTriggerHeading"),OverlayLocalized(G,TEXT("WHEN"),TEXT("QUANDO")));
        E=G.SetText(E,TEXT("StudioSpawnSideLabel"),SelectText(G,Equal(G,G.Get(TEXT("SetupSpawnTeam")),1),
            OverlayLocalized(G,TEXT("TEAM 1"),TEXT("TIME 1")),OverlayLocalized(G,TEXT("TEAM 2"),TEXT("TIME 2"))));
        E=G.Enabled(E,G.Get(TEXT("StudioSpawnSide")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SetupSpawnAllowed")),OverlayIdle(G)));
        auto* TeamTip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("StudioSpawnSide")));
        G.Link(OverlayLocalized(G,TEXT("Change the next bot's team"),TEXT("Trocar o time do próximo bot")),G.Pin(TeamTip,TEXT("InToolTipText")));
        E=G.Chain(E,TeamTip);
        auto* Free=G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioWaiting")));
        E=Show(G,E,TEXT("StudioPendingLabel"),G.Get(TEXT("StudioWaiting")));
        E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshBehavior")));
        for(const TCHAR* N:{TEXT("StudioRosterGrid"),TEXT("StudioBotTools")})E=G.Enabled(E,G.Get(N),Free);
        auto* CanRemove=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("StudioCanEdit")),G.Get(TEXT("BotCanRemove")));
        for(int32 I=0;I<6;++I)E=G.Enabled(E,G.Get(*RowName(TEXT("StudioDropBot"),I)),CanRemove);
        auto* Waiting=G.Branch(E,G.Get(TEXT("StudioWaiting")));
        G.End(Waiting->GetElsePin());
        E=Waiting->GetThenPin();
        for(const TCHAR* N:{TEXT("StudioEmpty"),TEXT("SequenceAddActions"),TEXT("SequenceStatusText"),TEXT("StudioRoute")})
            E=G.Visible(E,G.Get(N),TEXT("Collapsed"));
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_DescribeStudioBot")));
        auto* E=G.Start();
        auto* Team=Concat(G,G.ToString(OverlayLocalized(G,TEXT("T"),TEXT("T"))),G.ToString(NumberText(G,G.In(TEXT("Team")))));
        auto* Prefix=Concat(G,Team,G.ToString(OverlayLocalized(G,TEXT("  ·  Lv "),TEXT("  ·  Nv "))));
        auto* Meta=G.FromString(Concat(G,Prefix,G.ToString(NumberText(G,G.In(TEXT("Level"))))));
        for(int32 I=0;I<6;++I)
        {
            auto* Match=G.Branch(E,Equal(G,G.In(TEXT("Index")),I));
            auto* On=G.SetText(Match->GetThenPin(),*RowName(TEXT("StudioBotName"),I),G.FromString(G.In(TEXT("Name"))));
            On=G.SetText(On,*RowName(TEXT("StudioBotMeta"),I),Meta);
            auto* Side=G.Branch(On,Equal(G,G.In(TEXT("Team")),1));
            for(bool First:{false,true})
            {
                auto* Tint=G.Call(UTextBlock::StaticClass(),TEXT("SetColorAndOpacity"),G.Get(*RowName(TEXT("StudioBotMeta"),I)));
                G.Lit(Tint,TEXT("InColorAndOpacity"),First?TEXT("(SpecifiedColor=(R=.23,G=.92,B=1,A=1),ColorUseRule=UseColor_Specified)"):
                    TEXT("(SpecifiedColor=(R=1,G=.4,B=.53,A=1),ColorUseRule=UseColor_Specified)"));
                G.End(G.Chain(First?Side->GetThenPin():Side->GetElsePin(),Tint));
            }
            E=Match->GetElsePin();
        }
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    {
        // Selection does not change generation, rows or projected route geometry.
        // Lua follows this call with SetSequenceEditor to move the shared controls.
        Graph G(P,Reset(P,TEXT("OSPlus_SelectSequenceStep")));
        // Index zero is an overview. Do not look up a child at -1, and
        // update only the old and new rows, even in a long sequence.
        auto* E=G.Guard(G.Start(),G.Binary(TEXT("GreaterEqual_IntInt"),G.In(TEXT("Index")),InspectorInteger(G,0)));
        E=G.Guard(E,G.Binary(TEXT("LessEqual_IntInt"),G.In(TEXT("Index")),G.Get(TEXT("SequenceCount"))));
        E=G.Set(E,TEXT("SequencePublishing"),nullptr,TEXT("true"));
        E=G.SetText(E,TEXT("SequenceStatusText"),G.FromString(G.In(TEXT("Status"))));
        for(bool Select:{false,true})
        {
            auto* Index=Select?G.In(TEXT("Index")):G.Get(TEXT("SequenceSelectedIndex"));
            auto* Positive=G.Branch(E,G.Binary(TEXT("Greater_IntInt"),Index,InspectorInteger(G,0)));
            auto* Child=G.Call(UPanelWidget::StaticClass(),TEXT("GetChildAt"),G.Get(TEXT("SequenceRows")));
            G.Link(G.Binary(TEXT("Subtract_IntInt"),Index,InspectorInteger(G,1)),G.Pin(Child,TEXT("Index")));
            auto* Row=G.CastTo(Child->GetReturnValuePin(),R->GeneratedClass);
            auto* Valid=G.Branch(Positive->GetThenPin(),G.Valid(Row));
            auto* Updated=G.Set(Valid->GetThenPin(),TEXT("RowSelected"),nullptr,Select?TEXT("true"):TEXT("false"),R->GeneratedClass,Row);
            Updated=G.Chain(Updated,G.Call(R->GeneratedClass,TEXT("OSPlus_RefreshSequenceRow"),Row));
            auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("SequencePublishing"),P->SkeletonGeneratedClass);
            for(auto* Exec:{Updated,Positive->GetElsePin(),Valid->GetElsePin()})G.Link(Exec,Join->GetExecPin());
            G.Lit(Join,TEXT("SequencePublishing"),TEXT("true"));
            E=Join->GetThenPin();
        }
        E=G.Set(E,TEXT("SequenceSelectedIndex"),G.In(TEXT("Index")));
        auto* Markers=G.ForEach(E,G.Children(TEXT("StudioRoute")));
        auto* Marker=G.CastTo(G.Pin(Markers,TEXT("Array Element")),Choice->GeneratedClass);
        auto* Valid=G.Branch(G.Pin(Markers,TEXT("LoopBody")),G.Valid(Marker));
        auto* Match=G.Branch(Valid->GetThenPin(),G.Binary(TEXT("EqualEqual_IntInt"),
            G.Get(TEXT("MarkerStepIndex"),Choice->GeneratedClass,Marker),G.In(TEXT("Index"))));
        auto* Label=G.Get(TEXT("ChoiceLabel"),Choice->GeneratedClass,Marker);
        for(bool Active:{false,true})
        {
            auto* Tint=G.Call(UTextBlock::StaticClass(),TEXT("SetColorAndOpacity"),Label);
            G.Lit(Tint,TEXT("InColorAndOpacity"),Active?TEXT("(SpecifiedColor=(R=.12,G=1,B=.88,A=1),ColorUseRule=UseColor_Specified)"):
                TEXT("(SpecifiedColor=(R=.80,G=.91,B=.94,A=.85),ColorUseRule=UseColor_Specified)"));
            G.Chain(Active?Match->GetThenPin():Match->GetElsePin(),Tint);
        }
        G.End(G.Pin(Markers,TEXT("Completed")));
        if(!Check(G,Errors))return false;
    }
    return true;
}

bool StudioIntents(UWidgetBlueprint* P,FString& Errors)
{
    // Each request writes its mailbox first. UE4SS only sets a scalar dirty flag.
    for(const TCHAR* N:{TEXT("OSPlus_OverlayRequest"),TEXT("OSPlus_SequenceRequest"),TEXT("OSPlus_SetupRequest"),
        TEXT("OSPlus_BotRequest"),TEXT("OSPlus_StudioConfirm"),TEXT("OSPlus_RequestItem"),TEXT("OSPlus_RequestOpen"),
        TEXT("OSPlus_Navigate"),TEXT("OSPlus_QueueRequest"),TEXT("OSPlus_ScenarioRequest"),TEXT("OSPlus_StudioCancel")})
        if(!Append(P,N,TEXT("OSPlus_NotifyIntent"),Errors))return false;
    return Append(P,TEXT("OSPlus_RefreshInspector"),TEXT("OSPlus_RefreshTrial"),Errors)
        &&Append(P,TEXT("OSPlus_SetAvailability"),TEXT("OSPlus_RefreshPracticeDock"),Errors);
}
