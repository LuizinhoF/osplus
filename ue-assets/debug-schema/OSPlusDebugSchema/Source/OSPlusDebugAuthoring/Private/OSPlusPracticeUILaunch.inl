// Trial controls. Lua retains the authoritative launch plan, permissions and
// checkpoint. No game state is changed from the widget or a text change event.
#include "OSPlusPracticeUITrialKeys.inl"
namespace TrialLaunch
{
// Use the same weight and footprint for peer commands. Keep selected states,
// playback, Add and destructive actions distinct from neutral navigation.
void FinishControls(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    const auto Normal=FSlateRoundedBoxBrush(FLinearColor(.028f,.053f,.093f),6.f,PracticeNav::Edge,1.f);
    const auto Hover=FSlateRoundedBoxBrush(FLinearColor(.023f,.13f,.17f),6.f,Training::Mint,1.f);
    const auto Down=FSlateRoundedBoxBrush(FLinearColor(.022f,.084f,.12f),6.f,Training::Mint,1.f);
    const auto Disabled=FSlateRoundedBoxBrush(FLinearColor(.023f,.038f,.065f),6.f);
    auto Command=[&](const TCHAR* Name,int32 Points,float PadX,float PadY,float Min=0,bool Neutral=true){
        auto* B=CastChecked<UButton>(T->FindWidget(Name));
        auto S=B->WidgetStyle;
        S.SetNormalPadding(FMargin(0));S.SetPressedPadding(FMargin(0,1,0,0));
        if(Neutral)S.SetNormal(Normal).SetHovered(Hover).SetPressed(Down).SetDisabled(Disabled);
        B->SetStyle(S);
        B->SetBackgroundColor(FLinearColor::White);
        auto* Slot=CastChecked<UButtonSlot>(B->GetContentSlot());
        Slot->SetPadding(FMargin(PadX,PadY));
        Slot->SetHorizontalAlignment(HAlign_Center);Slot->SetVerticalAlignment(VAlign_Center);
        auto* Caption=CastChecked<UTextBlock>(T->FindWidget(*(B->GetName()+TEXT("Label"))));
        Caption->SetFont(Font(Points,true));
        Caption->SetAutoWrapText(false);
        Caption->SetMinDesiredWidth(Min);
        Caption->SetJustification(ETextJustify::Center);
        if(Neutral)Caption->SetColorAndOpacity(Training::Snow);
        B->GetContent()->SetVisibility(ESlateVisibility::HitTestInvisible);
        return B;
    };
    for(int32 I=0;I<12;++I)
    {
        for(auto* Key:{TEXT("SetupCharacter"),TEXT("SetupRules"),TEXT("StudioPlacePlayer")})
        {
            auto* B=Command(*RowName(Key,I),10,5,10,84);
            auto* Slot=CastChecked<UHorizontalBoxSlot>(B->Slot);
            Slot->SetPadding({5,0,0,0});Slot->SetVerticalAlignment(VAlign_Center);
        }
        auto* Level=CastChecked<USizeBox>(T->FindWidget(*RowName(TEXT("SetupLevelSize"),I)));
        Level->SetWidthOverride(110);Level->SetHeightOverride(36);
        CastChecked<UHorizontalBoxSlot>(Level->Slot)->SetPadding({10,0,0,0});
        CastChecked<USizeBox>(T->FindWidget(*RowName(TEXT("SetupLevelNumberSize"),I)))->SetWidthOverride(38);
        for(auto* Key:{TEXT("SetupLevelMinus"),TEXT("SetupLevelPlus")})Command(*RowName(Key,I),16,0,0);
    }
    for(auto* Key:{TEXT("SetupSpawnTeamButton"),TEXT("StudioSpawnSide"),TEXT("StudioDuplicateBot"),TEXT("OverlayPresets")})
        Command(Key,11,10,8);
    for(auto* Key:{TEXT("SetupAddBot"),TEXT("StudioAddBot")})Command(Key,11,12,8,0,false);
    for(auto* Key:{TEXT("BotPlace"),TEXT("OverlayBotPowers"),TEXT("StudioPlaceCore"),TEXT("StudioCoreAim")})
        Command(Key,11,9,8);
    for(auto* Key:{TEXT("StudioSlower"),TEXT("StudioFaster")})Command(Key,14,0,6,36);
    // Keep the two seed widgets parked for migrations. Neither has an input
    // binding or a request ID, even when upgrading an older widget tree.
    for(auto* Key:{TEXT("OverlaySave"),TEXT("StudioSaveStart")})
    {
        auto* Retired=CastChecked<UButton>(T->FindWidget(Key));
        Retired->SetVisibility(ESlateVisibility::Collapsed);
        Retired->SetIsEnabled(false);
        CastChecked<UTextBlock>(T->FindWidget(*(Retired->GetName()+TEXT("Label"))))->SetText(FText::GetEmpty());
    }
    Command(TEXT("StudioRetryMode"),11,11,8);
    CastChecked<UHorizontalBoxSlot>(T->FindWidget(TEXT("StudioRetryMode"))->Slot)->SetPadding(FMargin(0));
    // Save lives in the header. It opens the library's naming flow.
    EnsureState(P,TEXT("StudioSetupSaveEnabled"),Bool());
    if(!FindGraph(P,TEXT("OSPlus_SetSetupSaveEnabled")))
        Declare(P,TEXT("OSPlus_SetSetupSaveEnabled"),{{TEXT("Allowed"),Bool()}});
    if(!FindGraph(P,TEXT("OSPlus_RefreshSetupSave")))Declare(P,TEXT("OSPlus_RefreshSetupSave"),{});
    if(!T->FindWidget(TEXT("StudioSetupSave")))
    {
        auto* Row=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioFooterActions")));
        auto* Btn=Access::Chip(T,TEXT("StudioSetupSave"));
        auto* Slot=CastChecked<UHorizontalBoxSlot>(Row->InsertChildAt(Row->GetChildIndex(T->FindWidget(TEXT("StudioTrialSpace"))),Btn));
        Slot->SetPadding({6,0,0,0});Slot->SetVerticalAlignment(VAlign_Fill);
    }
    auto* SaveButton=Command(TEXT("StudioSetupSave"),11,12,8,64,false);
    SaveButton->SetStyle(CastChecked<UButton>(T->FindWidget(TEXT("SetupAddBot")))->WidgetStyle);
    SaveButton->SetIsEnabled(false);
    SaveButton->SetVisibility(ESlateVisibility::Collapsed);
    for(auto* Key:{TEXT("StudioRetryDiscard"),TEXT("StudioFieldDiscard")})
    {
        auto* B=Command(Key,12,12,8,138);
        auto Style=B->WidgetStyle;
        Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.23f,.036f,.075f),6.f,FLinearColor(1,.48f,.51f),1.f));
        B->SetStyle(Style);
        CastChecked<UTextBlock>(T->FindWidget(*(B->GetName()+TEXT("Label"))))->SetColorAndOpacity(FLinearColor(1,.54f,.57f));
    }
    for(auto* Key:{TEXT("StudioRetryCancel"),TEXT("StudioFieldCancel")})Command(Key,12,9,8,100);
    for(auto* Key:{TEXT("OverlayBrowse"),TEXT("OverlayHomePresets")})Command(Key,12,13,7);
    Command(TEXT("StudioLaunchReset"),10,9,6);
    // The native state branch adds its own 5x8 inset.
    Command(TEXT("SetupOvertime"),11,7,0,0,false);
}

void RetryPrompt(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    EnsureState(P,TEXT("StudioRetryConfirm"),Bool());
    if(!FindGraph(P,TEXT("OSPlus_SetRetryPending")))
        Declare(P,TEXT("OSPlus_SetRetryPending"),{{TEXT("Pending"),Bool()},{TEXT("Portuguese"),Bool()}});
    if(T->FindWidget(TEXT("StudioRetryPrompt")))return;

    // Discard stays on the opposite side from Retry, even on a double click.
    auto* Footer=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioFooterBody")));
    auto* Prompt=Widget<UHorizontalBox>(T,TEXT("StudioRetryPrompt"));
    Prompt->SetVisibility(ESlateVisibility::Collapsed);
    Footer->AddChildToVerticalBox(Prompt);
    auto* Warning=Label(T,TEXT("StudioRetryWarning"),TEXT(""),13);
    Warning->SetColorAndOpacity(PracticeNav::Gold);
    Warning->SetJustification(ETextJustify::Left);
    Training::Put(Prompt,Access::Chip(T,TEXT("StudioRetryDiscard")),false,0)->SetVerticalAlignment(VAlign_Center);
    Training::Put(Prompt,Access::Chip(T,TEXT("StudioRetryCancel")),false,6)->SetVerticalAlignment(VAlign_Center);
    Training::Put(Prompt,Warning,true,12);

    auto* Stack=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioPhaseStack")));
    auto* Field=Widget<UVerticalBox>(T,TEXT("StudioFieldPrompt"));
    Field->SetVisibility(ESlateVisibility::Collapsed);
    auto* FieldSlot=CastChecked<UVerticalBoxSlot>(Stack->InsertChildAt(2,Field));
    FieldSlot->SetPadding({0,5,0,4});
    FieldSlot->SetHorizontalAlignment(HAlign_Left);
    auto* Space=Widget<USizeBox>(T,TEXT("StudioFieldWarningSize"));
    Space->SetMinDesiredHeight(48); // Reserve the whole 48-unit HUD button row before showing Discard.
    auto* FieldWarning=Label(T,TEXT("StudioFieldWarning"),TEXT(""),13);
    FieldWarning->SetColorAndOpacity(PracticeNav::Gold);
    FieldWarning->SetJustification(ETextJustify::Left);
    CastChecked<USizeBoxSlot>(Space->AddChild(FieldWarning))->SetVerticalAlignment(VAlign_Center);
    Field->AddChildToVerticalBox(Space);
    auto* Choices=Widget<UHorizontalBox>(T,TEXT("StudioFieldChoices"));
    Field->AddChildToVerticalBox(Choices)->SetPadding({0,5,0,0});
    Training::Put(Choices,Access::Chip(T,TEXT("StudioFieldDiscard")),true)->SetVerticalAlignment(VAlign_Fill);
    Training::Put(Choices,Access::Chip(T,TEXT("StudioFieldCancel")),false,6)->SetVerticalAlignment(VAlign_Fill);
}

// Support both first authoring and upgrades from a picker with the old footer.
void ArenaLayout(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    if(!FindGraph(P,TEXT("OSPlus_SetRetrySummary")))
        Declare(P,TEXT("OSPlus_SetRetrySummary"),{{TEXT("Summary"),Str()}});
    EnsureState(P,TEXT("StudioRetryDetail"),Str());
    auto* Prompt=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioRetryPrompt")));
    for(auto* Choice:{TEXT("StudioRetryDiscard"),TEXT("StudioRetryCancel")})
        CastChecked<UHorizontalBoxSlot>(T->FindWidget(Choice)->Slot)->SetVerticalAlignment(VAlign_Center);
    auto* Warning=CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioRetryWarning")));
    Warning->RemoveFromParent();
    Training::Put(Prompt,Warning,true,12);
    Warning->SetFont(Font(11,true));
    Warning->SetAutoWrapText(true);
    auto* OnField=CastChecked<UTextBlock>(T->FindWidget(TEXT("StudioFieldWarning")));
    OnField->SetFont(Font(11,true));
    OnField->SetAutoWrapText(true);
    CastChecked<USizeBox>(T->FindWidget(TEXT("StudioFieldWarningSize")))->SetWidthOverride(290);
    // The map itself identifies the arena. Keep the rule toggle beside it
    // and reserve the extra vertical space for the lineup.
    auto* Map=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("OverlayField")));
    auto* Toggles=T->FindWidget(TEXT("OverlayConditions"));
    if(Toggles->GetParent()!=Map)
    {
        Toggles->RemoveFromParent();
        Training::Put(Map,Toggles,false,12)->SetVerticalAlignment(VAlign_Center);
    }
    T->FindWidget(TEXT("StudioFieldHeading"))->SetVisibility(ESlateVisibility::Collapsed);
    T->FindWidget(TEXT("StudioLibrarySurface"))->SetVisibility(ESlateVisibility::Collapsed);
    auto* List=CastChecked<USizeBox>(T->FindWidget(TEXT("SetupListSize")));
    List->SetMaxDesiredHeight(316);
    for(auto* Id:{TEXT("StudioLaunchSurface"),TEXT("StudioLineupSurface"),TEXT("StudioFieldSurface")})
    {
        auto* Surface=CastChecked<UBorder>(T->FindWidget(Id));
        Surface->SetBrush(FSlateRoundedBoxBrush(FLinearColor(.013f,.029f,.058f),6.f));
        Surface->SetPadding(FMargin(10,8));
    }
    for(auto* Id:{TEXT("OverlayMapsQuick"),TEXT("StudioPlaceCore"),TEXT("StudioCoreAim")})
    {
        auto* Item=CastChecked<UButton>(T->FindWidget(Id));
        auto Style=Item->WidgetStyle;
        Style.SetNormal(FSlateRoundedBoxBrush(FLinearColor(.025f,.051f,.091f),5.f,PracticeNav::Edge,1.f));
        Style.SetHovered(FSlateRoundedBoxBrush(FLinearColor(.02f,.105f,.14f),5.f,Training::Mint,1.f));
        Item->SetStyle(Style);
    }
}

void Tree(UWidgetBlueprint* P)
{
    auto* T=P->WidgetTree.Get();
    if(T->FindWidget(TEXT("StudioTransport"))){RetryPrompt(P);FinishControls(P);ArenaLayout(P);return;}
    EnsureState(P,TEXT("StudioCoreSpeed"),Int());
    EnsureState(P,TEXT("StudioRetryHold"),Bool());
    const auto Chord=Type(UEdGraphSchema_K2::PC_Struct,FInputChord::StaticStruct());
    for(auto* N:{TEXT("StudioStartKey"),TEXT("StudioRetryKey")})EnsureState(P,N,Chord);
    Declare(P,TEXT("OSPlus_SetTrialKeys"),{{TEXT("StartKey"),Chord},{TEXT("RetryKey"),Chord}});
    Declare(P,TEXT("OSPlus_SetLaunch"),{{TEXT("Speed"),Int()},{TEXT("Hold"),Bool()},{TEXT("Detail"),Str()}});
    Declare(P,TEXT("OSPlus_SetLaunchOrigin"),{{TEXT("X"),Real(true)},{TEXT("Y"),Real(true)},{TEXT("Z"),Real(true)}});
    Declare(P,TEXT("OSPlus_RefreshLaunch"),{});

    // Keep the native queue banner clear. Only the buttons take game input.
    EnsureState(P,TEXT("StudioTrialActive"),Bool());
    Declare(P,TEXT("OSPlus_SetTrialPresence"),{{TEXT("Active"),Bool()}});
    auto* Transport=Widget<UHorizontalBox>(T,TEXT("StudioPlayRow"));
    auto* PlaySize=Widget<USizeBox>(T,TEXT("StudioTransport"));
    PlaySize->SetWidthOverride(254);PlaySize->AddChild(Transport);
    auto* Stack=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioPhaseStack")));
    Stack->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    for(auto* Child:Stack->GetAllChildren())Child->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* PlaySlot=CastChecked<UVerticalBoxSlot>(Stack->InsertChildAt(1,PlaySize));
    PlaySlot->SetPadding({0,5,0,4});PlaySlot->SetHorizontalAlignment(HAlign_Left);
    for(auto* Name:{TEXT("OverlayStart"),TEXT("OverlayStartFooter")})
    {
        auto* Start=CastChecked<UButton>(T->FindWidget(Name));
        auto Style=Start->WidgetStyle;
        Style.Disabled=FSlateRoundedBoxBrush(FLinearColor(.32f,.39f,.47f),8.f);
        Start->SetStyle(Style);
    }
    auto Move=[&](UHorizontalBox* Row,const TCHAR* N,bool Fill,float Gap){
        auto* B=T->FindWidget(N);
        B->RemoveFromParent();
        Training::Put(Row,B,Fill,Gap)->SetVerticalAlignment(VAlign_Fill);
    };
    Move(Transport,TEXT("OverlayStart"),true,0);
    Move(Transport,TEXT("OverlayRetry"),true,6);
    // Keep playback anchored at the same edge in both editor panels.
    auto* Actions=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioFooterActions")));
    Move(Actions,TEXT("OverlaySave"),false,0);
    Move(Actions,TEXT("StudioSaveStart"),false,6);
    Training::Put(Actions,Access::Chip(T,TEXT("StudioRetryMode")),false,6)->SetVerticalAlignment(VAlign_Fill);
    Training::Put(Actions,Widget<USizeBox>(T,TEXT("StudioTrialSpace")),true,0);
    for(auto* Id:{TEXT("OverlayStartFooter"),TEXT("OverlayRetryFooter")})
    {
        Move(Actions,Id,false,6);
        auto* Frame=CastChecked<USizeBox>(T->FindWidget(*(FString(TEXT("Dock"))+Id+TEXT("Box"))));
        Frame->SetWidthOverride(118);
        CastChecked<USizeBoxSlot>(Frame->GetContentSlot())->SetPadding({7,0});
    }
    Move(CastChecked<UHorizontalBox>(T->FindWidget(TEXT("StudioWhoBand"))),TEXT("BotRemove"),false,6);
    CastChecked<UTextBlock>(T->FindWidget(TEXT("BotRemoveLabel")))->SetColorAndOpacity(FLinearColor(1,.48f,.51f));

    auto* Setup=CastChecked<UVerticalBox>(T->FindWidget(TEXT("SetupPanel")));
    auto* Launch=PracticeNav::Surface(T,TEXT("StudioLaunchSurface"),{11,7,11,9});
    CastChecked<UVerticalBoxSlot>(Setup->InsertChildAt(1,Launch))->SetPadding({0,8,0,0});
    auto* Panel=Widget<UVerticalBox>(T,TEXT("StudioLaunchBody"));
    Launch->AddChild(Panel);
    auto* Top=Widget<UHorizontalBox>(T,TEXT("StudioLaunchTop"));
    Panel->AddChildToVerticalBox(Top)->SetPadding({0,0,0,4});
    PracticeNav::Section(T,Top,Label(T,TEXT("StudioLaunchHeading"),TEXT("CORE"),13),PracticeNav::Gold,false);
    auto* Detail=Label(T,TEXT("StudioLaunchDetail"),TEXT(""),12);
    Detail->SetJustification(ETextJustify::Left);
    Detail->SetColorAndOpacity(Training::Snow);
    Training::Put(Top,Detail,true,14);
    Training::Put(Top,Button(T,TEXT("StudioLaunchReset"),TEXT("Reset"),11),false,6);
    auto* Row=Widget<UHorizontalBox>(T,TEXT("StudioLaunchRow"));
    Panel->AddChildToVerticalBox(Row);
    Move(Row,TEXT("StudioPlaceCore"),true,0);
    auto* Place=CastChecked<UButton>(T->FindWidget(TEXT("StudioPlaceCore")));
    auto* Aim=Access::Chip(T,TEXT("StudioCoreAim"));
    Place->SetStyle(Aim->WidgetStyle);
    Training::Put(Row,Aim,true,6)->SetVerticalAlignment(VAlign_Fill);
    Training::Put(Row,Label(T,TEXT("StudioSpeedCaption"),TEXT("Speed"),12),false,16);
    Training::Put(Row,Access::Chip(T,TEXT("StudioSlower"),14),false,8);
    auto* Field=Widget<USizeBox>(T,TEXT("StudioSpeedSize"));Field->SetWidthOverride(76);
    auto* Input=OverlayInput(T,TEXT("StudioSpeedInput"),TEXT("0"));
    Input->SetJustification(ETextJustify::Center);
    Input->SetClearKeyboardFocusOnCommit(true);
    Field->AddChild(Input);Training::Put(Row,Field,false,4);
    Training::Put(Row,Access::Chip(T,TEXT("StudioFaster"),14),false,4);
    Training::Put(Row,Label(T,TEXT("StudioSpeedUnits"),TEXT("u/s"),11),false,6);
    CastChecked<USizeBox>(T->FindWidget(TEXT("SetupListSize")))->SetMaxDesiredHeight(276);
    RetryPrompt(P);
    FinishControls(P);
    ArenaLayout(P);
}

UEdGraphPin* CanSaveSetup(Graph& G)
{
    auto* Allowed=G.Binary(TEXT("BooleanAND"),OverlayPage(G),OverlayIdle(G));
    for(auto* Flag:{TEXT("IsOpen"),TEXT("OverlayHost"),TEXT("OverlayPaused"),TEXT("SetupAllowed"),
        TEXT("SetupShared"),TEXT("StudioSetupSaveEnabled")})
        Allowed=G.Binary(TEXT("BooleanAND"),Allowed,G.Get(Flag));
    return G.Binary(TEXT("BooleanAND"),Allowed,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("StudioRetryConfirm"))));
}

bool Graphs(UWidgetBlueprint* P,FString& Errors)
{
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetSetupSaveEnabled")));
        auto* E=G.Set(G.Start(),TEXT("StudioSetupSaveEnabled"),G.In(TEXT("Allowed")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshSetupSave"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshSetupSave")));
        auto* E=Show(G,G.Start(),TEXT("StudioSetupSave"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),OverlayPage(G)));
        G.End(G.Enabled(E,G.Get(TEXT("StudioSetupSave")),CanSaveSetup(G)));
        if(!Check(G,Errors))return false;
    }
    if(!Append(P,TEXT("OSPlus_ClearSetupIntent"),TEXT("OSPlus_RefreshSetupSave"),Errors))return false;
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetRetrySummary")));
        auto* E=G.Set(G.Start(),TEXT("StudioRetryDetail"),G.In(TEXT("Summary")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshLaunch"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetRetryPending")));
        auto* E=G.Set(G.Start(),TEXT("StudioRetryConfirm"),G.In(TEXT("Pending")));
        E=G.Set(E,TEXT("OverlayPortuguese"),G.In(TEXT("Portuguese")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshPracticeDock"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetTrialPresence")));
        auto* E=G.Set(G.Start(),TEXT("StudioTrialActive"),G.In(TEXT("Active")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshPracticeDock"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetTrialKeys")));
        auto* E=G.Set(G.Start(),TEXT("StudioStartKey"),G.In(TEXT("StartKey")));
        G.End(G.Set(E,TEXT("StudioRetryKey"),G.In(TEXT("RetryKey"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetLaunchOrigin")));
        auto* V=G.Call(UKismetMathLibrary::StaticClass(),TEXT("MakeVector"));
        for(auto* Axis:{TEXT("X"),TEXT("Y"),TEXT("Z")})G.Link(G.In(Axis),G.Pin(V,Axis));
        G.End(G.Set(G.Start(),TEXT("StudioDraftOrigin"),V->GetReturnValuePin()));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_SetLaunch")));
        auto* E=G.Set(G.Start(),TEXT("StudioCoreSpeed"),G.In(TEXT("Speed")));
        E=G.Set(E,TEXT("StudioRetryHold"),G.In(TEXT("Hold")));
        E=G.SetText(E,TEXT("StudioLaunchDetail"),G.FromString(G.In(TEXT("Detail"))));
        E=OverlaySetNumber(G,E,TEXT("StudioSpeedInput"),G.In(TEXT("Speed")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshLaunch"))));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(P,Reset(P,TEXT("OSPlus_RefreshLaunch")));
        auto* Host=G.Get(TEXT("OverlayHost"));
        auto* Editable=G.Binary(TEXT("BooleanAND"),Host,G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayPaused")),OverlayIdle(G)));
        auto* E=Show(G,G.Start(),TEXT("StudioLaunchSurface"),Host);
        E=Show(G,E,TEXT("StudioRetryMode"),Host);
        E=G.Enabled(E,G.Get(TEXT("StudioLaunchSurface")),Editable);
        E=G.Enabled(E,G.Get(TEXT("StudioRetryMode")),Editable);
        E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshSetupSave")));
        auto* Speed=G.Get(TEXT("StudioCoreSpeed"));
        E=G.Enabled(E,G.Get(TEXT("StudioSlower")),G.Unary(TEXT("Not_PreBool"),Equal(G,Speed,0)));
        E=G.Enabled(E,G.Get(TEXT("StudioFaster")),G.Unary(TEXT("Not_PreBool"),Equal(G,Speed,3000)));
        auto Text=[&](const TCHAR* Key,const TCHAR* En,const TCHAR* Pt){
            E=G.SetText(E,Key,OverlayLocalized(G,En,Pt));
        };
        auto* Detail=G.Get(TEXT("StudioRetryDetail"));
        auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));
        G.Link(Detail,G.Pin(Empty,TEXT("InString")));
        auto* Question=SelectText(G,Empty->GetReturnValuePin(),
            OverlayLocalized(G,TEXT("Discard setup changes?"),TEXT("Descartar alterações do treino?")),G.FromString(Detail));
        for(auto* Name:{TEXT("StudioRetryWarning"),TEXT("StudioFieldWarning")})
            E=G.SetText(E,Name,Question);
        for(auto* Name:{TEXT("StudioRetryDiscardLabel"),TEXT("StudioFieldDiscardLabel")})
            Text(Name,TEXT("Discard & Retry"),TEXT("Descartar e repetir"));
        for(auto* Name:{TEXT("StudioRetryCancelLabel"),TEXT("StudioFieldCancelLabel")})
            Text(Name,TEXT("Cancel"),TEXT("Cancelar"));
        Text(TEXT("StudioLaunchHeading"),TEXT("CORE LAUNCH"),TEXT("LANÇAMENTO"));
        Text(TEXT("StudioLaunchResetLabel"),TEXT("Reset"),TEXT("Restaurar"));
        Text(TEXT("StudioPlaceCoreLabel"),TEXT("Set position"),TEXT("Posicionar"));
        Text(TEXT("StudioCoreAimLabel"),TEXT("Set direction"),TEXT("Mirar"));
        Text(TEXT("StudioSpeedCaption"),TEXT("Speed"),TEXT("Velocidade"));
        Text(TEXT("StudioSlowerLabel"),TEXT("−"),TEXT("−"));
        Text(TEXT("StudioFasterLabel"),TEXT("+"),TEXT("+"));
        Text(TEXT("StudioSetupSaveLabel"),TEXT("SAVE"),TEXT("SALVAR"));
        E=G.SetText(E,TEXT("StudioRetryModeLabel"),SelectText(G,G.Get(TEXT("StudioRetryHold")),
            OverlayLocalized(G,TEXT("Pause"),TEXT("Pausar")),
            OverlayLocalized(G,TEXT("Play"),TEXT("Jogar"))));
        auto Tip=[&](const TCHAR* Name,const TCHAR* En,const TCHAR* Pt){
            auto* Set=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(Name));
            G.Link(OverlayLocalized(G,En,Pt),G.Pin(Set,TEXT("InToolTipText")));
            E=G.Chain(E,Set);
        };
        Tip(TEXT("StudioRetryMode"),TEXT("Toggle between playing immediately and waiting for Start after Retry."),
            TEXT("Alterne entre jogar imediatamente e esperar por Iniciar ao repetir."));
        Tip(TEXT("StudioSetupSave"),TEXT("Save the current setup to your library."),TEXT("Salvar o treino atual na biblioteca."));
        Tip(TEXT("StudioSpeedInput"),TEXT("0 to 3000 units per second. Zero keeps the Core still."),
            TEXT("0 a 3000 unidades por segundo. Zero deixa o Núcleo parado."));
        Tip(TEXT("StudioLaunchReset"),TEXT("Reset the Core to the map spawn at rest."),TEXT("Voltar ao início do mapa com o Núcleo parado."));
        G.End(E);
        if(!Check(G,Errors))return false;
    }
    Graph G(P,OverlayEvents(P,TEXT("PracticeLaunchEvents")));
    auto Begin=[&](const TCHAR* Name,const TCHAR* Event){
        auto* Fire=Bound(G,Name,Event);
        auto* E=G.Guard(G.Pin(Fire,UEdGraphSchema_K2::PN_Then),OverlayIdle(G));
        return G.Guard(E,G.Binary(TEXT("BooleanAND"),G.Get(TEXT("OverlayHost")),G.Get(TEXT("OverlayPaused"))));
    };
    auto Request=[&](UEdGraphPin* E,int32 Code,UEdGraphPin* Value,const TCHAR* Token){
        auto* Call=G.Own(TEXT("OSPlus_SetupRequest"));
        G.Lit(Call,TEXT("Action"),*FString::FromInt(Code));
        G.Lit(Call,TEXT("Token"),Token);
        if(Value)G.Link(Value,G.Pin(Call,TEXT("Value")));else G.Lit(Call,TEXT("Value"),TEXT("0"));
        G.Chain(E,Call);
    };
    Request(Begin(TEXT("StudioCoreAim"),TEXT("OnClicked")),11,nullptr,TEXT("coreAim"));
    Request(Begin(TEXT("StudioLaunchReset"),TEXT("OnClicked")),13,nullptr,TEXT(""));
    Request(Begin(TEXT("StudioRetryMode"),TEXT("OnClicked")),14,nullptr,TEXT(""));
    auto* SaveClick=Bound(G,TEXT("StudioSetupSave"),TEXT("OnClicked"));
    Request(G.Guard(G.Pin(SaveClick,UEdGraphSchema_K2::PN_Then),CanSaveSetup(G)),15,nullptr,TEXT(""));
    for(int Delta:{-100,100})
    {
        auto* E=Begin(Delta>0?TEXT("StudioFaster"):TEXT("StudioSlower"),TEXT("OnClicked"));
        auto* Next=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));
        G.Link(G.Get(TEXT("StudioCoreSpeed")),G.Pin(Next,TEXT("A")));
        G.Lit(Next,TEXT("B"),*FString::FromInt(Delta));
        auto* Limit=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));
        G.Link(Next->GetReturnValuePin(),G.Pin(Limit,TEXT("Value")));
        G.Lit(Limit,TEXT("Min"),TEXT("0"));G.Lit(Limit,TEXT("Max"),TEXT("3000"));
        Request(E,12,Limit->GetReturnValuePin(),TEXT(""));
    }
    const auto* Key=TEXT("StudioSpeedInput");
    auto* Valid=G.Branch(Begin(Key,TEXT("OnTextCommitted")),OverlayValidNumber(G,Key,0,3000));
    OverlaySetNumber(G,Valid->GetElsePin(),Key,G.Get(TEXT("StudioCoreSpeed")));
    auto* Value=OverlayNumber(G,Key);
    auto* Changed=G.Guard(Valid->GetThenPin(),G.Binary(TEXT("NotEqual_IntInt"),Value,G.Get(TEXT("StudioCoreSpeed"))));
    Request(Changed,12,Value,TEXT(""));
    return Check(G,Errors)&&TrialKeys::Graphs(P,Errors);
}
}
