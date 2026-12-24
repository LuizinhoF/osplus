// The saved lineup is passive. Only the header and six bounded rows are
// published when the source changes. Expanding a row stays entirely in UMG.
namespace PresetCards
{
constexpr int32 MaxBots=6;

void Tree(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    if(T->FindWidget(TEXT("OverlayFormation")))return;
    Declare(P,TEXT("OSPlus_SetPresetPreview"),{{TEXT("Data"),Obj(UPMGameTerrainData::StaticClass())},
        {TEXT("MapLabel"),Str()},{TEXT("Roster"),Str()},{TEXT("Count"),Int()}});
    Declare(P,TEXT("OSPlus_SetPresetBot"),{{TEXT("Index"),Int()},{TEXT("Data"),Obj(UPMCharacterData::StaticClass())},
        {TEXT("Team"),Int()},{TEXT("Striker"),Str()},{TEXT("Side"),Str()},{TEXT("Mode"),Str()},
        {TEXT("Summary"),Str()},{TEXT("Breakdown"),Str()}});
    auto* Atlas=CastChecked<UTexture2D>(CastChecked<UImage>(T->FindWidget(TEXT("DockOverlayEditMark")))->Brush.GetResourceObject());
    auto* Preview=CastChecked<UBorder>(T->FindWidget(TEXT("OverlayPreview")));
    Preview->SetPadding({10,9});
    Preview->SetBrush(FSlateRoundedBoxBrush(PracticeNav::Ink,8.f,PracticeNav::Edge,1.f));
    auto* Body=CastChecked<UVerticalBox>(T->FindWidget(TEXT("OverlayPreviewBody")));
    auto* Header=Widget<UHorizontalBox>(T,TEXT("OverlayFormation"));
    auto* Title=CastChecked<UTextBlock>(T->FindWidget(TEXT("OverlayPresetHeading")));
    Title->RemoveFromParent();
    Title->SetClipping(EWidgetClipping::ClipToBounds);
    Title->SetColorAndOpacity(FLinearColor::White);
    CastChecked<UVerticalBoxSlot>(Body->InsertChildAt(0,Header))->SetPadding({0,0,0,8});
    auto* Map=Widget<USizeBox>(T,TEXT("OverlaySavedMapFrame"));
    Map->SetWidthOverride(92);Map->SetHeightOverride(51);
    Map->AddChild(Widget<UImage>(T,TEXT("OverlaySavedMap")));
    Training::Put(Header,Map,false,1)->SetPadding({0,0,10,0});
    auto* About=Widget<UVerticalBox>(T,TEXT("OverlayFormationTitle"));
    About->AddChildToVerticalBox(Title);
    auto* MapName=Label(T,TEXT("OverlaySavedMapName"),TEXT(""),12);
    MapName->SetColorAndOpacity(Training::Mint);
    MapName->SetClipping(EWidgetClipping::ClipToBounds);
    MapName->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    About->AddChildToVerticalBox(MapName);
    auto* Creator=Label(T,TEXT("OverlaySetupCreator"),TEXT(""),11);
    Creator->SetColorAndOpacity(Training::Snow);
    Creator->SetClipping(EWidgetClipping::ClipToBounds);
    Creator->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Creator->SetVisibility(ESlateVisibility::Collapsed);
    About->AddChildToVerticalBox(Creator);
    Training::Put(Header,About,true);
    auto* Total=Label(T,TEXT("OverlaySavedTotal"),TEXT(""),12);
    Total->SetColorAndOpacity(Training::Snow);
    Training::Put(Header,Total,false,10);
    // Keep Load and Share stationary when a row expands or the
    // scroll bar appears. Reserve room for two cards and a hint of the third.
    CastChecked<USizeBox>(T->FindWidget(TEXT("OverlayPreviewSize")))->SetHeightOverride(168);
    auto* Scroll=CastChecked<UScrollBox>(T->FindWidget(TEXT("OverlayPreviewScroll")));
    auto* Rows=Widget<UVerticalBox>(T,TEXT("OverlayFormationRows"));
    Scroll->AddChild(Rows);
    for(int32 I=0;I<MaxBots;++I)
    {
        auto Key=[I](const TCHAR* S){return RowName(S,I);};
        EnsureState(P,*Key(TEXT("OverlaySavedOpen")),Bool());
        auto* Card=Widget<UVerticalBox>(T,*Key(TEXT("OverlaySavedCard")));
        Rows->AddChildToVerticalBox(Card)->SetPadding({0,0,6,6});
        auto* Toggle=Widget<UButton>(T,*Key(TEXT("OverlaySavedToggle")));
        Card->AddChildToVerticalBox(Toggle);
        auto* Line=Training::Face(T,Toggle,Training::Snow,false,{7,7,12,7});
        for(bool First:{true,false})
        {
            auto* Band=Widget<UBorder>(T,*Key(First?TEXT("OverlaySavedBlue"):TEXT("OverlaySavedPink")));
            Band->SetBrushColor(First?Training::Mint:FLinearColor(1,.19f,.38f));
            Band->SetPadding({2,26});
            Training::Put(Line,Band);
        }
        auto* Art=Widget<USizeBox>(T,*Key(TEXT("OverlaySavedFrame")));
        Art->SetWidthOverride(52);Art->SetHeightOverride(52);
        Art->AddChild(Widget<UImage>(T,*Key(TEXT("OverlaySavedFace"))));
        Training::Put(Line,Art,false,5);
        auto* Description=Widget<UVerticalBox>(T,*Key(TEXT("OverlaySavedAbout")));
        Training::Put(Line,Description,true,11);
        auto* Meta=Widget<UHorizontalBox>(T,*Key(TEXT("OverlaySavedMeta")));
        Description->AddChildToVerticalBox(Meta)->SetPadding({0,0,0,3});
        auto Text=[&](const TCHAR* Prefix,int32 N,FLinearColor C){
            auto* L=Label(T,*Key(Prefix),TEXT(""),N);
            L->SetColorAndOpacity(C);
            L->SetClipping(EWidgetClipping::ClipToBounds);
            L->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            return L;
        };
        Training::Put(Meta,Text(TEXT("OverlaySavedStriker"),14,FLinearColor::White),true);
        Training::Put(Meta,Text(TEXT("OverlaySavedSide"),11,Training::Snow),false,6);
        auto* Badge=PracticeNav::Surface(T,*Key(TEXT("OverlaySavedBadge")),{8,3},FLinearColor(.013f,.062f,.115f));
        Badge->AddChild(Text(TEXT("OverlaySavedMode"),11,Training::Mint));
        Training::Put(Meta,Badge,false,12);
        Description->AddChildToVerticalBox(Text(TEXT("OverlaySavedSummary"),12,Training::Snow));
        Training::Put(Line,Training::Art(T,Atlas,Key(TEXT("OverlaySavedArrow")),13,16,Training::Mint),false,10);
        auto* Drawer=PracticeNav::Surface(T,*Key(TEXT("OverlaySavedDrawer")),{16,9});
        auto* Info=Label(T,*Key(TEXT("OverlaySavedBreakdown")),TEXT(""),12);
        Info->SetColorAndOpacity(Training::Snow);
        Info->SetAutoWrapText(true);
        Drawer->AddChild(Info);
        Card->AddChildToVerticalBox(Drawer);
        Drawer->SetVisibility(ESlateVisibility::Collapsed);
        Card->SetVisibility(ESlateVisibility::Collapsed);
    }
    Map->SetVisibility(ESlateVisibility::Collapsed);
}

UEdGraphPin* Expand(Graph& G,UEdGraphPin* E,int32 I,bool Open)
{
    E=G.Visible(E,G.Get(*RowName(TEXT("OverlaySavedDrawer"),I)),Open?TEXT("HitTestInvisible"):TEXT("Collapsed"));
    auto* Turn=G.Call(UWidget::StaticClass(),TEXT("SetRenderTransformAngle"),G.Get(*RowName(TEXT("OverlaySavedArrow"),I)));
    G.Lit(Turn,TEXT("Angle"),Open?TEXT("90"):TEXT("0"));
    return G.Chain(E,Turn);
}

bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    {
        Graph G(P,OverlayEvents(P,TEXT("PracticePresetCardEvents")));
        for(int32 I=0;I<MaxBots;++I)
        {
            auto* Click=Bound(G,*RowName(TEXT("OverlaySavedToggle"),I),TEXT("OnClicked"));
            const FString State=RowName(TEXT("OverlaySavedOpen"),I);
            auto* E=G.Set(G.Pin(Click,UEdGraphSchema_K2::PN_Then),*State,G.Unary(TEXT("Not_PreBool"),G.Get(*State)));
            auto* Changed=G.Branch(E,G.Get(*State));
            G.End(Expand(G,Changed->GetElsePin(),I,false));
            auto* Open=Expand(G,Changed->GetThenPin(),I,true);
            auto* Scroll=G.Call(UScrollBox::StaticClass(),TEXT("ScrollWidgetIntoView"),G.Get(TEXT("OverlayPreviewScroll")));
            G.Link(G.Get(*RowName(TEXT("OverlaySavedCard"),I)),G.Pin(Scroll,TEXT("WidgetToFind")));
            G.Lit(Scroll,TEXT("AnimateScroll"),TEXT("false"));
            G.End(G.Chain(Open,Scroll));
        }
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetPresetPreview")));
        auto* E=G.SetText(G.Start(),TEXT("OverlaySavedMapName"),G.FromString(G.In(TEXT("MapLabel"))));
        E=G.SetText(E,TEXT("OverlaySavedTotal"),G.FromString(G.In(TEXT("Roster"))));
        E=Show(G,E,TEXT("OverlayPresetDetail"),Equal(G,G.In(TEXT("Count")),0));
        for(int32 I=0;I<MaxBots;++I)
        {
            E=G.Set(E,*RowName(TEXT("OverlaySavedOpen"),I),nullptr,TEXT("false"));
            E=Expand(G,E,I,false);
            E=G.Visible(E,G.Get(*RowName(TEXT("OverlaySavedCard"),I)),TEXT("Collapsed"));
        }
        auto* Data=G.In(TEXT("Data"));
        auto* Ready=G.Branch(E,G.Valid(Data));
        G.End(G.Visible(Ready->GetElsePin(),G.Get(TEXT("OverlaySavedMapFrame")),TEXT("Collapsed")));
        auto* Image=G.Call(UImage::StaticClass(),TEXT("SetBrushFromSoftTexture"),G.Get(TEXT("OverlaySavedMap")));
        G.Link(G.Get(TEXT("Image"),UPMGameTerrainData::StaticClass(),Data),G.Pin(Image,TEXT("SoftTexture")));
        G.Lit(Image,TEXT("bMatchSize"),TEXT("false"));
        G.End(G.Visible(G.Chain(Ready->GetThenPin(),Image),G.Get(TEXT("OverlaySavedMapFrame")),TEXT("HitTestInvisible")));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetPresetBot")));
        auto* E=G.Start();
        for(int32 I=0;I<MaxBots;++I)
        {
            auto* Choice=G.Branch(E,Equal(G,G.In(TEXT("Index")),I));
            auto* On=G.Visible(Choice->GetThenPin(),G.Get(*RowName(TEXT("OverlaySavedCard"),I)),TEXT("SelfHitTestInvisible"));
            for(const TCHAR* Field:{TEXT("Striker"),TEXT("Side"),TEXT("Mode"),TEXT("Summary"),TEXT("Breakdown")})
                On=G.SetText(On,*RowName(*(FString(TEXT("OverlaySaved"))+Field),I),G.FromString(G.In(Field)));
            On=Show(G,On,*RowName(TEXT("OverlaySavedBlue"),I),Equal(G,G.In(TEXT("Team")),1));
            On=Show(G,On,*RowName(TEXT("OverlaySavedPink"),I),Equal(G,G.In(TEXT("Team")),2));
            On=Show(G,On,*RowName(TEXT("OverlaySavedFrame"),I),G.Valid(G.In(TEXT("Data"))));
            G.End(InspectorPortrait(G,On,*RowName(TEXT("OverlaySavedFace"),I),G.In(TEXT("Data"))));
            E=Choice->GetElsePin();
        }
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    return true;
}
}
