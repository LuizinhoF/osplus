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

bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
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
        for(auto* Id:{TEXT("StudioTrigger"),TEXT("SequenceScroll"),TEXT("SequenceAddActions")})E=Show(G,E,Id,Editing);
        for(auto* Id:{TEXT("OverlayReaction"),TEXT("OverlayAIChoices")})E=Show(G,E,Id,AI);
        E=Show(G,E,TEXT("OverlayOverlap"),Equal(G,OverlayComboIndex(G,TEXT("SequenceKindInput")),2));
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
        E=G.SetText(E,TEXT("OverlayOverlapLabel"),SelectText(G,G.Get(TEXT("OverlayOverlapActive")),
            OverlayLocalized(G,TEXT("Next while moving"),TEXT("Continuar em movimento")),OverlayLocalized(G,TEXT("Next on arrival"),TEXT("Continuar ao chegar"))));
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
