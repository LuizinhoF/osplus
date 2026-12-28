// Cooked UMG interaction. A drag lifts the row header and reserves the
// original layout. Only the accepted drop may edit the bot sequence.
namespace SequenceDrag
{
void Layout(UWidgetBlueprint* P)
{
    EnsureState(P,TEXT("SequenceDropIndex"),Int());
    auto* Picker=P->WidgetTree.Get();
    if(!Picker->FindWidget(TEXT("StudioNavGroup")))
    {
        // Navigation belongs in the header. Use one horizontal checkpoint
        // strip shared with Setup, leaving the full middle for the script.
        auto* Tools=Picker->FindWidget(TEXT("StudioBotTools"));
        auto* Header=CastChecked<UHorizontalBox>(Picker->FindWidget(TEXT("Header")));
        auto* Group=Widget<UHorizontalBox>(Picker,TEXT("StudioNavGroup"));
        Tools->RemoveFromParent();
        auto* Host=CastChecked<UHorizontalBoxSlot>(Header->InsertChildAt(
            Header->GetChildIndex(Picker->FindWidget(TEXT("OverlayDock"))),Group));
        Host->SetVerticalAlignment(VAlign_Center);
        Group->AddChildToHorizontalBox(Tools)->SetPadding({4,0,4,0});
        for(auto* Key:{TEXT("StudioArena"),TEXT("StudioAddBot"),TEXT("StudioDuplicateBot")})
            CastChecked<UHorizontalBoxSlot>(Picker->FindWidget(Key)->Slot)->SetSize(FSlateChildSize(ESlateSizeRule::Automatic));
        auto* Save=Picker->FindWidget(TEXT("OverlaySave"));
        Save->RemoveFromParent();
        auto* Footer=CastChecked<UHorizontalBox>(Picker->FindWidget(TEXT("StudioFooterActions")));
        auto* SaveSlot=CastChecked<UHorizontalBoxSlot>(Footer->InsertChildAt(0,Save));
        auto Share=FSlateChildSize(ESlateSizeRule::Fill);Share.Value=1.28f;
        SaveSlot->SetSize(Share);SaveSlot->SetPadding({0,0,6,0});
        CastChecked<UTextBlock>(Picker->FindWidget(TEXT("OverlaySaveLabel")))->SetFont(Font(12));
        CastChecked<UTextBlock>(Picker->FindWidget(TEXT("StudioWho")))->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
        CastChecked<UVerticalBoxSlot>(Picker->FindWidget(TEXT("StudioRosterGrid"))->Slot)->SetPadding(FMargin(0,7,0,8));
        CastChecked<UVerticalBoxSlot>(Picker->FindWidget(TEXT("StudioBoard"))->Slot)->SetPadding(FMargin(0,7,0,0));
    }
}
void RowLayout(UWidgetBlueprint* P,UWidgetBlueprint* R)
{
    auto* T=R->WidgetTree.Get();
    auto* Picker=P->WidgetTree.Get();
    EnsureState(R,TEXT("RowActiveDrag"),Obj(UDragDropOperation::StaticClass()));
    if(!FindGraph(R,TEXT("OSPlus_EndSequenceDrag")))
        Declare(R,TEXT("OSPlus_EndSequenceDrag"),{{TEXT("Operation"),Obj(UDragDropOperation::StaticClass())}});
    if(!T->FindWidget(TEXT("StudioInlineSlot"))){auto* B=T->FindWidget(TEXT("SequenceRowButton"));auto* Size=CastChecked<USizeBox>(T->RootWidget);B->RemoveFromParent();auto* V=Widget<UVerticalBox>(T,TEXT("StudioRowBody"));Size->AddChild(V);V->AddChildToVerticalBox(B);V->AddChildToVerticalBox(Widget<UVerticalBox>(T,TEXT("StudioInlineSlot")))->SetPadding(FMargin(10,0,10,8));Size->SetMinDesiredHeight(52);}
    // The insertion marks and the gap beneath the editor must hit the row
    // even when the cursor is no longer over its Button.
    T->RootWidget->SetVisibility(ESlateVisibility::Visible);
    if(!T->FindWidget(TEXT("StepWaitTools")))
    {
        auto* Header=CastChecked<UButton>(T->FindWidget(TEXT("SequenceRowButton")));
        auto* Rows=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioRowBody")));
        const int32 At=Rows->GetChildIndex(Header);
        Header->RemoveFromParent();
        auto* Strip=Widget<UHorizontalBox>(T,TEXT("StepHeaderStrip"));
        Rows->InsertChildAt(At,Strip);
        auto* Slot=Training::Put(Strip,Header,true);
        Slot->SetVerticalAlignment(VAlign_Fill);
        auto* Actions=Widget<UHorizontalBox>(T,TEXT("StepWaitTools"));
        Actions->SetVisibility(ESlateVisibility::Collapsed);
        Training::Put(Strip,Actions,false,4);
        for(bool Plus:{false,true})
        {
            auto* Adjust=Button(T,Plus?TEXT("StepWaitPlus"):TEXT("StepWaitMinus"),Plus?TEXT("+"):TEXT("-"),15);
            Adjust->SetToolTipText(FText::FromString(Plus?TEXT("+50 ms"):TEXT("-50 ms")));
            Training::Put(Actions,Adjust,false,Plus?3:0);
        }
        // Keep position and action on the left, the editable value on the
        // right. Retain both original labels so drag previews can reuse them.
        auto* Body=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("SequenceRowBody")));
        auto* LabelColumn=T->FindWidget(TEXT("SequenceRowTexts"));
        auto* TitleSlot=CastChecked<UHorizontalBoxSlot>(LabelColumn->Slot);
        TitleSlot->SetVerticalAlignment(VAlign_Center);
        auto* Value=CastChecked<UTextBlock>(T->FindWidget(TEXT("SequenceRowDetail")));
        Value->RemoveFromParent();
        Value->SetFont(Font(13));Value->SetJustification(ETextJustify::Right);
        auto* DetailSlot=CastChecked<UHorizontalBoxSlot>(Body->InsertChildAt(Body->GetChildIndex(LabelColumn)+1,Value));
        auto Share=FSlateChildSize(ESlateSizeRule::Fill);Share.Value=1.5f;
        DetailSlot->SetSize(Share);DetailSlot->SetVerticalAlignment(VAlign_Center);
        CastChecked<UButtonSlot>(Header->GetContentSlot())->SetPadding(FMargin(4,6));
    }
    if(T->FindWidget(TEXT("StepGrip")))return;
    auto* Body=CastChecked<UHorizontalBox>(T->FindWidget(TEXT("SequenceRowBody")));
    auto* Grip=Widget<UVerticalBox>(T,TEXT("StepGrip"));
    auto* Slot=CastChecked<UHorizontalBoxSlot>(Body->InsertChildAt(0,Grip));
    Slot->SetPadding({1,0,11,0});Slot->SetVerticalAlignment(VAlign_Center);
    Grip->SetVisibility(ESlateVisibility::HitTestInvisible);
    for(int I=0;I<3;++I)
    {
        auto* Line=Widget<UHorizontalBox>(T,*RowName(TEXT("StepGripLine"),I));
        Grip->AddChildToVerticalBox(Line);
        for(int J=0;J<2;++J)
        {
            auto* Dot=Widget<UBorder>(T,*RowName(TEXT("StepGripDot"),2*I+J));
            Dot->SetBrush(Rounded(FLinearColor(.31,.47,.57),FLinearColor::Transparent,0));
            Dot->SetPadding(FMargin(1.7f));
            Line->AddChildToHorizontalBox(Dot)->SetPadding(FMargin(1.25f));
        }
    }
    auto* Chevron=Widget<UImage>(T,TEXT("StepChevron"));
    Chevron->SetBrush(CastChecked<UImage>(Picker->FindWidget(TEXT("DockEditChevron")))->Brush);
    Chevron->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Arrow=Body->AddChildToHorizontalBox(Chevron);
    Arrow->SetPadding({2,0,3,0});Arrow->SetVerticalAlignment(VAlign_Center);
    auto* Header=CastChecked<UButton>(T->FindWidget(TEXT("SequenceRowButton")));
    Header->SetCursor(EMouseCursor::Hand);
    CastChecked<UTextBlock>(T->FindWidget(TEXT("SequenceRowNumber")))->SetMinDesiredWidth(28);
    auto* BodyRows=CastChecked<UVerticalBox>(T->FindWidget(TEXT("StudioRowBody")));
    for(bool Top:{true,false})
    {
        // Reserve the space so that hovering cannot move the drop target.
        auto* Bar=Widget<UBorder>(T,Top?TEXT("StepBefore"):TEXT("StepAfter"));
        Bar->SetPadding(FMargin(0,1.5f));
        Bar->SetBrush(Rounded(FLinearColor(.025,1,.88),FLinearColor::Transparent,0));
        Bar->SetRenderOpacity(0);
        Bar->SetVisibility(ESlateVisibility::HitTestInvisible);
        if(Top)BodyRows->InsertChildAt(0,Bar);else BodyRows->AddChildToVerticalBox(Bar);
    }
    CastChecked<UVerticalBoxSlot>(T->FindWidget(TEXT("StudioInlineSlot"))->Slot)->SetPadding({7,0,7,0});
}

using Pin=UEdGraphPin*;
Pin Pointer(Graph& G,const TCHAR* Name)
{
    auto* Pos=G.Call(UKismetInputLibrary::StaticClass(),TEXT("PointerEvent_GetScreenSpacePosition"));
    G.Link(G.In(Name),G.Pin(Pos,TEXT("Input")));
    return Pos->GetReturnValuePin();
}
Pin OverHeader(Graph& G)
{
    auto* Hit=G.Call(USlateBlueprintLibrary::StaticClass(),TEXT("IsUnderLocation"));
    auto* Header=G.Call(UWidget::StaticClass(),TEXT("GetCachedGeometry"),G.Get(TEXT("SequenceRowButton")));
    G.Link(Header->GetReturnValuePin(),G.Pin(Hit,TEXT("Geometry")));
    G.Link(Pointer(G,TEXT("MouseEvent")),G.Pin(Hit,TEXT("AbsoluteCoordinate")));
    return Hit->GetReturnValuePin();
}
Pin IsLeft(Graph& G,const TCHAR* Parameter=TEXT("MouseEvent"))
{
    auto* Button=G.Call(UKismetInputLibrary::StaticClass(),TEXT("PointerEvent_GetEffectingButton"));
    G.Link(G.In(Parameter),G.Pin(Button,TEXT("Input")));
    auto* CheckKey=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));
    G.Link(Button->GetReturnValuePin(),G.Pin(CheckKey,TEXT("A")));
    G.Lit(CheckKey,TEXT("B"),*EKeys::LeftMouseButton.ToString());
    return CheckKey->GetReturnValuePin();
}
Pin Y(Graph& G,Pin Vector)
{
    auto* Break=G.Call(UKismetMathLibrary::StaticClass(),TEXT("BreakVector2D"));
    G.Link(Vector,G.Pin(Break,TEXT("InVec")));return G.Pin(Break,TEXT("Y"));
}
Pin LocalY(Graph& G,Pin Geometry)
{
    auto* Local=G.Call(USlateBlueprintLibrary::StaticClass(),TEXT("AbsoluteToLocal"));
    G.Link(Geometry,G.Pin(Local,TEXT("Geometry")));
    G.Link(Pointer(G,TEXT("PointerEvent")),G.Pin(Local,TEXT("AbsoluteCoordinate")));
    return Y(G,Local->GetReturnValuePin());
}
Pin Height(Graph& G,Pin Geometry)
{
    auto* Size=G.Call(USlateBlueprintLibrary::StaticClass(),TEXT("GetLocalSize"));
    G.Link(Geometry,G.Pin(Size,TEXT("Geometry")));
    return Y(G,Size->GetReturnValuePin());
}
Pin Width(Graph& G,Pin Geometry,bool Absolute)
{
    auto* Size=G.Call(USlateBlueprintLibrary::StaticClass(),Absolute?TEXT("GetAbsoluteSize"):TEXT("GetLocalSize"));
    G.Link(Geometry,G.Pin(Size,TEXT("Geometry")));
    auto* Break=G.Call(UKismetMathLibrary::StaticClass(),TEXT("BreakVector2D"));
    G.Link(Size->GetReturnValuePin(),G.Pin(Break,TEXT("InVec")));
    return G.Pin(Break,TEXT("X"));
}
// FUMGDragDropOp gives the decorator the viewport DPI scale but it lives
// outside DockFit. Retain the row's local width for text layout, then apply
// just the additional scale that the panel used when painting this row.
Pin SizePreview(Graph& G,Pin E,Pin Preview,UClass* RC)
{
    auto* LocalWidth=Width(G,G.In(TEXT("MyGeometry")),false);
    auto* ScreenWidth=Width(G,G.In(TEXT("MyGeometry")),true);
    auto* DPI=G.Call(UWidgetLayoutLibrary::StaticClass(),TEXT("GetViewportScale"))->GetReturnValuePin();
    for(auto* Value:{LocalWidth,ScreenWidth,DPI})
        E=G.Guard(E,G.Binary(TEXT("Greater_DoubleDouble"),Value,InspectorInteger(G,0)));
    auto* Size=G.Get(TEXT("SequenceRowSize"),RC,Preview);
    auto* SetWidth=G.Call(USizeBox::StaticClass(),TEXT("SetWidthOverride"),Size);
    G.Link(LocalWidth,G.Pin(SetWidth,TEXT("InWidthOverride")));
    E=G.Chain(E,SetWidth);
    auto* Factor=G.Binary(TEXT("Divide_DoubleDouble"),ScreenWidth,G.Binary(TEXT("Multiply_DoubleDouble"),LocalWidth,DPI));
    auto* Scale=G.Call(UKismetMathLibrary::StaticClass(),TEXT("MakeVector2D"));
    G.Link(Factor,G.Pin(Scale,TEXT("X")));G.Link(Factor,G.Pin(Scale,TEXT("Y")));
    auto* Pivot=G.Call(UWidget::StaticClass(),TEXT("SetRenderTransformPivot"),Preview);
    G.Lit(Pivot,TEXT("Pivot"),TEXT("(X=0,Y=0)"));
    auto* Transform=G.Call(UWidget::StaticClass(),TEXT("SetRenderScale"),Preview);
    G.Link(Scale->GetReturnValuePin(),G.Pin(Transform,TEXT("Scale")));
    return G.Visible(G.Chain(G.Chain(E,Pivot),Transform),Preview,TEXT("HitTestInvisible"));
}
// The drag operation receives exactly one terminal callback from Slate,
// including Escape, a rejected target, or a drop handled outside this list.
// Restore only the original row, even if the picker has since been rebuilt.
Pin BindEnd(Graph& G,Pin E,Pin Operation,const TCHAR* Event)
{
    auto* Owner=UDragDropOperation::StaticClass();
    auto* Property=FindFProperty<FMulticastDelegateProperty>(Owner,Event);
    if(!Property||!Property->SignatureFunction){G.OK=false;G.Errors+=TEXT("Missing drag operation event ");G.Errors+=Event;return E;}
    FGraphNodeCreator<UK2Node_AddDelegate> C(*G.G);
    auto* Add=C.CreateNode();Add->SetFromProperty(Property,false,Owner);C.Finalize();
    G.Link(Operation,G.Pin(Add,UEdGraphSchema_K2::PN_Self));
    G.Link(E,G.Pin(Add,UEdGraphSchema_K2::PN_Execute));
    FGraphNodeCreator<UK2Node_CreateDelegate> D(*G.G);
    auto* Callback=D.CreateNode();D.Finalize();
    G.Link(G.Self,Callback->GetObjectInPin());
    G.Link(Callback->GetDelegateOutPin(),Add->GetDelegatePin());
    Callback->SetFunction(TEXT("OSPlus_EndSequenceDrag"));
    return G.Pin(Add,UEdGraphSchema_K2::PN_Then);
}
Pin Mark(Graph& G,Pin E,Pin Before=nullptr,Pin Changed=nullptr)
{
    for(bool Top:{true,false})
    {
        auto* Opacity=G.Call(UWidget::StaticClass(),TEXT("SetRenderOpacity"),G.Get(Top?TEXT("StepBefore"):TEXT("StepAfter")));
        if(Before)
        {
            auto* ShowBar=Top?Before:G.Unary(TEXT("Not_PreBool"),Before);
            if(Changed)ShowBar=G.Binary(TEXT("BooleanAND"),ShowBar,Changed);
            G.Link(SelectNumber(G,ShowBar,1,InspectorInteger(G,0)),G.Pin(Opacity,TEXT("InOpacity")));
        }
        else G.Lit(Opacity,TEXT("InOpacity"),TEXT("0"));
        E=G.Chain(E,Opacity);
    }
    return E;
}
// The default function result is left unhandled on every failed guard.
// A second return node carries a successful reply without mutating a draft.
void Accept(Graph& G,Pin E,Pin Reply=nullptr)
{
    FGraphNodeCreator<UK2Node_FunctionResult> Nodes(*G.G);auto* Result=Nodes.CreateNode();
    Result->FunctionReference=G.Result->FunctionReference;Nodes.Finalize();
    G.Link(E,G.Pin(Result,UEdGraphSchema_K2::PN_Execute));
    if(Reply)G.Link(Reply,G.Pin(Result,UEdGraphSchema_K2::PN_ReturnValue));
    else G.Lit(Result,UEdGraphSchema_K2::PN_ReturnValue,TEXT("true"));
}
Pin CanMove(Graph& G,UWidgetBlueprint* P,Pin Parent,Pin E)
{
    auto Get=[&](const TCHAR* N){return G.Get(N,P->GeneratedClass,Parent);};
    E=G.Guard(E,G.Valid(Parent));
    for(auto* Id:{TEXT("IsOpen"),TEXT("CanOpen"),TEXT("SequenceCanEdit"),TEXT("OverlayHost")})
        E=G.Guard(E,Get(Id));
    for(auto* Id:{TEXT("SequencePublishing"),TEXT("StudioWaiting"),TEXT("BotPlacing"),TEXT("BotSpawnMode"),TEXT("PendingBusy"),TEXT("OverlayBusy")})
        E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),Get(Id)));
    for(auto* Id:{TEXT("SequencePendingAction"),TEXT("OverlayAI"),TEXT("BotPendingAction"),TEXT("SetupPendingAction"),TEXT("OverlayPendingAction"),TEXT("ScenarioPendingAction")})
        E=G.Guard(E,Equal(G,Get(Id),0));
    E=G.Guard(E,G.IsKind(Get(TEXT("ActiveKind")),6));
    E=G.Guard(E,G.Binary(TEXT("EqualEqual_IntInt"),G.Get(TEXT("RowGeneration")),Get(TEXT("SequenceGeneration"))));
    E=G.Guard(E,G.Binary(TEXT("Greater_IntInt"),Get(TEXT("SequenceCount")),InspectorInteger(G,1)));
    auto* Contains=G.Call(UPanelWidget::StaticClass(),TEXT("HasChild"),Get(TEXT("SequenceRows")));
    G.Link(G.Self,G.Pin(Contains,TEXT("Content")));
    return G.Guard(E,Contains->GetReturnValuePin());
}

// Advance only in response to Slate drag-over events. Keep it bounded,
// including when the list fits and the end offset is zero.
Pin EdgeScroll(Graph& G,Pin E,Pin Scroll)
{
    auto* Geometry=G.Call(UWidget::StaticClass(),TEXT("GetCachedGeometry"),Scroll)->GetReturnValuePin();
    auto* Cursor=LocalY(G,Geometry);
    auto* Top=G.Binary(TEXT("Less_DoubleDouble"),Cursor,InspectorInteger(G,22));
    auto* Bottom=G.Binary(TEXT("Less_DoubleDouble"),G.Binary(TEXT("Subtract_DoubleDouble"),Height(G,Geometry),Cursor),InspectorInteger(G,22));
    auto* Edge=G.Branch(E,G.Binary(TEXT("BooleanOR"),Top,Bottom));
    auto* Offset=G.Call(UScrollBox::StaticClass(),TEXT("GetScrollOffset"),Scroll);
    auto* Limit=G.Call(UScrollBox::StaticClass(),TEXT("GetScrollOffsetOfEnd"),Scroll);
    auto* Clamp=G.Call(UKismetMathLibrary::StaticClass(),TEXT("FClamp"));
    G.Link(G.Binary(TEXT("Add_DoubleDouble"),Offset->GetReturnValuePin(),
        SelectNumber(G,Top,-8,InspectorInteger(G,8))),G.Pin(Clamp,TEXT("Value")));
    G.Lit(Clamp,TEXT("Min"),TEXT("0"));
    G.Link(Limit->GetReturnValuePin(),G.Pin(Clamp,TEXT("Max")));
    auto* Set=G.Call(UScrollBox::StaticClass(),TEXT("SetScrollOffset"),Scroll);
    G.Link(Clamp->GetReturnValuePin(),G.Pin(Set,TEXT("NewScrollOffset")));
    Accept(G,G.Chain(Edge->GetThenPin(),Set));
    return Edge->GetElsePin();
}

bool Build(UWidgetBlueprint* P,UWidgetBlueprint* R,FString& Errors)
{
    auto* PC=P->GeneratedClass.Get();
    auto* RC=R->GeneratedClass.Get();
    {
        // The stepper is a sibling of SequenceRowButton. It never captures a
        // drag or changes which step owns the expanded editor.
        Graph G(R,OverlayEvents(R,TEXT("SequenceWaitEvents")));
        for(bool Plus:{false,true})
        {
            auto* Click=Bound(G,Plus?TEXT("StepWaitPlus"):TEXT("StepWaitMinus"),TEXT("OnClicked"));
            auto* Parent=G.CastTo(G.Get(TEXT("RowParent")),PC);
            auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Valid(Parent));
            auto* Contains=G.Call(UPanelWidget::StaticClass(),TEXT("HasChild"),G.Get(TEXT("SequenceRows"),PC,Parent));
            G.Link(G.Self,G.Pin(Contains,TEXT("Content")));
            E=G.Guard(E,Contains->GetReturnValuePin());
            auto* Request=G.Call(PC,TEXT("OSPlus_SequenceRequest"),Parent);
            G.Lit(Request,TEXT("Action"),Plus?TEXT("26"):TEXT("25"));
            G.Link(G.Get(TEXT("RowIndex")),G.Pin(Request,TEXT("Index")));
            G.Link(G.Get(TEXT("RowGeneration")),G.Pin(Request,TEXT("Generation")));
            G.Chain(E,Request);
        }
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(R,Reset(R,TEXT("OSPlus_EndSequenceDrag")));
        auto* E=G.Guard(G.Start(),G.Binary(TEXT("EqualEqual_ObjectObject"),G.Get(TEXT("RowActiveDrag")),G.In(TEXT("Operation"))));
        E=G.Set(E,TEXT("RowActiveDrag"));
        G.End(G.Visible(E,G.Get(TEXT("StudioRowBody")),TEXT("SelfHitTestInvisible")));
        if(!Check(G,Errors))return false;
    }
    // Click and drag share the entire header. The inline form is a sibling
    // of the header. Its buttons, text input and combos keep normal routing.
    {
        Graph G(R,InspectorOverride(R,TEXT("OnPreviewMouseButtonDown")));
        G.Link(G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled"))->GetReturnValuePin(),
            G.Pin(G.Result,UEdGraphSchema_K2::PN_ReturnValue));
        auto* Parent=G.CastTo(G.Get(TEXT("RowParent")),PC);
        auto* E=G.Guard(G.Start(),IsLeft(G));
        E=G.Guard(E,OverHeader(G));
        E=CanMove(G,P,Parent,E);
        auto* Detect=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("DetectDragIfPressed"));
        G.Link(G.In(TEXT("MouseEvent")),G.Pin(Detect,TEXT("PointerEvent")));
        G.Link(G.Self,G.Pin(Detect,TEXT("WidgetDetectingDrag")));
        G.Lit(Detect,TEXT("DragKey"),*EKeys::LeftMouseButton.ToString());
        auto* Capture=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("CaptureMouse"));
        G.Link(Detect->GetReturnValuePin(),G.Pin(Capture,TEXT("Reply")));
        G.Link(G.Self,G.Pin(Capture,TEXT("CapturingWidget")));
        Accept(G,G.Chain(E,Detect),Capture->GetReturnValuePin());
        if(!Check(G,Errors))return false;
    }
    {
        // Slate releases capture as soon as dragging starts. A release here
        // is a click only if it came back to the original header.
        Graph G(R,InspectorOverride(R,TEXT("OnMouseButtonUp")));
        G.Link(G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled"))->GetReturnValuePin(),
            G.Pin(G.Result,UEdGraphSchema_K2::PN_ReturnValue));
        auto* Parent=G.CastTo(G.Get(TEXT("RowParent")),PC);
        auto* E=G.Guard(G.Start(),IsLeft(G));
        E=G.Guard(E,G.Call(UWidget::StaticClass(),TEXT("HasMouseCapture"),G.Self)->GetReturnValuePin());
        auto* Release=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("ReleaseMouseCapture"));
        G.Link(G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin(),G.Pin(Release,TEXT("Reply")));
        auto* Hit=G.Branch(E,G.Binary(TEXT("BooleanAND"),OverHeader(G),G.Valid(Parent)));
        Accept(G,Hit->GetElsePin(),Release->GetReturnValuePin());
        auto* Click=G.Call(PC,TEXT("OSPlus_SequenceRequest"),Parent);
        G.Lit(Click,TEXT("Action"),TEXT("1"));
        G.Link(G.Get(TEXT("RowIndex")),G.Pin(Click,TEXT("Index")));
        G.Link(G.Get(TEXT("RowGeneration")),G.Pin(Click,TEXT("Generation")));
        // PreviewMouseDown captures the header. Only a completed click passes
        // this release branch. A drag or release outside the row stays silent.
        auto* Cue=G.Own(PracticeFeedback::Endpoint);
        G.Lit(Cue,TEXT("Cue"),TEXT("2"));
        Accept(G,G.Chain(G.Chain(Hit->GetThenPin(),Cue),Click),Release->GetReturnValuePin());
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(R,InspectorOverride(R,TEXT("OnDragDetected")));
        auto* Parent=G.CastTo(G.Get(TEXT("RowParent")),PC);
        auto* E=CanMove(G,P,Parent,G.Start());
        E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Valid(G.Get(TEXT("RowActiveDrag")))));
        // A separate header follows the cursor. Never detach or clone the
        // live row, which may contain the picker's shared form.
        auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create"));
        G.Lit(Create,TEXT("WidgetType"),*RC->GetPathName());
        G.Link(G.Get(TEXT("SessionPC"),PC,Parent),G.Pin(Create,TEXT("OwningPlayer")));
        E=G.Chain(E,Create);
        auto* Preview=G.CastTo(Create->GetReturnValuePin(),RC);
        E=G.Guard(E,G.Valid(Preview));
        auto* Set=G.Call(RC,TEXT("OSPlus_SetSequenceRow"),Preview);
        G.Link(Parent,G.Pin(Set,TEXT("Parent")));
        G.Link(G.Get(TEXT("RowIndex")),G.Pin(Set,TEXT("Index")));
        G.Link(G.Get(TEXT("BodyFont")),G.Pin(Set,TEXT("FontObject")));
        G.Link(G.Get(TEXT("RowSelected")),G.Pin(Set,TEXT("Selected")));
        G.Link(G.Get(TEXT("RowExecuting")),G.Pin(Set,TEXT("Executing")));
        for(const auto& Field:{TPair<const TCHAR*,const TCHAR*>(TEXT("SequenceRowTitle"),TEXT("Label")),{TEXT("SequenceRowDetail"),TEXT("Detail")}})
        {
            auto* Text=G.Call(UTextBlock::StaticClass(),TEXT("GetText"),G.Get(Field.Key));
            G.Link(G.ToString(Text->GetReturnValuePin()),G.Pin(Set,Field.Value));
        }
        E=SizePreview(G,G.Chain(E,Set),Preview,RC);
        auto* OpClass=FindObject<UClass>(nullptr,TEXT("/Script/UMGEditor.K2Node_CreateDragDropOperation"));
        if(!OpClass){Errors+=TEXT("CreateDragDropOperation editor node unavailable");return false;}
        auto* Node=NewObject<UEdGraphNode>(G.G,OpClass,NAME_None,RF_Transactional);
        G.G->AddNode(Node,false,false);
        Node->CreateNewGuid();Node->PostPlacedNewNode();Node->AllocateDefaultPins();
        G.Link(E,G.Pin(Node,UEdGraphSchema_K2::PN_Execute));
        G.Link(G.Self,G.Pin(Node,TEXT("Payload")));
        G.Link(Preview,G.Pin(Node,TEXT("DefaultDragVisual")));
        G.Lit(Node,TEXT("Pivot"),TEXT("MouseDown"));
        G.Lit(Node,TEXT("Offset"),TEXT("(X=0,Y=0)"));
        auto* Operation=G.Pin(Node,UEdGraphSchema_K2::PN_ReturnValue);
        E=G.Guard(G.Pin(Node,UEdGraphSchema_K2::PN_Then),G.Valid(Operation));
        E=BindEnd(G,E,Operation,TEXT("OnDrop"));
        E=BindEnd(G,E,Operation,TEXT("OnDragCancelled"));
        E=G.Set(E,TEXT("RowActiveDrag"),Operation);
        // Hidden preserves the actual height, including any inline editor.
        // The visible SizeBox still receives drag-over and edge scrolling.
        E=G.Visible(E,G.Get(TEXT("StudioRowBody")),TEXT("Hidden"));
        FGraphNodeCreator<UK2Node_FunctionResult> NC(*G.G);auto* Exit=NC.CreateNode();
        Exit->FunctionReference=G.Result->FunctionReference;NC.Finalize();
        G.Link(E,G.Pin(Exit,UEdGraphSchema_K2::PN_Execute));
        G.Link(Operation,G.Pin(Exit,TEXT("Operation")));
        if(!Check(G,Errors))return false;
    }
    for(bool Drop:{false,true})
    {
        Graph G(R,InspectorOverride(R,Drop?TEXT("OnDrop"):TEXT("OnDragOver")));
        auto* Parent=G.CastTo(G.Get(TEXT("RowParent")),PC);
        auto* E=CanMove(G,P,Parent,Drop?Mark(G,G.Start()):G.Start());
        if(Drop)E=G.Guard(E,IsLeft(G,TEXT("PointerEvent")));
        E=G.Guard(E,G.Valid(G.In(TEXT("Operation"))));
        auto* Source=G.CastTo(G.Get(TEXT("Payload"),UDragDropOperation::StaticClass(),G.In(TEXT("Operation"))),RC);
        E=G.Guard(E,G.Valid(Source));
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_ObjectObject"),G.Get(TEXT("RowActiveDrag"),RC,Source),G.In(TEXT("Operation"))));
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_ObjectObject"),G.Get(TEXT("RowParent"),RC,Source),Parent));
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_IntInt"),G.Get(TEXT("RowGeneration"),RC,Source),G.Get(TEXT("RowGeneration"))));
        auto* Contains=G.Call(UPanelWidget::StaticClass(),TEXT("HasChild"),G.Get(TEXT("SequenceRows"),PC,Parent));
        G.Link(Source,G.Pin(Contains,TEXT("Content")));
        E=G.Guard(E,Contains->GetReturnValuePin());

        // Index the gap between steps, then account for removing the source.
        // Use local geometry so both DPI scaling and an expanded form work.
        auto* Geo=G.In(TEXT("MyGeometry"));
        auto* Before=G.Binary(TEXT("Less_DoubleDouble"),LocalY(G,Geo),InspectorScale(G,Height(G,Geo),.5));
        auto* From=G.Get(TEXT("RowIndex"),RC,Source);
        auto* Target=G.Get(TEXT("RowIndex"));
        auto* Gap=G.Binary(TEXT("Add_IntInt"),Target,SelectNumber(G,Before,0,InspectorInteger(G,1)));
        auto* To=G.Binary(TEXT("Subtract_IntInt"),Gap,SelectNumber(G,G.Binary(TEXT("Less_IntInt"),From,Gap),1,InspectorInteger(G,0)));
        auto* Changed=G.Binary(TEXT("NotEqual_IntInt"),To,From);
        if(Drop)
        {
            auto* Change=G.Branch(E,Changed);
            Accept(G,Change->GetElsePin());
            E=G.Set(Change->GetThenPin(),TEXT("SequenceDropIndex"),To,nullptr,PC,Parent);
            auto* Request=G.Call(PC,TEXT("OSPlus_SequenceRequest"),Parent);
            G.Lit(Request,TEXT("Action"),TEXT("24"));
            G.Link(From,G.Pin(Request,TEXT("Index")));
            G.Link(G.Get(TEXT("RowGeneration")),G.Pin(Request,TEXT("Generation")));
            Accept(G,G.Chain(E,Request));
        }
        else
        {
            auto* Scroll=G.Get(TEXT("SequenceScroll"),PC,Parent);
            Accept(G,EdgeScroll(G,Mark(G,E,Before,Changed),Scroll));
        }
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(R,OverlayEvents(R,TEXT("SequenceDragEvents")));
        FGraphNodeCreator<UK2Node_Event> NC(*G.G);auto* Leave=NC.CreateNode();
        Leave->EventReference.SetExternalMember(TEXT("OnDragLeave"),UUserWidget::StaticClass());
        Leave->bOverrideFunction=true;NC.Finalize();
        Mark(G,G.Pin(Leave,UEdGraphSchema_K2::PN_Then));
        if(!Check(G,Errors))return false;
    }
    return Compile(R,Errors);
}
}
