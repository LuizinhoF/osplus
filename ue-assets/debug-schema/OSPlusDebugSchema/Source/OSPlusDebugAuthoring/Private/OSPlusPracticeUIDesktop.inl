// Included by the existing authorer: this migration keeps the runtime mailbox
// and native-data contracts, replacing only the saved presentation/navigation.
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
namespace PracticeUI
{
UEdGraph* DesktopReset(UBlueprint* BP,const TCHAR* Name)
{
    auto* G=FindGraph(BP,Name); if(!G) return nullptr;
    const auto Nodes=G->Nodes;
    for(auto& N:Nodes) if(!Cast<UK2Node_FunctionEntry>(N.Get())&&!Cast<UK2Node_FunctionResult>(N.Get()))
        FBlueprintEditorUtils::RemoveNode(BP,N.Get(),true);
    return G;
}
UEdGraphPin* DesktopVisibility(Graph& G,UEdGraphPin* E,const TCHAR* Name,UEdGraphPin* Show,const TCHAR* Off=TEXT("Collapsed"))
{
    auto* B=G.Branch(E,Show);
    auto* On=G.Visible(B->GetThenPin(),G.Get(Name),TEXT("Visible"));
    auto* Hidden=G.Visible(B->GetElsePin(),G.Get(Name),Off);
    // Join through an explicit no-op state write; never bind two branch outputs
    // to a pure select, which would duplicate work during BP compilation.
    auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("ActiveKind"),G.BP->SkeletonGeneratedClass);
    G.Link(On,Join->GetExecPin()); G.Link(Hidden,Join->GetExecPin()); G.Link(G.Get(TEXT("ActiveKind")),G.Pin(Join,TEXT("ActiveKind")));
    return Join->GetThenPin();
}
FButtonStyle DesktopButtonStyle(bool Active=false,bool Tile=false)
{
    FButtonStyle S;
    S.SetNormal(Rounded(Active?FLinearColor(.025f,.12f,.13f):FLinearColor(.022f,.037f,.059f),
        Active?FLinearColor(.10f,.72f,.65f):FLinearColor(.075f,.12f,.17f),Active?2:1));
    S.SetHovered(Rounded(FLinearColor(.035f,.10f,.13f),FLinearColor(.16f,.85f,.74f),2));
    S.SetPressed(Rounded(FLinearColor(.028f,.16f,.17f),FLinearColor(.3f,1,.83f),2));
    S.SetDisabled(Rounded(FLinearColor(.013f,.023f,.038f),FLinearColor(.035f,.055f,.08f)));
    S.SetNormalPadding(Tile?FMargin(0):FMargin(5,8)); S.SetPressedPadding(S.NormalPadding);
    return S;
}
UEdGraphPin* DesktopStyle(Graph& G,UEdGraphPin* E,const TCHAR* WidgetName,bool Active,bool Tile=false)
{
    auto* C=G.Call(UButton::StaticClass(),TEXT("SetStyle"),G.Get(WidgetName));
    // SetStyle takes a by-reference struct: a default literal on the call pin
    // is not a valid input. Serialized BP defaults provide the owned value.
    G.Link(G.Get(Active?TEXT("DesktopActiveStyle"):TEXT("DesktopIdleStyle")),G.Pin(C,TEXT("InStyle"))); return G.Chain(E,C);
}
bool DesktopStyleDefaults(UBlueprint* BP,bool Tile,FString& Errors)
{
    for(int I=0;I<2;++I)
    {
        FButtonStyle Style=DesktopButtonStyle(I==1,Tile); FButtonStyle Defaults; FString Export;
        // A null delta compares enum fields against zero, omitting FixedRadius
        // even though the native outline constructor defaults to HalfHeight.
        FButtonStyle::StaticStruct()->ExportText(Export,&Style,&Defaults,nullptr,PPF_None,nullptr);
        if(!FBlueprintEditorUtils::AddMemberVariable(BP,I==1?TEXT("DesktopActiveStyle"):TEXT("DesktopIdleStyle"),Type(UEdGraphSchema_K2::PC_Struct,FButtonStyle::StaticStruct()),Export))
        { Errors+=TEXT("desktop style default declaration failed; "); return false; }
        // These are serialized display constants, unlike transient session state.
    }
    return true;
}
bool DesktopStylesValid(UBlueprint* BP,FString& Errors)
{
    auto* CDO=BP->GeneratedClass?BP->GeneratedClass->GetDefaultObject():nullptr;
    for(const TCHAR* Name:{TEXT("DesktopActiveStyle"),TEXT("DesktopIdleStyle")})
    {
        auto* Property=FindFProperty<FStructProperty>(BP->GeneratedClass,Name);
        if(!CDO||!Property||Property->Struct!=FButtonStyle::StaticStruct())
        { Errors+=TEXT("desktop serialized style missing; "); return false; }
        const auto* Style=Property->ContainerPtrToValuePtr<FButtonStyle>(CDO);
        for(const auto* Brush:{&Style->Normal,&Style->Hovered,&Style->Pressed,&Style->Disabled})
            if(Brush->OutlineSettings.RoundingType!=ESlateBrushRoundingType::FixedRadius||
                Brush->OutlineSettings.CornerRadii!=FVector4(2,2,2,2))
            { Errors+=TEXT("desktop serialized corner radius changed; "); return false; }
    }
    return true;
}
UEdGraphPin* DesktopStyleBranch(Graph& G,UEdGraphPin* E,const TCHAR* WidgetName,UEdGraphPin* Active,bool Tile=false)
{
    auto* B=G.Branch(E,Active); auto* A=DesktopStyle(G,B->GetThenPin(),WidgetName,true,Tile);
    auto* I=DesktopStyle(G,B->GetElsePin(),WidgetName,false,Tile);
    const TCHAR* Field=Tile?TEXT("ItemKind"):TEXT("ActiveKind");
    auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,Field,G.BP->SkeletonGeneratedClass);
    G.Link(A,Join->GetExecPin()); G.Link(I,Join->GetExecPin()); G.Link(G.Get(Field),G.Pin(Join,Field)); return Join->GetThenPin();
}
UEdGraphPin* DesktopText(Graph& G,UEdGraphPin* E,const TCHAR* W,const TCHAR* Value)
{
    auto* C=G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.Get(W)); G.Lit(C,TEXT("InText"),Value); return G.Chain(E,C);
}
bool DesktopTree(UWidgetBlueprint* P,UWidgetBlueprint* T,FString& Errors)
{
    auto* Tree=P->WidgetTree.Get(); auto* Original=Cast<UVerticalBox>(Tree->RootWidget);
    auto* Body=Cast<UVerticalBox>(Tree->FindWidget(TEXT("PopoverBody")));
    auto* Choices=Cast<UVerticalBox>(Tree->FindWidget(TEXT("ChoiceMenu")));
    if(!Original||!Body||!Choices||Tree->FindWidget(TEXT("DesktopNavigation"))) { Errors+=TEXT("desktop tree baseline missing or already migrated; "); return false; }
    auto* Canvas=Widget<UCanvasPanel>(Tree,TEXT("DesktopRoot")); Canvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible); Tree->RootWidget=Canvas;
    auto* Outside=Button(Tree,TEXT("OutsideDismiss"),TEXT("")); Outside->ClearChildren();
    auto Transparent=Outside->WidgetStyle;
    for(auto* Brush:{&Transparent.Normal,&Transparent.Hovered,&Transparent.Pressed,&Transparent.Disabled})
    { Brush->DrawAs=ESlateBrushDrawType::NoDrawType; Brush->TintColor=FLinearColor::Transparent; }
    Outside->SetStyle(Transparent); Outside->SetVisibility(ESlateVisibility::Collapsed);
    auto* OutsideSlot=Canvas->AddChildToCanvas(Outside); OutsideSlot->SetAnchors(FAnchors(0,0,1,1)); OutsideSlot->SetOffsets(FMargin(0)); OutsideSlot->SetZOrder(0);
    auto* PanelSlot=Canvas->AddChildToCanvas(Original); PanelSlot->SetAnchors(FAnchors(1,0)); PanelSlot->SetAlignment(FVector2D(1,0));
    PanelSlot->SetPosition(FVector2D(-24,44)); PanelSlot->SetAutoSize(true); PanelSlot->SetZOrder(1);
    auto* Nav=Widget<UHorizontalBox>(Tree,TEXT("DesktopNavigation"));
    const auto OldChildren=Body->GetAllChildren(); Body->ClearChildren();
    for(auto* Child:OldChildren)
    {
        Body->AddChildToVerticalBox(Child);
        if(Child->GetFName()==TEXT("Header")) Body->AddChildToVerticalBox(Nav)->SetPadding(FMargin(0,12,0,10));
    }
    const TCHAR* Buttons[]={TEXT("CharacterButton"),TEXT("AwakeningButton"),TEXT("MapButton"),TEXT("ShortcutsButton")};
    const TCHAR* Labels[]={TEXT("CHARACTERS"),TEXT("AWAKENINGS"),TEXT("MAPS"),TEXT("HOTKEYS")};
    for(int I=0;I<4;++I)
    {
        auto* B=Cast<UButton>(Tree->FindWidget(Buttons[I]));
        auto* L=B?Cast<UTextBlock>(B->GetChildAt(0)):nullptr;
        if(!B||!L) { Errors+=FString(TEXT("navigation button or label missing: "))+Buttons[I]+TEXT("; "); return false; }
        // Detached subtrees are outside FindWidget's traversal until reattached.
        // Resolve the label while still owned, then move the complete button.
        B->RemoveFromParent(); B->SetStyle(DesktopButtonStyle());
        L->SetText(FText::FromString(Labels[I])); L->SetFont(Font(11));
        auto* Slot=Nav->AddChildToHorizontalBox(B); Slot->SetPadding(FMargin(0,0,I==3?0:4,0));
        Slot->SetSize(FSlateChildSize(I==3?ESlateSizeRule::Automatic:ESlateSizeRule::Fill));
    }
    Choices->SetVisibility(ESlateVisibility::Collapsed); Tree->FindWidget(TEXT("Filters"))->SetVisibility(ESlateVisibility::Collapsed);
    auto* Shell=CastChecked<UBorder>(Tree->FindWidget(TEXT("Popover"))); Shell->SetBrush(Rounded(FLinearColor(.012f,.022f,.039f,.98f),FLinearColor(.09f,.16f,.21f)));
    Shell->SetBrushColor(FLinearColor::White); Shell->SetPadding(FMargin(16));
    auto* Title=CastChecked<UTextBlock>(Tree->FindWidget(TEXT("Title"))); Title->SetFont(Font(23,true));
    auto* Close=CastChecked<UButton>(Tree->FindWidget(TEXT("CloseButton"))); Close->SetStyle(DesktopButtonStyle());
    auto* CloseLabel=CastChecked<UTextBlock>(Tree->FindWidget(TEXT("CloseButtonLabel"))); CloseLabel->SetText(FText::FromString(TEXT("×"))); CloseLabel->SetFont(Font(18));
    CastChecked<UHorizontalBoxSlot>(Close->Slot)->SetVerticalAlignment(VAlign_Center);
    auto* Search=CastChecked<UEditableTextBox>(Tree->FindWidget(TEXT("Search"))); Search->SetHintText(FText::FromString(TEXT("Search characters")));
    auto SearchStyle=Search->WidgetStyle; SearchStyle.SetFont(Font(13)); SearchStyle.SetPadding(FMargin(10,8));
    SearchStyle.SetBackgroundImageNormal(Rounded(FLinearColor(.006f,.012f,.023f),FLinearColor(.05f,.085f,.12f)));
    SearchStyle.SetBackgroundImageHovered(Rounded(FLinearColor(.01f,.022f,.04f),FLinearColor(.1f,.22f,.26f)));
    SearchStyle.SetBackgroundImageFocused(Rounded(FLinearColor(.006f,.012f,.023f),FLinearColor(.1f,.65f,.59f)));
    Search->WidgetStyle=SearchStyle;
    auto* Grid=CastChecked<USizeBox>(Tree->FindWidget(TEXT("GridMaximum")));
    auto* Scroll=Tree->FindWidget(TEXT("CatalogScroll")); Scroll->RemoveFromParent();
    auto* Surface=Widget<UOverlay>(Tree,TEXT("CatalogSurface")); Grid->AddChild(Surface);
    auto* ScrollSlot=Surface->AddChildToOverlay(Scroll); ScrollSlot->SetHorizontalAlignment(HAlign_Fill); ScrollSlot->SetVerticalAlignment(VAlign_Fill);
    auto* Empty=Label(Tree,TEXT("NoResults"),TEXT("No matches. Try another search."),13); Empty->SetColorAndOpacity(FLinearColor(.52f,.63f,.71f));
    Empty->SetVisibility(ESlateVisibility::Collapsed); auto* EmptySlot=Surface->AddChildToOverlay(Empty);
    EmptySlot->SetHorizontalAlignment(HAlign_Center); EmptySlot->SetVerticalAlignment(VAlign_Center);
    auto* Inspection=CastChecked<USizeBox>(Tree->FindWidget(TEXT("InspectionSize"))); Inspection->SetHeightOverride(38);
    auto* Status=CastChecked<UTextBlock>(Tree->FindWidget(TEXT("StatusText"))); Status->SetMinDesiredWidth(400);
    const int32 StatusIndex=Body->GetChildIndex(Status); Status->RemoveFromParent();
    auto* StatusSize=Widget<USizeBox>(Tree,TEXT("StatusSize")); StatusSize->SetMinDesiredHeight(28); StatusSize->AddChild(Status);
    Body->InsertChildAt(StatusIndex,StatusSize);
    auto* Hint=CastChecked<UTextBlock>(Tree->FindWidget(TEXT("CloseHint"))); Hint->SetText(FText::FromString(TEXT("ESC  Close"))); Hint->SetFont(Font(10));
    Hint->SetColorAndOpacity(FLinearColor(.4f,.52f,.61f));
    auto* Keys=CastChecked<UTextBlock>(Tree->FindWidget(TEXT("ShortcutsText"))); Keys->SetFont(Font(14));
    Keys->SetText(FText::FromString(TEXT("CTRL + F10      Switch team\n\nCTRL + F11      Cycle awakenings\n\nESC                     Close this panel")));
    CastChecked<UVerticalBoxSlot>(Keys->Slot)->SetPadding(FMargin(4,16,0,20));
    auto* TileTree=T->WidgetTree.Get(); auto* Column=CastChecked<UVerticalBox>(TileTree->FindWidget(TEXT("TileColumn")));
    auto* Mark=CastChecked<UTextBlock>(TileTree->FindWidget(TEXT("EquippedMark"))); Mark->RemoveFromParent(); Mark->SetFont(Font(8));
    auto* Name=CastChecked<UTextBlock>(TileTree->FindWidget(TEXT("MapName"))); Name->SetFont(Font(11));
    CastChecked<UVerticalBoxSlot>(Name->Slot)->SetPadding(FMargin(0,4,0,2));
    auto* DescriptionSize=Widget<USizeBox>(TileTree,TEXT("TileDescriptionSize")); DescriptionSize->SetHeightOverride(96);
    DescriptionSize->SetVisibility(ESlateVisibility::Collapsed); DescriptionSize->SetClipping(EWidgetClipping::ClipToBoundsAlways);
    Column->AddChildToVerticalBox(DescriptionSize)->SetPadding(FMargin(5,4,5,4));
    auto* Description=Label(TileTree,TEXT("TileDescription"),TEXT(""),12); Description->SetAutoWrapText(true);
    Description->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f)); DescriptionSize->AddChild(Description);
    Column->AddChildToVerticalBox(Mark)->SetHorizontalAlignment(HAlign_Center);
    return true;
}
bool DesktopFunctions(UWidgetBlueprint* P,UWidgetBlueprint* T,FString& Errors)
{
    if(!DesktopStyleDefaults(P,false,Errors)||!DesktopStyleDefaults(T,true,Errors)) return false;
    State(P,TEXT("VisibleItemCount"),Int()); Declare(P,TEXT("OSPlus_Navigate"),{{TEXT("Kind"),Byte()}});
    Declare(P,TEXT("OSPlus_RefreshDesktop"),{});
    Declare(P,TEXT("OSPlus_RestorePickerFocus"),{});
    if(!Compile(P,Errors)||!Compile(T,Errors)) return false;
    {
        Graph G(T,DesktopReset(T,TEXT("OSPlus_UpdateTilePresentation"))); auto* Kind=G.Get(TEXT("ItemKind"));
        auto* Map=G.IsKind(Kind,4); auto* Awakening=G.IsKind(Kind,2); auto* Wide=G.Binary(TEXT("BooleanOR"),Map,Awakening); auto* E=G.Start();
        E=TileDimension(G,E,TEXT("TileSize"),TEXT("SetWidthOverride"),190,74,Wide);
        E=TileDimension(G,E,TEXT("TileSize"),TEXT("SetHeightOverride"),144,106,Map);
        auto* B=G.Branch(E,Awakening); auto* Height=G.Call(USizeBox::StaticClass(),TEXT("SetHeightOverride"),G.Get(TEXT("TileSize"))); G.Lit(Height,TEXT("InHeightOverride"),TEXT("232"));
        auto* Next=G.Call(USizeBox::StaticClass(),TEXT("SetWidthOverride"),G.Get(TEXT("IconSize")));
        G.Link(G.Chain(B->GetThenPin(),Height),Next->GetExecPin()); G.Link(B->GetElsePin(),Next->GetExecPin());
        auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat")); G.Lit(Select,TEXT("A"),TEXT("180")); G.Lit(Select,TEXT("B"),TEXT("64")); G.Link(Map,G.Pin(Select,TEXT("bPickA"))); G.Link(Select->GetReturnValuePin(),G.Pin(Next,TEXT("InWidthOverride"))); E=Next->GetThenPin();
        E=TileDimension(G,E,TEXT("IconSize"),TEXT("SetHeightOverride"),92,64,Map);
        E=G.SetText(E,TEXT("MapName"),G.Get(TEXT("DisplayName"))); E=G.Visible(E,G.Get(TEXT("MapName")),TEXT("HitTestInvisible"));
        E=G.SetText(E,TEXT("TileDescription"),G.Get(TEXT("ItemDescription")));
        auto* Desc=G.Branch(E,Awakening); auto* On=G.Visible(Desc->GetThenPin(),G.Get(TEXT("TileDescriptionSize")),TEXT("HitTestInvisible")); auto* Off=G.Visible(Desc->GetElsePin(),G.Get(TEXT("TileDescriptionSize")),TEXT("Collapsed"));
        auto* Style=G.Own(TEXT("OSPlus_SetEquipped")); G.Link(On,Style->GetExecPin()); G.Link(Off,Style->GetExecPin()); G.Link(G.Get(TEXT("Equipped")),G.Pin(Style,TEXT("Value"))); G.End(Style->GetThenPin());
        if(!Check(G,Errors)) return false;
    }
    {
        Graph G(T,DesktopReset(T,TEXT("OSPlus_SetEquipped"))); auto* E=G.Set(G.Start(),TEXT("Equipped"),G.In(TEXT("Value")));
        E=DesktopStyleBranch(G,E,TEXT("TileButton"),G.In(TEXT("Value")),true);
        auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString")); G.Lit(Select,TEXT("A"),TEXT("ACTIVE")); G.Lit(Select,TEXT("B"),TEXT("CURRENT")); G.Link(G.IsKind(G.Get(TEXT("ItemKind")),2),G.Pin(Select,TEXT("bPickA")));
        E=G.SetText(E,TEXT("EquippedMark"),G.FromString(Select->GetReturnValuePin()));
        auto* B=G.Branch(E,G.In(TEXT("Value"))); G.End(G.Visible(B->GetThenPin(),G.Get(TEXT("EquippedMark")),TEXT("HitTestInvisible")));
        G.End(G.Visible(B->GetElsePin(),G.Get(TEXT("EquippedMark")),TEXT("Hidden"))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(T,DesktopReset(T,TEXT("OSPlus_SetFont"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("FontObject"))));
        for(const TCHAR* N:{TEXT("EquippedMark"),TEXT("MapName"),TEXT("TileDescription")}) E=FontForText(G,E,N,G.In(TEXT("FontObject")));
        G.End(E); if(!Check(G,Errors)) return false;
    }
    if(!Compile(T,Errors)) return false;
    {
        Graph G(P,DesktopReset(P,TEXT("OSPlus_RefreshMapView"))); G.End(G.Start()); if(!Check(G,Errors)) return false;
        Graph R(P,DesktopReset(P,TEXT("OSPlus_RefreshFilters"))); auto* E=R.Chain(R.Start(),R.Own(TEXT("OSPlus_ClearInspection"))); R.End(R.Chain(E,R.Own(TEXT("OSPlus_RefreshDesktop")))); if(!Check(R,Errors)) return false;
    }
    {
        Graph G(P,FindGraph(P,TEXT("OSPlus_RefreshDesktop"))); auto* E=G.Set(G.Start(),TEXT("EquippedOnly"),nullptr,TEXT("false"));
        E=G.Visible(E,G.Get(TEXT("ChoiceMenu")),TEXT("Collapsed")); E=G.Visible(E,G.Get(TEXT("Filters")),TEXT("Collapsed"));
        E=G.Visible(E,G.Get(TEXT("DesktopNavigation")),TEXT("Visible"));
        E=DesktopVisibility(G,E,TEXT("OutsideDismiss"),G.Get(TEXT("IsOpen")));
        E=DesktopVisibility(G,E,TEXT("Popover"),G.Get(TEXT("IsOpen")));
        auto* Kind=G.Get(TEXT("ActiveKind"));
        const TCHAR* Titles[]={TEXT("CHARACTERS"),TEXT("AWAKENINGS"),TEXT("SHORTCUTS"),TEXT("MAPS")};
        const TCHAR* Buttons[]={TEXT("CharacterButton"),TEXT("AwakeningButton"),TEXT("ShortcutsButton"),TEXT("MapButton")};
        for(int I=1;I<=4;++I) E=DesktopStyleBranch(G,E,Buttons[I-1],G.IsKind(Kind,I));
        auto* Keys=G.IsKind(Kind,3); auto* Awake=G.IsKind(Kind,2);
        auto* Searchable=G.Binary(TEXT("BooleanOR"),G.IsKind(Kind,1),G.IsKind(Kind,4));
        E=DesktopVisibility(G,E,TEXT("PickerBody"),G.Unary(TEXT("Not_PreBool"),Keys));
        E=DesktopVisibility(G,E,TEXT("ShortcutsText"),Keys); E=DesktopVisibility(G,E,TEXT("Search"),Searchable);
        E=DesktopVisibility(G,E,TEXT("InspectionSize"),Searchable);
        E=DesktopVisibility(G,E,TEXT("Characters"),G.IsKind(Kind,1)); E=DesktopVisibility(G,E,TEXT("Awakenings"),Awake); E=DesktopVisibility(G,E,TEXT("Maps"),G.IsKind(Kind,4));
        E=TileDimension(G,E,TEXT("GridMaximum"),TEXT("SetMaxDesiredHeight"),244,370,Awake);
        E=TileDimension(G,E,TEXT("GridMaximum"),TEXT("SetMinDesiredHeight"),244,330,Awake);
        auto* Hint=G.Call(UEditableTextBox::StaticClass(),TEXT("SetHintText"),G.Get(TEXT("Search")));
        auto* S=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString")); G.Lit(S,TEXT("A"),TEXT("Search maps")); G.Lit(S,TEXT("B"),TEXT("Search characters")); G.Link(G.IsKind(Kind,4),G.Pin(S,TEXT("bPickA"))); G.Link(G.FromString(S->GetReturnValuePin()),G.Pin(Hint,TEXT("InText"))); E=G.Chain(E,Hint);
        E=G.Set(E,TEXT("VisibleItemCount"),nullptr,TEXT("0"));
        for(const TCHAR* Box:{TEXT("Characters"),TEXT("Awakenings"),TEXT("Maps")})
        {
            auto* Loop=G.ForEach(E,G.Children(Box)); auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),T->GeneratedClass);
            auto* Apply=G.Call(T->GeneratedClass,TEXT("OSPlus_ApplyFilter"),Child); G.Lit(Apply,TEXT("OnlyEquipped"),TEXT("false"));
            if(FString(Box)!=TEXT("Awakenings")) G.Link(G.ToString(G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(TEXT("Search")))->GetReturnValuePin()),G.Pin(Apply,TEXT("SearchText")));
            auto* Body=G.Chain(G.Pin(Loop,TEXT("LoopBody")),Apply);
            // The catalog can be populated before Slate constructs a tile.
            // GetVisibility reads saved UMG state; IsVisible requires a cached
            // Slate widget and would falsely report an empty new catalog.
            auto* Count=G.Branch(Body,G.Binary(TEXT("BooleanAND"),G.IsKind(G.Call(UWidget::StaticClass(),TEXT("GetVisibility"),Child)->GetReturnValuePin(),0),G.Binary(TEXT("EqualEqual_ByteByte"),Kind,G.Get(TEXT("ItemKind"),T->GeneratedClass,Child))));
            auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt")); G.Link(G.Get(TEXT("VisibleItemCount")),G.Pin(Add,TEXT("A"))); G.Lit(Add,TEXT("B"),TEXT("1"));
            G.Set(Count->GetThenPin(),TEXT("VisibleItemCount"),Add->GetReturnValuePin()); E=G.Pin(Loop,TEXT("Completed"));
        }
        auto* Zero=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt")); G.Link(G.Get(TEXT("VisibleItemCount")),G.Pin(Zero,TEXT("A"))); G.Lit(Zero,TEXT("B"),TEXT("0"));
        E=DesktopVisibility(G,E,TEXT("NoResults"),G.Binary(TEXT("BooleanAND"),Searchable,Zero->GetReturnValuePin()));
        for(int I=1;I<=4;++I)
        {
            auto* B=G.Branch(E,G.IsKind(Kind,I)); G.End(DesktopText(G,B->GetThenPin(),TEXT("Title"),Titles[I-1])); E=B->GetElsePin();
        }
        G.End(E); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(P,FindGraph(P,TEXT("OSPlus_Navigate"))); auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen"))); E=G.Guard(E,G.Get(TEXT("CanOpen")));
        for(int I=1;I<=4;++I)
        {
            if(I==3) continue;
            auto* Match=G.IsKind(G.In(TEXT("Kind")),I);
            if(I==1) Match=G.Binary(TEXT("BooleanOR"),Match,G.IsKind(G.In(TEXT("Kind")),0));
            const TCHAR* Capability=I==1?TEXT("CanChooseCharacter"):(I==2?TEXT("CanChooseAwakening"):TEXT("CanChooseMap"));
            E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Match),G.Get(Capability)));
        }
        E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingBusy")))); E=G.Chain(E,G.Own(TEXT("OSPlus_ClearInspection")));
        auto* Default=G.Branch(E,G.IsKind(G.In(TEXT("Kind")),0));
        auto* Reset=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(TEXT("Search")));
        G.Link(G.Set(Default->GetThenPin(),TEXT("ActiveKind"),nullptr,TEXT("1")),Reset->GetExecPin()); G.Link(G.Set(Default->GetElsePin(),TEXT("ActiveKind"),G.In(TEXT("Kind"))),Reset->GetExecPin());
        E=Reset->GetThenPin(); E=G.Chain(E,G.Call(UScrollBox::StaticClass(),TEXT("ScrollToStart"),G.Get(TEXT("CatalogScroll")))); E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshFilters")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RestorePickerFocus")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(P,FindGraph(P,TEXT("OSPlus_RestorePickerFocus"))); auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));
        E=G.Guard(E,G.Get(TEXT("CanOpen"))); E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC"))));
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_ObjectObject"),G.Get(TEXT("SessionPC")),G.Call(UUserWidget::StaticClass(),TEXT("GetOwningPlayer"),G.Self)->GetReturnValuePin()));
        auto* Mode=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetInputMode_UIOnlyEx"));
        G.Link(G.Get(TEXT("SessionPC")),G.Pin(Mode,TEXT("PlayerController"))); G.Link(G.Self,G.Pin(Mode,TEXT("InWidgetToFocus")));
        G.Lit(Mode,TEXT("bFlushInput"),TEXT("true")); E=G.Chain(E,Mode);
        auto* Search=G.Binary(TEXT("BooleanOR"),G.IsKind(G.Get(TEXT("ActiveKind")),1),G.IsKind(G.Get(TEXT("ActiveKind")),4));
        auto* B=G.Branch(E,Search); G.End(G.Chain(B->GetThenPin(),G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),G.Get(TEXT("Search")))));
        G.End(G.Chain(B->GetElsePin(),G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),G.Self))); if(!Check(G,Errors)) return false;
    }
    // A native character replacement can rebuild its HUD/input while this
    // panel stays open. Restore our focus once, only after the matching intent
    // is acknowledged. Closed/interrupted or unrelated updates never do so.
    {
        auto* Cancel=OneCall(P,TEXT("OSPlus_ConfirmItem"),TEXT("OSPlus_CancelPending"));
        if(!Cancel||!Cancel->GetExecPin()||Cancel->GetExecPin()->LinkedTo.Num()!=1) { Errors+=TEXT("matching selection acknowledgment missing; "); return false; }
        Graph G(P,FindGraph(P,TEXT("OSPlus_ConfirmItem"))); auto* Before=Cancel->GetExecPin()->LinkedTo[0]; Before->BreakLinkTo(Cancel->GetExecPin());
        auto* Matching=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("PendingBusy")),G.Binary(TEXT("EqualEqual_IntInt"),G.Get(TEXT("PendingRevision")),G.Get(TEXT("SessionRevision"))));
        auto* B=G.Branch(Before,Matching); G.Link(G.Chain(B->GetThenPin(),G.Own(TEXT("OSPlus_RestorePickerFocus"))),Cancel->GetExecPin()); G.Link(B->GetElsePin(),Cancel->GetExecPin());
        if(!Check(G,Errors)) return false;
    }
    // Keep admitted entry and saved-cursor capture. Only category navigation is
    // immediate: it does not write or clear the Lua operation mailbox.
    for(auto& N:Events(P)->Nodes) if(auto* Event=Cast<UK2Node_ComponentBoundEvent>(N.Get()))
    {
        if(Event->DelegatePropertyName!=TEXT("OnClicked")) continue;
        if(Event->ComponentPropertyName!=TEXT("CharacterButton")&&Event->ComponentPropertyName!=TEXT("AwakeningButton")&&Event->ComponentPropertyName!=TEXT("MapButton")&&Event->ComponentPropertyName!=TEXT("ShortcutsButton")) continue;
        auto* Then=Event->FindPin(UEdGraphSchema_K2::PN_Then); auto* Old=Then&&Then->LinkedTo.Num()==1?Cast<UK2Node_CallFunction>(Then->LinkedTo[0]->GetOwningNode()):nullptr;
        if(!Old||Old->FunctionReference.GetMemberName()!=TEXT("OSPlus_RequestOpen")) { Errors+=TEXT("unexpected category event seam; "); return false; }
        Old->SetFromFunction(P->SkeletonGeneratedClass->FindFunctionByName(TEXT("OSPlus_Navigate"))); Old->ReconstructNode();
    }
    {
        Graph G(P,Events(P)); auto* Click=Bound(G,TEXT("OutsideDismiss"),TEXT("OnClicked")); auto* Close=G.Own(TEXT("OSPlus_Close")); G.Lit(Close,TEXT("RestoreGameplay"),TEXT("true")); G.Chain(G.Pin(Click,UEdGraphSchema_K2::PN_Then),Close); if(!Check(G,Errors)) return false;
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_Open"),TEXT("OSPlus_Close")})
    {
        Graph G(P,FindGraph(P,Fn)); auto* Start=G.Start(); if(!Start||Start->LinkedTo.Num()!=1) { Errors+=TEXT("open/close seam missing; "); return false; }
        auto* Next=Start->LinkedTo[0]; Start->BreakLinkTo(Next);
        // Close must collapse the shield even when its controller has retired.
        if(FString(Fn)==TEXT("OSPlus_Close")) G.Link(G.Visible(Start,G.Get(TEXT("OutsideDismiss")),TEXT("Collapsed")),Next);
        else G.Link(Start,Next);
        if(!Check(G,Errors)) return false;
    }
    {
        // Replace only Open's final refresh/focus tail, after admission, cursor
        // capture and UIOnly mode have already succeeded.
        auto* Refresh=OneCall(P,TEXT("OSPlus_Open"),TEXT("OSPlus_RefreshFilters"));
        if(!Refresh||Refresh->GetThenPin()->LinkedTo.Num()!=1) { Errors+=TEXT("admitted open tail missing; "); return false; }
        Graph G(P,FindGraph(P,TEXT("OSPlus_Open"))); Refresh->GetThenPin()->BreakAllPinLinks();
        auto* E=G.Visible(Refresh->GetThenPin(),G.Get(TEXT("OutsideDismiss")),TEXT("Visible"));
        auto* Navigate=G.Own(TEXT("OSPlus_Navigate")); G.Link(G.In(TEXT("Kind")),G.Pin(Navigate,TEXT("Kind"))); G.End(G.Chain(E,Navigate)); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(P,DesktopReset(P,TEXT("OSPlus_SetFonts"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("BodyFont")))); E=G.Guard(E,G.Valid(G.In(TEXT("HeadingFont")))); E=G.Set(E,TEXT("BodyFont"),G.In(TEXT("BodyFont")));
        TArray<UWidget*> Widgets; P->WidgetTree->GetAllWidgets(Widgets);
        for(auto* W:Widgets) if(Cast<UTextBlock>(W)) E=FontForText(G,E,*W->GetName(),G.In(W->GetFName()==TEXT("Title")?TEXT("HeadingFont"):TEXT("BodyFont")));
        E=FontForSearch(G,E,G.In(TEXT("BodyFont")));
        for(const TCHAR* Box:{TEXT("Characters"),TEXT("Awakenings"),TEXT("Maps")})
        { auto* Loop=G.ForEach(E,G.Children(Box)); auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),T->GeneratedClass); auto* Set=G.Call(T->GeneratedClass,TEXT("OSPlus_SetFont"),Child); G.Link(G.In(TEXT("BodyFont")),G.Pin(Set,TEXT("FontObject"))); G.Chain(G.Pin(Loop,TEXT("LoopBody")),Set); E=G.Pin(Loop,TEXT("Completed")); }
        G.End(E); if(!Check(G,Errors)) return false;
    }
    // Blank panel space must consume the click and explicitly retain focus in
    // this widget. Otherwise Slate can select a native HUD ancestor as focus.
    {
        auto* Signature=UUserWidget::StaticClass()->FindFunctionByName(TEXT("OnMouseButtonDown"));
        auto* Return=Signature?CastField<FStructProperty>(Signature->GetReturnProperty()):nullptr;
        FEdGraphPinType ReplyType;
        if(!Return||!GetDefault<UEdGraphSchema_K2>()->ConvertPropertyToPinType(Return,ReplyType)||FindGraph(P,TEXT("OnMouseButtonDown")))
        { Errors+=TEXT("native mouse override signature missing or already supplied; "); return false; }
        auto* FG=FBlueprintEditorUtils::CreateNewGraph(P,TEXT("OnMouseButtonDown"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
        FBlueprintEditorUtils::AddFunctionGraph(P,FG,false,UUserWidget::StaticClass()); Graph G(P,FG);
        auto* Reply=G.Pin(G.Result,Return->GetFName());
        if(!G.Entry||!G.Result||!Reply||Reply->PinType!=ReplyType||!G.Start()) { Errors+=TEXT("mouse override pins incomplete; ")+G.Errors; return false; }
        auto* B=G.Branch(G.Start(),G.Get(TEXT("IsOpen"))); G.End(B->GetElsePin(),G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled"))->GetReturnValuePin());
        auto* Focus=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetUserFocus")); G.Link(G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin(),G.Pin(Focus,TEXT("Reply"))); G.Link(G.Self,G.Pin(Focus,TEXT("FocusWidget"))); G.Lit(Focus,TEXT("bInAllUsers"),TEXT("false"));
        FGraphNodeCreator<UK2Node_FunctionResult> C(*FG); auto* R=C.CreateNode(); R->FunctionReference=G.Result->FunctionReference; C.Finalize();
        G.Link(B->GetThenPin(),G.Pin(R,UEdGraphSchema_K2::PN_Execute)); G.Link(Focus->GetReturnValuePin(),G.Pin(R,UEdGraphSchema_K2::PN_ReturnValue)); if(!Check(G,Errors)) return false;
    }
    return Compile(T,Errors)&&Compile(P,Errors);
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePracticeUIDesktop()
{
    using namespace PracticeUI;
    auto* P=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* T=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(!P||!T||!FindGraph(P,TEXT("OSPlus_AddMap"))||!NewGameInputParameters(OneCall(P,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameAndUIEx")))) return TEXT("ERROR: map-enabled cursor-compatible baseline required.");
    if(FindGraph(P,TEXT("OSPlus_Navigate"))) return TEXT("UNCHANGED: desktop migration exists. Run TestPracticeUIDesktop.");
    FString Errors;
    if(!DesktopTree(P,T,Errors)||!DesktopFunctions(P,T,Errors)||!DesktopStylesValid(P,Errors)||!DesktopStylesValid(T,Errors)) return TEXT("ERROR desktop migration: ")+Errors;
    if(!Save(T)||!Save(P)) return TEXT("ERROR saving desktop widgets.");
    return TEXT("UPGRADED persistent navigation, complete focus boundary, searchable catalogs and named native-art cards. Run TestPracticeUIDesktop.");
}

namespace PracticeUI
{
struct OptionsLabel
{
    const TCHAR* Widget;
    const TCHAR* English;
    const TCHAR* Portuguese;
};
const OptionsLabel OptionsLabels[] = {
    {TEXT("EntryButtonLabel"), TEXT("OPTIONS"), TEXT("OPÇÕES")},
    {TEXT("ShortcutsText"),
        TEXT("CTRL + F10      Switch team\n\nCTRL + F11      Cycle awakenings\n\nESC                     Close this panel"),
        TEXT("CTRL + F10      Trocar de time\n\nCTRL + F11      Alternar despertares\n\nESC                     Fechar este painel")},
    {TEXT("CloseHint"), TEXT("ESC  Close"), TEXT("ESC  Fechar")},
};
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePracticeUIOptions()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker")));
    if(!Picker||!FindGraph(Picker,TEXT("OSPlus_Navigate"))) return TEXT("ERROR: desktop picker required before Options extension.");
    if(FindGraph(Picker,TEXT("OSPlus_SetOptionsLanguage")))
    {
        const FString Controls=TestPracticeUIOptions();
        return Controls.StartsWith(TEXT("PASS"))?TEXT("UNCHANGED: ")+Controls:TEXT("ERROR existing Options extension: ")+Controls;
    }
    for(const auto& Label:OptionsLabels)
        if(!Cast<UTextBlock>(Picker->WidgetTree->FindWidget(Label.Widget))) return FString(TEXT("ERROR: Options display label missing: "))+Label.Widget;
    // Retain object names and all input/navigation graphs. Only display values
    // cross this seam; the adapter supplies the game's selected text language.
    for(const auto& Label:OptionsLabels)
        CastChecked<UTextBlock>(Picker->WidgetTree->FindWidget(Label.Widget))->SetText(FText::FromString(Label.English));
    Declare(Picker,TEXT("OSPlus_SetOptionsLanguage"),{{TEXT("BrazilianPortuguese"),Bool()}});
    FString Errors;
    if(!Compile(Picker,Errors)) return TEXT("ERROR Options declaration: ")+Errors;
    Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_SetOptionsLanguage"))); auto* E=G.Start();
    for(const auto& Label:OptionsLabels)
    {
        auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));
        G.Lit(Select,TEXT("A"),Label.Portuguese); G.Lit(Select,TEXT("B"),Label.English);
        G.Link(G.In(TEXT("BrazilianPortuguese")),G.Pin(Select,TEXT("bPickA")));
        E=G.SetText(E,Label.Widget,G.FromString(Select->GetReturnValuePin()));
    }
    G.End(E);
    if(!Check(G,Errors)||!Compile(Picker,Errors)) return TEXT("ERROR Options display graph: ")+Errors;
    const FString Controls=TestPracticeUIOptions();
    if(!Controls.StartsWith(TEXT("PASS"))) return TEXT("ERROR Options extension not saved: ")+Controls;
    if(!Save(Picker)) return TEXT("ERROR saving Options picker.");
    return TEXT("UPGRADED localized Options entry and native-menu-compatible shortcuts. ")+Controls;
}
