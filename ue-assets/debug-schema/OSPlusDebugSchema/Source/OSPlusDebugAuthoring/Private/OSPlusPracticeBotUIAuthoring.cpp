#include "OSPlusPracticeBotUIAuthoringLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Framework/Application/SlateApplication.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SWindow.h"
#include "Engine/TextureRenderTarget2D.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/ScopeExit.h"
#include "Rendering/SlateRenderer.h"
#include "Slate/WidgetRenderer.h"
#include "Input/HittestGrid.h"
#include "UObject/StrongObjectPtr.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/SlateBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/CheckBox.h"
#include "Components/ComboBoxString.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/ScaleBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Components/WrapBoxSlot.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Font.h"
#include "Engine/World.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/Texture2D.h"
#include "TextureCompiler.h"
#include "FileHelpers.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "PracticeUISchema.h"
#include "K2Node_AddDelegate.h"
#include "K2Node_CallArrayFunction.h"
#include "K2Node_CallFunction.h"
#include "K2Node_BreakStruct.h"
#include "K2Node_ComponentBoundEvent.h"
#include "K2Node_CreateDelegate.h"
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
#include "Kismet/GameplayStatics.h"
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

#include "Styling/CoreStyle.h"
#include "InputCoreTypes.h"
#include "Framework/Commands/InputChord.h"
#include "UObject/SavePackage.h"
#include "UObject/GarbageCollection.h"
#include "UObject/StructOnScope.h"
#include "WidgetBlueprint.h"
#include "Blueprint/WidgetBlueprintGeneratedClass.h"

namespace PracticeBotUI {
const TCHAR* Root=TEXT("/Game/Mods/OSPlusPracticeUI/");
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

FEdGraphPinType Real(bool Double=false){auto T=Type(UEdGraphSchema_K2::PC_Real);T.PinSubCategory=Double?UEdGraphSchema_K2::PC_Double:UEdGraphSchema_K2::PC_Float;return T;}
FString RowName(const TCHAR* Prefix,int32 I){return FString::Printf(TEXT("%s%d"),Prefix,I);}
UEdGraphPin* Equal(Graph& G,UEdGraphPin* Value,int32 N){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt"));G.Link(Value,G.Pin(C,TEXT("A")));G.Lit(C,TEXT("B"),*FString::FromInt(N));return C->GetReturnValuePin();}
UEdGraphPin* Localized(Graph& G,const TCHAR* En,const TCHAR* Pt){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Lit(C,TEXT("A"),Pt);G.Lit(C,TEXT("B"),En);G.Link(G.Get(TEXT("BotPortuguese")),G.Pin(C,TEXT("bPickA")));return G.FromString(C->GetReturnValuePin());}
UEdGraphPin* SetupLocalized(Graph& G,const TCHAR* En,const TCHAR* Pt){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Lit(C,TEXT("A"),Pt);G.Lit(C,TEXT("B"),En);G.Link(G.Get(TEXT("QueuePortuguese")),G.Pin(C,TEXT("bPickA")));return G.FromString(C->GetReturnValuePin());}
UEdGraphPin* SelectNumber(Graph& G,UEdGraphPin* Condition,UEdGraphPin* A,UEdGraphPin* B){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));G.Link(Condition,G.Pin(C,TEXT("bPickA")));G.Link(A,G.Pin(C,TEXT("A")));G.Link(B,G.Pin(C,TEXT("B")));return C->GetReturnValuePin();}
UEdGraphPin* SelectNumber(Graph& G,UEdGraphPin* Condition,int32 A,UEdGraphPin* B){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));G.Link(Condition,G.Pin(C,TEXT("bPickA")));G.Lit(C,TEXT("A"),*FString::FromInt(A));G.Link(B,G.Pin(C,TEXT("B")));return C->GetReturnValuePin();}
UEdGraphPin* SelectText(Graph& G,UEdGraphPin* Condition,UEdGraphPin* A,UEdGraphPin* B){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));G.Link(Condition,G.Pin(C,TEXT("bPickA")));G.Link(G.ToString(A),G.Pin(C,TEXT("A")));G.Link(G.ToString(B),G.Pin(C,TEXT("B")));return G.FromString(C->GetReturnValuePin());}
UEdGraphPin* NumberText(Graph& G,UEdGraphPin* Value){auto* C=G.Call(UKismetTextLibrary::StaticClass(),TEXT("Conv_DoubleToText"));G.Link(Value,G.Pin(C,TEXT("Value")));G.Lit(C,TEXT("MinimumFractionalDigits"),TEXT("0"));G.Lit(C,TEXT("MaximumFractionalDigits"),TEXT("0"));G.Lit(C,TEXT("bUseGrouping"),TEXT("false"));return C->GetReturnValuePin();}
UEdGraphPin* Concat(Graph& G,UEdGraphPin* A,UEdGraphPin* B){auto* C=G.Call(UKismetStringLibrary::StaticClass(),TEXT("Concat_StrStr"));G.Link(A,G.Pin(C,TEXT("A")));G.Link(B,G.Pin(C,TEXT("B")));return C->GetReturnValuePin();}
UEdGraphPin* Seconds(Graph& G,UEdGraphPin* Ms){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Divide_DoubleDouble"));G.Link(Ms,G.Pin(C,TEXT("A")));G.Lit(C,TEXT("B"),TEXT("1000"));return C->GetReturnValuePin();}
UEdGraphPin* Milliseconds(Graph& G,UEdGraphPin* SecondsValue){auto* C=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Multiply_DoubleDouble"));G.Link(SecondsValue,G.Pin(C,TEXT("A")));G.Lit(C,TEXT("B"),TEXT("1000"));auto* R=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Round"));G.Link(C->GetReturnValuePin(),G.Pin(R,TEXT("A")));return R->GetReturnValuePin();}
UEdGraphPin* Show(Graph& G,UEdGraphPin* E,const TCHAR* WidgetName,UEdGraphPin* Condition){auto* B=G.Branch(E,Condition);auto* On=G.Visible(B->GetThenPin(),G.Get(WidgetName),TEXT("Visible"));auto* Off=G.Visible(B->GetElsePin(),G.Get(WidgetName),TEXT("Collapsed"));auto* Join=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("BotAllowed"),G.BP->SkeletonGeneratedClass);G.Link(On,Join->GetExecPin());G.Link(Off,Join->GetExecPin());G.Link(G.Get(TEXT("BotAllowed")),G.Pin(Join,TEXT("BotAllowed")));return Join->GetThenPin();}
bool Append(UBlueprint* BP,const TCHAR* From,const TCHAR* To,FString& Errors){auto* Fn=FindGraph(BP,From);if(!Fn){Errors+=FString(TEXT("missing seam "))+From;return false;}for(const auto& N:Fn->Nodes)if(auto* C=Cast<UK2Node_CallFunction>(N.Get()))if(C->FunctionReference.GetMemberName()==To)return true;Graph G(BP,Fn);auto* End=G.Pin(G.Result,UEdGraphSchema_K2::PN_Execute);if(!End)return false;auto Links=End->LinkedTo;End->BreakAllPinLinks();auto* C=G.Own(To);for(auto* E:Links)G.Link(E,C->GetExecPin());G.End(C->GetThenPin());return Check(G,Errors);}
bool Save(UBlueprint* BP){auto* P=BP->GetOutermost();P->MarkPackageDirty();FSavePackageArgs A;A.TopLevelFlags=RF_Public|RF_Standalone;A.SaveFlags=SAVE_NoError;return UPackage::SavePackage(P,BP,*FPackageName::LongPackageNameToFilename(P->GetName(),FPackageName::GetAssetPackageExtension()),A);}
UEdGraph* Reset(UBlueprint* BP,const TCHAR* Fn){auto* G=FindGraph(BP,Fn);if(!G)return nullptr;auto Nodes=G->Nodes;for(auto& N:Nodes)if(!Cast<UK2Node_FunctionEntry>(N.Get())&&!Cast<UK2Node_FunctionResult>(N.Get()))FBlueprintEditorUtils::RemoveNode(BP,N.Get(),true);return G;}
UEdGraphPin* SetFont(Graph& G,UEdGraphPin* E,const TCHAR* Name,UEdGraphPin* Typeface=nullptr){auto* Original=G.Get(TEXT("Font"),UTextBlock::StaticClass(),G.Get(Name));FGraphNodeCreator<UK2Node_SetFieldsInStruct> NC(*G.G);auto* Fields=NC.CreateNode();Fields->StructType=FSlateFontInfo::StaticStruct();NC.Finalize();for(auto& P:Fields->ShowPinForProperties)P.bShowPin=P.PropertyName==TEXT("FontObject")||P.PropertyName==TEXT("TypefaceFontName");Fields->ReconstructNode();G.Link(E,G.Pin(Fields,UEdGraphSchema_K2::PN_Execute));G.Link(Original,G.Pin(Fields,TEXT("StructRef")));G.Link(Typeface?Typeface:G.Get(TEXT("BodyFont")),G.Pin(Fields,TEXT("FontObject")));G.Lit(Fields,TEXT("TypefaceFontName"),TEXT("None"));auto* Set=G.Call(UTextBlock::StaticClass(),TEXT("SetFont"),G.Get(Name));G.Link(G.Pin(Fields,TEXT("StructOut")),G.Pin(Set,TEXT("InFontInfo")));return G.Chain(G.Pin(Fields,UEdGraphSchema_K2::PN_Then),Set);}

bool Tree(UWidgetBlueprint* P,FString& Errors){
 auto* T=P->WidgetTree.Get();auto* Body=Cast<UVerticalBox>(T->FindWidget(TEXT("PopoverBody")));auto* RootCanvas=Cast<UCanvasPanel>(T->FindWidget(TEXT("DesktopRoot")));if(!Body||!RootCanvas){Errors+=TEXT("desktop picker tree required; ");return false;}
 if(T->FindWidget(TEXT("BotRulesPanel")))return true;
 auto* Panel=Widget<UVerticalBox>(T,TEXT("BotRulesPanel"));Panel->SetVisibility(ESlateVisibility::Collapsed);Body->InsertChildAt(Body->GetChildIndex(T->FindWidget(TEXT("StatusSize"))),Panel);
 auto* Name=Label(T,TEXT("BotRulesName"),TEXT("TRAINING BOT"),17);Name->SetColorAndOpacity(FLinearColor(.2f,.93f,.80f));Panel->AddChildToVerticalBox(Name)->SetPadding(FMargin(0,4,0,3));
 auto* Help=Label(T,TEXT("BotRulesHelp"),TEXT("Choose one action and when it happens. Each run fires once."),12);Help->SetAutoWrapText(true);Help->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f));Panel->AddChildToVerticalBox(Help)->SetPadding(FMargin(0,0,0,12));
 const TCHAR* Names[]={TEXT("BotAction"),TEXT("BotTargetOption"),TEXT("BotTriggerOption")};const TCHAR* Labels[]={TEXT("ACTION"),TEXT("AIM"),TEXT("WHEN")};
 for(int I=0;I<3;++I){auto* Row=Widget<UHorizontalBox>(T,*RowName(TEXT("BotOptionRow"),I));Panel->AddChildToVerticalBox(Row)->SetPadding(FMargin(0,3));auto* L=Label(T,*RowName(TEXT("BotOptionHeading"),I),Labels[I],11);L->SetColorAndOpacity(FLinearColor(.52f,.63f,.71f));auto* LS=Row->AddChildToHorizontalBox(L);LS->SetVerticalAlignment(VAlign_Center);LS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));auto* B=Button(T,Names[I],TEXT(""),13);auto* S=Row->AddChildToHorizontalBox(B);S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));}
 auto* Delay=Widget<UHorizontalBox>(T,TEXT("BotDelayRow"));Panel->AddChildToVerticalBox(Delay)->SetPadding(FMargin(0,6,0,8));auto* DelayLabel=Label(T,TEXT("BotDelayHeading"),TEXT("DELAY"),11);DelayLabel->SetColorAndOpacity(FLinearColor(.52f,.63f,.71f));auto* DLS=Delay->AddChildToHorizontalBox(DelayLabel);DLS->SetVerticalAlignment(VAlign_Center);DLS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
 Delay->AddChildToHorizontalBox(Button(T,TEXT("BotDelayMinus"),TEXT("−"),18));auto* DS=Widget<USizeBox>(T,TEXT("BotDelaySize"));DS->SetWidthOverride(76);Delay->AddChild(DS);auto* DT=Label(T,TEXT("BotDelayValue"),TEXT("0.0 s"),14);DT->SetJustification(ETextJustify::Center);DS->AddChild(DT);Delay->AddChildToHorizontalBox(Button(T,TEXT("BotDelayPlus"),TEXT("+"),18));
 auto* Place=Widget<UHorizontalBox>(T,TEXT("BotPlacementActions"));Panel->AddChildToVerticalBox(Place)->SetPadding(FMargin(0,6,0,12));auto* PS=Place->AddChildToHorizontalBox(Button(T,TEXT("BotPlace"),TEXT("PLACE BOT"),12));PS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));PS->SetPadding(FMargin(0,0,4,0));auto* AS=Place->AddChildToHorizontalBox(Button(T,TEXT("BotAimPoint"),TEXT("MARK AIM POINT"),12));AS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));AS->SetPadding(FMargin(4,0,0,0));
 auto* StateText=Label(T,TEXT("BotRuleStatus"),TEXT(""),12);StateText->SetAutoWrapText(true);StateText->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f));Panel->AddChildToVerticalBox(StateText)->SetPadding(FMargin(0,0,0,8));
 auto* Run=Widget<UHorizontalBox>(T,TEXT("BotRunActions"));Panel->AddChildToVerticalBox(Run)->SetPadding(FMargin(0,4,0,6));for(const TCHAR* N:{TEXT("BotRun"),TEXT("BotStop")}){auto* B=Button(T,N,FString(N)==TEXT("BotRun")?TEXT("RUN ONCE"):TEXT("STOP"),13);auto* S=Run->AddChildToHorizontalBox(B);S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));S->SetPadding(FMargin(FString(N)==TEXT("BotRun")?0:4,0,FString(N)==TEXT("BotRun")?4:0,0));}
 auto* Hint=Label(T,TEXT("BotRuleHint"),TEXT("Set Run and Stop shortcuts in Esc > Controls."),11);Hint->SetAutoWrapText(true);Hint->SetColorAndOpacity(FLinearColor(.52f,.63f,.71f));Panel->AddChildToVerticalBox(Hint);
 for(int I=0;I<12;++I){auto* Row=Cast<UHorizontalBox>(T->FindWidget(*RowName(TEXT("SetupRow"),I)));if(!Row){Errors+=TEXT("setup roster row missing; ");return false;}auto* B=Button(T,*RowName(TEXT("SetupRules"),I),TEXT("RULES"),10);B->SetVisibility(ESlateVisibility::Collapsed);auto* S=Row->AddChildToHorizontalBox(B);S->SetVerticalAlignment(VAlign_Center);S->SetPadding(FMargin(4,0,0,0));}
 // The existing full-screen picker canvas owns map placement input. This
 // surface intercepts the click so no native Strike receives it.
 auto* Surface=Button(T,TEXT("BotPlacementSurface"),TEXT(""));Surface->ClearChildren();auto Style=Surface->WidgetStyle;for(auto* Brush:{&Style.Normal,&Style.Hovered,&Style.Pressed,&Style.Disabled})Brush->DrawAs=ESlateBrushDrawType::NoDrawType;Surface->SetStyle(Style);Surface->SetVisibility(ESlateVisibility::Collapsed);auto* SS=RootCanvas->AddChildToCanvas(Surface);SS->SetAnchors(FAnchors(0,0,1,1));SS->SetOffsets(FMargin(0));SS->SetZOrder(10);
 auto* Cover=Widget<UBorder>(T,TEXT("BotPlacementHint"));Cover->SetBrushColor(FLinearColor(.015f,.025f,.05f,.96f));Cover->SetPadding(FMargin(18,10));Cover->SetVisibility(ESlateVisibility::Collapsed);Cover->AddChild(Label(T,TEXT("BotPlacementHintLabel"),TEXT("Click the arena floor · Esc cancels"),14));auto* HS=RootCanvas->AddChildToCanvas(Cover);HS->SetAnchors(FAnchors(.5f,0));HS->SetAlignment(FVector2D(.5f,0));HS->SetPosition(FVector2D(0,30));HS->SetAutoSize(true);HS->SetZOrder(11);
 return true;
}
// This upgrade keeps the shipped catalogs and pooled roster rows. It adds only
// native widgets owned by the bot studio, and can be safely rerun on saved r34.
bool StudioTree(UWidgetBlueprint* P,FString& Errors){
 auto* T=P->WidgetTree.Get();auto* Setup=Cast<UVerticalBox>(T->FindWidget(TEXT("SetupPanel")));auto* Panel=Cast<UVerticalBox>(T->FindWidget(TEXT("BotRulesPanel")));if(!Setup||!Panel){Errors+=TEXT("saved Setup and bot panels required; ");return false;}
 if(!T->FindWidget(TEXT("SetupSpawnControls"))){
  auto* Box=Widget<UVerticalBox>(T,TEXT("SetupSpawnControls"));Setup->InsertChildAt(Setup->GetChildIndex(T->FindWidget(TEXT("SetupListSize"))),Box);CastChecked<UVerticalBoxSlot>(Box->Slot)->SetPadding(FMargin(0,0,0,8));
  auto* Row=Widget<UHorizontalBox>(T,TEXT("SetupSpawnActions"));Box->AddChildToVerticalBox(Row);
  auto* Team=Row->AddChildToHorizontalBox(Button(T,TEXT("SetupSpawnTeamButton"),TEXT("TEAM 2  ›"),12));Team->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Team->SetPadding(FMargin(0,0,4,0));
  auto* Add=Row->AddChildToHorizontalBox(Button(T,TEXT("SetupAddBot"),TEXT("ADD BOT"),12));Add->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Add->SetPadding(FMargin(4,0,0,0));
  auto* Status=Label(T,TEXT("SetupSpawnStatus"),TEXT(""),11);Status->SetAutoWrapText(true);Status->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f));Box->AddChildToVerticalBox(Status)->SetPadding(FMargin(0,4,0,0));
 }
 if(!T->FindWidget(TEXT("BotTeamControls"))){
  auto* Row=Widget<UHorizontalBox>(T,TEXT("BotTeamControls"));Panel->InsertChildAt(Panel->GetChildIndex(T->FindWidget(TEXT("BotRulesHelp"))),Row);CastChecked<UVerticalBoxSlot>(Row->Slot)->SetPadding(FMargin(0,3,0,8));
  auto* Team=Row->AddChildToHorizontalBox(Button(T,TEXT("BotTeamButton"),TEXT("TEAM 2  ›"),11));Team->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Team->SetPadding(FMargin(0,0,4,0));
  auto* Remove=Row->AddChildToHorizontalBox(Button(T,TEXT("BotRemove"),TEXT("REMOVE BOT"),11));Remove->SetSize(FSlateChildSize(ESlateSizeRule::Fill));Remove->SetPadding(FMargin(4,0,0,0));
 }
 if(!T->FindWidget(TEXT("BotLeadRow"))){
  auto* Row=Widget<UHorizontalBox>(T,TEXT("BotLeadRow"));Panel->InsertChildAt(Panel->GetChildIndex(T->FindWidget(TEXT("BotPlacementActions"))),Row);CastChecked<UVerticalBoxSlot>(Row->Slot)->SetPadding(FMargin(0,6,0,8));
  auto* LabelSlot=Row->AddChildToHorizontalBox(Label(T,TEXT("BotLeadHeading"),TEXT("ADVANCE (ms)"),11));LabelSlot->SetVerticalAlignment(VAlign_Center);LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
  Row->AddChildToHorizontalBox(Button(T,TEXT("BotLeadMinus"),TEXT("−"),18));auto* Size=Widget<USizeBox>(T,TEXT("BotLeadSize"));Size->SetWidthOverride(86);Row->AddChild(Size);auto* Value=Label(T,TEXT("BotLeadValue"),TEXT("150"),14);Value->SetJustification(ETextJustify::Center);Size->AddChild(Value);Row->AddChildToHorizontalBox(Button(T,TEXT("BotLeadPlus"),TEXT("+"),18));Row->SetVisibility(ESlateVisibility::Collapsed);
 }
 if(!T->FindWidget(TEXT("BotRangeStatus"))){auto* Status=Label(T,TEXT("BotRangeStatus"),TEXT(""),11);Status->SetAutoWrapText(true);Status->SetColorAndOpacity(FLinearColor(.62f,.73f,.81f));Panel->InsertChildAt(Panel->GetChildIndex(T->FindWidget(TEXT("BotPlacementActions"))),Status);CastChecked<UVerticalBoxSlot>(Status->Slot)->SetPadding(FMargin(0,0,0,6));}
 CastChecked<USizeBox>(T->FindWidget(TEXT("BotDelaySize")))->SetWidthOverride(86);
 return true;
}
void EnsureState(UWidgetBlueprint* P,const TCHAR* N,FEdGraphPinType T,const TCHAR* Default=TEXT("")){
 for(const auto& V:P->NewVariables)if(V.VarName==N)return;State(P,N,T,Default);
}
void DeclareStudio(UWidgetBlueprint* P){
 for(const TCHAR* N:{TEXT("SetupSpawnAllowed"),TEXT("BotSpawnMode"),TEXT("BotCanRemove"),TEXT("BotCanChangeTeam"),TEXT("BotCoreEnterAvailable"),TEXT("BotCoreExitAvailable")})EnsureState(P,N,Bool());
 for(const TCHAR* N:{TEXT("SetupSpawnTeam"),TEXT("BotTeam"),TEXT("BotPendingTeam")})EnsureState(P,N,Int(),TEXT("2"));
 for(const TCHAR* N:{TEXT("BotReactionMs"),TEXT("BotPendingReactionMs")})EnsureState(P,N,Int());for(const TCHAR* N:{TEXT("BotExitLeadMs"),TEXT("BotPendingExitLeadMs")})EnsureState(P,N,Int(),TEXT("150"));
 for(const TCHAR* N:{TEXT("SetupSpawnStatusValue"),TEXT("BotSpawnCharacterId"),TEXT("BotPendingCharacterId"),TEXT("BotRangeStatusValue")})EnsureState(P,N,Str());
 if(!FindGraph(P,TEXT("OSPlus_SetSetupBotControls")))Declare(P,TEXT("OSPlus_SetSetupBotControls"),{{TEXT("Allowed"),Bool()},{TEXT("Team"),Int()},{TEXT("Status"),Str()}});
 if(!FindGraph(P,TEXT("OSPlus_SetBotAdvancedState")))Declare(P,TEXT("OSPlus_SetBotAdvancedState"),{{TEXT("Team"),Int()},{TEXT("ReactionMs"),Int()},{TEXT("ExitLeadMs"),Int()},{TEXT("CanRemove"),Bool()},{TEXT("CanChangeTeam"),Bool()},{TEXT("CoreEnterAvailable"),Bool()},{TEXT("CoreExitAvailable"),Bool()},{TEXT("RangeStatus"),Str()}});
 if(!FindGraph(P,TEXT("OSPlus_SetBotSpawn")))Declare(P,TEXT("OSPlus_SetBotSpawn"),{{TEXT("CharacterId"),Str()},{TEXT("Name"),Str()},{TEXT("Team"),Int()}});
 for(const TCHAR* N:{TEXT("OSPlus_RefreshBotRosterControls"),TEXT("OSPlus_ClearBotSpawn")})if(!FindGraph(P,N))Declare(P,N,{});
}
// Bound events are rebuilt in their own graph. Legacy r34 events are removed
// without touching Setup's character/level controls or any catalog/queue graph.
void ClearStudioEvents(UWidgetBlueprint* P){
 for(auto& Page:P->UbergraphPages){auto Nodes=Page->Nodes;for(auto& Node:Nodes)if(auto* Event=Cast<UK2Node_ComponentBoundEvent>(Node.Get())){
  const FString N=Event->ComponentPropertyName.ToString();if(N.StartsWith(TEXT("Bot"))||N.StartsWith(TEXT("SetupRules"))||N==TEXT("SetupAddBot")||N==TEXT("SetupSpawnTeamButton")){
   TArray<UEdGraphNode*> Remove;Remove.Add(Event);for(int I=0;I<Remove.Num();++I)for(auto* Pin:Remove[I]->Pins)if(Pin->Direction==EGPD_Output&&Pin->PinType.PinCategory==UEdGraphSchema_K2::PC_Exec)for(auto* Next:Pin->LinkedTo)Remove.AddUnique(Next->GetOwningNode());for(auto* Dead:Remove)FBlueprintEditorUtils::RemoveNode(P,Dead,true);
  }
 }}
 for(auto& Page:P->UbergraphPages)if(Page->GetName()==TEXT("BotStudioEvents")){auto Nodes=Page->Nodes;for(auto& N:Nodes)FBlueprintEditorUtils::RemoveNode(P,N.Get(),true);}
}
UEdGraph* StudioEvents(UWidgetBlueprint* P){for(auto& G:P->UbergraphPages)if(G->GetName()==TEXT("BotStudioEvents"))return G.Get();auto* G=FBlueprintEditorUtils::CreateNewGraph(P,TEXT("BotStudioEvents"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());FBlueprintEditorUtils::AddUbergraphPage(P,G);return G;}
void DeclareAll(UWidgetBlueprint* P){
 for(const TCHAR* N:{TEXT("BotAllowed"),TEXT("BotShared"),TEXT("BotPortuguese"),TEXT("BotPlacing")})State(P,N,Bool());
 for(const TCHAR* N:{TEXT("BotActionSlot"),TEXT("BotTarget"),TEXT("BotTrigger"),TEXT("BotTriggerSlot"),TEXT("BotTriggerChoice"),TEXT("BotPlacementKind"),TEXT("BotPendingAction"),TEXT("BotPendingRevision"),TEXT("BotPendingActionSlot"),TEXT("BotPendingTarget"),TEXT("BotPendingTrigger"),TEXT("BotPendingTriggerSlot")})State(P,N,Int());
 for(const TCHAR* N:{TEXT("BotToken"),TEXT("BotName"),TEXT("BotStatus"),TEXT("BotPendingToken")})State(P,N,Str());
 for(const TCHAR* N:{TEXT("BotDelay"),TEXT("BotPendingDelay")})State(P,N,Real());for(const TCHAR* N:{TEXT("BotPendingX"),TEXT("BotPendingY"),TEXT("BotPendingZ")})State(P,N,Real(true));
 Declare(P,TEXT("OSPlus_SetBotState"),{{TEXT("Token"),Str()},{TEXT("Name"),Str()},{TEXT("Allowed"),Bool()},{TEXT("Shared"),Bool()},{TEXT("ActionSlot"),Int()},{TEXT("Target"),Int()},{TEXT("Trigger"),Int()},{TEXT("TriggerSlot"),Int()},{TEXT("Delay"),Real()},{TEXT("Status"),Str()},{TEXT("Portuguese"),Bool()}});
 for(const TCHAR* N:{TEXT("OSPlus_RefreshBotRules"),TEXT("OSPlus_ClearBotIntent"),TEXT("OSPlus_BotFonts"),TEXT("OSPlus_CancelBotPlacement")})Declare(P,N,{});
 Declare(P,TEXT("OSPlus_BotRequest"),{{TEXT("Action"),Int()}});Declare(P,TEXT("OSPlus_BeginBotPlacement"),{{TEXT("Kind"),Int()}});
}
UEdGraphPin* RuleAllowed(Graph& G){return G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanOpen")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("BotAllowed")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("BotShared")),Equal(G,G.Get(TEXT("BotPendingAction")),0))));}
UEdGraphPin* IsRange(Graph& G){return G.Binary(TEXT("BooleanOR"),Equal(G,G.Get(TEXT("BotTrigger")),3),Equal(G,G.Get(TEXT("BotTrigger")),4));}
UEdGraphPin* RangeReady(Graph& G){return G.Binary(TEXT("BooleanAND"),G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),3)),G.Get(TEXT("BotCoreEnterAvailable"))),G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),4)),G.Get(TEXT("BotCoreExitAvailable"))));}
UEdGraphPin* RuleEdit(Graph& G,UEdGraphPin* E){E=G.Guard(E,G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),6));E=G.Guard(E,RuleAllowed(G));return G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotSpawnMode"))));}
bool Functions(UWidgetBlueprint* P,FString& Errors,bool BindEvents){
 {
  Graph G(P,Reset(P,TEXT("OSPlus_ClearBotIntent")));auto* E=G.Set(G.Start(),TEXT("BotPendingAction"),nullptr,TEXT("0"));E=G.Set(E,TEXT("BotPendingToken"),nullptr,TEXT(""));E=G.Set(E,TEXT("BotPendingCharacterId"),nullptr,TEXT(""));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRules"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_ClearBotSpawn")));auto* E=G.Set(G.Start(),TEXT("BotSpawnMode"),nullptr,TEXT("false"));E=G.Set(E,TEXT("BotSpawnCharacterId"),nullptr,TEXT(""));G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_CancelBotPlacement")));auto* E=G.Set(G.Start(),TEXT("BotPlacing"),nullptr,TEXT("false"));E=G.Visible(E,G.Get(TEXT("BotPlacementSurface")),TEXT("Collapsed"));E=G.Visible(E,G.Get(TEXT("BotPlacementHint")),TEXT("Collapsed"));G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_SetSetupBotControls")));auto* E=G.Set(G.Start(),TEXT("SetupSpawnAllowed"),G.In(TEXT("Allowed")));E=G.Set(E,TEXT("SetupSpawnTeam"),G.In(TEXT("Team")));E=G.Set(E,TEXT("SetupSpawnStatusValue"),G.In(TEXT("Status")));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRosterControls"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_RefreshBotRosterControls")));auto* E=G.Start();auto* Allowed=G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanOpen")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SetupAllowed")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SetupShared")),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("SetupSpawnAllowed")),Equal(G,G.Get(TEXT("SetupPendingAction")),0)))));
  E=G.Enabled(E,G.Get(TEXT("SetupSpawnTeamButton")),Allowed);E=G.Enabled(E,G.Get(TEXT("SetupAddBot")),Allowed);E=G.SetText(E,TEXT("SetupAddBotLabel"),SetupLocalized(G,TEXT("ADD BOT"),TEXT("ADICIONAR BOT")));E=G.SetText(E,TEXT("SetupSpawnStatus"),G.FromString(G.Get(TEXT("SetupSpawnStatusValue"))));
  auto* Empty=G.Call(UKismetStringLibrary::StaticClass(),TEXT("IsEmpty"));
  G.Link(G.Get(TEXT("SetupSpawnStatusValue")),G.Pin(Empty,TEXT("InString")));
  E=Show(G,E,TEXT("SetupSpawnStatus"),G.Unary(TEXT("Not_PreBool"),Empty->GetReturnValuePin()));
  E=G.SetText(E,TEXT("SetupSpawnTeamButtonLabel"),SelectText(G,Equal(G,G.Get(TEXT("SetupSpawnTeam")),1),SetupLocalized(G,TEXT("TEAM 1  ›"),TEXT("TIME 1  ›")),SetupLocalized(G,TEXT("TEAM 2  ›"),TEXT("TIME 2  ›"))));G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_SetBotState")));auto* E=G.Start();const TCHAR* Input[]={TEXT("Token"),TEXT("Name"),TEXT("Allowed"),TEXT("Shared"),TEXT("ActionSlot"),TEXT("Target"),TEXT("Trigger"),TEXT("TriggerSlot"),TEXT("Delay"),TEXT("Status"),TEXT("Portuguese")};const TCHAR* States[]={TEXT("BotToken"),TEXT("BotName"),TEXT("BotAllowed"),TEXT("BotShared"),TEXT("BotActionSlot"),TEXT("BotTarget"),TEXT("BotTrigger"),TEXT("BotTriggerSlot"),TEXT("BotDelay"),TEXT("BotStatus"),TEXT("BotPortuguese")};for(int I=0;I<11;++I)E=G.Set(E,States[I],G.In(Input[I]));E=G.Set(E,TEXT("BotSpawnMode"),nullptr,TEXT("false"));E=G.Set(E,TEXT("BotSpawnCharacterId"),nullptr,TEXT(""));E=G.Set(E,TEXT("BotReactionMs"),Milliseconds(G,G.In(TEXT("Delay"))));
  auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.In(TEXT("TriggerSlot")),G.Pin(Add,TEXT("A")));G.Lit(Add,TEXT("B"),TEXT("2"));auto* Choice=SelectNumber(G,Equal(G,G.In(TEXT("Trigger")),2),Add->GetReturnValuePin(),G.In(TEXT("Trigger")));Choice=SelectNumber(G,Equal(G,G.In(TEXT("Trigger")),3),6,Choice);Choice=SelectNumber(G,Equal(G,G.In(TEXT("Trigger")),4),7,Choice);E=G.Set(E,TEXT("BotTriggerChoice"),Choice);G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRules"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_SetBotAdvancedState")));auto* E=G.Start();const TCHAR* Inputs[]={TEXT("Team"),TEXT("ReactionMs"),TEXT("ExitLeadMs"),TEXT("CanRemove"),TEXT("CanChangeTeam"),TEXT("CoreEnterAvailable"),TEXT("CoreExitAvailable"),TEXT("RangeStatus")};const TCHAR* States[]={TEXT("BotTeam"),TEXT("BotReactionMs"),TEXT("BotExitLeadMs"),TEXT("BotCanRemove"),TEXT("BotCanChangeTeam"),TEXT("BotCoreEnterAvailable"),TEXT("BotCoreExitAvailable"),TEXT("BotRangeStatusValue")};for(int I=0;I<8;++I)E=G.Set(E,States[I],G.In(Inputs[I]));auto* Lead=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));G.Link(G.Get(TEXT("BotExitLeadMs")),G.Pin(Lead,TEXT("Value")));G.Lit(Lead,TEXT("Min"),TEXT("25"));G.Lit(Lead,TEXT("Max"),TEXT("10000"));E=G.Set(E,TEXT("BotExitLeadMs"),Lead->GetReturnValuePin());E=G.Set(E,TEXT("BotReactionMs"),SelectNumber(G,Equal(G,G.Get(TEXT("BotTrigger")),4),0,G.Get(TEXT("BotReactionMs"))));E=G.Set(E,TEXT("BotDelay"),Seconds(G,G.Get(TEXT("BotReactionMs"))));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRules"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_SetBotSpawn")));auto* E=G.Set(G.Start(),TEXT("BotSpawnMode"),nullptr,TEXT("true"));E=G.Set(E,TEXT("BotSpawnCharacterId"),G.In(TEXT("CharacterId")));E=G.Set(E,TEXT("BotName"),G.In(TEXT("Name")));E=G.Set(E,TEXT("BotTeam"),G.In(TEXT("Team")));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRules"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_BotRequest")));auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),6));E=G.Guard(E,RuleAllowed(G));auto* Spawn=Equal(G,G.In(TEXT("Action")),6);auto* SameMode=G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),Spawn,G.Get(TEXT("BotSpawnMode"))),G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),Spawn),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotSpawnMode")))));E=G.Guard(E,SameMode);
  E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Action")),7)),G.Get(TEXT("BotCanChangeTeam"))));E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Action")),8)),G.Get(TEXT("BotCanRemove"))));E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Action")),2)),RangeReady(G)));
  E=G.Set(E,TEXT("BotPendingRevision"),G.Get(TEXT("SessionRevision")));E=G.Set(E,TEXT("BotPendingAction"),G.In(TEXT("Action")));E=G.Set(E,TEXT("BotPendingToken"),G.Get(TEXT("BotToken")));for(const TCHAR* N:{TEXT("ActionSlot"),TEXT("Target"),TEXT("Trigger"),TEXT("TriggerSlot"),TEXT("Team"),TEXT("ReactionMs"),TEXT("ExitLeadMs")})E=G.Set(E,*(FString(TEXT("BotPending"))+N),G.Get(*(FString(TEXT("Bot"))+N)));E=G.Set(E,TEXT("BotPendingDelay"),Seconds(G,G.Get(TEXT("BotReactionMs"))));E=G.Set(E,TEXT("BotPendingCharacterId"),G.Get(TEXT("BotSpawnCharacterId")));G.End(G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRules"))));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_BeginBotPlacement")));auto* E=G.Guard(G.Start(),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),6));E=G.Guard(E,RuleAllowed(G));auto* Spawn=Equal(G,G.In(TEXT("Kind")),6);E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Binary(TEXT("BooleanAND"),Spawn,G.Get(TEXT("BotSpawnMode"))),G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),Spawn),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotSpawnMode"))))));E=G.Guard(E,G.Binary(TEXT("BooleanOR"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.In(TEXT("Kind")),5)),G.Unary(TEXT("Not_PreBool"),IsRange(G))));
  E=G.Set(E,TEXT("BotPlacementKind"),G.In(TEXT("Kind")));E=G.Set(E,TEXT("BotPlacing"),nullptr,TEXT("true"));E=G.Visible(E,G.Get(TEXT("Popover")),TEXT("Collapsed"));E=G.Visible(E,G.Get(TEXT("OutsideDismiss")),TEXT("Collapsed"));E=G.Visible(E,G.Get(TEXT("BotPlacementSurface")),TEXT("Visible"));E=G.Visible(E,G.Get(TEXT("BotPlacementHint")),TEXT("HitTestInvisible"));auto* Focus=G.Call(UWidget::StaticClass(),TEXT("SetUserFocus"),G.Get(TEXT("BotPlacementSurface")));G.Link(G.Get(TEXT("SessionPC")),G.Pin(Focus,TEXT("PlayerController")));G.End(G.Chain(E,Focus));if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_BotFonts")));auto* E=G.Guard(G.Start(),G.Valid(G.Get(TEXT("BodyFont"))));for(const TCHAR* N:{TEXT("BotRulesName"),TEXT("BotRulesHelp"),TEXT("BotActionLabel"),TEXT("BotTargetOptionLabel"),TEXT("BotTriggerOptionLabel"),TEXT("BotDelayHeading"),TEXT("BotDelayValue"),TEXT("BotDelayMinusLabel"),TEXT("BotDelayPlusLabel"),TEXT("BotLeadHeading"),TEXT("BotLeadValue"),TEXT("BotLeadMinusLabel"),TEXT("BotLeadPlusLabel"),TEXT("BotPlaceLabel"),TEXT("BotAimPointLabel"),TEXT("BotRuleStatus"),TEXT("BotRangeStatus"),TEXT("BotRunLabel"),TEXT("BotStopLabel"),TEXT("BotRuleHint"),TEXT("BotPlacementHintLabel"),TEXT("BotTeamButtonLabel"),TEXT("BotRemoveLabel"),TEXT("SetupSpawnTeamButtonLabel"),TEXT("SetupAddBotLabel"),TEXT("SetupSpawnStatus")})E=SetFont(G,E,N);for(int I=0;I<3;++I)E=SetFont(G,E,*RowName(TEXT("BotOptionHeading"),I));for(int I=0;I<12;++I)E=SetFont(G,E,*(RowName(TEXT("SetupRules"),I)+TEXT("Label")));G.End(E);if(!Check(G,Errors))return false;
 }
 {
  Graph G(P,Reset(P,TEXT("OSPlus_RefreshBotRules")));auto* E=G.Chain(G.Start(),G.Own(TEXT("OSPlus_RefreshBotRosterControls")));auto* Page=G.IsKind(G.Get(TEXT("ActiveKind")),6);E=Show(G,E,TEXT("BotRulesPanel"),Page);
  for(int I=0;I<12;++I){auto* Bot=G.Get(*RowName(TEXT("SetupBot"),I));E=Show(G,E,*RowName(TEXT("SetupRules"),I),Bot);E=G.Enabled(E,G.Get(*RowName(TEXT("SetupRules"),I)),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("CanOpen")),Bot));E=G.SetText(E,*(RowName(TEXT("SetupRules"),I)+TEXT("Label")),SetupLocalized(G,TEXT("EDIT BOT"),TEXT("EDITAR BOT")));}
  auto* B=G.Branch(E,Page);G.End(B->GetElsePin());E=B->GetThenPin();E=G.Visible(E,G.Get(TEXT("PickerBody")),TEXT("Collapsed"));E=G.Visible(E,G.Get(TEXT("NoResults")),TEXT("Collapsed"));
  E=G.SetText(E,TEXT("Title"),Localized(G,TEXT("BOT ACTION"),TEXT("AÇÃO DO BOT")));E=G.SetText(E,TEXT("BotRulesName"),G.FromString(G.Get(TEXT("BotName"))));E=G.SetText(E,TEXT("BotRulesHelp"),Localized(G,TEXT("Choose one action and when it happens. Each run fires once."),TEXT("Escolha uma ação e quando ela acontece. Cada execução acontece uma vez.")));E=G.SetText(E,TEXT("BotRuleStatus"),G.FromString(G.Get(TEXT("BotStatus"))));E=G.SetText(E,TEXT("BotRangeStatus"),G.FromString(G.Get(TEXT("BotRangeStatusValue"))));E=Show(G,E,TEXT("BotRangeStatus"),IsRange(G));E=G.SetText(E,TEXT("BotRuleHint"),Localized(G,TEXT("Set Run and Stop shortcuts in Esc > Controls."),TEXT("Defina os atalhos Executar e Parar em Esc > Controles.")));E=G.SetText(E,TEXT("BotPlaceLabel"),Localized(G,TEXT("PLACE BOT"),TEXT("POSICIONAR BOT")));E=G.SetText(E,TEXT("BotAimPointLabel"),Localized(G,TEXT("MARK AIM POINT"),TEXT("MARCAR ALVO")));E=G.SetText(E,TEXT("BotStopLabel"),Localized(G,TEXT("STOP"),TEXT("PARAR")));E=G.SetText(E,TEXT("BotRemoveLabel"),Localized(G,TEXT("REMOVE BOT"),TEXT("REMOVER BOT")));
  E=G.SetText(E,TEXT("BotTeamButtonLabel"),SelectText(G,Equal(G,G.Get(TEXT("BotTeam")),1),Localized(G,TEXT("TEAM 1  ›"),TEXT("TIME 1  ›")),Localized(G,TEXT("TEAM 2  ›"),TEXT("TIME 2  ›"))));
  auto* SpawnHint=Concat(G,G.Get(TEXT("BotName")),G.ToString(SelectText(G,Equal(G,G.Get(TEXT("BotTeam")),1),Localized(G,TEXT(" · Team 1 · Click the arena floor · Esc cancels"),TEXT(" · Time 1 · Clique no piso da arena · Esc cancela")),Localized(G,TEXT(" · Team 2 · Click the arena floor · Esc cancels"),TEXT(" · Time 2 · Clique no piso da arena · Esc cancela")))));E=G.SetText(E,TEXT("BotPlacementHintLabel"),SelectText(G,G.Get(TEXT("BotSpawnMode")),G.FromString(SpawnHint),Localized(G,TEXT("Click the arena floor · Esc cancels"),TEXT("Clique no piso da arena · Esc cancela"))));
  E=G.SetText(E,TEXT("BotRunLabel"),SelectText(G,Equal(G,G.Get(TEXT("BotTrigger")),0),Localized(G,TEXT("RUN ONCE"),TEXT("EXECUTAR")),Localized(G,TEXT("ARM ONCE"),TEXT("ARMAR"))));
  const TCHAR* ActionEn[]={TEXT("Strike  ›"),TEXT("Primary  ›"),TEXT("Secondary  ›"),TEXT("Special  ›")};const TCHAR* ActionPt[]={TEXT("Strike  ›"),TEXT("Primária  ›"),TEXT("Secundária  ›"),TEXT("Especial  ›")};const TCHAR* TargetEn[]={TEXT("Me  ›"),TEXT("Core  ›"),TEXT("Marked point  ›")};const TCHAR* TargetPt[]={TEXT("Eu  ›"),TEXT("Núcleo  ›"),TEXT("Ponto marcado  ›")};const TCHAR* TriggerEn[]={TEXT("Run command  ›"),TEXT("After delay  ›"),TEXT("When I Strike  ›"),TEXT("When I use Primary  ›"),TEXT("When I use Secondary  ›"),TEXT("When I use Special  ›"),TEXT("Core enters range  ›"),TEXT("Core about to leave  ›")};const TCHAR* TriggerPt[]={TEXT("Comando Executar  ›"),TEXT("Após espera  ›"),TEXT("Quando uso Strike  ›"),TEXT("Quando uso Primária  ›"),TEXT("Quando uso Secundária  ›"),TEXT("Quando uso Especial  ›"),TEXT("Núcleo entra no alcance  ›"),TEXT("Núcleo prestes a sair  ›")};
  for(int Kind=0;Kind<3;++Kind){const TCHAR* StateName=Kind==0?TEXT("BotActionSlot"):Kind==1?TEXT("BotTarget"):TEXT("BotTriggerChoice");const TCHAR* LabelName=Kind==0?TEXT("BotActionLabel"):Kind==1?TEXT("BotTargetOptionLabel"):TEXT("BotTriggerOptionLabel");int Count=Kind==0?4:Kind==1?3:8;UEdGraphPin* Value=Localized(G,Kind==0?ActionEn[Count-1]:Kind==1?TargetEn[Count-1]:TriggerEn[Count-1],Kind==0?ActionPt[Count-1]:Kind==1?TargetPt[Count-1]:TriggerPt[Count-1]);for(int I=Count-2;I>=0;--I)Value=SelectText(G,Equal(G,G.Get(StateName),I),Localized(G,Kind==0?ActionEn[I]:Kind==1?TargetEn[I]:TriggerEn[I],Kind==0?ActionPt[I]:Kind==1?TargetPt[I]:TriggerPt[I]),Value);E=G.SetText(E,LabelName,Value);}
  auto* Exit=Equal(G,G.Get(TEXT("BotTrigger")),4);E=Show(G,E,TEXT("BotDelayRow"),G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),Exit),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),0))));E=Show(G,E,TEXT("BotLeadRow"),Exit);E=G.SetText(E,TEXT("BotDelayHeading"),SelectText(G,Equal(G,G.Get(TEXT("BotTrigger")),1),Localized(G,TEXT("DELAY (ms)"),TEXT("ESPERA (ms)")),Localized(G,TEXT("REACTION (ms)"),TEXT("REAÇÃO (ms)"))));E=G.SetText(E,TEXT("BotLeadHeading"),Localized(G,TEXT("ADVANCE (ms)"),TEXT("ANTECEDÊNCIA (ms)")));E=G.SetText(E,TEXT("BotDelayValue"),NumberText(G,G.Get(TEXT("BotReactionMs"))));E=G.SetText(E,TEXT("BotLeadValue"),NumberText(G,G.Get(TEXT("BotExitLeadMs"))));
  auto* Allowed=G.Binary(TEXT("BooleanAND"),RuleAllowed(G),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("BotSpawnMode"))));for(const TCHAR* N:{TEXT("BotAction"),TEXT("BotTriggerOption"),TEXT("BotDelayMinus"),TEXT("BotDelayPlus"),TEXT("BotLeadMinus"),TEXT("BotLeadPlus"),TEXT("BotPlace"),TEXT("BotStop")})E=G.Enabled(E,G.Get(N),Allowed);auto* AimAllowed=G.Binary(TEXT("BooleanAND"),Allowed,G.Unary(TEXT("Not_PreBool"),IsRange(G)));E=G.Enabled(E,G.Get(TEXT("BotTargetOption")),AimAllowed);E=G.Enabled(E,G.Get(TEXT("BotAimPoint")),AimAllowed);E=G.Enabled(E,G.Get(TEXT("BotRun")),G.Binary(TEXT("BooleanAND"),Allowed,RangeReady(G)));E=G.Enabled(E,G.Get(TEXT("BotTeamButton")),G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("BotCanChangeTeam"))));E=G.Enabled(E,G.Get(TEXT("BotRemove")),G.Binary(TEXT("BooleanAND"),Allowed,G.Get(TEXT("BotCanRemove"))));G.End(E);if(!Check(G,Errors))return false;
 }
 if(BindEvents){Graph G(P,StudioEvents(P));
  for(int I=0;I<12;++I){auto* Click=Bound(G,*RowName(TEXT("SetupRules"),I),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("CanOpen")));E=G.Guard(E,G.Get(*RowName(TEXT("SetupBot"),I)));E=G.Guard(E,G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),3));E=G.Guard(E,Equal(G,G.Get(TEXT("SetupPendingAction")),0));E=G.Set(E,TEXT("SetupPendingRevision"),G.Get(TEXT("SessionRevision")));E=G.Set(E,TEXT("SetupPendingToken"),G.Get(*RowName(TEXT("SetupToken"),I)));E=G.Set(E,TEXT("SetupPendingAction"),nullptr,TEXT("7"));G.Chain(E,G.Own(TEXT("OSPlus_RefreshSetup")));}
  for(bool Add:{false,true}){auto* Click=Bound(G,Add?TEXT("SetupAddBot"):TEXT("SetupSpawnTeamButton"),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("IsOpen")));E=G.Guard(E,G.IsKind(G.Get(TEXT("ActiveKind")),3));for(const TCHAR* N:{TEXT("CanOpen"),TEXT("SetupAllowed"),TEXT("SetupShared"),TEXT("SetupSpawnAllowed")})E=G.Guard(E,G.Get(N));E=G.Guard(E,Equal(G,G.Get(TEXT("SetupPendingAction")),0));
   if(Add){auto* Request=G.Own(TEXT("OSPlus_SetupRequest"));G.Lit(Request,TEXT("Action"),TEXT("8"));G.Lit(Request,TEXT("Token"),TEXT(""));G.Link(G.Get(TEXT("SetupSpawnTeam")),G.Pin(Request,TEXT("Value")));G.Chain(E,Request);}else{auto* Team=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));G.Lit(Team,TEXT("A"),TEXT("2"));G.Lit(Team,TEXT("B"),TEXT("1"));G.Link(Equal(G,G.Get(TEXT("SetupSpawnTeam")),1),G.Pin(Team,TEXT("bPickA")));E=G.Set(E,TEXT("SetupSpawnTeam"),Team->GetReturnValuePin());G.Chain(E,G.Own(TEXT("OSPlus_RefreshBotRosterControls")));}}
  for(int Kind=0;Kind<3;++Kind){const TCHAR* N=Kind==0?TEXT("BotAction"):Kind==1?TEXT("BotTargetOption"):TEXT("BotTriggerOption");const TCHAR* StateName=Kind==0?TEXT("BotActionSlot"):Kind==1?TEXT("BotTarget"):TEXT("BotTriggerChoice");int Maximum=Kind==0?3:Kind==1?2:7;auto* Click=Bound(G,N,TEXT("OnClicked"));auto* E=RuleEdit(G,G.Pin(Click,UEdGraphSchema_K2::PN_Then));if(Kind==1)E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),IsRange(G)));auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.Get(StateName),G.Pin(Add,TEXT("A")));G.Lit(Add,TEXT("B"),TEXT("1"));E=G.Set(E,StateName,SelectNumber(G,Equal(G,G.Get(StateName),Maximum),0,Add->GetReturnValuePin()));if(Kind==0){E=G.Set(E,TEXT("BotCoreEnterAvailable"),nullptr,TEXT("true"));E=G.Set(E,TEXT("BotCoreExitAvailable"),nullptr,TEXT("true"));E=G.Set(E,TEXT("BotRangeStatusValue"),G.ToString(Localized(G,TEXT("Range is checked when this rule is configured"),TEXT("O alcance é verificado ao configurar esta ação."))));}
   if(Kind==2){auto* Reactive=G.Call(UKismetMathLibrary::StaticClass(),TEXT("GreaterEqual_IntInt"));G.Link(G.Get(StateName),G.Pin(Reactive,TEXT("A")));G.Lit(Reactive,TEXT("B"),TEXT("2"));auto* Trigger=SelectNumber(G,Reactive->GetReturnValuePin(),2,G.Get(StateName));Trigger=SelectNumber(G,Equal(G,G.Get(StateName),6),3,Trigger);Trigger=SelectNumber(G,Equal(G,G.Get(StateName),7),4,Trigger);E=G.Set(E,TEXT("BotTrigger"),Trigger);auto* Slot=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Subtract_IntInt"));G.Link(G.Get(StateName),G.Pin(Slot,TEXT("A")));G.Lit(Slot,TEXT("B"),TEXT("2"));auto* Clamp=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));G.Link(Slot->GetReturnValuePin(),G.Pin(Clamp,TEXT("Value")));G.Lit(Clamp,TEXT("Min"),TEXT("0"));G.Lit(Clamp,TEXT("Max"),TEXT("3"));E=G.Set(E,TEXT("BotTriggerSlot"),Clamp->GetReturnValuePin());E=G.Set(E,TEXT("BotTarget"),SelectNumber(G,IsRange(G),1,G.Get(TEXT("BotTarget"))));E=G.Set(E,TEXT("BotReactionMs"),SelectNumber(G,Equal(G,G.Get(TEXT("BotTrigger")),4),0,G.Get(TEXT("BotReactionMs"))));E=G.Set(E,TEXT("BotDelay"),Seconds(G,G.Get(TEXT("BotReactionMs"))));}auto* Request=G.Own(TEXT("OSPlus_BotRequest"));G.Lit(Request,TEXT("Action"),TEXT("1"));G.Chain(E,Request);}
  for(bool Lead:{false,true})for(bool Plus:{false,true}){const TCHAR* StateName=Lead?TEXT("BotExitLeadMs"):TEXT("BotReactionMs");auto* Click=Bound(G,Lead?(Plus?TEXT("BotLeadPlus"):TEXT("BotLeadMinus")):(Plus?TEXT("BotDelayPlus"):TEXT("BotDelayMinus")),TEXT("OnClicked"));auto* E=RuleEdit(G,G.Pin(Click,UEdGraphSchema_K2::PN_Then));E=G.Guard(E,Lead?Equal(G,G.Get(TEXT("BotTrigger")),4):G.Binary(TEXT("BooleanAND"),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),4)),G.Unary(TEXT("Not_PreBool"),Equal(G,G.Get(TEXT("BotTrigger")),0))));auto* Add=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Add_IntInt"));G.Link(G.Get(StateName),G.Pin(Add,TEXT("A")));G.Lit(Add,TEXT("B"),Plus?TEXT("25"):TEXT("-25"));auto* Clamp=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Clamp"));G.Link(Add->GetReturnValuePin(),G.Pin(Clamp,TEXT("Value")));G.Lit(Clamp,TEXT("Min"),Lead?TEXT("25"):TEXT("0"));G.Lit(Clamp,TEXT("Max"),TEXT("10000"));E=G.Set(E,StateName,Clamp->GetReturnValuePin());E=G.Set(E,TEXT("BotDelay"),Seconds(G,G.Get(TEXT("BotReactionMs"))));auto* Request=G.Own(TEXT("OSPlus_BotRequest"));G.Lit(Request,TEXT("Action"),TEXT("1"));G.Chain(E,Request);}
  for(int I=0;I<2;++I){auto* Click=Bound(G,I?TEXT("BotStop"):TEXT("BotRun"),TEXT("OnClicked"));auto* Request=G.Own(TEXT("OSPlus_BotRequest"));G.Lit(Request,TEXT("Action"),I?TEXT("3"):TEXT("2"));G.Chain(G.Pin(Click,UEdGraphSchema_K2::PN_Then),Request);auto* Place=Bound(G,I?TEXT("BotAimPoint"):TEXT("BotPlace"),TEXT("OnClicked"));auto* Begin=G.Own(TEXT("OSPlus_BeginBotPlacement"));G.Lit(Begin,TEXT("Kind"),I?TEXT("5"):TEXT("4"));G.Chain(G.Pin(Place,UEdGraphSchema_K2::PN_Then),Begin);}
  for(bool Remove:{false,true}){auto* Click=Bound(G,Remove?TEXT("BotRemove"):TEXT("BotTeamButton"),TEXT("OnClicked"));auto* E=RuleEdit(G,G.Pin(Click,UEdGraphSchema_K2::PN_Then));E=G.Guard(E,G.Get(Remove?TEXT("BotCanRemove"):TEXT("BotCanChangeTeam")));if(!Remove){auto* Team=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectInt"));G.Lit(Team,TEXT("A"),TEXT("2"));G.Lit(Team,TEXT("B"),TEXT("1"));G.Link(Equal(G,G.Get(TEXT("BotTeam")),1),G.Pin(Team,TEXT("bPickA")));E=G.Set(E,TEXT("BotTeam"),Team->GetReturnValuePin());}auto* Request=G.Own(TEXT("OSPlus_BotRequest"));G.Lit(Request,TEXT("Action"),Remove?TEXT("8"):TEXT("7"));G.Chain(E,Request);}
  auto* Click=Bound(G,TEXT("BotPlacementSurface"),TEXT("OnClicked"));auto* E=G.Guard(G.Pin(Click,UEdGraphSchema_K2::PN_Then),G.Get(TEXT("BotPlacing")));E=G.Guard(E,G.Get(TEXT("BotShared")));E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC"))));auto* Hit=G.Call(APlayerController::StaticClass(),TEXT("GetHitResultUnderCursorByChannel"),G.Get(TEXT("SessionPC")));G.Lit(Hit,TEXT("TraceChannel"),TEXT("TraceTypeQuery1"));G.Lit(Hit,TEXT("bTraceComplex"),TEXT("false"));E=G.Chain(E,Hit);E=G.Guard(E,Hit->GetReturnValuePin());auto* Break=G.Call(UGameplayStatics::StaticClass(),TEXT("BreakHitResult"));G.Link(G.Pin(Hit,TEXT("HitResult")),G.Pin(Break,TEXT("Hit")));auto* Vec=G.Call(UKismetMathLibrary::StaticClass(),TEXT("BreakVector"));G.Link(G.Pin(Break,TEXT("Location")),G.Pin(Vec,TEXT("InVec")));for(const TCHAR* Axis:{TEXT("X"),TEXT("Y"),TEXT("Z")})E=G.Set(E,*(FString(TEXT("BotPending"))+Axis),G.Pin(Vec,Axis));E=G.Chain(E,G.Own(TEXT("OSPlus_CancelBotPlacement")));E=G.Visible(E,G.Get(TEXT("Popover")),TEXT("Visible"));auto* Request=G.Own(TEXT("OSPlus_BotRequest"));G.Link(G.Get(TEXT("BotPlacementKind")),G.Pin(Request,TEXT("Action")));E=G.Chain(E,Request);G.Chain(E,G.Own(TEXT("OSPlus_RestorePickerFocus")));if(!Check(G,Errors))return false;
 }
 return Append(P,TEXT("OSPlus_RefreshDesktop"),TEXT("OSPlus_RefreshBotRules"),Errors)&&Append(P,TEXT("OSPlus_RefreshSetup"),TEXT("OSPlus_RefreshBotRules"),Errors)&&Append(P,TEXT("OSPlus_SetFonts"),TEXT("OSPlus_BotFonts"),Errors)&&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_CancelBotPlacement"),Errors)&&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ClearBotIntent"),Errors)&&Append(P,TEXT("OSPlus_Close"),TEXT("OSPlus_ClearBotSpawn"),Errors);
}
bool StudioFixture(UWidgetBlueprint* P,UUserWidget* W,FString& Errors,int32& Passed){
 auto Check=[&](bool OK,const TCHAR* N){if(OK)++Passed;else Errors+=FString(N)+TEXT("; ");};
 auto B=[&](const TCHAR* N,bool V){auto* F=FindFProperty<FBoolProperty>(P->GeneratedClass,N);if(F)F->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing "))+N;};
 auto I=[&](const TCHAR* N,int32 V){if(auto* IntField=FindFProperty<FIntProperty>(P->GeneratedClass,N))IntField->SetPropertyValue_InContainer(W,V);else if(auto* ByteField=FindFProperty<FByteProperty>(P->GeneratedClass,N))ByteField->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing "))+N;};
 auto Get=[&](const TCHAR* N){auto* F=FindFProperty<FIntProperty>(P->GeneratedClass,N);if(!F){Errors+=FString(TEXT("missing "))+N;return -1;}return F->GetPropertyValue_InContainer(W);};
 auto Call=[&](const TCHAR* N){auto* F=W->FindFunction(N);if(!F){Errors+=FString(TEXT("missing "))+N;return;}FStructOnScope Params(F);W->ProcessEvent(F,Params.GetStructMemory());};
 auto Click=[&](const TCHAR* N){auto* Button=Cast<UButton>(W->WidgetTree->FindWidget(N));if(Button)Button->OnClicked.Broadcast();else Errors+=FString(TEXT("missing button "))+N;};
 auto Enabled=[&](const TCHAR* N){auto* Button=Cast<UButton>(W->WidgetTree->FindWidget(N));return Button&&Button->GetIsEnabled();};
 auto Label=[&](const TCHAR* N){auto* Text=Cast<UTextBlock>(W->WidgetTree->FindWidget(N));return Text?Text->GetText().ToString():FString();};
 B(TEXT("IsOpen"),true);B(TEXT("CanOpen"),true);B(TEXT("SetupAllowed"),true);B(TEXT("SetupShared"),true);B(TEXT("SetupSpawnAllowed"),true);I(TEXT("ActiveKind"),3);I(TEXT("SetupSpawnTeam"),2);I(TEXT("SetupPendingAction"),0);Call(TEXT("OSPlus_RefreshSetup"));
 Check(Enabled(TEXT("SetupAddBot"))&&Enabled(TEXT("SetupSpawnTeamButton")),TEXT("host Add Bot controls enabled"));Click(TEXT("SetupSpawnTeamButton"));Check(Get(TEXT("SetupSpawnTeam"))==1&&Get(TEXT("SetupPendingAction"))==0,TEXT("spawn team is only a native draft"));Click(TEXT("SetupAddBot"));Check(Get(TEXT("SetupPendingAction"))==8&&Get(TEXT("SetupPendingValue"))==1,TEXT("Add Bot emits character selection request with team"));Call(TEXT("OSPlus_ClearSetupIntent"));
 B(TEXT("SetupShared"),false);Call(TEXT("OSPlus_RefreshSetup"));Check(!Enabled(TEXT("SetupAddBot")),TEXT("guest Add Bot disabled"));Click(TEXT("SetupAddBot"));Check(Get(TEXT("SetupPendingAction"))==0,TEXT("forged guest Add Bot refused"));B(TEXT("SetupShared"),true);B(TEXT("SetupSpawnAllowed"),false);Click(TEXT("SetupAddBot"));Check(Get(TEXT("SetupPendingAction"))==0,TEXT("capacity blocks Add Bot before selection"));
 I(TEXT("ActiveKind"),6);B(TEXT("BotAllowed"),true);B(TEXT("BotShared"),true);B(TEXT("BotCanChangeTeam"),true);B(TEXT("BotCanRemove"),false);B(TEXT("BotSpawnMode"),false);I(TEXT("BotTeam"),2);I(TEXT("BotPendingAction"),0);I(TEXT("BotTrigger"),0);Call(TEXT("OSPlus_RefreshBotRules"));Click(TEXT("BotTeamButton"));Check(Get(TEXT("BotPendingAction"))==7&&Get(TEXT("BotPendingTeam"))==1,TEXT("bot team intent is scoped and explicit"));Call(TEXT("OSPlus_ClearBotIntent"));Click(TEXT("BotRemove"));Check(Get(TEXT("BotPendingAction"))==0&&!Enabled(TEXT("BotRemove")),TEXT("unsupported individual removal remains guarded"));B(TEXT("BotCanRemove"),true);Call(TEXT("OSPlus_RefreshBotRules"));Click(TEXT("BotRemove"));Check(Get(TEXT("BotPendingAction"))==8,TEXT("supported selected bot removal emits intent"));Call(TEXT("OSPlus_ClearBotIntent"));
 I(TEXT("BotTriggerChoice"),5);I(TEXT("BotReactionMs"),125);I(TEXT("BotTarget"),0);Click(TEXT("BotTriggerOption"));Check(Get(TEXT("BotTrigger"))==3&&Get(TEXT("BotTarget"))==1&&Get(TEXT("BotPendingAction"))==1,TEXT("core entry selects range trigger and Core aim"));Call(TEXT("OSPlus_ClearBotIntent"));Check(!Enabled(TEXT("BotTargetOption"))&&!Enabled(TEXT("BotAimPoint")),TEXT("range aim is fixed to Core"));Click(TEXT("BotTargetOption"));Check(Get(TEXT("BotTarget"))==1&&Get(TEXT("BotPendingAction"))==0,TEXT("forged range aim change refused"));Click(TEXT("BotTriggerOption"));Check(Get(TEXT("BotTrigger"))==4&&Get(TEXT("BotReactionMs"))==0&&Get(TEXT("BotPendingReactionMs"))==0,TEXT("exit warning clears reaction timing"));Call(TEXT("OSPlus_ClearBotIntent"));Check(W->WidgetTree->FindWidget(TEXT("BotDelayRow"))->GetVisibility()==ESlateVisibility::Collapsed&&W->WidgetTree->FindWidget(TEXT("BotLeadRow"))->GetVisibility()==ESlateVisibility::Visible,TEXT("exit warning exposes advance instead of reaction"));Check(Label(TEXT("BotRunLabel"))==TEXT("ARM ONCE"),TEXT("range trigger uses Arm"));
 B(TEXT("BotCoreExitAvailable"),false);Call(TEXT("OSPlus_RefreshBotRules"));Check(!Enabled(TEXT("BotRun")),TEXT("unsupported native range disables Arm"));Click(TEXT("BotRun"));Check(Get(TEXT("BotPendingAction"))==0,TEXT("forged unsupported range Arm rejected"));Click(TEXT("BotAction"));Check(FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotCoreEnterAvailable"))->GetPropertyValue_InContainer(W)&&FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotCoreExitAvailable"))->GetPropertyValue_InContainer(W)&&Get(TEXT("BotPendingAction"))==1,TEXT("new action resets stale range capability while requesting validation"));Check(!Enabled(TEXT("BotRun"))&&Label(TEXT("BotRangeStatus")).Contains(TEXT("checked")),TEXT("new action still waits for the configuration mailbox before Arm"));Call(TEXT("OSPlus_ClearBotIntent"));B(TEXT("BotCoreExitAvailable"),false);I(TEXT("BotExitLeadMs"),150);Click(TEXT("BotLeadPlus"));Check(Get(TEXT("BotExitLeadMs"))==175&&Get(TEXT("BotPendingExitLeadMs"))==175,TEXT("advance is programmable in milliseconds"));Call(TEXT("OSPlus_ClearBotIntent"));I(TEXT("BotExitLeadMs"),25);Click(TEXT("BotLeadMinus"));Check(Get(TEXT("BotExitLeadMs"))==25&&Get(TEXT("BotPendingExitLeadMs"))==25,TEXT("exit advance cannot reach an impossible zero warning"));Call(TEXT("OSPlus_ClearBotIntent"));Click(TEXT("BotDelayPlus"));Check(Get(TEXT("BotReactionMs"))==0&&Get(TEXT("BotPendingAction"))==0,TEXT("hidden reaction stepper cannot change exit warning"));B(TEXT("BotCoreExitAvailable"),true);Call(TEXT("OSPlus_RefreshBotRules"));Click(TEXT("BotRun"));Check(Get(TEXT("BotPendingAction"))==2&&Get(TEXT("BotPendingReactionMs"))==0,TEXT("supported range Arm emits one valid intent"));Call(TEXT("OSPlus_ClearBotIntent"));
 I(TEXT("BotTrigger"),3);I(TEXT("BotReactionMs"),125);Click(TEXT("BotDelayPlus"));Check(Get(TEXT("BotPendingReactionMs"))==150,TEXT("reaction uses native millisecond steps"));Call(TEXT("OSPlus_ClearBotIntent"));I(TEXT("BotTrigger"),0);B(TEXT("BotSpawnMode"),true);I(TEXT("BotTeam"),2);if(auto* Name=FindFProperty<FStrProperty>(P->GeneratedClass,TEXT("BotName")))Name->SetPropertyValue_InContainer(W,TEXT("Juliette"));Call(TEXT("OSPlus_RefreshBotRules"));Check(Label(TEXT("BotPlacementHintLabel")).Contains(TEXT("Juliette · Team 2")),TEXT("spawn placement hint includes character and team"));Click(TEXT("BotRun"));Click(TEXT("BotRemove"));Check(Get(TEXT("BotPendingAction"))==0,TEXT("spawn draft cannot run or remove existing bots"));Call(TEXT("OSPlus_Close"));Check(!FindFProperty<FBoolProperty>(P->GeneratedClass,TEXT("BotSpawnMode"))->GetPropertyValue_InContainer(W)&&Get(TEXT("BotPendingAction"))==0,TEXT("native close cancels spawn and pending action"));
 TMap<FName,int32> Counts;TArray<UEdGraph*> Graphs;P->GetAllGraphs(Graphs);for(auto* G:Graphs)for(auto& N:G->Nodes)if(auto* E=Cast<UK2Node_ComponentBoundEvent>(N.Get()))if(E->ComponentPropertyName.ToString().StartsWith(TEXT("Bot"))||E->ComponentPropertyName==TEXT("SetupAddBot"))Counts.FindOrAdd(E->ComponentPropertyName)++;bool Unique=true;for(auto& Pair:Counts)if(Pair.Value!=1)Unique=false;Check(Unique,TEXT("studio authoring never duplicates native button bindings"));return Errors.IsEmpty();
}

}
FString UOSPlusPracticeBotUIAuthoringLibrary::AddPracticeBotUI(){using namespace PracticeBotUI;auto* P=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker"));if(!P)return TEXT("ERROR: saved Practice picker unavailable");FString Errors;bool Existing=FindGraph(P,TEXT("OSPlus_SetBotState"))!=nullptr;if(!Tree(P,Errors))return TEXT("ERROR: ")+Errors;if(!Existing)DeclareAll(P);if(!StudioTree(P,Errors))return TEXT("ERROR: ")+Errors;DeclareStudio(P);ClearStudioEvents(P);if(!Compile(P,Errors)||!Functions(P,Errors,true)||!Compile(P,Errors)||!Save(P))return TEXT("ERROR: ")+Errors;return TEXT("PASS: bot studio roster, range timing and direct map placement saved");}
FString UOSPlusPracticeBotUIAuthoringLibrary::TestPracticeBotUI(){using namespace PracticeBotUI;auto* P=LoadObject<UWidgetBlueprint>(nullptr,TEXT("/Game/Mods/OSPlusPracticeUI/WBP_PracticePicker.WBP_PracticePicker"));if(!P||!P->GeneratedClass)return TEXT("ERROR: saved Practice picker unavailable");FString Errors;int32 Passed=0;auto Check=[&](bool OK,const TCHAR* Name){if(OK)++Passed;else Errors+=FString(Name)+TEXT("; ");};auto* W=NewObject<UUserWidget>(GetTransientPackage(),P->GeneratedClass);if(!W||!W->Initialize())return TEXT("ERROR: fixture initialization");auto B=[&](const TCHAR* N,bool V){auto* F=FindFProperty<FBoolProperty>(P->GeneratedClass,N);if(F)F->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing "))+N;};auto I=[&](const TCHAR* N,int32 V){auto* F=FindFProperty<FIntProperty>(P->GeneratedClass,N);if(F)F->SetPropertyValue_InContainer(W,V);else Errors+=FString(TEXT("missing "))+N;};auto Call=[&](const TCHAR* N){auto* F=W->FindFunction(N);if(!F){Errors+=FString(TEXT("missing "))+N;return;}FStructOnScope Params(F);W->ProcessEvent(F,Params.GetStructMemory());};auto Action=[&](){auto* F=FindFProperty<FIntProperty>(P->GeneratedClass,TEXT("BotPendingAction"));return F?F->GetPropertyValue_InContainer(W):-1;};auto* Panel=W->WidgetTree->FindWidget(TEXT("BotRulesPanel"));auto* Run=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("BotRun")));auto* Stop=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("BotStop")));auto* Place=Cast<UButton>(W->WidgetTree->FindWidget(TEXT("BotPlace")));if(!Panel||!Run||!Stop||!Place)return TEXT("ERROR: bot panel tree missing");B(TEXT("IsOpen"),true);B(TEXT("CanOpen"),true);B(TEXT("BotAllowed"),true);B(TEXT("BotShared"),true);B(TEXT("CanChooseCharacter"),false);B(TEXT("CanChooseAwakening"),false);B(TEXT("CanChooseMap"),false);I(TEXT("SessionRevision"),12);
 {auto* Navigate=W->FindFunction(TEXT("OSPlus_Navigate"));if(!Navigate)return TEXT("ERROR: native Navigate fixture missing");FStructOnScope Params(Navigate);auto* Kind=FindFProperty<FByteProperty>(Navigate,TEXT("Kind"));if(!Kind)return TEXT("ERROR: native Navigate.Kind fixture missing");Kind->SetPropertyValue_InContainer(Params.GetStructMemory(),6);W->ProcessEvent(Navigate,Params.GetStructMemory());}
 Check(FindFProperty<FByteProperty>(P->GeneratedClass,TEXT("ActiveKind"))->GetPropertyValue_InContainer(W)==6,TEXT("native Navigate accepts bot page without catalog capabilities"));Check(Panel->GetVisibility()==ESlateVisibility::Visible,TEXT("native navigation shows bot panel"));Check(W->WidgetTree->FindWidget(TEXT("PickerBody"))->GetVisibility()==ESlateVisibility::Collapsed&&W->WidgetTree->FindWidget(TEXT("NoResults"))->GetVisibility()==ESlateVisibility::Collapsed,TEXT("bot page removes empty catalog space"));Run->OnClicked.Broadcast();Check(Action()==2,TEXT("Run emits one scoped intent"));Stop->OnClicked.Broadcast();Check(Action()==2,TEXT("busy mailbox prevents overwrite"));Call(TEXT("OSPlus_ClearBotIntent"));Check(Action()==0,TEXT("intent cleared"));B(TEXT("BotShared"),false);Call(TEXT("OSPlus_RefreshBotRules"));Check(!Run->GetIsEnabled()&&!Place->GetIsEnabled(),TEXT("guest panel read only"));Run->OnClicked.Broadcast();Check(Action()==0,TEXT("forged guest click rejected"));B(TEXT("BotShared"),true);B(TEXT("IsOpen"),false);Run->OnClicked.Broadcast();Check(Action()==0,TEXT("closed panel rejects commands"));for(int N=0;N<12;++N)Check(W->WidgetTree->FindWidget(*RowName(TEXT("SetupRules"),N))!=nullptr,TEXT("roster rules button"));TArray<UEdGraph*> Graphs;P->GetAllGraphs(Graphs);bool RuntimeOnly=true;for(auto* G:Graphs)for(const auto& Node:G->Nodes)if(auto* C=Cast<UK2Node_CallFunction>(Node.Get()))if(auto* F=C->GetTargetFunction())if(F->GetOuterUClass()->GetPathName().Contains(TEXT("OSPlusDebugAuthoring")))RuntimeOnly=false;Check(RuntimeOnly,TEXT("cooked graphs contain no editor runtime calls"));StudioFixture(P,W,Errors,Passed);return Errors.IsEmpty()?FString::Printf(TEXT("PASS: %d bot UI checks"),Passed):TEXT("ERROR: ")+Errors;}




#include "OSPlusPracticeScenarioUI.inl"
#include "OSPlusPracticeUIOverlay.inl"
