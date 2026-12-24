// Included inside PracticeBotUI. Only reflow the contents of a tile; the
// catalog owns sections, click targets and filters. Never duplicate the async icon.
bool PracticeDockTiles(UWidgetBlueprint* P,UWidgetBlueprint* T,FString& Errors)
{
    auto* Tree=T?T->WidgetTree.Get():nullptr;
    auto* Column=Tree?Cast<UVerticalBox>(Tree->FindWidget(TEXT("TileColumn"))):nullptr;
    auto* Title=Tree?Cast<UTextBlock>(Tree->FindWidget(TEXT("MapName"))):nullptr;
    auto* Badge=Tree?Cast<UTextBlock>(Tree->FindWidget(TEXT("EquippedMark"))):nullptr;
    auto* Content=Column?Cast<UButtonSlot>(Column->Slot):nullptr;
    auto* Caption=Title?Cast<UVerticalBoxSlot>(Title->Slot):nullptr;
    if(!P||!P->GeneratedClass||!Content||!Caption||!Badge||
       !FindGraph(T,TEXT("OSPlus_UpdateTilePresentation"))||!FindGraph(T,TEXT("OSPlus_SetEquipped")))
    {
        Errors+=TEXT("Practice tile layout or presentation functions missing; ");
        return false;
    }

    auto* IconFrame=Tree->FindWidget(TEXT("IconSize"));
    auto* ButtonWidget=CastChecked<UButton>(Column->GetParent());
    auto* Horizontal=Widget<UHorizontalBox>(Tree,TEXT("CatalogItem"));
    Column->RemoveFromParent();
    Content=CastChecked<UButtonSlot>(ButtonWidget->AddChild(Horizontal));
    auto* Left=Training::Put(Horizontal,Column,true);
    Left->SetVerticalAlignment(VAlign_Fill);
    auto* Info=Widget<USizeBox>(Tree,TEXT("AwakeSummary"));
    Info->SetWidthOverride(208);
    Info->SetVisibility(ESlateVisibility::Collapsed);
    Training::Put(Horizontal,Info,false,8);
    auto* Words=Widget<UVerticalBox>(Tree,TEXT("AwakeText"));
    Info->AddChild(Words);
    auto* Name=Label(Tree,TEXT("AwakeName"),TEXT(""),12);
    Name->SetJustification(ETextJustify::Left);
    Name->SetAutoWrapText(true);Name->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Name->SetClipping(EWidgetClipping::ClipToBounds);
    Words->AddChildToVerticalBox(Name);
    auto* State=Label(Tree,TEXT("AwakeState"),TEXT(""),10);
    State->SetJustification(ETextJustify::Left);
    State->SetColorAndOpacity(Training::Mint);
    Words->AddChildToVerticalBox(State);
    Horizontal->SetVisibility(ESlateVisibility::HitTestInvisible);
    CastChecked<UVerticalBoxSlot>(IconFrame->Slot)->SetVerticalAlignment(VAlign_Center);

    // Reserve the badge's own line even when hidden. Fill the width of the
    // card rather than constraining a long awakening name to its 64px icon.
    Content->SetHorizontalAlignment(HAlign_Fill);
    Content->SetVerticalAlignment(VAlign_Fill);
    Content->SetPadding(FMargin(5,4));
    Caption->SetHorizontalAlignment(HAlign_Fill);
    Caption->SetVerticalAlignment(VAlign_Center);
    Caption->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Caption->SetPadding(FMargin(0,2));
    Title->SetClipping(EWidgetClipping::ClipToBounds);
    Title->SetJustification(ETextJustify::Center);
    Title->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);

    {
        Graph G(T,Reset(T,TEXT("OSPlus_ApplyFilter")));
        auto* Heading=G.IsKind(G.Get(TEXT("ItemKind")),0);
        auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));
        G.Link(G.In(TEXT("SearchText")),G.Pin(Empty,TEXT("InString")));
        auto Matches=[&](const TCHAR* Field){
            auto* Has=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Contains"));
            G.Link(G.ToString(G.Get(Field)),G.Pin(Has,TEXT("SearchIn")));
            G.Link(G.In(TEXT("SearchText")),G.Pin(Has,TEXT("Substring")));
            G.Lit(Has,TEXT("bUseCase"),TEXT("false"));
            return Has->GetReturnValuePin();
        };
        auto* Effect=G.Binary(TEXT("BooleanAND"),G.IsKind(G.Get(TEXT("ItemKind")),2),Matches(TEXT("ItemDescription")));
        auto* Match=G.Binary(TEXT("BooleanOR"),Empty->GetReturnValuePin(),G.Binary(TEXT("BooleanOR"),Matches(TEXT("DisplayName")),Effect));
        auto* All=G.Unary(TEXT("Not_PreBool"),G.In(TEXT("OnlyEquipped")));
        auto* Allowed=G.Binary(TEXT("BooleanAND"),Match,G.Binary(TEXT("BooleanOR"),All,G.Get(TEXT("Equipped"))));
        auto* Type=G.Branch(G.Start(),Heading);
        auto* Section=G.Branch(Type->GetThenPin(),G.Binary(TEXT("BooleanAND"),All,Empty->GetReturnValuePin()));
        G.End(G.Visible(Section->GetThenPin(),G.Self,TEXT("HitTestInvisible")));
        G.End(G.Visible(Section->GetElsePin(),G.Self,TEXT("Collapsed")));
        auto* Item=G.Branch(Type->GetElsePin(),Allowed);
        G.End(G.Visible(Item->GetThenPin(),G.Self,TEXT("Visible")));
        G.End(G.Visible(Item->GetElsePin(),G.Self,TEXT("Collapsed")));
        if(!Check(G,Errors))return false;
    }
    if(!Compile(T,Errors))return false;
    {
        // All runtime text must use the same injected body font. Slate editor
        // default glyphs are not available in the game.
        Graph G(T,FindGraph(T,TEXT("OSPlus_SetFont")));
        auto* Output=G.Pin(G.Result,UEdGraphSchema_K2::PN_Execute);
        auto Prior=Output->LinkedTo;
        if(Prior.Num()==0){Errors+=TEXT("Missing tile font result");return false;}
        Output->BreakAllPinLinks();
        auto* Valid=G.Branch(Prior[0],G.Valid(G.In(TEXT("FontObject"))));
        for(int32 Index=1;Index<Prior.Num();++Index)G.Link(Prior[Index],G.Pin(Valid,UEdGraphSchema_K2::PN_Execute));
        G.End(Valid->GetElsePin());
        auto* E=SetFont(G,Valid->GetThenPin(),TEXT("AwakeName"),G.In(TEXT("FontObject")));
        G.End(SetFont(G,E,TEXT("AwakeState"),G.In(TEXT("FontObject"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(T,Reset(T,TEXT("OSPlus_UpdateTilePresentation")));
        auto* Kind=G.Get(TEXT("ItemKind"));
        auto* Map=G.IsKind(Kind,4);
        auto* Awake=G.IsKind(Kind,2);
        auto* E=G.Start();
        auto Dimension=[&](const TCHAR* Box,bool Width,const TCHAR* CharacterValue,const TCHAR* AwakeningValue,const TCHAR* MapValue)
        {
            auto* Normal=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat"));
            G.Lit(Normal,TEXT("A"),AwakeningValue); G.Lit(Normal,TEXT("B"),CharacterValue);
            G.Link(Awake,G.Pin(Normal,TEXT("bPickA")));
            auto* Value=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat"));
            G.Lit(Value,TEXT("A"),MapValue); G.Link(Normal->GetReturnValuePin(),G.Pin(Value,TEXT("B")));
            G.Link(Map,G.Pin(Value,TEXT("bPickA")));
            auto* Set=G.Call(USizeBox::StaticClass(),Width?TEXT("SetWidthOverride"):TEXT("SetHeightOverride"),G.Get(Box));
            G.Link(Value->GetReturnValuePin(),G.Pin(Set,Width?TEXT("InWidthOverride"):TEXT("InHeightOverride")));
            E=G.Chain(E,Set);
        };
        Dimension(TEXT("TileSize"),true,TEXT("76"),TEXT("290"),TEXT("190"));
        Dimension(TEXT("TileSize"),false,TEXT("114"),TEXT("62"),TEXT("153"));
        Dimension(TEXT("IconSize"),true,TEXT("64"),TEXT("48"),TEXT("180"));
        Dimension(TEXT("IconSize"),false,TEXT("64"),TEXT("48"),TEXT("92"));
        auto* Wrap=G.Call(UTextBlock::StaticClass(),TEXT("SetAutoWrapText"),G.Get(TEXT("MapName")));
        G.Link(G.Binary(TEXT("BooleanOR"),Awake,Map),G.Pin(Wrap,TEXT("InAutoTextWrap")));
        E=G.Chain(E,Wrap);
        E=G.SetText(E,TEXT("MapName"),G.Get(TEXT("DisplayName")));
        auto* Format=G.Branch(E,Awake);
        auto* Compact=G.Visible(Format->GetThenPin(),G.Get(TEXT("MapName")),TEXT("Collapsed"));
        Compact=G.Visible(Compact,G.Get(TEXT("AwakeSummary")),TEXT("HitTestInvisible"));
        auto* Card=G.Visible(Format->GetElsePin(),G.Get(TEXT("MapName")),TEXT("HitTestInvisible"));
        Card=G.Visible(Card,G.Get(TEXT("AwakeSummary")),TEXT("Collapsed"));
        auto* SetName=G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.Get(TEXT("AwakeName")));
        G.Link(G.Get(TEXT("DisplayName")),G.Pin(SetName,TEXT("InText")));
        G.Link(Compact,SetName->GetExecPin()); G.Link(Card,SetName->GetExecPin()); E=SetName->GetThenPin();
        E=G.SetText(E,TEXT("TileDescription"),G.Get(TEXT("ItemDescription")));
        E=G.Visible(E,G.Get(TEXT("TileDescriptionSize")),TEXT("Collapsed"));
        auto* Equip=G.Own(TEXT("OSPlus_SetEquipped"));
        G.Link(G.Get(TEXT("Equipped")),G.Pin(Equip,TEXT("Value")));
        G.End(G.Chain(E,Equip));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(T,Reset(T,TEXT("OSPlus_SetEquipped")));
        auto* E=G.Set(G.Start(),TEXT("Equipped"),G.In(TEXT("Value")));
        auto* Branch=G.Branch(E,G.In(TEXT("Value")));
        // Preserve the existing rounded per-state brushes, including hover
        // and disabled colors. Headings have no parent and never read it.
        auto Style=[&](UEdGraphPin* Exec,const TCHAR* Property)
        {
            auto* Set=G.Call(UButton::StaticClass(),TEXT("SetStyle"),G.Get(TEXT("TileButton")));
            G.Link(G.Get(Property),G.Pin(Set,TEXT("InStyle")));
            return G.Chain(Exec,Set);
        };
        auto* Idle=Style(Branch->GetElsePin(),TEXT("DesktopIdleStyle"));
        auto* IsAwakening=G.IsKind(G.Get(TEXT("ItemKind")),2);
        auto MarkVisible=[&](UEdGraphPin* Exec,const TCHAR* Mode)
        {
            auto* V=G.Branch(Exec,IsAwakening);
            auto* Line=G.Visible(V->GetThenPin(),G.Get(TEXT("EquippedMark")),TEXT("Collapsed"));
            Line=G.Visible(Line,G.Get(TEXT("AwakeState")),FString(Mode)==TEXT("Hidden")?TEXT("Collapsed"):Mode);
            auto* Other=G.Visible(V->GetElsePin(),G.Get(TEXT("EquippedMark")),Mode);
            auto* Join=G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.Get(TEXT("AwakeState")));
            G.Link(Line,Join->GetExecPin()); G.Link(Other,Join->GetExecPin());
            return Join->GetThenPin();
        };
        G.End(MarkVisible(Idle,TEXT("Hidden")));
        auto* Active=Style(Branch->GetThenPin(),TEXT("DesktopActiveStyle"));
        Active=MarkVisible(Active,TEXT("HitTestInvisible"));
        auto* Picker=G.CastTo(G.Get(TEXT("ParentPicker")),P->GeneratedClass);
        auto* HasPicker=G.Branch(Active,G.Valid(Picker));
        auto* Portuguese=G.Branch(HasPicker->GetThenPin(),G.Get(TEXT("OverlayPortuguese"),P->GeneratedClass,Picker));
        auto* Awake=G.IsKind(G.Get(TEXT("ItemKind")),2);
        auto Mark=[&](UEdGraphPin* Exec,const TCHAR* ActiveLabel,const TCHAR* CurrentLabel)
        {
            auto* Label=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));
            G.Lit(Label,TEXT("A"),ActiveLabel); G.Lit(Label,TEXT("B"),CurrentLabel);
            G.Link(Awake,G.Pin(Label,TEXT("bPickA")));
            Exec=G.SetText(Exec,TEXT("AwakeState"),G.FromString(Label->GetReturnValuePin()));
            G.End(G.SetText(Exec,TEXT("EquippedMark"),G.FromString(Label->GetReturnValuePin())));
        };
        Mark(Portuguese->GetThenPin(),TEXT("ATIVO"),TEXT("ATUAL"));
        Mark(Portuguese->GetElsePin(),TEXT("ACTIVE"),TEXT("CURRENT"));
        Mark(HasPicker->GetElsePin(),TEXT("ACTIVE"),TEXT("CURRENT"));
        if(!Check(G,Errors))return false;
    }
    return Compile(T,Errors);
}
