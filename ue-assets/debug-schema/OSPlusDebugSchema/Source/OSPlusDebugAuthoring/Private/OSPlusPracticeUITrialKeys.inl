// In UI-only input mode the controller does not receive Practice shortcuts.
// Reuse the same accepted chords and pending actions as the HUD buttons.
namespace TrialKeys
{
bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    auto* Preview=FindGraph(P,TEXT("OnPreviewKeyDown"));
    if(!Preview){Errors+=TEXT("Trial key preview missing; ");return false;}
    for(const auto& Node:Preview->Nodes)
        if(auto* V=Cast<UK2Node_VariableGet>(Node.Get()))
            if(V->GetVarName()==TEXT("StudioStartKey"))return true;

    Graph G(P,Preview);
    auto* Entry=G.Start();
    if(!Entry||!G.Result||Entry->LinkedTo.IsEmpty()){Errors+=TEXT("Trial key preview incomplete; ");return false;}
    const auto Fallback=Entry->LinkedTo;
    auto* Event=G.In(TEXT("InKeyEvent"));
    auto Read=[&](const TCHAR* Name){
        auto* Node=G.Call(UKismetInputLibrary::StaticClass(),Name);
        G.Link(Event,G.Pin(Node,TEXT("Input")));
        return Node->GetReturnValuePin();
    };
    auto And=[&](UEdGraphPin* A,UEdGraphPin* B){return G.Binary(TEXT("BooleanAND"),A,B);};
    auto* Key=Read(TEXT("GetKey"));
    auto* Valid=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_IsValid"));
    G.Link(Key,G.Pin(Valid,TEXT("Key")));
    const TCHAR* Flags[]={TEXT("bShift"),TEXT("bCtrl"),TEXT("bAlt"),TEXT("bCmd")};
    UEdGraphPin* Pressed[]={Read(TEXT("InputEvent_IsShiftDown")),Read(TEXT("InputEvent_IsControlDown")),
        Read(TEXT("InputEvent_IsAltDown")),Read(TEXT("InputEvent_IsCommandDown"))};
    auto Matches=[&](const TCHAR* Name,const TCHAR* Allowed){
        FGraphNodeCreator<UK2Node_BreakStruct> Nodes(*G.G);
        auto* Chord=Nodes.CreateNode();Chord->StructType=FInputChord::StaticStruct();Nodes.Finalize();
        G.Link(G.Get(Name),G.Pin(Chord,FInputChord::StaticStruct()->GetFName()));
        auto* EqualKey=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));
        G.Link(Key,G.Pin(EqualKey,TEXT("A")));
        G.Link(G.Pin(Chord,TEXT("Key")),G.Pin(EqualKey,TEXT("B")));
        auto* Match=And(G.Get(Allowed),EqualKey->GetReturnValuePin());
        for(int32 I=0;I<UE_ARRAY_COUNT(Flags);++I)
            Match=And(Match,G.Binary(TEXT("EqualEqual_BoolBool"),Pressed[I],G.Pin(Chord,Flags[I])));
        return Match;
    };
    auto* Start=Matches(TEXT("StudioStartKey"),TEXT("OverlayCanStart"));
    auto* Retry=Matches(TEXT("StudioRetryKey"),TEXT("OverlayCanRetry"));
    auto* Eligible=And(And(G.Get(TEXT("IsOpen")),G.Get(TEXT("OverlayHost"))),And(OverlayPage(G),OverlayIdle(G)));
    Eligible=And(Eligible,And(Valid->GetReturnValuePin(),G.Unary(TEXT("Not_PreBool"),Read(TEXT("InputEvent_IsRepeat")))));
    Entry->BreakAllPinLinks();
    auto* Candidate=G.Branch(Entry,And(Eligible,G.Binary(TEXT("BooleanOR"),Start,Retry)));
    for(auto* Link:Fallback)G.Link(Candidate->GetElsePin(),Link);

    // Only a matching shortcut needs Slate focus checks. Editable text can own
    // focus through a child and combo popups may own a separate Slate window.
    TArray<UWidget*> Widgets;P->WidgetTree->GetAllWidgets(Widgets);
    UEdGraphPin* Editing=nullptr;
    for(auto* W:Widgets)
    {
        const bool Combo=W->IsA<UComboBoxString>();
        if(!Combo&&!W->IsA<UEditableTextBox>())continue;
        auto* Target=G.Get(*W->GetName());
        auto* Focus=G.Binary(TEXT("BooleanOR"),
            G.Call(UWidget::StaticClass(),TEXT("HasAnyUserFocus"),Target)->GetReturnValuePin(),
            G.Call(UWidget::StaticClass(),TEXT("HasFocusedDescendants"),Target)->GetReturnValuePin());
        if(Combo)Focus=G.Binary(TEXT("BooleanOR"),Focus,
            G.Call(UComboBoxString::StaticClass(),TEXT("IsOpen"),Target)->GetReturnValuePin());
        Editing=Editing?G.Binary(TEXT("BooleanOR"),Editing,Focus):Focus;
    }
    auto* Route=Candidate->GetThenPin();
    if(Editing)
    {
        auto* Focus=G.Branch(Route,Editing);
        for(auto* Link:Fallback)G.Link(Focus->GetThenPin(),Link);
        Route=Focus->GetElsePin();
    }
    auto* Which=G.Branch(Route,Start);
    auto Dispatch=[&](UEdGraphPin* E,const TCHAR* Action){
        auto* Request=G.Own(TEXT("OSPlus_OverlayRequest"));
        G.Lit(Request,TEXT("Action"),Action);
        auto* Handled=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"));
        SequenceDrag::Accept(G,G.Chain(E,Request),Handled->GetReturnValuePin());
    };
    Dispatch(Which->GetThenPin(),TEXT("2"));
    Dispatch(Which->GetElsePin(),TEXT("3"));
    return Check(G,Errors);
}
}
