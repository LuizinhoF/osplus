// Navigation is a session intent, not a second picker. Lua knows which
// subject opened a child page. The widget owns input and presentation.
namespace PracticeNav
{
const FLinearColor Gold(1,.69f,.11f);
const FLinearColor Edge(.056f,.119f,.18f);
const FLinearColor Ink(.005f,.011f,.034f,.91f);

UBorder* Surface(UWidgetTree* T,const TCHAR* Name,FMargin Inset,FLinearColor Fill=Ink)
{
    auto* B=Widget<UBorder>(T,Name);
    B->SetBrush(FSlateRoundedBoxBrush(Fill,7.f,Edge,1.f));
    B->SetPadding(Inset);
    B->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    return B;
}
void Rule(UWidgetTree* T,UVerticalBox* Panel,const TCHAR* Key,int32 At,FMargin Gap)
{
    auto* B=Widget<UBorder>(T,Key);
    B->SetBrushColor(Edge);B->SetPadding(FMargin(0,.75f));
    B->SetVisibility(ESlateVisibility::HitTestInvisible);
    CastChecked<UVerticalBoxSlot>(Panel->InsertChildAt(At,B))->SetPadding(Gap);
}
// Reuse the angled stripe from the title at a smaller scale. The caption
// owns its visibility, so a collapsed group leaves no independent marker.
void Section(UWidgetTree* T,UHorizontalBox* Row,UWidget* Caption,FLinearColor Tint,bool Fill)
{
    const FString Stem=Caption->GetName();
    auto* Text=CastChecked<UTextBlock>(Caption);
    Text->SetColorAndOpacity(Tint);
    Text->SetFont(Font(13,true));
    auto* Bar=Widget<UBorder>(T,*(Stem+TEXT("Accent")));
    Bar->SetPadding(FMargin(2,7));Bar->SetBrushColor(Tint);
    Bar->SetRenderShear(FVector2D(-14,0));Bar->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Mark=CastChecked<UHorizontalBoxSlot>(Row->InsertChildAt(0,Bar));
    Mark->SetVerticalAlignment(VAlign_Center);Mark->SetPadding(FMargin(2,0,7,0));
    auto* Name=CastChecked<UHorizontalBoxSlot>(Row->InsertChildAt(1,Caption));
    Name->SetVerticalAlignment(VAlign_Center);
    if(Fill)Name->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
}
void Heading(UWidgetTree* T,UVerticalBox* Panel,const TCHAR* Key,FLinearColor Tint,FMargin Gap)
{
    auto* LabelWidget=T->FindWidget(Key);
    const int32 At=Panel->GetChildIndex(LabelWidget);
    LabelWidget->RemoveFromParent();
    auto* Row=Widget<UHorizontalBox>(T,*(FString(Key)+TEXT("Band")));
    CastChecked<UVerticalBoxSlot>(Panel->InsertChildAt(At,Row))->SetPadding(Gap);
    Section(T,Row,LabelWidget,Tint,true);
}
void HeaderTree(UWidgetTree* T)
{
    auto* Header=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("Header")));
    auto* Back=CastChecked<UButton>(T->FindWidget(TEXT("OverlayBotBack")));
    Back->RemoveFromParent();
    auto* Slot=CastChecked<UHorizontalBoxSlot>(Header->InsertChildAt(
        Header->GetChildIndex(T->FindWidget(TEXT("CloseButton"))),Back));
    Slot->SetPadding(FMargin(8,0,5,0));
    CastChecked<UButtonSlot>(Back->GetContentSlot())->SetPadding(FMargin(15,0));
    Back->SetVisibility(ESlateVisibility::Collapsed);
    // The move control depicts a pane inside a viewport. It never points
    // toward a previous screen, even when the window is docked on the right.
    for(auto* N:{TEXT("DockRightMark"),TEXT("DockOverlayDockMark")})
        T->FindWidget(N)->SetVisibility(ESlateVisibility::Collapsed);
    auto* Dock=CastChecked<UButton>(T->FindWidget(TEXT("OverlayDock")));
    auto Style=Dock->WidgetStyle;
    Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor::Transparent,6.f));
    Dock->SetStyle(Style);
    auto* Row=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("DockOverlayDockBody")));
    auto* Icon=Widget<UBorder>(T,TEXT("StudioPanelIcon"));
    Icon->SetBrush(FSlateRoundedBoxBrush(Training::Navy,3.f,Training::Snow,1.f));
    Icon->SetPadding(FMargin(3));
    auto* IconSlot=CastChecked<UHorizontalBoxSlot>(Row->InsertChildAt(0,Icon));
    IconSlot->SetVerticalAlignment(VAlign_Center);IconSlot->SetPadding({0,0,6,0});
    auto* Panes=Widget<UHorizontalBox>(T,TEXT("StudioPanelPanes"));
    Icon->AddChild(Panes);
    for(auto* Name:{TEXT("StudioPanelLeft"),TEXT("StudioPanelRight")})
    {
        auto* Pane=Widget<UBorder>(T,Name);
        Pane->SetBrushColor(Training::Mint);Pane->SetPadding(FMargin(3,5));
        Panes->AddChildToHorizontalBox(Pane);
    }
    auto* Text=CastChecked<UTextBlock>(T->FindWidget(TEXT("OverlayDockLabel")));
    Text->SetVisibility(ESlateVisibility::HitTestInvisible);
    Text->SetColorAndOpacity(Training::Snow);Text->SetFont(Font(11));
    auto* Title=T->FindWidget(TEXT("Title"));
    const int32 TitleIndex=Header->GetChildIndex(Title);
    Title->RemoveFromParent();
    auto* Fit=Widget<UScaleBox>(T,TEXT("StudioTitleFit"));
    Fit->SetStretch(EStretch::ScaleToFit);Fit->SetStretchDirection(EStretchDirection::DownOnly);
    auto* TitleSlot=CastChecked<UHorizontalBoxSlot>(Header->InsertChildAt(TitleIndex,Fit));
    TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));TitleSlot->SetPadding({0,0,5,0});
    auto* Inner=CastChecked<UScaleBoxSlot>(Fit->AddChild(Title));
    Inner->SetHorizontalAlignment(HAlign_Left);Inner->SetVerticalAlignment(VAlign_Center);
    auto* Body=CastChecked<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));
    Rule(T,Body,TEXT("StudioTitleRule"),Body->GetChildIndex(Header)+1,{0,4,0,8});
    Rule(T,CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioFooterBody"))),
        TEXT("StudioCheckpointRule"),0,{0,0,0,8});
}
void SetupTree(UWidgetTree* T)
{
    auto* Roster=CastChecked<USizeBox>(T->FindWidget(TEXT("OverlayRosterSize")));
    Roster->SetWidthOverride(660);
    CastChecked<UHorizontalBoxSlot>(Roster->Slot)->SetPadding(FMargin(0));
    auto* Setup=CastChecked<UVerticalBox>(T->FindWidget(TEXT("SetupPanel")));
    auto* Top=Widget<UHorizontalBox>(T,TEXT("StudioSetupTools"));
    Setup->InsertChildAt(0,Top);
    auto* Field=Surface(T,TEXT("StudioFieldSurface"),{11,8,11,10});
    Top->AddChildToHorizontalBox(Field)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Library=Surface(T,TEXT("StudioLibrarySurface"),{11,8,11,10});
    auto* Shelf=Top->AddChildToHorizontalBox(Library);
    Shelf->SetPadding({8,0,0,0});
    auto* Contents=Widget<UVerticalBox>(T,TEXT("StudioShortcuts"));
    Library->AddChild(Contents);
    auto* CaptionRow=Widget<UHorizontalBox>(T,TEXT("StudioLibraryHeading"));
    Contents->AddChildToVerticalBox(CaptionRow)->SetPadding({0,0,0,5});
    Section(T,CaptionRow,Label(T,TEXT("StudioLibraryCaption"),TEXT("LIBRARY"),13),Training::Snow,true);
    // Align both section captions and the map and library actions below
    // them even when the Overtime toggle is absent for a guest.
    auto* Shortcuts=Widget<UHorizontalBox>(T,TEXT("StudioLibraryLinks"));
    Contents->AddChildToVerticalBox(Shortcuts)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    for(auto* Key:{TEXT("OverlayBrowse"),TEXT("OverlayHomePresets")})
    {
        auto* B=CastChecked<UButton>(T->FindWidget(Key));
        B->RemoveFromParent();
        Training::Put(Shortcuts,B,false,Shortcuts->GetChildrenCount()?6.f:0.f)->SetVerticalAlignment(VAlign_Fill);
    }
    auto* Conditions=Widget<UVerticalBox>(T,TEXT("StudioFieldSettings"));
    Field->AddChild(Conditions);
    auto* FieldHeading=Widget<UHorizontalBox>(T,TEXT("StudioFieldHeading"));
    Conditions->AddChildToVerticalBox(FieldHeading)->SetPadding({0,0,0,5});
    Section(T,FieldHeading,Label(T,TEXT("StudioFieldCaption"),TEXT("FIELD"),13),Gold,true);
    for(auto* Heading:{CaptionRow,FieldHeading})
    {
        auto* Strut=Widget<USizeBox>(T,*(Heading->GetName()+TEXT("Height")));
        Strut->SetHeightOverride(34);
        Strut->SetVisibility(ESlateVisibility::HitTestInvisible);
        Training::Put(Heading,Strut);
    }
    auto* Map=T->FindWidget(TEXT("OverlayField"));Map->RemoveFromParent();
    Conditions->AddChildToVerticalBox(Map)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Switches=T->FindWidget(TEXT("OverlayConditions"));Switches->RemoveFromParent();
    Training::Put(FieldHeading,Switches,false,5);
    auto* Overtime=CastChecked<UHorizontalBoxSlot>(T->FindWidget(TEXT("SetupOvertime"))->Slot);
    Overtime->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
    Overtime->SetPadding(FMargin(0));
    for(auto* Key:{TEXT("SetupOvertime"),TEXT("StudioPlaceCore")})
    {
        auto* B=CastChecked<UButton>(T->FindWidget(Key));
        CastChecked<UHorizontalBoxSlot>(B->Slot)->SetVerticalAlignment(VAlign_Fill);
        auto Style=B->WidgetStyle;
        Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.025f,.049f,.085f),5.f,Edge,1.f));
        Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.02f,.11f,.16f),5.f,Training::Mint,1.f));
        B->SetStyle(Style);
    }
    auto* Spawn=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("SetupSpawnActions")));
    auto* Caption=T->FindWidget(TEXT("OverlayRosterHeading"));Caption->RemoveFromParent();
    Section(T,Spawn,Caption,Training::Mint,true);
    auto* List=CastChecked<USizeBox>(T->FindWidget(TEXT("SetupListSize")));
    List->SetMaxDesiredHeight(380);
    auto* Controls=T->FindWidget(TEXT("SetupSpawnControls"));
    auto* Lineup=Surface(T,TEXT("StudioLineupSurface"),{11,9,11,8},FLinearColor(.011f,.032f,.062f));
    auto* Fill=CastChecked<UVerticalBoxSlot>(Setup->InsertChildAt(Setup->GetChildIndex(Controls),Lineup));
    Fill->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Fill->SetPadding({0,8,0,0});
    auto* Group=Widget<UVerticalBox>(T,TEXT("StudioTeamSettings"));
    Lineup->AddChild(Group);
    Controls->RemoveFromParent();List->RemoveFromParent();
    Group->AddChildToVerticalBox(Controls)->SetPadding({0,0,0,5});
    Group->AddChildToVerticalBox(List)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
}
void BotTree(UWidgetTree* T)
{
    // Creation and selection stay together. Neither consumes the space
    // reserved for Back nor scrolls off with a long sequence.
    auto* Tools=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioNavGroup")));
    Tools->RemoveFromParent();
    auto* Editor=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioInspector")));
    Editor->InsertChildAt(0,Tools);
    Section(T,Tools,Label(T,TEXT("StudioLineupCaption"),TEXT("LINEUP"),13),Training::Mint,true);
    auto* Board=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioBoard")));
    auto* Plan=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioPlan")));
    auto* Actions=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioActions")));
    auto* Trigger=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioTrigger")));
    auto* Reaction=CastChecked<UVerticalBox>(T->FindWidget(TEXT("OverlayReaction")));
    Heading(T,Reaction,TEXT("OverlayDelayName"),Gold,{0,0,0,2});
    Rule(T,Reaction,TEXT("StudioReactionRule"),0,{0,5,0,10});
    Heading(T,Plan,TEXT("StudioWho"),Training::Mint,{0,2,0,7});
    Heading(T,Trigger,TEXT("OverlayTriggerHeading"),Gold,{0,0,0,6});
    Rule(T,Trigger,TEXT("StudioTriggerRule"),0,{0,5,0,10});
    for(auto* Column:{Plan,Actions})
    {
        const bool IsPlan=Column==Plan;
        Column->RemoveFromParent();
        auto* B=Surface(T,IsPlan?TEXT("StudioPlanSurface"):TEXT("StudioActionsSurface"),
            FMargin(10,9,8,7),IsPlan?FLinearColor(.011f,.032f,.062f):Ink);
        auto* Slot=Board->AddChildToHorizontalBox(B);
        auto Share=FSlateChildSize(ESlateSizeRule::Fill);
        Share.Value=IsPlan?.414f:.586f;Slot->SetSize(Share);
        Slot->SetPadding(IsPlan?FMargin(0,0,4,0):FMargin(4,0,0,0));
        B->AddChild(Column);
    }
    auto* Step=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioStepEditor")));
    auto* Inset=Surface(T,TEXT("StudioStepSurface"),{5,4,5,4},FLinearColor(.011f,.051f,.074f));
    auto* Fields=Widget<UVerticalBox>(T,TEXT("StudioStepGroup"));
    Inset->AddChild(Fields);
    while(Step->GetChildrenCount())
    {
        auto* Child=Step->GetChildAt(0);
        const FMargin Gap=CastChecked<UVerticalBoxSlot>(Child->Slot)->GetPadding();
        Child->RemoveFromParent();
        Fields->AddChildToVerticalBox(Child)->SetPadding(Gap);
    }
    Step->AddChildToVerticalBox(Inset);
}
void Tree(UWidgetBlueprint* P)
{
    EnsureState(P,TEXT("OverlayCanBack"),Bool());
    EnsureState(P,TEXT("OverlayBackKind"),Byte());
    if(!FindGraph(P,TEXT("OSPlus_SetBackAvailable")))
        Declare(P,TEXT("OSPlus_SetBackAvailable"),{{TEXT("Available"),Bool()}});
    for(auto* Key:{TEXT("OSPlus_RefreshNavigation"),TEXT("OSPlus_ResetNavigation")})
        if(!FindGraph(P,Key))Declare(P,Key,{});
    auto* T=P->WidgetTree.Get();
    if(T->FindWidget(TEXT("StudioTitleFit")))return;
    HeaderTree(T);
    SetupTree(T);
    BotTree(T);
}

// Keep the tab text, icon and selected line inside a single hit target.
// The line is always allocated, so a tab change cannot shift the contents.
void SetupTabs(UWidgetTree* T)
{
    auto* Strip=Cast<UHorizontalBox>(T->FindWidget(TEXT("StudioTabs")));
    if(!Strip)
    {
        Strip=Widget<UHorizontalBox>(T,TEXT("StudioTabs"));
        auto* Body=CastChecked<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));
        auto* Separator=T->FindWidget(TEXT("StudioTitleRule"));
        auto* Slot=CastChecked<UVerticalBoxSlot>(Body->InsertChildAt(Body->GetChildIndex(Separator),Strip));
        Slot->SetPadding({0,6,0,0});
        Strip->SetVisibility(ESlateVisibility::Collapsed);
        auto* Atlas=CastChecked<UTexture2D>(CastChecked<UImage>(T->FindWidget(TEXT("DockOverlayEditMark")))->Brush.GetResourceObject());
        for(const auto& Tab:Tabs)
        {
            const FString Key(Tab.Key);
            auto* B=Widget<UButton>(T,Tab.Key);
            Training::Put(Strip,B,true)->SetVerticalAlignment(VAlign_Fill);
            auto* Column=Widget<UVerticalBox>(T,*(Key+TEXT("Body")));
            Column->SetVisibility(ESlateVisibility::HitTestInvisible);
            auto* Outer=CastChecked<UButtonSlot>(B->AddChild(Column));
            Outer->SetPadding(FMargin(0));
            Outer->SetHorizontalAlignment(HAlign_Fill);
            auto* Row=Widget<UHorizontalBox>(T,*(Key+TEXT("Face")));
            auto* Center=Column->AddChildToVerticalBox(Row);
            Center->SetHorizontalAlignment(HAlign_Center);
            Center->SetPadding({2,8,2,7});
            if(Tab.Mark>=0)
                Training::Put(Row,Training::Art(T,Atlas,Key+TEXT("Mark"),Tab.Mark,19,FLinearColor::White));
            else
            {
                // Two outlined pages. No extra game texture or font glyph.
                for(const TCHAR* Side:{TEXT("Left"),TEXT("Right")})
                {
                    auto* Leaf=Widget<UBorder>(T,*(Key+Side));
                    Leaf->SetBrush(FSlateRoundedBoxBrush(FLinearColor::Transparent,1.8f,FLinearColor::White,1.6f));
                    Leaf->SetPadding({4.5f,6.5f});
                    Training::Put(Row,Leaf);
                }
            }
            Training::Put(Row,Label(T,*(Key+TEXT("Label")),Tab.En,13),false,7);
            auto* Underline=Widget<UBorder>(T,*(Key+TEXT("Line")));
            Underline->SetPadding({0,1.25f});
            Column->AddChildToVerticalBox(Underline);
        }
    }
    // Older migrations reapply a global Studio style on every authoring run.
    for(const auto& Tab:Tabs)
    {
        auto* B=CastChecked<UButton>(T->FindWidget(Tab.Key));
        B->IsFocusable=false;
        auto Style=B->WidgetStyle;
        Style.SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
        Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.56f,.56f,.56f),0.f));
        Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor::White,0.f));
        Style.SetPressed(FSlateRoundedBoxBrush(FLinearColor(.84f,.84f,.84f),0.f));
        Style.SetDisabled(Style.Normal);
        B->SetStyle(Style);
    }
}

void FinalizeShell(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    SetupTabs(T);
    auto* Shell=CastChecked<UBorder>(T->FindWidget(TEXT("Popover")));
    Shell->SetBrush(FSlateRoundedBoxBrush(FLinearColor(.007f,.016f,.041f,.986f),10.f,
        FLinearColor(.102f,.181f,.304f),1.4f));
    Shell->SetPadding({14,10,14,12});
    CastChecked<UVerticalBoxSlot>(T->FindWidget(TEXT("StudioTitleRule"))->Slot)->SetPadding({0,1,0,8});
    auto* Header=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("Header")));
    auto* Back=CastChecked<UButton>(T->FindWidget(TEXT("OverlayBotBack")));
    Header->ShiftChild(0,Back);
    CastChecked<UHorizontalBoxSlot>(Back->Slot)->SetPadding({0,0,9,0});
    auto* Save=CastChecked<UButton>(T->FindWidget(TEXT("StudioSetupSave")));
    auto* Dock=T->FindWidget(TEXT("OverlayDock"));
    if(Save->GetParent()!=Header)
    {
        Save->RemoveFromParent();
        auto* SaveSlot=CastChecked<UHorizontalBoxSlot>(Header->InsertChildAt(Header->GetChildIndex(Dock),Save));
        SaveSlot->SetVerticalAlignment(VAlign_Fill);
        SaveSlot->SetPadding({6,0,8,0});
    }
    // Dock and close share the same footprint, with localized hover text.
    T->FindWidget(TEXT("OverlayDockLabel"))->SetVisibility(ESlateVisibility::Collapsed);
    CastChecked<UHorizontalBoxSlot>(T->FindWidget(TEXT("StudioPanelIcon"))->Slot)->SetPadding(FMargin(0));
    CastChecked<USizeBox>(T->FindWidget(TEXT("DockOverlayDockBox")))->SetWidthOverride(38);
    for(auto* Key:{TEXT("OverlayDock"),TEXT("CloseButton"),TEXT("OverlayBotBack")})
    {
        auto* Control=CastChecked<UButton>(T->FindWidget(Key));
        auto Style=Control->WidgetStyle;
        Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor::Transparent,6.f));
        Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.023f,.086f,.135f),6.f,Edge,1.f));
        Control->SetStyle(Style);
    }

    // The left half restores the checkpoint. The attached right half only
    // changes what happens afterwards. Start stays the final primary action.
    auto* Actions=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioFooterActions")));
    for(auto* Key:{TEXT("OverlayRetryFooter"),TEXT("StudioRetryMode"),TEXT("OverlayStartFooter")})
    {
        auto* Command=CastChecked<UButton>(T->FindWidget(Key));
        Command->RemoveFromParent();
        const bool Start=Command->GetFName()==TEXT("OverlayStartFooter");
        Training::Put(Actions,Command,false,Start?12.f:0.f)->SetVerticalAlignment(VAlign_Fill);
        if(Start)continue;
        const bool Retry=Command->GetFName()==TEXT("OverlayRetryFooter");
        const auto Corners=Retry?FVector4(7,0,0,7):FVector4(0,7,7,0);
        auto Style=Command->WidgetStyle;
        Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.012f,.032f,.07f),Corners,Edge,1.f));
        Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.022f,.107f,.153f),Corners,Training::Mint,1.f));
        Style.SetPressed(FSlateRoundedBoxBrush(FLinearColor(.025f,.155f,.178f),Corners));
        Style.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(.019f,.037f,.067f,.86f),Corners));
        Command->SetStyle(Style);
    }
    CastChecked<USizeBox>(T->FindWidget(TEXT("DockOverlayStartFooterBox")))->SetWidthOverride(122);
    CastChecked<USizeBox>(T->FindWidget(TEXT("DockOverlayRetryFooterBox")))->SetWidthOverride(118);
    auto* Mode=CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioRetryModeLabel")));
    Mode->SetMinDesiredWidth(48);
    if(!T->FindWidget(TEXT("StudioRetryChevron")))
    {
        auto* Atlas=CastChecked<UTexture2D>(CastChecked<UImage>(T->FindWidget(TEXT("DockOverlayEditMark")))->Brush.GetResourceObject());
        Training::Put(CastChecked<UHorizontalBox>(Mode->GetParent()),
            Training::Art(T,Atlas,TEXT("StudioRetryChevron"),14,14,Training::Mint),false,5);
    }
}

UEdGraphPin* RefreshTabs(Graph& G,UEdGraphPin* E)
{
    auto* ShowTabs=HasTabs(G);
    E=Show(G,E,TEXT("StudioTabs"),ShowTabs);
    auto* Idle=G.Binary(TEXT("BooleanAND"),OverlayIdle(G),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioRetryConfirm"))));
    E=G.Enabled(E,G.Get(TEXT("StudioTabs")),Idle);
    auto* Title=G.Call(UTextBlock::StaticClass(),TEXT("GetText"),G.Get(TEXT("Title")));
    E=G.SetText(E,TEXT("Title"),SelectText(G,ShowTabs,OverlayLocalized(G,TEXT("Practice setup"),TEXT("Configurar treino")),
        Title->GetReturnValuePin()));
    for(const auto& Tab:Tabs)
    {
        const FString Key(Tab.Key);
        E=G.SetText(E,*(Key+TEXT("Label")),OverlayLocalized(G,Tab.En,Tab.Pt));
        auto* Here=G.IsKind(G.Get(TEXT("ActiveKind")),Tab.Kind);
        auto Color=[&](const TCHAR* Picked,const TCHAR* Rest){
            auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectColor"));
            G.Lit(Select,TEXT("A"),Picked);G.Lit(Select,TEXT("B"),Rest);
            G.Link(Here,G.Pin(Select,TEXT("bPickA")));
            return Select->GetReturnValuePin();
        };
        auto* Fill=G.Call(UButton::StaticClass(),TEXT("SetBackgroundColor"),G.Get(Tab.Key));
        G.Link(Color(TEXT("(R=.021,G=.102,B=.144,A=1)"),TEXT("(R=.009,G=.023,B=.054,A=1)")),G.Pin(Fill,TEXT("InBackgroundColor")));
        E=G.Chain(E,Fill);
        auto* InkColor=G.Call(UButton::StaticClass(),TEXT("SetColorAndOpacity"),G.Get(Tab.Key));
        G.Link(Color(TEXT("(R=.096,G=.86,B=.77,A=1)"),TEXT("(R=.5,G=.635,B=.765,A=1)")),G.Pin(InkColor,TEXT("InColorAndOpacity")));
        E=G.Chain(E,InkColor);
        auto* Line=G.Call(UBorder::StaticClass(),TEXT("SetBrushColor"),G.Get(*(Key+TEXT("Line"))));
        G.Link(Color(TEXT("(R=1,G=1,B=1,A=1)"),TEXT("(R=0,G=0,B=0,A=0)")),G.Pin(Line,TEXT("InBrushColor")));
        E=G.Chain(E,Line);
    }
    return E;
}

// Page only over the visible setup list. In a detail view Slate keeps its
// normal ScrollBox behavior. One pending intent bounds fast wheel events.
bool LibraryWheel(UWidgetBlueprint* P,FString& Errors)
{
    Graph G(P,InspectorOverride(P,TEXT("OnMouseWheel")));
    G.Link(G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled"))->GetReturnValuePin(),
        G.Pin(G.Result,UEdGraphSchema_K2::PN_ReturnValue));
    auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));
    E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),8));
    E=G.Guard(E,G.Get(TEXT("OverlayBrowsing")));
    E=G.Guard(E,G.Get(TEXT("OverlayHost")));
    E=G.Guard(E,OverlayIdle(G));
    auto* Hit=G.Call(USlateBlueprintLibrary::StaticClass(),TEXT("IsUnderLocation"));
    auto* List=G.Call(UWidget::StaticClass(),TEXT("GetCachedGeometry"),G.Get(TEXT("OverlayBrowseRack")));
    G.Link(List->GetReturnValuePin(),G.Pin(Hit,TEXT("Geometry")));
    G.Link(SequenceDrag::Pointer(G,TEXT("MouseEvent")),G.Pin(Hit,TEXT("AbsoluteCoordinate")));
    E=G.Guard(E,Hit->GetReturnValuePin());
    auto* Delta=G.Call(UKismetInputLibrary::StaticClass(),TEXT("PointerEvent_GetWheelDelta"));
    G.Link(G.In(TEXT("MouseEvent")),G.Pin(Delta,TEXT("Input")));
    for(bool Forward:{false,true})
    {
        auto* Towards=G.Binary(Forward?TEXT("Less_DoubleDouble"):TEXT("Greater_DoubleDouble"),
            Delta->GetReturnValuePin(),InspectorInteger(G,0));
        auto* Allowed=G.Get(Forward?TEXT("OverlayLibraryCanNext"):TEXT("OverlayLibraryCanPrev"));
        auto* Page=G.Branch(E,G.Binary(TEXT("BooleanAND"),Allowed,Towards));
        auto* Send=G.Own(TEXT("OSPlus_OverlayRequest"));
        G.Lit(Send,TEXT("Action"),Forward?TEXT("17"):TEXT("16"));
        SequenceDrag::Accept(G,G.Chain(Page->GetThenPin(),Send),
            G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin());
        E=Page->GetElsePin();
    }
    G.End(E);
    return Check(G,Errors);
}
bool Escape(UWidgetBlueprint* P,FString& Errors)
{
    auto* Preview=FindGraph(P,TEXT("OnPreviewKeyDown"));
    for(const auto& Node:Preview->Nodes)
        if(auto* Call=Cast<UK2Node_CallFunction>(Node.Get()))
            if(Call->FunctionReference.GetMemberName()==TEXT("OSPlus_OverlayRequest"))return true;
    Graph G(P,Preview);
    auto* Start=G.Start();auto Links=Start->LinkedTo;Start->BreakAllPinLinks();
    auto* Key=G.Call(UKismetInputLibrary::StaticClass(),TEXT("GetKey"));
    G.Link(G.In(TEXT("InKeyEvent")),G.Pin(Key,TEXT("Input")));
    auto* Eq=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));
    G.Link(Key->GetReturnValuePin(),G.Pin(Eq,TEXT("A")));
    G.Lit(Eq,TEXT("B"),*EKeys::Escape.ToString());
    auto* Repeat=G.Call(UKismetInputLibrary::StaticClass(),TEXT("InputEvent_IsRepeat"));
    G.Link(G.In(TEXT("InKeyEvent")),G.Pin(Repeat,TEXT("Input")));
    auto* Placing=G.Get(TEXT("BotPlacing"));
    auto* Open=G.Get(TEXT("IsOpen"));
    auto* Active=G.Binary(TEXT("BooleanOR"),Placing,Open);
    auto* Routed=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayCanBack")),G.Unary(TEXT("Not_PreBool"),Placing));
    auto* Intercept=G.Binary(TEXT("BooleanAND"),G.Binary(TEXT("BooleanAND"),Active,Eq->GetReturnValuePin()),
        G.Binary(TEXT("BooleanOR"),Routed,Repeat->GetReturnValuePin()));
    // Preview routes paging even from the search field. Leave ordinary
    // scrolling and detail views alone, including held keys at page changes.
    auto* Browse=G.Binary(TEXT("BooleanAND"),Open,G.IsKind(G.Get(TEXT("ActiveKind")),8));
    Browse=G.Binary(TEXT("BooleanAND"),Browse,G.Get(TEXT("OverlayBrowsing")));
    Browse=G.Binary(TEXT("BooleanAND"),Browse,G.Get(TEXT("OverlayHost")));
    Browse=G.Binary(TEXT("BooleanAND"),Browse,G.Unary(TEXT("Not_PreBool"),Repeat->GetReturnValuePin()));
    Browse=G.Binary(TEXT("BooleanAND"),Browse,OverlayIdle(G));
    for(bool Forward:{false,true})
    {
        auto* PageKey=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));
        G.Link(Key->GetReturnValuePin(),G.Pin(PageKey,TEXT("A")));
        G.Lit(PageKey,TEXT("B"),*(Forward?EKeys::PageDown:EKeys::PageUp).ToString());
        auto* CanPage=G.Binary(TEXT("BooleanAND"),Browse,G.Get(Forward?TEXT("OverlayLibraryCanNext"):TEXT("OverlayLibraryCanPrev")));
        auto* Page=G.Branch(Start,G.Binary(TEXT("BooleanAND"),CanPage,PageKey->GetReturnValuePin()));
        auto* Send=G.Own(TEXT("OSPlus_OverlayRequest"));
        G.Lit(Send,TEXT("Action"),Forward?TEXT("17"):TEXT("16"));
        SequenceDrag::Accept(G,G.Chain(Page->GetThenPin(),Send),G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin());
        Start=Page->GetElsePin();
    }
    auto* Esc=G.Branch(Start,Intercept);
    // Keep the existing placement cancellation, root close and unhandled cases.
    for(auto* Link:Links)G.Link(Esc->GetElsePin(),Link);
    auto* Held=G.Branch(Esc->GetThenPin(),Repeat->GetReturnValuePin());
    auto Handled=[&](UEdGraphPin* E){
        SequenceDrag::Accept(G,E,G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin());
    };
    Handled(Held->GetThenPin());
    auto* Back=G.Own(TEXT("OSPlus_OverlayRequest"));
    G.Lit(Back,TEXT("Action"),TEXT("28"));
    Handled(G.Chain(Held->GetElsePin(),Back));
    return Check(G,Errors);
}
bool GuardPendingReturn(UWidgetBlueprint* P,const TCHAR* Name,FString& Errors)
{
    auto* Fn=FindGraph(P,Name);
    for(const auto& Node:Fn->Nodes)
        if(auto* V=Cast<UK2Node_VariableGet>(Node.Get()))
            if(V->GetVarName()==TEXT("OverlayPendingAction"))return true;
    Graph G(P,Fn);
    auto* Start=G.Start();auto Links=Start->LinkedTo;Start->BreakAllPinLinks();
    auto* E=G.Guard(Start,G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("OverlayPendingAction")),28)));
    for(auto* Link:Links)G.Link(E,Link);
    return Check(G,Errors);
}
bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetBackAvailable")));
        auto* E=G.Set(G.Start(),TEXT("OverlayCanBack"),G.In(TEXT("Available")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshNavigation"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_ResetNavigation")));
        auto* E=G.Set(G.Start(),TEXT("OverlayCanBack"),nullptr,TEXT("false"));
        E=G.Set(E,TEXT("OverlayBackKind"),nullptr,TEXT("0"));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshNavigation"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshNavigation")));
        auto* Can=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),G.Get(TEXT("OverlayCanBack")));
        auto* E=Show(G,G.Start(),TEXT("OverlayBotBack"),Can);
        E=G.Enabled(E,G.Get(TEXT("OverlayBotBack")),G.Binary(TEXT("BooleanAND"),Can,OverlayIdle(G)));
        E=G.SetText(E,TEXT("OverlayBotBackLabel"),OverlayLocalized(G,TEXT("Back"),TEXT("Voltar")));
        E=OverlayText(G,E,TEXT("StudioFieldCaption"),TEXT("ARENA"));
        E=G.SetText(E,TEXT("StudioLineupCaption"),OverlayLocalized(G,TEXT("LINEUP"),TEXT("ESCALAÇÃO")));
        E=G.SetText(E,TEXT("StudioLibraryCaption"),OverlayLocalized(G,TEXT("LIBRARY"),TEXT("BIBLIOTECA")));
        E=Show(G,E,TEXT("StudioSetupTools"),G.Get(TEXT("OverlayHost")));
        for(auto* Key:{TEXT("StudioArena"),TEXT("OverlayArena"),TEXT("OverlayToBots"),TEXT("OverlayPresets")})
            E=G.Visible(E,G.Get(Key),TEXT("Collapsed"));
        E=RefreshTabs(G,E);
        // Hidden retains each half's width. The highlighted pane is the
        // current dock, and the written action stays put when it changes.
        auto* OnLeft=G.Get(TEXT("OverlayDockLeft"));
        auto* Side=G.Branch(E,OnLeft);
        auto Docked=[&](UEdGraphPin* Branch,const TCHAR* Current,const TCHAR* Other){
            auto* First=G.Visible(Branch,G.Get(Current),TEXT("HitTestInvisible"));
            G.End(G.Visible(First,G.Get(Other),TEXT("Hidden")));
        };
        Docked(Side->GetThenPin(),TEXT("StudioPanelLeft"),TEXT("StudioPanelRight"));
        Docked(Side->GetElsePin(),TEXT("StudioPanelRight"),TEXT("StudioPanelLeft"));
        if(!Check(G,Errors))return false;
    }
    for(auto* Name:{TEXT("OSPlus_RequestOpen"),TEXT("OSPlus_Navigate"),TEXT("OSPlus_RequestItem")})
        if(!GuardPendingReturn(P,Name,Errors))return false;
    return LibraryWheel(P,Errors)&&Escape(P,Errors)&&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ResetNavigation"),Errors);
}
}
