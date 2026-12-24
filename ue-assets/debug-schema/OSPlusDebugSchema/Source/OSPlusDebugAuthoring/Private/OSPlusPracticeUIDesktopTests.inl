// Included by OSPlusPracticeUIAuthoring.cpp after its PracticeUI helpers.
// Executes the generated assets. The temporary Slate surface has no player
// controller and is never shown, so the native close guard cannot take game
// viewport ownership. Every fixture is strongly held through Slate teardown.
#include "Framework/Application/SlateApplication.h"
#include "Layout/WidgetPath.h"
#include "Misc/ScopeExit.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SWindow.h"
#include "Engine/TextureRenderTarget2D.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Rendering/SlateRenderer.h"
#include "Slate/WidgetRenderer.h"

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUIOptions()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker")));
    if(!Picker||!Picker->GeneratedClass) return TEXT("ERROR: Options picker is unavailable.");
    TStrongObjectPtr<UUserWidget> Hold(NewObject<UUserWidget>(GetTransientPackage(),Picker->GeneratedClass));
    auto* P=Hold.Get();
    if(!P||!P->Initialize()) return TEXT("ERROR: Options fixture initialization failed.");
    auto* Setter=P->FindFunction(TEXT("OSPlus_SetOptionsLanguage"));
    auto* Language=Setter?FindFProperty<FBoolProperty>(Setter,TEXT("BrazilianPortuguese")):nullptr;
    auto* Open=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("IsOpen"));
    auto* Kind=FindFProperty<FByteProperty>(P->GetClass(),TEXT("ActiveKind"));
    auto* Busy=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("PendingBusy"));
    auto* Revision=FindFProperty<FIntProperty>(P->GetClass(),TEXT("PendingRevision"));
    if(!Setter||!Language||!Open||!Kind||!Busy||!Revision) return TEXT("ERROR: Options setter or preserved interaction state missing.");
    for(const auto& Label:OptionsLabels)
        if(!Cast<UTextBlock>(P->WidgetTree->FindWidget(Label.Widget))) return FString(TEXT("ERROR: Options fixture label missing: "))+Label.Widget;
    FString Errors; TArray<FString> Passed;
    auto Require=[&](bool OK,const TCHAR* Label)
    { if(OK) Passed.Add(Label); else Errors+=FString(Label)+TEXT(" failed; "); };
    Require(EditorFree(Picker),TEXT("Options extension uses only runtime nodes"));
    Open->SetPropertyValue_InContainer(P,true); Kind->SetPropertyValue_InContainer(P,2);
    Busy->SetPropertyValue_InContainer(P,true); Revision->SetPropertyValue_InContainer(P,17);
    for(const bool Portuguese:{false,true,false})
    {
        FStructOnScope Params(Setter); Language->SetPropertyValue_InContainer(Params.GetStructMemory(),Portuguese);
        P->ProcessEvent(Setter,Params.GetStructMemory());
        bool Correct=true;
        for(const auto& Label:OptionsLabels)
            Correct &= CastChecked<UTextBlock>(P->WidgetTree->FindWidget(Label.Widget))->GetText().ToString()==(Portuguese?Label.Portuguese:Label.English);
        Require(Correct,Portuguese?TEXT("PT-BR renders OPÇÕES and translated hints"):TEXT("English renders OPTIONS and restores English hints"));
    }
    Require(Open->GetPropertyValue_InContainer(P)&&Kind->GetPropertyValue_InContainer(P)==2&&
        Busy->GetPropertyValue_InContainer(P)&&Revision->GetPropertyValue_InContainer(P)==17,
        TEXT("language refresh preserves the open page and pending selection"));
    auto* Keys=CastChecked<UTextBlock>(P->WidgetTree->FindWidget(TEXT("ShortcutsText")));
    const FString Shortcuts=Keys->GetText().ToString();
    Require(!Shortcuts.Contains(TEXT("F8"))&&!Shortcuts.Contains(TEXT("F9"))&&
        Shortcuts.Contains(TEXT("F10"))&&Shortcuts.Contains(TEXT("F11"))&&Shortcuts.Contains(TEXT("ESC")),
        TEXT("only team awakening and panel-close shortcuts are listed"));
    return Errors.IsEmpty()?FString::Printf(TEXT("PASS %d Options display controls: %s."),Passed.Num(),*FString::Join(Passed,TEXT(", "))):TEXT("ERROR: ")+Errors;
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUIDesktop()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker")));
    auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(!Picker||!Tile) return TEXT("ERROR: desktop assets missing.");
    FString Errors;
    if(!Compile(Tile,Errors)||!Compile(Picker,Errors)) return TEXT("ERROR: ")+Errors;
    TArray<FString> Passed;
    auto Require=[&](bool OK,const TCHAR* Label)
    { if(OK) Passed.Add(Label); else Errors+=FString(Label)+TEXT(" failed; "); };
    Require(EditorFree(Picker)&&EditorFree(Tile),TEXT("desktop assets use runtime nodes only"));
    Require(DesktopStylesValid(Picker,Errors)&&DesktopStylesValid(Tile,Errors),
        TEXT("serialized desktop styles preserve their authored fixed corner radius"));
    Require(!HasCall(Picker,TEXT("SetInputMode_GameOnly"))&&
        NewGameInputParameters(OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameAndUIEx"))),
        TEXT("desktop close preserves the established cursor-compatible input mode"));

    TStrongObjectPtr<UUserWidget> PickerHold(NewObject<UUserWidget>(GetTransientPackage(),Picker->GeneratedClass));
    TStrongObjectPtr<UUserWidget> CharAHold(NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass));
    TStrongObjectPtr<UUserWidget> CharBHold(NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass));
    TStrongObjectPtr<UUserWidget> MapAHold(NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass));
    TStrongObjectPtr<UUserWidget> MapBHold(NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass));
    TStrongObjectPtr<UUserWidget> AwakeningHold(NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass));
    TStrongObjectPtr<UUserWidget> AwakeningBHold(NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass));
    auto* P=PickerHold.Get(); auto* CA=CharAHold.Get(); auto* CB=CharBHold.Get();
    auto* MA=MapAHold.Get(); auto* MB=MapBHold.Get(); auto* A=AwakeningHold.Get(); auto* AB=AwakeningBHold.Get();
    for(auto* W:{P,CA,CB,MA,MB,A,AB})
        if(!W||!W->Initialize()) return TEXT("ERROR: desktop fixture initialization failed.");
    auto* Navigation=Cast<UHorizontalBox>(P->WidgetTree->FindWidget(TEXT("DesktopNavigation")));
    auto* Shield=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("OutsideDismiss")));
    auto* Choice=P->WidgetTree->FindWidget(TEXT("ChoiceMenu"));
    auto* Filters=P->WidgetTree->FindWidget(TEXT("Filters"));
    auto* Popover=P->WidgetTree->FindWidget(TEXT("Popover"));
    auto* Search=Cast<UEditableTextBox>(P->WidgetTree->FindWidget(TEXT("Search")));
    auto* Characters=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Characters")));
    auto* Awakenings=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Awakenings")));
    auto* Maps=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Maps")));
    auto* Shortcuts=P->WidgetTree->FindWidget(TEXT("ShortcutsText"));
    auto* NoResults=P->WidgetTree->FindWidget(TEXT("NoResults"));
    auto* CharacterButton=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("CharacterButton")));
    auto* AwakeningButton=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("AwakeningButton")));
    auto* MapButton=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("MapButton")));
    auto* ShortcutsButton=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("ShortcutsButton")));
    auto* TileButton=Cast<UButton>(CA->WidgetTree->FindWidget(TEXT("TileButton")));
    auto* Active=FindFProperty<FByteProperty>(P->GetClass(),TEXT("ActiveKind"));
    auto* Open=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("IsOpen"));
    auto* CanOpen=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanOpen"));
    auto* CanCharacter=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanChooseCharacter"));
    auto* CanAwakening=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanChooseAwakening"));
    auto* CanMap=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanChooseMap"));
    auto* OnlyEquipped=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("EquippedOnly"));
    auto* OpenRequest=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("OpenRequestReady"));
    auto* Busy=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("PendingBusy"));
    auto* VisibleCount=FindFProperty<FIntProperty>(P->GetClass(),TEXT("VisibleItemCount"));
    if(!Navigation||!Shield||!Choice||!Filters||!Popover||!Search||!Characters||!Awakenings||!Maps||!Shortcuts||!NoResults||
        !CharacterButton||!AwakeningButton||!MapButton||!ShortcutsButton||!TileButton||!Active||!Open||!CanOpen||
        !CanCharacter||!CanAwakening||!CanMap||!OnlyEquipped||!OpenRequest||!Busy||!VisibleCount)
        return TEXT("ERROR: desktop widgets or reflected state missing.");
    Require(Cast<UCanvasPanel>(P->WidgetTree->RootWidget)!=nullptr&&Shield->GetVisibility()==ESlateVisibility::Collapsed,
        TEXT("desktop has a canvas root and no closed backdrop hit target"));
    auto* QueueButton=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("QueueButton")));
    Require(Navigation->GetChildrenCount()==(QueueButton?5:4)&&(!QueueButton||QueueButton->GetParent()==Navigation)&&CharacterButton->GetParent()==Navigation&&
        AwakeningButton->GetParent()==Navigation&&MapButton->GetParent()==Navigation&&ShortcutsButton->GetParent()==Navigation,
        TEXT("all existing category controls share persistent desktop navigation"));

    auto Call=[&](UObject* Target,const TCHAR* Function,TFunctionRef<void(UFunction*,uint8*)> Fill)
    {
        auto* Fn=Target->FindFunction(Function);
        if(!Fn) { Errors+=FString(Function)+TEXT(" missing; "); return false; }
        FStructOnScope Params(Fn); const int32 Before=Errors.Len(); Fill(Fn,Params.GetStructMemory());
        if(Errors.Len()!=Before) return false;
        Target->ProcessEvent(Fn,Params.GetStructMemory()); return true;
    };
    auto Empty=[](UFunction*,uint8*) {};
    auto BoolArg=[&](UFunction* Fn,uint8* Params,const TCHAR* Name,bool Value)
    {
        auto* Field=FindFProperty<FBoolProperty>(Fn,Name);
        if(Field) Field->SetPropertyValue_InContainer(Params,Value); else Errors+=FString(Name)+TEXT(" bool signature missing; ");
    };
    auto Navigate=[&](uint8 Kind)
    {
        return Call(P,TEXT("OSPlus_Navigate"),[&](UFunction* Fn,uint8* Params)
        {
            auto* Field=FindFProperty<FByteProperty>(Fn,TEXT("Kind"));
            if(Field) Field->SetPropertyValue_InContainer(Params,Kind); else Errors+=TEXT("navigation Kind signature missing; ");
        });
    };
    auto Refresh=[&]() { return Call(P,TEXT("OSPlus_RefreshFilters"),Empty); };
    auto Ready=[&](uint8 Kind=1)
    {
        Open->SetPropertyValue_InContainer(P,true); CanOpen->SetPropertyValue_InContainer(P,true);
        CanCharacter->SetPropertyValue_InContainer(P,true); CanAwakening->SetPropertyValue_InContainer(P,true);
        CanMap->SetPropertyValue_InContainer(P,true); Busy->SetPropertyValue_InContainer(P,false);
        OpenRequest->SetPropertyValue_InContainer(P,false); Active->SetPropertyValue_InContainer(P,Kind);
        Search->SetText(FText::GetEmpty()); Refresh();
    };
    auto Setup=[&](UUserWidget* Target,const TCHAR* Function,UObject* Data,FName Id,bool Equipped)
    {
        return Call(Target,Function,[&](UFunction* Fn,uint8* Params)
        {
            auto* Parent=FindFProperty<FObjectPropertyBase>(Fn,TEXT("Parent"));
            auto* Native=FindFProperty<FObjectPropertyBase>(Fn,TEXT("Data"));
            auto* IdField=FindFProperty<FNameProperty>(Fn,TEXT("Id"));
            if(!Parent||!Native||!IdField) { Errors+=TEXT("desktop native tile setup signature missing; "); return; }
            Parent->SetObjectPropertyValue_InContainer(Params,P); Native->SetObjectPropertyValue_InContainer(Params,Data);
            IdField->SetPropertyValue_InContainer(Params,Id); BoolArg(Fn,Params,TEXT("Equipped"),Equipped);
        });
    };
    TStrongObjectPtr<UPMCharacterData> Juliette(NewObject<UPMCharacterData>()), Estelle(NewObject<UPMCharacterData>());
    TStrongObjectPtr<UPMGameTerrainData> Ahten(NewObject<UPMGameTerrainData>()), Oni(NewObject<UPMGameTerrainData>());
    TStrongObjectPtr<UPMTrainingData> Training(NewObject<UPMTrainingData>());
    TStrongObjectPtr<UPMTrainingData> TrainingB(NewObject<UPMTrainingData>());
    Juliette->InGameName=FText::FromString(TEXT("Juliette")); Estelle->InGameName=FText::FromString(TEXT("Estelle"));
    Ahten->Name=FText::FromString(TEXT("Ahten City")); Oni->Name=FText::FromString(TEXT("Oni Village"));
    Training->InGameName=FText::FromString(TEXT("Rapid Fire"));
    Training->TrainingShortDescription=FText::FromString(TEXT("Gain primary ability cooldown reduction."));
    TrainingB->InGameName=FText::FromString(TEXT("Built Different"));
    TrainingB->TrainingShortDescription=FText::FromString(TEXT("Gain size and hit harder with Strike."));
    Setup(CA,TEXT("OSPlus_SetCharacter"),Juliette.Get(),TEXT("CD_FlexibleBrawler"),true);
    Setup(CB,TEXT("OSPlus_SetCharacter"),Estelle.Get(),TEXT("CD_EmpoweringEnchanter"),false);
    Setup(MA,TEXT("OSPlus_SetMap"),Ahten.Get(),TEXT("GTD_AhtenCity"),true);
    Setup(MB,TEXT("OSPlus_SetMap"),Oni.Get(),TEXT("GTD_OniVillage"),false);
    Setup(A,TEXT("OSPlus_SetAwakening"),Training.Get(),TEXT("TD_RapidFire"),false);
    Setup(AB,TEXT("OSPlus_SetAwakening"),TrainingB.Get(),TEXT("TD_BuiltDifferent"),true);
    if(!Errors.IsEmpty()) return TEXT("ERROR desktop fixture setup: ")+Errors;
    Characters->AddChildToWrapBox(CA); Characters->AddChildToWrapBox(CB);
    Maps->AddChildToWrapBox(MA); Maps->AddChildToWrapBox(MB); Awakenings->AddChildToWrapBox(A); Awakenings->AddChildToWrapBox(AB);
    // Editor schema/native-font fixtures can lack shipping font faces. Use an
    // actual engine font on these transient instances; never modify the asset.
    TStrongObjectPtr<UFont> PreviewFont(LoadObject<UFont>(nullptr,TEXT("/Engine/EngineFonts/Roboto.Roboto")));
    if(!PreviewFont.IsValid()) return TEXT("ERROR: engine Roboto fixture font missing.");
    Call(P,TEXT("OSPlus_SetFonts"),[&](UFunction* Fn,uint8* Params)
    {
        for(const TCHAR* Name:{TEXT("BodyFont"),TEXT("HeadingFont")})
        {
            auto* Field=FindFProperty<FObjectPropertyBase>(Fn,Name);
            if(Field) Field->SetObjectPropertyValue_InContainer(Params,PreviewFont.Get());
            else Errors+=FString(Name)+TEXT(" font signature missing; ");
        }
    });
    auto Visible=[](UWidget* W)
    { const auto V=W->GetVisibility(); return V!=ESlateVisibility::Collapsed&&V!=ESlateVisibility::Hidden; };
    auto CheckCategory=[&](uint8 Kind)
    {
        return Active->GetPropertyValue_InContainer(P)==Kind&&Open->GetPropertyValue_InContainer(P)&&
            !OpenRequest->GetPropertyValue_InContainer(P)&&!Busy->GetPropertyValue_InContainer(P)&&Visible(Navigation)&&
            !Visible(Choice)&&!Visible(Filters)&&Visible(Characters)==(Kind==1)&&Visible(Awakenings)==(Kind==2)&&
            Visible(Maps)==(Kind==4)&&Visible(Shortcuts)==(Kind==3)&&Visible(Search)==(Kind==1||Kind==4);
    };
    Ready(); Navigate(0);
    Require(CheckCategory(1),TEXT("kind zero opens the useful character view without a home dead end"));
    bool AllCategories=true;
    const uint8 Kinds[]={2,4,3,1}; UButton* Buttons[]={AwakeningButton,MapButton,ShortcutsButton,CharacterButton};
    for(int32 I=0;I<4;++I) { Buttons[I]->OnClicked.Broadcast(); AllCategories&=CheckCategory(Kinds[I]); }
    Require(AllCategories,TEXT("bound navigation changes all categories immediately without closing or an open mailbox"));
    OnlyEquipped->SetPropertyValue_InContainer(P,true); Navigate(1); Refresh();
    Require(!OnlyEquipped->GetPropertyValue_InContainer(P)&&Visible(CA)&&Visible(CB)&&!Visible(Filters),
        TEXT("character catalog cannot narrow to the already selected character"));
    Call(P,TEXT("OSPlus_SetFilter"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("OnlyEquipped"),true); });
    Require(Visible(CA)&&Visible(CB)&&!Visible(Filters),TEXT("legacy selected-only request cannot narrow the desktop character catalog"));
    OnlyEquipped->SetPropertyValue_InContainer(P,true); Navigate(4); Refresh();
    Require(!OnlyEquipped->GetPropertyValue_InContainer(P)&&Visible(MA)&&Visible(MB)&&!Visible(Filters),
        TEXT("map catalog cannot narrow to the already selected arena"));
    Search->SetText(FText::FromString(TEXT("oNI"))); Refresh();
    auto MapDetails=[&]()
    {
        return FString::Printf(TEXT("[active=%d count=%d mapA_visibility=%d mapB_visibility=%d noResults_visibility=%d search='%s']; "),
            int32(Active->GetPropertyValue_InContainer(P)),VisibleCount->GetPropertyValue_InContainer(P),
            int32(MA->GetVisibility()),int32(MB->GetVisibility()),int32(NoResults->GetVisibility()),*Search->GetText().ToString());
    };
    const bool OneMatch=!Visible(MA)&&Visible(MB)&&!Visible(NoResults)&&VisibleCount->GetPropertyValue_InContainer(P)==1;
    Require(OneMatch,TEXT("map search matches native names without case")); if(!OneMatch) Errors+=MapDetails();
    Search->SetText(FText::FromString(TEXT("no such native arena"))); Refresh();
    const bool NoMatches=!Visible(MA)&&!Visible(MB)&&Visible(NoResults)&&CheckCategory(4)&&VisibleCount->GetPropertyValue_InContainer(P)==0;
    Require(NoMatches,TEXT("no-result search shows feedback without leaving the category")); if(!NoMatches) Errors+=MapDetails();
    Search->SetText(FText::GetEmpty()); Refresh();
    const bool AllMaps=Visible(MA)&&Visible(MB)&&!Visible(NoResults)&&VisibleCount->GetPropertyValue_InContainer(P)==2;
    Require(AllMaps,TEXT("clearing search restores the full map catalog")); if(!AllMaps) Errors+=MapDetails();
    Navigate(1); Search->SetText(FText::FromString(TEXT("eSTeLLe"))); Refresh();
    Require(!Visible(CA)&&Visible(CB),TEXT("character search matches native names without case"));
    Navigate(2); Require(CheckCategory(2)&&Awakenings->GetChildrenCount()==2&&Visible(A)&&Visible(AB),
        TEXT("both awakening choices remain visible without search or selected-only controls"));
    Ready(); Require(Shield->GetVisibility()==ESlateVisibility::Visible&&Visible(Popover),TEXT("open picker has its outside-dismiss shield"));
    Shield->OnClicked.Broadcast();
    Require(!Open->GetPropertyValue_InContainer(P)&&Shield->GetVisibility()==ESlateVisibility::Collapsed&&!Visible(Popover),
        TEXT("bound outside click closes picker and removes backdrop hit target"));
    const uint8 ClosedKind=Active->GetPropertyValue_InContainer(P); Navigate(4);
    Require(!Open->GetPropertyValue_InContainer(P)&&!OpenRequest->GetPropertyValue_InContainer(P)&&
        Active->GetPropertyValue_InContainer(P)==ClosedKind,TEXT("closed direct navigation cannot open or queue a request"));

    // Direct bytecode remains a useful negative control. The following Slate
    // section additionally proves delivery through a focused descendant.
    auto* Preview=P->FindFunction(TEXT("OnPreviewKeyDown"));
    auto* KeyProperty=Preview?FindFProperty<FStructProperty>(Preview,TEXT("InKeyEvent")):nullptr;
    auto* ReplyProperty=Preview?CastField<FStructProperty>(Preview->GetReturnProperty()):nullptr;
    if(!Preview||!KeyProperty||!ReplyProperty) return TEXT("ERROR: desktop preview-key signature missing.");
    auto PreviewKey=[&](FKey Key)
    {
        FStructOnScope Params(Preview);
        *KeyProperty->ContainerPtrToValuePtr<FKeyEvent>(Params.GetStructMemory())=FKeyEvent(Key,FModifierKeysState(),0,false,0,0);
        P->ProcessEvent(Preview,Params.GetStructMemory());
        return ReplyProperty->ContainerPtrToValuePtr<FEventReply>(Params.GetStructMemory())->NativeReply.IsEventHandled();
    };
    Ready(); Require(!PreviewKey(EKeys::J)&&Open->GetPropertyValue_InContainer(P),TEXT("ordinary search key stays unhandled by picker preview"));
    Require(PreviewKey(EKeys::Escape)&&!Open->GetPropertyValue_InContainer(P)&&Shield->GetVisibility()==ESlateVisibility::Collapsed,
        TEXT("saved Escape override closes and consumes its own open surface"));
    Require(!PreviewKey(EKeys::Escape),TEXT("closed Escape remains unhandled"));

    if(!FSlateApplication::IsInitialized()) return TEXT("ERROR: Slate unavailable for real desktop key-route controls.");
    {
        auto& App=FSlateApplication::Get();
        const TSharedPtr<SWidget> PreviousFocus=App.GetKeyboardFocusedWidget();
        const TSharedPtr<SWindow> PreviousWindow=App.GetActiveTopLevelWindow();
        const TSharedRef<SWindow> TestWindow=SNew(SWindow).Title(FText::FromString(TEXT("OSPlus desktop input fixture")))
            .ClientSize(FVector2D(960,720)).SizingRule(ESizingRule::FixedSize).SupportsMaximize(false).SupportsMinimize(false)
            .FocusWhenFirstShown(false).CreateTitleBar(false);
        bool Added=false;
        ON_SCOPE_EXIT
        {
            TestWindow->SetContent(SNullWidget::NullWidget);
            if(Added) App.RequestDestroyWindow(TestWindow);
            if(PreviousFocus.IsValid()) App.SetKeyboardFocus(PreviousFocus,EFocusCause::SetDirectly);
            else App.ClearKeyboardFocus(EFocusCause::SetDirectly);
            // AddWindow(false) never activates its native window. Reestablish
            // the original native window only if the platform changed it.
            if(PreviousWindow.IsValid()&&App.GetActiveTopLevelWindow()!=PreviousWindow) PreviousWindow->BringToFront(true);
        };
        TestWindow->SetContent(P->TakeWidget());
        App.AddWindow(TestWindow,false); Added=true;
        auto RouteEscape=[&](UWidget* Target)
        {
            Ready(1); TestWindow->SlatePrepass();
            const TSharedRef<SWidget> TargetSlate=Target->TakeWidget();
            App.SetKeyboardFocus(TargetSlate,EFocusCause::SetDirectly);
            const TSharedPtr<SWidget> Focused=App.GetKeyboardFocusedWidget(); FWidgetPath FocusPath;
            const bool CorrectFocus=Focused.IsValid()&&App.GeneratePathToWidgetUnchecked(Focused.ToSharedRef(),FocusPath)&&
                FocusPath.ContainsWidget(&TargetSlate.Get());
            if(!CorrectFocus) return false;
            const bool Handled=App.ProcessKeyDownEvent(FKeyEvent(EKeys::Escape,FModifierKeysState(),App.GetUserIndexForKeyboard(),false,0,0));
            return Handled&&!Open->GetPropertyValue_InContainer(P)&&Shield->GetVisibility()==ESlateVisibility::Collapsed&&!Visible(Popover);
        };
        Require(RouteEscape(Search),TEXT("real Slate Escape routes from focused search through picker close"));
        Require(RouteEscape(TileButton),TEXT("real Slate Escape routes from a focused catalog tile through picker close"));
    }
    // Render the generated layout after restoring the editor's window/focus.
    // This is deliberately fixture artwork: shipping native icons are absent.
    // No virtual preview surface is registered for application input.
    const FString PreviewDirectory=FPaths::Combine(FPaths::ProjectSavedDir(),TEXT("OSPlusPracticeDesktopPreview"));
    if(!IFileManager::Get().MakeDirectory(*PreviewDirectory,true))
        return TEXT("ERROR creating desktop preview directory: ")+PreviewDirectory;
    {
        // CreateTargetFor(true) produces an sRGB RHI target in UE5.1. Let the
        // target encode once; shader gamma here would brighten it a second time.
        FWidgetRenderer Renderer(false,true);
        const FVector2D PreviewSize(960,720);
        const uint8 PreviewKinds[]={1,2,4,5,5};
        const TCHAR* PreviewNames[]={TEXT("characters-fixture.png"),TEXT("awakenings-fixture.png"),TEXT("maps-fixture.png"),TEXT("queue-en-fixture.png"),TEXT("queue-pt-br-fixture.png")};
        // A renderer update queues work with its renderer/target pointers. Flush
        // even on failed readback before their owning objects leave this scope.
        ON_SCOPE_EXIT { FSlateApplication::Get().GetRenderer()->FlushCommands(); };
        for(int32 I=0;I<(QueueButton?5:3);++I)
        {
            Ready(PreviewKinds[I]);
            if(I>=3)
            {
                const bool Pt=I==4;
                if(P->FindFunction(TEXT("OSPlus_SetOptionsLanguage")))
                    Call(P,TEXT("OSPlus_SetOptionsLanguage"),[&](UFunction* Fn,uint8* Params){BoolArg(Fn,Params,TEXT("BrazilianPortuguese"),Pt);});
                const TCHAR* EnTitles[]={TEXT("Quick Play"),TEXT("Normal"),TEXT("Competitive"),TEXT("Limited-time mode")};
                const TCHAR* PtTitles[]={TEXT("Jogo rápido"),TEXT("Normal"),TEXT("Competitivo"),TEXT("Modo por tempo limitado")};
                const TCHAR* EnDetails[]={TEXT("Switch to this queue"),TEXT("Currently searching"),TEXT("Reach account level 10 to unlock this mode."),TEXT("Available during special events.")};
                const TCHAR* PtDetails[]={TEXT("Trocar para esta fila"),TEXT("Busca em andamento"),TEXT("Alcance o nível de conta 10 para desbloquear este modo."),TEXT("Disponível durante eventos especiais.")};
                for(int32 Row=0;Row<6;++Row)
                    Call(P,TEXT("OSPlus_SetQueueRow"),[&](UFunction* Fn,uint8* Params)
                    {
                        FindFProperty<FIntProperty>(Fn,TEXT("Index"))->SetPropertyValue_InContainer(Params,Row);
                        FindFProperty<FStrProperty>(Fn,TEXT("Id"))->SetPropertyValue_InContainer(Params,Row<4?FString::Printf(TEXT("queue:fixture%d"),Row):FString());
                        FindFProperty<FStrProperty>(Fn,TEXT("TitleText"))->SetPropertyValue_InContainer(Params,Row<4?(Pt?PtTitles[Row]:EnTitles[Row]):TEXT(""));
                        FindFProperty<FStrProperty>(Fn,TEXT("DetailText"))->SetPropertyValue_InContainer(Params,Row<4?(Pt?PtDetails[Row]:EnDetails[Row]):TEXT(""));
                        BoolArg(Fn,Params,TEXT("Allowed"),Row==0); BoolArg(Fn,Params,TEXT("Selected"),Row==1);
                    });
                Call(P,TEXT("OSPlus_SetQueueState"),[&](UFunction* Fn,uint8* Params)
                {
                    BoolArg(Fn,Params,TEXT("CanManageQueue"),true); BoolArg(Fn,Params,TEXT("QueueBusy"),false);
                    BoolArg(Fn,Params,TEXT("QueueCanCancel"),true); BoolArg(Fn,Params,TEXT("QueuePortuguese"),Pt);
                    FindFProperty<FStrProperty>(Fn,TEXT("Status"))->SetPropertyValue_InContainer(Params,Pt?TEXT("Buscando: Normal"):TEXT("Searching: Normal"));
                });
            }
            TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(PreviewSize,TF_Bilinear,true));
            if(!Target.IsValid()) { Errors+=TEXT("preview render target unavailable; "); break; }
            Target->ClearColor=FLinearColor(.006f,.011f,.025f,1.f);
            Target->UpdateResource(); // Recreate the target's cached clear value.
            Renderer.DrawWidget(Target.Get(),P->TakeWidget(),PreviewSize,0.f,false);
            FSlateApplication::Get().GetRenderer()->FlushCommands();
            if(I>=3)
            {
                auto Bottom=[](UWidget* W){const auto& G=W->GetCachedGeometry();return G.LocalToAbsolute(FVector2D(0,G.GetLocalSize().Y)).Y;};
                auto Top=[](UWidget* W){return W->GetCachedGeometry().GetAbsolutePosition().Y;};
                auto* QueueHelp=P->WidgetTree->FindWidget(TEXT("QueueHelp"));auto* QueueStatus=P->WidgetTree->FindWidget(TEXT("QueueStatus"));
                auto* Detail=P->WidgetTree->FindWidget(TEXT("QueueDetail2"));auto* NextRow=P->WidgetTree->FindWidget(TEXT("QueueRow3"));
                Require(Bottom(QueueHelp)<=Top(QueueStatus)&&Bottom(Detail)<=Top(NextRow),I==3?TEXT("English queue text measures before following rows"):TEXT("PT-BR wrapped text measures before following rows"));
                bool TabsFit=true;
                for(int32 Tab=0;Tab+1<Navigation->GetChildrenCount();++Tab)
                {
                    const auto& TabGeometry=Navigation->GetChildAt(Tab)->GetCachedGeometry();const auto& NextTabGeometry=Navigation->GetChildAt(Tab+1)->GetCachedGeometry();
                    TabsFit &= TabGeometry.LocalToAbsolute(FVector2D(TabGeometry.GetLocalSize().X,0)).X<=NextTabGeometry.GetAbsolutePosition().X;
                }
                Require(TabsFit,I==3?TEXT("English tab bounds stay separate"):TEXT("PT-BR tab bounds stay separate"));
            }
            FImage Pixels;
            const FString Output=FPaths::Combine(PreviewDirectory,PreviewNames[I]);
            const bool Saved=FImageUtils::GetRenderTargetImage(Target.Get(),Pixels)&&
                Pixels.SizeX==960&&Pixels.SizeY==720&&FImageUtils::SaveImageByExtension(*Output,Pixels);
            Require(Saved,PreviewNames[I]);
        }
    }
    if(!Errors.IsEmpty()) return TEXT("ERROR desktop controls: ")+Errors;
    return FString::Printf(TEXT("PASS %d desktop controls: %s. Generated widget bytecode and focused Slate key routing passed. Fixture layout PNGs (without shipping native icons): %s. Game-level input integration and artwork remain runtime checks."),
        Passed.Num(),*FString::Join(Passed,TEXT(", ")),*PreviewDirectory);
}
