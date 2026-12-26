// Added after the desktop, setup and navigation passes. The picker is also
// the permanent HUD, including when its popover is closed.
namespace PracticeInput
{
constexpr const TCHAR* Modal = TEXT("OSPlus_ModalInput");

bool PassiveButtons(UWidgetBlueprint* P,UWidgetBlueprint* Tile,bool Apply)
{
    // Slate walks up from a clicked leaf looking for a keyboard focus target.
    // No button on the live HUD should take Space/Enter away from the player.
    auto Passive=[&](UWidgetBlueprint* BP,const TCHAR* Name)
    {
        auto* Button=Cast<UButton>(BP->WidgetTree->FindWidget(Name));
        if(!Button)return false;
        if(Apply)Button->IsFocusable=false;
        return !Button->IsFocusable;
    };
    for(auto* Name:{TEXT("EntryButton"),TEXT("OutsideDismiss"),TEXT("CloseButton"),TEXT("OverlayDock"),
        TEXT("OverlaySelfQuick"),TEXT("OverlayAwakeQuick"),TEXT("OverlayMinus"),TEXT("OverlayPlus"),
        TEXT("OverlaySwap"),TEXT("AllButton"),TEXT("EquippedButton"),TEXT("OverlaySetupQuick"),
        TEXT("OverlayQueue"),TEXT("OverlayFriends"),TEXT("OverlayCooldowns"),TEXT("OverlayEnergy"),
        TEXT("OverlayCore"),TEXT("QueueCancel")})
        if(!Passive(P,Name))return false;
    for(int32 Row=0;Row<6;++Row)
        if(!Passive(P,*RowName(TEXT("QueueRow"),Row)))return false;
    return Passive(Tile,TEXT("TileButton"));
}

UK2Node_CallFunction* FindCall(UEdGraph* Function,FName Name)
{
    UK2Node_CallFunction* Found=nullptr;
    for(auto& Node:Function->Nodes)
        if(auto* Call=Cast<UK2Node_CallFunction>(Node.Get()))
            if(Call->FunctionReference.GetMemberName()==Name)
            {
                if(Found)return nullptr;
                Found=Call;
            }
    return Found;
}

UEdGraphPin* Editing(Graph& G)
{
    auto* Search=G.Get(TEXT("Search"));
    return G.Binary(TEXT("BooleanOR"),
        G.Call(UWidget::StaticClass(),TEXT("HasAnyUserFocus"),Search)->GetReturnValuePin(),
        G.Call(UWidget::StaticClass(),TEXT("HasFocusedDescendants"),Search)->GetReturnValuePin());
}

bool Build(UWidgetBlueprint* P,UWidgetBlueprint* Tile,FString& Errors)
{
    if(!PassiveButtons(P,Tile,true)){Errors+=TEXT("missing live HUD or catalog button");return false;}
    if(FindGraph(P,Modal))return true;
    auto* Open=FindGraph(P,TEXT("OSPlus_Open"));
    auto* Restore=FindGraph(P,TEXT("OSPlus_RestorePickerFocus"));
    auto* Close=FindGraph(P,TEXT("OSPlus_Close"));
    if(!Open||!Restore||!Close||FindGraph(P,TEXT("OnKeyDown")))
    { Errors+=TEXT("unexpected picker input graphs");return false; }
    auto* First=FindCall(Open,TEXT("SetInputMode_UIOnlyEx"));
    auto* Again=FindCall(Restore,TEXT("SetInputMode_UIOnlyEx"));
    auto* Exit=FindCall(Close,TEXT("SetInputMode_GameAndUIEx"));
    if(!First||!Again||!Exit||First->GetExecPin()->LinkedTo.Num()!=1||First->GetThenPin()->LinkedTo.Num()!=1
        ||Again->GetExecPin()->LinkedTo.Num()!=1)
    { Errors+=TEXT("unexpected picker input mode chain");return false; }
    {
        // Bot selection reuses the two personal catalogs. Explicitly admit
        // only the player's catalogs and matchmaking during unpaused play.
        const auto Result=Bool();
        Graph G(P,Declare(P,Modal,{},&Result));
        G.Entry->AddExtraFlags(FUNC_BlueprintPure);
        auto* Kind=G.Get(TEXT("ActiveKind"));
        auto* Personal=G.Binary(TEXT("BooleanOR"),G.IsKind(Kind,1),G.IsKind(Kind,2));
        auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));
        G.Link(G.Get(TEXT("OverlayBotTarget")),G.Pin(Empty,TEXT("InString")));
        auto* Live=G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),Personal,Empty->GetReturnValuePin()),G.IsKind(Kind,5));
        G.End(G.Start(),G.Binary(TEXT("BooleanOR"),G.Get(TEXT("OverlayPaused")),G.Unary(TEXT("Not_PreBool"),Live)));
        if(!Check(G,Errors)||!Compile(P,Errors))return false;
    }
    {
        // Open calls Navigate, which restores the correct mode. Even a brief
        // UI-only handoff here would flush held keys before that second call.
        Graph G(P,Open);
        auto* Before=First->GetExecPin()->LinkedTo[0];
        auto* After=First->GetThenPin()->LinkedTo[0];
        Before->BreakLinkTo(First->GetExecPin());
        auto* E=G.Set(Before,TEXT("bIsFocusable"),nullptr,TEXT("true"),UUserWidget::StaticClass(),G.Self);
        auto* B=G.Branch(E,G.Own(Modal)->GetReturnValuePin());
        G.Link(B->GetThenPin(),First->GetExecPin());
        G.Link(B->GetElsePin(),After);
        if(!Check(G,Errors))return false;
    }
    {
        // Preserve the controller/owner guards, modal search behavior and
        // Escape preview. Unhandled keys bubble through the HUD to SViewport.
        Graph G(P,Restore);
        auto* Before=Again->GetExecPin()->LinkedTo[0];
        Before->BreakLinkTo(Again->GetExecPin());
        auto* B=G.Branch(Before,G.Own(Modal)->GetReturnValuePin());
        G.Link(B->GetThenPin(),Again->GetExecPin());
        auto* Mode=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetInputMode_GameAndUIEx"));
        G.Link(G.Get(TEXT("SessionPC")),G.Pin(Mode,TEXT("PlayerController")));
        G.Lit(Mode,TEXT("InMouseLockMode"),TEXT("LockAlways"));
        G.Lit(Mode,TEXT("bHideCursorDuringCapture"),TEXT("false"));
        G.Lit(Mode,TEXT("bFlushInput"),TEXT("false"));
        auto* E=G.Chain(B->GetElsePin(),Mode);
        // A late character acknowledgement must not interrupt typing.
        E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),Editing(G)));
        G.End(G.Chain(E,G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),G.Self)));
        if(!Check(G,Errors))return false;
    }
    {
        // Also runs on mount and abandonment. When closed the HUD must never
        // become the focusable ancestor of a cooldown, energy or Core click.
        Graph G(P,Close);
        auto* Start=G.Start();
        auto Next=Start->LinkedTo;
        Start->BreakAllPinLinks();
        auto* E=G.Set(Start,TEXT("bIsFocusable"),nullptr,TEXT("false"),UUserWidget::StaticClass(),G.Self);
        for(auto* Link:Next)G.Link(E,Link);
        G.Link(G.Own(Modal)->GetReturnValuePin(),G.Pin(Exit,TEXT("bFlushInput")));
        if(!Check(G,Errors))return false;
    }
    {
        // Let the edit control process the key first. Consume any remaining
        // key-down (including non-printable skill bindings) while it owns
        // focus. Key-up still reaches the game for keys held before editing.
        auto* Fn=FBlueprintEditorUtils::CreateNewGraph(P,TEXT("OnKeyDown"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
        FBlueprintEditorUtils::AddFunctionGraph(P,Fn,false,UUserWidget::StaticClass());
        Graph G(P,Fn);
        auto* Live=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),G.Unary(TEXT("Not_PreBool"),G.Own(Modal)->GetReturnValuePin()));
        auto* B=G.Branch(G.Start(),G.Binary(TEXT("BooleanAND"),Live,Editing(G)));
        G.End(B->GetElsePin(),G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled"))->GetReturnValuePin());
        SequenceDrag::Accept(G,B->GetThenPin(),G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin());
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Events(P));
        auto* Commit=Bound(G,TEXT("Search"),TEXT("OnTextCommitted"));
        auto* E=G.Guard(G.Pin(Commit,UEdGraphSchema_K2::PN_Then),G.IsKind(G.Pin(Commit,TEXT("CommitMethod")),ETextCommit::OnEnter));
        E=G.Guard(E,G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),G.Unary(TEXT("Not_PreBool"),G.Own(Modal)->GetReturnValuePin())));
        G.Chain(E,G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),G.Self));
        if(!Check(G,Errors))return false;
    }
    return Compile(Tile,Errors)&&Compile(P,Errors);
}

// Stand in for the enclosing SViewport. Sending keys via Slate exercises
// preview, the focused child and bubbling in their actual order.
class SGameKeys final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SGameKeys) {}
    SLATE_END_ARGS()
    void Construct(const FArguments&,TSharedRef<SWidget> Picker) { ChildSlot[Picker]; }
    virtual bool SupportsKeyboardFocus() const override { return true; }
    FKey Down,Up;
    virtual FReply OnKeyDown(const FGeometry&,const FKeyEvent& Key) override { Down=Key.GetKey();return FReply::Handled(); }
    virtual FReply OnKeyUp(const FGeometry&,const FKeyEvent& Key) override { Up=Key.GetKey();return FReply::Handled(); }
};

void VerifyKeys(UUserWidget* W,TFunctionRef<void(bool,const TCHAR*)> Require)
{
    auto Set=[&](FName Name,bool Value){
        CastFieldChecked<FBoolProperty>(W->GetClass()->FindPropertyByName(Name))->SetPropertyValue_InContainer(W,Value);
    };
    auto* Search=CastChecked<UEditableTextBox>(W->WidgetTree->FindWidget(TEXT("Search")));
    auto* Plus=CastChecked<UButton>(W->WidgetTree->FindWidget(TEXT("OverlayPlus")));
    auto Show=[](UWidget* Widget){
        for(;Widget;Widget=Widget->GetParent()) { Widget->SetVisibility(ESlateVisibility::Visible);Widget->SetIsEnabled(true); }
    };
    Set(TEXT("IsOpen"),true);Set(TEXT("CanOpen"),true);Set(TEXT("bIsFocusable"),true);
    Show(Search);Show(Plus);
    auto& App=FSlateApplication::Get();
    auto Previous=App.GetKeyboardFocusedWidget();
    auto Window=SNew(SWindow).ClientSize(FVector2D(1280,720)).FocusWhenFirstShown(false).CreateTitleBar(false);
    auto Game=SNew(SGameKeys,W->TakeWidget());
    ON_SCOPE_EXIT
    {
        Window->SetContent(SNullWidget::NullWidget);
        App.RequestDestroyWindow(Window);
        if(Previous.IsValid())App.SetKeyboardFocus(Previous,EFocusCause::SetDirectly);
        else App.ClearKeyboardFocus(EFocusCause::SetDirectly);
    };
    Window->SetContent(Game);
    App.AddWindow(Window,false);
    Window->SlatePrepass();
    auto Send=[&](FKey Key,bool ReachesGame){
        if(!Game->HasKeyboardFocus()&&!Game->HasFocusedDescendants())return false;
        Game->Down=Game->Up=EKeys::Invalid;
        const FKeyEvent Event(Key,FModifierKeysState(),App.GetUserIndexForKeyboard(),false,0,0);
        App.ProcessKeyDownEvent(Event);
        if(Game->HasKeyboardFocus()||Game->HasFocusedDescendants())App.ProcessKeyUpEvent(Event);
        return ReachesGame?(Game->Down==Key&&Game->Up==Key):!Game->Down.IsValid();
    };
    auto Click=[&](UWidget* Target){
        FWidgetPath FocusPath;
        if(!App.GeneratePathToWidgetUnchecked(Target->TakeWidget(),FocusPath)||!FocusPath.IsValid())return false;
        // UE 5.1 generates focus paths without the per-widget pointer slots
        // required by Slate's pointer router. Build a 2D hit path from it.
        TArray<FWidgetAndPointer> Hits;
        for(int32 Index=0;Index<FocusPath.Widgets.Num();++Index)Hits.Emplace(FocusPath.Widgets[Index]);
        const FWidgetPath Path{MakeArrayView(Hits)};
        const FVector2D Pos=Path.Widgets.Last().Geometry.GetAbsolutePosition();
        TSet<FKey> Buttons{EKeys::LeftMouseButton};
        const FPointerEvent Event(App.GetUserIndexForKeyboard(),0,Pos,Pos,Buttons,EKeys::LeftMouseButton,0,FModifierKeysState());
        App.RoutePointerDownEvent(Path,Event);
        Buttons.Reset();
        App.RoutePointerUpEvent(Path,Event);
        return true;
    };
    W->SetKeyboardFocus();
    Require(W->HasKeyboardFocus()&&Send(EKeys::W,true)&&Send(EKeys::Q,true)&&Send(EKeys::SpaceBar,true),
        TEXT("open My striker passes movement and skill presses and releases to the game"));
    Search->SetKeyboardFocus();
    if(Search->HasAnyUserFocus()||Search->HasFocusedDescendants())
    {
        Require(Send(EKeys::W,false)&&Send(EKeys::F1,false),TEXT("search keeps movement and unhandled skill keys out of the game"));
        App.ProcessKeyCharEvent(FCharacterEvent(TEXT('w'),FModifierKeysState(),App.GetUserIndexForKeyboard(),false));
        Require(Search->GetText().ToString()==TEXT("w"),TEXT("search receives typed characters"));
        Require(Send(EKeys::Enter,false)&&W->HasKeyboardFocus()&&Send(EKeys::A,true),TEXT("Enter leaves search and restores live input"));
        Search->SetKeyboardFocus();
        Require(Click(Plus)&&W->HasKeyboardFocus()&&Send(EKeys::Q,true),TEXT("clicking a level control returns keyboard input to play"));
    }
    else Require(false,TEXT("live search did not take keyboard focus"));
    Require(Send(EKeys::Escape,false)&&!W->TakeWidget()->SupportsKeyboardFocus(),TEXT("Escape is consumed and closes the focusable surface"));
    App.SetKeyboardFocus(Game,EFocusCause::SetDirectly);
    for(auto* Name:{TEXT("OverlayCooldowns"),TEXT("OverlayEnergy"),TEXT("OverlayCore")})
    {
        auto* Button=W->WidgetTree->FindWidget(Name);
        Show(Button);
        Require(Click(Button)&&Game->HasKeyboardFocus()&&Send(EKeys::SpaceBar,true),TEXT("bottom control keeps game focus and skill input"));
    }
}

void Verify(UWidgetBlueprint* P,UWidgetBlueprint* Tile,TFunctionRef<void(bool,const TCHAR*)> Require)
{
    Require(PassiveButtons(P,Tile,false),TEXT("live buttons do not own keyboard focus"));
    auto* W=NewObject<UUserWidget>(GetTransientPackage(),P->GeneratedClass);
    auto* Fn=W->FindFunction(Modal);
    if(!W->Initialize()||!Fn){Require(false,TEXT("picker input policy missing"));return;}
    auto* Kind=FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"));
    auto* Paused=FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("OverlayPaused"));
    auto* Bot=FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("OverlayBotTarget"));
    if(!Kind||!Paused||!Bot){Require(false,TEXT("missing picker input fields"));return;}
    auto IsModal=[&](uint8 Page,bool Held,const TCHAR* Target){
        Kind->SetPropertyValue_InContainer(W,Page);
        Paused->SetPropertyValue_InContainer(W,Held);
        Bot->SetPropertyValue_InContainer(W,Target);
        FStructOnScope Params(Fn);
        W->ProcessEvent(Fn,Params.GetStructMemory());
        return CastFieldChecked<FBoolProperty>(Fn->GetReturnProperty())->GetPropertyValue_InContainer(Params.GetStructMemory());
    };
    for(uint8 Page=0;Page<=8;++Page)
    {
        Require(IsModal(Page,false,TEXT(""))==(Page!=1&&Page!=2&&Page!=5),TEXT("only live player and queue pages share input"));
        Require(IsModal(Page,true,TEXT("")),TEXT("paused pages retain UI input"));
    }
    Require(IsModal(1,false,TEXT("Bot"))&&IsModal(2,false,TEXT("Bot")),TEXT("bot pickers retain UI input"));
    IsModal(1,false,TEXT(""));
    if(FSlateApplication::IsInitialized())VerifyKeys(W,Require);
    else Require(false,TEXT("Slate unavailable for Practice input checks"));
}
}
