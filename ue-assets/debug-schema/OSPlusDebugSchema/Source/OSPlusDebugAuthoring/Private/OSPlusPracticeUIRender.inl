// Included only by the editor's TestPracticeOverlayUI. Opt in on an RHI-enabled
// readback using -PracticeRender="absolute output directory". No game viewport,
// live player controller, queue service or input capture participates here.
{
    FString RenderDirectory;
    if (FParse::Value(FCommandLine::Get(), TEXT("-PracticeRender="), RenderDirectory))
    {
        if (FPaths::IsRelative(RenderDirectory) || !IFileManager::Get().MakeDirectory(*RenderDirectory, true))
            return TEXT("ERROR creating absolute Practice render directory: ") + RenderDirectory;

        auto* TileClass = LoadClass<UUserWidget>(nullptr, TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticeTile.WBP_PracticeTile_C"));
        TStrongObjectPtr<UTexture2D> White(LoadObject<UTexture2D>(nullptr, TEXT("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture")));
        if (!TileClass || !White.IsValid()) return TEXT("ERROR loading Practice preview resources");

        // Load a real, already-resolved texture for the soft reference, then
        // tint only the transient images. No game artwork is in this project.
        const FLinearColor Swatches[] = {
            {.27f,.45f,.52f}, {.59f,.36f,.40f}, {.19f,.46f,.44f},
            {.54f,.40f,.22f}, {.31f,.34f,.59f}, {.46f,.31f,.48f}
        };
        auto TintIcon = [&](UWidget* ImageWidget, int32 Number, const FVector2D& Size)
        {
            if (auto* Image = Cast<UImage>(ImageWidget))
                Image->SetBrush(FSlateRoundedBoxBrush(Swatches[Number % UE_ARRAY_COUNT(Swatches)], 5.f, Size));
        };

        // UE 5.1 writes to an sRGB target. Do not also gamma-correct in the shader.
        // This fixture renders all scenes in one editor frame. The texture
        // compiler otherwise publishes the atlas only on the next engine tick.
        UTexture* Marks=LoadObject<UTexture2D>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/T_PracticeMarks.T_PracticeMarks"));
        if(!Marks)return TEXT("ERROR missing icon atlas");
        FTextureCompilingManager::Get().FinishCompilation(MakeArrayView(&Marks,1));
        FSlateApplication::Get().GetRenderer()->FlushCommands();
        FWidgetRenderer Renderer(false, true);
        if (!Renderer.GetSlateRenderer()) return TEXT("ERROR Practice rendering requires RHI. Remove -nullrhi.");
        ON_SCOPE_EXIT { FSlateApplication::Get().GetRenderer()->FlushCommands(); };
        const FIntPoint Resolutions[] = { {1920,1080}, {1600,900}, {1280,720} };
        TArray<TStrongObjectPtr<UTextureRenderTarget2D>> Surfaces;
        for (const auto& Size : Resolutions)
        {
            auto* Surface = FWidgetRenderer::CreateTargetFor(FVector2D(Size), TF_Bilinear, true);
            if (!Surface) return TEXT("ERROR creating transparent Practice preview target");
            Surfaces.Emplace(Surface);
        }
        for (const auto& Target : Surfaces)
        for (bool Pt : {false, true})
        {
            // Use a new instance per resolution as well as per language. Slate
            // retains the last paint geometry of culled scroll-box descendants.
            // Reusing it across display sizes attributes stale bounds to the
            // new viewport and carries over a previous scroll-to-row request.
            TStrongObjectPtr<UUserWidget> Picker(CreateWidget<UUserWidget>(World, TSubclassOf<UUserWidget>(P->GeneratedClass.Get())));
            if (!Picker.IsValid()) return TEXT("ERROR instantiating Practice preview");
            auto* View = Picker.Get();
            auto Send = [&](const TCHAR* Function, TFunctionRef<void(UFunction*,void*)> Fill)
            {
                auto* Fn = View->FindFunction(Function);
                if (!Fn) { Errors += FString(Function) + TEXT(" missing in render fixture. "); return; }
                FStructOnScope Params(Fn);
                Fill(Fn, Params.GetStructMemory());
                View->ProcessEvent(Fn, Params.GetStructMemory());
            };
            auto EmptyArgs = [](UFunction*,void*) {};
            auto Flag = [&](const TCHAR* Field, bool Value)
            {
                if (auto* Prop = FindFProperty<FBoolProperty>(View->GetClass(), Field))
                    Prop->SetPropertyValue_InContainer(View, Value);
                else Errors += FString(Field) + TEXT(" missing in render fixture. ");
            };
            auto Fonts = [&]()
            {
                Send(TEXT("OSPlus_SetFonts"), [&](UFunction* Fn, void* Args)
                {
                    for (const TCHAR* Field : {TEXT("BodyFont"), TEXT("HeadingFont")})
                        FindFProperty<FObjectPropertyBase>(Fn, Field)->SetObjectPropertyValue_InContainer(Args, NativeFont);
                });
            };
            Fonts();
            View->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
            const auto SurfaceWidget = View->TakeWidget();
            FVector2D RetryMin(0,0),RetryMax(0,0);
            auto Capture = [&](const TCHAR* Scene)
            {
                {
                    const FVector2D Size(Target->SizeX, Target->SizeY);
                    // Auto-wrap, uniform grids and scroll-to-row depend on the
                    // preceding arrange pass. Let each resolution settle first.
                    // Keep the virtual window's real Slate path so a visible
                    // but covered player card cannot pass a geometry-only test.
                    TSharedRef<SVirtualWindow> Window=SNew(SVirtualWindow).Size(Size);
                    TUniquePtr<FHittestGrid> HitGrid=MakeUnique<FHittestGrid>();
                    auto OldParent=SurfaceWidget->GetParentWidget();
                    Window->SetContent(SurfaceWidget);
                    Window->Resize(Size);
                    for (int32 Pass = 0; Pass < 3; ++Pass)
                    {
                        Renderer.DrawWindow(Target.Get(),*HitGrid,Window,1.f,Size,0.f,false);
                        FSlateApplication::Get().GetRenderer()->FlushCommands();
                    }
                    auto* Card=CastChecked<UButton>(View->WidgetTree->FindWidget(TEXT("EntryButton")));
                    const FString Case(Scene);
                    if(Case==TEXT("hud")||Case==TEXT("passive")||Case==TEXT("revealed"))
                    {
                        // Check the real Slate path at the same button positions before,
                        // during and after play. An invisible button can still eat a shot.
                        const bool Passive=Case==TEXT("passive");
                        int32 Samples=0,Intercepted=0;
                        for(const TCHAR* Name:{TEXT("EntryButton"),TEXT("OverlaySetupQuick"),TEXT("OverlayQueue"),
                            TEXT("OverlayFriends"),TEXT("OverlayCooldowns"),TEXT("OverlayEnergy"),TEXT("OverlayCore")})
                        {
                            auto* Item=View->WidgetTree->FindWidget(Name);
                            const auto& Bounds=Item->GetPaintSpaceGeometry();
                            const FVector2D Extent(Bounds.GetLocalSize());
                            if(Extent.X<30||Extent.Y<20) Errors+=FString::Printf(TEXT("%s missing %s bounds. "),Scene,Name);
                            for(float X:{.1f,.5f,.9f})for(float Y:{.15f,.5f,.85f})
                            {
                                const auto At=Bounds.LocalToAbsolute(FVector2D(Extent.X*X,Extent.Y*Y));
                                const auto Path=HitGrid->GetBubblePath(At,0,false);
                                ++Samples;
                                if(Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){
                                    return Node.Widget==Item->GetCachedWidget()||(Passive&&Node.Widget==SurfaceWidget);
                                }))++Intercepted;
                            }
                        }
                        UE_LOG(LogTemp,Display,TEXT("Practice HUD %s %dx%d hits=%d/%d"),Scene,Target->SizeX,Target->SizeY,Intercepted,Samples);
                        if(Intercepted!=(Passive?0:Samples))
                            Errors+=FString::Printf(TEXT("%s unexpected Practice hit paths %d/%d. "),Scene,Intercepted,Samples);
                    }
                    if(Case.StartsWith(TEXT("share-")))
                    {
                        auto Hit=[&](const TCHAR* Key){
                            auto* Item=View->WidgetTree->FindWidget(Key);
                            const auto& Bounds=Item->GetPaintSpaceGeometry();
                            const FVector2D Local(Bounds.GetLocalSize());
                            const auto Path=HitGrid->GetBubblePath(Bounds.LocalToAbsolute(Local*.5),0,false);
                            if(Local.X<72||Local.Y<28||!Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==Item->GetCachedWidget();}))
                                Errors+=FString::Printf(TEXT("%s %s is inaccessible. "),Scene,Key);
                        };
                        if(Case==TEXT("share-code")){Hit(TEXT("OverlayCopyCode"));Hit(TEXT("OverlayShareCode"));}
                        if(Case==TEXT("share-confirm")){Hit(TEXT("OverlayCancelFile"));Hit(TEXT("OverlayConfirmFile"));}
                        if(Case==TEXT("share-received")){Hit(TEXT("OverlaySaveFile"));Hit(TEXT("OverlayLoadFile"));}
                    }
                    if(Case==TEXT("library"))
                    {
                        const auto RackGeo=View->WidgetTree->FindWidget(TEXT("OverlayBrowseRack"))->GetCachedGeometry();
                        auto Wheel=[&](FVector2D At,float Delta,int32 Action){
                            FPointerEvent Input(0,At,At,TSet<FKey>{},EKeys::MouseWheelAxis,Delta,FModifierKeysState());
                            const bool Handled=View->OnMouseWheel(View->GetCachedGeometry(),Input).NativeReply.IsEventHandled();
                            auto* Intent=FindFProperty<FIntProperty>(View->GetClass(),TEXT("OverlayPendingAction"));
                            if(Handled!=(Action!=0)||!Intent||Intent->GetPropertyValue_InContainer(View)!=Action)
                                Errors+=FString::Printf(TEXT("Library wheel failed for action %d. "),Action);
                            Send(TEXT("OSPlus_ClearOverlayIntent"),EmptyArgs);
                        };
                        const auto Middle=RackGeo.LocalToAbsolute(FVector2D(40,30));
                        Wheel(Middle,-1.f,17);
                        Wheel(Middle,1.f,16);
                        Wheel(Middle,0.f,0);
                        Wheel(RackGeo.LocalToAbsolute(FVector2D(-30,-30)),1.f,0);
                        for(int32 I=0;I<6;++I)
                        {
                            auto* ButtonAt=View->WidgetTree->FindWidget(*RowName(TEXT("OverlayLibraryRow"),I));
                            const auto& Geo=ButtonAt->GetPaintSpaceGeometry();
                            const FVector2D Local(Geo.GetLocalSize());
                            for(float X:{.08f,.5f,.92f})
                            {
                                const auto Path=HitGrid->GetBubblePath(Geo.LocalToAbsolute(FVector2D(Local.X*X,Local.Y*.5)),0,false);
                                if(!Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==ButtonAt->GetCachedWidget();}))
                                    Errors+=FString::Printf(TEXT("Setup result %d missed hit at %.2f. "),I,X);
                            }
                        }
                    }
                    if(Case==TEXT("hud")||Case==TEXT("guest")||Case==TEXT("queued")||
                        Case==TEXT("running")||Case==TEXT("paused")||Case==TEXT("setup"))
                    {
                        const auto& Geo=Card->GetPaintSpaceGeometry();
                        const FVector2D Local(Geo.GetLocalSize());
                        int32 Hits=0;
                        for(float X:{.03f,.12f,.28f,.48f,.72f,.90f,.97f})
                            for(float Y:{.10f,.50f,.90f})
                            {
                                const FVector2D At=Geo.LocalToAbsolute(FVector2D(Local.X*X,Local.Y*Y));
                                const auto Path=HitGrid->GetBubblePath(At,0,false);
                                if(Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==Card->GetCachedWidget();}))++Hits;
                            }
                        UE_LOG(LogTemp,Display,TEXT("Practice card %s %dx%d hits=%d/21"),Scene,Target->SizeX,Target->SizeY,Hits);
                        if(Hits!=21)Errors+=FString::Printf(TEXT("%s card hit path %d/21. "),Scene,Hits);
                    }
                    if(Case==TEXT("setup")||Case==TEXT("empty")||Case==TEXT("serve")||Case==TEXT("studio")||Case==TEXT("lineup"))
                    {
                        const auto& Row=View->WidgetTree->FindWidget(TEXT("StudioFooterActions"))->GetPaintSpaceGeometry();
                        const auto& Retry=View->WidgetTree->FindWidget(TEXT("OverlayRetryFooter"))->GetPaintSpaceGeometry();
                        const auto& Mode=View->WidgetTree->FindWidget(TEXT("StudioRetryMode"))->GetPaintSpaceGeometry();
                        const auto& Start=View->WidgetTree->FindWidget(TEXT("OverlayStartFooter"))->GetPaintSpaceGeometry();
                        const auto End=Start.LocalToAbsolute(Start.GetLocalSize());
                        if(Retry.GetLocalSize().X<100||Mode.GetLocalSize().X<64||Start.GetLocalSize().X<100||
                            !FMath::IsNearlyEqual(Retry.LocalToAbsolute(Retry.GetLocalSize()).X,Mode.LocalToAbsolute(FVector2D::ZeroVector).X,1.5)||
                            Mode.LocalToAbsolute(Mode.GetLocalSize()).X>=Start.LocalToAbsolute(FVector2D::ZeroVector).X||
                            End.X>Size.X||End.Y>Size.Y||!FMath::IsNearlyEqual(End.X,Row.LocalToAbsolute(Row.GetLocalSize()).X,1.5))
                            Errors+=FString::Printf(TEXT("%s playback group exceeds panel or separates Retry and its mode. "),Scene);
                    }
                    if(Case==TEXT("setup")||Case==TEXT("studio")||Case==TEXT("training")||Case==TEXT("library"))
                    {
                        for(const auto& Tab:PracticeNav::Tabs)
                        {
                            auto* Item=View->WidgetTree->FindWidget(Tab.Key);
                            const auto& Bounds=Item->GetPaintSpaceGeometry();
                            const FVector2D Extent(Bounds.GetLocalSize());
                            const auto Path=HitGrid->GetBubblePath(Bounds.LocalToAbsolute(Extent*.5),0,false);
                            if(Extent.X<100||Extent.Y<30||!Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==Item->GetCachedWidget();}))
                                Errors+=FString::Printf(TEXT("%s tab %s is inaccessible. "),Scene,Tab.Key);
                        }
                    }
                    if(Case==TEXT("setup")||Case==TEXT("serve"))
                    {
                        auto* SaveButton=View->WidgetTree->FindWidget(TEXT("StudioSetupSave"));
                        auto* SaveText=CastChecked<UTextBlock>(View->WidgetTree->FindWidget(TEXT("StudioSetupSaveLabel")));
                        const auto& SaveGeo=SaveButton->GetPaintSpaceGeometry();
                        const auto& TitleFit=View->WidgetTree->FindWidget(TEXT("StudioTitleFit"))->GetPaintSpaceGeometry();
                        const auto& DockButton=View->WidgetTree->FindWidget(TEXT("OverlayDock"))->GetPaintSpaceGeometry();
                        const FVector2D SaveSize(SaveGeo.GetLocalSize());
                        const bool Dirty=Case==TEXT("setup");
                        if(SaveButton->GetIsEnabled()!=Dirty||SaveSize.X<80||SaveSize.Y<32||
                            SaveText->GetText().ToString()!=(Pt?TEXT("SALVAR"):TEXT("SAVE"))||
                            SaveText->GetDesiredSize().X>SaveSize.X-20||
                            SaveGeo.LocalToAbsolute(FVector2D::ZeroVector).X<=TitleFit.LocalToAbsolute(TitleFit.GetLocalSize()).X||
                            SaveGeo.LocalToAbsolute(SaveSize).X>=DockButton.LocalToAbsolute(FVector2D::ZeroVector).X||
                            SaveButton->GetParent()!=View->WidgetTree->FindWidget(TEXT("Header")))
                            Errors+=FString::Printf(TEXT("%s setup Save layout or state invalid. "),Scene);
                        if(Dirty)
                        {
                            const auto Path=HitGrid->GetBubblePath(SaveGeo.LocalToAbsolute(SaveSize*.5),0,false);
                            if(!Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==SaveButton->GetCachedWidget();}))
                                Errors+=TEXT("Setup Save is covered. ");
                        }
                        auto SizeOf=[&](const TCHAR* Key){
                            return FVector2D(View->WidgetTree->FindWidget(*RowName(Key,1))->GetPaintSpaceGeometry().GetLocalSize());
                        };
                        auto Change=SizeOf(TEXT("SetupCharacter"));
                        if(Change.Y<32||!Change.Equals(SizeOf(TEXT("SetupRules")),1.f)||!Change.Equals(SizeOf(TEXT("StudioPlacePlayer")),1.f))
                            Errors+=FString::Printf(TEXT("Inconsistent lineup controls: %s %s %s. "),*Change.ToString(),*SizeOf(TEXT("SetupRules")).ToString(),*SizeOf(TEXT("StudioPlacePlayer")).ToString());
                    }
                    if(Case==TEXT("serve")||Case==TEXT("running"))
                    {
                        auto* OldButton=View->WidgetTree->FindWidget(Case==TEXT("serve")?TEXT("OverlayRetryFooter"):TEXT("OverlayRetry"));
                        const auto& Previous=OldButton->GetPaintSpaceGeometry();
                        RetryMin=Previous.LocalToAbsolute(FVector2D::ZeroVector);
                        RetryMax=Previous.LocalToAbsolute(Previous.GetLocalSize());
                    }
                    if(Case==TEXT("retry-panel")||Case==TEXT("retry-hud"))
                    {
                        const bool Field=Case==TEXT("retry-hud");
                        auto* Discard=View->WidgetTree->FindWidget(Field?TEXT("StudioFieldDiscard"):TEXT("StudioRetryDiscard"));
                        auto* Cancel=View->WidgetTree->FindWidget(Field?TEXT("StudioFieldCancel"):TEXT("StudioRetryCancel"));
                        for(auto* Choice:{Discard,Cancel})
                        {
                            const auto& Bounds=Choice->GetPaintSpaceGeometry();
                            const FVector2D Local(Bounds.GetLocalSize());
                            const auto Path=HitGrid->GetBubblePath(Bounds.LocalToAbsolute(Local*.5),0,false);
                            if(Local.X<90||Local.Y<30||!Path.ContainsByPredicate([&](const FWidgetAndPointer& Node){return Node.Widget==Choice->GetCachedWidget();}))
                                Errors+=FString::Printf(TEXT("%s %s is inaccessible. "),Scene,*Choice->GetName());
                            const FVector2D A=Bounds.LocalToAbsolute(FVector2D::ZeroVector);
                            const FVector2D B=Bounds.LocalToAbsolute(Bounds.GetLocalSize());
                            if(Choice==Discard&&B.X>RetryMin.X&&A.X<RetryMax.X&&B.Y>RetryMin.Y&&A.Y<RetryMax.Y)
                                Errors+=FString::Printf(TEXT("%s double-click could discard edits. "),Scene);
                        }
                    }
                    if(OldParent.IsValid())SurfaceWidget->AssignParentWidget(OldParent);
                    const FString Stem = FPaths::Combine(RenderDirectory, FString::Printf(TEXT("%s-%s-%dx%d"),
                        Pt ? TEXT("pt") : TEXT("en"), Scene, Target->SizeX, Target->SizeY));
                    FImage Pixels;
                    if (!FImageUtils::GetRenderTargetImage(Target.Get(), Pixels))
                    {
                        Errors += TEXT("Readback failed ") + Stem;
                        return;
                    }
                    // Slate blends premultiplied RGB into transparent black.
                    // PNG carries straight alpha, so undo that in linear space.
                    if (Pixels.Format == ERawImageFormat::BGRA8)
                    {
                        for (FColor& Texel : Pixels.AsBGRA8())
                        {
                            if (!Texel.A || Texel.A == 255) continue;
                            FLinearColor Linear = FLinearColor::FromSRGBColor(Texel);
                            Linear.R /= Linear.A;
                            Linear.G /= Linear.A;
                            Linear.B /= Linear.A;
                            Texel = Linear.ToFColor(true);
                        }
                    }
                    if (!FImageUtils::SaveImageByExtension(*(Stem + TEXT(".png")), Pixels))
                        Errors += TEXT("PNG write failed ") + Stem;

                    // Traverse panel children, including nested recipe rows.
                    // Sizes are paint-space bounds, before ancestor clipping.
                    FString Geometry = TEXT("widget\tparent\tclass\tx\ty\tw\th\tdesired_w\tdesired_h\tenabled\ttext\n");
                    TFunction<void(UWidget*,UWidget*,bool)> Record;
                    Record = [&](UWidget* Child, UWidget* Parent, bool ParentEnabled)
                    {
                        if (!Child || !Child->IsVisible()) return;
                        const auto& Geo = Child->GetPaintSpaceGeometry();
                        const auto Origin = Geo.GetAbsolutePosition();
                        const auto Extent = Geo.GetAbsoluteSize();
                        const auto Desired = Child->GetDesiredSize();
                        const bool IsEnabled = ParentEnabled && Child->GetIsEnabled();
                        FString Label;
                        if (auto* Caption = Cast<UTextBlock>(Child)) Label = Caption->GetText().ToString();
                        if (auto* Input = Cast<UEditableTextBox>(Child)) Label = Input->GetText().ToString();
                        if (auto* Combo = Cast<UComboBoxString>(Child)) Label = Combo->GetSelectedOption();
                        Label.ReplaceInline(TEXT("\n"), TEXT(" "));
                        Label.ReplaceInline(TEXT("\t"), TEXT(" "));
                        Label.ReplaceInline(TEXT("\r"), TEXT(""));
                        Geometry += FString::Printf(TEXT("%s\t%s\t%s\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%d\t%s\n"),
                            *Child->GetName(), *GetNameSafe(Parent), *Child->GetClass()->GetName(),
                            Origin.X, Origin.Y, Extent.X, Extent.Y, Desired.X, Desired.Y, IsEnabled ? 1 : 0, *Label);
                        if (auto* Nested = Cast<UUserWidget>(Child))
                        {
                            if (Nested->WidgetTree) Record(Nested->WidgetTree->RootWidget, Child, IsEnabled);
                        }
                        else if (auto* Panel = Cast<UPanelWidget>(Child))
                        {
                            for (int32 Index = 0; Index < Panel->GetChildrenCount(); ++Index)
                                Record(Panel->GetChildAt(Index), Child, IsEnabled);
                        }
                    };
                    Record(View, nullptr, true);
                    if (!FFileHelper::SaveStringToFile(Geometry, *(Stem + TEXT(".tsv")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
                        Errors += TEXT("Geometry write failed ") + Stem;
                    UE_LOG(LogTemp, Display, TEXT("Practice fixture %s"), *Stem);
                }
            };
            Send(TEXT("OSPlus_SetOptionsLanguage"), [&](UFunction* Fn, void* Args) {
                SetBool(Fn, Args, TEXT("BrazilianPortuguese"), Pt);
            });
            Send(TEXT("OSPlus_SetMapAvailability"), [&](UFunction* Fn, void* Args) {
                SetBool(Fn, Args, TEXT("CanChooseMap"), true);
            });
            auto Page = [&](uint8 PageKind)
            {
                Flag(TEXT("IsOpen"), PageKind != 0);
                FindFProperty<FByteProperty>(View->GetClass(), TEXT("ActiveKind"))->SetPropertyValue_InContainer(View, PageKind);
                Send(TEXT("OSPlus_SetAvailability"), [&](UFunction* Fn, void* Args) {
                    for (auto* Field : {TEXT("CanOpen"), TEXT("CanChooseCharacter"), TEXT("CanChooseAwakening")})
                        SetBool(Fn, Args, Field, true);
                });
                Send(TEXT("OSPlus_RefreshFilters"), EmptyArgs);
                Send(TEXT("OSPlus_SetBackAvailable"),[&](UFunction* Fn,void* Args){
                    SetBool(Fn,Args,TEXT("Available"),PageKind==4||((PageKind==1||PageKind==2)&&
                        !FindFProperty<FStrProperty>(View->GetClass(),TEXT("OverlayBotTarget"))->GetPropertyValue_InContainer(View).IsEmpty()));
                });
            };
            auto Session = [&](bool IsHost, bool Paused, bool Searching, bool Saved)
            {
                Send(TEXT("OSPlus_SetOverlayState"), [&](UFunction* Fn, void* Args) {
                    SetBool(Fn, Args, TEXT("Host"), IsHost);
                    SetBool(Fn, Args, TEXT("Paused"), Paused);
                    SetBool(Fn, Args, TEXT("CanEdit"), IsHost);
                    SetBool(Fn, Args, TEXT("CanStart"), IsHost && Paused);
                    SetBool(Fn, Args, TEXT("CanSave"), IsHost && Paused);
                    SetBool(Fn, Args, TEXT("CanRetry"), IsHost && Saved);
                    SetBool(Fn, Args, TEXT("Portuguese"), Pt);
                    SetString(Fn, Args, TEXT("Phase"), Paused ? (Pt ? TEXT("Preparando cenário") : TEXT("Setting up")) :
                        (Pt ? TEXT("Treino livre") : TEXT("Free practice")));
                    SetString(Fn, Args, TEXT("QueueLabel"), Searching ? (Pt ? TEXT("Na fila · Normal") : TEXT("Queued · Normal")) :
                        (Pt ? TEXT("Buscar partida") : TEXT("Find match")));
                });
                Send(TEXT("OSPlus_SetStudioCheckpoint"), [&](UFunction* Fn, void* Args) { SetBool(Fn, Args, TEXT("Saved"), Saved); });
                Send(TEXT("OSPlus_SetTrialShortcut"), [&](UFunction* Fn, void* Args) { SetBool(Fn, Args, TEXT("Available"), !Saved && Paused); });
                Send(TEXT("OSPlus_SetQueueState"), [&](UFunction* Fn, void* Args) {
                    SetBool(Fn, Args, TEXT("QueuePortuguese"), Pt);
                    SetBool(Fn, Args, TEXT("CanManageQueue"), IsHost);
                    SetBool(Fn, Args, TEXT("QueueCanCancel"), Searching);
                    if (Searching) SetString(Fn, Args, TEXT("Status"), Pt ? TEXT("Buscando: Normal") : TEXT("Searching: Normal"));
                });
            };
            auto* LocalData = NewObject<UPMCharacterData>();
            LocalData->InGameName = FText::FromString(TEXT("Estelle"));
            LocalData->CharacterIcon = White.Get();
            Send(TEXT("OSPlus_SetPracticeStriker"), [&](UFunction* Fn, void* Args) {
                FindFProperty<FObjectPropertyBase>(Fn, TEXT("Data"))->SetObjectPropertyValue_InContainer(Args, LocalData);
            });
            TintIcon(View->WidgetTree->FindWidget(TEXT("DockPortrait")), 0, FVector2D(40,40));
            Session(true, false, false, false);
            Page(0);
            Capture(TEXT("hud"));
            for(bool Passive:{true,false})
            {
                Send(TEXT("OSPlus_SetPlayHUD"),[&](UFunction* Fn,void* Args){
                    SetBool(Fn,Args,TEXT("Passive"),Passive);
                    SetString(Fn,Args,TEXT("Message"),Pt?TEXT("F8 · Controles de treino"):TEXT("F8 · Practice controls"));
                });
                // The dock may refresh independently after Lua has set the input gate.
                Session(true,false,false,false);
                Capture(Passive?TEXT("passive"):TEXT("revealed"));
            }
            Page(7); Capture(TEXT("training"));
            Page(0);
            Session(false, false, true, false);
            Capture(TEXT("guest"));
            Session(true, false, true, false);
            Capture(TEXT("queued"));
            const TCHAR* ModeNames[] = { Pt ? TEXT("Jogo rápido") : TEXT("Quick Play"), TEXT("Normal"),
                Pt ? TEXT("Competitivo") : TEXT("Competitive"), Pt ? TEXT("Modo por tempo limitado") : TEXT("Limited-time mode") };
            for (int32 Row = 0; Row < 6; ++Row)
            {
                Send(TEXT("OSPlus_SetQueueRow"), [&](UFunction* Fn, void* Args) {
                    SetInt(Fn, Args, TEXT("Index"), Row);
                    if (Row >= UE_ARRAY_COUNT(ModeNames)) return;
                    SetString(Fn, Args, TEXT("Id"), *FString::Printf(TEXT("fixture_%d"), Row));
                    SetString(Fn, Args, TEXT("TitleText"), ModeNames[Row]);
                    SetString(Fn, Args, TEXT("DetailText"), Row == 3 ? (Pt ? TEXT("Disponível em eventos especiais.") : TEXT("Available during special events.")) :
                        Row == 1 ? (Pt ? TEXT("Busca em andamento") : TEXT("Currently searching")) :
                        (Pt ? TEXT("Trocar para esta fila") : TEXT("Switch to this queue")));
                    SetBool(Fn, Args, TEXT("Allowed"), Row != 1 && Row != 3);
                    SetBool(Fn, Args, TEXT("Selected"), Row == 1);
                });
            }
            Page(5);
            Capture(TEXT("queue"));
            Session(true, false, false, false);

            // The game's catalog builder needs a local controller. As in the
            // desktop fixture, feed real WBP_PracticeTile setters directly.
            const TCHAR* Names[] = {TEXT("Juliette"), TEXT("Dubu"), TEXT("Kai"), TEXT("Mako"), TEXT("Atlas"), TEXT("Rune"),
                TEXT("Asher"), TEXT("Era"), TEXT("Luna"), TEXT("Estelle"), TEXT("Vyce"), TEXT("Nao"), TEXT("Rasmus"),
                TEXT("Ai.Mi"), TEXT("Finii"), TEXT("Zentaro"), TEXT("Kazan"), TEXT("Juno"), TEXT("Drek'ar"), TEXT("X"), TEXT("Octavia")};
            auto Tile = [&](const TCHAR* Container, const TCHAR* Setter, UObject* Data, int32 Index)
            {
                auto* Wrap = Cast<UWrapBox>(View->WidgetTree->FindWidget(Container));
                auto* Cell = CreateWidget<UUserWidget>(World, TSubclassOf<UUserWidget>(TileClass));
                auto* Fn = Cell ? Cell->FindFunction(Setter) : nullptr;
                if (!Fn || !Wrap) { Errors += FString(Setter) + TEXT(" unavailable. "); return; }
                FStructOnScope Params(Fn);
                auto* Args = Params.GetStructMemory();
                if (Data)
                {
                    FindFProperty<FObjectPropertyBase>(Fn, TEXT("Parent"))->SetObjectPropertyValue_InContainer(Args, View);
                    FindFProperty<FObjectPropertyBase>(Fn, TEXT("Data"))->SetObjectPropertyValue_InContainer(Args, Data);
                    FindFProperty<FNameProperty>(Fn, TEXT("Id"))->SetPropertyValue_InContainer(Args, FName(*FString::Printf(TEXT("preview_%s_%d"), Container, Index)));
                    SetBool(Fn, Args, TEXT("Equipped"), Index == (Data->IsA<UPMCharacterData>() ? 9 : 0) || (Data->IsA<UPMTrainingData>() && Index==5));
                }
                else
                {
                    FindFProperty<FObjectPropertyBase>(Fn, TEXT("FontObject"))->SetObjectPropertyValue_InContainer(Args, NativeFont);
                    SetString(Fn, Args, TEXT("Label"), Pt ? TEXT("EM ROTAÇÃO") : TEXT("IN ROTATION"));
                }
                Cell->ProcessEvent(Fn, Args);
                if (Data) TintIcon(Cell->WidgetTree->FindWidget(TEXT("Icon")), Index, Data->IsA<UPMGameTerrainData>() ? FVector2D(180,92) : FVector2D(64,64));
                Wrap->AddChildToWrapBox(Cell);
            };
            TArray<TStrongObjectPtr<UPMCharacterData>> Characters;
            for (int32 Index = 0; Index < UE_ARRAY_COUNT(Names); ++Index)
            {
                auto* Data = NewObject<UPMCharacterData>();
                Characters.Emplace(Data);
                Data->InGameName = FText::FromString(Names[Index]);
                Data->CharacterIcon = White.Get();
                Tile(TEXT("Characters"), TEXT("OSPlus_SetCharacter"), Data, Index);
            }
            Tile(TEXT("Maps"), TEXT("OSPlus_SetHeading"), nullptr, 0);
            const TCHAR* Terrains[] = {TEXT("Ahten City"), TEXT("Oni Village"), TEXT("Night Market"), TEXT("Atlas's Lab")};
            for (int32 Index = 0; Index < UE_ARRAY_COUNT(Terrains); ++Index)
            {
                auto* Data = NewObject<UPMGameTerrainData>();
                Data->Name = FText::FromString(Terrains[Index]);
                Data->Image = White.Get();
                Tile(TEXT("Maps"), TEXT("OSPlus_SetMap"), Data, Index);
            }
            Tile(TEXT("Awakenings"), TEXT("OSPlus_SetHeading"), nullptr, 0);
            const TCHAR* Powers[]={TEXT("Built Different"),TEXT("Rapid Fire"),TEXT("Adrenaline Rush"),TEXT("Berserker"),
                TEXT("Big Fish"),TEXT("Bulk Up"),TEXT("Chronoboost"),TEXT("Extra Special"),TEXT("Heavy Impact"),
                TEXT("Hotshot"),TEXT("Missile Propulsion"),TEXT("Monumentalist"),TEXT("Perfect Form"),TEXT("Quick Strike")};
            for (int32 Index = 0; Index < UE_ARRAY_COUNT(Powers); ++Index)
            {
                auto* Data = NewObject<UPMTrainingData>();
                Data->InGameName = FText::FromString(Powers[Index]);
                Data->TrainingShortDescription = FText::FromString(Index ?
                    (Pt ? TEXT("Reduz a recarga da habilidade primária.") : TEXT("Reduces primary ability cooldown.")) :
                    (Pt ? TEXT("Aumenta o tamanho do seu personagem e a força do Golpe. Confira o alcance com e sem este efeito durante o treino.") : TEXT("Gain size and hit harder with Strike. Compare your reach with and without this effect during practice.")));
                Data->TrainingIcon = White.Get();
                Tile(TEXT("Awakenings"), TEXT("OSPlus_SetAwakening"), Data, Index);
            }
            Fonts();
            Send(TEXT("OSPlus_SetPersonal"),[&](UFunction* Fn,void* Args){
                SetInt(Fn,Args,TEXT("Level"),5);SetInt(Fn,Args,TEXT("Team"),1);
                for(auto* Key:{TEXT("Minus"),TEXT("Plus"),TEXT("Swap")})SetBool(Fn,Args,Key,true);
            });
            TintIcon(View->WidgetTree->FindWidget(TEXT("OverlayMyFace")),0,FVector2D(46,46));
            Page(1); Capture(TEXT("characters"));
            Page(2);
            auto* PowerBox=CastChecked<UWrapBox>(View->WidgetTree->FindWidget(TEXT("Awakenings")));
            auto* FirstPower=CastChecked<UUserWidget>(PowerBox->GetChildAt(1));
            CastChecked<UButton>(FirstPower->WidgetTree->FindWidget(TEXT("TileButton")))->OnHovered.Broadcast();
            Capture(TEXT("awakenings"));
            auto Filter=[&](const TCHAR* Key,int32 Expected){
                CastChecked<UButton>(View->WidgetTree->FindWidget(Key))->OnClicked.Broadcast();
                int32 Count=0;
                for(auto* Child:PowerBox->GetAllChildren())
                    if(Child->GetVisibility()==ESlateVisibility::Visible)++Count;
                if(Count!=Expected)Errors+=FString(Key)+TEXT(" failed to filter awakening tiles: ")+FString::FromInt(Count);
            };
            Filter(TEXT("EquippedButton"),2);
            Capture(TEXT("equipped"));
            Filter(TEXT("AllButton"),UE_ARRAY_COUNT(Powers));
            Page(4); Capture(TEXT("maps"));
            Session(true,true,false,false);
            Page(8);
            auto* MapFixture=NewObject<UPMGameTerrainData>(); MapFixture->Name=FText::FromString(TEXT("Ahten City"));MapFixture->Image=White.Get();
            auto LibraryPage=[&](const TCHAR* Query,int32 Count){
                Send(TEXT("OSPlus_SetLibrarySearch"),[&](UFunction* Fn,void* Args){SetString(Fn,Args,TEXT("Value"),Query);});
                Send(TEXT("OSPlus_SetLibraryView"),[&](UFunction* Fn,void* Args){
                    SetBool(Fn,Args,TEXT("CanPrev"),Count==6);
                    SetBool(Fn,Args,TEXT("CanNext"),Count==6);
                    SetString(Fn,Args,TEXT("Counter"),Count==6?TEXT("7–12 / 67"):Count?TEXT("1–2 / 2"):TEXT("0"));
                    if(!Count)SetString(Fn,Args,TEXT("Empty"),Pt?TEXT("Nenhum resultado para esta busca."):TEXT("No setups match your search."));
                });
                const TCHAR* Titles[]={TEXT("Double coverage"),TEXT("Double pass • back post"),TEXT("Late strike"),
                    TEXT("Defesa da barreira contra ataques consecutivos"),TEXT("Luna off the wall"),TEXT("Overtime")};
                const TCHAR* Maps[]={TEXT("Ahten City"),TEXT("Atlas’s Lab"),TEXT("Oni Village"),TEXT("Inky’s Splash Zone"),TEXT("Night Market"),TEXT("Obscura")};
                const int32 Bots[]={2,3,1,6,1,4};
                for(int32 I=0;I<6;++I)
                {
                    auto* Result=View->WidgetTree->FindWidget(*RowName(TEXT("OverlayLibraryRow"),I));
                    if(I>=Count)
                    {
                        if(Result->GetVisibility()!=ESlateVisibility::Collapsed)Errors+=TEXT("Stale result after filtering");
                        continue;
                    }
                    Send(TEXT("OSPlus_SetLibraryRow"),[&](UFunction* Fn,void* Args){
                        SetInt(Fn,Args,TEXT("Index"),I);
                        SetString(Fn,Args,TEXT("Heading"),Titles[I]);
                        SetString(Fn,Args,TEXT("MapLabel"),Maps[I]);
                        FString Stats=FString::Printf(TEXT("%d %s  ·  %d %s"),Bots[I],Bots[I]==1?TEXT("bot"):TEXT("bots"),Bots[I]*3,Pt?TEXT("etapas"):TEXT("steps"));
                        if(I==1||I==3)Stats+=Pt?TEXT("  ·  por Rinne"):TEXT("  ·  by Rinne");
                        SetString(Fn,Args,TEXT("Stats"),*Stats);
                        FindFProperty<FObjectPropertyBase>(Fn,TEXT("Data"))->SetObjectPropertyValue_InContainer(Args,MapFixture);
                        for(int32 J=0;J<Bots[I];++J)
                            FindFProperty<FObjectPropertyBase>(Fn,*RowName(TEXT("Face"),J+1))->SetObjectPropertyValue_InContainer(Args,Characters[J].Get());
                    });
                    TintIcon(View->WidgetTree->FindWidget(*RowName(TEXT("OverlayLibraryMapArt"),I)),I,FVector2D(78,44));
                    for(int32 J=0;J<Bots[I];++J)
                        TintIcon(View->WidgetTree->FindWidget(*RowName(TEXT("OverlayLibraryFace"),6*I+J)),I+J+1,FVector2D(31,31));
                }
            };
            LibraryPage(TEXT(""),6);Capture(TEXT("library"));
            LibraryPage(TEXT("double"),2);Capture(TEXT("library-search"));
            LibraryPage(TEXT("crossbar"),0);Capture(TEXT("library-empty"));
            auto FileActions=[&](bool Confirm,bool Sharing=false,bool Received=false){
                Send(TEXT("OSPlus_SetLibraryActions"),[&](UFunction* Fn,void* Args){
                    SetBool(Fn,Args,TEXT("AllowRename"),!Confirm&&!Received);
                    SetBool(Fn,Args,TEXT("AllowDelete"),!Confirm&&!Received);
                    SetString(Fn,Args,TEXT("DeleteCaption"),Pt?TEXT("Excluir"):TEXT("Delete"));
                    SetBool(Fn,Args,TEXT("ShowCancel"),Confirm);
                    SetString(Fn,Args,TEXT("ConfirmCaption"),Sharing?(Pt?TEXT("Compartilhar"):TEXT("Share")):(Pt?TEXT("Substituir bots"):TEXT("Replace lineup")));
                });
            };
            Send(TEXT("OSPlus_SetPresetName"),[&](UFunction* Fn,void* Args){SetString(Fn,Args,TEXT("Value"),Pt?TEXT("Defesa em dupla"):TEXT("Double coverage"));});
            auto SetupDetail=[&](bool Received,const TCHAR* Notice=TEXT("")){
                Send(TEXT("OSPlus_SetBackAvailable"),[&](UFunction* Fn,void* Args){
                    SetBool(Fn,Args,TEXT("Available"),true);
                });
                Send(TEXT("OSPlus_SetPresetView"),[&](UFunction* Fn,void* Args){
                    SetInt(Fn,Args,TEXT("SlotIndex"),Received?4:1);
                    SetString(Fn,Args,TEXT("Heading"),Pt?TEXT("Defesa em dupla"):TEXT("Double coverage"));
                    SetString(Fn,Args,TEXT("Notice"),Notice);
                    SetString(Fn,Args,TEXT("SaveCaption"),Received?(Pt?TEXT("Salvar cópia"):TEXT("Save copy")):(Pt?TEXT("Atualizar"):TEXT("Update")));
                    SetString(Fn,Args,TEXT("LoadCaption"),Pt?TEXT("Carregar"):TEXT("Load"));
                    SetString(Fn,Args,TEXT("ExportCaption"),Pt?TEXT("Compartilhar"):TEXT("Share"));
                    SetBool(Fn,Args,TEXT("AllowSave"),true);
                    SetBool(Fn,Args,TEXT("AllowLoad"),true);
                    SetBool(Fn,Args,TEXT("AllowExport"),!Received);
                });
            };
            auto SharingDetails=[&](const TCHAR* Creator=TEXT(""),const TCHAR* Code=TEXT(""),bool CanCopy=false){
                Send(TEXT("OSPlus_SetSetupSharing"),[&](UFunction* Fn,void* Args){
                    SetString(Fn,Args,TEXT("CreatorLine"),Creator);
                    SetString(Fn,Args,TEXT("ShareCode"),Code);
                    SetBool(Fn,Args,TEXT("AllowCopy"),CanCopy);
                });
            };
            SetupDetail(false);
            auto Formation=[&](int32 Count){
                Send(TEXT("OSPlus_SetPresetPreview"),[&](UFunction* Fn,void* Args){
                    SetInt(Fn,Args,TEXT("Count"),Count);
                    if(!Count)return;
                    FindFProperty<FObjectPropertyBase>(Fn,TEXT("Data"))->SetObjectPropertyValue_InContainer(Args,MapFixture);
                    SetString(Fn,Args,TEXT("MapLabel"),TEXT("Ahten City"));
                    SetString(Fn,Args,TEXT("Roster"),*(FString::FromInt(Count)+TEXT(" bots")));
                });
                TintIcon(View->WidgetTree->FindWidget(TEXT("OverlaySavedMap")),2,FVector2D(92,51));
                for(int32 Slot=0;Slot<Count;++Slot)
                {
                    Send(TEXT("OSPlus_SetPresetBot"),[&](UFunction* Fn,void* Args){
                        SetInt(Fn,Args,TEXT("Index"),Slot);
                        SetInt(Fn,Args,TEXT("Team"),Slot%2+1);
                        FindFProperty<FObjectPropertyBase>(Fn,TEXT("Data"))->SetObjectPropertyValue_InContainer(Args,Characters[Slot].Get());
                        SetString(Fn,Args,TEXT("Striker"),Slot==0?TEXT("Kai"):Slot==1?TEXT("Luna"):TEXT("Interceptador (Juliette)"));
                        SetString(Fn,Args,TEXT("Side"),Slot%2?(Pt?TEXT("Time 2   ·   Nv. 2"):TEXT("Team 2   ·   Lv. 2")):(Pt?TEXT("Time 1   ·   Nv. 3"):TEXT("Team 1   ·   Lv. 3")));
                        SetString(Fn,Args,TEXT("Mode"),Slot%2?(Pt?TEXT("Reativo"):TEXT("Reactive")):(Pt?TEXT("3 etapas"):TEXT("3 steps")));
                        SetString(Fn,Args,TEXT("Summary"),Slot%2?(Pt?TEXT("Variar os ângulos  ·  125 ms"):TEXT("Mix angles  ·  125 ms")):(Pt?TEXT("Golpe   ›   300 ms   ›   Mover"):TEXT("Strike   ›   300 ms   ›   Move")));
                        SetString(Fn,Args,TEXT("Breakdown"),Pt?TEXT("Posição   (500, 400)\nNúcleo entra no alcance de Golpe  + 120 ms\nGolpe → Núcleo  ›  Esperar 300 ms  ›  Mover (250, 400)"):TEXT("Position   (500, 400)\nCore enters range of Strike  + 120 ms\nStrike → Core  ›  Wait 300 ms  ›  Move (250, 400)"));
                    });
                    TintIcon(View->WidgetTree->FindWidget(*RowName(TEXT("OverlaySavedFace"),Slot)),Slot,FVector2D(52,52));
                }
            };
            Formation(2);FileActions(false);SharingDetails();
            Capture(TEXT("setups"));
            auto Shown=[&](const TCHAR* Key){return View->WidgetTree->FindWidget(Key)->GetVisibility()!=ESlateVisibility::Collapsed;};
            if(!Shown(TEXT("OverlayExportFile"))||Shown(TEXT("OverlayShareRow")))Errors+=TEXT("Local setup missing Share or exposing stale code. ");
            SetupDetail(false,Pt?TEXT("Quem tiver o código verá o treino, os nomes dos bots e seu nome de jogador."):
                TEXT("Anyone with the code can see this setup, bot names and your player name."));
            FileActions(true,true);SharingDetails();
            Capture(TEXT("share-confirm"));
            SetupDetail(false);FileActions(false);
            const TCHAR* SampleCode=TEXT("OS-7K4M-X2P9");
            SharingDetails(Pt?TEXT("por Rinne"):TEXT("by Rinne"),SampleCode,true);
            Capture(TEXT("share-code"));
            auto* CodeBox=CastChecked<UEditableTextBox>(View->WidgetTree->FindWidget(TEXT("OverlayShareCode")));
            if(!CodeBox->GetIsReadOnly()||!CodeBox->GetSelectAllTextWhenFocused()||CodeBox->GetText().ToString()!=SampleCode||
                !Shown(TEXT("OverlayShareRow"))||Shown(TEXT("OverlayExportFile")))Errors+=TEXT("Setup code is not selectable or Share remains visible. ");
            auto CheckCopy=[&](int32 Expected){
                CastChecked<UButton>(View->WidgetTree->FindWidget(TEXT("OverlayCopyCode")))->OnClicked.Broadcast();
                auto* Intent=FindFProperty<FIntProperty>(View->GetClass(),TEXT("OverlayPendingAction"));
                if(!Intent||Intent->GetPropertyValue_InContainer(View)!=Expected)Errors+=TEXT("Wrong copy code intent. ");
                Send(TEXT("OSPlus_ClearOverlayIntent"),EmptyArgs);
            };
            CheckCopy(19);
            SharingDetails(TEXT(""),SampleCode,false);
            CheckCopy(0);
            SetupDetail(true);FileActions(false,false,true);SharingDetails(Pt?TEXT("por Rinne"):TEXT("by Rinne"));
            Capture(TEXT("share-received"));
            if(!Shown(TEXT("OverlaySetupCreator"))||Shown(TEXT("OverlayShareRow"))||Shown(TEXT("OverlayRenameFile"))||
                Shown(TEXT("OverlayDeleteFile"))||Shown(TEXT("OverlayExportFile")))Errors+=TEXT("Received setup shows inappropriate actions. ");
            CheckCopy(0);
            SetupDetail(false);FileActions(false);SharingDetails();
            CastChecked<UButton>(View->WidgetTree->FindWidget(TEXT("OverlaySavedToggle0")))->OnClicked.Broadcast();
            auto Expanded=[&](){return View->WidgetTree->FindWidget(TEXT("OverlaySavedDrawer0"))->GetVisibility()!=ESlateVisibility::Collapsed;};
            if(!Expanded())Errors+=TEXT("Saved setup card did not expand");
            CastChecked<UButton>(View->WidgetTree->FindWidget(TEXT("OverlaySavedToggle0")))->OnClicked.Broadcast();
            if(Expanded())Errors+=TEXT("Saved setup card did not collapse");
            CastChecked<UButton>(View->WidgetTree->FindWidget(TEXT("OverlaySavedToggle0")))->OnClicked.Broadcast();
            Capture(TEXT("saved-detail"));
            Formation(6);
            if(Expanded())Errors+=TEXT("Saved setup details leaked between files");
            Send(TEXT("OSPlus_SetPresetView"),[&](UFunction* Fn,void* Args){
                SetInt(Fn,Args,TEXT("SlotIndex"),1);
                SetString(Fn,Args,TEXT("Heading"),Pt?TEXT("Defesa em dupla"):TEXT("Double coverage"));
                SetString(Fn,Args,TEXT("Notice"),Pt?TEXT("Substituir os bots e o lançamento do Núcleo e apagar o ponto de Repetir?"):TEXT("Replace the bots and Core launch and clear the Retry point?"));
                SetString(Fn,Args,TEXT("SaveCaption"),Pt?TEXT("Atualizar"):TEXT("Update"));
                SetString(Fn,Args,TEXT("LoadCaption"),Pt?TEXT("Carregar"):TEXT("Load"));
                SetString(Fn,Args,TEXT("ExportCaption"),Pt?TEXT("Compartilhar"):TEXT("Share"));
                for(auto* Key:{TEXT("AllowSave"),TEXT("AllowLoad"),TEXT("AllowExport")})SetBool(Fn,Args,Key,true);
            });
            FileActions(true);Capture(TEXT("saved-full"));
            Formation(0);
            Send(TEXT("OSPlus_SetPresetName"),[&](UFunction* Fn,void* Args){SetString(Fn,Args,TEXT("Value"),TEXT(""));});
            Send(TEXT("OSPlus_SetPresetView"),[&](UFunction* Fn,void* Args){
                SetInt(Fn,Args,TEXT("SlotIndex"),0);
                SetString(Fn,Args,TEXT("Heading"),Pt?TEXT("Novo treino"):TEXT("New setup"));
                SetString(Fn,Args,TEXT("Detail"),Pt?TEXT("Salve posições, times, níveis, despertares e ações dos bots."):TEXT("Save bot positions, teams, levels, awakenings and behavior."));
                SetString(Fn,Args,TEXT("SaveCaption"),Pt?TEXT("Salvar"):TEXT("Save"));
                SetString(Fn,Args,TEXT("LoadCaption"),Pt?TEXT("Carregar"):TEXT("Load"));
                SetString(Fn,Args,TEXT("ExportCaption"),Pt?TEXT("Compartilhar"):TEXT("Share"));
                SetBool(Fn,Args,TEXT("AllowSave"),true);
            });
            FileActions(false);Capture(TEXT("saved-empty"));
            if(View->WidgetTree->FindWidget(TEXT("OverlaySavedCard5"))->GetVisibility()!=ESlateVisibility::Collapsed)
                Errors+=TEXT("Empty preview retained a saved bot");

            Session(true, true, false, false);
            Page(3);

            Send(TEXT("OSPlus_SetSetupMap"),[&](UFunction* Fn,void* Args){
                FindFProperty<FObjectPropertyBase>(Fn,TEXT("Data"))->SetObjectPropertyValue_InContainer(Args,MapFixture);
            });
            TintIcon(View->WidgetTree->FindWidget(TEXT("OverlayMapImage")),2,FVector2D(82,47));
            Send(TEXT("OSPlus_SetSetupState"), [&](UFunction* Fn, void* Args) {
                SetBool(Fn, Args, TEXT("SetupAllowed"), true);
                SetBool(Fn, Args, TEXT("SetupShared"), true);
            });
            const int32 Levels[] = {5, 6, 4, 10, 5, 7};
            auto Roster = [&](int32 Count)
            {
                Send(TEXT("OSPlus_SetSetupBotControls"), [&](UFunction* Fn, void* Args) {
                    SetInt(Fn, Args, TEXT("Team"), 2);
                    SetBool(Fn, Args, TEXT("Allowed"), Count < 6);
                });
                Send(TEXT("OSPlus_BeginStudioRoster"), EmptyArgs);
                for (int32 Row = 0; Row < 12; ++Row)
                {
                    const int32 Bot = Row - 1;
                    const int32 Team = Bot % 2 ? 1 : 2;
                    const int32 Level = Row && Row <= Count ? Levels[Bot] : 5;
                    const FString Token = FString::Printf(TEXT("fixture_%d"), Row);
                    TintIcon(View->WidgetTree->FindWidget(*RowName(TEXT("OverlayRosterFace"),Row)),Row,FVector2D(40,40));
                    Send(TEXT("OSPlus_SetSetupRow"), [&](UFunction* Fn, void* Args) {
                        SetInt(Fn, Args, TEXT("Index"), Row);
                        if (Row > Count) return;
                        SetString(Fn, Args, TEXT("Token"), *Token);
                        SetString(Fn, Args, TEXT("Name"), Row ? Names[Bot] : TEXT("Player"));
                        const FString Detail = Row ? FString::Printf(TEXT("Bot · %s · %s %d"), Names[Bot], Pt ? TEXT("Time") : TEXT("Team"), Team) :
                            (Pt ? TEXT("Você · Estelle") : TEXT("You · Estelle"));
                        SetString(Fn, Args, TEXT("Detail"), *Detail);
                        SetInt(Fn, Args, TEXT("Level"), Level);
                        SetString(Fn, Args, TEXT("LevelOptions"), TEXT("1|2|3|4|5|6|7|8|9|10"));
                        SetBool(Fn, Args, TEXT("Editable"), true);
                        SetBool(Fn, Args, TEXT("Bot"), Row > 0);
                    });
                    if (!Row || Row > Count) continue;
                    auto Describe = [&](UFunction* Fn, void* Args) {
                        SetInt(Fn, Args, TEXT("Index"), Bot);
                        SetString(Fn, Args, TEXT("Name"), Names[Bot]);
                    };
                    Send(TEXT("OSPlus_AddStudioBot"), [&](UFunction* Fn, void* Args) {
                        Describe(Fn, Args);
                        SetString(Fn, Args, TEXT("Token"), *Token);
                        FindFProperty<FObjectPropertyBase>(Fn, TEXT("Data"))->SetObjectPropertyValue_InContainer(Args, Characters[Bot].Get());
                        SetBool(Fn, Args, TEXT("Selected"), Bot == 0);
                    });
                    Send(TEXT("OSPlus_DescribeStudioBot"), [&](UFunction* Fn, void* Args) {
                        Describe(Fn, Args);
                        SetInt(Fn, Args, TEXT("Level"), Level);
                        SetInt(Fn, Args, TEXT("Team"), Team);
                    });
                    TintIcon(View->WidgetTree->FindWidget(*RowName(TEXT("StudioBotPortrait"), Bot)), Bot, FVector2D(30,30));
                }
            };
            Roster(0); Page(6); Capture(TEXT("empty")); Page(3);
            Roster(2);
            auto Launch=[&](int32 Speed,bool Hold,const TCHAR* Caption){
                Send(TEXT("OSPlus_SetLaunch"),[&](UFunction* Fn,void* Args){
                    SetInt(Fn,Args,TEXT("Speed"),Speed);SetBool(Fn,Args,TEXT("Hold"),Hold);
                    SetString(Fn,Args,TEXT("Detail"),Caption);
                });
            };
            Launch(0,false,Pt?TEXT("Automático · Parado"):TEXT("Auto start · Stationary"));
            auto SaveAvailable=[&](bool Value){
                Send(TEXT("OSPlus_SetSetupSaveEnabled"),[&](UFunction* Fn,void* Args){SetBool(Fn,Args,TEXT("Allowed"),Value);});
            };
            SaveAvailable(true);
            Capture(TEXT("setup"));
            SaveAvailable(false);
            // Match a saved, one-bot field and exercise the opposite state
            // of the Overtime toggle plus both enabled playback controls.
            Roster(1);Session(true,true,false,true);
            auto Intensity=[&](bool Active) {
                Send(TEXT("OSPlus_SetSetupState"),[&](UFunction* Fn,void* Args) {
                    SetBool(Fn,Args,TEXT("SetupAllowed"),true);
                    SetBool(Fn,Args,TEXT("SetupShared"),true);
                    SetBool(Fn,Args,TEXT("SetupOvertimeActive"),Active);
                });
            };
            Intensity(true);
            Launch(1500,false,Pt?TEXT("Início marcado · Alvo marcado"):TEXT("Custom start · Marked target"));
            Capture(TEXT("serve"));
            auto ConfirmScene=[&](const TCHAR* Scene)
            {
                for(bool Pending:{true,false})
                {
                    Send(TEXT("OSPlus_SetRetrySummary"),[&](UFunction* Fn,void* Args){
                        const TCHAR* Summary=Pt?
                            TEXT("Descartar 2 alterações?\nKai · Espera   450 → 300 ms\nDubu · Reação   75 → 125 ms"):
                            TEXT("Discard 2 changes?\nKai · Wait   450 → 300 ms\nDubu · Reaction   75 → 125 ms");
                        SetString(Fn,Args,TEXT("Summary"),Pending?Summary:TEXT(""));
                    });
                    Send(TEXT("OSPlus_SetRetryPending"),[&](UFunction* Fn,void* Args){
                        SetBool(Fn,Args,TEXT("Pending"),Pending);
                        SetBool(Fn,Args,TEXT("Portuguese"),Pt);
                    });
                    if(Pending)Capture(Scene);
                }
            };
            ConfirmScene(TEXT("retry-panel"));
            Intensity(false);
            Roster(2);Session(true,true,false,false);
            Launch(0,false,Pt?TEXT("Automático · Parado"):TEXT("Auto start · Stationary"));
            Page(6);
            Send(TEXT("OSPlus_SetStudioBotDetails"), [&](UFunction* Fn, void* Args) {
                SetString(Fn, Args, TEXT("Token"), TEXT("fixture_1"));
                SetString(Fn, Args, TEXT("CharacterName"), Names[0]);
                SetInt(Fn, Args, TEXT("Team"), 2);
                SetInt(Fn, Args, TEXT("Level"), Levels[0]);
                SetInt(Fn, Args, TEXT("MinLevel"), 1);
                SetInt(Fn, Args, TEXT("MaxLevel"), 10);
                SetBool(Fn, Args, TEXT("CanEdit"), true);
                FindFProperty<FObjectPropertyBase>(Fn, TEXT("Data"))->SetObjectPropertyValue_InContainer(Args, Characters[0].Get());
            });
            Send(TEXT("OSPlus_SetBotState"), [&](UFunction* Fn, void* Args) {
                SetString(Fn, Args, TEXT("Token"), TEXT("fixture_1"));
                SetString(Fn, Args, TEXT("Name"), Names[0]);
                SetBool(Fn, Args, TEXT("Allowed"), true);
                SetBool(Fn, Args, TEXT("Shared"), true);
                SetBool(Fn, Args, TEXT("Portuguese"), Pt);
                SetInt(Fn, Args, TEXT("Target"), 1);
                SetInt(Fn, Args, TEXT("Trigger"), 3);
                if (auto* Delay = FindFProperty<FFloatProperty>(Fn, TEXT("Delay")))
                    Delay->SetPropertyValue_InContainer(Args, .12f);
            });
            Send(TEXT("OSPlus_SetBotAdvancedState"), [&](UFunction* Fn, void* Args) {
                SetInt(Fn, Args, TEXT("Team"), 2);
                SetInt(Fn, Args, TEXT("ReactionMs"), 120);
                SetInt(Fn, Args, TEXT("ExitLeadMs"), 100);
                for (const TCHAR* Field : {TEXT("CanRemove"), TEXT("CanChangeTeam"), TEXT("CoreEnterAvailable"), TEXT("CoreExitAvailable")})
                    SetBool(Fn, Args, Field, true);
            });
            // A roster replacement republishes the sequence on a new selection.
            // Construct fresh row widgets for that visit. A culled Slate row
            // otherwise still reports the previous two-bot layout as its last paint.
            auto StepContext=[&](bool CanOverlap,const TCHAR* Timing=TEXT("")){
                Send(TEXT("OSPlus_SetStudioStepContext"),[&](UFunction* Fn,void* Args){
                    SetBool(Fn,Args,TEXT("CanOverlap"),CanOverlap);
                    SetString(Fn,Args,TEXT("Timing"),Timing);
                });
            };
            auto PublishRecipe = [&](bool Walking=false)
            {
                Send(TEXT("OSPlus_BeginSequence"), [&](UFunction* Fn, void* Args) {
                    SetString(Fn, Args, TEXT("Token"), TEXT("fixture_1"));
                    SetString(Fn, Args, TEXT("Name"), Names[0]);
                    SetString(Fn, Args, TEXT("Status"), Pt ? TEXT("Pronto para iniciar") : TEXT("Ready to start"));
                    SetBool(Fn, Args, TEXT("CanEdit"), true);
                    SetInt(Fn, Args, TEXT("Count"), Walking?4:3);
                    SetInt(Fn, Args, TEXT("Generation"), 1);
                    SetInt(Fn, Args, TEXT("SelectedIndex"), 1);
                });
                const TCHAR* Labels[] = {Pt ? TEXT("Golpe") : TEXT("Strike"), Pt ? TEXT("Aguardar") : TEXT("Wait"),
                    Pt ? TEXT("Mover") : TEXT("Move")};
                const TCHAR* Details[] = {Pt ? TEXT("Mira · Núcleo") : TEXT("Aim · Core"), TEXT("300 ms"),
                    Walking ? (Pt ? TEXT("Em movimento") : TEXT("While moving")) : (Pt ? TEXT("Aguardar chegada") : TEXT("Wait for arrival"))};
                for (int32 Index = 0; Index < (Walking?4:3); ++Index)
                {
                    Send(TEXT("OSPlus_AddSequenceStep"), [&](UFunction* Fn, void* Args) {
                        SetInt(Fn, Args, TEXT("Index"), Index + 1);
                        SetString(Fn, Args, TEXT("Label"), Labels[Index==3?0:Index]);
                        SetString(Fn, Args, TEXT("Detail"), Details[Index==3?0:Index]);
                        SetBool(Fn, Args, TEXT("Selected"), Index == 0);
                    });
                }
                Send(TEXT("OSPlus_SetStudioWait"),[&](UFunction* Fn,void* Args){
                    SetInt(Fn,Args,TEXT("Index"),2);
                    SetInt(Fn,Args,TEXT("Ms"),300);
                });
                Send(TEXT("OSPlus_SetSequenceEditor"), [&](UFunction* Fn, void* Args) {
                    SetInt(Fn, Args, TEXT("Index"), 1);
                    SetInt(Fn, Args, TEXT("Kind"), 1);
                    SetInt(Fn, Args, TEXT("Target"), 1);
                    SetBool(Fn, Args, TEXT("CanEdit"), true);
                    SetBool(Fn, Args, TEXT("CanUndo"), true);
                });
                StepContext(false,Pt?TEXT("120 ms após o Núcleo entrar no alcance"):TEXT("120 ms after Core enters range"));
            };
            auto BehaviorMode = [&](int32 Mode, bool Overlap) {
                Send(TEXT("OSPlus_SetBotBehavior"), [&](UFunction* Fn, void* Args) {
                    SetInt(Fn, Args, TEXT("AI"), Mode);
                    SetInt(Fn, Args, TEXT("ReactionMs"), 180);
                    SetBool(Fn, Args, TEXT("Overlap"), Overlap);
                    SetBool(Fn, Args, TEXT("CanChange"), true);
                });
            };
            BehaviorMode(0,false);
            PublishRecipe();
            Capture(TEXT("studio"));
            auto Overview = [&](){
                Send(TEXT("OSPlus_SelectSequenceStep"),[&](UFunction* Fn,void* Args){
                    SetInt(Fn,Args,TEXT("Index"),0);
                    SetString(Fn,Args,TEXT("Status"),Pt?TEXT("Pronto para iniciar"):TEXT("Ready to start"));
                });
                Send(TEXT("OSPlus_SetSequenceEditor"),[&](UFunction* Fn,void* Args){
                    SetInt(Fn,Args,TEXT("Index"),0);SetInt(Fn,Args,TEXT("Kind"),1);
                    SetBool(Fn,Args,TEXT("CanEdit"),true);SetBool(Fn,Args,TEXT("CanUndo"),true);
                });
                StepContext(false);
            };
            Roster(1);Overview();Capture(TEXT("overview"));
            {
                auto* RowsBox=CastChecked<UVerticalBox>(View->WidgetTree->FindWidget(TEXT("SequenceRows")));
                auto* SourceRow=CastChecked<UUserWidget>(RowsBox->GetChildAt(0));
                auto* DropRow=CastChecked<UUserWidget>(RowsBox->GetChildAt(2));
                const auto& HeaderGeo=SourceRow->WidgetTree->FindWidget(TEXT("SequenceRowButton"))->GetCachedGeometry();
                auto Gesture=[](FVector2D At,FKey Key){
                    return FPointerEvent(0,At,At-FVector2D(1,0),TSet<FKey>{Key},Key,0.f,FModifierKeysState());
                };
                const auto At=HeaderGeo.LocalToAbsolute(HeaderGeo.GetLocalSize()*.5f);
                const auto OriginalSize=HeaderGeo.GetAbsoluteSize();
                const auto OriginalHeight=SourceRow->GetCachedGeometry().GetAbsoluteSize().Y;
                const auto Left=Gesture(At,EKeys::LeftMouseButton);
                const auto Response=SourceRow->OnPreviewMouseButtonDown(SourceRow->GetCachedGeometry(),Left);
                Check(Response.NativeReply.IsEventHandled()&&Response.NativeReply.GetDetectDragRequestButton()==EKeys::LeftMouseButton&&
                    Response.NativeReply.GetMouseCaptor().IsValid()&&Response.NativeReply.GetDetectDragRequest().IsValid(),
                    TEXT("painted header requests capture and left-button drag detection"));
                Check(!SourceRow->OnPreviewMouseButtonDown(SourceRow->GetCachedGeometry(),Gesture(At,EKeys::RightMouseButton)).NativeReply.IsEventHandled()&&
                    !SourceRow->OnPreviewMouseButtonDown(SourceRow->GetCachedGeometry(),Gesture(HeaderGeo.LocalToAbsolute(FVector2D(-5,-5)),EKeys::LeftMouseButton)).NativeReply.IsEventHandled(),
                    TEXT("right button and clicks outside the painted header pass through"));
                UDragDropOperation* DragPreview=nullptr;
                SourceRow->OnDragDetected(SourceRow->GetCachedGeometry(),Left,DragPreview);
                const auto TargetGeo=DropRow->GetCachedGeometry();
                const auto DragEvent=Gesture(TargetGeo.LocalToAbsolute(TargetGeo.GetLocalSize()*.25f),EKeys::LeftMouseButton);
                Check(DragPreview&&DropRow->OnDragOver(TargetGeo,DragEvent,DragPreview)&&
                    DropRow->WidgetTree->FindWidget(TEXT("StepBefore"))->GetRenderOpacity()==1,TEXT("hover targets correct gap on painted rows"));
                // FWidgetRenderer omits Slate's window-level drag decorator.
                // Paint that same visual beside the panel so the reserved
                // slot, target line and floating header can all be inspected.
                auto* Lifted=DragPreview?Cast<UUserWidget>(DragPreview->DefaultDragVisual):nullptr;
                if(!Lifted)return TEXT("ERROR: missing sequence drag visual");
                auto* Surface=CastChecked<UCanvasPanel>(View->WidgetTree->FindWidget(TEXT("DesktopRoot")));
                auto* Floating=Surface->AddChildToCanvas(Lifted);
                Floating->SetAutoSize(true);
                Floating->SetPosition(FVector2D(24,TargetGeo.GetAbsolutePosition().Y));
                Floating->SetZOrder(1000);
                Capture(TEXT("drag"));
                const auto& Painted=Lifted->WidgetTree->FindWidget(TEXT("SequenceRowButton"))->GetPaintSpaceGeometry();
                Check(Painted.GetAbsoluteSize().Equals(OriginalSize,1.5)&&
                    FMath::IsNearlyEqual(SourceRow->GetCachedGeometry().GetAbsoluteSize().Y,OriginalHeight,1.)&&
                    DropRow->GetCachedGeometry().GetAbsolutePosition().Equals(TargetGeo.GetAbsolutePosition(),1.),
                    TEXT("painted drag retains full action dimensions and holds every row in place"));
                Lifted->RemoveFromParent();
                DropRow->OnDragLeave(DragEvent,DragPreview);
                DragPreview->DragCancelled(DragEvent);
                Check(SourceRow->WidgetTree->FindWidget(TEXT("StudioRowBody"))->IsVisible(),
                    TEXT("painted source returns when the gesture ends outside the list"));
            }
            Roster(2);PublishRecipe();
            Flag(TEXT("StudioDetailsOpen"), true);
            Send(TEXT("OSPlus_RefreshInspector"), EmptyArgs);
            Capture(TEXT("details"));
            Flag(TEXT("StudioDetailsOpen"), false);
            Page(0); Capture(TEXT("paused"));
            Session(true,false,false,true);
            Send(TEXT("OSPlus_SetOverlayState"), [&](UFunction* Fn,void* Args){
                for(auto* Key:{TEXT("Host"),TEXT("CanEdit"),TEXT("CanRetry")})SetBool(Fn,Args,Key,true);
                SetBool(Fn,Args,TEXT("Portuguese"),Pt);
                SetString(Fn,Args,TEXT("Phase"),Pt?TEXT("Desafio"):TEXT("Trial"));
                SetString(Fn,Args,TEXT("QueueLabel"),Pt?TEXT("Buscar partida"):TEXT("Find match"));
            });
            Capture(TEXT("running"));ConfirmScene(TEXT("retry-hud"));Page(6);
            Roster(6);
            Flag(TEXT("StudioTriggerOpen"), false);
            Session(true, true, false, true);
            PublishRecipe();
            Capture(TEXT("when"));
            Overview();Capture(TEXT("compact"));PublishRecipe();
            for (int32 Index : {2,3})
            {
                Send(TEXT("OSPlus_SelectSequenceStep"), [&](UFunction* Fn, void* Args) {
                    SetInt(Fn, Args, TEXT("Index"), Index);
                    SetString(Fn, Args, TEXT("Status"), Pt ? TEXT("Pronto para iniciar") : TEXT("Ready to start"));
                });
                Send(TEXT("OSPlus_SetSequenceEditor"), [&](UFunction* Fn, void* Args) {
                    SetInt(Fn, Args, TEXT("Index"), Index);
                    SetInt(Fn, Args, TEXT("Kind"), Index);
                    SetInt(Fn, Args, TEXT("DurationMs"), 300);
                    SetBool(Fn, Args, TEXT("CanEdit"), true);
                    SetBool(Fn, Args, TEXT("CanUndo"), true);
                });
                StepContext(false,Index==2?(Pt?TEXT("300 ms após o Golpe"):TEXT("300 ms after Strike")):TEXT(""));
                Capture(Index==2 ? TEXT("wait") : TEXT("move"));
            }
            PublishRecipe(true);
            Send(TEXT("OSPlus_SelectSequenceStep"), [&](UFunction* Fn, void* Args) {
                SetInt(Fn, Args, TEXT("Index"), 3);
                SetString(Fn, Args, TEXT("Status"), Pt ? TEXT("Pronto para iniciar") : TEXT("Ready to start"));
            });
            Send(TEXT("OSPlus_SetSequenceEditor"), [&](UFunction* Fn, void* Args) {
                SetInt(Fn, Args, TEXT("Index"), 3);
                SetInt(Fn, Args, TEXT("Kind"), 3);
                SetBool(Fn, Args, TEXT("CanEdit"), true);
                SetBool(Fn, Args, TEXT("CanUndo"), true);
            });
            StepContext(true);
            BehaviorMode(0,true); Capture(TEXT("overlap"));
            BehaviorMode(3,false);
            Send(TEXT("OSPlus_RefreshInspector"),EmptyArgs);
            Capture(TEXT("reactive"));
            Send(TEXT("OSPlus_SetPersonal"), [&](UFunction* Fn,void* Args) {
                SetString(Fn,Args,TEXT("BotTarget"),Pt?TEXT("Juliette  ·  Despertares"):TEXT("Juliette  ·  Awakenings"));
            });
            Page(2); Capture(TEXT("bot-awakenings"));
            Send(TEXT("OSPlus_SetPersonal"),[&](UFunction* Fn,void* Args){
                SetString(Fn,Args,TEXT("BotTarget"),Pt?TEXT("Trocar · Interceptado…"):TEXT("Change striker · X"));
            });
            const auto Strikers=CastChecked<UWrapBox>(View->WidgetTree->FindWidget(TEXT("Characters")))->GetAllChildren();
            for(int32 TileIndex=0;TileIndex<Strikers.Num();++TileIndex)
            {
                auto* Cell=CastChecked<UUserWidget>(Strikers[TileIndex]);
                auto* Fn=Cell->FindFunction(TEXT("OSPlus_SetEquipped"));
                FStructOnScope Params(Fn);
                SetBool(Fn,Params.GetStructMemory(),TEXT("Value"),FCString::Strcmp(Names[TileIndex],TEXT("X"))==0);
                Cell->ProcessEvent(Fn,Params.GetStructMemory());
            }
            Page(1);
            Capture(TEXT("bot-striker"));
            Page(3);Launch(1250,true,Pt?TEXT("Posição marcada · Mira marcada"):TEXT("Custom start · Marked target"));Capture(TEXT("lineup"));
        }
    }
}
