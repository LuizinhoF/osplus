// Keep the gameplay cursor off every descendant, including newly authored
// buttons. The native HUD, chat, menus and normal game input remain untouched.
namespace PlayHint
{
void Tree(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    auto* Canvas=CastChecked<UCanvasPanel>(T->FindWidget(TEXT("DesktopRoot")));
    // Slate rounded-box outlines can still paint at zero render opacity.
    // Collapse the layers instead. Both fill the original viewport, keeping
    // the badge's runtime anchor changes and the docks' own visibility intact.
    auto Layer=[&](const TCHAR* Name,int32 Order)
    {
        if(auto* Existing=T->FindWidget(Name))return CastChecked<UCanvasPanel>(Existing);
        auto* Panel=Widget<UCanvasPanel>(T,Name);
        Panel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
        auto* Slot=Canvas->AddChildToCanvas(Panel);
        Slot->SetAnchors(FAnchors(0,0,1,1));
        Slot->SetOffsets(FMargin(0));
        Slot->SetZOrder(Order);
        return Panel;
    };
    auto* Docks=Layer(TEXT("OverlayPlayDocks"),4);
    auto* Phase=Layer(TEXT("OverlayPlayPhase"),3);
    for(const auto* Name:{TEXT("DockPractice"),TEXT("OverlayHUD"),TEXT("OverlayWarmup"),TEXT("StudioPhaseBadge")})
    {
        auto* Item=T->FindWidget(Name);
        auto* Parent=Item->GetFName()==TEXT("StudioPhaseBadge")?Phase:Docks;
        if(Item->GetParent()==Parent)continue;
        auto* Old=CastChecked<UCanvasPanelSlot>(Item->Slot);
        const auto Layout=Old->GetLayout();
        const bool AutoSize=Old->GetAutoSize();
        Item->RemoveFromParent();
        auto* Slot=Parent->AddChildToCanvas(Item);
        Slot->SetLayout(Layout);
        Slot->SetAutoSize(AutoSize);
    }
    if(!T->FindWidget(TEXT("OverlayPlayHint")))
    {
        auto* Badge=Widget<UBorder>(T,TEXT("OverlayPlayHint"));
        Badge->SetBrush(FSlateRoundedBoxBrush(FLinearColor(.012f,.024f,.060f,.92f),7.f));
        Badge->SetPadding(FMargin(12,6));
        Badge->SetVisibility(ESlateVisibility::Collapsed);
        auto* Text=Label(T,TEXT("OverlayPlayHintText"),TEXT(""),14);
        Text->SetColorAndOpacity(FLinearColor(.78f,.97f,1.f));
        Text->SetVisibility(ESlateVisibility::HitTestInvisible);
        Badge->AddChild(Text);
        auto* Slot=Canvas->AddChildToCanvas(Badge);
        Slot->SetAutoSize(true);
        Slot->SetPosition(FVector2D(20,20));
        Slot->SetZOrder(4);
    }
    if(!FindGraph(P,TEXT("OSPlus_SetPlayHUD")))
        Declare(P,TEXT("OSPlus_SetPlayHUD"),{{TEXT("Passive"),Bool()},{TEXT("Message"),Str()}});
}
bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    Graph G(P,Reset(P,TEXT("OSPlus_SetPlayHUD")));
    auto* E=G.SetText(G.Start(),TEXT("OverlayPlayHintText"),G.FromString(G.In(TEXT("Message"))));
    auto* Passive=G.Branch(E,G.In(TEXT("Passive")));
    for(bool Hidden:{false,true})
    {
        // The dock refresh owns individual visibility and may run again
        // while passive. Mask its visuals independently of that state.
        auto* Next=G.Visible(Hidden?Passive->GetThenPin():Passive->GetElsePin(),G.Self,
            Hidden?TEXT("HitTestInvisible"):TEXT("SelfHitTestInvisible"));
        for(const auto* Name:{TEXT("OverlayPlayDocks"),TEXT("OverlayPlayPhase")})
            Next=G.Visible(Next,G.Get(Name),Hidden?TEXT("Collapsed"):TEXT("SelfHitTestInvisible"));
        if(Hidden)
        {
            auto* Has=G.Call(UKismetStringLibrary::StaticClass(),TEXT("NotEqual_StriStri"));
            G.Link(G.In(TEXT("Message")),G.Pin(Has,TEXT("A")));
            G.Lit(Has,TEXT("B"),TEXT(""));
            auto* Show=G.Branch(Next,Has->GetReturnValuePin());
            G.End(G.Visible(Show->GetThenPin(),G.Get(TEXT("OverlayPlayHint")),TEXT("HitTestInvisible")));
            Next=Show->GetElsePin();
        }
        G.End(G.Visible(Next,G.Get(TEXT("OverlayPlayHint")),TEXT("Collapsed")));
    }
    return Check(G,Errors)&&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_NotifyIntent"),Errors);
}
void Verify(UUserWidget* W,TFunctionRef<void(bool,const TCHAR*)> Require)
{
    auto* Fn=W->FindFunction(TEXT("OSPlus_SetPlayHUD"));
    auto* Hint=W->WidgetTree->FindWidget(TEXT("OverlayPlayHint"));
    if(!Fn||!Hint){Require(false,TEXT("play visibility endpoint missing"));return;}
    for(bool Passive:{true,false})
    {
        FStructOnScope Params(Fn);
        auto* Data=Params.GetStructMemory();
        FindFProperty<FBoolProperty>(Fn,TEXT("Passive"))->SetPropertyValue_InContainer(Data,Passive);
        *FindFProperty<FStrProperty>(Fn,TEXT("Message"))->ContainerPtrToValuePtr<FString>(Data)=TEXT("F8");
        W->ProcessEvent(Fn,Data);
        Require(W->GetVisibility()==(Passive?ESlateVisibility::HitTestInvisible:ESlateVisibility::SelfHitTestInvisible),
            TEXT("play excludes the entire picker from pointer hits until invoked"));
        Require(Hint->GetVisibility()==(Passive?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed),
            TEXT("control hint cannot capture a click"));
        for(const auto* Name:{TEXT("DockPractice"),TEXT("OverlayHUD"),TEXT("OverlayWarmup"),TEXT("StudioPhaseBadge")})
        {
            auto* Item=W->WidgetTree->FindWidget(Name);
            auto* Layer=Item?Item->GetParent():nullptr;
            Require(Layer&&Layer->GetVisibility()==(Passive?ESlateVisibility::Collapsed:ESlateVisibility::SelfHitTestInvisible),
                TEXT("play collapses and restores the parent of each dock"));
        }
    }
}
}
