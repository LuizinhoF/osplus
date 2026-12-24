// Final migration of WBP_PracticePicker. Keep every named button and its
// existing domain intent. Only the controls themselves accept pointer input.
bool PracticeDockTree(UWidgetBlueprint* P, FString& Errors)
{
    auto* T=P->WidgetTree.Get();
    auto* Atlas=PracticeMarks(Errors);
    if(!Atlas)return false;
    if(!FindGraph(P,TEXT("OSPlus_PersonalTab")))
        Declare(P,TEXT("OSPlus_PersonalTab"),{{TEXT("Kind"),Byte()}});
    if(!FindGraph(P,TEXT("OSPlus_SetPracticeStriker")))
        Declare(P,TEXT("OSPlus_SetPracticeStriker"),{{TEXT("Data"),Obj(UPMCharacterData::StaticClass())}});
    if(!FindGraph(P,TEXT("OSPlus_RefreshPracticeDock")))Declare(P,TEXT("OSPlus_RefreshPracticeDock"),{});
    auto* Canvas=CastChecked<UCanvasPanel>(T->FindWidget(TEXT("DesktopRoot")));
    auto* HUD=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("OverlayHUD")));
    auto* Warmup=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("OverlayWarmup")));
    const FLinearColor Ink(.005f,.012f,.039f), Peach(1.f,.69f,.075f), Aqua(.08f,1,.9f), Ice(.74f,.92f,1);
    const FLinearColor Base(.012f,.024f,.060f,.965f);
    auto* Left=Cast<UHorizontalBox>(T->FindWidget(TEXT("DockPractice")));
    if(!Left)
    {
        Left=Widget<UHorizontalBox>(T,TEXT("DockPractice"));
        Left->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
        auto* Slot=Canvas->AddChildToCanvas(Left);
        Slot->SetAutoSize(true); Slot->SetPosition({20,20}); Slot->SetZOrder(4);
        for(auto* Name:{TEXT("EntryButton"),TEXT("OverlayEdit"),TEXT("OverlayRetry"),TEXT("OverlayStart")})
        {
            auto* Control=T->FindWidget(Name);
            Control->RemoveFromParent();
            Left->AddChildToHorizontalBox(Control);
        }
        // Only the panel scales. The projection, game mouse coordinates and
        // placement layer stay in the original, full-size viewport.
        auto* RootPanel=T->FindWidget(TEXT("PracticeRoot"));
        RootPanel->RemoveFromParent();
        auto* Fit=Widget<UScaleBox>(T,TEXT("DockFit"));
        Fit->SetStretch(EStretch::ScaleToFit);
        Fit->SetStretchDirection(EStretchDirection::DownOnly);
        Fit->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
        auto* Frame=Canvas->AddChildToCanvas(Fit);
        Frame->SetAnchors(FAnchors(0,0,1,1));
        Frame->SetOffsets(FMargin(24,84,24,94));
        Frame->SetZOrder(2);
        auto* Panel=CastChecked<UScaleBoxSlot>(Fit->AddChild(RootPanel));
        Panel->SetHorizontalAlignment(HAlign_Right);
        Panel->SetVerticalAlignment(VAlign_Top);
        // WHEN is a first-class field. No accordion obscures the trigger or its timing.
        auto* Toggle=T->FindWidget(TEXT("StudioTriggerToggle"));
        Toggle->RemoveFromParent();
        CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioParking")))->AddChildToVerticalBox(Toggle);
    }
    CastChecked<UCanvasPanelSlot>(HUD->Slot)->SetPosition({-24,30});
    CastChecked<UCanvasPanelSlot>(Warmup->Slot)->SetPosition({-24,-38});
    auto* Shell=CastChecked<UBorder>(T->FindWidget(TEXT("Popover")));
    Shell->SetBrush(FSlateRoundedBoxBrush(FLinearColor(.008f,.016f,.045f,.976f),10.f,FLinearColor(.084f,.18f,.28f),1.5f));
    Shell->SetBrushColor(FLinearColor::White);
    Shell->SetPadding(FMargin(16,12,16,14));
    CastChecked<UVerticalBoxSlot>(Shell->Slot)->SetPadding(FMargin(0));
    auto* Badge=CastChecked<UBorder>(T->FindWidget(TEXT("StudioPhaseBadge")));
    Badge->SetBrush(FSlateRoundedBoxBrush(Base,7.f));
    Badge->SetPadding(FMargin(12,6));
    CastChecked<UTextBlock>(T->FindWidget(TEXT("OverlayPhaseText")))->SetFont(Font(12,true));
    CastChecked<UTextBlock>(T->FindWidget(TEXT("Title")))->SetFont(Font(20,true));
    CastChecked<UTextBlock>(T->FindWidget(TEXT("StatusText")))->SetMinDesiredWidth(0);
    CastChecked<USizeBox>(T->FindWidget(TEXT("OverlayRosterSize")))->SetWidthOverride(644);
    CastChecked<USizeBox>(T->FindWidget(TEXT("QueueSize")))->SetMaxDesiredHeight(398);
    CastChecked<USizeBox>(T->FindWidget(TEXT("PopoverSize")))->SetWidthOverride(480);
    // Let the existing 400-unit grid use all of its horizontal space.
    for(const TCHAR* Name:{TEXT("Characters"),TEXT("Maps"),TEXT("Awakenings")})
        CastChecked<UWrapBox>(T->FindWidget(Name))->SetHorizontalAlignment(HAlign_Center);
    CastChecked<USizeBox>(T->FindWidget(TEXT("StatusSize")))->SetVisibility(ESlateVisibility::Collapsed);
    for(int32 I=0;I<12;++I)
    {
        for(auto* N:{TEXT("SetupLevelMinus"),TEXT("SetupLevelPlus")})
        {
            auto* Level=CastChecked<UButton>(T->FindWidget(*RowName(N,I)));
            CastChecked<UButtonSlot>(Level->GetContentSlot())->SetPadding(FMargin(1,0));
            auto Style=Level->WidgetStyle;
            Style.SetNormalPadding(FMargin(0)); Style.SetPressedPadding(FMargin(0,1,0,0));
            Level->SetStyle(Style);
        }
        auto* Place=CastChecked<UButton>(T->FindWidget(*RowName(TEXT("StudioPlacePlayer"),I)));
        auto* Row=CastChecked<UHorizontalBox>(Place->GetParent());
        Row->ShiftChild(Row->GetChildrenCount()-2,T->FindWidget(*RowName(TEXT("SetupLevelSize"),I)));
        for(auto* N:{TEXT("SetupCharacter"),TEXT("SetupRules")})
        {
            auto* B=CastChecked<UButton>(T->FindWidget(*RowName(N,I)));
            CastChecked<UButtonSlot>(B->GetContentSlot())->SetPadding(FMargin(8,8));
        }
        CastChecked<UHorizontalBoxSlot>(Place->Slot)->SetVerticalAlignment(VAlign_Center);
        CastChecked<UButtonSlot>(Place->GetContentSlot())->SetPadding(FMargin(10,8));
        const auto ImproveName=[&](const TCHAR* Field) {
            auto* Text=CastChecked<UTextBlock>(T->FindWidget(*RowName(Field,I)));
            Text->SetAutoWrapText(false); Text->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            Text->SetClipping(EWidgetClipping::ClipToBounds);
        };
        ImproveName(TEXT("SetupName")); ImproveName(TEXT("SetupDetail"));
    }
    CastChecked<UButtonSlot>(CastChecked<UButton>(T->FindWidget(TEXT("SequenceRemove")))->GetContentSlot())->SetPadding(FMargin(1,5));
    CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioOrderLabel")))->SetFont(Font(10,true));
    CastChecked<UTextBlock>(T->FindWidget(TEXT("SequenceRemoveLabel")))->SetFont(Font(10,true));
    auto* Navigation=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("DesktopNavigation")));
    for(int32 I=0; I<Navigation->GetChildrenCount(); ++I)
    {
        auto* Item=CastChecked<UButton>(Navigation->GetChildAt(I));
        auto* Slot=CastChecked<UHorizontalBoxSlot>(Item->Slot);
        Slot->SetPadding(FMargin(0,0,4,0));
        Slot->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
        CastChecked<UButtonSlot>(Item->GetContentSlot())->SetPadding({8,8});
    }
    // Search and Friends already have a persistent home. Keep the original
    // queue destination bound, but avoid a duplicate tab in the loadout.
    auto* Bar=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioParking")));
    auto* QueueTab=T->FindWidget(TEXT("QueueButton"));
    if(QueueTab->GetParent()!=Bar){ QueueTab->RemoveFromParent(); Bar->AddChildToVerticalBox(QueueTab); }

    auto Image=[&](const FString& Key,int32 Id,float Extent,FLinearColor Color)
    {
        auto* Mark=Cast<UImage>(T->FindWidget(*Key));
        if(!Mark)Mark=Widget<UImage>(T,*Key);
        Mark->SetBrush(PracticeMarkBrush(Atlas,Id,Extent,Color));
        Mark->SetVisibility(ESlateVisibility::HitTestInvisible);
        return Mark;
    };
    auto Add=[&](UHorizontalBox* Row,UWidget* Child,float Gap=0.f)
    {
        auto* S=Row->AddChildToHorizontalBox(Child);
        S->SetVerticalAlignment(VAlign_Center);
        S->SetPadding(FMargin(Gap,0,0,0));
        return S;
    };
    // A single hit area for the image and label. Never nest buttons.
    auto Command=[&](const TCHAR* Name, int32 Id, FLinearColor Color, bool Small=false)
    {
        const FString Prefix=FString(TEXT("Dock"))+Name;
        auto* B=CastChecked<UButton>(T->FindWidget(Name));
        auto* Caption=CastChecked<UTextBlock>(T->FindWidget(*(FString(Name)+TEXT("Label"))));
        const bool Portrait=Id==0, Primary=Id==2, Utility=Id>=9;
        const bool Corner=B->GetParent()==Left||B->GetParent()==HUD||B->GetParent()==Warmup;
        FButtonStyle Style=B->WidgetStyle;
        const float Radius=Small?7.f:9.f;
        Style.Normal=FSlateRoundedBoxBrush(Primary?Peach:Base,Radius,
            Primary?FLinearColor(1,.85f,.29f):FLinearColor(.11f,.24f,.33f,.91f),1.2f);
        Style.Hovered=FSlateRoundedBoxBrush(Primary?FLinearColor(1,.85f,.27f):FLinearColor(.018f,.105f,.17f),
            Radius,Primary?FLinearColor(1,.96f,.72f):Aqua,1.8f);
        Style.Pressed=FSlateRoundedBoxBrush(Primary?FLinearColor(.95f,.44f,.02f):FLinearColor(.016f,.18f,.21f),Radius);
        Style.Disabled=FSlateRoundedBoxBrush(FLinearColor(.025f,.045f,.078f,.78f),Radius);
        Style.SetNormalPadding(FMargin(0)); Style.SetPressedPadding(FMargin(0,1,0,0));
        B->SetStyle(Style);
        B->SetBackgroundColor(FLinearColor::White);
        if(Corner)B->IsFocusable=false;
        Caption->SetColorAndOpacity(Primary?Ink:FLinearColor::White);
        Caption->SetFont(Font(Small?11:13,true));
        Caption->SetAutoWrapText(false);
        Caption->SetVisibility(Utility?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
        if(Corner)
        {
            auto* HS=CastChecked<UHorizontalBoxSlot>(B->Slot);
            HS->SetVerticalAlignment(VAlign_Center); HS->SetPadding(FMargin(3,0));
        }
        auto* Mark=Image(Prefix+TEXT("Mark"),Id,Small?19:Utility?20:24,Primary?Ink:Color);
        if(!T->FindWidget(*(Prefix+TEXT("Body"))))
        {
            Caption->RemoveFromParent();
            auto* Box=Widget<USizeBox>(T,*(Prefix+TEXT("Box")));
            Box->SetHeightOverride(Portrait?58:Small?36:Corner?48:38);
            auto* Outer=CastChecked<UButtonSlot>(B->AddChild(Box));
            Outer->SetPadding(FMargin(0)); Outer->SetHorizontalAlignment(HAlign_Fill);
            auto* Row=Widget<UHorizontalBox>(T,*(Prefix+TEXT("Body")));
            Row->SetVisibility(ESlateVisibility::HitTestInvisible);
            auto* Inner=CastChecked<USizeBoxSlot>(Box->AddChild(Row));
            Inner->SetHorizontalAlignment(Portrait?HAlign_Fill:HAlign_Center);
            Inner->SetPadding(FMargin(Portrait?5:Small?10:Utility?9:14,0,Portrait?13:Small?10:Utility?9:14,0));
            if(Portrait)
            {
                auto* Face=Widget<USizeBox>(T,TEXT("DockPortraitFrame"));
                Face->SetWidthOverride(46); Face->SetHeightOverride(46);
                Face->AddChild(Widget<UImage>(T,TEXT("DockPortrait")));
                Face->SetVisibility(ESlateVisibility::Collapsed);
                Add(Row,Face);
                Add(Row,Mark);
                auto* NameBox=Widget<USizeBox>(T,TEXT("DockNameSize"));
                NameBox->SetWidthOverride(131);
                auto* Stack=Widget<UVerticalBox>(T,TEXT("DockNameStack"));
                NameBox->AddChild(Stack);
                auto* Player=Label(T,TEXT("OverlayStrikerName"),TEXT(""),13);
                Player->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
                Player->SetVisibility(ESlateVisibility::Collapsed);
                Stack->AddChildToVerticalBox(Player);
                Stack->AddChildToVerticalBox(Caption);
                Add(Row,NameBox,9);
                Add(Row,Image(TEXT("DockStrikerChevron"),14,15,Aqua),8);
            }
            else
            {
                Add(Row,Mark);
                if(Id==9)Add(Row,Image(TEXT("DockRightMark"),10,20,Ice));
                Add(Row,Caption,Utility?0:Small?5:8);
            }
        }
        if(Portrait)
        {
            Caption->SetFont(Font(11));
            Caption->SetColorAndOpacity(Aqua);
            Caption->SetJustification(ETextJustify::Left);
        }
    };
    Command(TEXT("EntryButton"),0,Aqua);
    // Treat the entire player card as one menu opener. The portrait, labels
    // and arrow must never own hover or wait on a release after a focus change.
    auto* Entry=CastChecked<UButton>(T->FindWidget(TEXT("EntryButton")));
    Entry->GetContent()->SetVisibility(ESlateVisibility::HitTestInvisible);
    Entry->SetVisibility(ESlateVisibility::Visible);
    Entry->SetClickMethod(EButtonClickMethod::MouseDown);
    auto CardStyle=Entry->WidgetStyle;
    CardStyle.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.021f,.16f,.21f),8.f,Aqua,2.f));
    Entry->SetStyle(CardStyle);
    Command(TEXT("OverlayEdit"),1,Aqua);
    Command(TEXT("OverlayStart"),2,Ink);
    Command(TEXT("OverlayRetry"),3,Peach);
    Command(TEXT("OverlayQueue"),4,Aqua);
    Command(TEXT("OverlayFriends"),5,Ice);
    Command(TEXT("OverlayCooldowns"),6,Ice,true);
    Command(TEXT("OverlayEnergy"),7,Peach,true);
    Command(TEXT("OverlayCore"),8,Aqua,true);
    Command(TEXT("OverlayStartFooter"),2,Ink);
    Command(TEXT("OverlayRetryFooter"),3,Peach);
    Command(TEXT("OverlayDock"),9,Ice);
    Command(TEXT("CloseButton"),11,Ice);
    T->FindWidget(TEXT("DockRightMark"))->SetVisibility(ESlateVisibility::Collapsed);
    for(auto* Name:{TEXT("OverlayTriggerHeading"),TEXT("OverlayRangeHeading"),TEXT("OverlayTimingHeading")})
    {
        auto* LabelWidget=CastChecked<UTextBlock>(T->FindWidget(Name));
        LabelWidget->SetColorAndOpacity(Ice);
        LabelWidget->SetMinDesiredWidth(92);
    }
    for(auto* Name:{TEXT("StudioDetailsToggleLabel"),TEXT("SequenceHeading"),TEXT("OverlayRosterHeading")})
        CastChecked<UTextBlock>(T->FindWidget(Name))->SetColorAndOpacity(Aqua);
    CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioEmpty")))->SetColorAndOpacity(Ice);
    CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioEmpty")))->SetJustification(ETextJustify::Center);
    CastChecked<UVerticalBoxSlot>(T->FindWidget(TEXT("StudioEmpty"))->Slot)->SetPadding(FMargin(6,12));
    if(!T->FindWidget(TEXT("StudioNameHeading")))
    {
        auto* Row=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("SequenceNameRow")));
        auto* Heading=Label(T,TEXT("StudioNameHeading"),TEXT("NAME"),11);
        Heading->SetMinDesiredWidth(96);
        CastChecked<UHorizontalBoxSlot>(Row->InsertChildAt(0,Heading))->SetVerticalAlignment(VAlign_Center);
    }
    CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioLevelLabel")))->SetMinDesiredWidth(96);
    CastChecked<UHorizontalBoxSlot>(T->FindWidget(TEXT("SequenceTargetHeading"))->Slot)->SetVerticalAlignment(VAlign_Center);
    // Keep step navigation within reach even when a long sequence scrolls.
    if(!T->FindWidget(TEXT("StudioStepStrip")))
    {
        auto* Column=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioInspector")));
        auto* Scroll=T->FindWidget(TEXT("SequenceScroll"));
        auto* Strip=Widget<UHorizontalBox>(T,TEXT("StudioStepStrip"));
        auto* StripSlot=CastChecked<UVerticalBoxSlot>(Column->InsertChildAt(Column->GetChildIndex(Scroll)+1,Strip));
        StripSlot->SetPadding(FMargin(2,4,2,2));
        auto* Heading=T->FindWidget(TEXT("SequenceHeading"));
        Heading->RemoveFromParent();
        Add(Strip,Heading)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        for(auto* N:{TEXT("StudioPrevStep"),TEXT("StudioNextStep")})
        {
            auto* B=Button(T,N,TEXT(""),11);
            Add(Strip,B,4);
            CastChecked<UButtonSlot>(B->GetContentSlot())->SetPadding(FMargin(10,6));
        }
    }
    // Match the dock on primary actions and use quieter borders inside the editor.
    for(const TCHAR* Name:{TEXT("StudioSaveStart"),TEXT("StudioAddBot"),TEXT("StudioDuplicateBot"),
        TEXT("StudioSpawnSide"),TEXT("StudioArena"),TEXT("StudioDetailsToggle"),TEXT("StudioPrevStep"),
        TEXT("StudioNextStep"),TEXT("SequenceAddAction"),TEXT("SequenceAddWait"),TEXT("SequenceUndo"),
        TEXT("StudioAddMove"),TEXT("SequenceUp"),TEXT("SequenceDown"),TEXT("SequenceDuplicate"),TEXT("SequenceRemove")})
    {
        auto* B=CastChecked<UButton>(T->FindWidget(Name));
        auto Style=B->WidgetStyle;
        const bool Accent=B->GetFName()==TEXT("StudioAddBot")||B->GetFName()==TEXT("StudioSaveStart");
        const float Radius=B->GetFName()==TEXT("StudioSaveStart")?9.f:5.f;
        Style.Normal=FSlateRoundedBoxBrush(Accent?FLinearColor(.014f,.18f,.19f):FLinearColor(.025f,.05f,.086f),
            Radius,Accent?FLinearColor(.07f,.67f,.64f):FLinearColor(.07f,.14f,.21f),1.f);
        const bool Remove=B->GetFName()==TEXT("SequenceRemove");
        Style.Hovered=FSlateRoundedBoxBrush(Remove?FLinearColor(.31f,.04f,.07f):FLinearColor(.018f,.105f,.17f),
            Radius,Remove?FLinearColor(1,.26f,.31f):Aqua,1.5f);
        Style.Pressed=FSlateRoundedBoxBrush(FLinearColor(.016f,.18f,.21f),Radius);
        Style.Disabled=FSlateRoundedBoxBrush(FLinearColor(.021f,.039f,.065f,.75f),Radius);
        B->SetStyle(Style);
    }
    auto* Details=CastChecked<UButton>(T->FindWidget(TEXT("StudioDetailsToggle")));
    if(!T->FindWidget(TEXT("DockDetailsBody")))
    {
        auto* Caption=Details->GetChildAt(0); Caption->RemoveFromParent();
        auto* Row=Widget<UHorizontalBox>(T,TEXT("DockDetailsBody"));
        auto* Slot=CastChecked<UButtonSlot>(Details->AddChild(Row));
        Slot->SetPadding(FMargin(10,7)); Slot->SetHorizontalAlignment(HAlign_Fill);
        Add(Row,Caption)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        Add(Row,Image(TEXT("DockEditChevron"),13,18,Aqua));
        Add(Row,Image(TEXT("DockFoldChevron"),14,18,Aqua));
    }
    return true;
}

bool PracticeDockGraphs(UWidgetBlueprint* P,FString& Errors)
{
    {
        // Don't disable the tab on selection. That discards the selected brush.
        // Only the portrait control can deliberately leave an active bot catalog.
        Graph G(P,Reset(P,TEXT("OSPlus_PersonalTab")));
        auto* E=G.Guard(G.Start(),G.Unary(TEXT("Not_PreBool"),G.IsKind(G.Get(TEXT("ActiveKind")),1)));
        E=G.Guard(E,G.Get(TEXT("CanChooseCharacter")));
        auto* Request=G.Own(TEXT("OSPlus_RequestOpen"));
        G.Link(G.In(TEXT("Kind")),G.Pin(Request,TEXT("Kind")));
        G.End(G.Chain(E,Request));
        if(!Check(G,Errors))return false;
    }
    {
        // Keep this separate from the catalog selection. The catalog may be
        // picking a teammate or spawning a bot while the local striker is fixed.
        Graph G(P,Reset(P,TEXT("OSPlus_SetPracticeStriker")));
        auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Data"))));
        auto* Image=G.Call(UImage::StaticClass(),TEXT("SetBrushFromSoftTexture"),G.Get(TEXT("DockPortrait")));
        G.Link(G.Get(TEXT("CharacterIcon"),UPMCharacterData::StaticClass(),G.In(TEXT("Data"))),G.Pin(Image,TEXT("SoftTexture")));
        G.Lit(Image,TEXT("bMatchSize"),TEXT("false"));
        E=G.Chain(E,Image);
        E=G.SetText(E,TEXT("OverlayStrikerName"),G.Get(TEXT("InGameName"),UPMEntitlementBaseData::StaticClass(),G.In(TEXT("Data"))));
        E=InspectorPortrait(G,E,TEXT("OverlayMyFace"),G.In(TEXT("Data")));
        E=G.SetText(E,TEXT("OverlayMyName"),G.Get(TEXT("InGameName"),UPMEntitlementBaseData::StaticClass(),G.In(TEXT("Data"))));
        E=G.Visible(E,G.Get(TEXT("DockEntryButtonMark")),TEXT("Collapsed"));
        for(auto* Name:{TEXT("OverlayStrikerName"),TEXT("DockPortraitFrame")})
            E=G.Visible(E,G.Get(Name),TEXT("HitTestInvisible"));
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    {
        // Reserve room only while a provider has an actual message.
        Graph G(P,Reset(P,TEXT("OSPlus_SetStatus")));
        auto* Status=G.SetText(G.Start(),TEXT("StatusText"),G.FromString(G.In(TEXT("Text"))));
        auto* Has=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
        G.Link(G.In(TEXT("Text")),G.Pin(Has,TEXT("A")));G.Lit(Has,TEXT("B"),TEXT(""));
        G.End(Show(G,Status,TEXT("StatusSize"),Has->GetReturnValuePin()));
        if(!Check(G,Errors))return false;
    }
    // The catalog is populated before the first session projection. Pass
    // its language to new tiles immediately, including on a culture change.
    {
        Graph G(P,FindGraph(P,TEXT("OSPlus_SetOptionsLanguage")));
        auto* First=G.Start();
        auto Links=First->LinkedTo;
        auto* Existing=Links.Num()==1?Cast<UK2Node_VariableSet>(Links[0]->GetOwningNode()):nullptr;
        if(!Existing||Existing->GetVarName()!=TEXT("OverlayPortuguese"))
        {
            First->BreakAllPinLinks();
            auto* Next=G.Set(First,TEXT("OverlayPortuguese"),G.In(TEXT("BrazilianPortuguese")));
            for(auto* Pin:Links)G.Link(Next,Pin);
        }
        if(!Check(G,Errors))return false;
    }
    Graph G(P,Reset(P,TEXT("OSPlus_RefreshPracticeDock")));
    auto* E=G.Start();
    auto* Open=G.Get(TEXT("IsOpen"));
    auto* LeftPanel=G.Binary(TEXT("BooleanAND"),Open,G.Get(TEXT("OverlayDockLeft")));
    auto* Slot=G.Call(UWidgetLayoutLibrary::StaticClass(),TEXT("SlotAsCanvasSlot"));
    G.Link(G.Get(TEXT("StudioPhaseBadge")),G.Pin(Slot,TEXT("Widget")));
    auto* Side=G.Branch(E,LeftPanel);
    auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("StudioWaiting"),P->SkeletonGeneratedClass);
    G.Link(G.Get(TEXT("StudioWaiting")),G.Pin(Join,TEXT("StudioWaiting")));
    for(bool Right:{false,true})
    {
        auto* Anchor=G.Call(UCanvasPanelSlot::StaticClass(),TEXT("SetAnchors"),Slot->GetReturnValuePin());
        G.Link(G.Get(Right?TEXT("OverlayRightAnchors"):TEXT("OverlayLeftAnchors")),G.Pin(Anchor,TEXT("InAnchors")));
        auto* Next=G.Chain(Right?Side->GetThenPin():Side->GetElsePin(),Anchor);
        for(bool Position:{false,true})
        {
            auto* Vec=G.Call(UKismetMathLibrary::StaticClass(),TEXT("MakeVector2D"));
            G.Lit(Vec,TEXT("X"),Position?(Right?TEXT("-24"):TEXT("24")):(Right?TEXT("1"):TEXT("0")));
            G.Lit(Vec,TEXT("Y"),Position?TEXT("86"):TEXT("0"));
            auto* Set=G.Call(UCanvasPanelSlot::StaticClass(),Position?TEXT("SetPosition"):TEXT("SetAlignment"),Slot->GetReturnValuePin());
            G.Link(Vec->GetReturnValuePin(),G.Pin(Set,Position?TEXT("InPosition"):TEXT("InAlignment")));
            Next=G.Chain(Next,Set);
        }
        G.Link(Next,Join->GetExecPin());
    }
    E=Join->GetThenPin();
    // The holder must stay self-hit-test-invisible. A visible canvas or an
    // invisible button in the empty space steals Strike from the arena.
    auto* Ready=G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotPlacing")));
    auto* Outside=G.Unary(TEXT("Not_PreBool"),G.Binary(TEXT("BooleanAND"),Open,OverlayPage(G)));
    auto* Shared=G.Binary(TEXT("BooleanAND"),Outside,G.Get(TEXT("OverlayHost")));
    auto* Trial=G.Binary(TEXT("BooleanOR"),G.Get(TEXT("OverlayPaused")),G.Binary(TEXT("BooleanOR"),
        G.Get(TEXT("OverlayCanRetry")),G.Binary(TEXT("BooleanOR"),G.Get(TEXT("StudioSaved")),G.Get(TEXT("StudioTrialActive")))));
    auto* Prompt=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),G.Get(TEXT("StudioRetryConfirm")));
    auto* Normal=G.Unary(TEXT("Not_PreBool"),Prompt);
    auto* Bar=G.Binary(TEXT("BooleanAND"),Normal,G.Binary(TEXT("BooleanAND"),Shared,Trial));
    auto* OnField=G.Binary(TEXT("BooleanAND"),Prompt,Outside);
    E=Show(G,E,TEXT("StudioFooterActions"),Normal);
    E=Show(G,E,TEXT("StudioRetryPrompt"),G.Binary(TEXT("BooleanAND"),Prompt,G.Unary(TEXT("Not_PreBool"),Outside)));
    E=Show(G,E,TEXT("StudioFieldPrompt"),OnField);
    auto* MayAnswer=OverlayIdle(G);
    for(auto* N:{TEXT("StudioRetryPrompt"),TEXT("StudioFieldPrompt")})E=G.Enabled(E,G.Get(N),MayAnswer);
    E=Show(G,E,TEXT("StudioTransport"),Bar);
    E=Show(G,E,TEXT("OverlayStart"),Bar);
    E=Show(G,E,TEXT("OverlayRetry"),Bar);
    E=Show(G,E,TEXT("QueueCancel"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanManageQueue")),G.Get(TEXT("QueueCanCancel"))));
    E=Show(G,E,TEXT("DockFoldChevron"),G.Get(TEXT("StudioDetailsOpen")));
    E=Show(G,E,TEXT("DockEditChevron"),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioDetailsOpen"))));
    auto* Host=G.Get(TEXT("OverlayHost"));
    E=Show(G,E,TEXT("StudioPlaceCore"),Host);
    E=G.Enabled(E,G.Get(TEXT("CharacterButton")),G.Get(TEXT("CanChooseCharacter")));
    E=Show(G,E,TEXT("OverlayEdit"),Host);
    // Clicking the current Bots entry must never issue another pause.
    E=G.Enabled(E,G.Get(TEXT("OverlayEdit")),G.Binary(TEXT("BooleanAND"),OverlayIdle(G),
        G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayCanEdit")),
            G.Unary(TEXT("Not_PreBool"),G.Binary(TEXT("BooleanAND"),Open,G.IsKind(G.Get(TEXT("ActiveKind")),6))))));
    E=G.SetText(E,TEXT("ShortcutsButtonLabel"),OverlayLocalized(G,TEXT("PRACTICE SETUP"),TEXT("CONFIGURAR TREINO")));
    E=G.SetText(E,TEXT("OverlayEditLabel"),OverlayLocalized(G,TEXT("Edit sequence"),TEXT("Editar sequência")));
    E=G.SetText(E,TEXT("StudioPlaceCoreLabel"),OverlayLocalized(G,TEXT("PLACE CORE"),TEXT("POSICIONAR NÚCLEO")));
    for(int32 I=0;I<12;++I)
    {
        E=Show(G,E,*RowName(TEXT("StudioPlacePlayer"),I),Host);
        E=G.SetText(E,*RowName(TEXT("StudioPlacePlayer"),I).Append(TEXT("Label")),OverlayLocalized(G,TEXT("MOVE"),TEXT("MOVER")));
    }
    E=G.SetText(E,TEXT("StudioNameHeading"),OverlayLocalized(G,TEXT("NAME"),TEXT("NOME")));
    E=G.SetText(E,TEXT("StudioPrevStepLabel"),OverlayLocalized(G,TEXT("Previous"),TEXT("Anterior")));
    E=G.SetText(E,TEXT("StudioNextStepLabel"),OverlayLocalized(G,TEXT("Next"),TEXT("Próxima")));
    auto* SetupPage=G.IsKind(G.Get(TEXT("ActiveKind")),3);
    auto* Title=G.Call(UTextBlock::StaticClass(),TEXT("GetText"),G.Get(TEXT("Title")));
    auto Kind=[&](uint8 Index){return G.IsKind(G.Get(TEXT("ActiveKind")),Index);};
    auto* PageTitle=SelectText(G,SetupPage,OverlayLocalized(G,TEXT("PRACTICE SETUP"),TEXT("CONFIGURAR TREINO")),Title->GetReturnValuePin());
    PageTitle=SelectText(G,Kind(1),OverlayLocalized(G,TEXT("MY STRIKER"),TEXT("MEU PERSONAGEM")),PageTitle);
    PageTitle=SelectText(G,Kind(2),OverlayLocalized(G,TEXT("MY STRIKER"),TEXT("MEU PERSONAGEM")),PageTitle);
    PageTitle=SelectText(G,Kind(4),OverlayLocalized(G,TEXT("MAPS"),TEXT("MAPAS")),PageTitle);
    E=G.SetText(E,TEXT("Title"),PageTitle);
    E=G.SetText(E,TEXT("NoResults"),OverlayLocalized(G,TEXT("No matches. Try another search."),TEXT("Nenhum resultado. Tente outro termo.")));
    auto* Hint=G.Call(UEditableTextBox::StaticClass(),TEXT("SetHintText"),G.Get(TEXT("Search")));
    auto* SearchPrompt=SelectText(G,Kind(4),OverlayLocalized(G,TEXT("Search maps"),TEXT("Buscar mapas")),SelectText(G,Kind(2),
        OverlayLocalized(G,TEXT("Search by name or effect"),TEXT("Buscar por nome ou efeito")),OverlayLocalized(G,TEXT("Search strikers"),TEXT("Buscar personagens"))));
    G.Link(SearchPrompt,G.Pin(Hint,TEXT("InText")));E=G.Chain(E,Hint);
    auto* Warning=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
    G.Link(G.Get(TEXT("BotRangeStatusValue")),G.Pin(Warning,TEXT("A")));G.Lit(Warning,TEXT("B"),TEXT(""));
    E=Show(G,E,TEXT("BotRangeStatus"),G.Binary(TEXT("BooleanAND"),IsRange(G),Warning->GetReturnValuePin()));
    const auto Tip=[&](const TCHAR* WidgetName,const TCHAR* En,const TCHAR* Pt){
        auto* Set=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(WidgetName));
        G.Link(OverlayLocalized(G,En,Pt),G.Pin(Set,TEXT("InToolTipText"))); E=G.Chain(E,Set);
    };
    Tip(TEXT("EntryButton"),TEXT("Striker, level, team and awakenings"),TEXT("Personagem, nível, time e despertares"));
    Tip(TEXT("OverlayEdit"),TEXT("Pause to set up bots and the arena"),TEXT("Pausar para configurar bots e arena"));
    Tip(TEXT("OverlayDock"),TEXT("Move panel to the other side"),TEXT("Mover painel para o outro lado"));
    Tip(TEXT("OverlayBotBack"),TEXT("Back (Esc)"),TEXT("Voltar (Esc)"));
    Tip(TEXT("CloseButton"),TEXT("Close"),TEXT("Fechar"));
    Tip(TEXT("OverlayCooldowns"),TEXT("Reset my cooldowns"),TEXT("Reiniciar minhas recargas"));
    Tip(TEXT("OverlayEnergy"),TEXT("Fill my energy"),TEXT("Encher minha energia"));
    Tip(TEXT("OverlayCore"),TEXT("Respawn the Core"),TEXT("Recriar o Núcleo"));
    for(auto* Key:{TEXT("OverlayStart"),TEXT("OverlayStartFooter")})
        Tip(Key,TEXT("Start and save this setup for Retry."),TEXT("Iniciar e salvar este treino para repetir."));
    for(auto* Key:{TEXT("OverlayRetry"),TEXT("OverlayRetryFooter")})
        Tip(Key,TEXT("Restore the setup and bot rules from the last Start."),TEXT("Restaurar o treino e as regras dos bots do último início."));
    Tip(TEXT("StudioDetailsToggle"),TEXT("Edit this bot’s character, level, team or position"),TEXT("Editar personagem, nível, time ou posição deste bot"));
    auto* HasStatus=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
    G.Link(G.Get(TEXT("OverlayStatus")),G.Pin(HasStatus,TEXT("A"))); G.Lit(HasStatus,TEXT("B"),TEXT(""));
    auto* Detail=G.Branch(E,HasStatus->GetReturnValuePin());
    auto* WithText=G.Visible(Detail->GetThenPin(),G.Get(TEXT("OverlayStatusSize")),TEXT("HitTestInvisible"));
    auto* NoText=G.Visible(Detail->GetElsePin(),G.Get(TEXT("OverlayStatusSize")),TEXT("Collapsed"));
    auto* Refresh=G.Own(TEXT("OSPlus_RefreshLaunch"));
    G.Link(WithText,Refresh->GetExecPin());G.Link(NoText,Refresh->GetExecPin());E=Refresh->GetThenPin();
    auto* Status=G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanOR"),Bar,OnField),G.Binary(TEXT("BooleanOR"),G.Get(TEXT("OverlayPaused")),HasStatus->GetReturnValuePin()));
    E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshTraining")));
    E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshNavigation")));
    auto* Display=G.Branch(E,Ready);
    E=Display->GetThenPin();
    auto* Hidden=Display->GetElsePin();
    for(auto* Name:{TEXT("DockPractice"),TEXT("OverlayHUD"),TEXT("OverlayWarmup")})
    {
        E=G.Visible(E,G.Get(Name),TEXT("SelfHitTestInvisible"));
        Hidden=G.Visible(Hidden,G.Get(Name),TEXT("Collapsed"));
    }
    G.End(G.Visible(Hidden,G.Get(TEXT("StudioPhaseBadge")),TEXT("Collapsed")));
    auto* Badge=G.Branch(E,Status);
    G.End(G.Visible(Badge->GetThenPin(),G.Get(TEXT("StudioPhaseBadge")),TEXT("SelfHitTestInvisible")));
    G.End(G.Visible(Badge->GetElsePin(),G.Get(TEXT("StudioPhaseBadge")),TEXT("Collapsed")));
    return Check(G,Errors);
}
