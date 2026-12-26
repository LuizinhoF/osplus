#include "OSPlusPracticePresentationAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/ScaleBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Components/WrapBoxSlot.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Engine/Font.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/Texture2D.h"
#include "FileHelpers.h"
#include "GameFramework/PlayerController.h"
#include "K2Node_CallArrayFunction.h"
#include "K2Node_BreakStruct.h"
#include "K2Node_CallFunction.h"
#include "K2Node_ComponentBoundEvent.h"
#include "K2Node_DynamicCast.h"
#include "K2Node_Event.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_MacroInstance.h"
#include "K2Node_Self.h"
#include "K2Node_SetFieldsInStruct.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/KismetArrayLibrary.h"
#include "Kismet/KismetInputLibrary.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/KismetStringLibrary.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet/KismetTextLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "PracticeUISchema.h"
#include "Styling/CoreStyle.h"
#include "InputCoreTypes.h"
#include "UObject/SavePackage.h"
#include "UObject/StructOnScope.h"
#include "WidgetBlueprint.h"
#include "Blueprint/WidgetBlueprintGeneratedClass.h"

// The authorer emits stock Actor/UserWidget Blueprints only. UI state lives
// in those assets; desired item requests cross to Lua through an explicit
// revisioned mailbox. No editor function or custom native parent is cooked.
namespace PracticeUI
{
const TCHAR* Root = TEXT("/Game/Mods/OSPlusPracticeUI/");

FEdGraphPinType Type(FName Category, UObject* Sub = nullptr)
{
    FEdGraphPinType T; T.PinCategory = Category; T.PinSubCategoryObject = Sub; return T;
}
FEdGraphPinType Obj(UClass* C) { return Type(UEdGraphSchema_K2::PC_Object, C); }
FEdGraphPinType Bool() { return Type(UEdGraphSchema_K2::PC_Boolean); }
FEdGraphPinType Byte() { return Type(UEdGraphSchema_K2::PC_Byte); }
FEdGraphPinType Int() { return Type(UEdGraphSchema_K2::PC_Int); }
FEdGraphPinType Name() { return Type(UEdGraphSchema_K2::PC_Name); }
FEdGraphPinType Str() { return Type(UEdGraphSchema_K2::PC_String); }
FEdGraphPinType Text() { return Type(UEdGraphSchema_K2::PC_Text); }
void State(UBlueprint* BP, const TCHAR* N, FEdGraphPinType T, const TCHAR* Default = TEXT(""))
{
    FBlueprintEditorUtils::AddMemberVariable(BP, N, T, Default);
    BP->NewVariables.Last().PropertyFlags |= CPF_Transient;
}
struct Arg { const TCHAR* N; FEdGraphPinType T; };
UEdGraph* Declare(UBlueprint* BP, const TCHAR* Name, std::initializer_list<Arg> Args, const FEdGraphPinType* Result = nullptr)
{
    auto* G = FBlueprintEditorUtils::CreateNewGraph(BP, Name, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP, G, true, static_cast<UFunction*>(nullptr));
    for (auto& N : G->Nodes) if (auto* E = Cast<UK2Node_FunctionEntry>(N.Get()))
    {
        E->AddExtraFlags(FUNC_Public | FUNC_BlueprintCallable);
        for (const auto& A : Args) E->CreateUserDefinedPin(A.N, A.T, EGPD_Output);
    }
    FGraphNodeCreator<UK2Node_FunctionResult> C(*G); auto* R = C.CreateNode();
    R->FunctionReference.SetSelfMember(G->GetFName()); C.Finalize();
    if (Result) R->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue, *Result, EGPD_Input);
    return G;
}
struct Graph
{
    UBlueprint* BP; UEdGraph* G; UEdGraphPin* Self = nullptr; UK2Node_FunctionEntry* Entry = nullptr;
    UK2Node_FunctionResult* Result = nullptr; bool OK = true; FString Errors; int32 X = 200;
    Graph(UBlueprint* InBP, UEdGraph* InG) : BP(InBP), G(InG)
    {
        for (auto& N : G->Nodes)
        {
            if (auto* E = Cast<UK2Node_FunctionEntry>(N.Get())) Entry = E;
            if (auto* R = Cast<UK2Node_FunctionResult>(N.Get())) Result = R;
        }
        FGraphNodeCreator<UK2Node_Self> C(*G); auto* N = C.CreateNode(); C.Finalize(); Self = N->FindPin(UEdGraphSchema_K2::PN_Self);
    }
    UEdGraphPin* Pin(UEdGraphNode* N, FName P)
    {
        auto* V = N ? N->FindPin(P) : nullptr;
        if (!V) { OK = false; Errors += FString::Printf(TEXT("%s missing %s.%s; "), *G->GetName(), *GetNameSafe(N), *P.ToString()); }
        return V;
    }
    UEdGraphPin* In(const TCHAR* N) { return Pin(Entry, N); }
    UEdGraphPin* Start() { return Pin(Entry, UEdGraphSchema_K2::PN_Then); }
    void Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        if (!A || !B || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A, B))
        {
            OK = false; Errors += FString::Printf(TEXT("%s link %s.%s -> %s.%s; "), *G->GetName(),
                A ? *A->GetOwningNode()->GetName() : TEXT("null"), A ? *A->PinName.ToString() : TEXT("null"),
                B ? *B->GetOwningNode()->GetName() : TEXT("null"), B ? *B->PinName.ToString() : TEXT("null"));
        }
    }
    void Lit(UEdGraphNode* N, FName P, const TCHAR* S)
    {
        if (auto* V = Pin(N, P)) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*V, S);
    }
    UK2Node_CallFunction* Call(UClass* C, const TCHAR* N, UEdGraphPin* Target = nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> NC(*G); auto* F = NC.CreateNode();
        if (auto* Fn = C ? C->FindFunctionByName(N) : nullptr) F->SetFromFunction(Fn);
        else { OK = false; Errors += FString::Printf(TEXT("Missing function %s.%s; "), *GetNameSafe(C), N); }
        F->NodePosX = X; X += 180; NC.Finalize();
        if (Target) Link(Target, Pin(F, UEdGraphSchema_K2::PN_Self));
        if (auto* W = F->FindPin(TEXT("WorldContextObject"))) Link(Self, W);
        return F;
    }
    UK2Node_CallFunction* Own(const TCHAR* N) { return Call(BP->SkeletonGeneratedClass, N, Self); }
    UEdGraphPin* Chain(UEdGraphPin* E, UK2Node_CallFunction* N)
    {
        if (!N->GetExecPin()) return E; Link(E, N->GetExecPin()); return N->GetThenPin();
    }
    UEdGraphPin* Get(const TCHAR* N, UClass* C = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* V = GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X, 200), G, N, C ? C : BP->SkeletonGeneratedClass);
        X += 180; if (Target) Link(Target, Pin(V, UEdGraphSchema_K2::PN_Self)); return V->GetValuePin();
    }
    UEdGraphPin* Set(UEdGraphPin* E, const TCHAR* N, UEdGraphPin* Value = nullptr, const TCHAR* S = nullptr,
        UClass* C = nullptr, UEdGraphPin* Target = nullptr)
    {
        auto* V = GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X, 0), G, N, C ? C : BP->SkeletonGeneratedClass);
        X += 180; Link(E, V->GetExecPin());
        if (Target) Link(Target, Pin(V, UEdGraphSchema_K2::PN_Self));
        if (Value) Link(Value, Pin(V, N)); if (S) Lit(V, N, S); return V->GetThenPin();
    }
    UK2Node_IfThenElse* Branch(UEdGraphPin* E, UEdGraphPin* Condition)
    {
        FGraphNodeCreator<UK2Node_IfThenElse> C(*G); auto* N = C.CreateNode(); N->NodePosX = X; X += 180; C.Finalize();
        Link(E, N->GetExecPin()); Link(Condition, N->GetConditionPin()); return N;
    }
    void End(UEdGraphPin* E, UEdGraphPin* Value = nullptr)
    {
        if (!Result) return;
        Link(E, Pin(Result, UEdGraphSchema_K2::PN_Execute));
        if (Value) Link(Value, Pin(Result, UEdGraphSchema_K2::PN_ReturnValue));
    }
    UEdGraphPin* Guard(UEdGraphPin* E, UEdGraphPin* Condition)
    {
        auto* B = Branch(E, Condition); End(B->GetElsePin()); return B->GetThenPin();
    }
    UEdGraphPin* Unary(const TCHAR* Fn, UEdGraphPin* V)
    { auto* C = Call(UKismetMathLibrary::StaticClass(), Fn); Link(V, Pin(C, TEXT("A"))); return C->GetReturnValuePin(); }
    UEdGraphPin* Binary(const TCHAR* Fn, UEdGraphPin* A, UEdGraphPin* B)
    { auto* C = Call(UKismetMathLibrary::StaticClass(), Fn); Link(A, Pin(C, TEXT("A"))); Link(B, Pin(C, TEXT("B"))); return C->GetReturnValuePin(); }
    UEdGraphPin* IsKind(UEdGraphPin* V, uint8 Kind)
    { auto* C = Call(UKismetMathLibrary::StaticClass(), TEXT("EqualEqual_ByteByte")); Link(V, Pin(C, TEXT("A"))); Lit(C,TEXT("B"), *FString::FromInt(Kind)); return C->GetReturnValuePin(); }
    UEdGraphPin* Valid(UEdGraphPin* V)
    { auto* C = Call(UKismetSystemLibrary::StaticClass(), TEXT("IsValid")); Link(V, Pin(C, TEXT("Object"))); return C->GetReturnValuePin(); }
    UEdGraphPin* CastTo(UEdGraphPin* V, UClass* C)
    {
        FGraphNodeCreator<UK2Node_DynamicCast> NC(*G); auto* N = NC.CreateNode(); N->TargetType = C; N->NodePosX = X; X += 180;
        NC.Finalize(); N->SetPurity(true); Link(V, N->GetCastSourcePin()); return N->GetCastResultPin();
    }
    UEdGraphPin* Visible(UEdGraphPin* E, UEdGraphPin* W, const TCHAR* V)
    { auto* C = Call(UWidget::StaticClass(),TEXT("SetVisibility"), W); Lit(C,TEXT("InVisibility"),V); return Chain(E,C); }
    UEdGraphPin* Enabled(UEdGraphPin* E, UEdGraphPin* W, UEdGraphPin* V = nullptr, bool Literal = true)
    { auto* C = Call(UWidget::StaticClass(),TEXT("SetIsEnabled"),W); if (V) Link(V,Pin(C,TEXT("bInIsEnabled"))); else Lit(C,TEXT("bInIsEnabled"),Literal?TEXT("true"):TEXT("false")); return Chain(E,C); }
    UEdGraphPin* SetText(UEdGraphPin* E, const TCHAR* Widget, UEdGraphPin* Value)
    { auto* C = Call(UTextBlock::StaticClass(),TEXT("SetText"),Get(Widget)); Link(Value,Pin(C,TEXT("InText"))); return Chain(E,C); }
    UEdGraphPin* FromString(UEdGraphPin* Value)
    { auto* C=Call(UKismetTextLibrary::StaticClass(),TEXT("Conv_StringToText")); Link(Value,Pin(C,TEXT("InString"))); return C->GetReturnValuePin(); }
    UEdGraphPin* ToString(UEdGraphPin* Value)
    { auto* C=Call(UKismetTextLibrary::StaticClass(),TEXT("Conv_TextToString")); Link(Value,Pin(C,TEXT("InText"))); return C->GetReturnValuePin(); }
    UK2Node_MacroInstance* ForEach(UEdGraphPin* E, UEdGraphPin* Array)
    {
        auto* Macros = LoadObject<UBlueprint>(nullptr,TEXT("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros"));
        UEdGraph* Macro = nullptr;
        if (Macros) for (auto& M : Macros->MacroGraphs) if (M->GetName()==TEXT("ForEachLoop")) Macro=M.Get();
        if (!Macro) { OK=false; Errors+=TEXT("ForEachLoop macro unavailable; "); return nullptr; }
        FGraphNodeCreator<UK2Node_MacroInstance> NC(*G); auto* N=NC.CreateNode(); N->SetMacroGraph(Macro); NC.Finalize();
        Link(E,Pin(N,TEXT("Exec"))); Link(Array,Pin(N,TEXT("Array"))); return N;
    }
    UEdGraphPin* Children(const TCHAR* Container)
    { return Call(UPanelWidget::StaticClass(),TEXT("GetAllChildren"),Get(Container))->GetReturnValuePin(); }
};

UEdGraph* FindGraph(UBlueprint* BP,const TCHAR* N)
{ for(auto& G:BP->FunctionGraphs) if(G->GetName()==N) return G.Get(); return nullptr; }
bool Check(Graph& G,FString& Errors) { Errors+=G.Errors; return G.OK; }
bool Compile(UBlueprint* BP,FString& Errors)
{
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    FKismetEditorUtilities::CompileBlueprint(BP);
    if(BP->Status==BS_Error || !BP->GeneratedClass) { Errors+=TEXT("Compile failed: ")+BP->GetName()+TEXT("; "); return false; }
    return true;
}
UBlueprint* Make(const TCHAR* N,bool Widget)
{
    FString Package=FString(Root)+N;
    if(FindObject<UObject>(nullptr,*(Package+TEXT(".")+N)) || FPackageName::DoesPackageExist(Package)) return nullptr;
    auto* BP=FKismetEditorUtilities::CreateBlueprint(Widget?UUserWidget::StaticClass():AActor::StaticClass(),CreatePackage(*Package),N,BPTYPE_Normal,
        Widget?UWidgetBlueprint::StaticClass():UBlueprint::StaticClass(),Widget?UWidgetBlueprintGeneratedClass::StaticClass():UBlueprintGeneratedClass::StaticClass());
    if(BP) FAssetRegistryModule::AssetCreated(BP); return BP;
}
template<class T> T* Widget(UWidgetTree* Tree,const TCHAR* N)
{ auto* W=Tree->ConstructWidget<T>(T::StaticClass(),N); W->bIsVariable=true; return W; }
FSlateFontInfo Font(int32 Size,bool Heading=false)
{
    auto* F=LoadObject<UFont>(nullptr,Heading?TEXT("/Game/Prometheus/UI/Fonts/Exo_BoldItalic_Font.Exo_BoldItalic_Font"):
        TEXT("/Game/Prometheus/UI/Fonts/Exo_Bold_Font.Exo_Bold_Font"));
    return F?FSlateFontInfo(F,Size):FCoreStyle::GetDefaultFontStyle(TEXT("Bold"),Size);
}
UTextBlock* Label(UWidgetTree* Tree,const TCHAR* N,const TCHAR* Value,int32 Size=14)
{ auto* W=Widget<UTextBlock>(Tree,N); W->SetText(FText::FromString(Value)); W->SetFont(Font(Size)); W->SetColorAndOpacity(FLinearColor::White); return W; }
FSlateBrush Rounded(const FLinearColor& Fill,const FLinearColor& Outline,float OutlineWidth=1)
{ return FSlateRoundedBoxBrush(Fill,2.0f,Outline,OutlineWidth); }
UButton* Button(UWidgetTree* Tree,const TCHAR* N,const TCHAR* Value,int32 Size=14)
{
    auto* B=Widget<UButton>(Tree,N); auto Style=B->WidgetStyle;
    Style.SetNormal(Rounded(FLinearColor(.025f,.043f,.069f),FLinearColor(.10f,.16f,.21f)));
    Style.SetHovered(Rounded(FLinearColor(.055f,.09f,.13f),FLinearColor(.05f,.55f,.53f)));
    Style.SetPressed(Rounded(FLinearColor(.025f,.20f,.23f),FLinearColor(.12f,.8f,.7f)));
    Style.SetDisabled(Rounded(FLinearColor(.018f,.028f,.045f),FLinearColor(.065f,.09f,.13f)));
    Style.SetNormalPadding(FMargin(8,4)); Style.SetPressedPadding(FMargin(8,4));
    B->SetStyle(Style); B->SetBackgroundColor(FLinearColor::White);
    auto* L=Label(Tree,*(FString(N)+TEXT("Label")),Value,Size);
    CastChecked<UButtonSlot>(B->AddChild(L))->SetPadding(FMargin(2,1)); return B;
}
void Pad(UVerticalBoxSlot* S,float V=4) { if(S) S->SetPadding(FMargin(0,V)); }
void PickerTree(UWidgetBlueprint* BP)
{
    auto* T=BP->WidgetTree.Get();
    auto* RootBox=Widget<UVerticalBox>(T,TEXT("PracticeRoot")); RootBox->SetVisibility(ESlateVisibility::SelfHitTestInvisible); T->RootWidget=RootBox;
    auto* Entry=Button(T,TEXT("EntryButton"),TEXT("OPTIONS"));
    auto* EntrySlot=RootBox->AddChildToVerticalBox(Entry); EntrySlot->SetHorizontalAlignment(HAlign_Right);
    auto* Shell=Widget<UBorder>(T,TEXT("Popover")); Shell->SetBrushColor(FLinearColor(0.015f,0.025f,0.05f,0.97f)); Shell->SetPadding(FMargin(14));
    Shell->SetVisibility(ESlateVisibility::Collapsed); auto* PopoverSlot=RootBox->AddChildToVerticalBox(Shell); Pad(PopoverSlot,6); PopoverSlot->SetHorizontalAlignment(HAlign_Right);
    auto* Size=Widget<USizeBox>(T,TEXT("PopoverSize")); Size->SetWidthOverride(412); Shell->AddChild(Size); // 440 including the border padding
    auto* Body=Widget<UVerticalBox>(T,TEXT("PopoverBody")); Size->AddChild(Body);
    auto* Header=Widget<UHorizontalBox>(T,TEXT("Header")); Body->AddChildToVerticalBox(Header);
    auto* Title=Label(T,TEXT("Title"),TEXT("PRACTICE"),20); Title->SetFont(Font(20,true));
    Header->AddChildToHorizontalBox(Title)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    auto* Close=Button(T,TEXT("CloseButton"),TEXT("X")); Close->SetToolTipText(FText::FromString(TEXT("Close (Esc)")));
    FButtonStyle CloseStyle=Close->WidgetStyle;
    const TCHAR* Names[]={TEXT("Default"),TEXT("Hover"),TEXT("Pressed"),TEXT("Disabled")};
    FSlateBrush* Brushes[]={&CloseStyle.Normal,&CloseStyle.Hovered,&CloseStyle.Pressed,&CloseStyle.Disabled};
    bool NativeClose=true;
    for(int32 I=0;I<4;++I)
    {
        const FString P=FString(TEXT("/Game/Prometheus/UI/Art/Shared/T_UI_Button_All_Close_"))+Names[I];
        auto* Tex=LoadObject<UTexture2D>(nullptr,*(P+TEXT(".")+FPaths::GetBaseFilename(P)));
        if(Tex) { Brushes[I]->SetResourceObject(Tex); Brushes[I]->DrawAs=ESlateBrushDrawType::Image; Brushes[I]->ImageSize=FVector2D(28); Brushes[I]->TintColor=FSlateColor(FLinearColor::White); }
        else NativeClose=false;
    }
    if(NativeClose) { Close->SetStyle(CloseStyle); Cast<UTextBlock>(Close->GetChildAt(0))->SetText(FText::GetEmpty()); }
    Header->AddChildToHorizontalBox(Close)->SetPadding(FMargin(8,0,0,0));
    auto* Menu=Widget<UVerticalBox>(T,TEXT("ChoiceMenu")); Pad(Body->AddChildToVerticalBox(Menu),8);
    Pad(Menu->AddChildToVerticalBox(Button(T,TEXT("CharacterButton"),TEXT("CHARACTER"))));
    Pad(Menu->AddChildToVerticalBox(Button(T,TEXT("AwakeningButton"),TEXT("AWAKENINGS"))));
    Pad(Menu->AddChildToVerticalBox(Button(T,TEXT("ShortcutsButton"),TEXT("SHORTCUTS"))));
    auto* Picker=Widget<UVerticalBox>(T,TEXT("PickerBody")); Body->AddChildToVerticalBox(Picker);
    auto* Search=Widget<UEditableTextBox>(T,TEXT("Search")); Search->SetHintText(FText::FromString(TEXT("Search"))); Search->WidgetStyle.SetFont(Font(14));
    auto& SearchStyle=Search->WidgetStyle;
    SearchStyle.SetBackgroundImageNormal(Rounded(FLinearColor(.008f,.014f,.024f),FLinearColor(.09f,.14f,.18f)));
    SearchStyle.SetBackgroundImageHovered(Rounded(FLinearColor(.018f,.028f,.044f),FLinearColor(.14f,.24f,.30f)));
    SearchStyle.SetBackgroundImageFocused(Rounded(FLinearColor(.008f,.014f,.024f),FLinearColor(.04f,.65f,.6f)));
    SearchStyle.SetBackgroundImageReadOnly(SearchStyle.BackgroundImageNormal);
    SearchStyle.SetForegroundColor(FLinearColor(.88f,.93f,1)); SearchStyle.SetFocusedForegroundColor(FLinearColor(.88f,.93f,1));
    SearchStyle.TextStyle.SetColorAndOpacity(FLinearColor(.88f,.93f,1));
    SearchStyle.SetReadOnlyForegroundColor(FLinearColor(.48f,.56f,.64f)); SearchStyle.SetBackgroundColor(FLinearColor::White);
    SearchStyle.SetPadding(FMargin(10,7));
    Search->SetClearKeyboardFocusOnCommit(false);
    Pad(Picker->AddChildToVerticalBox(Search),8);
    auto* Filters=Widget<UHorizontalBox>(T,TEXT("Filters")); Pad(Picker->AddChildToVerticalBox(Filters));
    auto* All=Button(T,TEXT("AllButton"),TEXT("ALL")); auto* Equipped=Button(T,TEXT("EquippedButton"),TEXT("EQUIPPED"));
    for(auto* Filter:{All,Equipped})
    { auto FilterStyle=Filter->WidgetStyle; FilterStyle.SetDisabled(Rounded(FLinearColor(.025f,.14f,.16f),FLinearColor(.04f,.65f,.6f))); Filter->SetStyle(FilterStyle); }
    Filters->AddChildToHorizontalBox(All)->SetPadding(FMargin(0,0,6,0));
    Filters->AddChildToHorizontalBox(Equipped);
    auto* Max=Widget<USizeBox>(T,TEXT("GridMaximum")); Max->SetMaxDesiredHeight(370); Pad(Picker->AddChildToVerticalBox(Max),8);
    auto* Scroll=Widget<UScrollBox>(T,TEXT("CatalogScroll")); Scroll->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible); Max->AddChild(Scroll);
    Scroll->SetScrollbarThickness(FVector2D(5,5)); Scroll->SetScrollbarPadding(FMargin(6,0,0,0));
    Scroll->WidgetStyle.TopShadowBrush.DrawAs=ESlateBrushDrawType::NoDrawType;
    Scroll->WidgetStyle.BottomShadowBrush.DrawAs=ESlateBrushDrawType::NoDrawType;
    auto& Bar=Scroll->WidgetBarStyle; Bar.SetThickness(5);
    const auto Track=Rounded(FLinearColor(.018f,.028f,.045f),FLinearColor::Transparent,0);
    Bar.SetHorizontalBackgroundImage(Track); Bar.SetVerticalBackgroundImage(Track);
    Bar.SetVerticalTopSlotImage(Track); Bar.SetVerticalBottomSlotImage(Track);
    Bar.SetHorizontalTopSlotImage(Track); Bar.SetHorizontalBottomSlotImage(Track);
    Bar.SetNormalThumbImage(Rounded(FLinearColor(.16f,.25f,.32f),FLinearColor::Transparent,0));
    Bar.SetHoveredThumbImage(Rounded(FLinearColor(.12f,.52f,.52f),FLinearColor::Transparent,0));
    Bar.SetDraggedThumbImage(Rounded(FLinearColor(.12f,.75f,.66f),FLinearColor::Transparent,0));
    auto* Catalogs=Widget<UVerticalBox>(T,TEXT("Catalogs")); Scroll->AddChild(Catalogs);
    for(const TCHAR* N:{TEXT("Characters"),TEXT("Awakenings")})
    { auto* W=Widget<UWrapBox>(T,N); W->SetExplicitWrapSize(true); W->SetWrapSize(400); W->SetInnerSlotPadding(FVector2D(6,6)); Catalogs->AddChildToVerticalBox(W); }
    auto* Shortcuts=Label(T,TEXT("ShortcutsText"),TEXT("Ctrl + F10    Switch team\nCtrl + F11    Cycle awakenings\nEsc    Close this panel"),14);
    Shortcuts->SetAutoWrapText(true); Pad(Body->AddChildToVerticalBox(Shortcuts),10);
    auto* Status=Label(T,TEXT("StatusText"),TEXT(""),12); Status->SetAutoWrapText(true); Pad(Body->AddChildToVerticalBox(Status),0);
    auto* Hint=Label(T,TEXT("CloseHint"),TEXT("ESC TO CLOSE"),11); Hint->SetColorAndOpacity(FLinearColor(.58f,.66f,.73f,1)); Body->AddChildToVerticalBox(Hint);
}
void TileTree(UWidgetBlueprint* BP)
{
    auto* T=BP->WidgetTree.Get(); auto* Size=Widget<USizeBox>(T,TEXT("TileSize")); T->RootWidget=Size; Size->SetWidthOverride(74); Size->SetHeightOverride(88);
    auto* B=Button(T,TEXT("TileButton"),TEXT("")); B->ClearChildren(); Size->AddChild(B);
    auto TileStyle=B->WidgetStyle; TileStyle.SetNormalPadding(FMargin(0)); TileStyle.SetPressedPadding(FMargin(0)); B->SetStyle(TileStyle);
    auto* Column=Widget<UVerticalBox>(T,TEXT("TileColumn")); CastChecked<UButtonSlot>(B->AddChild(Column))->SetPadding(FMargin(5,4,5,4));
    auto* IconSize=Widget<USizeBox>(T,TEXT("IconSize")); IconSize->SetWidthOverride(64); IconSize->SetHeightOverride(64);
    Column->AddChildToVerticalBox(IconSize)->SetHorizontalAlignment(HAlign_Center);
    auto* Aspect=Widget<UScaleBox>(T,TEXT("IconAspect")); Aspect->SetStretch(EStretch::ScaleToFit); Aspect->SetStretchDirection(EStretchDirection::Both); IconSize->AddChild(Aspect);
    auto* IconSlot=CastChecked<UScaleBoxSlot>(Aspect->AddChild(Widget<UImage>(T,TEXT("Icon"))));
    IconSlot->SetHorizontalAlignment(HAlign_Center); IconSlot->SetVerticalAlignment(VAlign_Center);
    auto* Mark=Label(T,TEXT("EquippedMark"),TEXT("EQUIPPED"),9); Mark->SetColorAndOpacity(FLinearColor(.2f,1,.78f,1));
    Mark->SetVisibility(ESlateVisibility::Hidden); Column->AddChildToVerticalBox(Mark)->SetHorizontalAlignment(HAlign_Center);
}

void DeclarePicker(UBlueprint* BP)
{
    State(BP,TEXT("SessionPC"),Obj(APlayerController::StaticClass())); State(BP,TEXT("SessionRevision"),Int());
    for(const TCHAR* N:{TEXT("CanOpen"),TEXT("CanChooseCharacter"),TEXT("CanChooseAwakening"),TEXT("IsOpen"),TEXT("SavedCursor"),
        TEXT("EquippedOnly"),TEXT("PendingReady"),TEXT("PendingBusy"),TEXT("PendingEquipped"),TEXT("OpenRequestReady")}) State(BP,N,Bool());
    for(const TCHAR* N:{TEXT("ActiveKind"),TEXT("PendingKind"),TEXT("OpenRequestKind")}) State(BP,N,Byte());
    State(BP,TEXT("PendingRevision"),Int()); State(BP,TEXT("PendingItemId"),Name());
    Declare(BP,TEXT("OSPlus_SetSession"),{{TEXT("PC"),Obj(APlayerController::StaticClass())},{TEXT("Revision"),Int()},
        {TEXT("CanOpen"),Bool()},{TEXT("CanChooseCharacter"),Bool()},{TEXT("CanChooseAwakening"),Bool()}});
    Declare(BP,TEXT("OSPlus_SetAvailability"),{{TEXT("CanOpen"),Bool()},{TEXT("CanChooseCharacter"),Bool()},{TEXT("CanChooseAwakening"),Bool()}});
    Declare(BP,TEXT("OSPlus_BeginCatalog"),{{TEXT("Kind"),Byte()}});
    Declare(BP,TEXT("OSPlus_AddCharacter"),{{TEXT("Id"),Name()},{TEXT("Data"),Obj(UPMCharacterData::StaticClass())},{TEXT("Equipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_AddAwakening"),{{TEXT("Id"),Name()},{TEXT("Data"),Obj(UPMTrainingData::StaticClass())},{TEXT("Equipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_EndCatalog"),{});
    Declare(BP,TEXT("OSPlus_RequestOpen"),{{TEXT("Kind"),Byte()}});
    Declare(BP,TEXT("OSPlus_Open"),{{TEXT("Kind"),Byte()}});
    Declare(BP,TEXT("OSPlus_Close"),{{TEXT("RestoreGameplay"),Bool()}});
    Declare(BP,TEXT("OSPlus_ConfirmItem"),{{TEXT("Id"),Name()},{TEXT("Equipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_SetStatus"),{{TEXT("Text"),Str()}});
    Declare(BP,TEXT("OSPlus_CancelPending"),{});
    Declare(BP,TEXT("OSPlus_RequestItem"),{{TEXT("Kind"),Byte()},{TEXT("Id"),Name()},{TEXT("Equipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_RefreshFilters"),{});
    Declare(BP,TEXT("OSPlus_SetFilter"),{{TEXT("OnlyEquipped"),Bool()}});
}
void DeclareTile(UBlueprint* BP)
{
    State(BP,TEXT("ParentPicker"),Obj(UUserWidget::StaticClass())); State(BP,TEXT("ItemKind"),Byte()); State(BP,TEXT("ItemId"),Name());
    State(BP,TEXT("Equipped"),Bool()); State(BP,TEXT("DisplayName"),Text());
    Declare(BP,TEXT("OSPlus_SetCharacter"),{{TEXT("Parent"),Obj(UUserWidget::StaticClass())},{TEXT("Id"),Name()},
        {TEXT("Data"),Obj(UPMCharacterData::StaticClass())},{TEXT("Equipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_SetAwakening"),{{TEXT("Parent"),Obj(UUserWidget::StaticClass())},{TEXT("Id"),Name()},
        {TEXT("Data"),Obj(UPMTrainingData::StaticClass())},{TEXT("Equipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_SetEquipped"),{{TEXT("Value"),Bool()}});
    Declare(BP,TEXT("OSPlus_ApplyFilter"),{{TEXT("SearchText"),Str()},{TEXT("OnlyEquipped"),Bool()}});
    Declare(BP,TEXT("OSPlus_Click"),{});
}
UEdGraph* Events(UBlueprint* BP)
{
    if(!BP->UbergraphPages.IsEmpty()) return BP->UbergraphPages[0];
    auto* E=FBlueprintEditorUtils::CreateNewGraph(BP,TEXT("EventGraph"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP,E); return E;
}
UK2Node_ComponentBoundEvent* Bound(Graph& G,const TCHAR* WidgetName,const TCHAR* EventName)
{
    auto* Property=FindFProperty<FObjectProperty>(G.BP->SkeletonGeneratedClass,WidgetName);
    auto* Delegate=Property?FindFProperty<FMulticastDelegateProperty>(Property->PropertyClass,EventName):nullptr;
    if(!Property || !Delegate) { G.OK=false; G.Errors+=FString(TEXT("Missing widget event "))+WidgetName+TEXT(".")+EventName+TEXT("; "); return nullptr; }
    FGraphNodeCreator<UK2Node_ComponentBoundEvent> C(*G.G); auto* E=C.CreateNode(); E->InitializeComponentBoundEventParams(Property,Delegate); C.Finalize(); return E;
}
bool BuildTile(UBlueprint* BP,UBlueprint* Picker,FString& Errors)
{
    for(const TCHAR* Fn:{TEXT("OSPlus_SetCharacter"),TEXT("OSPlus_SetAwakening")})
    {
        const bool Character=FString(Fn)==TEXT("OSPlus_SetCharacter"); Graph G(BP,FindGraph(BP,Fn)); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Data"))));
        E=G.Set(E,TEXT("ParentPicker"),G.In(TEXT("Parent"))); E=G.Set(E,TEXT("ItemId"),G.In(TEXT("Id")));
        E=G.Set(E,TEXT("ItemKind"),nullptr,Character?TEXT("1"):TEXT("2"));
        auto* Display=G.Get(TEXT("InGameName"),UPMEntitlementBaseData::StaticClass(),G.In(TEXT("Data"))); E=G.Set(E,TEXT("DisplayName"),Display);
        UEdGraphPin* TooltipText=Display;
        if(!Character)
        {
            auto* Line=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Concat_StrStr")); G.Link(G.ToString(Display),G.Pin(Line,TEXT("A"))); G.Lit(Line,TEXT("B"),TEXT("\n"));
            auto* Description=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Concat_StrStr")); G.Link(Line->GetReturnValuePin(),G.Pin(Description,TEXT("A")));
            G.Link(G.ToString(G.Get(TEXT("TrainingShortDescription"),UPMTrainingData::StaticClass(),G.In(TEXT("Data")))),G.Pin(Description,TEXT("B")));
            TooltipText=G.FromString(Description->GetReturnValuePin());
        }
        auto* Tooltip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(TEXT("TileButton"))); G.Link(TooltipText,G.Pin(Tooltip,TEXT("InToolTipText"))); E=G.Chain(E,Tooltip);
        auto* Icon=G.Call(UImage::StaticClass(),TEXT("SetBrushFromSoftTexture"),G.Get(TEXT("Icon")));
        G.Link(G.Get(Character?TEXT("CharacterIcon"):TEXT("TrainingIcon"),Character?UPMCharacterData::StaticClass():UPMTrainingData::StaticClass(),G.In(TEXT("Data"))),G.Pin(Icon,TEXT("SoftTexture")));
        G.Lit(Icon,TEXT("bMatchSize"),TEXT("true")); E=G.Chain(E,Icon);
        auto* Set=G.Own(TEXT("OSPlus_SetEquipped")); G.Link(G.In(TEXT("Equipped")),G.Pin(Set,TEXT("Value"))); G.End(G.Chain(E,Set)); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetEquipped"))); auto* E=G.Set(G.Start(),TEXT("Equipped"),G.In(TEXT("Value")));
        auto* B=G.Branch(E,G.In(TEXT("Value"))); G.End(G.Visible(B->GetThenPin(),G.Get(TEXT("EquippedMark")),TEXT("HitTestInvisible")));
        G.End(G.Visible(B->GetElsePin(),G.Get(TEXT("EquippedMark")),TEXT("Hidden"))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_ApplyFilter")));
        auto* Contains=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Contains")); G.Link(G.ToString(G.Get(TEXT("DisplayName"))),G.Pin(Contains,TEXT("SearchIn")));
        G.Link(G.In(TEXT("SearchText")),G.Pin(Contains,TEXT("Substring"))); G.Lit(Contains,TEXT("bUseCase"),TEXT("false"));
        auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty")); G.Link(G.In(TEXT("SearchText")),G.Pin(Empty,TEXT("InString")));
        auto* Match=G.Binary(TEXT("BooleanOR"),Empty->GetReturnValuePin(),Contains->GetReturnValuePin());
        auto* Allow=G.Binary(TEXT("BooleanAND"),Match,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),G.In(TEXT("OnlyEquipped"))),G.Get(TEXT("Equipped"))));
        auto* B=G.Branch(G.Start(),Allow); G.End(G.Visible(B->GetThenPin(),G.Self,TEXT("Visible"))); G.End(G.Visible(B->GetElsePin(),G.Self,TEXT("Collapsed")));
        if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_Click"))); auto* Parent=G.CastTo(G.Get(TEXT("ParentPicker")),Picker->GeneratedClass);
        auto* E=G.Guard(G.Start(),G.Valid(Parent)); auto* B=G.Branch(E,G.IsKind(G.Get(TEXT("ItemKind")),1));
        for(int32 I=0;I<2;++I)
        {
            auto* C=G.Call(Picker->GeneratedClass,TEXT("OSPlus_RequestItem"),Parent); G.Link(G.Get(TEXT("ItemKind")),G.Pin(C,TEXT("Kind")));
            G.Link(G.Get(TEXT("ItemId")),G.Pin(C,TEXT("Id")));
            if(I==0) G.Lit(C,TEXT("Equipped"),TEXT("true")); else G.Link(G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("Equipped"))),G.Pin(C,TEXT("Equipped")));
            G.End(G.Chain(I==0?B->GetThenPin():B->GetElsePin(),C));
        }
        if(!Check(G,Errors)) return false;
    }
    Graph G(BP,Events(BP)); auto* B=Bound(G,TEXT("TileButton"),TEXT("OnClicked"));
    G.Chain(G.Pin(B,UEdGraphSchema_K2::PN_Then),G.Own(TEXT("OSPlus_Click"))); return Check(G,Errors)&&Compile(BP,Errors);
}

bool BuildPicker(UBlueprint* BP,UBlueprint* Tile,FString& Errors)
{
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_CancelPending"))); auto* E=G.Set(G.Start(),TEXT("PendingReady"),nullptr,TEXT("false"));
        E=G.Set(E,TEXT("PendingBusy"),nullptr,TEXT("false")); E=G.Set(E,TEXT("PendingItemId"),nullptr,TEXT("None"));
        E=G.Set(E,TEXT("PendingRevision"),nullptr,TEXT("0")); E=G.Set(E,TEXT("PendingKind"),nullptr,TEXT("0"));
        E=G.Set(E,TEXT("PendingEquipped"),nullptr,TEXT("false")); G.End(G.Enabled(E,G.Get(TEXT("Catalogs")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_Close"))); auto* E=G.Chain(G.Start(),G.Own(TEXT("OSPlus_CancelPending")));
        E=G.Set(E,TEXT("OpenRequestReady"),nullptr,TEXT("false")); E=G.Set(E,TEXT("OpenRequestKind"),nullptr,TEXT("0"));
        E=G.Visible(E,G.Get(TEXT("Popover")),TEXT("Collapsed"));
        auto* Restore=G.Branch(E,G.In(TEXT("RestoreGameplay")));
        auto* Abandon=G.Set(Restore->GetElsePin(),TEXT("IsOpen"),nullptr,TEXT("false"));
        Abandon=G.Set(Abandon,TEXT("CanOpen"),nullptr,TEXT("false")); G.End(G.Enabled(Abandon,G.Get(TEXT("EntryButton")),nullptr,false));
        auto* WasOpen=G.Branch(Restore->GetThenPin(),G.Get(TEXT("IsOpen"))); G.End(WasOpen->GetElsePin());
        E=G.Set(WasOpen->GetThenPin(),TEXT("IsOpen"),nullptr,TEXT("false")); E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC"))));
        E=G.Set(E,TEXT("bShowMouseCursor"),G.Get(TEXT("SavedCursor")),nullptr,APlayerController::StaticClass(),G.Get(TEXT("SessionPC")));
        // Match the game's visible-cursor input handoff; GameOnly consumes the
        // first mouse-down of each released capture in this Practice context.
        auto* Mode=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetInputMode_GameAndUIEx")); G.Link(G.Get(TEXT("SessionPC")),G.Pin(Mode,TEXT("PlayerController")));
        G.Lit(Mode,TEXT("InMouseLockMode"),TEXT("LockAlways")); G.Lit(Mode,TEXT("bHideCursorDuringCapture"),TEXT("false")); G.Lit(Mode,TEXT("bFlushInput"),TEXT("true"));
        E=G.Chain(E,Mode); G.End(G.Chain(E,G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetFocusToGameViewport")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetAvailability"))); auto* E=G.Start();
        for(const TCHAR* N:{TEXT("CanOpen"),TEXT("CanChooseCharacter"),TEXT("CanChooseAwakening")}) E=G.Set(E,N,G.In(N));
        E=G.Enabled(E,G.Get(TEXT("EntryButton")),G.In(TEXT("CanOpen"))); E=G.Enabled(E,G.Get(TEXT("CharacterButton")),G.In(TEXT("CanChooseCharacter")));
        E=G.Enabled(E,G.Get(TEXT("AwakeningButton")),G.In(TEXT("CanChooseAwakening")));
        auto* Allowed=G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),G.IsKind(G.Get(TEXT("ActiveKind")),1),G.In(TEXT("CanChooseCharacter"))),
            G.Binary(TEXT("BooleanAND"),G.IsKind(G.Get(TEXT("ActiveKind")),2),G.In(TEXT("CanChooseAwakening"))));
        E=G.Enabled(E,G.Get(TEXT("Catalogs")),G.Binary(TEXT("BooleanAND"),Allowed,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingBusy")))));
        auto* B=G.Branch(E,G.In(TEXT("CanOpen"))); G.End(B->GetThenPin()); auto* C=G.Own(TEXT("OSPlus_Close")); G.Lit(C,TEXT("RestoreGameplay"),TEXT("false"));
        G.End(G.Chain(B->GetElsePin(),C)); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetSession"))); auto* Close=G.Own(TEXT("OSPlus_Close")); G.Lit(Close,TEXT("RestoreGameplay"),TEXT("false"));
        auto* E=G.Chain(G.Start(),Close); E=G.Set(E,TEXT("SessionPC"),G.In(TEXT("PC"))); E=G.Set(E,TEXT("SessionRevision"),G.In(TEXT("Revision")));
        auto* A=G.Own(TEXT("OSPlus_SetAvailability"));
        for(const TCHAR* N:{TEXT("CanOpen"),TEXT("CanChooseCharacter"),TEXT("CanChooseAwakening")}) G.Link(G.In(N),G.Pin(A,N));
        G.End(G.Chain(E,A)); if(!Check(G,Errors)) return false;
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_RequestOpen"),TEXT("OSPlus_Open")})
    {
        const bool Request=FString(Fn)==TEXT("OSPlus_RequestOpen"); Graph G(BP,FindGraph(BP,Fn));
        auto* E=G.Guard(G.Start(),G.Get(TEXT("CanOpen"))); E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC"))));
        auto* AllowedCharacter=G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),G.IsKind(G.In(TEXT("Kind")),1)),G.Get(TEXT("CanChooseCharacter")));
        auto* AllowedAwakening=G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),G.IsKind(G.In(TEXT("Kind")),2)),G.Get(TEXT("CanChooseAwakening")));
        E=G.Guard(E,G.Binary(TEXT("BooleanAND"),AllowedCharacter,AllowedAwakening));
        if(Request)
        { E=G.Set(E,TEXT("OpenRequestKind"),G.In(TEXT("Kind"))); G.End(G.Set(E,TEXT("OpenRequestReady"),nullptr,TEXT("true"))); }
        else
        {
            E=G.Set(E,TEXT("OpenRequestReady"),nullptr,TEXT("false"));
            auto* WasOpen=G.Branch(E,G.Get(TEXT("IsOpen")));
            auto* Save=G.Set(WasOpen->GetElsePin(),TEXT("SavedCursor"),G.Get(TEXT("bShowMouseCursor"),APlayerController::StaticClass(),G.Get(TEXT("SessionPC"))));
            auto* SetOpen=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("IsOpen"),BP->SkeletonGeneratedClass);
            G.Link(Save,SetOpen->GetExecPin()); G.Link(WasOpen->GetThenPin(),SetOpen->GetExecPin()); G.Lit(SetOpen,TEXT("IsOpen"),TEXT("true")); E=SetOpen->GetThenPin();
            auto* Changed=G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),G.Binary(TEXT("EqualEqual_ByteByte"),G.Get(TEXT("ActiveKind")),G.In(TEXT("Kind")))),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingBusy"))));
            auto* ResetFilter=G.Branch(E,Changed); auto* Reset=G.Set(ResetFilter->GetThenPin(),TEXT("EquippedOnly"),nullptr,TEXT("false"));
            auto* ResetSearch=G.Call(UEditableTextBox::StaticClass(),TEXT("SetText"),G.Get(TEXT("Search"))); Reset=G.Chain(Reset,ResetSearch);
            auto* SetKind=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("ActiveKind"),BP->SkeletonGeneratedClass);
            G.Link(Reset,SetKind->GetExecPin()); G.Link(ResetFilter->GetElsePin(),SetKind->GetExecPin()); G.Link(G.In(TEXT("Kind")),G.Pin(SetKind,TEXT("ActiveKind"))); E=SetKind->GetThenPin();
            E=G.Visible(E,G.Get(TEXT("Popover")),TEXT("Visible"));
            E=G.Set(E,TEXT("bShowMouseCursor"),nullptr,TEXT("true"),APlayerController::StaticClass(),G.Get(TEXT("SessionPC")));
            auto* Mode=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetInputMode_UIOnlyEx")); G.Link(G.Get(TEXT("SessionPC")),G.Pin(Mode,TEXT("PlayerController")));
            G.Link(G.Self,G.Pin(Mode,TEXT("InWidgetToFocus"))); G.Lit(Mode,TEXT("bFlushInput"),TEXT("true")); E=G.Chain(E,Mode);
            E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshFilters")));
            auto* IsPicker=G.Binary(TEXT("BooleanOR"),G.IsKind(G.In(TEXT("Kind")),1),G.IsKind(G.In(TEXT("Kind")),2)); auto* B=G.Branch(E,IsPicker);
            G.End(G.Chain(B->GetThenPin(),G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),G.Get(TEXT("Search")))));
            G.End(G.Chain(B->GetElsePin(),G.Call(UWidget::StaticClass(),TEXT("SetKeyboardFocus"),G.Self)));
        }
        if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_BeginCatalog"))); auto* E=G.Chain(G.Start(),G.Own(TEXT("OSPlus_CancelPending")));
        auto* B=G.Branch(E,G.IsKind(G.In(TEXT("Kind")),1)); G.End(G.Chain(B->GetThenPin(),G.Call(UPanelWidget::StaticClass(),TEXT("ClearChildren"),G.Get(TEXT("Characters")))));
        E=G.Guard(B->GetElsePin(),G.IsKind(G.In(TEXT("Kind")),2)); G.End(G.Chain(E,G.Call(UPanelWidget::StaticClass(),TEXT("ClearChildren"),G.Get(TEXT("Awakenings")))));
        if(!Check(G,Errors)) return false;
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_AddCharacter"),TEXT("OSPlus_AddAwakening")})
    {
        const bool Character=FString(Fn)==TEXT("OSPlus_AddCharacter"); Graph G(BP,FindGraph(BP,Fn)); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Data"))));
        E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC")))); auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create"));
        auto* WidgetType=G.Pin(Create,TEXT("WidgetType")); if(!WidgetType) { Errors+=G.Errors; return false; }
        WidgetType->DefaultObject=Tile->GeneratedClass; G.Link(G.Get(TEXT("SessionPC")),G.Pin(Create,TEXT("OwningPlayer"))); E=G.Chain(E,Create);
        auto* New=G.CastTo(Create->GetReturnValuePin(),Tile->GeneratedClass); E=G.Guard(E,G.Valid(New));
        auto* Setup=G.Call(Tile->GeneratedClass,Character?TEXT("OSPlus_SetCharacter"):TEXT("OSPlus_SetAwakening"),New);
        G.Link(G.Self,G.Pin(Setup,TEXT("Parent"))); for(const TCHAR* N:{TEXT("Id"),TEXT("Data"),TEXT("Equipped")}) G.Link(G.In(N),G.Pin(Setup,N)); E=G.Chain(E,Setup);
        auto* Add=G.Call(UWrapBox::StaticClass(),TEXT("AddChildToWrapBox"),G.Get(Character?TEXT("Characters"):TEXT("Awakenings")));
        G.Link(New,G.Pin(Add,TEXT("Content"))); G.End(G.Chain(E,Add)); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_EndCatalog"))); G.End(G.Chain(G.Start(),G.Own(TEXT("OSPlus_RefreshFilters")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetFilter"))); auto* E=G.Set(G.Start(),TEXT("EquippedOnly"),G.In(TEXT("OnlyEquipped")));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshFilters")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_RefreshFilters"))); auto* E=G.Start();
        // Visibility changes are serial, with a single merged continuation.
        const TCHAR* Widgets[]={TEXT("ChoiceMenu"),TEXT("PickerBody"),TEXT("ShortcutsText"),TEXT("Characters"),TEXT("Awakenings")};
        for(int32 I=0;I<5;++I)
        {
            UEdGraphPin* Match=I==1?G.Binary(TEXT("BooleanOR"),G.IsKind(G.Get(TEXT("ActiveKind")),1),G.IsKind(G.Get(TEXT("ActiveKind")),2)):
                G.IsKind(G.Get(TEXT("ActiveKind")),I==0?0:I==2?3:I==3?1:2);
            auto* B=G.Branch(E,Match); auto* Show=G.Visible(B->GetThenPin(),G.Get(Widgets[I]),TEXT("Visible")); auto* Hide=G.Visible(B->GetElsePin(),G.Get(Widgets[I]),TEXT("Collapsed"));
            // A self-assignment joins both execution paths without changing
            // status or introducing a latent/expensive layout operation.
            auto* Next=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("ActiveKind"),BP->SkeletonGeneratedClass);
            G.Link(G.Get(TEXT("ActiveKind")),G.Pin(Next,TEXT("ActiveKind"))); G.Link(Show,Next->GetExecPin()); G.Link(Hide,Next->GetExecPin()); E=Next->GetThenPin();
        }
        UEdGraphPin* Header=nullptr;
        const TCHAR* Titles[]={TEXT("PRACTICE"),TEXT("CHARACTERS"),TEXT("AWAKENINGS"),TEXT("SHORTCUTS")};
        for(int32 I=1;I<4;++I)
        {
            auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString")); G.Lit(Select,TEXT("A"),Titles[I]);
            if(Header) G.Link(Header,G.Pin(Select,TEXT("B"))); else G.Lit(Select,TEXT("B"),Titles[0]);
            G.Link(G.IsKind(G.Get(TEXT("ActiveKind")),static_cast<uint8>(I)),G.Pin(Select,TEXT("bPickA"))); Header=Select->GetReturnValuePin();
        }
        E=G.SetText(E,TEXT("Title"),G.FromString(Header));
        E=G.Enabled(E,G.Get(TEXT("AllButton")),G.Get(TEXT("EquippedOnly")));
        E=G.Enabled(E,G.Get(TEXT("EquippedButton")),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("EquippedOnly"))));
        auto* Search=G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(TEXT("Search")));
        for(const TCHAR* Box:{TEXT("Characters"),TEXT("Awakenings")})
        {
            auto* Loop=G.ForEach(E,G.Children(Box)); auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),Tile->GeneratedClass);
            auto* Apply=G.Call(Tile->GeneratedClass,TEXT("OSPlus_ApplyFilter"),Child); G.Link(G.ToString(Search->GetReturnValuePin()),G.Pin(Apply,TEXT("SearchText")));
            G.Link(G.Get(TEXT("EquippedOnly")),G.Pin(Apply,TEXT("OnlyEquipped"))); G.Chain(G.Pin(Loop,TEXT("LoopBody")),Apply); E=G.Pin(Loop,TEXT("Completed"));
        }
        G.End(E); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_RequestItem"))); auto* E=G.Guard(G.Start(),G.Get(TEXT("CanOpen")));
        E=G.Guard(E,G.Get(TEXT("IsOpen"))); E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingBusy"))));
        auto* Allowed=G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),G.IsKind(G.In(TEXT("Kind")),1),G.Get(TEXT("CanChooseCharacter"))),
            G.Binary(TEXT("BooleanAND"),G.IsKind(G.In(TEXT("Kind")),2),G.Get(TEXT("CanChooseAwakening")))); E=G.Guard(E,Allowed);
        E=G.Set(E,TEXT("PendingRevision"),G.Get(TEXT("SessionRevision"))); E=G.Set(E,TEXT("PendingKind"),G.In(TEXT("Kind")));
        E=G.Set(E,TEXT("PendingItemId"),G.In(TEXT("Id"))); E=G.Set(E,TEXT("PendingEquipped"),G.In(TEXT("Equipped")));
        E=G.Set(E,TEXT("PendingBusy"),nullptr,TEXT("true")); E=G.Enabled(E,G.Get(TEXT("Catalogs")),nullptr,false);
        G.End(G.Set(E,TEXT("PendingReady"),nullptr,TEXT("true"))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_ConfirmItem"))); auto* E=G.Start();
        for(const TCHAR* Box:{TEXT("Characters"),TEXT("Awakenings")})
        {
            auto* Loop=G.ForEach(E,G.Children(Box)); auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),Tile->GeneratedClass);
            auto* B=G.Branch(G.Pin(Loop,TEXT("LoopBody")),G.Binary(TEXT("EqualEqual_NameName"),G.Get(TEXT("ItemId"),Tile->GeneratedClass,Child),G.In(TEXT("Id"))));
            auto* C=G.Call(Tile->GeneratedClass,TEXT("OSPlus_SetEquipped"),Child); G.Link(G.In(TEXT("Equipped")),G.Pin(C,TEXT("Value"))); G.Chain(B->GetThenPin(),C); E=G.Pin(Loop,TEXT("Completed"));
        }
        E=G.Chain(E,G.Own(TEXT("OSPlus_RefreshFilters")));
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_NameName"),G.Get(TEXT("PendingItemId")),G.In(TEXT("Id"))));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_CancelPending")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetStatus"))); G.End(G.SetText(G.Start(),TEXT("StatusText"),G.FromString(G.In(TEXT("Text"))))); if(!Check(G,Errors)) return false;
    }
    Graph G(BP,Events(BP));
    const TCHAR* Buttons[]={TEXT("EntryButton"),TEXT("CharacterButton"),TEXT("AwakeningButton"),TEXT("ShortcutsButton")};
    for(int32 I=0;I<4;++I)
    { auto* B=Bound(G,Buttons[I],TEXT("OnClicked")); auto* C=G.Own(TEXT("OSPlus_RequestOpen")); G.Lit(C,TEXT("Kind"),*FString::FromInt(I)); G.Chain(G.Pin(B,UEdGraphSchema_K2::PN_Then),C); }
    auto* Close=Bound(G,TEXT("CloseButton"),TEXT("OnClicked")); auto* CloseCall=G.Own(TEXT("OSPlus_Close")); G.Lit(CloseCall,TEXT("RestoreGameplay"),TEXT("true"));
    G.Chain(G.Pin(Close,UEdGraphSchema_K2::PN_Then),CloseCall);
    for(int32 I=0;I<2;++I)
    { auto* B=Bound(G,I==0?TEXT("AllButton"):TEXT("EquippedButton"),TEXT("OnClicked")); auto* C=G.Own(TEXT("OSPlus_SetFilter")); G.Lit(C,TEXT("OnlyEquipped"),I==0?TEXT("false"):TEXT("true")); G.Chain(G.Pin(B,UEdGraphSchema_K2::PN_Then),C); }
    auto* Search=Bound(G,TEXT("Search"),TEXT("OnTextChanged")); G.Chain(G.Pin(Search,UEdGraphSchema_K2::PN_Then),G.Own(TEXT("OSPlus_RefreshFilters")));
    return Check(G,Errors)&&Compile(BP,Errors);
}

bool Escape(UBlueprint* BP,FString& Errors)
{
    auto* Function=UUserWidget::StaticClass()->FindFunctionByName(TEXT("OnPreviewKeyDown"));
    if(!Function) { Errors+=TEXT("OnPreviewKeyDown signature missing; "); return false; }
    const auto* ReplyProperty=CastField<FStructProperty>(Function->GetReturnProperty());
    FEdGraphPinType ReplyType;
    if(!ReplyProperty || !GetDefault<UEdGraphSchema_K2>()->ConvertPropertyToPinType(ReplyProperty,ReplyType))
    { Errors+=TEXT("OnPreviewKeyDown reflected reply type missing; "); return false; }
    auto* FunctionGraph=FBlueprintEditorUtils::CreateNewGraph(BP,TEXT("OnPreviewKeyDown"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
    // See docs/learnings/practice-picker-editor-graph-boundaries.md. UClass is the override overload; UFunction copies a new
    // user signature; it is not the native override authoring path.
    FBlueprintEditorUtils::AddFunctionGraph(BP,FunctionGraph,false,UUserWidget::StaticClass());
    Graph G(BP,FunctionGraph);
    auto* ReplyPin=G.Pin(G.Result,ReplyProperty->GetFName());
    if(!G.Entry || !G.Result || !ReplyPin || ReplyPin->PinType!=ReplyType || !G.In(TEXT("InKeyEvent")) || !G.Start())
    { Errors+=TEXT("OnPreviewKeyDown override pins incomplete; ")+G.Errors; return false; }
    auto* Key=G.Call(UKismetInputLibrary::StaticClass(),TEXT("GetKey")); G.Link(G.In(TEXT("InKeyEvent")),G.Pin(Key,TEXT("Input")));
    auto* Eq=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey")); G.Link(Key->GetReturnValuePin(),G.Pin(Eq,TEXT("A")));
    G.Lit(Eq,TEXT("B"),*EKeys::Escape.ToString()); // FKey pins serialize the key name, not a struct export string.
    auto* B=G.Branch(G.Start(),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("IsOpen")),Eq->GetReturnValuePin()));
    auto* Close=G.Own(TEXT("OSPlus_Close")); G.Lit(Close,TEXT("RestoreGameplay"),TEXT("true")); auto* E=G.Chain(B->GetThenPin(),Close);
    auto* Unhandled=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled")); G.End(B->GetElsePin(),Unhandled->GetReturnValuePin());
    FGraphNodeCreator<UK2Node_FunctionResult> RC(*FunctionGraph); auto* R=RC.CreateNode(); R->FunctionReference=G.Result->FunctionReference; RC.Finalize();
    auto* HandledReply=G.Pin(R,ReplyProperty->GetFName()); auto* ReturnExec=G.Pin(R,UEdGraphSchema_K2::PN_Execute);
    if(!HandledReply || !ReturnExec || HandledReply->PinType!=ReplyType)
    { Errors+=TEXT("OnPreviewKeyDown handled return pins incomplete; ")+G.Errors; return false; }
    G.Link(E,ReturnExec); G.Link(G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Handled"))->GetReturnValuePin(),HandledReply);
    return Check(G,Errors)&&Compile(BP,Errors);
}
bool BuildActor(UBlueprint* BP,UBlueprint* Picker,FString& Errors)
{
    State(BP,TEXT("PickerWidget"),Obj(UUserWidget::StaticClass())); auto ResultType=Obj(UUserWidget::StaticClass());
    Declare(BP,TEXT("OSPlus_GetOrCreatePicker"),{{TEXT("PC"),Obj(APlayerController::StaticClass())}},&ResultType);
    Declare(BP,TEXT("OSPlus_ReleasePicker"),{});
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_ReleasePicker"))); auto* E=G.Guard(G.Start(),G.Valid(G.Get(TEXT("PickerWidget"))));
        auto* Typed=G.CastTo(G.Get(TEXT("PickerWidget")),Picker->GeneratedClass); auto* Close=G.Call(Picker->GeneratedClass,TEXT("OSPlus_Close"),Typed);
        G.Lit(Close,TEXT("RestoreGameplay"),TEXT("false")); E=G.Chain(E,Close);
        E=G.Chain(E,G.Call(UWidget::StaticClass(),TEXT("RemoveFromParent"),G.Get(TEXT("PickerWidget")))); G.End(G.Set(E,TEXT("PickerWidget")));
        if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_GetOrCreatePicker"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("PC"))));
        auto* Existing=G.Branch(E,G.Valid(G.Get(TEXT("PickerWidget"))));
        auto* Same=G.Binary(TEXT("EqualEqual_ObjectObject"),G.In(TEXT("PC")),G.Call(UUserWidget::StaticClass(),TEXT("GetOwningPlayer"),G.Get(TEXT("PickerWidget")))->GetReturnValuePin());
        auto* Reuse=G.Branch(Existing->GetThenPin(),Same); G.End(Reuse->GetThenPin(),G.Get(TEXT("PickerWidget")));
        auto* Clear=G.Own(TEXT("OSPlus_ReleasePicker")); G.Link(Reuse->GetElsePin(),Clear->GetExecPin()); G.Link(Existing->GetElsePin(),Clear->GetExecPin()); E=Clear->GetThenPin();
        auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create")); auto* WidgetType=G.Pin(Create,TEXT("WidgetType"));
        if(!WidgetType) { Errors+=G.Errors; return false; } WidgetType->DefaultObject=Picker->GeneratedClass;
        G.Link(G.In(TEXT("PC")),G.Pin(Create,TEXT("OwningPlayer"))); E=G.Chain(E,Create); E=G.Set(E,TEXT("PickerWidget"),Create->GetReturnValuePin());
        G.End(E,G.Get(TEXT("PickerWidget"))); if(!Check(G,Errors)) return false;
    }
    Graph G(BP,Events(BP)); FGraphNodeCreator<UK2Node_Event> EC(*G.G); auto* Event=EC.CreateNode();
    Event->EventReference.SetExternalMember(TEXT("ReceiveEndPlay"),AActor::StaticClass()); Event->bOverrideFunction=true; EC.Finalize();
    G.Chain(G.Pin(Event,UEdGraphSchema_K2::PN_Then),G.Own(TEXT("OSPlus_ReleasePicker")));
    return Check(G,Errors)&&Compile(BP,Errors);
}
bool Save(UBlueprint* BP)
{
    auto* Package=BP->GetOutermost(); Package->MarkPackageDirty();
    FSavePackageArgs Args; Args.TopLevelFlags=RF_Public|RF_Standalone; Args.SaveFlags=SAVE_NoError;
    return UPackage::SavePackage(Package,BP,*FPackageName::LongPackageNameToFilename(Package->GetName(),FPackageName::GetAssetPackageExtension()),Args);
}
UBlueprint* Load(const TCHAR* N)
{ return LoadObject<UBlueprint>(nullptr,*(FString(Root)+N+TEXT(".")+N)); }
bool HasCall(UBlueprint* BP,const TCHAR* Name)
{
    TArray<UEdGraph*> Graphs; BP->GetAllGraphs(Graphs);
    for(auto* G:Graphs) for(auto& N:G->Nodes) if(auto* C=Cast<UK2Node_CallFunction>(N.Get())) if(C->FunctionReference.GetMemberName()==Name) return true;
    return false;
}
bool EditorFree(UBlueprint* BP)
{
    TArray<UEdGraph*> Graphs; BP->GetAllGraphs(Graphs);
    for(auto* G:Graphs) for(auto& N:G->Nodes) if(auto* C=Cast<UK2Node_CallFunction>(N.Get()))
    {
        const auto* Fn=C->GetTargetFunction(); if(Fn && Fn->GetOuterUClass()->GetPathName().Contains(TEXT("OSPlusDebugAuthoring"))) return false;
    }
    return true;
}
bool UpgradeInteraction(UWidgetBlueprint* Picker,UWidgetBlueprint* Tile,FString& Errors);
bool UpgradeMaps(UWidgetBlueprint* Picker,UWidgetBlueprint* Tile,FString& Errors);
}

FString UOSPlusPracticePresentationAuthoringLibrary::CreatePracticeUI()
{
    using namespace PracticeUI;
    // Refuse overwrite: saved content remains contributor-owned after creation.
    for(const TCHAR* N:{TEXT("WBP_PracticePicker"),TEXT("WBP_PracticeTile"),TEXT("ModActor")})
        if(FPackageName::DoesPackageExist(FString(Root)+N) || FindObject<UBlueprint>(nullptr,*(FString(Root)+N+TEXT(".")+N)))
            return TEXT("ERROR: Practice UI assets already exist; inspect and preserve them before authoring a revision.");
    auto* Picker=Cast<UWidgetBlueprint>(Make(TEXT("WBP_PracticePicker"),true));
    auto* Tile=Cast<UWidgetBlueprint>(Make(TEXT("WBP_PracticeTile"),true)); auto* Actor=Make(TEXT("ModActor"),false);
    if(!Picker || !Tile || !Actor) return TEXT("ERROR: could not create the three isolated Practice UI assets.");
    FString Errors; PickerTree(Picker); TileTree(Tile); DeclarePicker(Picker); DeclareTile(Tile);
    if(!Compile(Picker,Errors)||!Compile(Tile,Errors)) return TEXT("ERROR skeleton: ")+Errors;
    if(!BuildTile(Tile,Picker,Errors)||!BuildPicker(Picker,Tile,Errors)||!Escape(Picker,Errors)||!BuildActor(Actor,Picker,Errors)) return TEXT("ERROR graphs: ")+Errors;
    // Fresh creation uses the same bounded extension as existing saved assets.
    if(!UpgradeInteraction(Picker,Tile,Errors)) return TEXT("ERROR interaction: ")+Errors;
    if(!UpgradeMaps(Picker,Tile,Errors)) return TEXT("ERROR maps: ")+Errors;
    // The stock UserWidget owns keyboard focus while its temporary panel is open.
    if(auto* Focus=FindFProperty<FBoolProperty>(Picker->GeneratedClass,TEXT("bIsFocusable"))) Focus->SetPropertyValue_InContainer(Picker->GeneratedClass->GetDefaultObject(),true);
    if(!Save(Tile)||!Save(Picker)||!Save(Actor)) return TEXT("ERROR: Practice UI package save failed.");
    return TEXT("CREATED /Game/Mods/OSPlusPracticeUI: ModActor, WBP_PracticePicker, WBP_PracticeTile. Run TestPracticeUI before cooking.");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUI()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile"))); auto* Actor=Load(TEXT("ModActor"));
    if(!Picker||!Tile||!Actor) return TEXT("ERROR: Practice UI assets are missing.");
    FString Errors;
    if(!Compile(Tile,Errors)||!Compile(Picker,Errors)||!Compile(Actor,Errors)) return TEXT("ERROR: ")+Errors;
    TArray<FString> Passed;
    auto Require=[&](bool Condition,const TCHAR* Label)
    { if(Condition) Passed.Add(Label); else Errors+=FString(Label)+TEXT(" failed; "); };
    Require(Picker->ParentClass==UUserWidget::StaticClass()&&Tile->ParentClass==UUserWidget::StaticClass()&&Actor->ParentClass==AActor::StaticClass(),TEXT("stock parents"));
    Require(EditorFree(Picker)&&EditorFree(Tile)&&EditorFree(Actor),TEXT("no editor runtime calls"));
    Require(!HasCall(Actor,TEXT("AddToViewport"))&&!HasCall(Picker,TEXT("AddToViewport")),TEXT("native HUD mount ownership"));
    Require(HasCall(Tile,TEXT("SetBrushFromSoftTexture")),TEXT("typed native soft icon loading"));
    auto* Char=Picker->GeneratedClass->FindFunctionByName(TEXT("OSPlus_AddCharacter")); auto* Awakening=Picker->GeneratedClass->FindFunctionByName(TEXT("OSPlus_AddAwakening"));
    auto* CP=Char?FindFProperty<FObjectPropertyBase>(Char,TEXT("Data")):nullptr; auto* AP=Awakening?FindFProperty<FObjectPropertyBase>(Awakening,TEXT("Data")):nullptr;
    Require(CP&&CP->PropertyClass==UPMCharacterData::StaticClass()&&AP&&AP->PropertyClass==UPMTrainingData::StaticClass(),TEXT("native data signatures"));
    auto* Close=Picker->GeneratedClass->FindFunctionByName(TEXT("OSPlus_Close"));
    Require(Close&&FindFProperty<FBoolProperty>(Close,TEXT("RestoreGameplay")),TEXT("explicit focus restoration contract"));
    Require(Picker->GeneratedClass->FindFunctionByName(TEXT("OnPreviewKeyDown"))&&HasCall(Picker,TEXT("Handled"))&&HasCall(Picker,TEXT("Unhandled")),TEXT("Escape consumes only open picker"));
    const auto* Search=Cast<UEditableTextBox>(Picker->WidgetTree->FindWidget(TEXT("Search")));
    Require(Search&&!Search->GetClearKeyboardFocusOnCommit()&&HasCall(Picker,TEXT("SetInputMode_UIOnlyEx")),TEXT("typing retains focus without gameplay fallback"));
    Require(FindFProperty<FBoolProperty>(Picker->GeneratedClass,TEXT("PendingBusy"))&&FindFProperty<FBoolProperty>(Picker->GeneratedClass,TEXT("PendingReady"))&&
        FindFProperty<FIntProperty>(Picker->GeneratedClass,TEXT("PendingRevision")),TEXT("separate revisioned pending latch"));
    Require(FindFProperty<FBoolProperty>(Picker->GeneratedClass,TEXT("OpenRequestReady"))&&Picker->GeneratedClass->FindFunctionByName(TEXT("OSPlus_SetAvailability")),TEXT("deferred open gate"));
    Require(FindFProperty<FObjectPropertyBase>(Actor->GeneratedClass,TEXT("PickerWidget"))&&HasCall(Actor,TEXT("OSPlus_Close"))&&HasCall(Actor,TEXT("RemoveFromParent")),TEXT("held widget and EndPlay cleanup"));
    Require(Picker->WidgetTree->FindWidget(TEXT("Characters"))&&Picker->WidgetTree->FindWidget(TEXT("Awakenings"))&&
        !Picker->WidgetTree->FindWidget(TEXT("TeamButton"))&&!Picker->WidgetTree->FindWidget(TEXT("BackButton")),TEXT("separate catalogs and approved compact controls"));
    // Run the saved override bytecode with no controller. Close reaches its
    // null-controller guard, so these fixtures cannot change editor input.
    auto* PickerInstance=NewObject<UUserWidget>(GetTransientPackage(),Picker->GeneratedClass);
    if(PickerInstance&&PickerInstance->Initialize())
    {
        auto* Preview=PickerInstance->FindFunction(TEXT("OnPreviewKeyDown"));
        auto* Open=FindFProperty<FBoolProperty>(PickerInstance->GetClass(),TEXT("IsOpen"));
        auto* KeyProperty=Preview?FindFProperty<FStructProperty>(Preview,TEXT("InKeyEvent")):nullptr;
        auto* ReplyProperty=Preview?CastField<FStructProperty>(Preview->GetReturnProperty()):nullptr;
        if(Preview&&Open&&KeyProperty&&ReplyProperty)
        {
            auto PreviewKey=[&](bool InitiallyOpen,FKey Key)
            {
                Open->SetPropertyValue_InContainer(PickerInstance,InitiallyOpen); FStructOnScope Params(Preview);
                *KeyProperty->ContainerPtrToValuePtr<FKeyEvent>(Params.GetStructMemory())=FKeyEvent(Key,FModifierKeysState(),0,false,0,0);
                PickerInstance->ProcessEvent(Preview,Params.GetStructMemory());
                return ReplyProperty->ContainerPtrToValuePtr<FEventReply>(Params.GetStructMemory())->NativeReply.IsEventHandled();
            };
            Require(PreviewKey(true,EKeys::Escape)&&!Open->GetPropertyValue_InContainer(PickerInstance),TEXT("open Escape bytecode consumes and closes"));
            Require(!PreviewKey(false,EKeys::Escape),TEXT("closed Escape bytecode stays unhandled"));
            Require(!PreviewKey(true,EKeys::J)&&Open->GetPropertyValue_InContainer(PickerInstance),TEXT("other keys remain available to search"));
        }
        else Errors+=TEXT("saved preview-key signature failed; ");
    }
    else Errors+=TEXT("saved picker initialization failed; ");
    // Exercise the actual saved tile bytecode against transient reflected data.
    // This checks filter semantics without faking a game world or native player.
    auto* Instance=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass);
    const bool Initialized=Instance&&Instance->Initialize();
    Require(Initialized,TEXT("saved tile initializes"));
    if(Initialized)
    {
        auto* Display=FindFProperty<FTextProperty>(Instance->GetClass(),TEXT("DisplayName"));
        auto* Equipped=FindFProperty<FBoolProperty>(Instance->GetClass(),TEXT("Equipped"));
        auto* Filter=Instance->FindFunction(TEXT("OSPlus_ApplyFilter"));
        if(Display&&Equipped&&Filter)
        {
            Display->SetPropertyValue_InContainer(Instance,FText::FromString(TEXT("Juliette"))); Equipped->SetPropertyValue_InContainer(Instance,false);
            auto Apply=[&](const TCHAR* Search,bool Only)
            {
                FStructOnScope Params(Filter); FindFProperty<FStrProperty>(Filter,TEXT("SearchText"))->SetPropertyValue_InContainer(Params.GetStructMemory(),Search);
                FindFProperty<FBoolProperty>(Filter,TEXT("OnlyEquipped"))->SetPropertyValue_InContainer(Params.GetStructMemory(),Only); Instance->ProcessEvent(Filter,Params.GetStructMemory());
            };
            Apply(TEXT("jULI"),false); Require(Instance->GetVisibility()==ESlateVisibility::Visible,TEXT("case insensitive matching"));
            Apply(TEXT(""),false); Require(Instance->GetVisibility()==ESlateVisibility::Visible,TEXT("empty All search includes tile"));
            Apply(TEXT("Estelle"),false); Require(Instance->GetVisibility()==ESlateVisibility::Collapsed,TEXT("nonmatching tile collapses"));
            Apply(TEXT(""),true); Require(Instance->GetVisibility()==ESlateVisibility::Collapsed,TEXT("equipped filter excludes unequipped"));
            Equipped->SetPropertyValue_InContainer(Instance,true); Apply(TEXT(""),true); Require(Instance->GetVisibility()==ESlateVisibility::Visible,TEXT("equipped filter includes equipped"));
        }
        else Errors+=TEXT("tile runtime filter signature failed; ");
    }
    if(!Errors.IsEmpty()) return TEXT("ERROR: ")+Errors;
    return FString::Printf(TEXT("PASS %d Practice UI controls: %s. Runtime layout, focus coexistence and async selection still require in-game validation."),Passed.Num(),*FString::Join(Passed,TEXT(", ")));
}

FString UOSPlusPracticePresentationAuthoringLibrary::FixPracticeUIEmptySearch()
{
    using namespace PracticeUI;
    auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    auto* FunctionGraph=Tile?FindGraph(Tile,TEXT("OSPlus_ApplyFilter")):nullptr;
    if(!Tile || !FunctionGraph || Tile->ParentClass!=UUserWidget::StaticClass()) return TEXT("ERROR: expected Practice tile/filter is unavailable.");
    UK2Node_CallFunction* Contains=nullptr; int32 Count=0;
    for(auto& Node:FunctionGraph->Nodes) if(auto* Call=Cast<UK2Node_CallFunction>(Node.Get()))
    {
        if(Call->FunctionReference.GetMemberName()==TEXT("IsEmpty")) return TEXT("UNCHANGED: explicit empty-search handling already exists; run TestPracticeUI.");
        if(Call->FunctionReference.GetMemberName()==TEXT("Contains")) { Contains=Call; ++Count; }
    }
    auto* Result=Contains?Contains->GetReturnValuePin():nullptr; // Empty-search evidence: docs/learnings/practice-picker-editor-graph-boundaries.md.
    if(Count!=1 || !Result || Result->LinkedTo.Num()!=1) return TEXT("ERROR: filter Contains has an unexpected shape; no patch applied.");
    auto* Destination=Result->LinkedTo[0]; auto* And=Cast<UK2Node_CallFunction>(Destination->GetOwningNode());
    if(!And || And->FunctionReference.GetMemberName()!=TEXT("BooleanAND") || Destination->PinName!=TEXT("A"))
        return TEXT("ERROR: filter conjunction is unexpected; no patch applied.");
    Graph G(Tile,FunctionGraph); auto* Search=G.In(TEXT("SearchText"));
    if(!Search) return TEXT("ERROR: ")+G.Errors;
    auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty")); G.Link(Search,G.Pin(Empty,TEXT("InString")));
    auto* Match=G.Binary(TEXT("BooleanOR"),Empty->GetReturnValuePin(),Result);
    if(!G.OK) return TEXT("ERROR before existing graph link changed: ")+G.Errors;
    Result->BreakLinkTo(Destination); G.Link(Match,Destination);
    FString Errors;
    if(!Check(G,Errors)||!Compile(Tile,Errors)||!Save(Tile)) return TEXT("ERROR filter patch: ")+Errors;
    return TEXT("FIXED explicit empty-search match on the saved Practice tile; run TestPracticeUI.");
}

namespace PracticeUI
{
UK2Node_SetFieldsInStruct* Fields(Graph& G,UScriptStruct* Struct,std::initializer_list<const TCHAR*> Members)
{
    FGraphNodeCreator<UK2Node_SetFieldsInStruct> NC(*G.G); auto* N=NC.CreateNode(); N->StructType=Struct; NC.Finalize();
    for(auto& Property:N->ShowPinForProperties)
    {
        Property.bShowPin=false;
        for(const TCHAR* Member:Members) if(Property.PropertyName==Member) Property.bShowPin=true;
    }
    N->ReconstructNode();
    for(const TCHAR* Member:Members) G.Pin(N,Member);
    return N;
}
UEdGraphPin* BreakField(Graph& G,UScriptStruct* Struct,UEdGraphPin* Value,const TCHAR* Field)
{
    FGraphNodeCreator<UK2Node_BreakStruct> NC(*G.G); auto* N=NC.CreateNode(); N->StructType=Struct; NC.Finalize();
    G.Link(Value,G.Pin(N,Struct->GetFName())); return G.Pin(N,Field);
}
UEdGraphPin* ChangeFont(Graph& G,UEdGraphPin* Exec,UEdGraphPin* Original,UEdGraphPin* FontObject,UEdGraphPin*& Result)
{
    auto* Set=Fields(G,FSlateFontInfo::StaticStruct(),{TEXT("FontObject"),TEXT("TypefaceFontName")});
    G.Link(Exec,G.Pin(Set,UEdGraphSchema_K2::PN_Execute)); G.Link(Original,G.Pin(Set,TEXT("StructRef")));
    G.Link(FontObject,G.Pin(Set,TEXT("FontObject"))); G.Lit(Set,TEXT("TypefaceFontName"),TEXT("None"));
    Result=G.Pin(Set,TEXT("StructOut")); return G.Pin(Set,UEdGraphSchema_K2::PN_Then);
}
UEdGraphPin* FontForText(Graph& G,UEdGraphPin* Exec,const TCHAR* WidgetName,UEdGraphPin* FontObject)
{
    auto* W=G.Get(WidgetName); UEdGraphPin* Font=nullptr;
    Exec=ChangeFont(G,Exec,G.Get(TEXT("Font"),UTextBlock::StaticClass(),W),FontObject,Font);
    auto* Set=G.Call(UTextBlock::StaticClass(),TEXT("SetFont"),W); G.Link(Font,G.Pin(Set,TEXT("InFontInfo"))); return G.Chain(Exec,Set);
}
UEdGraphPin* FontForSearch(Graph& G,UEdGraphPin* Exec,UEdGraphPin* FontObject)
{
    auto* Original=G.Get(TEXT("WidgetStyle"),UEditableTextBox::StaticClass(),G.Get(TEXT("Search")));
    auto* TextStyle=BreakField(G,FEditableTextBoxStyle::StaticStruct(),Original,TEXT("TextStyle"));
    auto* OriginalFont=BreakField(G,FTextBlockStyle::StaticStruct(),TextStyle,TEXT("Font")); UEdGraphPin* Font=nullptr;
    Exec=ChangeFont(G,Exec,OriginalFont,FontObject,Font);
    auto* SetText=Fields(G,FTextBlockStyle::StaticStruct(),{TEXT("Font")});
    G.Link(Exec,G.Pin(SetText,UEdGraphSchema_K2::PN_Execute)); G.Link(TextStyle,G.Pin(SetText,TEXT("StructRef"))); G.Link(Font,G.Pin(SetText,TEXT("Font")));
    auto* SetStyle=Fields(G,FEditableTextBoxStyle::StaticStruct(),{TEXT("TextStyle")});
    G.Link(G.Pin(SetText,UEdGraphSchema_K2::PN_Then),G.Pin(SetStyle,UEdGraphSchema_K2::PN_Execute));
    G.Link(Original,G.Pin(SetStyle,TEXT("StructRef"))); G.Link(G.Pin(SetText,TEXT("StructOut")),G.Pin(SetStyle,TEXT("TextStyle")));
    return G.Set(G.Pin(SetStyle,UEdGraphSchema_K2::PN_Then),TEXT("WidgetStyle"),G.Pin(SetStyle,TEXT("StructOut")),nullptr,UEditableTextBox::StaticClass(),G.Get(TEXT("Search")));
}
bool AppendTileFont(UBlueprint* Tile,UBlueprint* Picker,const TCHAR* FunctionName,FString& Errors)
{
    auto* FunctionGraph=FindGraph(Tile,FunctionName); UK2Node_CallFunction* SetEquipped=nullptr; int32 Count=0;
    if(!FunctionGraph) { Errors+=FString(FunctionName)+TEXT(" tile setup graph missing; "); return false; }
    for(auto& Node:FunctionGraph->Nodes) if(auto* Call=Cast<UK2Node_CallFunction>(Node.Get()))
        if(Call->FunctionReference.GetMemberName()==TEXT("OSPlus_SetEquipped")) { SetEquipped=Call; ++Count; }
    auto* Then=SetEquipped?SetEquipped->GetThenPin():nullptr;
    if(Then&&Then->LinkedTo.Num()==1) if(auto* Presentation=Cast<UK2Node_CallFunction>(Then->LinkedTo[0]->GetOwningNode()))
        if(Presentation->FunctionReference.GetMemberName()==TEXT("OSPlus_UpdateTilePresentation")) Then=Presentation->GetThenPin();
    if(Count!=1 || !Then || Then->LinkedTo.Num()!=1 || !Cast<UK2Node_FunctionResult>(Then->LinkedTo[0]->GetOwningNode()))
    { Errors+=FString(FunctionName)+TEXT(" tile setup continuation unexpected; "); return false; }
    auto* ReturnExec=Then->LinkedTo[0]; Graph G(Tile,FunctionGraph);
    auto* Parent=G.CastTo(G.In(TEXT("Parent")),Picker->GeneratedClass);
    auto* SetFont=G.Own(TEXT("OSPlus_SetFont")); G.Link(G.Get(TEXT("BodyFont"),Picker->GeneratedClass,Parent),G.Pin(SetFont,TEXT("FontObject")));
    if(!Check(G,Errors)) return false;
    Then->BreakLinkTo(ReturnExec); G.Link(Then,SetFont->GetExecPin()); G.Link(SetFont->GetThenPin(),ReturnExec); return Check(G,Errors);
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::AddPracticeUIFonts()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(!Picker || !Tile || Picker->ParentClass!=UUserWidget::StaticClass() || Tile->ParentClass!=UUserWidget::StaticClass()) return TEXT("ERROR: stock Practice widgets are unavailable.");
    if(FindGraph(Picker,TEXT("OSPlus_SetFonts"))||FindGraph(Tile,TEXT("OSPlus_SetFont"))) return TEXT("UNCHANGED: font functions already exist; inspect and run TestPracticeUIFonts.");
    if(!FindGraph(Tile,TEXT("OSPlus_SetCharacter"))||!FindGraph(Tile,TEXT("OSPlus_SetAwakening"))||!Picker->WidgetTree->FindWidget(TEXT("Search")))
        return TEXT("ERROR: expected Practice UI widgets/functions are unavailable; no font extension applied.");
    State(Picker,TEXT("BodyFont"),Obj(UObject::StaticClass()));
    Declare(Picker,TEXT("OSPlus_SetFonts"),{{TEXT("BodyFont"),Obj(UObject::StaticClass())},{TEXT("HeadingFont"),Obj(UObject::StaticClass())}});
    Declare(Tile,TEXT("OSPlus_SetFont"),{{TEXT("FontObject"),Obj(UObject::StaticClass())}});
    FString Errors; if(!Compile(Picker,Errors)||!Compile(Tile,Errors)) return TEXT("ERROR font declarations: ")+Errors;
    {
        Graph G(Tile,FindGraph(Tile,TEXT("OSPlus_SetFont"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("FontObject"))));
        E=FontForText(G,E,TEXT("EquippedMark"),G.In(TEXT("FontObject")));
        if(Tile->WidgetTree->FindWidget(TEXT("MapName"))) E=FontForText(G,E,TEXT("MapName"),G.In(TEXT("FontObject")));
        G.End(E); if(!Check(G,Errors)) return TEXT("ERROR tile font: ")+Errors;
    }
    if(!Compile(Tile,Errors)) return TEXT("ERROR tile font compile: ")+Errors;
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_SetFonts"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("BodyFont"))));
        E=G.Guard(E,G.Valid(G.In(TEXT("HeadingFont")))); E=G.Set(E,TEXT("BodyFont"),G.In(TEXT("BodyFont")));
        TArray<UWidget*> Widgets; Picker->WidgetTree->GetAllWidgets(Widgets);
        for(auto* W:Widgets) if(Cast<UTextBlock>(W)) E=FontForText(G,E,*W->GetName(),G.In(W->GetFName()==TEXT("Title")?TEXT("HeadingFont"):TEXT("BodyFont")));
        E=FontForSearch(G,E,G.In(TEXT("BodyFont")));
        for(const TCHAR* Box:{TEXT("Characters"),TEXT("Awakenings"),TEXT("Maps")})
        {
            if(!Picker->WidgetTree->FindWidget(Box)) continue;
            auto* Loop=G.ForEach(E,G.Children(Box)); auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),Tile->GeneratedClass);
            auto* Set=G.Call(Tile->GeneratedClass,TEXT("OSPlus_SetFont"),Child); G.Link(G.In(TEXT("BodyFont")),G.Pin(Set,TEXT("FontObject")));
            G.Chain(G.Pin(Loop,TEXT("LoopBody")),Set); E=G.Pin(Loop,TEXT("Completed"));
        }
        G.End(E); if(!Check(G,Errors)) return TEXT("ERROR picker fonts: ")+Errors;
    }
    if(!Compile(Picker,Errors)||!AppendTileFont(Tile,Picker,TEXT("OSPlus_SetCharacter"),Errors)||!AppendTileFont(Tile,Picker,TEXT("OSPlus_SetAwakening"),Errors)||
        (FindGraph(Tile,TEXT("OSPlus_SetMap"))&&!AppendTileFont(Tile,Picker,TEXT("OSPlus_SetMap"),Errors))||!Compile(Tile,Errors))
        return TEXT("ERROR font extension compile: ")+Errors;
    if(!Save(Tile)||!Save(Picker)) return TEXT("ERROR font extension save failed.");
    return TEXT("ADDED typed runtime font injection; call OSPlus_SetFonts before mounting/populating the picker. Run TestPracticeUI and TestPracticeUIFonts.");
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUIFonts()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(!Picker||!Tile) return TEXT("ERROR: Practice UI font assets unavailable.");
    const bool Desktop=FindGraph(Picker,TEXT("OSPlus_Navigate"))!=nullptr;
    FString Errors; if(!Compile(Tile,Errors)||!Compile(Picker,Errors)) return TEXT("ERROR: ")+Errors;
    auto* Instance=NewObject<UUserWidget>(GetTransientPackage(),Picker->GeneratedClass);
    auto* TileInstance=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass);
    if(!Instance||!Instance->Initialize()||!TileInstance||!TileInstance->Initialize()) return TEXT("ERROR: font test widgets could not initialize.");
    auto* Body=NewObject<UFont>(); auto* Heading=NewObject<UFont>();
    auto* Call=Instance->FindFunction(TEXT("OSPlus_SetFonts")); auto* TileCall=TileInstance->FindFunction(TEXT("OSPlus_SetFont"));
    auto* BodyArg=Call?FindFProperty<FObjectPropertyBase>(Call,TEXT("BodyFont")):nullptr;
    auto* HeadingArg=Call?FindFProperty<FObjectPropertyBase>(Call,TEXT("HeadingFont")):nullptr;
    auto* TileArg=TileCall?FindFProperty<FObjectPropertyBase>(TileCall,TEXT("FontObject")):nullptr;
    if(!BodyArg||!HeadingArg||!TileArg) return TEXT("ERROR: font setter signatures unavailable.");
    TMap<FName,int32> Sizes; TArray<UWidget*> Widgets; Instance->WidgetTree->GetAllWidgets(Widgets);
    for(auto* W:Widgets) if(auto* LabelWidget=Cast<UTextBlock>(W)) Sizes.Add(W->GetFName(),LabelWidget->GetFont().Size);
    auto* Search=Cast<UEditableTextBox>(Instance->WidgetTree->FindWidget(TEXT("Search")));
    auto* Mark=Cast<UTextBlock>(TileInstance->WidgetTree->FindWidget(TEXT("EquippedMark")));
    if(!Search||!Mark) return TEXT("ERROR: font test text widgets unavailable.");
    auto* ItemName=Cast<UTextBlock>(TileInstance->WidgetTree->FindWidget(TEXT("MapName")));
    auto* ItemDescription=Cast<UTextBlock>(TileInstance->WidgetTree->FindWidget(TEXT("TileDescription")));
    if(Desktop&&(!ItemName||!ItemDescription)) return TEXT("ERROR: desktop tile font widgets unavailable.");
    const int32 SearchSize=Search->WidgetStyle.TextStyle.Font.Size; const int32 MarkSize=Mark->GetFont().Size;
    FStructOnScope Params(Call); BodyArg->SetObjectPropertyValue_InContainer(Params.GetStructMemory(),Body); HeadingArg->SetObjectPropertyValue_InContainer(Params.GetStructMemory(),Heading);
    Instance->ProcessEvent(Call,Params.GetStructMemory());
    int32 Checked=0;
    for(auto* W:Widgets) if(auto* LabelWidget=Cast<UTextBlock>(W))
    {
        const auto& FontInfo=LabelWidget->GetFont(); UObject* Expected=W->GetFName()==TEXT("Title")?Heading:Body;
        if(FontInfo.FontObject!=Expected||FontInfo.Size!=Sizes[W->GetFName()]||!FontInfo.TypefaceFontName.IsNone()) Errors+=W->GetName()+TEXT(" font or size mismatch; ");
        ++Checked;
    }
    if(Search->WidgetStyle.TextStyle.Font.FontObject!=Body||Search->WidgetStyle.TextStyle.Font.Size!=SearchSize) Errors+=TEXT("Search font or size mismatch; ");
    FStructOnScope TileParams(TileCall); TileArg->SetObjectPropertyValue_InContainer(TileParams.GetStructMemory(),Body); TileInstance->ProcessEvent(TileCall,TileParams.GetStructMemory());
    if(Mark->GetFont().FontObject!=Body||Mark->GetFont().Size!=MarkSize) Errors+=TEXT("Tile font or size mismatch; ");
    if(Desktop&&(ItemName->GetFont().FontObject!=Body||ItemName->GetFont().Size!=11||Mark->GetFont().Size!=8||
        ItemDescription->GetFont().FontObject!=Body||ItemDescription->GetFont().Size!=12)) Errors+=TEXT("Desktop name, marker or description font mismatch; ");
    auto* Held=FindFProperty<FObjectPropertyBase>(Instance->GetClass(),TEXT("BodyFont"));
    if(!Held||Held->GetObjectPropertyValue_InContainer(Instance)!=Body) Errors+=TEXT("Body font lifetime reference missing; ");
    if(!EditorFree(Picker)||!EditorFree(Tile)) Errors+=TEXT("editor runtime reference found; ");
    if(!Errors.IsEmpty()) return TEXT("ERROR font controls: ")+Errors;
    return FString::Printf(TEXT("PASS runtime font injection on %d labels, search and tile; font objects held; authored sizes preserved; no editor runtime calls. Real game font appearance still requires runtime validation."),Checked);
}

namespace PracticeUI
{
bool Targets(UK2Node_CallFunction* Call,const TCHAR* Variable)
{
    auto* Self=Call?Call->FindPin(UEdGraphSchema_K2::PN_Self):nullptr;
    auto* Get=Self&&Self->LinkedTo.Num()==1?Cast<UK2Node_VariableGet>(Self->LinkedTo[0]->GetOwningNode()):nullptr;
    return Get&&Get->VariableReference.GetMemberName()==Variable;
}
UK2Node_CallFunction* OneCall(UBlueprint* BP,const TCHAR* Function,const TCHAR* Called,const TCHAR* Target=nullptr)
{
    auto* FG=FindGraph(BP,Function); UK2Node_CallFunction* Found=nullptr;
    if(!FG) return nullptr;
    for(auto& N:FG->Nodes) if(auto* C=Cast<UK2Node_CallFunction>(N.Get()))
        if(C->FunctionReference.GetMemberName()==Called&&(!Target||Targets(C,Target)))
        { if(Found) return nullptr; Found=C; }
    return Found;
}
UEdGraphPin* EntryThen(UBlueprint* BP,const TCHAR* Function)
{
    auto* FG=FindGraph(BP,Function); if(!FG) return nullptr;
    for(auto& N:FG->Nodes) if(auto* E=Cast<UK2Node_FunctionEntry>(N.Get())) return E->FindPin(UEdGraphSchema_K2::PN_Then);
    return nullptr;
}
bool Serial(UK2Node_CallFunction* C)
{ return C&&C->GetExecPin()&&C->GetExecPin()->LinkedTo.Num()==1&&C->GetThenPin()&&C->GetThenPin()->LinkedTo.Num()==1; }
bool GameInputShape(UK2Node_CallFunction* Mode)
{
    if(!Serial(Mode)) return false;
    auto* PC=Mode->FindPin(TEXT("PlayerController"));
    auto* Get=PC&&PC->LinkedTo.Num()==1?Cast<UK2Node_VariableGet>(PC->LinkedTo[0]->GetOwningNode()):nullptr;
    auto* Cursor=Cast<UK2Node_VariableSet>(Mode->GetExecPin()->LinkedTo[0]->GetOwningNode());
    auto* Focus=Cast<UK2Node_CallFunction>(Mode->GetThenPin()->LinkedTo[0]->GetOwningNode());
    return Get&&Get->VariableReference.GetMemberName()==TEXT("SessionPC")&&Cursor&&Cursor->VariableReference.GetMemberName()==TEXT("bShowMouseCursor")&&
        Focus&&Focus->FunctionReference.GetMemberName()==TEXT("SetFocusToGameViewport");
}
bool NewGameInputParameters(UK2Node_CallFunction* Mode)
{
    if(!GameInputShape(Mode)||Mode->FunctionReference.GetMemberName()!=TEXT("SetInputMode_GameAndUIEx")) return false;
    auto* Focus=Mode->FindPin(TEXT("InWidgetToFocus")); auto* Lock=Mode->FindPin(TEXT("InMouseLockMode"));
    auto* Hide=Mode->FindPin(TEXT("bHideCursorDuringCapture")); auto* Flush=Mode->FindPin(TEXT("bFlushInput"));
    // The desktop seed always flushes. In the final overlay only a modal
    // handoff should clear held movement and ability keys.
    auto* Policy=Flush&&Flush->LinkedTo.Num()==1?Cast<UK2Node_CallFunction>(Flush->LinkedTo[0]->GetOwningNode()):nullptr;
    const bool FlushOnClose=Policy?Policy->FunctionReference.GetMemberName()==TEXT("OSPlus_ModalInput"):
        Flush&&Flush->LinkedTo.IsEmpty()&&Flush->DefaultValue==TEXT("true");
    return Focus&&Focus->LinkedTo.IsEmpty()&&!Focus->DefaultObject&&Lock&&Lock->LinkedTo.IsEmpty()&&Lock->DefaultValue==TEXT("LockAlways")&&
        Hide&&Hide->LinkedTo.IsEmpty()&&Hide->DefaultValue==TEXT("false")&&FlushOnClose;
}
void InspectionTree(UWidgetBlueprint* Picker)
{
    // The hint shares the picker hierarchy. Hidden content retains 72px so a
    // hover never moves its own input target. See the release-link learning.
    auto* T=Picker->WidgetTree.Get(); auto* Body=CastChecked<UVerticalBox>(T->FindWidget(TEXT("PickerBody")));
    auto* Size=Widget<USizeBox>(T,TEXT("InspectionSize")); Size->SetHeightOverride(72); Size->SetVisibility(ESlateVisibility::HitTestInvisible);
    Size->SetClipping(EWidgetClipping::ClipToBoundsAlways); Body->AddChildToVerticalBox(Size);
    auto* Details=Widget<UVerticalBox>(T,TEXT("InspectionBody")); Details->SetVisibility(ESlateVisibility::Hidden); Size->AddChild(Details);
    auto* NameLabel=Label(T,TEXT("InspectionName"),TEXT(""),14); NameLabel->SetColorAndOpacity(FLinearColor(.80f,.97f,.94f));
    NameLabel->SetVisibility(ESlateVisibility::HitTestInvisible); Details->AddChildToVerticalBox(NameLabel)->SetPadding(FMargin(0,2,0,3));
    auto* Description=Label(T,TEXT("InspectionDescription"),TEXT(""),12); Description->SetAutoWrapText(true);
    Description->SetColorAndOpacity(FLinearColor(.72f,.80f,.87f)); Description->SetVisibility(ESlateVisibility::HitTestInvisible);
    Details->AddChildToVerticalBox(Description);
}
bool BuildInspection(UWidgetBlueprint* Picker,UWidgetBlueprint* Tile,FString& Errors)
{
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_ClearInspection"))); auto* E=G.Set(G.Start(),TEXT("HoveredTile"));
        for(const TCHAR* N:{TEXT("InspectionName"),TEXT("InspectionDescription")}) E=G.Chain(E,G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.Get(N)));
        G.End(G.Visible(E,G.Get(TEXT("InspectionBody")),TEXT("Hidden"))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_InspectItem"))); auto* Hover=G.Branch(G.Start(),G.In(TEXT("Hovered")));
        auto* Same=G.Guard(Hover->GetElsePin(),G.Binary(TEXT("EqualEqual_ObjectObject"),G.In(TEXT("Source")),G.Get(TEXT("HoveredTile"))));
        G.End(G.Chain(Same,G.Own(TEXT("OSPlus_ClearInspection"))));
        auto* E=G.Guard(Hover->GetThenPin(),G.Valid(G.In(TEXT("Source")))); E=G.Guard(E,G.Get(TEXT("IsOpen")));
        E=G.Guard(E,G.Get(TEXT("CanOpen"))); E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingBusy"))));
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_ByteByte"),G.In(TEXT("Kind")),G.Get(TEXT("ActiveKind"))));
        auto* Parent=G.Call(UWidget::StaticClass(),TEXT("GetParent"),G.In(TEXT("Source")))->GetReturnValuePin();
        auto* Character=G.Binary(TEXT("BooleanAND"),G.IsKind(G.In(TEXT("Kind")),1),G.Get(TEXT("CanChooseCharacter")));
        Character=G.Binary(TEXT("BooleanAND"),Character,G.Binary(TEXT("EqualEqual_ObjectObject"),Parent,G.Get(TEXT("Characters"))));
        auto* Awakening=G.Binary(TEXT("BooleanAND"),G.IsKind(G.In(TEXT("Kind")),2),G.Get(TEXT("CanChooseAwakening")));
        Awakening=G.Binary(TEXT("BooleanAND"),Awakening,G.Binary(TEXT("EqualEqual_ObjectObject"),Parent,G.Get(TEXT("Awakenings"))));
        E=G.Guard(E,G.Binary(TEXT("BooleanOR"),Character,Awakening)); E=G.Set(E,TEXT("HoveredTile"),G.In(TEXT("Source")));
        E=G.SetText(E,TEXT("InspectionName"),G.In(TEXT("Name"))); E=G.SetText(E,TEXT("InspectionDescription"),G.In(TEXT("Description")));
        G.End(G.Visible(E,G.Get(TEXT("InspectionBody")),TEXT("HitTestInvisible"))); if(!Check(G,Errors)) return false;
    }
    if(!Compile(Picker,Errors)) return false;
    {
        Graph G(Tile,FindGraph(Tile,TEXT("OSPlus_SetHovered"))); auto* Parent=G.CastTo(G.Get(TEXT("ParentPicker")),Picker->GeneratedClass);
        auto* E=G.Guard(G.Start(),G.Valid(Parent)); auto* Call=G.Call(Picker->GeneratedClass,TEXT("OSPlus_InspectItem"),Parent);
        G.Link(G.Self,G.Pin(Call,TEXT("Source"))); G.Link(G.In(TEXT("Value")),G.Pin(Call,TEXT("Hovered")));
        G.Link(G.Get(TEXT("ItemKind")),G.Pin(Call,TEXT("Kind"))); G.Link(G.Get(TEXT("DisplayName")),G.Pin(Call,TEXT("Name")));
        G.Link(G.Get(TEXT("ItemDescription")),G.Pin(Call,TEXT("Description"))); G.End(G.Chain(E,Call)); if(!Check(G,Errors)) return false;
    }
    Graph G(Tile,Events(Tile));
    for(const TCHAR* N:{TEXT("OnHovered"),TEXT("OnUnhovered")})
    {
        auto* Event=Bound(G,TEXT("TileButton"),N); auto* Call=G.Own(TEXT("OSPlus_SetHovered")); G.Lit(Call,TEXT("Value"),FString(N)==TEXT("OnHovered")?TEXT("true"):TEXT("false"));
        G.Chain(G.Pin(Event,UEdGraphSchema_K2::PN_Then),Call);
    }
    return Check(G,Errors);
}
bool PrependClear(UWidgetBlueprint* Picker,const TCHAR* Function,FString& Errors)
{
    auto* Start=EntryThen(Picker,Function);
    if(!Start||Start->LinkedTo.Num()!=1) { Errors+=FString(Function)+TEXT(" clear entry changed; "); return false; }
    auto* Next=Start->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,Function));
    auto* Clear=G.Own(TEXT("OSPlus_ClearInspection")); if(!Check(G,Errors)) return false;
    Start->BreakLinkTo(Next); G.Link(Start,Clear->GetExecPin()); G.Link(Clear->GetThenPin(),Next); return Check(G,Errors);
}
bool ClearWhenDisabled(UWidgetBlueprint* Picker,const TCHAR* Function,FString& Errors)
{
    auto* Enabled=OneCall(Picker,Function,TEXT("SetIsEnabled"),TEXT("Catalogs")); auto* Allowed=Enabled?Enabled->FindPin(TEXT("bInIsEnabled")):nullptr;
    if(!Serial(Enabled)||!Allowed||(FString(Function)==TEXT("OSPlus_SetAvailability")?Allowed->LinkedTo.Num()!=1:(!Allowed->LinkedTo.IsEmpty()||Allowed->DefaultValue!=TEXT("false"))))
    { Errors+=FString(Function)+TEXT(" catalog disable seam changed; "); return false; }
    auto* Then=Enabled->GetThenPin(); auto* Next=Then->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,Function));
    auto* Clear=G.Own(TEXT("OSPlus_ClearInspection"));
    if(!Check(G,Errors)) return false;
    Then->BreakLinkTo(Next);
    if(Allowed->LinkedTo.Num()==1)
    {
        auto* B=G.Branch(Then,Allowed->LinkedTo[0]); G.Link(B->GetThenPin(),Next);
        G.Link(B->GetElsePin(),Clear->GetExecPin()); G.Link(Clear->GetThenPin(),Next);
    }
    else { G.Link(Then,Clear->GetExecPin()); G.Link(Clear->GetThenPin(),Next); }
    return Check(G,Errors);
}
bool UpgradeInteraction(UWidgetBlueprint* Picker,UWidgetBlueprint* Tile,FString& Errors)
{
    // Preflight every existing seam before adding nodes/widgets. A different
    // authored shape requires review, never a wholesale replacement of graphs.
    auto Fail=[&](const TCHAR* Why) { Errors+=Why; return false; };
    if(!Picker||!Tile||Picker->ParentClass!=UUserWidget::StaticClass()||Tile->ParentClass!=UUserWidget::StaticClass()) return Fail(TEXT("stock widgets unavailable; "));
    if(FindGraph(Picker,TEXT("OSPlus_InspectItem"))||FindGraph(Picker,TEXT("OSPlus_ClearInspection"))||FindGraph(Tile,TEXT("OSPlus_SetHovered")))
        return Fail(TEXT("inspection functions already/partially present; run the interaction controls before changing them; "));
    const TCHAR* NewWidgets[]={TEXT("InspectionSize"),TEXT("InspectionBody"),TEXT("InspectionName"),TEXT("InspectionDescription")};
    for(const TCHAR* N:NewWidgets) if(Picker->WidgetTree->FindWidget(N)) return Fail(TEXT("partial inspection tree already present; "));
    if(FindFProperty<FProperty>(Picker->GeneratedClass,TEXT("HoveredTile"))||FindFProperty<FProperty>(Tile->GeneratedClass,TEXT("ItemDescription"))) return Fail(TEXT("partial inspection fields present; "));
    auto* Body=Cast<UVerticalBox>(Picker->WidgetTree->FindWidget(TEXT("PickerBody")));
    auto* CloseButton=Cast<UButton>(Picker->WidgetTree->FindWidget(TEXT("CloseButton")));
    if(!Body||!CloseButton||Body->GetChildrenCount()!=3||Body->GetChildAt(2)->GetFName()!=TEXT("GridMaximum")) return Fail(TEXT("picker body/close control shape unexpected; "));
    for(const TCHAR* Fn:{TEXT("OSPlus_Close"),TEXT("OSPlus_BeginCatalog"),TEXT("OSPlus_RefreshFilters")})
    { auto* E=EntryThen(Picker,Fn); if(!E||E->LinkedTo.Num()!=1) return Fail(TEXT("inspection clear entry shape unexpected; ")); }
    for(const TCHAR* Fn:{TEXT("OSPlus_SetAvailability"),TEXT("OSPlus_RequestItem")})
    {
        auto* C=OneCall(Picker,Fn,TEXT("SetIsEnabled"),TEXT("Catalogs")); auto* V=C?C->FindPin(TEXT("bInIsEnabled")):nullptr;
        if(!Serial(C)||!V||(FString(Fn)==TEXT("OSPlus_SetAvailability")?V->LinkedTo.Num()!=1:(!V->LinkedTo.IsEmpty()||V->DefaultValue!=TEXT("false")))) return Fail(TEXT("catalog disable seam unexpected; "));
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_SetCharacter"),TEXT("OSPlus_SetAwakening")})
        if(!Serial(OneCall(Tile,Fn,TEXT("SetToolTipText"),TEXT("TileButton")))) return Fail(TEXT("tile tooltip seam unexpected; "));
    TArray<UEdGraph*> TileGraphs; Tile->GetAllGraphs(TileGraphs);
    for(auto* FG:TileGraphs) for(auto& N:FG->Nodes) if(auto* Event=Cast<UK2Node_ComponentBoundEvent>(N.Get()))
        if(Event->ComponentPropertyName==TEXT("TileButton")&&(Event->DelegatePropertyName==TEXT("OnHovered")||Event->DelegatePropertyName==TEXT("OnUnhovered"))) return Fail(TEXT("tile hover events already present; "));
    auto* OldMode=OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameOnly"));
    auto* NewMode=OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameAndUIEx"));
    if(OldMode?(NewMode||!GameInputShape(OldMode)):!NewGameInputParameters(NewMode)) return Fail(TEXT("close input seam unexpected; "));
    UK2Node_VariableSet* FontStore=nullptr;
    if(auto* Fonts=FindGraph(Picker,TEXT("OSPlus_SetFonts")))
    {
        for(auto& N:Fonts->Nodes) if(auto* Set=Cast<UK2Node_VariableSet>(N.Get())) if(Set->VariableReference.GetMemberName()==TEXT("BodyFont"))
        { if(FontStore) return Fail(TEXT("multiple body font stores; ")); FontStore=Set; }
        if(!FontStore||!FontStore->GetThenPin()||FontStore->GetThenPin()->LinkedTo.Num()!=1) return Fail(TEXT("runtime body font seam unexpected; "));
    }
    InspectionTree(Picker); CloseButton->SetToolTipText(FText::GetEmpty());
    State(Picker,TEXT("HoveredTile"),Obj(UUserWidget::StaticClass())); State(Tile,TEXT("ItemDescription"),Text());
    Declare(Picker,TEXT("OSPlus_ClearInspection"),{});
    Declare(Picker,TEXT("OSPlus_InspectItem"),{{TEXT("Source"),Obj(UUserWidget::StaticClass())},{TEXT("Hovered"),Bool()},
        {TEXT("Kind"),Byte()},{TEXT("Name"),Text()},{TEXT("Description"),Text()}});
    Declare(Tile,TEXT("OSPlus_SetHovered"),{{TEXT("Value"),Bool()}});
    if(!Compile(Picker,Errors)||!Compile(Tile,Errors)||!BuildInspection(Picker,Tile,Errors)) return false;
    for(const TCHAR* Fn:{TEXT("OSPlus_SetCharacter"),TEXT("OSPlus_SetAwakening")})
    {
        auto* Tooltip=OneCall(Tile,Fn,TEXT("SetToolTipText"),TEXT("TileButton"));
        if(!Serial(Tooltip)) return Fail(TEXT("tile tooltip seam changed during compile; "));
        auto* Previous=Tooltip->GetExecPin()->LinkedTo[0]; auto* Next=Tooltip->GetThenPin()->LinkedTo[0];
        Graph G(Tile,FindGraph(Tile,Fn)); auto* Set=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("ItemDescription"),Tile->SkeletonGeneratedClass);
        if(FString(Fn)==TEXT("OSPlus_SetAwakening")) G.Link(G.Get(TEXT("TrainingShortDescription"),UPMTrainingData::StaticClass(),G.In(TEXT("Data"))),G.Pin(Set,TEXT("ItemDescription")));
        if(!Check(G,Errors)) return false;
        Tooltip->BreakAllNodeLinks(); G.G->RemoveNode(Tooltip); G.Link(Previous,Set->GetExecPin()); G.Link(Set->GetThenPin(),Next);
        if(!Check(G,Errors)) return false;
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_Close"),TEXT("OSPlus_BeginCatalog"),TEXT("OSPlus_RefreshFilters")}) if(!PrependClear(Picker,Fn,Errors)) return false;
    for(const TCHAR* Fn:{TEXT("OSPlus_SetAvailability"),TEXT("OSPlus_RequestItem")}) if(!ClearWhenDisabled(Picker,Fn,Errors)) return false;
    if(OldMode)
    {
        OldMode=OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameOnly"));
        if(!GameInputShape(OldMode)) return Fail(TEXT("close input seam changed during compile; "));
        auto* Previous=OldMode->GetExecPin()->LinkedTo[0]; auto* Next=OldMode->GetThenPin()->LinkedTo[0]; auto* PC=OldMode->FindPin(TEXT("PlayerController"))->LinkedTo[0];
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_Close"))); auto* Mode=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("SetInputMode_GameAndUIEx"));
        G.Link(PC,G.Pin(Mode,TEXT("PlayerController"))); G.Lit(Mode,TEXT("InMouseLockMode"),TEXT("LockAlways"));
        G.Lit(Mode,TEXT("bHideCursorDuringCapture"),TEXT("false")); G.Lit(Mode,TEXT("bFlushInput"),TEXT("true")); if(!Check(G,Errors)) return false;
        OldMode->BreakAllNodeLinks(); G.G->RemoveNode(OldMode); G.Link(Previous,Mode->GetExecPin()); G.Link(Mode->GetThenPin(),Next); if(!Check(G,Errors)) return false;
    }
    if(FontStore)
    {
        FontStore=nullptr;
        auto* Fonts=FindGraph(Picker,TEXT("OSPlus_SetFonts"));
        if(!Fonts) return Fail(TEXT("font graph changed during compile; "));
        for(auto& N:Fonts->Nodes) if(auto* Set=Cast<UK2Node_VariableSet>(N.Get())) if(Set->VariableReference.GetMemberName()==TEXT("BodyFont"))
        { if(FontStore) return Fail(TEXT("multiple body font stores after compile; ")); FontStore=Set; }
        if(!FontStore||!FontStore->GetThenPin()||FontStore->GetThenPin()->LinkedTo.Num()!=1) return Fail(TEXT("body font seam changed during compile; "));
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_SetFonts"))); auto* Then=FontStore->GetThenPin(); auto* Next=Then->LinkedTo[0];
        Then->BreakLinkTo(Next); auto* E=FontForText(G,Then,TEXT("InspectionName"),G.In(TEXT("BodyFont")));
        E=FontForText(G,E,TEXT("InspectionDescription"),G.In(TEXT("BodyFont"))); G.Link(E,Next); if(!Check(G,Errors)) return false;
    }
    return Compile(Tile,Errors)&&Compile(Picker,Errors);
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePracticeUIInteraction()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(Picker&&Tile&&FindGraph(Picker,TEXT("OSPlus_InspectItem"))&&FindGraph(Picker,TEXT("OSPlus_ClearInspection"))&&FindGraph(Tile,TEXT("OSPlus_SetHovered")))
    {
        const FString Controls=TestPracticeUIInteraction();
        return Controls.StartsWith(TEXT("PASS"))?TEXT("UNCHANGED: inline inspection and close input handoff already pass. ")+Controls:TEXT("ERROR: partial/changed existing extension. ")+Controls;
    }
    FString Errors; if(!UpgradeInteraction(Picker,Tile,Errors)) return TEXT("ERROR interaction extension: ")+Errors;
    const FString Controls=TestPracticeUIInteraction(); if(!Controls.StartsWith(TEXT("PASS"))) return TEXT("ERROR: extension not saved. ")+Controls;
    if(!Save(Tile)||!Save(Picker)) return TEXT("ERROR: interaction extension save failed.");
    return TEXT("UPGRADED saved picker/tile with inline inspection and cursor-compatible close input. ")+Controls;
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUIInteraction()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(!Picker||!Tile) return TEXT("ERROR: interaction assets missing.");
    const bool Desktop=FindGraph(Picker,TEXT("OSPlus_Navigate"))!=nullptr;
    FString Errors; if(!Compile(Tile,Errors)||!Compile(Picker,Errors)) return TEXT("ERROR: ")+Errors;
    TArray<FString> Passed;
    auto Require=[&](bool OK,const TCHAR* Label) { if(OK) Passed.Add(Label); else Errors+=FString(Label)+TEXT(" failed; "); };
    Require(!HasCall(Picker,TEXT("SetInputMode_GameOnly"))&&NewGameInputParameters(OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameAndUIEx"))),TEXT("close keeps cursor/viewport chain with visible-cursor game input"));
    Require(!HasCall(Tile,TEXT("SetToolTipText")),TEXT("tile never creates a floating tooltip"));
    const auto* Close=Cast<UButton>(Picker->WidgetTree->FindWidget(TEXT("CloseButton")));
    Require(Close&&Close->ToolTipText.IsEmpty(),TEXT("close button has no floating tooltip"));
    Require(EditorFree(Picker)&&EditorFree(Tile),TEXT("interaction uses stock runtime nodes only"));
    for(const TCHAR* Fn:{TEXT("OSPlus_SetCharacter"),TEXT("OSPlus_SetAwakening")})
    {
        auto* Icon=OneCall(Tile,Fn,TEXT("SetBrushFromSoftTexture"),TEXT("Icon")); auto* Match=Icon?Icon->FindPin(TEXT("bMatchSize")):nullptr;
        Require(Match&&Match->DefaultValue==TEXT("true"),FString(Fn)==TEXT("OSPlus_SetCharacter")?TEXT("character native icon dimensions preserved"):TEXT("awakening native icon dimensions preserved"));
    }
    auto* P=NewObject<UUserWidget>(GetTransientPackage(),Picker->GeneratedClass);
    auto* A=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass); auto* B=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass);
    if(!P||!A||!B||!P->Initialize()||!A->Initialize()||!B->Initialize()) return TEXT("ERROR: interaction fixture initialization failed.");
    auto* Size=Cast<USizeBox>(P->WidgetTree->FindWidget(TEXT("InspectionSize")));
    auto* Body=Cast<UVerticalBox>(P->WidgetTree->FindWidget(TEXT("InspectionBody")));
    auto* NameLabel=Cast<UTextBlock>(P->WidgetTree->FindWidget(TEXT("InspectionName")));
    auto* Description=Cast<UTextBlock>(P->WidgetTree->FindWidget(TEXT("InspectionDescription")));
    auto* Awakenings=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Awakenings")));
    auto* Characters=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Characters")));
    auto* AButton=Cast<UButton>(A->WidgetTree->FindWidget(TEXT("TileButton"))); auto* BButton=Cast<UButton>(B->WidgetTree->FindWidget(TEXT("TileButton")));
    auto* Owner=FindFProperty<FObjectPropertyBase>(P->GetClass(),TEXT("HoveredTile"));
    auto* ActiveKind=FindFProperty<FByteProperty>(P->GetClass(),TEXT("ActiveKind"));
    auto* Open=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("IsOpen")); auto* CanOpen=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanOpen"));
    auto* CanCharacter=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanChooseCharacter")); auto* CanAwakening=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanChooseAwakening"));
    auto* Busy=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("PendingBusy"));
    if(!Size||!Body||!NameLabel||!Description||!Awakenings||!Characters||!AButton||!BButton||!Owner||!ActiveKind||!Open||!CanOpen||!CanCharacter||!CanAwakening||!Busy)
        return TEXT("ERROR: inspection widgets/fields unavailable.");
    Require(Size->GetHeightOverride()==(Desktop?38:72)&&Size->GetClipping()==EWidgetClipping::ClipToBoundsAlways&&Size->GetVisibility()==ESlateVisibility::HitTestInvisible&&
        Size->GetParent()&&Size->GetParent()->GetFName()==TEXT("PickerBody")&&Body->GetVisibility()==ESlateVisibility::Hidden,TEXT("bounded reserved in-picker inspection row"));
    auto Call=[&](UObject* Target,const TCHAR* Function,TFunctionRef<void(UFunction*,uint8*)> Fill)
    {
        auto* Fn=Target->FindFunction(Function); if(!Fn) { Errors+=FString(Function)+TEXT(" missing; "); return false; }
        FStructOnScope Params(Fn); Fill(Fn,Params.GetStructMemory()); Target->ProcessEvent(Fn,Params.GetStructMemory()); return true;
    };
    auto Empty=[](UFunction*,uint8*) {};
    auto BoolArg=[&](UFunction* Fn,uint8* Params,const TCHAR* Field,bool Value)
    { auto* Prop=FindFProperty<FBoolProperty>(Fn,Field); if(Prop) Prop->SetPropertyValue_InContainer(Params,Value); else Errors+=FString(Field)+TEXT(" bool signature missing; "); };
    auto KindArg=[&](UFunction* Fn,uint8* Params,uint8 Value)
    { auto* Prop=FindFProperty<FByteProperty>(Fn,TEXT("Kind")); if(Prop) Prop->SetPropertyValue_InContainer(Params,Value); else Errors+=TEXT("Kind signature missing; "); };
    auto Ready=[&](uint8 Kind=2)
    {
        Open->SetPropertyValue_InContainer(P,true); CanOpen->SetPropertyValue_InContainer(P,true);
        CanCharacter->SetPropertyValue_InContainer(P,true); CanAwakening->SetPropertyValue_InContainer(P,true);
        Busy->SetPropertyValue_InContainer(P,false); ActiveKind->SetPropertyValue_InContainer(P,Kind);
    };
    auto Cleared=[&]() { return Owner->GetObjectPropertyValue_InContainer(P)==nullptr&&Body->GetVisibility()==ESlateVisibility::Hidden&&NameLabel->GetText().IsEmpty()&&Description->GetText().IsEmpty(); };
    auto* Training=NewObject<UPMTrainingData>(); Training->InGameName=FText::FromString(TEXT("Big Fish"));
    Training->TrainingShortDescription=FText::FromString(TEXT("Gain size and maximum stagger."));
    auto Setup=[&](UUserWidget* Target,const TCHAR* Fn,UPMEntitlementBaseData* Data)
    {
        return Call(Target,Fn,[&](UFunction* Function,uint8* Params)
        {
            auto* Parent=FindFProperty<FObjectPropertyBase>(Function,TEXT("Parent")); auto* Native=FindFProperty<FObjectPropertyBase>(Function,TEXT("Data"));
            if(!Parent||!Native) { Errors+=TEXT("native item setup signature missing; "); return; }
            Parent->SetObjectPropertyValue_InContainer(Params,P); Native->SetObjectPropertyValue_InContainer(Params,Data);
        });
    };
    Setup(A,TEXT("OSPlus_SetAwakening"),Training); Setup(B,TEXT("OSPlus_SetAwakening"),Training);
    Awakenings->AddChildToWrapBox(A); Awakenings->AddChildToWrapBox(B); Ready();
    AButton->OnHovered.Broadcast();
    Require(Owner->GetObjectPropertyValue_InContainer(P)==A&&NameLabel->GetText().EqualTo(Training->InGameName)&&Description->GetText().EqualTo(Training->TrainingShortDescription)&&
        Body->GetVisibility()==ESlateVisibility::HitTestInvisible,TEXT("bound hover shows native item name and description"));
    BButton->OnHovered.Broadcast(); AButton->OnUnhovered.Broadcast();
    Require(Owner->GetObjectPropertyValue_InContainer(P)==B,TEXT("old unhover cannot clear the new owner"));
    BButton->OnUnhovered.Broadcast(); Require(Cleared(),TEXT("current owner unhover clears text and held tile"));
    AButton->OnHovered.Broadcast();
    auto Availability=[&](bool Allowed)
    { Call(P,TEXT("OSPlus_SetAvailability"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("CanOpen"),true); BoolArg(Fn,Params,TEXT("CanChooseCharacter"),true); BoolArg(Fn,Params,TEXT("CanChooseAwakening"),Allowed); }); };
    Availability(true); Require(Owner->GetObjectPropertyValue_InContainer(P)==A,TEXT("unchanged availability retains hover"));
    Availability(false); Require(Cleared(),TEXT("disabled catalog clears hover"));
    Ready(); AButton->OnHovered.Broadcast();
    Call(P,TEXT("OSPlus_RequestItem"),[&](UFunction* Fn,uint8* Params) { KindArg(Fn,Params,2); BoolArg(Fn,Params,TEXT("Equipped"),true); });
    Require(Busy->GetPropertyValue_InContainer(P)&&Cleared(),TEXT("selection pending clears inspection"));
    AButton->OnHovered.Broadcast(); Require(Cleared(),TEXT("pending blocks a late hover"));
    Ready(); AButton->OnHovered.Broadcast(); Call(P,TEXT("OSPlus_RefreshFilters"),Empty); Require(Cleared(),TEXT("filter refresh clears inspection"));
    Ready(); AButton->OnHovered.Broadcast();
    Call(P,TEXT("OSPlus_Close"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("RestoreGameplay"),false); });
    Require(Cleared()&&!Open->GetPropertyValue_InContainer(P),TEXT("abandon close clears inspection without input restoration"));
    AButton->OnHovered.Broadcast(); Require(Cleared(),TEXT("closed picker rejects late hover"));
    Ready(); AButton->OnHovered.Broadcast();
    Call(P,TEXT("OSPlus_Close"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("RestoreGameplay"),true); });
    Require(Cleared()&&!Open->GetPropertyValue_InContainer(P),TEXT("normal close clears inspection before null-controller guard"));
    Ready(); AButton->OnHovered.Broadcast();
    Call(P,TEXT("OSPlus_BeginCatalog"),[&](UFunction* Fn,uint8* Params) { KindArg(Fn,Params,2); });
    Require(Cleared()&&Awakenings->GetChildrenCount()==0,TEXT("catalog rebuild clears owner before removing tiles"));
    AButton->OnHovered.Broadcast(); Require(Cleared(),TEXT("detached tile cannot reopen inspection"));
    auto* Character=NewObject<UPMCharacterData>(); Character->InGameName=FText::FromString(TEXT("Juliette"));
    Setup(A,TEXT("OSPlus_SetCharacter"),Character); Characters->AddChildToWrapBox(A); Ready(1); AButton->OnHovered.Broadcast();
    Require(Owner->GetObjectPropertyValue_InContainer(P)==A&&NameLabel->GetText().EqualTo(Character->InGameName)&&Description->GetText().IsEmpty(),TEXT("character hover clears reused awakening description"));
    ActiveKind->SetPropertyValue_InContainer(P,3); Call(P,TEXT("OSPlus_RefreshFilters"),Empty); AButton->OnHovered.Broadcast();
    Require(Cleared(),TEXT("category change clears and rejects stale tile hover"));
    Require(AButton->ToolTipText.IsEmpty()&&BButton->ToolTipText.IsEmpty(),TEXT("native data setup leaves stock tooltips empty"));
    if(!Errors.IsEmpty()) return TEXT("ERROR interaction controls: ")+Errors;
    return FString::Printf(TEXT("PASS %d interaction controls: %s. These transient fixtures have no PlayerController; actual close clicks and visual fit still need the game."),Passed.Num(),*FString::Join(Passed,TEXT(", ")));
}

namespace PracticeUI
{
// Map is kind 4. Kind 3 remains Shortcuts in existing saved assets and Lua.
// This extension edits inspected seams, never rebuilds the r5 input graphs.
UK2Node_VariableSet* OneSet(UBlueprint* BP,const TCHAR* Function,const TCHAR* Variable)
{
    auto* FG=FindGraph(BP,Function); UK2Node_VariableSet* Found=nullptr;
    if(!FG) return nullptr;
    for(auto& N:FG->Nodes) if(auto* S=Cast<UK2Node_VariableSet>(N.Get()))
        if(S->VariableReference.GetMemberName()==Variable) { if(Found) return nullptr; Found=S; }
    return Found;
}
UEdGraphPin* GuardConditionBefore(UBlueprint* BP,const TCHAR* Function,const TCHAR* Variable)
{
    auto* S=OneSet(BP,Function,Variable); auto* Exec=S?S->GetExecPin():nullptr;
    auto* Branch=Exec&&Exec->LinkedTo.Num()==1?Cast<UK2Node_IfThenElse>(Exec->LinkedTo[0]->GetOwningNode()):nullptr;
    return Branch&&Exec->LinkedTo[0]==Branch->GetThenPin()?Branch->GetConditionPin():nullptr;
}
UEdGraphPin* SingleReturn(UBlueprint* BP,const TCHAR* Function)
{
    auto* FG=FindGraph(BP,Function); UEdGraphPin* Found=nullptr;
    if(!FG) return nullptr;
    for(auto& N:FG->Nodes) if(auto* R=Cast<UK2Node_FunctionResult>(N.Get()))
    { if(Found) return nullptr; Found=R->FindPin(UEdGraphSchema_K2::PN_Execute); }
    return Found;
}
bool MapSeamError(FString& Errors,const TCHAR* What)
{ Errors+=FString(What)+TEXT(" map extension seam unexpected; "); return false; }
bool InsertOwnAfter(UWidgetBlueprint* BP,const TCHAR* Function,UK2Node_CallFunction* Previous,const TCHAR* Called,FString& Errors)
{
    auto* Then=Previous?Previous->GetThenPin():nullptr;
    if(!Then||Then->LinkedTo.Num()!=1) return MapSeamError(Errors,Function);
    auto* Next=Then->LinkedTo[0]; Graph G(BP,FindGraph(BP,Function)); auto* Call=G.Own(Called);
    if(!Call->GetExecPin()||!Call->GetThenPin()||!Check(G,Errors)) return false;
    Then->BreakLinkTo(Next); G.Link(Then,Call->GetExecPin()); G.Link(Call->GetThenPin(),Next); return Check(G,Errors);
}
bool ExpandCondition(Graph& G,UEdGraphPin* Input,UEdGraphPin* Additional,FString& Errors)
{
    if(!Input||Input->LinkedTo.Num()!=1) return MapSeamError(Errors,*G.G->GetName());
    auto* Original=Input->LinkedTo[0]; const auto Destinations=Original->LinkedTo;
    // Capture consumers before adding OR's own input. SetAvailability's
    // inspection-clear branch shares this predicate and must change with it.
    auto* Combined=G.Binary(TEXT("BooleanOR"),Original,Additional);
    if(!Combined||!Check(G,Errors)) return false;
    for(auto* Destination:Destinations) { Original->BreakLinkTo(Destination); G.Link(Combined,Destination); }
    return Check(G,Errors);
}
UEdGraphPin* MapAllowed(Graph& G,UEdGraphPin* Kind)
{ return G.Binary(TEXT("BooleanAND"),G.IsKind(Kind,4),G.Get(TEXT("CanChooseMap"))); }
UEdGraphPin* TileDimension(Graph& G,UEdGraphPin* E,const TCHAR* WidgetName,const TCHAR* Setter,float MapValue,float OtherValue,UEdGraphPin* IsMap)
{
    auto* Select=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectFloat"));
    G.Lit(Select,TEXT("A"),*FString::SanitizeFloat(MapValue)); G.Lit(Select,TEXT("B"),*FString::SanitizeFloat(OtherValue));
    G.Link(IsMap,G.Pin(Select,TEXT("bPickA")));
    auto* Set=G.Call(USizeBox::StaticClass(),Setter,G.Get(WidgetName));
    G.Link(Select->GetReturnValuePin(),G.Pin(Set,FName(*(FString(TEXT("In"))+FString(Setter).RightChop(3)))));
    return G.Chain(E,Set);
}
bool BuildMapFunctions(UWidgetBlueprint* Picker,UWidgetBlueprint* Tile,FString& Errors)
{
    {
        Graph G(Tile,FindGraph(Tile,TEXT("OSPlus_UpdateTilePresentation"))); auto* IsMap=G.IsKind(G.Get(TEXT("ItemKind")),4); auto* E=G.Start();
        E=TileDimension(G,E,TEXT("TileSize"),TEXT("SetWidthOverride"),190,74,IsMap);
        E=TileDimension(G,E,TEXT("TileSize"),TEXT("SetHeightOverride"),124,88,IsMap);
        E=TileDimension(G,E,TEXT("IconSize"),TEXT("SetWidthOverride"),180,64,IsMap);
        E=TileDimension(G,E,TEXT("IconSize"),TEXT("SetHeightOverride"),84,64,IsMap);
        E=G.SetText(E,TEXT("MapName"),G.Get(TEXT("DisplayName")));
        auto* Label=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString")); G.Lit(Label,TEXT("A"),TEXT("CURRENT")); G.Lit(Label,TEXT("B"),TEXT("EQUIPPED")); G.Link(IsMap,G.Pin(Label,TEXT("bPickA")));
        E=G.SetText(E,TEXT("EquippedMark"),G.FromString(Label->GetReturnValuePin())); auto* B=G.Branch(E,IsMap);
        G.End(G.Visible(B->GetThenPin(),G.Get(TEXT("MapName")),TEXT("HitTestInvisible")));
        G.End(G.Visible(B->GetElsePin(),G.Get(TEXT("MapName")),TEXT("Collapsed"))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(Tile,FindGraph(Tile,TEXT("OSPlus_SetMap"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Data"))));
        E=G.Set(E,TEXT("ParentPicker"),G.In(TEXT("Parent"))); E=G.Set(E,TEXT("ItemId"),G.In(TEXT("Id"))); E=G.Set(E,TEXT("ItemKind"),nullptr,TEXT("4"));
        E=G.Set(E,TEXT("DisplayName"),G.Get(TEXT("Name"),UPMGameTerrainData::StaticClass(),G.In(TEXT("Data")))); E=G.Set(E,TEXT("ItemDescription"));
        auto* Icon=G.Call(UImage::StaticClass(),TEXT("SetBrushFromSoftTexture"),G.Get(TEXT("Icon")));
        G.Link(G.Get(TEXT("Image"),UPMGameTerrainData::StaticClass(),G.In(TEXT("Data"))),G.Pin(Icon,TEXT("SoftTexture"))); G.Lit(Icon,TEXT("bMatchSize"),TEXT("true")); E=G.Chain(E,Icon);
        E=G.Chain(E,G.Own(TEXT("OSPlus_UpdateTilePresentation"))); auto* Equipped=G.Own(TEXT("OSPlus_SetEquipped")); G.Link(G.In(TEXT("Equipped")),G.Pin(Equipped,TEXT("Value"))); E=G.Chain(E,Equipped);
        if(FindGraph(Tile,TEXT("OSPlus_SetFont")))
        { auto* Parent=G.CastTo(G.In(TEXT("Parent")),Picker->GeneratedClass); auto* F=G.Own(TEXT("OSPlus_SetFont")); G.Link(G.Get(TEXT("BodyFont"),Picker->GeneratedClass,Parent),G.Pin(F,TEXT("FontObject"))); E=G.Chain(E,F); }
        G.End(E); if(!Check(G,Errors)) return false;
    }
    if(!Compile(Tile,Errors)) return false;
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_AddMap"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Data")))); E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC"))));
        auto* Create=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Create")); auto* ClassPin=G.Pin(Create,TEXT("WidgetType"));
        if(!ClassPin) return Check(G,Errors); ClassPin->DefaultObject=Tile->GeneratedClass; G.Link(G.Get(TEXT("SessionPC")),G.Pin(Create,TEXT("OwningPlayer"))); E=G.Chain(E,Create);
        auto* New=G.CastTo(Create->GetReturnValuePin(),Tile->GeneratedClass); E=G.Guard(E,G.Valid(New)); auto* Setup=G.Call(Tile->GeneratedClass,TEXT("OSPlus_SetMap"),New);
        G.Link(G.Self,G.Pin(Setup,TEXT("Parent"))); for(const TCHAR* N:{TEXT("Id"),TEXT("Data"),TEXT("Equipped")}) G.Link(G.In(N),G.Pin(Setup,N)); E=G.Chain(E,Setup);
        auto* Add=G.Call(UWrapBox::StaticClass(),TEXT("AddChildToWrapBox"),G.Get(TEXT("Maps"))); G.Link(New,G.Pin(Add,TEXT("Content"))); G.End(G.Chain(E,Add)); if(!Check(G,Errors)) return false;
    }
    {
        // The provider pushes this before SetAvailability; that existing
        // function remains the single active-catalog enable/disable path.
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_SetMapAvailability"))); auto* E=G.Set(G.Start(),TEXT("CanChooseMap"),G.In(TEXT("CanChooseMap")));
        E=G.Enabled(E,G.Get(TEXT("MapButton")),G.In(TEXT("CanChooseMap")));
        E=G.Guard(E,G.Binary(TEXT("BooleanAND"),G.IsKind(G.Get(TEXT("ActiveKind")),4),G.Unary(TEXT("Not_PreBool"),G.In(TEXT("CanChooseMap")))));
        G.End(G.Chain(E,G.Own(TEXT("OSPlus_ClearInspection")))); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_RefreshMapView"))); auto* IsMap=G.IsKind(G.Get(TEXT("ActiveKind")),4); auto* B=G.Branch(G.Start(),IsMap);
        auto* Show=G.Visible(B->GetThenPin(),G.Get(TEXT("Maps")),TEXT("Visible")); auto* Hide=G.Visible(B->GetElsePin(),G.Get(TEXT("Maps")),TEXT("Collapsed"));
        auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("ActiveKind"),Picker->SkeletonGeneratedClass);
        if(!Join) return MapSeamError(Errors,TEXT("map view merge")); G.Link(Show,Join->GetExecPin()); G.Link(Hide,Join->GetExecPin()); G.Link(G.Get(TEXT("ActiveKind")),G.Pin(Join,TEXT("ActiveKind"))); auto* E=Join->GetThenPin();
        auto* Label=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString")); G.Lit(Label,TEXT("A"),TEXT("CURRENT")); G.Lit(Label,TEXT("B"),TEXT("EQUIPPED")); G.Link(IsMap,G.Pin(Label,TEXT("bPickA")));
        E=G.SetText(E,TEXT("EquippedButtonLabel"),G.FromString(Label->GetReturnValuePin()));
        E=TileDimension(G,E,TEXT("GridMaximum"),TEXT("SetMaxDesiredHeight"),254,370,IsMap);
        auto* Loop=G.ForEach(E,G.Children(TEXT("Maps"))); if(!Loop) return Check(G,Errors);
        auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),Tile->GeneratedClass); auto* Apply=G.Call(Tile->GeneratedClass,TEXT("OSPlus_ApplyFilter"),Child);
        auto* Search=G.Call(UEditableTextBox::StaticClass(),TEXT("GetText"),G.Get(TEXT("Search"))); G.Link(G.ToString(Search->GetReturnValuePin()),G.Pin(Apply,TEXT("SearchText"))); G.Link(G.Get(TEXT("EquippedOnly")),G.Pin(Apply,TEXT("OnlyEquipped")));
        G.Chain(G.Pin(Loop,TEXT("LoopBody")),Apply); E=G.Guard(G.Pin(Loop,TEXT("Completed")),IsMap); E=G.Visible(E,G.Get(TEXT("PickerBody")),TEXT("Visible"));
        auto* Title=G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.Get(TEXT("Title"))); G.Lit(Title,TEXT("InText"),TEXT("MAPS")); G.End(G.Chain(E,Title)); if(!Check(G,Errors)) return false;
    }
    return Compile(Picker,Errors);
}

bool UpgradeMaps(UWidgetBlueprint* Picker,UWidgetBlueprint* Tile,FString& Errors)
{
    if(!Picker||!Tile||Picker->ParentClass!=UUserWidget::StaticClass()||Tile->ParentClass!=UUserWidget::StaticClass()) return MapSeamError(Errors,TEXT("stock widgets"));
    if(FindGraph(Picker,TEXT("OSPlus_AddMap"))||FindGraph(Tile,TEXT("OSPlus_SetMap"))||Picker->WidgetTree->FindWidget(TEXT("Maps"))||Tile->WidgetTree->FindWidget(TEXT("MapName"))) return MapSeamError(Errors,TEXT("existing/partial map extension"));
    auto* Menu=Cast<UVerticalBox>(Picker->WidgetTree->FindWidget(TEXT("ChoiceMenu"))); auto* Catalogs=Cast<UVerticalBox>(Picker->WidgetTree->FindWidget(TEXT("Catalogs"))); auto* Column=Cast<UVerticalBox>(Tile->WidgetTree->FindWidget(TEXT("TileColumn")));
    if(!Menu||!Catalogs||!Column||Menu->GetChildrenCount()!=3||Catalogs->GetChildrenCount()!=2||Column->GetChildrenCount()!=2||!FindGraph(Picker,TEXT("OSPlus_InspectItem"))||!FindGraph(Picker,TEXT("OSPlus_ClearInspection"))) return MapSeamError(Errors,TEXT("r5 tree/inspection"));
    auto* Mark=Tile->WidgetTree->FindWidget(TEXT("EquippedMark"));
    if(!Mark||Mark->GetParent()!=Column) return MapSeamError(Errors,TEXT("r5 tile marker"));
    if(!NewGameInputParameters(OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameAndUIEx")))) return MapSeamError(Errors,TEXT("r5 close input"));
    for(const TCHAR* Fn:{TEXT("OSPlus_Open"),TEXT("OSPlus_RequestOpen"),TEXT("OSPlus_BeginCatalog"),TEXT("OSPlus_ConfirmItem")})
    { auto* E=EntryThen(Picker,Fn); if(!E||E->LinkedTo.Num()!=1) return MapSeamError(Errors,Fn); }
    auto* Availability=OneCall(Picker,TEXT("OSPlus_SetAvailability"),TEXT("SetIsEnabled"),TEXT("Catalogs")); auto* A=Availability?Availability->FindPin(TEXT("bInIsEnabled")):nullptr;
    auto* Request=GuardConditionBefore(Picker,TEXT("OSPlus_RequestItem"),TEXT("PendingRevision")); auto* Inspection=GuardConditionBefore(Picker,TEXT("OSPlus_InspectItem"),TEXT("HoveredTile"));
    auto* RefreshReturn=SingleReturn(Picker,TEXT("OSPlus_RefreshFilters"));
    if(!A||A->LinkedTo.Num()!=1||!Request||Request->LinkedTo.Num()!=1||!Inspection||Inspection->LinkedTo.Num()!=1||!RefreshReturn||RefreshReturn->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("capability/filter guards"));
    auto* Click=FindGraph(Tile,TEXT("OSPlus_Click")); UK2Node_IfThenElse* ClickKind=nullptr;
    if(Click) for(auto& N:Click->Nodes) if(auto* B=Cast<UK2Node_IfThenElse>(N.Get()))
        if(auto* Input=B->GetConditionPin()) if(Input->LinkedTo.Num()==1) if(auto* C=Cast<UK2Node_CallFunction>(Input->LinkedTo[0]->GetOwningNode()))
            if(C->FunctionReference.GetMemberName()==TEXT("EqualEqual_ByteByte")) { if(ClickKind) return MapSeamError(Errors,TEXT("tile kind branch")); ClickKind=B; }
    if(!ClickKind) return MapSeamError(Errors,TEXT("tile click"));
    for(const TCHAR* Fn:{TEXT("OSPlus_SetCharacter"),TEXT("OSPlus_SetAwakening")}) if(!Serial(OneCall(Tile,Fn,TEXT("OSPlus_SetEquipped")))) return MapSeamError(Errors,Fn);
    auto* CloseCanOpen=OneSet(Picker,TEXT("OSPlus_Close"),TEXT("CanOpen"));
    if(!CloseCanOpen||!CloseCanOpen->GetThenPin()||CloseCanOpen->GetThenPin()->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("close capability reset"));

    auto* Maps=Widget<UWrapBox>(Picker->WidgetTree,TEXT("Maps")); Maps->SetExplicitWrapSize(true); Maps->SetWrapSize(400); Maps->SetInnerSlotPadding(FVector2D(6,6)); Maps->SetVisibility(ESlateVisibility::Collapsed); Catalogs->AddChildToVerticalBox(Maps);
    auto* MapButton=Button(Picker->WidgetTree,TEXT("MapButton"),TEXT("MAP (HOST)")); MapButton->SetIsEnabled(false); Pad(Menu->AddChildToVerticalBox(MapButton));
    auto* MapName=Label(Tile->WidgetTree,TEXT("MapName"),TEXT(""),12); MapName->SetVisibility(ESlateVisibility::Collapsed); MapName->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis); MapName->SetJustification(ETextJustify::Center); Column->AddChildToVerticalBox(MapName);
    // Put the persistent map name above its current-state marker.
    Column->RemoveChild(Mark); auto* MarkSlot=Column->AddChildToVerticalBox(Mark);
    if(!MarkSlot) return MapSeamError(Errors,TEXT("map tile marker slot")); MarkSlot->SetHorizontalAlignment(HAlign_Center);
    State(Picker,TEXT("CanChooseMap"),Bool());
    Declare(Picker,TEXT("OSPlus_SetMapAvailability"),{{TEXT("CanChooseMap"),Bool()}});
    Declare(Picker,TEXT("OSPlus_AddMap"),{{TEXT("Id"),Name()},{TEXT("Data"),Obj(UPMGameTerrainData::StaticClass())},{TEXT("Equipped"),Bool()}});
    Declare(Picker,TEXT("OSPlus_RefreshMapView"),{});
    Declare(Tile,TEXT("OSPlus_SetMap"),{{TEXT("Parent"),Obj(UUserWidget::StaticClass())},{TEXT("Id"),Name()},{TEXT("Data"),Obj(UPMGameTerrainData::StaticClass())},{TEXT("Equipped"),Bool()}});
    Declare(Tile,TEXT("OSPlus_UpdateTilePresentation"),{});
    if(!Compile(Picker,Errors)||!Compile(Tile,Errors)||!BuildMapFunctions(Picker,Tile,Errors)) return false;
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_SetAvailability"))); auto* C=OneCall(Picker,TEXT("OSPlus_SetAvailability"),TEXT("SetIsEnabled"),TEXT("Catalogs"));
        if(!C) return MapSeamError(Errors,TEXT("availability after compile"));
        auto* Extra=G.Binary(TEXT("BooleanAND"),MapAllowed(G,G.Get(TEXT("ActiveKind"))),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingBusy"))));
        if(!ExpandCondition(G,G.Pin(C,TEXT("bInIsEnabled")),Extra,Errors)) return false;
    }
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_RequestItem")));
        if(!ExpandCondition(G,GuardConditionBefore(Picker,TEXT("OSPlus_RequestItem"),TEXT("PendingRevision")),MapAllowed(G,G.In(TEXT("Kind"))),Errors)) return false;
    }
    {
        Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_InspectItem"))); auto* Parent=G.Call(UWidget::StaticClass(),TEXT("GetParent"),G.In(TEXT("Source")))->GetReturnValuePin();
        auto* Extra=G.Binary(TEXT("BooleanAND"),MapAllowed(G,G.In(TEXT("Kind"))),G.Binary(TEXT("EqualEqual_ObjectObject"),Parent,G.Get(TEXT("Maps"))));
        if(!ExpandCondition(G,GuardConditionBefore(Picker,TEXT("OSPlus_InspectItem"),TEXT("HoveredTile")),Extra,Errors)) return false;
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_Open"),TEXT("OSPlus_RequestOpen")})
    {
        auto* Start=EntryThen(Picker,Fn); if(!Start||Start->LinkedTo.Num()!=1) return MapSeamError(Errors,Fn); auto* Next=Start->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,Fn));
        auto* Allow=G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),G.IsKind(G.In(TEXT("Kind")),4)),G.Get(TEXT("CanChooseMap")));
        if(!Check(G,Errors)) return false; Start->BreakLinkTo(Next); G.Link(G.Guard(Start,Allow),Next); if(!Check(G,Errors)) return false;
    }
    {
        auto* Refresh=OneCall(Picker,TEXT("OSPlus_Open"),TEXT("OSPlus_RefreshFilters")); auto* Then=Refresh?Refresh->GetThenPin():nullptr;
        auto* B=Then&&Then->LinkedTo.Num()==1?Cast<UK2Node_IfThenElse>(Then->LinkedTo[0]->GetOwningNode()):nullptr;
        if(!B) return MapSeamError(Errors,TEXT("open focus branch")); Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_Open")));
        if(!ExpandCondition(G,B->GetConditionPin(),G.IsKind(G.In(TEXT("Kind")),4),Errors)) return false;
    }
    {
        Graph G(Tile,FindGraph(Tile,TEXT("OSPlus_Click"))); // Locate the original character branch again after compilation.
        UK2Node_IfThenElse* B=nullptr; for(auto& N:G.G->Nodes) if(auto* Candidate=Cast<UK2Node_IfThenElse>(N.Get()))
            if(auto* Condition=Candidate->GetConditionPin()) if(Condition->LinkedTo.Num()==1) if(auto* C=Cast<UK2Node_CallFunction>(Condition->LinkedTo[0]->GetOwningNode()))
                if(C->FunctionReference.GetMemberName()==TEXT("EqualEqual_ByteByte")) { if(B) return MapSeamError(Errors,TEXT("tile kind branch after compile")); B=Candidate; }
        if(!B||!ExpandCondition(G,B->GetConditionPin(),G.IsKind(G.Get(TEXT("ItemKind")),4),Errors)) return false;
    }
    for(const TCHAR* Fn:{TEXT("OSPlus_SetCharacter"),TEXT("OSPlus_SetAwakening")})
        if(!InsertOwnAfter(Tile,Fn,OneCall(Tile,Fn,TEXT("OSPlus_SetEquipped")),TEXT("OSPlus_UpdateTilePresentation"),Errors)) return false;
    {
        auto* Start=EntryThen(Picker,TEXT("OSPlus_BeginCatalog")); if(!Start||Start->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("begin map catalog")); auto* Next=Start->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_BeginCatalog")));
        Start->BreakLinkTo(Next); auto* B=G.Branch(Start,G.IsKind(G.In(TEXT("Kind")),4)); G.Link(B->GetElsePin(),Next);
        auto* E=G.Chain(B->GetThenPin(),G.Own(TEXT("OSPlus_ClearInspection"))); E=G.Chain(E,G.Own(TEXT("OSPlus_CancelPending")));
        G.End(G.Chain(E,G.Call(UPanelWidget::StaticClass(),TEXT("ClearChildren"),G.Get(TEXT("Maps"))))); if(!Check(G,Errors)) return false;
    }
    {
        auto* Start=EntryThen(Picker,TEXT("OSPlus_ConfirmItem")); if(!Start||Start->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("map confirmation")); auto* Next=Start->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_ConfirmItem")));
        Start->BreakLinkTo(Next); auto* Loop=G.ForEach(Start,G.Children(TEXT("Maps"))); if(!Loop) return Check(G,Errors);
        auto* Child=G.CastTo(G.Pin(Loop,TEXT("Array Element")),Tile->GeneratedClass); auto* B=G.Branch(G.Pin(Loop,TEXT("LoopBody")),G.Binary(TEXT("EqualEqual_NameName"),G.Get(TEXT("ItemId"),Tile->GeneratedClass,Child),G.In(TEXT("Id"))));
        auto* Set=G.Call(Tile->GeneratedClass,TEXT("OSPlus_SetEquipped"),Child); G.Link(G.In(TEXT("Equipped")),G.Pin(Set,TEXT("Value"))); G.Chain(B->GetThenPin(),Set); G.Link(G.Pin(Loop,TEXT("Completed")),Next); if(!Check(G,Errors)) return false;
    }
    {
        auto* Return=SingleReturn(Picker,TEXT("OSPlus_RefreshFilters")); if(!Return||Return->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("map view return")); auto* Previous=Return->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_RefreshFilters"))); auto* Call=G.Own(TEXT("OSPlus_RefreshMapView"));
        if(!Check(G,Errors)) return false; Previous->BreakLinkTo(Return); G.Link(Previous,Call->GetExecPin()); G.Link(Call->GetThenPin(),Return); if(!Check(G,Errors)) return false;
    }
    {
        auto* S=OneSet(Picker,TEXT("OSPlus_Close"),TEXT("CanOpen")); auto* Then=S?S->GetThenPin():nullptr; if(!Then||Then->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("map close reset"));
        auto* Next=Then->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_Close"))); Then->BreakLinkTo(Next);
        auto* E=G.Set(Then,TEXT("CanChooseMap"),nullptr,TEXT("false")); E=G.Enabled(E,G.Get(TEXT("MapButton")),nullptr,false); G.Link(E,Next); if(!Check(G,Errors)) return false;
    }
    if(FindGraph(Tile,TEXT("OSPlus_SetFont")))
    {
        auto* Set=OneCall(Tile,TEXT("OSPlus_SetFont"),TEXT("SetFont"),TEXT("EquippedMark")); auto* Then=Set?Set->GetThenPin():nullptr;
        if(!Then||Then->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("map label font")); auto* Next=Then->LinkedTo[0]; Graph G(Tile,FindGraph(Tile,TEXT("OSPlus_SetFont")));
        Then->BreakLinkTo(Next); auto* E=FontForText(G,Then,TEXT("MapName"),G.In(TEXT("FontObject"))); G.Link(E,Next); if(!Check(G,Errors)) return false;
    }
    if(FindGraph(Picker,TEXT("OSPlus_SetFonts")))
    {
        auto* S=OneSet(Picker,TEXT("OSPlus_SetFonts"),TEXT("BodyFont")); auto* Then=S?S->GetThenPin():nullptr;
        if(!Then||Then->LinkedTo.Num()!=1) return MapSeamError(Errors,TEXT("map button font")); auto* Next=Then->LinkedTo[0]; Graph G(Picker,FindGraph(Picker,TEXT("OSPlus_SetFonts")));
        Then->BreakLinkTo(Next); auto* E=FontForText(G,Then,TEXT("MapButtonLabel"),G.In(TEXT("BodyFont"))); G.Link(E,Next); if(!Check(G,Errors)) return false;
    }
    Graph G(Picker,Events(Picker)); auto* Event=Bound(G,TEXT("MapButton"),TEXT("OnClicked")); auto* Open=G.Own(TEXT("OSPlus_RequestOpen")); G.Lit(Open,TEXT("Kind"),TEXT("4")); G.Chain(G.Pin(Event,UEdGraphSchema_K2::PN_Then),Open);
    return Check(G,Errors)&&Compile(Tile,Errors)&&Compile(Picker,Errors);
}
}

FString UOSPlusPracticePresentationAuthoringLibrary::UpgradePracticeUIMaps()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(Picker&&Tile&&FindGraph(Picker,TEXT("OSPlus_AddMap"))&&FindGraph(Tile,TEXT("OSPlus_SetMap")))
    { const FString Controls=TestPracticeUIMaps(); return Controls.StartsWith(TEXT("PASS"))?TEXT("UNCHANGED: ")+Controls:TEXT("ERROR existing map extension: ")+Controls; }
    FString Errors; if(!UpgradeMaps(Picker,Tile,Errors)) return TEXT("ERROR map extension: ")+Errors;
    const FString Controls=TestPracticeUIMaps(); if(!Controls.StartsWith(TEXT("PASS"))) return TEXT("ERROR map extension not saved: ")+Controls;
    if(!Save(Tile)||!Save(Picker)) return TEXT("ERROR map extension save failed.");
    return TEXT("UPGRADED host map catalog, native thumbnails, current filter and revisioned desired map intents. ")+Controls;
}

FString UOSPlusPracticePresentationAuthoringLibrary::TestPracticeUIMaps()
{
    using namespace PracticeUI;
    auto* Picker=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticePicker"))); auto* Tile=Cast<UWidgetBlueprint>(Load(TEXT("WBP_PracticeTile")));
    if(!Picker||!Tile) return TEXT("ERROR: map picker assets missing.");
    const bool Desktop=FindGraph(Picker,TEXT("OSPlus_Navigate"))!=nullptr;
    FString Errors; if(!Compile(Tile,Errors)||!Compile(Picker,Errors)) return TEXT("ERROR: ")+Errors;
    TArray<FString> Passed;
    auto Require=[&](bool OK,const TCHAR* Label) { if(OK) Passed.Add(Label); else Errors+=FString(Label)+TEXT(" failed; "); };
    auto* AddMap=Picker->GeneratedClass->FindFunctionByName(TEXT("OSPlus_AddMap"));
    auto* MapData=AddMap?FindFProperty<FObjectPropertyBase>(AddMap,TEXT("Data")):nullptr;
    Require(MapData&&MapData->PropertyClass==UPMGameTerrainData::StaticClass(),TEXT("map catalog accepts typed native terrain data"));
    Require(EditorFree(Picker)&&EditorFree(Tile),TEXT("map graphs use stock runtime nodes and native data only"));
    Require(!HasCall(Picker,TEXT("SetInputMode_GameOnly"))&&NewGameInputParameters(OneCall(Picker,TEXT("OSPlus_Close"),TEXT("SetInputMode_GameAndUIEx"))),TEXT("r5 cursor-compatible close handoff preserved"));
    Require(!HasCall(Tile,TEXT("SetToolTipText")),TEXT("map tiles keep inline inspection instead of floating tooltips"));
    auto* Brush=OneCall(Tile,TEXT("OSPlus_SetMap"),TEXT("SetBrushFromSoftTexture"),TEXT("Icon")); auto* Match=Brush?Brush->FindPin(TEXT("bMatchSize")):nullptr;
    Require(Match&&Match->DefaultValue==TEXT("true"),TEXT("map thumbnail retains native texture dimensions"));

    auto* P=NewObject<UUserWidget>(GetTransientPackage(),Picker->GeneratedClass);
    auto* A=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass); auto* B=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass);
    auto* C=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass); auto* D=NewObject<UUserWidget>(GetTransientPackage(),Tile->GeneratedClass);
    if(!P||!A||!B||!C||!D||!P->Initialize()||!A->Initialize()||!B->Initialize()||!C->Initialize()||!D->Initialize()) return TEXT("ERROR: map fixture initialization failed.");
    auto* Maps=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Maps"))); auto* Characters=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Characters")));
    auto* Awakenings=Cast<UWrapBox>(P->WidgetTree->FindWidget(TEXT("Awakenings"))); auto* Catalogs=Cast<UVerticalBox>(P->WidgetTree->FindWidget(TEXT("Catalogs")));
    auto* PickerBody=P->WidgetTree->FindWidget(TEXT("PickerBody")); auto* Shortcuts=P->WidgetTree->FindWidget(TEXT("ShortcutsText"));
    auto* Grid=Cast<USizeBox>(P->WidgetTree->FindWidget(TEXT("GridMaximum"))); auto* Search=Cast<UEditableTextBox>(P->WidgetTree->FindWidget(TEXT("Search")));
    auto* MapButton=Cast<UButton>(P->WidgetTree->FindWidget(TEXT("MapButton"))); auto* Title=Cast<UTextBlock>(P->WidgetTree->FindWidget(TEXT("Title")));
    auto* CurrentLabel=Cast<UTextBlock>(P->WidgetTree->FindWidget(TEXT("EquippedButtonLabel")));
    auto* Filters=P->WidgetTree->FindWidget(TEXT("Filters"));
    auto* Inspection=P->WidgetTree->FindWidget(TEXT("InspectionBody")); auto* InspectionName=Cast<UTextBlock>(P->WidgetTree->FindWidget(TEXT("InspectionName")));
    auto* Description=Cast<UTextBlock>(P->WidgetTree->FindWidget(TEXT("InspectionDescription")));
    auto* MapName=Cast<UTextBlock>(A->WidgetTree->FindWidget(TEXT("MapName"))); auto* Mark=Cast<UTextBlock>(A->WidgetTree->FindWidget(TEXT("EquippedMark")));
    auto* Size=Cast<USizeBox>(A->WidgetTree->FindWidget(TEXT("TileSize"))); auto* IconSize=Cast<USizeBox>(A->WidgetTree->FindWidget(TEXT("IconSize")));
    auto* Aspect=Cast<UScaleBox>(A->WidgetTree->FindWidget(TEXT("IconAspect"))); auto* Icon=Cast<UImage>(A->WidgetTree->FindWidget(TEXT("Icon")));
    auto* AButton=Cast<UButton>(A->WidgetTree->FindWidget(TEXT("TileButton"))); auto* BButton=Cast<UButton>(B->WidgetTree->FindWidget(TEXT("TileButton")));
    auto* Open=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("IsOpen")); auto* CanOpen=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanOpen"));
    auto* CanMap=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("CanChooseMap")); auto* Active=FindFProperty<FByteProperty>(P->GetClass(),TEXT("ActiveKind"));
    auto* Busy=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("PendingBusy")); auto* ReadyFlag=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("PendingReady"));
    auto* Desired=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("PendingEquipped")); auto* Kind=FindFProperty<FByteProperty>(P->GetClass(),TEXT("PendingKind"));
    auto* Id=FindFProperty<FNameProperty>(P->GetClass(),TEXT("PendingItemId")); auto* Revision=FindFProperty<FIntProperty>(P->GetClass(),TEXT("PendingRevision"));
    auto* SessionRevision=FindFProperty<FIntProperty>(P->GetClass(),TEXT("SessionRevision")); auto* Owner=FindFProperty<FObjectPropertyBase>(P->GetClass(),TEXT("HoveredTile"));
    auto* OpenReady=FindFProperty<FBoolProperty>(P->GetClass(),TEXT("OpenRequestReady"));
    if(!Maps||!Characters||!Awakenings||!Catalogs||!PickerBody||!Shortcuts||!Grid||!Search||!MapButton||!Title||!CurrentLabel||!Filters||!Inspection||!InspectionName||!Description||
        !MapName||!Mark||!Size||!IconSize||!Aspect||!Icon||!AButton||!BButton||!Open||!CanOpen||!CanMap||!Active||!Busy||!ReadyFlag||!Desired||!Kind||!Id||!Revision||!SessionRevision||!Owner||!OpenReady)
        return TEXT("ERROR: map test widgets or reflected state missing.");
    // No controller is assigned to these real generated widget instances. The
    // tests execute selection/filter/hover bytecode without changing editor input.
    auto Call=[&](UObject* Target,const TCHAR* Function,TFunctionRef<void(UFunction*,uint8*)> Fill)
    {
        auto* Fn=Target->FindFunction(Function); if(!Fn) { Errors+=FString(Function)+TEXT(" missing; "); return false; }
        FStructOnScope Params(Fn); const int32 Before=Errors.Len(); Fill(Fn,Params.GetStructMemory());
        if(Errors.Len()!=Before) return false;
        Target->ProcessEvent(Fn,Params.GetStructMemory()); return true;
    };
    auto Empty=[](UFunction*,uint8*) {};
    auto BoolArg=[&](UFunction* Fn,uint8* Params,const TCHAR* Field,bool Value)
    { auto* Prop=FindFProperty<FBoolProperty>(Fn,Field); if(Prop) Prop->SetPropertyValue_InContainer(Params,Value); else Errors+=FString(Field)+TEXT(" bool signature missing; "); };
    auto KindArg=[&](UFunction* Fn,uint8* Params,uint8 Value)
    { auto* Prop=FindFProperty<FByteProperty>(Fn,TEXT("Kind")); if(Prop) Prop->SetPropertyValue_InContainer(Params,Value); else Errors+=TEXT("Kind signature missing; "); };
    auto IdArg=[&](UFunction* Fn,uint8* Params,FName Value)
    { auto* Prop=FindFProperty<FNameProperty>(Fn,TEXT("Id")); if(Prop) Prop->SetPropertyValue_InContainer(Params,Value); else Errors+=TEXT("Id signature missing; "); };
    auto* TerrainA=NewObject<UPMGameTerrainData>(); TerrainA->Name=FText::FromString(TEXT("Ahten City"));
    auto* TerrainB=NewObject<UPMGameTerrainData>(); TerrainB->Name=FText::FromString(TEXT("Oni Village"));
    auto Setup=[&](UUserWidget* Target,const TCHAR* Function,UObject* Data,FName ItemId,bool Equipped)
    {
        return Call(Target,Function,[&](UFunction* Fn,uint8* Params)
        {
            auto* Parent=FindFProperty<FObjectPropertyBase>(Fn,TEXT("Parent")); auto* Native=FindFProperty<FObjectPropertyBase>(Fn,TEXT("Data"));
            if(!Parent||!Native) { Errors+=TEXT("native map setup signature missing; "); return; }
            Parent->SetObjectPropertyValue_InContainer(Params,P); Native->SetObjectPropertyValue_InContainer(Params,Data);
            IdArg(Fn,Params,ItemId); BoolArg(Fn,Params,TEXT("Equipped"),Equipped);
        });
    };
    const FName AId(TEXT("GTD_AhtenCity")),BId(TEXT("GTD_OniVillage"));
    auto* BodyFont=NewObject<UFont>(); auto* HeadingFont=NewObject<UFont>();
    if(FindGraph(Picker,TEXT("OSPlus_SetFonts")))
        Call(P,TEXT("OSPlus_SetFonts"),[&](UFunction* Fn,uint8* Params)
        {
            auto* BodyArg=FindFProperty<FObjectPropertyBase>(Fn,TEXT("BodyFont")); auto* HeadingArg=FindFProperty<FObjectPropertyBase>(Fn,TEXT("HeadingFont"));
            if(!BodyArg||!HeadingArg) { Errors+=TEXT("font signature missing; "); return; }
            BodyArg->SetObjectPropertyValue_InContainer(Params,BodyFont); HeadingArg->SetObjectPropertyValue_InContainer(Params,HeadingFont);
        });
    auto* PriorTraining=NewObject<UPMTrainingData>(); PriorTraining->InGameName=FText::FromString(TEXT("Big Fish"));
    PriorTraining->TrainingShortDescription=FText::FromString(TEXT("Gain size and maximum stagger."));
    Setup(A,TEXT("OSPlus_SetAwakening"),PriorTraining,FName(TEXT("TD_BigFish")),true);
    if(Desktop) Require(MapName->GetText().EqualTo(PriorTraining->InGameName)&&MapName->GetVisibility()==ESlateVisibility::HitTestInvisible&&
        Mark->GetText().ToString()==TEXT("ACTIVE"),TEXT("desktop awakening tiles show native name and active marker"));
    Setup(A,TEXT("OSPlus_SetMap"),TerrainA,AId,true); Setup(B,TEXT("OSPlus_SetMap"),TerrainB,BId,false);
    Maps->AddChildToWrapBox(A); Maps->AddChildToWrapBox(B); Characters->AddChildToWrapBox(C); Awakenings->AddChildToWrapBox(D);
    auto Availability=[&](bool Allowed)
    {
        Call(P,TEXT("OSPlus_SetMapAvailability"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("CanChooseMap"),Allowed); });
        Call(P,TEXT("OSPlus_SetAvailability"),[&](UFunction* Fn,uint8* Params)
        { BoolArg(Fn,Params,TEXT("CanOpen"),true); BoolArg(Fn,Params,TEXT("CanChooseCharacter"),true); BoolArg(Fn,Params,TEXT("CanChooseAwakening"),true); });
    };
    auto Prepare=[&](uint8 Category=4)
    {
        Call(P,TEXT("OSPlus_CancelPending"),Empty); Open->SetPropertyValue_InContainer(P,true); CanOpen->SetPropertyValue_InContainer(P,true);
        Active->SetPropertyValue_InContainer(P,Category); SessionRevision->SetPropertyValue_InContainer(P,123); Availability(true);
    };
    auto Cleared=[&]() { return Owner->GetObjectPropertyValue_InContainer(P)==nullptr&&Inspection->GetVisibility()==ESlateVisibility::Hidden&&InspectionName->GetText().IsEmpty()&&Description->GetText().IsEmpty(); };
    Prepare(); Call(P,TEXT("OSPlus_RefreshFilters"),Empty);
    Require(Maps->GetVisibility()==ESlateVisibility::Visible&&Characters->GetVisibility()==ESlateVisibility::Collapsed&&Awakenings->GetVisibility()==ESlateVisibility::Collapsed&&
        PickerBody->GetVisibility()==ESlateVisibility::Visible&&Title->GetText().ToString()==TEXT("MAPS")&&
        (Desktop?Filters->GetVisibility()==ESlateVisibility::Collapsed:CurrentLabel->GetText().ToString()==TEXT("CURRENT"))&&Grid->GetMaxDesiredHeight()==(Desktop?370:254),
        Desktop?TEXT("desktop map category displays full catalog without Current filter"):TEXT("map category displays compact map grid and Current filter"));
    Require(MapName->GetText().EqualTo(TerrainA->Name)&&MapName->GetVisibility()==ESlateVisibility::HitTestInvisible&&Mark->GetText().ToString()==TEXT("CURRENT")&&
        Size->GetWidthOverride()==190&&Size->GetHeightOverride()==(Desktop?144:124)&&IconSize->GetWidthOverride()==180&&IconSize->GetHeightOverride()==(Desktop?92:84)&&
        Aspect->Stretch==EStretch::ScaleToFit&&Aspect->StretchDirection==EStretchDirection::Both&&Icon->GetParent()==Aspect,
        TEXT("map tiles show native names and rectangular aspect-preserving thumbnails"));
    if(FindGraph(Picker,TEXT("OSPlus_SetFonts")))
        Require(MapName->GetFont().FontObject==BodyFont&&MapName->GetFont().Size==(Desktop?11:12)&&Mark->GetFont().FontObject==BodyFont&&Mark->GetFont().Size==(Desktop?8:9),
            TEXT("map names and markers inherit held native font without resizing"));
    Call(P,TEXT("OSPlus_SetFilter"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("OnlyEquipped"),true); });
    Require(A->GetVisibility()==ESlateVisibility::Visible&&B->GetVisibility()==(Desktop?ESlateVisibility::Visible:ESlateVisibility::Collapsed)&&
        (!Desktop||Filters->GetVisibility()==ESlateVisibility::Collapsed),
        Desktop?TEXT("desktop ignores legacy equipped-only filter and retains every map"):TEXT("Current filter contains only confirmed current map"));
    Call(P,TEXT("OSPlus_SetFilter"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("OnlyEquipped"),false); }); Search->SetText(FText::FromString(TEXT("oni")));
    Call(P,TEXT("OSPlus_RefreshFilters"),Empty);
    Require(A->GetVisibility()==ESlateVisibility::Collapsed&&B->GetVisibility()==ESlateVisibility::Visible,TEXT("map search matches native display name without case"));
    Search->SetText(FText::GetEmpty()); Active->SetPropertyValue_InContainer(P,3); Call(P,TEXT("OSPlus_RefreshFilters"),Empty);
    Require(Shortcuts->GetVisibility()==ESlateVisibility::Visible&&Maps->GetVisibility()==ESlateVisibility::Collapsed&&PickerBody->GetVisibility()==ESlateVisibility::Collapsed&&
        Title->GetText().ToString()==TEXT("SHORTCUTS")&&(Desktop?Filters->GetVisibility()==ESlateVisibility::Collapsed:CurrentLabel->GetText().ToString()==TEXT("EQUIPPED"))&&Grid->GetMaxDesiredHeight()==370,
        TEXT("kind three remains Shortcuts and restores original grid limits"));
    Prepare(); Availability(false); AButton->OnClicked.Broadcast(); MapButton->OnClicked.Broadcast();
    Require(!CanMap->GetPropertyValue_InContainer(P)&&!MapButton->GetIsEnabled()&&!Catalogs->GetIsEnabled()&&!Busy->GetPropertyValue_InContainer(P)&&!ReadyFlag->GetPropertyValue_InContainer(P)&&!OpenReady->GetPropertyValue_InContainer(P),
        TEXT("non-host map capability denies tile intent and disables map controls"));
    Prepare(); AButton->OnHovered.Broadcast();
    Require(Owner->GetObjectPropertyValue_InContainer(P)==A&&InspectionName->GetText().EqualTo(TerrainA->Name)&&Description->GetText().IsEmpty(),TEXT("map hover shows native name without stale description"));
    BButton->OnHovered.Broadcast(); AButton->OnUnhovered.Broadcast(); Availability(true);
    Require(Owner->GetObjectPropertyValue_InContainer(P)==B,TEXT("map hover survives old unhover and unchanged availability"));
    Availability(false); AButton->OnHovered.Broadcast(); Require(Cleared(),TEXT("map capability loss clears and rejects hover"));
    Prepare(); AButton->OnHovered.Broadcast(); AButton->OnClicked.Broadcast();
    Require(Busy->GetPropertyValue_InContainer(P)&&ReadyFlag->GetPropertyValue_InContainer(P)&&Kind->GetPropertyValue_InContainer(P)==4&&Id->GetPropertyValue_InContainer(P)==AId&&
        Revision->GetPropertyValue_InContainer(P)==123&&Desired->GetPropertyValue_InContainer(P)&&!Catalogs->GetIsEnabled()&&Cleared(),TEXT("current-map click publishes desired true with session revision and locks grid"));
    BButton->OnClicked.Broadcast(); BButton->OnHovered.Broadcast(); Availability(true);
    Require(Id->GetPropertyValue_InContainer(P)==AId&&!Catalogs->GetIsEnabled()&&Cleared(),TEXT("pending map prevents another selection and late hover"));
    Call(P,TEXT("OSPlus_ConfirmItem"),[&](UFunction* Fn,uint8* Params) { IdArg(Fn,Params,BId); BoolArg(Fn,Params,TEXT("Equipped"),false); });
    Require(Busy->GetPropertyValue_InContainer(P)&&Id->GetPropertyValue_InContainer(P)==AId,TEXT("unrelated map refresh preserves pending desired item"));
    Call(P,TEXT("OSPlus_ConfirmItem"),[&](UFunction* Fn,uint8* Params) { IdArg(Fn,Params,AId); BoolArg(Fn,Params,TEXT("Equipped"),true); });
    Require(!Busy->GetPropertyValue_InContainer(P)&&!ReadyFlag->GetPropertyValue_InContainer(P)&&Id->GetPropertyValue_InContainer(P).IsNone(),TEXT("matching map confirmation releases pending mailbox"));
    Prepare(); AButton->OnHovered.Broadcast();
    Call(P,TEXT("OSPlus_Close"),[&](UFunction* Fn,uint8* Params) { BoolArg(Fn,Params,TEXT("RestoreGameplay"),false); }); AButton->OnHovered.Broadcast();
    Require(!Open->GetPropertyValue_InContainer(P)&&!CanMap->GetPropertyValue_InContainer(P)&&!MapButton->GetIsEnabled()&&Cleared(),TEXT("abandon close invalidates map capability and late hover"));
    Prepare(); AButton->OnHovered.Broadcast();
    Call(P,TEXT("OSPlus_BeginCatalog"),[&](UFunction* Fn,uint8* Params) { KindArg(Fn,Params,4); }); AButton->OnHovered.Broadcast();
    Require(Maps->GetChildrenCount()==0&&Characters->GetChildrenCount()==1&&Awakenings->GetChildrenCount()==1&&Cleared(),TEXT("rebuilding maps preserves character and awakening catalogs"));
    Maps->AddChildToWrapBox(A);
    Call(P,TEXT("OSPlus_BeginCatalog"),[&](UFunction* Fn,uint8* Params) { KindArg(Fn,Params,1); });
    Require(Maps->GetChildrenCount()==1&&Characters->GetChildrenCount()==0&&Awakenings->GetChildrenCount()==1,TEXT("rebuilding characters preserves maps and awakenings"));
    Call(P,TEXT("OSPlus_BeginCatalog"),[&](UFunction* Fn,uint8* Params) { KindArg(Fn,Params,2); });
    Require(Maps->GetChildrenCount()==1&&Awakenings->GetChildrenCount()==0,TEXT("rebuilding awakenings preserves maps"));
    auto* Character=NewObject<UPMCharacterData>(); Character->InGameName=FText::FromString(TEXT("Juliette"));
    Setup(A,TEXT("OSPlus_SetCharacter"),Character,FName(TEXT("CD_FlexibleBrawler")),true);
    Require(Size->GetWidthOverride()==74&&Size->GetHeightOverride()==(Desktop?106:88)&&IconSize->GetWidthOverride()==64&&IconSize->GetHeightOverride()==64&&
        MapName->GetVisibility()==(Desktop?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed)&&
        (!Desktop||MapName->GetText().EqualTo(Character->InGameName))&&Mark->GetText().ToString()==(Desktop?TEXT("CURRENT"):TEXT("EQUIPPED"))&&Aspect->Stretch==EStretch::ScaleToFit,
        Desktop?TEXT("reused desktop character tile restores its visible name, geometry and current marker"):TEXT("reused character tile restores original geometry and marker"));
    if(!Errors.IsEmpty()) return TEXT("ERROR map controls: ")+Errors;
    return FString::Printf(TEXT("PASS %d map controls: %s. No PlayerController is assigned; host terrain transition and actual input remain runtime checks."),Passed.Num(),*FString::Join(Passed,TEXT(", ")));
}

#include "OSPlusPracticeUIDesktop.inl"
#include "OSPlusPracticeUIDesktopTests.inl"
#include "OSPlusPracticeUIQueue.inl"
#include "OSPlusPracticeUICompletion.inl"
