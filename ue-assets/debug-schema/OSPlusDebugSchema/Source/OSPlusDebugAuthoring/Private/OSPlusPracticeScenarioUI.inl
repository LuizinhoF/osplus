// A single shared bar on Setup and Bot Rules. Domain state stays in Lua; these
// stock widget graphs only display availability and publish revisioned intents.
namespace PracticeBotUI {
bool ScenarioTree(UWidgetBlueprint* P,FString& Errors)
{
    auto* Tree=P->WidgetTree.Get();
    auto* Body=Cast<UVerticalBox>(Tree->FindWidget(TEXT("PopoverBody")));
    auto* Setup=Tree->FindWidget(TEXT("SetupPanel"));
    if(!Body||!Setup||!Tree->FindWidget(TEXT("BotRulesPanel")))
    { Errors+=TEXT("saved Setup and Bot Rules panels required; ");return false; }
    if(Tree->FindWidget(TEXT("ScenarioControls")))return true;
    auto* Box=Widget<UVerticalBox>(Tree,TEXT("ScenarioControls"));
    Box->SetVisibility(ESlateVisibility::Collapsed);
    Body->InsertChildAt(Body->GetChildIndex(Setup),Box);
    CastChecked<UVerticalBoxSlot>(Box->Slot)->SetPadding(FMargin(0,2,0,12));
    auto* Row=Widget<UHorizontalBox>(Tree,TEXT("ScenarioActions"));Box->AddChildToVerticalBox(Row);
    for(bool Retry:{false,true})
    {
        auto* Action=Button(Tree,Retry?TEXT("ScenarioRetry"):TEXT("ScenarioSave"),Retry?TEXT("RETRY"):TEXT("SAVE SETUP"),12);
        Action->SetIsEnabled(false);
        auto* Slot=Row->AddChildToHorizontalBox(Action);Slot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        Slot->SetPadding(FMargin(Retry?4:0,0,Retry?0:4,0));
    }
    auto* Status=Label(Tree,TEXT("ScenarioStatus"),TEXT(""),11);
    Status->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f));Status->SetAutoWrapText(true);
    Status->SetVisibility(ESlateVisibility::Collapsed);Box->AddChildToVerticalBox(Status)->SetPadding(FMargin(0,4,0,0));
    return true;
}
void DeclareScenario(UWidgetBlueprint* P)
{
    for(const TCHAR* N:{TEXT("ScenarioSaveAllowed"),TEXT("ScenarioRetryAllowed"),TEXT("ScenarioBusy"),TEXT("ScenarioPortuguese"),TEXT("ScenarioReadyToStart")})EnsureState(P,N,Bool());
    for(const TCHAR* N:{TEXT("ScenarioPendingAction"),TEXT("ScenarioPendingRevision")})EnsureState(P,N,Int());
    EnsureState(P,TEXT("ScenarioStatusValue"),Str());
    if(!FindGraph(P,TEXT("OSPlus_SetScenarioState")))
        Declare(P,TEXT("OSPlus_SetScenarioState"),{{TEXT("SaveAllowed"),Bool()},{TEXT("RetryAllowed"),Bool()},{TEXT("Busy"),Bool()},{TEXT("ReadyToStart"),Bool()},{TEXT("Status"),Str()},{TEXT("Portuguese"),Bool()}});
    if(!FindGraph(P,TEXT("OSPlus_ScenarioRequest")))Declare(P,TEXT("OSPlus_ScenarioRequest"),{{TEXT("Action"),Int()}});
    for(const TCHAR* N:{TEXT("OSPlus_RefreshScenario"),TEXT("OSPlus_ClearScenarioIntent"),TEXT("OSPlus_ScenarioFonts")})
        if(!FindGraph(P,N))Declare(P,N,{});
}
UEdGraphPin* ScenarioPage(Graph& G)
{ return G.Binary(TEXT("BooleanOR"),G.IsKind(G.Get(TEXT("ActiveKind")),3),G.IsKind(G.Get(TEXT("ActiveKind")),6)); }
UEdGraphPin* ScenarioAllowed(Graph& G)
{
    auto* Allowed=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),ScenarioPage(G));
    Allowed=G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("CanOpen")));
    for(const TCHAR* N:{TEXT("ScenarioBusy"),TEXT("BotPlacing"),TEXT("BotSpawnMode")})
        Allowed=G.Binary(TEXT("BooleanAND"),Allowed,G.Unary(TEXT("Not_PreBool"),G.Get(N)));
    for(const TCHAR* N:{TEXT("ScenarioPendingAction"),TEXT("SetupPendingAction"),TEXT("BotPendingAction")})
        Allowed=G.Binary(TEXT("BooleanAND"),Allowed,Equal(G,G.Get(N),0));
    return Allowed;
}
UEdGraphPin* ScenarioLocalized(Graph& G,const TCHAR* En,const TCHAR* Pt)
{
    auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));
    G.Lit(Select,TEXT("A"),Pt);G.Lit(Select,TEXT("B"),En);G.Link(G.Get(TEXT("ScenarioPortuguese")),G.Pin(Select,TEXT("bPickA")));
    return G.FromString(Select->GetReturnValuePin());
}
bool ScenarioFunctions(UWidgetBlueprint* P,FString& Errors)
{
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetScenarioState")));auto* E=G.Start();
        for(const TCHAR* N:{TEXT("SaveAllowed"),TEXT("RetryAllowed"),TEXT("Busy"),TEXT("Portuguese"),TEXT("ReadyToStart")})
            E=G.Set(E,*(FString(TEXT("Scenario"))+N),G.In(N));
        E=G.Set(E,TEXT("ScenarioStatusValue"),G.In(TEXT("Status")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshScenario"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_ClearScenarioIntent")));
        auto* E=G.Set(G.Start(),TEXT("ScenarioPendingAction"),nullptr,TEXT("0"));
        E=G.Set(E,TEXT("ScenarioPendingRevision"),nullptr,TEXT("0"));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshScenario"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshScenario")));auto* E=G.Start();
        E=Show(G,E,TEXT("ScenarioControls"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),ScenarioPage(G)));
        E=G.SetText(E,TEXT("ScenarioSaveLabel"),ScenarioLocalized(G,TEXT("SAVE SETUP"),TEXT("SALVAR CENÁRIO")));
        E=G.SetText(E,TEXT("ScenarioRetryLabel"),SelectText(G,G.Get(TEXT("ScenarioReadyToStart")),ScenarioLocalized(G,TEXT("START"),TEXT("INICIAR")),ScenarioLocalized(G,TEXT("RETRY"),TEXT("REPETIR"))));
        auto* SaveTip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("ScenarioSave")));
        G.Link(ScenarioLocalized(G,TEXT("Save positions, facing, energy and bot rules."),TEXT("Salvar posições, direção, energia e regras dos bots.")),G.Pin(SaveTip,TEXT("InToolTipText")));E=G.Chain(E,SaveTip);
        auto* RetryTip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("ScenarioRetry")));
        G.Link(SelectText(G,G.Get(TEXT("ScenarioReadyToStart")),ScenarioLocalized(G,TEXT("Release the Core and arm the saved rules."),TEXT("Soltar o núcleo e preparar as regras salvas.")),ScenarioLocalized(G,TEXT("Restore positions and energy. Reset health and cooldowns."),TEXT("Restaurar posições e energia. Reiniciar vida e recargas."))),G.Pin(RetryTip,TEXT("InToolTipText")));E=G.Chain(E,RetryTip);
        E=G.SetText(E,TEXT("ScenarioStatus"),G.FromString(G.Get(TEXT("ScenarioStatusValue"))));
        auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));G.Link(G.Get(TEXT("ScenarioStatusValue")),G.Pin(Empty,TEXT("InString")));
        E=Show(G,E,TEXT("ScenarioStatus"),G.Unary(TEXT("Not_PreBool"),Empty->GetReturnValuePin()));
        auto* Allowed=ScenarioAllowed(G);
        E=G.Enabled(E,G.Get(TEXT("ScenarioSave")),G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("ScenarioSaveAllowed"))));
        E=G.Enabled(E,G.Get(TEXT("ScenarioRetry")),G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("ScenarioRetryAllowed"))));
        G.End(E);if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_ScenarioRequest")));auto* E=G.Guard(G.Start(),ScenarioAllowed(G));
        auto* Save=G.Binary(TEXT("BooleanAND"),Equal(G,G.In(TEXT("Action")),1),G.Get(TEXT("ScenarioSaveAllowed")));
        auto* Retry=G.Binary(TEXT("BooleanAND"),G.Binary(TEXT("BooleanAND"),Equal(G,G.In(TEXT("Action")),2),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("ScenarioReadyToStart")))),G.Get(TEXT("ScenarioRetryAllowed")));
        auto* Start=G.Binary(TEXT("BooleanAND"),G.Binary(TEXT("BooleanAND"),Equal(G,G.In(TEXT("Action")),3),G.Get(TEXT("ScenarioReadyToStart"))),G.Get(TEXT("ScenarioRetryAllowed")));
        E=G.Guard(E,G.Binary(TEXT("BooleanOR"),Save,G.Binary(TEXT("BooleanOR"),Retry,Start)));
        E=G.Set(E,TEXT("ScenarioPendingRevision"),G.Get(TEXT("SessionRevision")));
        E=G.Set(E,TEXT("ScenarioPendingAction"),G.In(TEXT("Action")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshScenario"))));if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_ScenarioFonts")));auto* E=G.Guard(G.Start(),G.Valid(G.Get(TEXT("BodyFont"))));
        for(const TCHAR* N:{TEXT("ScenarioSaveLabel"),TEXT("ScenarioRetryLabel"),TEXT("ScenarioStatus")})E=SetFont(G,E,N);
        G.End(E);if(!Check(G,Errors))return false;
    }
    UEdGraph* EventGraph=nullptr;
    for(auto& Page:P->UbergraphPages)if(Page->GetName()==TEXT("ScenarioEvents"))EventGraph=Page.Get();
    if(!EventGraph){EventGraph=FBlueprintEditorUtils::CreateNewGraph(P,TEXT("ScenarioEvents"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());FBlueprintEditorUtils::AddUbergraphPage(P,EventGraph);}
    auto Nodes=EventGraph->Nodes;for(auto& Node:Nodes)FBlueprintEditorUtils::RemoveNode(P,Node.Get(),true);
    {
        Graph G(P,EventGraph);
        for(int Action=1;Action<=2;++Action)
        {
            auto* Click=Bound(G,Action==1?TEXT("ScenarioSave"):TEXT("ScenarioRetry"),TEXT("OnClicked"));auto* Request=G.Own(TEXT("OSPlus_ScenarioRequest"));
            if(Action==1)G.Lit(Request,TEXT("Action"),TEXT("1"));
            else {auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));G.Lit(Select,TEXT("A"),TEXT("3"));G.Lit(Select,TEXT("B"),TEXT("2"));G.Link(G.Get(TEXT("ScenarioReadyToStart")),G.Pin(Select,TEXT("bPickA")));G.Link(Select->GetReturnValuePin(),G.Pin(Request,TEXT("Action")));}
            G.Chain(G.Pin(Click,UEdGraphSchema_K2::PN_Then),Request);
        }
        if(!Check(G,Errors))return false;
    }
    return Append(P,TEXT("OSPlus_RefreshDesktop"),TEXT("OSPlus_RefreshScenario"),Errors)
        &&Append(P,TEXT("OSPlus_RefreshSetup"),TEXT("OSPlus_RefreshScenario"),Errors)
        &&Append(P,TEXT("OSPlus_RefreshBotRules"),TEXT("OSPlus_RefreshScenario"),Errors)
        &&Append(P,TEXT("OSPlus_SetFonts"),TEXT("OSPlus_ScenarioFonts"),Errors)
        &&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ClearScenarioIntent"),Errors);
}
}

FString UOSPlusPracticeBotUIAuthoringLibrary::AddPracticeScenarioUI()
{
    using namespace PracticeBotUI;
    auto* P=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker"));
    if(!P)return TEXT("ERROR: saved Practice picker unavailable");
    FString Errors;if(!ScenarioTree(P,Errors))return TEXT("ERROR: ")+Errors;
    DeclareScenario(P);
    if(!Compile(P,Errors)||!ScenarioFunctions(P,Errors)||!Compile(P,Errors))return TEXT("ERROR: ")+Errors;
    const auto Tests=TestPracticeScenarioUI();if(!Tests.StartsWith(TEXT("PASS")))return Tests;
    if(!Save(P))return TEXT("ERROR: scenario picker could not be saved");
    return TEXT("PASS: Save setup and Retry added to Setup and Bot Rules; ")+Tests;
}

FString UOSPlusPracticeBotUIAuthoringLibrary::TestPracticeScenarioUI()
{
    using namespace PracticeBotUI;
    auto* P=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker"));
    if(!P||!P->GeneratedClass)return TEXT("ERROR: saved Practice picker unavailable");
    auto* W=NewObject<UUserWidget>(GetTransientPackage(),P->GeneratedClass);
    if(!W||!W->Initialize())return TEXT("ERROR: scenario fixture initialization");
    FString Errors;int32 Passed=0;auto Check=[&](bool OK,const TCHAR* N){if(OK)++Passed;else Errors+=FString(N)+TEXT("; ");};
    auto B=[&](const TCHAR* N,bool V){if(auto* F=FindFProperty<FBoolProperty>(P->GeneratedClass,N))F->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing "))+N+TEXT("; ");};
    auto I=[&](const TCHAR* N,int32 V){if(auto* IntField=FindFProperty<FIntProperty>(P->GeneratedClass,N))IntField->SetPropertyValue_InContainer(W,V);else if(auto* ByteField=FindFProperty<FByteProperty>(P->GeneratedClass,N))ByteField->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing "))+N+TEXT("; ");};
    auto Get=[&](const TCHAR* N){auto* F=FindFProperty<FIntProperty>(P->GeneratedClass,N);return F?F->GetPropertyValue_InContainer(W):-1;};
    auto Call=[&](const TCHAR* N){auto* F=W->FindFunction(N);if(!F){Errors+=FString(TEXT("missing "))+N+TEXT("; ");return;}FStructOnScope Params(F);W->ProcessEvent(F,Params.GetStructMemory());};
    auto* SaveButton=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("ScenarioSave")));
    auto* RetryButton=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("ScenarioRetry")));
    auto* Box=W->WidgetTree->FindWidget(TEXT("ScenarioControls"));
    auto* Status=W->WidgetTree->FindWidget(TEXT("ScenarioStatus"));
    if(!SaveButton||!RetryButton||!Box||!Status)return TEXT("ERROR: scenario widget tree missing");
    auto* Body=Cast<UVerticalBox>(Box->GetParent());
    Check(Body&&Body->GetChildIndex(Box)<Body->GetChildIndex(W->WidgetTree->FindWidget(TEXT("SetupPanel"))),TEXT("shared controls precede Setup contents"));
    B(TEXT("IsOpen"),true);B(TEXT("CanOpen"),true);I(TEXT("ActiveKind"),3);I(TEXT("SessionRevision"),83);
    B(TEXT("ScenarioSaveAllowed"),true);B(TEXT("ScenarioRetryAllowed"),false);Call(TEXT("OSPlus_RefreshScenario"));
    Check(Box->GetVisibility()==ESlateVisibility::Visible&&SaveButton->GetIsEnabled()&&!RetryButton->GetIsEnabled(),TEXT("first setup allows save and disables Retry"));
    Check(Status->GetVisibility()==ESlateVisibility::Collapsed,TEXT("empty status consumes no description space"));
    RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==0,TEXT("forged unsaved Retry is rejected"));
    SaveButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==1&&Get(TEXT("ScenarioPendingRevision"))==83,TEXT("Save publishes one revisioned intent"));
    B(TEXT("ScenarioRetryAllowed"),true);RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==1,TEXT("pending Save cannot be overwritten by Retry"));
    Call(TEXT("OSPlus_ClearScenarioIntent"));I(TEXT("ActiveKind"),6);Call(TEXT("OSPlus_RefreshBotRules"));
    Check(Box->GetVisibility()==ESlateVisibility::Visible&&RetryButton->GetIsEnabled(),TEXT("Retry is accessible on Bot Rules"));
    RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==2&&Get(TEXT("BotPendingAction"))==0,TEXT("Retry does not run the bot"));
    Call(TEXT("OSPlus_ClearScenarioIntent"));
    {
        auto* Fn=W->FindFunction(TEXT("OSPlus_SetScenarioState"));
        if(!Fn)return TEXT("ERROR: scenario projection function missing");
        FStructOnScope Params(Fn);
        for(const TCHAR* N:{TEXT("SaveAllowed"),TEXT("RetryAllowed"),TEXT("ReadyToStart")})
        {auto* Field=FindFProperty<FBoolProperty>(Fn,N);if(!Field)return TEXT("ERROR: scenario projection boolean missing");Field->SetPropertyValue_InContainer(Params.GetStructMemory(),true);}
        auto* StatusField=FindFProperty<FStrProperty>(Fn,TEXT("Status"));if(!StatusField)return TEXT("ERROR: scenario projection status missing");
        StatusField->SetPropertyValue_InContainer(Params.GetStructMemory(),TEXT("Ready to start"));W->ProcessEvent(Fn,Params.GetStructMemory());
        auto* RetryText=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("ScenarioRetryLabel")));
        Check(RetryText&&RetryText->GetText().ToString()==TEXT("START")&&RetryButton->GetIsEnabled()&&Status->GetVisibility()==ESlateVisibility::Visible,TEXT("moving Core projection offers Start instead of Retry"));
        RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==3&&Get(TEXT("BotPendingAction"))==0,TEXT("Start publishes explicit release intent without bot Run"));
        Call(TEXT("OSPlus_ClearScenarioIntent"));B(TEXT("ScenarioReadyToStart"),false);
    }
    for(const TCHAR* N:{TEXT("ScenarioBusy"),TEXT("BotPlacing"),TEXT("BotSpawnMode")})
    {B(N,true);Call(TEXT("OSPlus_RefreshScenario"));SaveButton->OnClicked.Broadcast();RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==0&&!SaveButton->GetIsEnabled()&&!RetryButton->GetIsEnabled(),TEXT("busy and placement states reject both scenario actions"));B(N,false);}
    for(const TCHAR* N:{TEXT("SetupPendingAction"),TEXT("BotPendingAction")})
    {I(N,1);Call(TEXT("OSPlus_RefreshScenario"));RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==0&&!RetryButton->GetIsEnabled(),TEXT("another pending operation blocks Retry"));I(N,0);}
    B(TEXT("ScenarioSaveAllowed"),false);B(TEXT("ScenarioRetryAllowed"),false);Call(TEXT("OSPlus_RefreshScenario"));SaveButton->OnClicked.Broadcast();RetryButton->OnClicked.Broadcast();
    Check(Get(TEXT("ScenarioPendingAction"))==0&&!SaveButton->GetIsEnabled()&&!RetryButton->GetIsEnabled(),TEXT("read-only guest projection rejects actions"));
    B(TEXT("ScenarioSaveAllowed"),true);B(TEXT("ScenarioRetryAllowed"),true);I(TEXT("ActiveKind"),1);Call(TEXT("OSPlus_RefreshScenario"));RetryButton->OnClicked.Broadcast();
    Check(Box->GetVisibility()==ESlateVisibility::Collapsed&&Get(TEXT("ScenarioPendingAction"))==0,TEXT("character catalog hides and guards scenario bar"));
    I(TEXT("ActiveKind"),3);B(TEXT("IsOpen"),false);RetryButton->OnClicked.Broadcast();Check(Get(TEXT("ScenarioPendingAction"))==0,TEXT("closed picker rejects Retry"));
    B(TEXT("IsOpen"),true);B(TEXT("ScenarioPortuguese"),true);Call(TEXT("OSPlus_RefreshScenario"));
    auto* SaveLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("ScenarioSaveLabel")));auto* RetryLabel=Cast<UTextBlock>(W->WidgetTree->FindWidget(TEXT("ScenarioRetryLabel")));
    Check(SaveLabel&&RetryLabel&&SaveLabel->GetText().ToString()==TEXT("SALVAR CENÁRIO")&&RetryLabel->GetText().ToString()==TEXT("REPETIR"),TEXT("scenario labels follow language"));
    SaveButton->OnClicked.Broadcast();Call(TEXT("OSPlus_Close"));Check(Get(TEXT("ScenarioPendingAction"))==0&&Get(TEXT("ScenarioPendingRevision"))==0,TEXT("close retires scenario intent"));
    TArray<UEdGraph*> Graphs;P->GetAllGraphs(Graphs);int32 SaveEvents=0,RetryEvents=0;bool RuntimeOnly=true;
    for(auto* G:Graphs)for(auto& N:G->Nodes)
    {
        if(auto* Event=Cast<UK2Node_ComponentBoundEvent>(N.Get())){if(Event->ComponentPropertyName==TEXT("ScenarioSave"))++SaveEvents;if(Event->ComponentPropertyName==TEXT("ScenarioRetry"))++RetryEvents;}
        if(auto* C=Cast<UK2Node_CallFunction>(N.Get()))if(auto* F=C->GetTargetFunction())if(F->GetOuterUClass()->GetPathName().Contains(TEXT("OSPlusDebugAuthoring")))RuntimeOnly=false;
    }
    Check(SaveEvents==1&&RetryEvents==1,TEXT("scenario authoring produces one click binding per button"));
    Check(RuntimeOnly,TEXT("scenario cooked graphs call stock runtime functions only"));
    return Errors.IsEmpty()?FString::Printf(TEXT("PASS: %d scenario UI checks"),Passed):TEXT("ERROR: ")+Errors;
}
