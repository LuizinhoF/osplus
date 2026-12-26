// Training starts on the pitch. Browsing a drill is local. The existing
// revisioned overlay intent owns the actual pause, setup and bot creation.
namespace Training
{
struct FDrill
{
    const TCHAR* ID;
    int32 Mark;
    FLinearColor Tint;
    const TCHAR* Title;
    const TCHAR* TitlePt;
    const TCHAR* Description;
    const TCHAR* DescriptionPt;
};

const FDrill Cards[]={
    { TEXT("OverlayRally"), 8, {.05f,1,.86f}, TEXT("Strike rally"), TEXT("Troca de golpes"),
      TEXT("Keep the rally going. The bot returns each pass when ready."), TEXT("Mantenha a troca. O bot rebate na sua direção sempre que puder.") },
    { TEXT("OverlayDefend"), 6, {1,.68f,.09f}, TEXT("Read the angle"), TEXT("Leia o ângulo"),
      TEXT("Cover both sides. The bot varies its return angle after 125 ms."), TEXT("Defenda os dois lados. O bot varia o ângulo da devolução após 125 ms.") },
    { TEXT("OverlayRead"), 7, {1,.25f,.52f}, TEXT("Dodge a Primary"), TEXT("Esquiva"),
      TEXT("Strike to cue a Primary 500 ms later."), TEXT("Use Golpe. A Primária vem 500 ms depois.") }
};

const FLinearColor Navy(.006f,.014f,.052f), Snow(.69f,.85f,1), Mint(.04f,.99f,.86f);
UHorizontalBoxSlot* Put(UHorizontalBox* Box,UWidget* Child,bool Fill=false,float Gap=0)
{
    auto* S=Box->AddChildToHorizontalBox(Child);
    S->SetVerticalAlignment(VAlign_Center);
    if(Fill)S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    S->SetPadding(FMargin(Gap,0,0,0));
    return S;
}

UImage* Art(UWidgetTree* T, UTexture2D* Atlas,const FString& Key,int32 Id,float Extent,FLinearColor Tint)
{
    auto* Pic=Widget<UImage>(T,*Key);
    Pic->SetBrush(PracticeMarkBrush(Atlas,Id,Extent,Tint));
    Pic->SetVisibility(ESlateVisibility::HitTestInvisible);
    return Pic;
}

UHorizontalBox* Face(UWidgetTree* T,UButton* ButtonWidget,FLinearColor Tint,bool Solid,FMargin Padding)
{
    const FString Key=ButtonWidget->GetName()+TEXT("Face");
    auto Visual=ButtonWidget->WidgetStyle;
    Visual.SetNormal(FSlateRoundedBoxBrush(Solid?Tint:Tint*.046f+Navy,8.f,Solid?FLinearColor::White:Tint*.36f,1.f));
    Visual.SetHovered(FSlateRoundedBoxBrush(Solid?Tint*.59f+FLinearColor(.4f,.4f,.4f):Tint*.14f+Navy,8.f,Tint,2.f));
    Visual.SetPressed(FSlateRoundedBoxBrush(Solid?Tint*.78f:Tint*.22f+Navy,8.f));
    Visual.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(.046f,.069f,.105f),8.f));
    Visual.SetNormalPadding(FMargin(0)); Visual.SetPressedPadding(FMargin(0,1,0,0));
    ButtonWidget->SetStyle(Visual);
    ButtonWidget->SetBackgroundColor(FLinearColor::White);
    ButtonWidget->IsFocusable=false;
    auto* Row=Widget<UHorizontalBox>(T,*Key);
    Row->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Slot=CastChecked<UButtonSlot>(ButtonWidget->AddChild(Row));
    Slot->SetHorizontalAlignment(HAlign_Fill);
    Slot->SetVerticalAlignment(VAlign_Center);
    Slot->SetPadding(Padding);
    return Row;
}

void Shortcut(UWidgetTree* T,UTexture2D* Atlas,UButton* B)
{
    const FString Key=B->GetName();
    auto* Caption=CastChecked<UTextBlock>(B->GetContent());
    Caption->RemoveFromParent();
    Caption->SetFont(Font(15,true));
    Caption->SetColorAndOpacity(Navy);
    auto* Row=Face(T,B,Mint,true,FMargin(14,10));
    Put(Row,Art(T,Atlas,Key+TEXT("Symbol"),8,28,Navy));
    Put(Row,Caption,true,6);
}

// Take appearance only. Keep input, enabled state and callbacks on our own
// button. Neither the templates nor any of their children are reparented.
bool EntryStyle(UWidgetBlueprint* H,bool Picker,FString& Errors)
{
    Graph G(H,Reset(H,Picker?TEXT("OSPlus_SetModeStyle"):TEXT("OSPlus_SetLobbyStyle")));
    auto* Template=G.In(TEXT("StyleSource"));
    auto* Caption=G.In(TEXT("CaptionSource"));
    auto* E=G.Guard(G.Guard(G.Start(),G.Valid(Template)),G.Valid(Caption));
    auto* Entry=G.Get(TEXT("HomeTraining"));
    auto* LabelWidget=G.Get(TEXT("HomeTrainingLabel"));
    auto* Set=G.Call(UButton::StaticClass(),TEXT("SetStyle"),Entry);
    auto* Fields=OverlayFields(G,FButtonStyle::StaticStruct(),{TEXT("Normal"),TEXT("Hovered"),TEXT("Pressed"),TEXT("Disabled")});
    G.Link(E,G.Pin(Fields,UEdGraphSchema_K2::PN_Execute));
    G.Link(G.Get(TEXT("WidgetStyle"),UButton::StaticClass(),Entry),G.Pin(Fields,TEXT("StructRef")));
    if(Picker)
    {
        // Copy unselected role brushes. Never inherit a role or its bindings.
        auto* Role=G.Get(TEXT("WidgetStyle"),UCheckBox::StaticClass(),Template);
        auto Brush=[&](const TCHAR* To,const TCHAR* From)
        {
            G.Link(OverlayField(G,FCheckBoxStyle::StaticStruct(),Role,From),G.Pin(Fields,To));
        };
        Brush(TEXT("Normal"),TEXT("UncheckedImage"));
        Brush(TEXT("Hovered"),TEXT("UncheckedHoveredImage"));
        Brush(TEXT("Pressed"),TEXT("UncheckedPressedImage"));
        Brush(TEXT("Disabled"),TEXT("UncheckedImage"));
    }
    else
    {
        // The lobby's visible mode tile is an image. The internal button
        // handles input only. Reuse the live texture at its original angle.
        auto* Background=G.Get(TEXT("Brush"),UImage::StaticClass(),Template);
        for(const TCHAR* Key:{TEXT("Normal"),TEXT("Hovered"),TEXT("Pressed"),TEXT("Disabled")})
            G.Link(Background,G.Pin(Fields,Key));
    }
    G.Link(G.Pin(Fields,TEXT("StructOut")),G.Pin(Set,TEXT("InStyle")));
    E=G.Pin(Fields,UEdGraphSchema_K2::PN_Then);
    E=G.Set(E,TEXT("LobbyTile"),nullptr,Picker?TEXT("false"):TEXT("true"));
    if(!Picker)
    {
        // Carry the same optical center as the native title (162 of 305).
        auto* Inset=G.Call(UWidget::StaticClass(),TEXT("SetRenderTranslation"),G.Get(TEXT("HomeBounds")));
        G.Lit(Inset,TEXT("Translation"),TEXT("(X=7,Y=0)"));
        E=G.Chain(E,Inset);
    }
    E=G.Chain(E,Set);
    auto* FaceFont=G.Call(UTextBlock::StaticClass(),TEXT("SetFont"),LabelWidget);
    G.Link(G.Get(TEXT("Font"),UTextBlock::StaticClass(),Caption),G.Pin(FaceFont,TEXT("InFontInfo")));
    E=G.Chain(E,FaceFont);
    auto* Ink=G.Call(UTextBlock::StaticClass(),TEXT("SetColorAndOpacity"),LabelWidget);
    G.Link(G.Get(TEXT("ColorAndOpacity"),UTextBlock::StaticClass(),Caption),G.Pin(Ink,TEXT("InColorAndOpacity")));
    G.End(G.Chain(E,Ink));
    return Check(G,Errors);
}

bool HomeHint(FString& Errors)
{
    const FString Path=FString(Root)+TEXT("WBP_PracticeHomeHint");
    auto* H=FPackageName::DoesPackageExist(Path)?
        LoadObject<UWidgetBlueprint>(nullptr,*(Path+TEXT(".WBP_PracticeHomeHint"))):
        Cast<UWidgetBlueprint>(Make(TEXT("WBP_PracticeHomeHint"),true));
    if(!H){Errors+=TEXT("Cannot author Free Practice entry");return false;}
    auto* T=H->WidgetTree.Get();
    if(!T->RootWidget)
    {
        T->RootWidget=Button(T,TEXT("HomeTraining"),TEXT("Free Practice"));
        EnsureState(H,TEXT("HomePracticeRequested"),Bool());
        EnsureState(H,TEXT("OverlayPortuguese"),Bool());
        Declare(H,TEXT("OSPlus_SetHomeTraining"),{{TEXT("Portuguese"),Bool()}});
    }
    auto* HomeButton=CastChecked<UButton>(T->RootWidget);
    HomeButton->IsFocusable=false;
    HomeButton->SetRenderTransformPivot(FVector2D(1,1));
    EnsureState(H,TEXT("LobbyTile"),Bool());
    auto* Caption=CastChecked<UTextBlock>(T->FindWidget(TEXT("HomeTrainingLabel")));
    auto* Bounds=Cast<USizeBox>(T->FindWidget(TEXT("HomeBounds")));
    if(!Bounds)Bounds=Widget<USizeBox>(T,TEXT("HomeBounds"));
    auto* Fit=Cast<UScaleBox>(T->FindWidget(TEXT("HomeFit")));
    if(!Fit)Fit=Widget<UScaleBox>(T,TEXT("HomeFit"));
    // Migrate old trees too. Drop the magnifier, keycap and nested row.
    Caption->RemoveFromParent();
    Fit->ClearChildren();
    if(Fit->GetParent()!=Bounds){Fit->RemoveFromParent();Bounds->AddChild(Fit);}
    if(Bounds->GetParent()!=HomeButton){HomeButton->ClearChildren();HomeButton->AddChild(Bounds);}
    Bounds->SetWidthOverride(164);Bounds->SetHeightOverride(44);
    Bounds->SetVisibility(ESlateVisibility::HitTestInvisible);
    Fit->SetStretch(EStretch::ScaleToFit);Fit->SetStretchDirection(EStretchDirection::DownOnly);
    auto* FitSlot=CastChecked<UScaleBoxSlot>(Fit->AddChild(Caption));
    FitSlot->SetHorizontalAlignment(HAlign_Center);FitSlot->SetVerticalAlignment(VAlign_Center);
    auto* ContentSlot=CastChecked<UButtonSlot>(HomeButton->GetContentSlot());
    ContentSlot->SetPadding(FMargin(20,8,20,0));
    ContentSlot->SetHorizontalAlignment(HAlign_Fill);ContentSlot->SetVerticalAlignment(VAlign_Fill);
    // If the host menu changes, the entry remains legible without extra asset loads.
    auto Style=HomeButton->WidgetStyle;
    Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.65f,.71f,.8f,.82f),4.f,FLinearColor::White,2.f));
    Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor::White,4.f,FLinearColor(.72f,.01f,.21f),2.f));
    Style.SetPressed(FSlateRoundedBoxBrush(FLinearColor(.72f,.01f,.21f),4.f));
    Style.SetDisabled(FSlateRoundedBoxBrush(Snow,4.f));
    Style.SetNormalPadding(FMargin(0));Style.SetPressedPadding(FMargin(0));
    HomeButton->SetStyle(Style);HomeButton->SetBackgroundColor(FLinearColor::White);
    auto* Fallback=LoadObject<UFont>(nullptr,TEXT("/Engine/EngineFonts/Roboto.Roboto"));
    if(!Fallback){Errors+=TEXT("Free Practice requires the engine font");return false;}
    FSlateFontInfo EntryFont(Fallback,20,TEXT("BoldItalic"));
    EntryFont.OutlineSettings.OutlineSize=2;
    EntryFont.OutlineSettings.OutlineColor=FLinearColor::White;
    Caption->SetFont(EntryFont);Caption->SetColorAndOpacity(FLinearColor(.031373f,.039216f,.070588f));
    Caption->SetText(FText::FromString(TEXT("Free Practice")));Caption->SetJustification(ETextJustify::Center);
    if(!FindGraph(H,TEXT("OSPlus_SetLobbyStyle")))Declare(H,TEXT("OSPlus_SetLobbyStyle"),
        {{TEXT("StyleSource"),Obj(UImage::StaticClass())},{TEXT("CaptionSource"),Obj(UTextBlock::StaticClass())}});
    if(!FindGraph(H,TEXT("OSPlus_SetModeStyle")))Declare(H,TEXT("OSPlus_SetModeStyle"),
        {{TEXT("StyleSource"),Obj(UCheckBox::StaticClass())},{TEXT("CaptionSource"),Obj(UTextBlock::StaticClass())}});
    if(!FindGraph(H,TEXT("OSPlus_SetHomeFont")))Declare(H,TEXT("OSPlus_SetHomeFont"),{{TEXT("Typeface"),Obj(UFont::StaticClass())}});
    if(!FindGraph(H,TEXT("OSPlus_NotifyHomeIntent")))Declare(H,TEXT("OSPlus_NotifyHomeIntent"),{});
    if(!Compile(H,Errors)||!EntryStyle(H,false,Errors)||!EntryStyle(H,true,Errors))return false;
    {
        Graph G(H,Reset(H,TEXT("OSPlus_SetHomeFont")));
        G.End(SetFont(G,G.Guard(G.Start(),G.Valid(G.In(TEXT("Typeface")))),TEXT("HomeTrainingLabel"),G.In(TEXT("Typeface"))));
        if(!Check(G,Errors))return false;
    }
    {
        // Wake the game-thread pump. Entry itself runs after Slate dispatch.
        Graph G(H,Reset(H,TEXT("OSPlus_NotifyHomeIntent")));
        G.End(G.Start());
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(H,Reset(H,TEXT("OSPlus_SetHomeTraining")));
        auto* E=G.Set(G.Start(),TEXT("OverlayPortuguese"),G.In(TEXT("Portuguese")));
        E=G.Set(E,TEXT("HomePracticeRequested"),nullptr,TEXT("false"));
        E=G.Enabled(E,G.Get(TEXT("HomeTraining")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("HomePracticeRequested"))));
        G.End(G.SetText(E,TEXT("HomeTrainingLabel"),OverlayLocalized(G,TEXT("Free Practice"),TEXT("Treino livre"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(H,OverlayEvents(H,TEXT("PracticeHomeEvents")));
        // Match the mode tile's bottom-right pivot. Hover only grows the
        // target. A press darkens it without pulling it out from under the cursor.
        auto Feedback=[&](const TCHAR* Event,const TCHAR* Factor,const TCHAR* Tint)
        {
            auto* Node=Bound(G,TEXT("HomeTraining"),Event);
            auto* Next=G.Guard(G.Pin(Node,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("LobbyTile")));
            auto* Target=G.Get(TEXT("HomeTraining"));
            if(Factor)
            {
                auto* Scale=G.Call(UWidget::StaticClass(),TEXT("SetRenderScale"),Target);
                G.Lit(Scale,TEXT("Scale"),Factor);
                Next=G.Chain(Next,Scale);
            }
            auto* Shade=G.Call(UButton::StaticClass(),TEXT("SetBackgroundColor"),Target);
            G.Lit(Shade,TEXT("InBackgroundColor"),Tint);
            G.Chain(Next,Shade);
        };
        Feedback(TEXT("OnHovered"),TEXT("(X=1.06,Y=1.06)"),TEXT("(R=1,G=1,B=1,A=1)"));
        Feedback(TEXT("OnUnhovered"),TEXT("(X=1,Y=1)"),TEXT("(R=1,G=1,B=1,A=1)"));
        Feedback(TEXT("OnPressed"),nullptr,TEXT("(R=.73,G=.78,B=.89,A=1)"));
        Feedback(TEXT("OnReleased"),nullptr,TEXT("(R=1,G=1,B=1,A=1)"));
        auto* Click=Bound(G,TEXT("HomeTraining"),TEXT("OnClicked"));
        auto* E=G.Set(G.Pin(Click,UEdGraphSchema_K2::PN_Then),TEXT("HomePracticeRequested"),nullptr,TEXT("true"));
        E=G.Enabled(E,G.Get(TEXT("HomeTraining")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("HomePracticeRequested"))));
        E=G.SetText(E,TEXT("HomeTrainingLabel"),OverlayLocalized(G,TEXT("Starting…"),TEXT("Iniciando…")));
        G.Chain(E,G.Own(TEXT("OSPlus_NotifyHomeIntent")));
        if(!Check(G,Errors))return false;
    }
    return Compile(H,Errors)&&PracticeFeedback::Build(H,Errors)&&Save(H);
}

// Keep the cause visible as the player edits its consequences. The scroll
// owner of SequenceRows is unchanged, including its bring-into-view contract.
void Board(UWidgetTree* T)
{
    auto* Column=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioInspector")));
    auto* BoardRow=Widget<UHorizontalBox>(T,TEXT("StudioBoard"));
    Column->AddChildToVerticalBox(BoardRow)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Plan=Widget<UVerticalBox>(T,TEXT("StudioPlan"));
    auto* Sequence=Widget<UVerticalBox>(T,TEXT("StudioActions"));
    auto* S=BoardRow->AddChildToHorizontalBox(Plan);
    auto Share=FSlateChildSize(ESlateSizeRule::Fill);
    Share.Value=.414f; S->SetSize(Share); S->SetPadding({0,0,9,0});
    S=BoardRow->AddChildToHorizontalBox(Sequence);
    Share.Value=.586f; S->SetSize(Share); S->SetPadding({9,0,0,0});
    auto Heading=[&](UVerticalBox* Parent,const TCHAR* Key,FLinearColor Tint)
    {
        auto* Text=Label(T,Key,TEXT(""),13);
        Text->SetFont(Font(13,true));Text->SetColorAndOpacity(Tint);
        Parent->AddChildToVerticalBox(Text)->SetPadding({0,4,0,8});
    };
    Heading(Plan,TEXT("StudioWho"),Mint);
    Heading(Sequence,TEXT("StudioWhat"),FLinearColor(1,.72f,.13f));
    auto* Scroll=Widget<UScrollBox>(T,TEXT("StudioPlanScroll"));
    Plan->AddChildToVerticalBox(Scroll)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Left=Widget<UVerticalBox>(T,TEXT("StudioTriggerFields"));
    Scroll->AddChild(Left);
    auto Take=[&](UVerticalBox* Into,const TCHAR* Name)
    {
        auto* Item=T->FindWidget(Name);
        Item->RemoveFromParent();
        return Into->AddChildToVerticalBox(Item);
    };
    for(auto* Name:{TEXT("StudioDetailsToggle"),TEXT("StudioDetails"),TEXT("StudioTrigger")})
        Take(Left,Name)->SetPadding(FMargin(0,0,4,3));
    // Full width for the longest localized trigger and the native arrow.
    auto* Trigger=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioTrigger")));
    auto* When=T->FindWidget(TEXT("OverlayTriggerHeading"));
    When->RemoveFromParent();
    CastChecked<UVerticalBoxSlot>(Trigger->InsertChildAt(0,When))->SetPadding({0,2,0,3});
    CastChecked<UHorizontalBoxSlot>(T->FindWidget(TEXT("OverlayTriggerInput"))->Slot)->SetPadding(FMargin(0));
    Take(Sequence,TEXT("SequenceScroll"))->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Take(Sequence,TEXT("StudioStepStrip"))->SetPadding(FMargin(0,5,0,2));
    Take(Sequence,TEXT("SequenceAddActions"))->SetPadding(FMargin(0,6,0,3));
    Take(Plan,TEXT("SequenceStatusText"))->SetPadding(FMargin(1,6,0,5));
    CastChecked<UTextBlock>(T->FindWidget(TEXT("SequenceStatusText")))->SetColorAndOpacity(Snow);
    // Keep the four row operations legible at 720p with the two-digit index.
    auto* Remove=CastChecked<UButton>(T->FindWidget(TEXT("SequenceRemove")));
    auto Style=Remove->WidgetStyle;
    Style.SetNormalPadding(FMargin(4,4)); Style.SetPressedPadding(FMargin(4,5,4,3));
    Remove->SetStyle(Style);
}

bool Tree(UWidgetBlueprint* P,FString& Errors)
{
    auto* T=P->WidgetTree.Get();
    auto* Atlas=CastChecked<UTexture2D>(CastChecked<UImage>(T->FindWidget(TEXT("DockOverlayEditMark")))->Brush.GetResourceObject());
    if(!HomeHint(Errors))return false;
    if(T->FindWidget(TEXT("OverlayLibrary")))return true;
    Declare(P,TEXT("OSPlus_RefreshTraining"),{});
    auto* RootPanel=CastChecked<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));
    auto* Hub=Widget<UVerticalBox>(T,TEXT("OverlayLibrary"));
    RootPanel->AddChildToVerticalBox(Hub);
    auto* Commands=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("DockPractice")));
    auto* Bots=T->FindWidget(TEXT("OverlayEdit"));
    Bots->RemoveFromParent();
    auto* Browse=Button(T,TEXT("OverlayBrowse"),TEXT("TRAIN"));
    Shortcut(T,Atlas,Browse);
    auto* Top=CastChecked<UHorizontalBoxSlot>(Commands->InsertChildAt(1,Browse));
    Top->SetVerticalAlignment(VAlign_Center); Top->SetPadding({3,0});
    auto* Intro=Label(T,TEXT("OverlayIntro"),TEXT(""),13);
    Intro->SetColorAndOpacity(Snow);
    Intro->SetAutoWrapText(true);
    Hub->AddChildToVerticalBox(Intro)->SetPadding({2,0,2,15});
    for(auto& Card:Cards)
    {
        const FString Id=Card.ID;
        auto* B=Widget<UButton>(T,Card.ID);
        auto* Body=Face(T,B,Card.Tint,false,FMargin(14,13));
        auto* Emblem=Widget<UBorder>(T,*(Id+TEXT("Badge")));
        Emblem->SetPadding(FMargin(6));
        Emblem->SetBrush(FSlateRoundedBoxBrush(Card.Tint,11.f));
        Emblem->SetRenderShear(FVector2D(-10,0));
        Emblem->AddChild(Art(T,Atlas,Id+TEXT("Mark"),Card.Mark,33,Navy));
        Put(Body,Emblem);
        auto* Words=Widget<UVerticalBox>(T,*(Id+TEXT("Copy")));
        auto* Title=Label(T,*(Id+TEXT("Name")),Card.Title,17);
        Title->SetFont(Font(17,true)); Title->SetColorAndOpacity(Card.Tint);
        Words->AddChildToVerticalBox(Title);
        auto* Line=Label(T,*(Id+TEXT("Hint")),Card.Description,12);
        Line->SetAutoWrapText(true);
        Words->AddChildToVerticalBox(Line)->SetPadding({0,3,0,0});
        Put(Body,Words,true,15);
        Put(Body,Art(T,Atlas,Id+TEXT("Go"),13,21,Card.Tint),false,5);
        Hub->AddChildToVerticalBox(B)->SetPadding({0,0,0,8});
    }
    auto* Custom=Label(T,TEXT("OverlayCustom"),TEXT(""),11);
    Custom->SetColorAndOpacity(Snow);
    Hub->AddChildToVerticalBox(Custom)->SetPadding({1,9,0,6});
    auto* Free=Widget<UHorizontalBox>(T,TEXT("OverlayCustomTools"));
    Hub->AddChildToVerticalBox(Free);
    Put(Free,Bots,true);
    auto* Arena=Button(T,TEXT("OverlayArena"),TEXT("Setup"),13);
    auto* Caption=CastChecked<UTextBlock>(Arena->GetContent());
    Caption->RemoveFromParent();
    auto* Frame=Face(T,Arena,Snow,false,FMargin(14,12));
    Arena->SetStyle(CastChecked<UButton>(Bots)->WidgetStyle);
    CastChecked<UButtonSlot>(Arena->GetContentSlot())->SetHorizontalAlignment(HAlign_Center);
    Put(Frame,Caption);
    Put(Free,Arena,true,8);
    Board(T);
    return true;
}

bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    Graph G(P,Reset(P,TEXT("OSPlus_RefreshTraining")));
    auto* Page=G.IsKind(G.Get(TEXT("ActiveKind")),7);
    auto* Host=G.Get(TEXT("OverlayHost"));
    auto* E=Show(G,G.Start(),TEXT("OverlayLibrary"),G.Binary(TEXT("BooleanAND"),Host,Page));
    E=Show(G,E,TEXT("OverlayBrowse"),Host);
    E=G.Enabled(E,G.Get(TEXT("OverlayBrowse")),OverlayIdle(G));
    E=G.SetText(E,TEXT("OverlayBrowseLabel"),OverlayLocalized(G,TEXT("Drills"),TEXT("Exercícios")));
    E=G.SetText(E,TEXT("StudioWho"),OverlayLocalized(G,TEXT("BOT"),TEXT("BOT")));
    E=G.SetText(E,TEXT("StudioWhat"),OverlayLocalized(G,TEXT("02    SEQUENCE"),TEXT("02    SEQUÊNCIA")));
    E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshAccess")));
    auto* Visible=G.Branch(E,Page);
    G.End(Visible->GetElsePin());
    E=G.Visible(Visible->GetThenPin(),G.Get(TEXT("PickerBody")),TEXT("Collapsed"));
    E=G.Visible(E,G.Get(TEXT("DesktopNavigation")),TEXT("Collapsed"));
    E=G.SetText(E,TEXT("Title"),OverlayLocalized(G,TEXT("DRILLS"),TEXT("EXERCÍCIOS")));
    E=G.SetText(E,TEXT("OverlayIntro"),OverlayLocalized(G,TEXT("Pick a rival, place them, then press Start."),TEXT("Escolha e posicione o adversário. Depois, inicie o treino.")));
    E=G.Visible(E,G.Get(TEXT("OverlayCustom")),TEXT("Collapsed"));
    E=G.Visible(E,G.Get(TEXT("OverlayEdit")),TEXT("Collapsed"));
    auto* Can=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayCanEdit")),OverlayIdle(G));
    E=G.Enabled(E,G.Get(TEXT("OverlayArena")),Can);
    for(auto& Card:Cards)
    {
        const FString Id=Card.ID;
        E=G.Enabled(E,G.Get(Card.ID),G.Binary(TEXT("BooleanAND"),Can,G.Get(TEXT("CanChooseCharacter"))));
        E=G.SetText(E,*(Id+TEXT("Name")),OverlayLocalized(G,Card.Title,Card.TitlePt));
        E=G.SetText(E,*(Id+TEXT("Hint")),OverlayLocalized(G,Card.Description,Card.DescriptionPt));
    }
    G.End(E);
    return Check(G,Errors);
}
}
