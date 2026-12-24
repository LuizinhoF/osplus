// In-game practice access. Opening a page never bypasses Lua authority or
// writes a file. Only revisioned host actions can change saved formations.
namespace Access
{
struct FPage { const TCHAR* Key; int32 Kind; const TCHAR* En; const TCHAR* Pt; const TCHAR* Gate; };
static const FPage Pages[]={
    {TEXT("OverlaySelfQuick"),1,TEXT("Strikers"),TEXT("Personagens"),TEXT("CanChooseCharacter")},
    {TEXT("OverlayAwakeQuick"),2,TEXT("Awakenings"),TEXT("Despertares"),TEXT("CanChooseAwakening")},
    {TEXT("OverlayMapsQuick"),4,TEXT("Change map"),TEXT("Trocar mapa"),TEXT("CanChooseMap")},
    {TEXT("OverlaySetupQuick"),3,TEXT("Set up"),TEXT("Configurar treino"),TEXT("CanOpen")}
};
struct FTool {const TCHAR* Key; int32 Code; const TCHAR* En; const TCHAR* Pt;};
static const FTool Tools[]={
    {TEXT("OverlayPresets"),15,TEXT("Saved"),TEXT("Salvos")},
    {TEXT("OverlayHomePresets"),15,TEXT("Saved setups"),TEXT("Formações salvas")},
    {TEXT("OverlayPreviousPage"),16,TEXT("Previous"),TEXT("Anterior")},
    {TEXT("OverlayNextPage"),17,TEXT("Next"),TEXT("Próxima")},
    {TEXT("OverlayNewSetup"),18,TEXT("+ New setup"),TEXT("+ Novo treino")},
    {TEXT("OverlayCopyCode"),19,TEXT("Copy code"),TEXT("Copiar código")},
    {TEXT("OverlaySaveFile"),20,nullptr,nullptr},
    {TEXT("OverlayLoadFile"),21,nullptr,nullptr},
    {TEXT("OverlayExportFile"),22,nullptr,nullptr},
    {TEXT("OverlayToBots"),23,TEXT("Set up"),TEXT("Configurar")},
    {TEXT("OverlayRescan"),24,TEXT("Refresh"),TEXT("Atualizar")},
    {TEXT("OverlayMinus"),25,TEXT("-"),TEXT("-")},
    {TEXT("OverlayPlus"),26,TEXT("+"),TEXT("+")},
    {TEXT("OverlaySwap"),27,nullptr,nullptr},
    {TEXT("OverlayConfirmFile"),31,nullptr,nullptr},
    {TEXT("OverlayRenameFile"),32,TEXT("Rename"),TEXT("Renomear")},
    {TEXT("OverlayDeleteFile"),33,nullptr,nullptr},
    {TEXT("OverlayCancelFile"),34,TEXT("Cancel"),TEXT("Cancelar")}
};
static UButton* Chip(UWidgetTree* T,const TCHAR* Id,int32 Size=12,bool Prominent=false)
{
    auto* B=Button(T,Id,TEXT(""),Size);
    auto* Text=CastChecked<UTextBlock>(B->GetContent());
    Text->RemoveFromParent();
    Text->SetColorAndOpacity(Prominent?Training::Navy:FLinearColor::White);
    auto* Row=Training::Face(T,B,Prominent?Training::Mint:Training::Snow,Prominent,FMargin(10,9));
    Training::Put(Row,Text,true)->SetHorizontalAlignment(HAlign_Center);
    return B;
}

bool Tree(UWidgetBlueprint* P,FString& Errors)
{
    auto* T=P->WidgetTree.Get();
    if(T->FindWidget(TEXT("OverlaySetups")))return true;
    EnsureState(P,TEXT("OverlayPresetBusy"),Bool());
    EnsureState(P,TEXT("OverlayActiveOnly"),Bool());
    Declare(P,TEXT("OSPlus_RefreshAccess"),{});
    Declare(P,TEXT("OSPlus_SetPresetName"),{{TEXT("Value"),Str()}});
    Declare(P,TEXT("OSPlus_SetPresetView"),{
        {TEXT("SlotIndex"),Int()},{TEXT("Heading"),Str()},{TEXT("Detail"),Str()},{TEXT("Notice"),Str()},
        {TEXT("AllowSave"),Bool()},{TEXT("AllowLoad"),Bool()},{TEXT("AllowExport"),Bool()},
        {TEXT("Applying"),Bool()},{TEXT("SaveCaption"),Str()},{TEXT("LoadCaption"),Str()},{TEXT("ExportCaption"),Str()}});
    Declare(P,TEXT("OSPlus_SetPersonal"),{{TEXT("Level"),Int()},{TEXT("Team"),Int()},
        {TEXT("Minus"),Bool()},{TEXT("Plus"),Bool()},{TEXT("Swap"),Bool()},{TEXT("BotTarget"),Str()}});
    Declare(P,TEXT("OSPlus_SetSetupMap"),{{TEXT("Data"),Obj(UPMGameTerrainData::StaticClass())}});
    EnsureState(P,TEXT("OverlayLibraryQuery"),Str());
    EnsureState(P,TEXT("OverlayLibraryQueryRevision"),Int());
    EnsureState(P,TEXT("OverlayBrowsing"),Bool());
    EnsureState(P,TEXT("OverlaySetupLocal"),Bool());
    EnsureState(P,TEXT("OverlayCanCopy"),Bool());
    Declare(P,TEXT("OSPlus_SetSetupSharing"),{{TEXT("CreatorLine"),Str()},{TEXT("ShareCode"),Str()},{TEXT("AllowCopy"),Bool()}});
    EnsureState(P,TEXT("OverlayLibraryPublishing"),Bool());
    EnsureState(P,TEXT("OverlayLibraryCanPrev"),Bool());
    EnsureState(P,TEXT("OverlayLibraryCanNext"),Bool());
    Declare(P,TEXT("OSPlus_SetLibrarySearch"),{{TEXT("Value"),Str()}});
    Declare(P,TEXT("OSPlus_SetLibraryView"),{{TEXT("CanPrev"),Bool()},{TEXT("CanNext"),Bool()},
        {TEXT("Counter"),Str()},{TEXT("Notice"),Str()},{TEXT("Empty"),Str()}});
    Declare(P,TEXT("OSPlus_SetLibraryActions"),{{TEXT("AllowRename"),Bool()},{TEXT("AllowDelete"),Bool()},
        {TEXT("DeleteCaption"),Str()},{TEXT("ShowCancel"),Bool()},{TEXT("FileHint"),Str()},{TEXT("ConfirmCaption"),Str()}});
    auto FaceType=Obj(UPMCharacterData::StaticClass());
    Declare(P,TEXT("OSPlus_SetLibraryRow"),{{TEXT("Index"),Int()},{TEXT("Heading"),Str()},
        {TEXT("MapLabel"),Str()},{TEXT("Stats"),Str()},
        {TEXT("Face1"),FaceType},{TEXT("Face2"),FaceType},{TEXT("Face3"),FaceType},
        {TEXT("Face4"),FaceType},{TEXT("Face5"),FaceType},{TEXT("Face6"),FaceType},
        {TEXT("Data"),Obj(UPMGameTerrainData::StaticClass())}});
    EnsureState(P,TEXT("OverlayBotTarget"),Str());
    auto* Atlas=CastChecked<UTexture2D>(CastChecked<UImage>(T->FindWidget(TEXT("DockOverlayEditMark")))->Brush.GetResourceObject());
    auto* Dock=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("DockPractice")));
    auto* Main=Button(T,TEXT("OverlaySetupQuick"),TEXT("Set up"),14);
    Training::Shortcut(T,Atlas,Main);
    auto MainStyle=Main->WidgetStyle;
    MainStyle.SetDisabled(FSlateRoundedBoxBrush(Training::Mint*.7f,8.f,Training::Mint,1.f));
    Main->SetStyle(MainStyle);
    auto* Shortcut=CastChecked<UHorizontalBoxSlot>(Dock->InsertChildAt(1,Main));
    Shortcut->SetVerticalAlignment(VAlign_Center);Shortcut->SetPadding({4,0});

    auto* Body=CastChecked<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));
    auto* Self=Widget<UVerticalBox>(T,TEXT("OverlaySelf"));
    Body->InsertChildAt(Body->GetChildIndex(T->FindWidget(TEXT("PickerBody"))),Self);
    auto* Bio=Widget<UHorizontalBox>(T,TEXT("OverlayStats"));
    Self->AddChildToVerticalBox(Bio)->SetPadding({0,5,0,9});
    auto* Portrait=Widget<USizeBox>(T,TEXT("OverlayMyFaceFrame"));
    Portrait->SetWidthOverride(46);Portrait->SetHeightOverride(46);
    Portrait->AddChild(Widget<UImage>(T,TEXT("OverlayMyFace")));
    Training::Put(Bio,Portrait);
    auto* Name=Label(T,TEXT("OverlayMyName"),TEXT(""),15);
    Name->SetClipping(EWidgetClipping::ClipToBounds);Name->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Name->SetColorAndOpacity(Training::Mint);
    Training::Put(Bio,Name,true,8);
    Training::Put(Bio,Chip(T,TEXT("OverlayMinus"),14),false,6);
    auto* Level=Label(T,TEXT("OverlayMyLevel"),TEXT(""),13);
    Level->SetJustification(ETextJustify::Center);Level->SetMinDesiredWidth(62);
    Training::Put(Bio,Level,false,4);
    Training::Put(Bio,Chip(T,TEXT("OverlayPlus"),14),false,4);
    auto* Swap=Chip(T,TEXT("OverlaySwap"),13);
    Training::Put(Bio,Swap,false,14);
    for(auto* Key:{TEXT("OverlayMinus"),TEXT("OverlayPlus")})
        CastChecked<UButtonSlot>(CastChecked<UButton>(T->FindWidget(Key))->GetContentSlot())->SetPadding({16,9});
    auto* Tabs=Widget<UHorizontalBox>(T,TEXT("OverlayLoadout"));
    Self->AddChildToVerticalBox(Tabs)->SetPadding({0,1,0,5});
    for(int32 I=0;I<2;++I)
    {
        auto* B=Chip(T,Pages[I].Key,14);
        auto Style=B->WidgetStyle;
        Style.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(.01f,.17f,.19f),7.f,Training::Mint,1.f));
        B->SetStyle(Style);
        Training::Put(Tabs,B,true,I?5:0);
    }

    auto* Setup=CastChecked<UVerticalBox>(T->FindWidget(TEXT("SetupPanel")));
    auto* Options=Widget<UHorizontalBox>(T,TEXT("OverlayField"));
    CastChecked<UVerticalBoxSlot>(Setup->InsertChildAt(0,Options))->SetPadding({0,4,0,10});
    auto* MapButton=Widget<UButton>(T,TEXT("OverlayMapsQuick"));
    auto* MapRow=Training::Face(T,MapButton,Training::Snow,false,FMargin(5,5,12,5));
    auto* Art=Widget<USizeBox>(T,TEXT("OverlayMapArt"));
    Art->SetWidthOverride(82);Art->SetHeightOverride(47);
    Art->AddChild(Widget<UImage>(T,TEXT("OverlayMapImage")));
    Training::Put(MapRow,Art);
    auto* About=Widget<UVerticalBox>(T,TEXT("OverlayMapAbout"));
    auto* MapName=Label(T,TEXT("OverlayMapName"),TEXT(""),14);
    MapName->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);MapName->SetClipping(EWidgetClipping::ClipToBounds);
    About->AddChildToVerticalBox(MapName);
    auto* MapHint=Label(T,TEXT("OverlayMapsQuickLabel"),TEXT(""),11);
    MapHint->SetColorAndOpacity(Training::Mint);
    About->AddChildToVerticalBox(MapHint);
    Training::Put(MapRow,About,true,10);
    Training::Put(MapRow,Training::Art(T,Atlas,TEXT("OverlayMapGo"),13,16,Training::Mint));
    Training::Put(Options,MapButton,true);
    auto* Switches=Widget<UHorizontalBox>(T,TEXT("OverlayConditions"));
    for(auto* Key:{TEXT("SetupOvertime"),TEXT("StudioPlaceCore")})
    {
        auto* Item=T->FindWidget(Key); Item->RemoveFromParent();
        Training::Put(Switches,Item,true,6);
    }
    Setup->AddChildToVerticalBox(Switches)->SetPadding({0,8,0,0});
    auto* Browse=CastChecked<UButton>(T->FindWidget(TEXT("OverlayBrowse")));
    Browse->RemoveFromParent();
    auto BrowseStyle=Browse->WidgetStyle;
    BrowseStyle.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.018f,.06f,.11f),8.f,Training::Mint*.6f,1.f));
    BrowseStyle.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.02f,.18f,.2f),8.f,Training::Mint,1.f));
    BrowseStyle.SetPressed(BrowseStyle.Normal);
    Browse->SetStyle(BrowseStyle);
    CastChecked<UTextBlock>(CastChecked<UHorizontalBox>(Browse->GetContent())->GetChildAt(1))->SetColorAndOpacity(Training::Mint);
    CastChecked<UImage>(CastChecked<UHorizontalBox>(Browse->GetContent())->GetChildAt(0))->SetBrush(PracticeMarkBrush(Atlas,8,22,Training::Mint));
    Training::Put(Options,Browse,false,8);
    auto* FilesButton=Chip(T,TEXT("OverlayHomePresets"),13);
    CastChecked<UButtonSlot>(FilesButton->GetContentSlot())->SetPadding({12,13});
    Training::Put(Options,FilesButton,false,6);
    auto* Spawn=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("SetupSpawnActions")));
    auto* RosterTitle=T->FindWidget(TEXT("OverlayRosterHeading"));
    RosterTitle->RemoveFromParent();
    auto* L=CastChecked<UHorizontalBoxSlot>(Spawn->InsertChildAt(0,RosterTitle));
    L->SetVerticalAlignment(VAlign_Center);L->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    for(auto* Key:{TEXT("SetupSpawnTeamButton"),TEXT("SetupAddBot")})
    {
        auto* Btn=CastChecked<UButton>(T->FindWidget(Key));
        auto* Slot=CastChecked<UHorizontalBoxSlot>(Btn->Slot);Slot->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
        CastChecked<UButtonSlot>(Btn->GetContentSlot())->SetPadding({15,8});
        if(FString(Key)==TEXT("SetupAddBot"))
        {
            auto Style=Btn->WidgetStyle;
            Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.02f,.18f,.2f),7.f,Training::Mint,1.f));
            Btn->SetStyle(Style);
        }
    }
    for(int32 I=0;I<12;++I)
    {
        auto* Row=CastChecked<UHorizontalBox>(T->FindWidget(*RowName(TEXT("SetupRow"),I)));
        auto* Size=Widget<USizeBox>(T,*RowName(TEXT("OverlayRosterArt"),I));
        Size->SetWidthOverride(40);Size->SetHeightOverride(40);
        Size->AddChild(Widget<UImage>(T,*RowName(TEXT("OverlayRosterFace"),I)));
        auto* Lead=CastChecked<UHorizontalBoxSlot>(Row->InsertChildAt(0,Size));
        Lead->SetVerticalAlignment(VAlign_Center);Lead->SetPadding({0,0,10,0});
    }
    Declare(P,TEXT("OSPlus_SetRosterArt"),{{TEXT("Index"),Int()},{TEXT("Data"),Obj(UPMCharacterData::StaticClass())}});
    CastChecked<USizeBox>(T->FindWidget(TEXT("OverlayStatusSize")))->SetWidthOverride(300);
    auto* Reposition=T->FindWidget(TEXT("BotPlace"));
    Reposition->RemoveFromParent();
    auto* Panel=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioTriggerFields")));
    CastChecked<UVerticalBoxSlot>(Panel->InsertChildAt(1,Reposition))->SetPadding({0,2,4,6});
    CastChecked<UTextBlock>(T->FindWidget(TEXT("BotPlaceLabel")))->SetColorAndOpacity(Training::Mint);
    CastChecked<UWrapBox>(T->FindWidget(TEXT("Awakenings")))->SetWrapSize(592);
    CastChecked<UWrapBox>(T->FindWidget(TEXT("Characters")))->SetWrapSize(568);
    auto* Filters=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("Filters")));
    // Keep the tab bar and level buttons stationary on small screens, even
    // when search or Equipped collapses the catalog to a single line.
    auto* Anchor=Widget<USizeBox>(T,TEXT("OverlayFilterBaseline"));
    Anchor->SetHeightOverride(44);Anchor->SetWidthOverride(0);
    Filters->AddChildToHorizontalBox(Anchor);
    auto* Search=T->FindWidget(TEXT("Search"));
    Search->RemoveFromParent();
    auto* SearchSlot=CastChecked<UHorizontalBoxSlot>(Filters->InsertChildAt(0,Search));
    SearchSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); SearchSlot->SetPadding({0,0,8,0});
    for(auto* N:{TEXT("AllButton"),TEXT("EquippedButton")})
        CastChecked<UButtonSlot>(CastChecked<UButton>(T->FindWidget(N))->GetContentSlot())->SetPadding({12,6});
    auto* Shortcuts=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioBotTools")));
    Training::Put(Shortcuts,Chip(T,TEXT("OverlayPresets"),11),false,4);

    auto* Page=Widget<UVerticalBox>(T,TEXT("OverlaySetups"));
    CastChecked<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")))->AddChildToVerticalBox(Page);
    // Only the visible slice is instantiated. The list owns its search and
    // stays mounted while the player inspects or edits one selected setup.
    auto* Listing=Widget<UVerticalBox>(T,TEXT("OverlayLibraryList"));
    Page->AddChildToVerticalBox(Listing);
    auto* Find=Widget<UHorizontalBox>(T,TEXT("OverlaySearchSetups"));
    Listing->AddChildToVerticalBox(Find)->SetPadding({0,3,0,10});
    Training::Put(Find,Training::Art(T,Atlas,TEXT("OverlaySearchIcon"),4,22,Training::Mint));
    Training::Put(Find,OverlayInput(T,TEXT("OverlayLibrarySearch"),TEXT("")),true,8);
    auto* Clear=Chip(T,TEXT("OverlayLibraryClear"));
    CastChecked<UTextBlock>(CastChecked<UHorizontalBox>(Clear->GetContent())->GetChildAt(0))->SetText(FText::FromString(TEXT("×")));
    Clear->SetVisibility(ESlateVisibility::Collapsed);
    Training::Put(Find,Clear,false,4);
    Training::Put(Find,Chip(T,TEXT("OverlayNewSetup"),13,true),false,10);
    auto* Rack=Widget<USizeBox>(T,TEXT("OverlayBrowseRack"));
    Rack->SetHeightOverride(360);
    Listing->AddChildToVerticalBox(Rack);
    auto* Rows=Widget<UVerticalBox>(T,TEXT("OverlayBrowseRows"));Rack->AddChild(Rows);
    auto* Empty=Label(T,TEXT("OverlayLibraryEmpty"),TEXT(""),14);
    Empty->SetJustification(ETextJustify::Center);Empty->SetAutoWrapText(true);
    Empty->SetColorAndOpacity(Training::Snow);
    auto* EmptySlot=Rows->AddChildToVerticalBox(Empty);
    EmptySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));EmptySlot->SetVerticalAlignment(VAlign_Center);
    for(int32 I=0;I<6;++I)
    {
        auto Key=[I](const TCHAR* S){return RowName(S,I);};
        auto* Row=Widget<UButton>(T,*Key(TEXT("OverlayLibraryRow")));
        Row->SetVisibility(ESlateVisibility::Collapsed);
        Rows->AddChildToVerticalBox(Row)->SetPadding({0,0,0,6});
        auto* Content=Training::Face(T,Row,Training::Snow,false,FMargin(6,5,10,5));
        auto* Map=Widget<USizeBox>(T,*Key(TEXT("OverlayLibraryMapFrame")));
        Map->SetWidthOverride(78);Map->SetHeightOverride(44);
        Map->AddChild(Widget<UImage>(T,*Key(TEXT("OverlayLibraryMapArt"))));
        Training::Put(Content,Map);
        auto* Description=Widget<UVerticalBox>(T,*Key(TEXT("OverlayLibraryDescription")));
        Training::Put(Content,Description,true,11);
        auto LabelFor=[&](const TCHAR* Prefix,int32 Size,FLinearColor Tint){
            auto* Text=Label(T,*Key(Prefix),TEXT(""),Size);
            Text->SetColorAndOpacity(Tint);
            Text->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);Text->SetClipping(EWidgetClipping::ClipToBounds);
            return Text;
        };
        Description->AddChildToVerticalBox(LabelFor(TEXT("OverlayLibraryTitle"),14,FLinearColor::White));
        auto* Meta=Widget<UHorizontalBox>(T,*Key(TEXT("OverlayLibraryMeta")));
        Description->AddChildToVerticalBox(Meta)->SetPadding({0,2,0,0});
        Training::Put(Meta,LabelFor(TEXT("OverlayLibraryMapLabel"),11,Training::Mint));
        Training::Put(Meta,LabelFor(TEXT("OverlayLibraryStats"),11,Training::Snow),true,12);
        for(int32 J=0;J<6;++J)
        {
            auto* Frame=Widget<USizeBox>(T,*RowName(TEXT("OverlayLibraryFrame"),6*I+J));
            Frame->SetWidthOverride(31);Frame->SetHeightOverride(31);
            Frame->AddChild(Widget<UImage>(T,*RowName(TEXT("OverlayLibraryFace"),6*I+J)));
            Training::Put(Content,Frame,false,J?3:8);
        }
        Training::Put(Content,Training::Art(T,Atlas,Key(TEXT("OverlayLibraryArrow")),13,16,Training::Mint),false,10);
    }
    auto* Footer=Widget<UHorizontalBox>(T,TEXT("OverlayLibraryPages"));
    Listing->AddChildToVerticalBox(Footer)->SetPadding({0,3,0,0});
    Training::Put(Footer,Chip(T,TEXT("OverlayRescan")));
    auto* Counter=Label(T,TEXT("OverlayLibraryCounter"),TEXT(""),12);
    Counter->SetColorAndOpacity(Training::Snow);Counter->SetJustification(ETextJustify::Center);
    Training::Put(Footer,Counter,true);
    Training::Put(Footer,Chip(T,TEXT("OverlayPreviousPage")));
    Training::Put(Footer,Chip(T,TEXT("OverlayNextPage")),false,6);
    auto* Alert=Label(T,TEXT("OverlayLibraryNotice"),TEXT(""),12);
    Alert->SetAutoWrapText(true);Alert->SetColorAndOpacity(FLinearColor(1,.78f,.2f));
    Listing->AddChildToVerticalBox(Alert)->SetPadding({0,5,0,0});

    auto* Selected=Widget<UVerticalBox>(T,TEXT("OverlaySelectedSetup"));
    Page->AddChildToVerticalBox(Selected);
    Selected->SetVisibility(ESlateVisibility::Collapsed);
    auto Add=[&](UWidget* W,float Bottom=10){Selected->AddChildToVerticalBox(W)->SetPadding({0,0,0,Bottom});};
    auto* Preview=Widget<UBorder>(T,TEXT("OverlayPreview"));
    Preview->SetPadding(FMargin(16,12)); Preview->SetBrush(FSlateRoundedBoxBrush(Training::Navy,9.f));
    auto* Inside=Widget<UVerticalBox>(T,TEXT("OverlayPreviewBody")); Preview->AddChild(Inside);
    auto* Heading=Label(T,TEXT("OverlayPresetHeading"),TEXT(""),16);
    Heading->SetColorAndOpacity(Training::Mint); Heading->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Inside->AddChildToVerticalBox(Heading)->SetPadding({0,0,0,8});
    auto* Size=Widget<USizeBox>(T,TEXT("OverlayPreviewSize")); Size->SetHeightOverride(174);
    auto* Scroll=Widget<UScrollBox>(T,TEXT("OverlayPreviewScroll"));Size->AddChild(Scroll);
    auto* Detail=Label(T,TEXT("OverlayPresetDetail"),TEXT(""),13);
    Detail->SetAutoWrapText(true); Detail->SetColorAndOpacity(Training::Snow);
    Scroll->AddChild(Detail); Inside->AddChildToVerticalBox(Size); Add(Preview);
    auto* Edit=Widget<UHorizontalBox>(T,TEXT("OverlayWrite"));
    Training::Put(Edit,OverlayInput(T,TEXT("OverlayPresetName"),TEXT("")),true);
    Training::Put(Edit,Chip(T,TEXT("OverlayRenameFile")),false,6);
    Training::Put(Edit,Chip(T,TEXT("OverlaySaveFile"),13),false,6); Add(Edit);
    auto* Actions=Widget<UHorizontalBox>(T,TEXT("OverlayFileActions"));
    Training::Put(Actions,Chip(T,TEXT("OverlayToBots")));
    auto* DeleteButton=Chip(T,TEXT("OverlayDeleteFile"));
    Training::Put(Actions,DeleteButton)->SetPadding({0,0,8,0});
    CastChecked<UTextBlock>(CastChecked<UHorizontalBox>(DeleteButton->GetContent())->GetChildAt(0))->SetColorAndOpacity(FLinearColor(1,.43f,.48f));
    Training::Put(Actions,Chip(T,TEXT("OverlayExportFile")),true)->SetPadding({0,0,8,0});
    Training::Put(Actions,Chip(T,TEXT("OverlayLoadFile"),13,true),true);Add(Actions);
    // Keep the code selectable even when clipboard integration is unavailable.
    auto* ShareRow=Widget<UHorizontalBox>(T,TEXT("OverlayShareRow"));
    auto* Code=OverlayInput(T,TEXT("OverlayShareCode"),TEXT(""));
    Code->SetIsReadOnly(true);
    Code->SetSelectAllTextWhenFocused(true);
    auto CodeStyle=Code->WidgetStyle;
    CodeStyle.SetReadOnlyForegroundColor(Training::Mint);
    CodeStyle.SetBackgroundImageReadOnly(Rounded(Training::Navy,Training::Mint));
    Code->WidgetStyle=CodeStyle;
    Training::Put(ShareRow,Code,true);
    Training::Put(ShareRow,Chip(T,TEXT("OverlayCopyCode"),13),false,8);
    Add(ShareRow);ShareRow->SetVisibility(ESlateVisibility::Collapsed);
    auto* Note=Label(T,TEXT("OverlayPresetNotice"),TEXT(""),13);
    Note->SetAutoWrapText(true); Note->SetColorAndOpacity(FLinearColor(1,.78f,.2f));Add(Note,12);
    // Keep confirmation outside the original hit rectangle.
    auto* Confirm=Widget<UHorizontalBox>(T,TEXT("OverlayFileConfirm"));
    Training::Put(Confirm,Chip(T,TEXT("OverlayCancelFile")),true);
    auto* ConfirmButton=Chip(T,TEXT("OverlayConfirmFile"));
    Training::Put(Confirm,ConfirmButton,true,8);
    Add(Confirm,5);Confirm->SetVisibility(ESlateVisibility::Collapsed);
    auto* Path=Label(T,TEXT("OverlayFilePath"),TEXT(""),12);
    Path->SetColorAndOpacity(Training::Snow);Path->SetAutoWrapText(true);Add(Path,0);
    return true;
}

static UEdGraphPin* HasText(Graph& G,UEdGraphPin* S)
{
    auto* Length=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Len"));
    G.Link(S,G.Pin(Length,TEXT("S")));
    return G.Unary(TEXT("Not_PreBool"),Equal(G,Length->GetReturnValuePin(),0));
}

bool Graphs(UWidgetBlueprint* P,UWidgetBlueprint* Tile,FString& Errors)
{
    {
        Graph G(P,OverlayEvents(P,TEXT("PracticeAccessEvents")));
        for(auto& Page:Pages)
        {
            auto* Click=Bound(G,Page.Key,TEXT("OnClicked"));
            auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),OverlayIdle(G));
            E=G.Guard(E,G.Get(Page.Gate));
            auto* Nav=G.Branch(E,G.Get(TEXT("IsOpen")));
            // Keep the same session and mouse capture while changing panels.
            for(bool Open:{false,true})
            {
                auto* Go=G.Own(Open?TEXT("OSPlus_Navigate"):TEXT("OSPlus_RequestOpen"));
                G.Lit(Go,TEXT("Kind"),*FString::FromInt(Page.Kind));
                auto* Exec=Open?Nav->GetThenPin():Nav->GetElsePin();
                // The map card navigates synchronously. Cover the interval
                // before Lua observes the new page, including immediate Esc.
                if(Open&&Page.Kind==4)
                    Exec=G.Set(Exec,TEXT("OverlayCanBack"),G.IsKind(G.Get(TEXT("ActiveKind")),3));
                G.Chain(Exec,Go);
            }
        }
        for(int32 I=0;I<6;++I)
        {
            auto* Click=Bound(G,*RowName(TEXT("OverlayLibraryRow"),I),TEXT("OnClicked"));
            auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("OverlayBrowsing")));
            auto* Send=G.Own(TEXT("OSPlus_OverlayRequest"));
            G.Lit(Send,TEXT("Action"),*FString::FromInt(35+I));
            G.Chain(E,Send);
        }
        // Typing coalesces into one revisioned query, never an action in the
        // click mailbox. Only a player edit wakes the Lua projection.
        auto* Change=Bound(G,TEXT("OverlayLibrarySearch"),TEXT("OnTextChanged"));
        auto* Q=G.Guard(G.Pin(Change,UEdGraphSchema_K2::PN_Then),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayLibraryPublishing"))));
        Q=G.Set(Q,TEXT("OverlayLibraryQuery"),G.ToString(G.Pin(Change,TEXT("Text"))));
        Q=G.Set(Q,TEXT("OverlayLibraryQueryRevision"),G.Binary(TEXT("Add_IntInt"),G.Get(TEXT("OverlayLibraryQueryRevision")),InspectorInteger(G,1)));
        Q=Show(G,Q,TEXT("OverlayLibraryClear"),HasText(G,G.Get(TEXT("OverlayLibraryQuery"))));
        G.Chain(Q,G.Own(TEXT("OSPlus_NotifyIntent")));
        auto* Clear=Bound(G,TEXT("OverlayLibraryClear"),TEXT("OnClicked"));
        auto* Field=G.Get(TEXT("OverlayLibrarySearch"));
        auto* Erase=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),Field);
        auto* Cleared=G.Chain(G.Pin(Clear,UEdGraphSchema_K2::PN_Then),Erase);
        G.Chain(Cleared,G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),Field));
        for(auto& Tool:Tools)
        {
            auto* Click=Bound(G,Tool.Key,TEXT("OnClicked"));
            auto* Send=G.Own(TEXT("OSPlus_OverlayRequest")); G.Lit(Send,TEXT("Action"),*FString::FromInt(Tool.Code));
            G.Chain(G.Pin(Click,UEdGraphSchema_K2::PN_Then),Send);
        }
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetPersonal")));
        auto* E=G.Set(G.Start(),TEXT("OverlayBotTarget"),G.In(TEXT("BotTarget")));
        E=G.Enabled(E,G.Get(TEXT("OverlayMinus")),G.In(TEXT("Minus")));
        E=G.Enabled(E,G.Get(TEXT("OverlayPlus")),G.In(TEXT("Plus")));
        E=G.Enabled(E,G.Get(TEXT("OverlaySwap")),G.In(TEXT("Swap")));
        auto* Level=Concat(G,G.ToString(OverlayLocalized(G,TEXT("Lv. "),TEXT("Nv. "))),G.ToString(NumberText(G,G.In(TEXT("Level")))));
        E=G.SetText(E,TEXT("OverlayMyLevel"),G.FromString(Level));
        auto* Team=Concat(G,G.ToString(OverlayLocalized(G,TEXT("Team "),TEXT("Time "))),G.ToString(NumberText(G,G.In(TEXT("Team")))));
        auto* Switch=Concat(G,Team,G.ToString(OverlayLocalized(G,TEXT("   ·   Switch"),TEXT("   ·   Trocar"))));
        E=G.SetText(E,TEXT("OverlaySwapLabel"),G.FromString(Switch));
        auto* Tip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("OverlaySwap")));
        G.Link(OverlayLocalized(G,TEXT("Switch teams"),TEXT("Trocar de time")),G.Pin(Tip,TEXT("InToolTipText")));
        G.End(G.Chain(G.Chain(E,Tip),G.Own(TEXT("OSPlus_RefreshAccess"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetRosterArt")));
        auto* E=G.Start();
        for(int32 I=0;I<12;++I)
        {
            auto* B=G.Branch(E,Equal(G,G.In(TEXT("Index")),I));
            auto* Picture=Show(G,B->GetThenPin(),*RowName(TEXT("OverlayRosterArt"),I),G.Valid(G.In(TEXT("Data"))));
            G.End(InspectorPortrait(G,Picture,*RowName(TEXT("OverlayRosterFace"),I),G.In(TEXT("Data"))));
            E=B->GetElsePin();
        }
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetSetupMap")));
        auto* Available=G.Valid(G.In(TEXT("Data")));
        auto* E=Show(G,G.Start(),TEXT("OverlayMapArt"),Available);
        auto* HasMap=G.Branch(E,Available);
        G.End(G.SetText(HasMap->GetElsePin(),TEXT("OverlayMapName"),OverlayLocalized(G,TEXT("Practice"),TEXT("Treino"))));
        E=HasMap->GetThenPin();
        auto* Image=G.Call(UImage::StaticClass(),TEXT("SetBrushFromSoftTexture"),G.Get(TEXT("OverlayMapImage")));
        G.Link(G.Get(TEXT("Image"),UPMGameTerrainData::StaticClass(),G.In(TEXT("Data"))),G.Pin(Image,TEXT("SoftTexture")));
        G.Lit(Image,TEXT("bMatchSize"),TEXT("false"));
        E=G.Chain(E,Image);
        G.End(G.SetText(E,TEXT("OverlayMapName"),G.Get(TEXT("Name"),UPMGameTerrainData::StaticClass(),G.In(TEXT("Data")))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetLibrarySearch")));
        auto* E=G.Set(G.Start(),TEXT("OverlayLibraryPublishing"),nullptr,TEXT("true"));
        auto* Change=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(TEXT("OverlayLibrarySearch")));
        G.Link(G.FromString(G.In(TEXT("Value"))),G.Pin(Change,TEXT("InText")));
        E=G.Set(G.Chain(E,Change),TEXT("OverlayLibraryQuery"),G.In(TEXT("Value")));
        E=Show(G,E,TEXT("OverlayLibraryClear"),HasText(G,G.In(TEXT("Value"))));
        G.End(G.Set(E,TEXT("OverlayLibraryPublishing"),nullptr,TEXT("false")));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetLibraryView")));
        auto* E=G.Set(G.Start(),TEXT("OverlayPresetBusy"),nullptr,TEXT("false"));
        E=G.Set(E,TEXT("OverlayBrowsing"),nullptr,TEXT("true"));
        E=G.Set(E,TEXT("OverlayCanCopy"),nullptr,TEXT("false"));
        E=G.Set(E,TEXT("OverlaySetupLocal"),nullptr,TEXT("false"));
        E=G.Visible(E,G.Get(TEXT("OverlaySelectedSetup")),TEXT("Collapsed"));
        E=G.Visible(E,G.Get(TEXT("OverlayLibraryList")),TEXT("SelfHitTestInvisible"));
        E=G.Set(E,TEXT("OverlayLibraryCanPrev"),G.In(TEXT("CanPrev")));
        E=G.Set(E,TEXT("OverlayLibraryCanNext"),G.In(TEXT("CanNext")));
        E=G.Enabled(E,G.Get(TEXT("OverlayPreviousPage")),G.In(TEXT("CanPrev")));
        E=G.Enabled(E,G.Get(TEXT("OverlayNextPage")),G.In(TEXT("CanNext")));
        E=G.SetText(E,TEXT("OverlayLibraryCounter"),G.FromString(G.In(TEXT("Counter"))));
        E=G.SetText(E,TEXT("OverlayLibraryNotice"),G.FromString(G.In(TEXT("Notice"))));
        E=Show(G,E,TEXT("OverlayLibraryNotice"),HasText(G,G.In(TEXT("Notice"))));
        E=G.SetText(E,TEXT("OverlayLibraryEmpty"),G.FromString(G.In(TEXT("Empty"))));
        auto* NoRows=HasText(G,G.In(TEXT("Empty")));
        E=Show(G,E,TEXT("OverlayLibraryEmpty"),NoRows);
        auto* Height=G.Call(USizeBox::StaticClass(),TEXT("SetHeightOverride"),G.Get(TEXT("OverlayBrowseRack")));
        G.Link(SelectNumber(G,NoRows,112,InspectorInteger(G,360)),G.Pin(Height,TEXT("InHeightOverride")));
        E=G.Chain(E,Height);
        for(int32 I=0;I<6;++I)
            E=G.Visible(E,G.Get(*RowName(TEXT("OverlayLibraryRow"),I)),TEXT("Collapsed"));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetLibraryRow")));
        auto* E=G.Start();
        for(int32 I=0;I<6;++I)
        {
            auto Key=[I](const TCHAR* S){return RowName(S,I);};
            auto* Choice=G.Branch(E,Equal(G,G.In(TEXT("Index")),I));
            auto* ButtonRef=G.Get(*Key(TEXT("OverlayLibraryRow")));
            auto* On=G.Visible(Choice->GetThenPin(),ButtonRef,TEXT("Visible"));
            On=G.SetText(On,*Key(TEXT("OverlayLibraryTitle")),G.FromString(G.In(TEXT("Heading"))));
            On=G.SetText(On,*Key(TEXT("OverlayLibraryStats")),G.FromString(G.In(TEXT("Stats"))));
            On=G.SetText(On,*Key(TEXT("OverlayLibraryMapLabel")),G.FromString(G.In(TEXT("MapLabel"))));
            auto* Tip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),ButtonRef);
            auto* Line=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Concat_StrStr"));
            G.Link(G.In(TEXT("Heading")),G.Pin(Line,TEXT("A")));G.Lit(Line,TEXT("B"),TEXT("\n"));
            G.Link(G.FromString(Concat(G,Line->GetReturnValuePin(),G.In(TEXT("Stats")))),G.Pin(Tip,TEXT("InToolTipText")));
            On=G.Chain(On,Tip);
            for(int32 J=0;J<6;++J)
            {
                auto* Data=G.In(*RowName(TEXT("Face"),J+1));
                On=Show(G,On,*RowName(TEXT("OverlayLibraryFrame"),I*6+J),G.Valid(Data));
                On=InspectorPortrait(G,On,*RowName(TEXT("OverlayLibraryFace"),I*6+J),Data);
            }
            auto* Map=G.In(TEXT("Data"));
            auto* Ready=G.Branch(On,G.Valid(Map));
            G.End(G.Visible(Ready->GetElsePin(),G.Get(*Key(TEXT("OverlayLibraryMapFrame"))),TEXT("Collapsed")));
            auto* Art=G.Call(UImage::StaticClass(),TEXT("SetBrushFromSoftTexture"),G.Get(*Key(TEXT("OverlayLibraryMapArt"))));
            G.Link(G.Get(TEXT("Image"),UPMGameTerrainData::StaticClass(),Map),G.Pin(Art,TEXT("SoftTexture")));
            G.Lit(Art,TEXT("bMatchSize"),TEXT("false"));
            G.End(G.Visible(G.Chain(Ready->GetThenPin(),Art),G.Get(*Key(TEXT("OverlayLibraryMapFrame"))),TEXT("HitTestInvisible")));
            E=Choice->GetElsePin();
        }
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetLibraryActions")));
        auto* E=G.SetText(G.Start(),TEXT("OverlayDeleteFileLabel"),G.FromString(G.In(TEXT("DeleteCaption"))));
        E=G.SetText(E,TEXT("OverlayConfirmFileLabel"),G.FromString(G.In(TEXT("ConfirmCaption"))));
        E=G.SetText(E,TEXT("OverlayFilePath"),G.FromString(G.In(TEXT("FileHint"))));
        E=Show(G,E,TEXT("OverlayFilePath"),HasText(G,G.In(TEXT("FileHint"))));
        E=G.Enabled(E,G.Get(TEXT("OverlayRenameFile")),G.In(TEXT("AllowRename")));
        E=G.Enabled(E,G.Get(TEXT("OverlayDeleteFile")),G.In(TEXT("AllowDelete")));
        auto* Confirm=G.In(TEXT("ShowCancel"));
        E=G.Enabled(E,G.Get(TEXT("OverlayWrite")),G.Unary(TEXT("Not_PreBool"),Confirm));
        E=G.Enabled(E,G.Get(TEXT("OverlayFileActions")),G.Unary(TEXT("Not_PreBool"),Confirm));
        G.End(Show(G,E,TEXT("OverlayFileConfirm"),Confirm));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetSetupSharing")));
        auto* Creator=G.In(TEXT("CreatorLine"));
        auto* E=G.SetText(G.Start(),TEXT("OverlaySetupCreator"),G.FromString(Creator));
        auto* Tip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("OverlaySetupCreator")));
        G.Link(G.FromString(Creator),G.Pin(Tip,TEXT("InToolTipText")));
        E=Show(G,G.Chain(E,Tip),TEXT("OverlaySetupCreator"),HasText(G,Creator));
        auto* Code=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(TEXT("OverlayShareCode")));
        G.Link(G.FromString(G.In(TEXT("ShareCode"))),G.Pin(Code,TEXT("InText")));
        auto* Local=G.Get(TEXT("OverlaySetupLocal"));
        auto* HasCode=G.Binary(TEXT("BooleanAND"),Local,HasText(G,G.In(TEXT("ShareCode"))));
        E=Show(G,G.Chain(E,Code),TEXT("OverlayShareRow"),HasCode);
        E=G.Set(E,TEXT("OverlayCanCopy"),G.Binary(TEXT("BooleanAND"),HasCode,G.In(TEXT("AllowCopy"))));
        E=G.Enabled(E,G.Get(TEXT("OverlayCopyCode")),G.Get(TEXT("OverlayCanCopy")));
        G.End(Show(G,E,TEXT("OverlayExportFile"),G.Binary(TEXT("BooleanAND"),Local,G.Unary(TEXT("Not_PreBool"),HasCode))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetPresetName")));
        auto* Name=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(TEXT("OverlayPresetName")));
        G.Link(G.FromString(G.In(TEXT("Value"))),G.Pin(Name,TEXT("InText")));
        auto* E=G.Chain(G.Start(),Name);
        G.End(G.Chain(E,G.Call(UScrollBox::StaticClass(),TEXT("ScrollToStart"),G.Get(TEXT("OverlayPreviewScroll")))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetPresetView")));
        auto* E=G.Set(G.Start(),TEXT("OverlayPresetBusy"),G.In(TEXT("Applying")));
        for(auto Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("OverlayPresetHeading"),TEXT("Heading")),
            {TEXT("OverlayPresetDetail"),TEXT("Detail")},{TEXT("OverlayPresetNotice"),TEXT("Notice")},
            {TEXT("OverlaySaveFileLabel"),TEXT("SaveCaption")},{TEXT("OverlayLoadFileLabel"),TEXT("LoadCaption")},
            {TEXT("OverlayExportFileLabel"),TEXT("ExportCaption")}})
            E=G.SetText(E,Pair.Key,G.FromString(G.In(Pair.Value)));
        for(auto Pair:{TPair<const TCHAR*,const TCHAR*>(TEXT("OverlaySaveFile"),TEXT("AllowSave")),
            {TEXT("OverlayLoadFile"),TEXT("AllowLoad")},{TEXT("OverlayExportFile"),TEXT("AllowExport")}})
            E=G.Enabled(E,G.Get(Pair.Key),G.In(Pair.Value));
        E=G.Set(E,TEXT("OverlayBrowsing"),nullptr,TEXT("false"));
        E=G.Visible(E,G.Get(TEXT("OverlayLibraryList")),TEXT("Collapsed"));
        E=G.Visible(E,G.Get(TEXT("OverlaySelectedSetup")),TEXT("SelfHitTestInvisible"));
        auto* NewEntry=Equal(G,G.In(TEXT("SlotIndex")),0);
        auto* Received=Equal(G,G.In(TEXT("SlotIndex")),4);
        auto* Owned=G.Unary(TEXT("Not_PreBool"),G.Binary(TEXT("BooleanOR"),NewEntry,Received));
        E=G.Set(E,TEXT("OverlaySetupLocal"),Owned);
        E=G.Set(E,TEXT("OverlayCanCopy"),nullptr,TEXT("false"));
        E=G.Visible(E,G.Get(TEXT("OverlaySetupCreator")),TEXT("Collapsed"));
        E=G.Visible(E,G.Get(TEXT("OverlayShareRow")),TEXT("Collapsed"));
        E=Show(G,E,TEXT("OverlayRenameFile"),Owned);
        E=Show(G,E,TEXT("OverlayDeleteFile"),Owned);
        E=Show(G,E,TEXT("OverlayExportFile"),Owned);
        E=Show(G,E,TEXT("OverlayFileActions"),G.Unary(TEXT("Not_PreBool"),NewEntry));
        E=Show(G,E,TEXT("OverlayPresetNotice"),HasText(G,G.In(TEXT("Notice"))));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshOverlay"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetFilter")));
        auto* E=G.Set(G.Start(),TEXT("OverlayActiveOnly"),G.In(TEXT("OnlyEquipped")));
        E=G.Chain(E,G.Call(UScrollBox::StaticClass(),TEXT("ScrollToStart"),G.Get(TEXT("CatalogScroll"))));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshFilters"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,FindGraph(P,TEXT("OSPlus_RefreshSetup")));
        UK2Node_CallFunction* Apply=nullptr;
        auto Nodes=G.G->Nodes;
        for(auto Node:Nodes)
            if(auto* Call=Cast<UK2Node_CallFunction>(Node))
                if(Call->FunctionReference.GetMemberName()==TEXT("OSPlus_ApplyFilter"))Apply=Call;
        if(!Apply){Errors+=TEXT("Missing awakening filter");return false;}
        auto* Pin=G.Pin(Apply,TEXT("OnlyEquipped"));Pin->BreakAllPinLinks();
        G.Link(G.Get(TEXT("OverlayActiveOnly")),Pin);
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshAccess")));
        auto* Kind=G.Get(TEXT("ActiveKind"));
        auto* Awake=G.IsKind(Kind,2);
        auto* Presets=G.IsKind(Kind,8);
        auto* E=G.Visible(G.Start(),G.Get(TEXT("DesktopNavigation")),TEXT("Collapsed"));
        auto* Allowed=OverlayIdle(G);
        for(auto& Page:Pages)
        {
            auto* IsHere=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),G.IsKind(Kind,Page.Kind));
            auto* Can=G.Binary(TEXT("BooleanAND"),Allowed,G.Get(Page.Gate));
            E=G.Enabled(E,G.Get(Page.Key),G.Binary(TEXT("BooleanAND"),Can,G.Unary(TEXT("Not_PreBool"),IsHere)));
            E=G.SetText(E,*(FString(Page.Key)+TEXT("Label")),OverlayLocalized(G,Page.En,Page.Pt));
        }
        auto* Personal=G.Binary(TEXT("BooleanOR"),G.IsKind(Kind,1),Awake);
        auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));
        G.Link(G.Get(TEXT("OverlayBotTarget")),G.Pin(Empty,TEXT("InString")));
        E=Show(G,E,TEXT("OverlaySelf"),G.Binary(TEXT("BooleanAND"),Personal,Empty->GetReturnValuePin()));
        auto* BotChoice=G.Binary(TEXT("BooleanAND"),Personal,G.Unary(TEXT("Not_PreBool"),Empty->GetReturnValuePin()));
        auto* Title=G.Call(UTextBlock::StaticClass(),TEXT("GetText"),G.Get(TEXT("Title")));
        E=G.SetText(E,TEXT("Title"),SelectText(G,BotChoice,G.FromString(G.Get(TEXT("OverlayBotTarget"))),Title->GetReturnValuePin()));
        E=Show(G,E,TEXT("OverlayField"),G.Get(TEXT("OverlayHost")));
        E=Show(G,E,TEXT("OverlayConditions"),G.Get(TEXT("OverlayHost")));
        E=G.SetText(E,TEXT("OverlayRosterHeading"),OverlayLocalized(G,TEXT("LINEUP"),TEXT("ESCALAÇÃO")));
        E=G.SetText(E,TEXT("OverlayArenaLabel"),OverlayLocalized(G,TEXT("Set up"),TEXT("Configurar")));
        auto* OnPage=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),G.IsKind(Kind,3));
        E=G.Enabled(E,G.Get(TEXT("OverlaySetupQuick")),G.Binary(TEXT("BooleanAND"),Allowed,G.Unary(TEXT("Not_PreBool"),OnPage)));
        E=G.SetText(E,TEXT("BotPlaceLabel"),OverlayLocalized(G,TEXT("Reposition"),TEXT("Reposicionar")));
        E=Show(G,E,TEXT("Filters"),G.Binary(TEXT("BooleanOR"),Awake,G.Binary(TEXT("BooleanOR"),G.IsKind(Kind,1),G.IsKind(Kind,4))));
        E=Show(G,E,TEXT("AllButton"),Awake); E=Show(G,E,TEXT("EquippedButton"),Awake);
        E=G.SetText(E,TEXT("AllButtonLabel"),OverlayLocalized(G,TEXT("All"),TEXT("Todos")));
        E=G.SetText(E,TEXT("EquippedButtonLabel"),OverlayLocalized(G,TEXT("Equipped"),TEXT("Ativos")));
        E=G.Enabled(E,G.Get(TEXT("EquippedButton")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayActiveOnly"))));
        // The same amount of space is reserved for the two catalogs. The
        // awakening detail needs up to four lines, striker details need one.
        auto* Fit=G.Branch(E,Personal);
        auto* Sized=Fit->GetThenPin();
        for(auto* WidgetName:{TEXT("GridMaximum"),TEXT("InspectionSize")})
        {
            const bool Grid=FString(WidgetName)==TEXT("GridMaximum");
            auto* Pixels=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat"));
            G.Link(Awake,G.Pin(Pixels,TEXT("bPickA")));
            G.Lit(Pixels,TEXT("A"),Grid?TEXT("308"):TEXT("112"));
            G.Lit(Pixels,TEXT("B"),Grid?TEXT("356"):TEXT("64"));
            for(auto* Field:{TEXT("MinDesiredHeight"),TEXT("MaxDesiredHeight"),TEXT("HeightOverride")})
            {
                if(!Grid&&FString(Field)!=TEXT("HeightOverride"))continue;
                auto* Size=G.Call(USizeBox::StaticClass(),*(FString(TEXT("Set"))+Field),G.Get(WidgetName));
                G.Link(Pixels->GetReturnValuePin(),G.Pin(Size,*(FString(TEXT("In"))+Field)));
                Sized=G.Chain(Sized,Size);
            }
        }
        // Return the grid to its native map bounds when leaving My striker.
        auto* Clear=G.Chain(Fit->GetElsePin(),G.Call(USizeBox::StaticClass(),TEXT("ClearHeightOverride"),G.Get(TEXT("GridMaximum"))));
        auto* Continue=G.Call(UWidget::StaticClass(),TEXT("SetIsEnabled"),G.Get(TEXT("AllButton")));
        G.Link(Sized,Continue->GetExecPin());G.Link(Clear,Continue->GetExecPin());
        G.Link(G.Get(TEXT("OverlayActiveOnly")),G.Pin(Continue,TEXT("bInIsEnabled")));
        E=Continue->GetThenPin();
        auto* Only=G.Binary(TEXT("BooleanAND"),Awake,G.Get(TEXT("OverlayActiveOnly")));
        E=G.SetText(E,TEXT("NoResults"),SelectText(G,Only,OverlayLocalized(G,TEXT("No equipped matches"),TEXT("Nenhum ativo encontrado")),OverlayLocalized(G,TEXT("No results"),TEXT("Nenhum resultado"))));
        E=Show(G,E,TEXT("OverlaySetups"),G.Binary(TEXT("BooleanAND"),Presets,G.Get(TEXT("OverlayHost"))));
        for(auto& Tool:Tools)if(Tool.En)
            E=G.SetText(E,*(FString(Tool.Key)+TEXT("Label")),OverlayLocalized(G,Tool.En,Tool.Pt));
        E=G.Enabled(E,G.Get(TEXT("OverlaySetups")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("OverlayPresetBusy"))));
        auto* Details=G.Branch(E,Presets);
        G.End(Details->GetElsePin());
        E=G.Visible(Details->GetThenPin(),G.Get(TEXT("PickerBody")),TEXT("Collapsed"));
        E=G.SetText(E,TEXT("Title"),OverlayLocalized(G,TEXT("SAVED SETUPS"),TEXT("FORMAÇÕES SALVAS")));
        auto* Hint=G.Call(UEditableTextBox::StaticClass(),TEXT("SetHintText"),G.Get(TEXT("OverlayPresetName")));
        G.Link(OverlayLocalized(G,TEXT("Name this lineup"),TEXT("Nome da formação")),G.Pin(Hint,TEXT("InText")));
        E=G.Chain(E,Hint);
        auto* FindHint=G.Call(UEditableTextBox::StaticClass(),TEXT("SetHintText"),G.Get(TEXT("OverlayLibrarySearch")));
        G.Link(OverlayLocalized(G,TEXT("Search setups or paste a code"),TEXT("Busque treinos ou cole um código")),G.Pin(FindHint,TEXT("InText")));
        G.End(G.Chain(E,FindHint));
        if(!Check(G,Errors))return false;
    }
    return true;
}
}
