// Only UI input can emit feedback. The empty endpoint is hooked by Lua so a
// missing sound or an unavailable audio device never affects the menu action.
namespace PracticeFeedback
{
constexpr const TCHAR* Endpoint=TEXT("OSPlus_UIFeedback");
constexpr const TCHAR* Dispatch=TEXT("OSPlus_SendUIFeedback");

bool Surface(FName Name)
{
    return Name==TEXT("OutsideDismiss") || Name==TEXT("BotPlacementSurface");
}

bool ConfirmedBySession(FName Name)
{
    // The actual operation can be cancelled, deferred or rejected. Lua plays
    // the result once, independent of whether a button or shortcut initiated it.
    for(const TCHAR* N:{TEXT("OverlayCore"),TEXT("SetupCore"),TEXT("OverlayRetry"),
        TEXT("OverlayRetryFooter"),TEXT("ScenarioRetry"),TEXT("StudioRetryDiscard"),
        TEXT("StudioFieldDiscard"),TEXT("BotRemove"),TEXT("StudioPlacementConfirm")})
        if(Name==N)return true;
    return false;
}

int32 ButtonCue(FName Name,bool Hover)
{
    if(Name==TEXT("HomeTraining"))return Hover?8:7;
    if(Hover)return 1;
    for(const TCHAR* N:{TEXT("CloseButton"),TEXT("OverlayBotBack"),
        TEXT("OverlayCancelFile"),TEXT("StudioFieldCancel"),TEXT("StudioPlacementCancel"),
        TEXT("StudioRetryCancel")})
        if(Name==N)return 5;
    for(const TCHAR* N:{TEXT("CharacterButton"),TEXT("AwakeningButton"),TEXT("MapButton"),
        TEXT("ShortcutsButton"),TEXT("AllButton"),TEXT("EquippedButton"),
        TEXT("OverlayScript"),TEXT("OverlayReactive"),TEXT("OverlayReturn"),
        TEXT("OverlayAngles"),TEXT("OverlayReadPlay")})
        if(Name==N)return 3;
    return 2;
}

UK2Node_CallFunction* FirstCall(UEdGraphPin* Then)
{
    return Then && Then->LinkedTo.Num()==1 ?
        Cast<UK2Node_CallFunction>(Then->LinkedTo[0]->GetOwningNode()) : nullptr;
}

bool Functions(UWidgetBlueprint* BP,FString& Errors)
{
    Graph Hook(BP,OverlayGraph(BP,Endpoint,{{TEXT("Cue"),Int()}}));
    Hook.End(Hook.Start());
    if(!Check(Hook,Errors))return false;
    auto* Fn=OverlayGraph(BP,Dispatch,{{TEXT("Cue"),Int()},{TEXT("Source"),Obj(UWidget::StaticClass())},
        {TEXT("Hover"),Bool()},{TEXT("Programmatic"),Bool()}});
    if(!Compile(BP,Errors))return false;
    Graph G(BP,Fn);
    auto* E=G.Guard(G.Start(),G.Unary(TEXT("Not_PreBool"),G.In(TEXT("Programmatic"))));
    auto* Source=G.In(TEXT("Source"));
    E=G.Guard(E,G.Valid(Source));
    E=G.Guard(E,G.Call(UWidget::StaticClass(),TEXT("GetIsEnabled"),Source)->GetReturnValuePin());
    auto* Hover=G.Branch(E,G.In(TEXT("Hover")));
    E=G.Guard(Hover->GetThenPin(),G.Call(UWidget::StaticClass(),TEXT("IsHovered"),Source)->GetReturnValuePin());
    E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("IsDragDropping"))->GetReturnValuePin()));
    auto* Notify=G.Own(Endpoint);
    G.Link(G.In(TEXT("Cue")),G.Pin(Notify,TEXT("Cue")));
    G.Link(Hover->GetElsePin(),Notify->GetExecPin());
    G.End(G.Chain(E,Notify));
    return Check(G,Errors);
}

void Attach(Graph& G,UK2Node_ComponentBoundEvent* Event)
{
    auto* Then=G.Pin(Event,UEdGraphSchema_K2::PN_Then);
    if(!Then)return;
    if(auto* Existing=FirstCall(Then))
        if(Existing->FunctionReference.GetMemberName()==Dispatch)return;
    const FName Name=Event->ComponentPropertyName;
    const bool Hover=Event->DelegatePropertyName==TEXT("OnHovered");
    auto* Send=G.Own(Dispatch);
    G.Link(G.Get(*Name.ToString()),G.Pin(Send,TEXT("Source")));
    G.Lit(Send,TEXT("Hover"),Hover?TEXT("true"):TEXT("false"));
    if(Event->DelegatePropertyName==TEXT("OnSelectionChanged"))
    {
        // SetSelectedOption also broadcasts on refresh, draft load and retry.
        G.Link(G.IsKind(G.Pin(Event,TEXT("SelectionType")),static_cast<uint8>(ESelectInfo::Direct)),
            G.Pin(Send,TEXT("Programmatic")));
        G.Lit(Send,TEXT("Cue"),TEXT("3"));
    }
    else if(!Hover && Name==TEXT("TileButton"))
    {
        auto* Kind=G.Get(TEXT("ItemKind"));
        auto* Remove=G.Binary(TEXT("BooleanAND"),G.IsKind(Kind,2),G.Get(TEXT("Equipped")));
        auto* Choice=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));
        G.Link(Remove,G.Pin(Choice,TEXT("bPickA")));
        G.Lit(Choice,TEXT("A"),TEXT("4"));
        G.Lit(Choice,TEXT("B"),TEXT("3"));
        G.Link(SelectNumber(G,G.IsKind(Kind,1),6,Choice->GetReturnValuePin()),G.Pin(Send,TEXT("Cue")));
    }
    else G.Lit(Send,TEXT("Cue"),*FString::FromInt(ButtonCue(Name,Hover)));
    // Send before the action can close or disable its own widget. Its guards
    // live in a separate function and cannot consume the original event.
    const auto Links=Then->LinkedTo;
    Then->BreakAllPinLinks();
    auto* Next=G.Chain(Then,Send);
    for(auto* Link:Links)G.Link(Next,Link);
}

bool Build(UWidgetBlueprint* BP,FString& Errors)
{
    if(!Functions(BP,Errors))return false;
    auto* Hovers=OverlayEvents(BP,TEXT("PracticeFeedbackEvents"));
    TArray<FName> Buttons;
    TSet<FName> HasHover;
    for(auto& Page:BP->UbergraphPages)
    {
        if(Page.Get()==Hovers)continue;
        TArray<UK2Node_ComponentBoundEvent*> Inputs;
        for(auto& Node:Page->Nodes)
        {
            auto* Event=Cast<UK2Node_ComponentBoundEvent>(Node.Get());
            if(!Event || Surface(Event->ComponentPropertyName))continue;
            const FName Name=Event->ComponentPropertyName;
            const FName Delegate=Event->DelegatePropertyName;
            auto* Widget=BP->WidgetTree->FindWidget(Name);
            if(Widget && Widget->IsA<UButton>())
            {
                if(Delegate==TEXT("OnClicked"))
                {
                    Buttons.AddUnique(Name);
                    if(!ConfirmedBySession(Name))Inputs.Add(Event);
                }
                else if(Delegate==TEXT("OnHovered")){HasHover.Add(Name);Inputs.Add(Event);}
            }
            else if(Widget && Widget->IsA<UComboBoxString>() && Delegate==TEXT("OnSelectionChanged"))
                Inputs.Add(Event);
        }
        if(Inputs.IsEmpty())continue;
        Graph G(BP,Page.Get());
        for(auto* Event:Inputs)Attach(G,Event);
        if(!Check(G,Errors))return false;
    }
    Graph G(BP,Hovers);
    for(const FName Name:Buttons)
        if(!HasHover.Contains(Name))
            if(auto* Hover=Bound(G,*Name.ToString(),TEXT("OnHovered")))Attach(G,Hover);
    return Check(G,Errors)&&Compile(BP,Errors);
}

bool Verify(UWidgetBlueprint* BP,FString& Errors)
{
    auto* Fn=BP && BP->GeneratedClass ? BP->GeneratedClass->FindFunctionByName(Endpoint) : nullptr;
    if(!Fn || !FindFProperty<FIntProperty>(Fn,TEXT("Cue")))
    { Errors+=TEXT("missing UI feedback endpoint on ")+GetNameSafe(BP);return false; }
    TSet<FName> Buttons,Hovers,Combos;
    for(auto& Page:BP->UbergraphPages)
    for(auto& Node:Page->Nodes)
    {
        auto* Event=Cast<UK2Node_ComponentBoundEvent>(Node.Get());
        if(!Event)continue;
        const FName Name=Event->ComponentPropertyName;
        const FName Delegate=Event->DelegatePropertyName;
        auto* Widget=BP->WidgetTree->FindWidget(Name);
        const bool Click=Delegate==TEXT("OnClicked");
        const bool Hover=Delegate==TEXT("OnHovered");
        const bool Combo=Delegate==TEXT("OnSelectionChanged") && Widget && Widget->IsA<UComboBoxString>();
        if(!Combo && (!Widget || !Widget->IsA<UButton>() || !(Click || Hover)))continue;
        auto* First=FirstCall(Event->FindPin(UEdGraphSchema_K2::PN_Then));
        const bool Attached=First && First->FunctionReference.GetMemberName()==Dispatch;
        const bool Expected=!Surface(Name) && !(Click && ConfirmedBySession(Name));
        if(Attached!=Expected || (Hover && Hovers.Contains(Name)) ||
            (Click && Buttons.Contains(Name)) || (Combo && Combos.Contains(Name)))
        { Errors+=TEXT("unexpected UI feedback binding on ")+Name.ToString();return false; }
        if(Attached)
        {
            auto* Source=First->FindPin(TEXT("Source"));
            auto* Programmatic=First->FindPin(TEXT("Programmatic"));
            auto* Cue=First->FindPin(TEXT("Cue"));
            if(!Source || Source->LinkedTo.Num()!=1 || !Programmatic ||
                Programmatic->LinkedTo.Num()!=(Combo?1:0) || !Cue ||
                (Cue->LinkedTo.IsEmpty() && FCString::Atoi(*Cue->DefaultValue)!=(Combo?3:ButtonCue(Name,Hover))))
            { Errors+=TEXT("invalid UI feedback arguments on ")+Name.ToString();return false; }
        }
        if(Combo)Combos.Add(Name);
        if(Hover)Hovers.Add(Name);
        if(Click && !Surface(Name))Buttons.Add(Name);
    }
    for(auto Name:Buttons)if(!Hovers.Contains(Name))
    { Errors+=TEXT("missing hover for ")+Name.ToString();return false; }
    if(Buttons.IsEmpty()){ Errors+=TEXT("empty feedback coverage on ")+GetNameSafe(BP);return false; }
    UE_LOG(LogTemp,Display,TEXT("OSPlus Practice feedback %s: %d buttons, %d hover bindings, %d selectors"),
        *BP->GetName(),Buttons.Num(),Hovers.Num(),Combos.Num());
    return true;
}
}
