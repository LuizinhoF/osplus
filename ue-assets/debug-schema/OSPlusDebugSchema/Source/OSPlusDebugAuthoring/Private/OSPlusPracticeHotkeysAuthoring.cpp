#include "OSPlusPracticeHotkeysAuthoringLibrary.h"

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
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ScaleBox.h"
#include "Components/ScaleBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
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
#include "K2Node_FormatText.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_MacroInstance.h"
#include "K2Node_MakeStruct.h"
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
#include "Styling/CoreStyle.h"
#include "InputCoreTypes.h"
#include "UObject/SavePackage.h"
#include "UObject/StructOnScope.h"
#include "WidgetBlueprint.h"
#include "Blueprint/WidgetBlueprintGeneratedClass.h"
#include "Widgets/Input/SInputKeySelector.h"
#include "Widgets/Input/SButton.h"

#include "Components/InputKeySelector.h"
#include "K2Node_InputKey.h"
#include "Engine/InputKeyDelegateBinding.h"
#include "Editor.h"

// Stock Engine Actor and UMG widget only; no native runtime module.
namespace PracticeHotkeys
{
const TCHAR* Root=TEXT("/Game/Mods/OSPlusPracticeUI/Input/");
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
    UEdGraphPin* LiteralText(const TCHAR* Value)
    { auto* C=Call(UKismetTextLibrary::StaticClass(),TEXT("Conv_StringToText")); Lit(C,TEXT("InString"),Value); return C->GetReturnValuePin(); }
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
UK2Node_ComponentBoundEvent* Bound(Graph& G,const TCHAR* WidgetName,const TCHAR* EventName)
{
    auto* Property=FindFProperty<FObjectProperty>(G.BP->SkeletonGeneratedClass,WidgetName);
    auto* Delegate=Property?FindFProperty<FMulticastDelegateProperty>(Property->PropertyClass,EventName):nullptr;
    if(!Property || !Delegate) { G.OK=false; G.Errors+=FString(TEXT("Missing widget event "))+WidgetName+TEXT(".")+EventName+TEXT("; "); return nullptr; }
    FGraphNodeCreator<UK2Node_ComponentBoundEvent> C(*G.G); auto* E=C.CreateNode(); E->InitializeComponentBoundEventParams(Property,Delegate); C.Finalize(); return E;
}
FEdGraphPinType Key() { return Type(UEdGraphSchema_K2::PC_Struct,FKey::StaticStruct()); }
FEdGraphPinType Chord() { return Type(UEdGraphSchema_K2::PC_Struct,FInputChord::StaticStruct()); }
// Append navigation after the existing gameplay shortcuts. The order is also
// the publication order in practice_hotkeys.lua.
constexpr int32 MenuStart = 7;
const TCHAR* KeyNames[]={
    TEXT("Key1"),TEXT("Key2"),TEXT("Key3"),TEXT("Key4"),TEXT("Key5"),TEXT("Key6"),TEXT("Key7"),
    TEXT("Key8"),TEXT("Key9"),TEXT("Key10"),TEXT("Key11"),TEXT("Key12"),TEXT("Key13"),TEXT("Key14")};
struct ShortcutLabel { const TCHAR* En; const TCHAR* Pt; const TCHAR* TipEn; const TCHAR* TipPt; };
const ShortcutLabel Shortcuts[]={
    {TEXT("Reset cooldowns"),TEXT("Reiniciar recargas"),TEXT("Reset your cooldowns."),TEXT("Reinicia suas recargas.")},
    {TEXT("Fill energy"),TEXT("Encher energia"),TEXT("Fill your energy."),TEXT("Enche sua energia.")},
    {TEXT("Respawn Core"),TEXT("Reposicionar Núcleo"),TEXT("Host only. Respawn the Core."),TEXT("Somente anfitrião. Reposiciona o Núcleo.")},
    {TEXT("Switch team"),TEXT("Trocar de time"),TEXT("Switch your team."),TEXT("Troca seu time.")},
    {TEXT("Start setup"),TEXT("Iniciar cenário"),TEXT("Host only. Start the paused setup and all armed bots."),TEXT("Somente anfitrião. Inicia o cenário pausado e os bots preparados.")},
    {TEXT("Stop all bots"),TEXT("Parar todos os bots"),TEXT("Host only. Stop bot actions and keep playing."),TEXT("Somente anfitrião. Interrompe as ações dos bots sem pausar o treino.")},
    {TEXT("Retry setup"),TEXT("Repetir cenário"),TEXT("Host only. Restore the checkpoint and play, or pause if selected."),TEXT("Somente anfitrião. Restaura o cenário e inicia ou pausa conforme sua escolha.")},
    {TEXT("Strikers"),TEXT("Personagens"),TEXT("Change your striker."),TEXT("Troque seu personagem.")},
    {TEXT("Awakenings"),TEXT("Despertares"),TEXT("Choose your awakenings."),TEXT("Escolha seus despertares.")},
    {TEXT("Maps"),TEXT("Mapas"),TEXT("Host only. Choose a map."),TEXT("Somente anfitrião. Escolha o mapa.")},
    {TEXT("Edit bots"),TEXT("Editar bots"),TEXT("Host only. Edit the selected bot's actions and timing."),TEXT("Somente anfitrião. Edite as ações do bot selecionado e quando executá-las.")},
    {TEXT("Set up"),TEXT("Configurar treino"),TEXT("Set your level. The host can adjust all levels and placement."),TEXT("Escolha seu nível. O anfitrião pode ajustar os níveis e as posições de todos.")},
    {TEXT("Drills"),TEXT("Exercícios"),TEXT("Host only. Choose a drill."),TEXT("Somente anfitrião. Escolha um exercício.")},
    {TEXT("Practice controls"),TEXT("Controles de treino"),TEXT("Show or hide practice controls during play."),TEXT("Mostra ou oculta os controles de treino durante o jogo.")}
};
static_assert(UE_ARRAY_COUNT(Shortcuts)==UE_ARRAY_COUNT(KeyNames),"Every Practice shortcut needs localized labels");
template<typename Callback> void ForEachSettingsText(Callback Apply)
{
    Apply(TEXT("Title"),false);
    Apply(TEXT("MenusTitle"),false);
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){
        Apply(*FString::Printf(TEXT("Label%d"),I+1),false);
        Apply(*FString::Printf(TEXT("Feedback%d"),I+1),true);
    }
}

bool ActorGraph(UBlueprint* BP,FString& Errors)
{
    State(BP,TEXT("Active"),Bool(),TEXT("false")); State(BP,TEXT("Epoch"),Int(),TEXT("0"));
    State(BP,TEXT("SessionPC"),Obj(APlayerController::StaticClass()));
    for(auto* N:KeyNames) State(BP,N,Key());
    Declare(BP,TEXT("OSPlus_Configure"),{{TEXT("Controller"),Obj(APlayerController::StaticClass())},{TEXT("ScopeEpoch"),Int()}});
    Declare(BP,TEXT("OSPlus_SetKeys"),{
        {TEXT("InKey1"),Key()},{TEXT("InKey2"),Key()},{TEXT("InKey3"),Key()},{TEXT("InKey4"),Key()},{TEXT("InKey5"),Key()},{TEXT("InKey6"),Key()},{TEXT("InKey7"),Key()},
        {TEXT("InKey8"),Key()},{TEXT("InKey9"),Key()},{TEXT("InKey10"),Key()},{TEXT("InKey11"),Key()},{TEXT("InKey12"),Key()},{TEXT("InKey13"),Key()},{TEXT("InKey14"),Key()}});
    Declare(BP,TEXT("OSPlus_Stop"),{});
    Declare(BP,TEXT("OSPlus_HotkeyPressed"),{{TEXT("PressedKey"),Key()},{TEXT("ScopeEpoch"),Int()}});
    if(!Compile(BP,Errors)) return false;
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_Configure"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Controller"))));
        E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("Active"))));
        auto* EpochZero=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt"));
        G.Link(G.Get(TEXT("Epoch")),G.Pin(EpochZero,TEXT("A"))); G.Lit(EpochZero,TEXT("B"),TEXT("0")); E=G.Guard(E,EpochZero->GetReturnValuePin());
        auto* Positive=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Greater_IntInt"));
        G.Link(G.In(TEXT("ScopeEpoch")),G.Pin(Positive,TEXT("A"))); G.Lit(Positive,TEXT("B"),TEXT("0")); E=G.Guard(E,Positive->GetReturnValuePin());
        E=G.Guard(E,G.Call(APlayerController::StaticClass(),TEXT("IsLocalController"),G.In(TEXT("Controller")))->GetReturnValuePin());
        auto* Owner=G.Call(AActor::StaticClass(),TEXT("GetOwner"),G.Self);
        E=G.Guard(E,G.Binary(TEXT("EqualEqual_ObjectObject"),Owner->GetReturnValuePin(),G.In(TEXT("Controller"))));
        E=G.Set(E,TEXT("SessionPC"),G.In(TEXT("Controller"))); E=G.Set(E,TEXT("Epoch"),G.In(TEXT("ScopeEpoch")));
        E=G.Set(E,TEXT("Active"),nullptr,TEXT("true")); auto* Enable=G.Call(AActor::StaticClass(),TEXT("EnableInput"),G.Self);
        G.Link(G.Get(TEXT("SessionPC")),G.Pin(Enable,TEXT("PlayerController"))); G.End(G.Chain(E,Enable)); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetKeys"))); auto* E=G.Start();
        for(auto* N:KeyNames) E=G.Set(E,N,G.In(*(FString(TEXT("In"))+N)));
        G.End(E); if(!Check(G,Errors)) return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_Stop"))); auto* E=G.Set(G.Start(),TEXT("Active"),nullptr,TEXT("false"));
        auto* Disable=G.Call(AActor::StaticClass(),TEXT("DisableInput"),G.Self);
        G.Link(G.Get(TEXT("SessionPC")),G.Pin(Disable,TEXT("PlayerController"))); E=G.Chain(E,Disable);
        G.End(G.Chain(E,G.Call(AActor::StaticClass(),TEXT("K2_DestroyActor"),G.Self))); if(!Check(G,Errors)) return false;
    }
    { Graph G(BP,FindGraph(BP,TEXT("OSPlus_HotkeyPressed"))); G.End(G.Start()); }
    auto* Events=FBlueprintEditorUtils::CreateNewGraph(BP,TEXT("PracticeInputEvents"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddUbergraphPage(BP,Events); Graph G(BP,Events);
    FGraphNodeCreator<UK2Node_InputKey> C(*Events); auto* Input=C.CreateNode(); Input->InputKey=EKeys::AnyKey;
    // Lua resolves the complete chord and keeps gameplay actions off during setup.
    Input->bConsumeInput=false; Input->bExecuteWhenPaused=true; Input->bOverrideParentBinding=false; C.Finalize();
    auto* E=G.Guard(Input->GetPressedPin(),G.Get(TEXT("Active")));
    E=G.Guard(E,G.Valid(G.Get(TEXT("SessionPC"))));
    E=G.Guard(E,G.Call(APlayerController::StaticClass(),TEXT("IsLocalController"),G.Get(TEXT("SessionPC")))->GetReturnValuePin());
    auto* Owner=G.Call(AActor::StaticClass(),TEXT("GetOwner"),G.Self);
    E=G.Guard(E,G.Binary(TEXT("EqualEqual_ObjectObject"),Owner->GetReturnValuePin(),G.Get(TEXT("SessionPC"))));
    for(auto* N:KeyNames)
    {
        auto* Equal=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));
        G.Link(G.Pin(Input,TEXT("Key")),G.Pin(Equal,TEXT("A"))); G.Link(G.Get(N),G.Pin(Equal,TEXT("B")));
        auto* B=G.Branch(E,Equal->GetReturnValuePin()); auto* Call=G.Own(TEXT("OSPlus_HotkeyPressed"));
        G.Link(G.Pin(Input,TEXT("Key")),G.Pin(Call,TEXT("PressedKey"))); G.Link(G.Get(TEXT("Epoch")),G.Pin(Call,TEXT("ScopeEpoch")));
        G.Chain(B->GetThenPin(),Call); E=B->GetElsePin();
    }
    if(!Check(G,Errors)) return false;
    auto* Defaults=BP->GeneratedClass->GetDefaultObject<AActor>(); Defaults->PrimaryActorTick.bCanEverTick=false;
    Defaults->SetReplicates(false); Defaults->AutoReceiveInput=EAutoReceiveInput::Disabled; Defaults->InputPriority=0;
    return Compile(BP,Errors);
}

template<class T> T* Widget(UWidgetTree* TTree,const TCHAR* Name)
{ auto* W=TTree->ConstructWidget<T>(T::StaticClass(),Name); W->bIsVariable=true; return W; }
UTextBlock* Label(UWidgetTree* Tree,const TCHAR* Name,const TCHAR* Text,int32 Size)
{ auto* W=Widget<UTextBlock>(Tree,Name); W->SetText(FText::FromString(Text)); W->SetFont(FCoreStyle::GetDefaultFontStyle(TEXT("Bold"),Size)); W->SetColorAndOpacity(FLinearColor::White); return W; }
bool SettingsStyle(UWidgetBlueprint* BP)
{
    // These are fallback typography/layout defaults only. The owned section
    // receives the actual current native row fonts and button brushes before
    // Slate construction through OSPlus_ApplyNativeStyle.
    const FLinearColor Ink(.03434f,.040915f,.07036f), Outline(.846873f,.854993f,.887923f);
    ForEachSettingsText([&](const TCHAR* Name,bool) {
        auto* Text=CastChecked<UTextBlock>(BP->WidgetTree->FindWidget(Name));
        auto Font=Text->GetFont();Font.OutlineSettings.OutlineSize=2;Font.OutlineSettings.OutlineColor=Outline;Text->SetFont(Font);Text->SetColorAndOpacity(Ink);
    });
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I) {
        auto* Selector=Cast<UInputKeySelector>(BP->WidgetTree->FindWidget(KeyNames[I]));auto* Clear=Cast<UButton>(BP->WidgetTree->FindWidget(*FString::Printf(TEXT("Clear%d"),I+1)));
        auto* Width=Cast<USizeBox>(BP->WidgetTree->FindWidget(*FString::Printf(TEXT("Width%d"),I+1)));if(!Selector||!Clear||!Width)return false;
        Selector->TextStyle.SetColorAndOpacity(Outline);Selector->TextStyle.Font.OutlineSettings.OutlineSize=2;Selector->TextStyle.Font.OutlineSettings.OutlineColor=Ink;Selector->TextStyle.Font.Size=20;
        Selector->Margin=FMargin(10);Width->SetMinDesiredHeight(80);Clear->SetVisibility(ESlateVisibility::Hidden);
        auto* KeyText=Cast<UTextBlock>(BP->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyText%d"),I+1)));if(!KeyText)return false;
        KeyText->SetFont(Selector->TextStyle.Font);KeyText->SetColorAndOpacity(Outline);
    }
    return true;
}
void SettingsTree(UWidgetBlueprint* BP)
{
    auto* T=BP->WidgetTree.Get(); auto* Box=Widget<UVerticalBox>(T,TEXT("PracticeKeys")); T->RootWidget=Box;
    auto* Title=Label(T,TEXT("Title"),TEXT("PRACTICE SHORTCUTS"),22); Box->AddChildToVerticalBox(Title)->SetPadding(FMargin(0,24,0,8));
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I)
    {
        if(I==MenuStart){
            auto* Menus=Label(T,TEXT("MenusTitle"),TEXT("PRACTICE MENUS"),22);
            Box->AddChildToVerticalBox(Menus)->SetPadding(FMargin(0,24,0,8));
        }
        // Match the native 25% label and three key columns. Use one binding
        // for this action and give immediate feedback beside it.
        auto* Row=Widget<UGridPanel>(T,*FString::Printf(TEXT("Row%d"),I+1));Row->SetColumnFill(0,.25f);Row->SetColumnFill(1,.75f);Box->AddChild(Row);
        auto* L=Label(T,*FString::Printf(TEXT("Label%d"),I+1),Shortcuts[I].En,22);L->SetJustification(ETextJustify::Right);L->SetAutoWrapText(true);
        auto* LS=Row->AddChildToGrid(L,0,0);LS->SetVerticalAlignment(VAlign_Center);LS->SetPadding(FMargin(0,0,14,0));
        auto* Columns=Widget<UUniformGridPanel>(T,*FString::Printf(TEXT("Columns%d"),I+1));Columns->SetMinDesiredSlotWidth(200);Row->AddChildToGrid(Columns,0,1);
        auto* Width=Widget<USizeBox>(T,*FString::Printf(TEXT("Width%d"),I+1));Width->SetMinDesiredHeight(80);
        auto* FirstSlot=Columns->AddChildToUniformGrid(Width,0,0);FirstSlot->SetHorizontalAlignment(HAlign_Fill);FirstSlot->SetVerticalAlignment(VAlign_Center);
        for(int32 Column=1;Column<3;++Column){auto* Space=Widget<USizeBox>(T,*FString::Printf(TEXT("Unused%d_%d"),I+1,Column));Space->SetVisibility(ESlateVisibility::HitTestInvisible);auto* Slot=Columns->AddChildToUniformGrid(Space,0,Column);Slot->SetHorizontalAlignment(HAlign_Fill);}
        // Keep wrapped feedback out of the key column desired width.
        auto* FeedbackLayer=Widget<UCanvasPanel>(T,*FString::Printf(TEXT("FeedbackLayer%d"),I+1));
        FeedbackLayer->SetVisibility(ESlateVisibility::HitTestInvisible);
        Row->AddChildToGrid(FeedbackLayer,0,1)->SetLayer(1);
        auto* FeedbackBox=Widget<UHorizontalBox>(T,*FString::Printf(TEXT("FeedbackBox%d"),I+1));
        auto* FeedbackSlot=FeedbackLayer->AddChildToCanvas(FeedbackBox);
        FeedbackSlot->SetAnchors(FAnchors(1.f/3.f,0,1,1));FeedbackSlot->SetOffsets(FMargin(20,0,6,0));
        auto* Feedback=Label(T,*FString::Printf(TEXT("Feedback%d"),I+1),TEXT(""),16);Feedback->SetAutoWrapText(true);
        auto* TextCell=FeedbackBox->AddChildToHorizontalBox(Feedback);
        TextCell->SetVerticalAlignment(VAlign_Center);TextCell->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        auto* Cell=Widget<UCanvasPanel>(T,*FString::Printf(TEXT("Cell%d"),I+1));Width->AddChild(Cell);
        auto* Selector=Widget<UInputKeySelector>(T,KeyNames[I]); Selector->SetAllowGamepadKeys(false); Selector->SetAllowModifierKeys(true);
        Selector->Margin=FMargin(10); Selector->SetNoKeySpecifiedText(FText::FromString(TEXT("Unbound")));
        Selector->TextStyle.SetFont(FCoreStyle::GetDefaultFontStyle(TEXT("Bold"),20));
        auto* KeySlot=Cell->AddChildToCanvas(Selector);KeySlot->SetAnchors(FAnchors(0,0,1,1));KeySlot->SetOffsets(FMargin(45,0,-5,0));
        // The stock key selector fills its STextBlock vertically. Match native
        // WBP_KeyBindingEntry's centered, down-only ScaleBox instead; the
        // selector remains the sole interactive capture surface underneath.
        auto* KeyScale=Widget<UScaleBox>(T,*FString::Printf(TEXT("KeyTextScale%d"),I+1));KeyScale->SetStretchDirection(EStretchDirection::DownOnly);KeyScale->SetVisibility(ESlateVisibility::HitTestInvisible);
        auto* KeyText=Label(T,*FString::Printf(TEXT("KeyText%d"),I+1),TEXT("Unbound"),20);KeyText->SetVisibility(ESlateVisibility::HitTestInvisible);KeyText->SetJustification(ETextJustify::Center);
        auto* TextSlot=CastChecked<UScaleBoxSlot>(KeyScale->AddChild(KeyText));TextSlot->SetHorizontalAlignment(HAlign_Center);TextSlot->SetVerticalAlignment(VAlign_Center);
        auto* ScaleSlot=Cell->AddChildToCanvas(KeyScale);ScaleSlot->SetAnchors(FAnchors(0,0,1,1));ScaleSlot->SetOffsets(FMargin(55,10,5,10));ScaleSlot->SetZOrder(1);
        auto* Clear=Widget<UButton>(T,*FString::Printf(TEXT("Clear%d"),I+1));
        Clear->SetToolTipText(FText::FromString(TEXT("Clear shortcut")));Clear->SetVisibility(ESlateVisibility::Hidden);
        auto* ClearSlot=Cell->AddChildToCanvas(Clear);ClearSlot->SetAnchors(FAnchors(0,.5f));ClearSlot->SetAlignment(FVector2D(0,.5f));ClearSlot->SetSize(FVector2D(50,50));ClearSlot->SetZOrder(1);
    }
    SettingsStyle(BP);
}
UEdGraphPin* RefreshKeyText(Graph& G,UEdGraphPin* Exec,int32 Index)
{
    auto* Refresh=G.Own(TEXT("OSPlus_RefreshKeyText"));G.Link(G.Get(KeyNames[Index]),G.Pin(Refresh,TEXT("Selector")));G.Link(G.Get(*FString::Printf(TEXT("KeyText%d"),Index+1)),G.Pin(Refresh,TEXT("Display")));return G.Chain(Exec,Refresh);
}
UEdGraphPin* ShortChordText(Graph& G,UEdGraphPin* ChordValue,UEdGraphPin* KeyValue)
{
    // The stock formatter exposes only long key names to BP. A valid modifier
    // key has no base-key text, so this fresh chord yields its native localized
    // modifier prefix without changing the selected chord or replacing strings.
    FGraphNodeCreator<UK2Node_MakeStruct> MC(*G.G);auto* Prefix=MC.CreateNode();Prefix->StructType=FInputChord::StaticStruct();MC.Finalize();
    G.Lit(Prefix,TEXT("Key"),*EKeys::LeftShift.ToString());
    for(auto* Flag:{TEXT("bShift"),TEXT("bCtrl"),TEXT("bAlt"),TEXT("bCmd")})G.Link(BreakField(G,FInputChord::StaticStruct(),ChordValue,Flag),G.Pin(Prefix,Flag));
    auto* Modifiers=G.Call(UKismetInputLibrary::StaticClass(),TEXT("InputChord_GetDisplayName"));G.Link(G.Pin(Prefix,FInputChord::StaticStruct()->GetFName()),G.Pin(Modifiers,TEXT("Key")));
    auto* KeyText=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_GetDisplayName"));G.Link(KeyValue,G.Pin(KeyText,TEXT("Key")));G.Lit(KeyText,TEXT("bLongDisplayName"),TEXT("false"));
    FGraphNodeCreator<UK2Node_FormatText> FC(*G.G);auto* Format=FC.CreateNode();FC.Finalize();G.Lit(Format,TEXT("Format"),TEXT("{Modifiers}{Key}"));
    G.Link(Modifiers->GetReturnValuePin(),G.Pin(Format,TEXT("Modifiers")));G.Link(KeyText->GetReturnValuePin(),G.Pin(Format,TEXT("Key")));return G.Pin(Format,TEXT("Result"));
}
bool SettingsCapturePreview(UWidgetBlueprint* BP,FString& Errors)
{
    auto* Native=UUserWidget::StaticClass()->FindFunctionByName(TEXT("OnPreviewKeyDown"));if(!Native){Errors+=TEXT("Missing native key preview signature; ");return false;}
    auto* Function=FBlueprintEditorUtils::CreateNewGraph(BP,TEXT("OnPreviewKeyDown"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP,Function,false,UUserWidget::StaticClass());Graph G(BP,Function);
    auto* Unhandled=G.Call(UWidgetBlueprintLibrary::StaticClass(),TEXT("Unhandled"));G.Link(Unhandled->GetReturnValuePin(),G.Pin(G.Result,UEdGraphSchema_K2::PN_ReturnValue));
    auto* Active=G.Call(UKismetMathLibrary::StaticClass(),TEXT("Greater_IntInt"));G.Link(G.Get(TEXT("CaptureActionIndex")),G.Pin(Active,TEXT("A")));auto* E=G.Guard(G.Start(),Active->GetReturnValuePin());
    E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("SettingBindings"))));
    auto* KeyEvent=G.In(TEXT("InKeyEvent"));auto* KeyValue=G.Call(UKismetInputLibrary::StaticClass(),TEXT("GetKey"));G.Link(KeyEvent,G.Pin(KeyValue,TEXT("Input")));
    auto* Escape=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));G.Link(KeyValue->GetReturnValuePin(),G.Pin(Escape,TEXT("A")));G.Lit(Escape,TEXT("B"),*EKeys::Escape.ToString());auto* Cancel=G.Branch(E,Escape->GetReturnValuePin());
    G.End(G.Set(Cancel->GetThenPin(),TEXT("PendingChordValid"),nullptr,TEXT("false")));E=Cancel->GetElsePin();
    E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("PendingChordValid"))));
    for(auto* Predicate:{TEXT("Key_IsModifierKey"),TEXT("Key_IsGamepadKey")}){auto* Call=G.Call(UKismetInputLibrary::StaticClass(),Predicate);G.Link(KeyValue->GetReturnValuePin(),G.Pin(Call,TEXT("Key")));E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),Call->GetReturnValuePin()));}
    auto* Repeat=G.Call(UKismetInputLibrary::StaticClass(),TEXT("InputEvent_IsRepeat"));G.Link(KeyEvent,G.Pin(Repeat,TEXT("Input")));E=G.Guard(E,G.Unary(TEXT("Not_PreBool"),Repeat->GetReturnValuePin()));
    FGraphNodeCreator<UK2Node_MakeStruct> MC(*Function);auto* ChordNode=MC.CreateNode();ChordNode->StructType=FInputChord::StaticStruct();MC.Finalize();G.Link(KeyValue->GetReturnValuePin(),G.Pin(ChordNode,TEXT("Key")));
    const TCHAR* Flags[]={TEXT("bShift"),TEXT("bCtrl"),TEXT("bAlt"),TEXT("bCmd")};const TCHAR* Predicates[]={TEXT("InputEvent_IsShiftDown"),TEXT("InputEvent_IsControlDown"),TEXT("InputEvent_IsAltDown"),TEXT("InputEvent_IsCommandDown")};
    for(int32 I=0;I<4;++I){auto* Modifier=G.Call(UKismetInputLibrary::StaticClass(),Predicates[I]);G.Link(KeyEvent,G.Pin(Modifier,TEXT("Input")));G.Link(Modifier->GetReturnValuePin(),G.Pin(ChordNode,Flags[I]));}
    E=G.Set(E,TEXT("PendingChord"),G.Pin(ChordNode,FInputChord::StaticStruct()->GetFName()));E=G.Set(E,TEXT("PendingActionIndex"),G.Get(TEXT("CaptureActionIndex")));G.End(G.Set(E,TEXT("PendingChordValid"),nullptr,TEXT("true")));
    return Check(G,Errors);
}
bool SettingsGraph(UWidgetBlueprint* BP,FString& Errors)
{
    SettingsTree(BP); State(BP,TEXT("SettingBindings"),Bool(),TEXT("false"));
    State(BP,TEXT("NativeStyleApplied"),Bool(),TEXT("false"));State(BP,TEXT("SettingsStyleRevision"),Int(),TEXT("4"));
    State(BP,TEXT("CaptureActionIndex"),Int(),TEXT("0"));State(BP,TEXT("PendingActionIndex"),Int(),TEXT("0"));State(BP,TEXT("PendingChordValid"),Bool(),TEXT("false"));State(BP,TEXT("PendingChord"),Chord());State(BP,TEXT("ResolvedChord"),Chord());
    Declare(BP,TEXT("OSPlus_SetBindings"),{
        {TEXT("Binding1"),Chord()},{TEXT("Binding2"),Chord()},{TEXT("Binding3"),Chord()},{TEXT("Binding4"),Chord()},{TEXT("Binding5"),Chord()},{TEXT("Binding6"),Chord()},{TEXT("Binding7"),Chord()},
        {TEXT("Binding8"),Chord()},{TEXT("Binding9"),Chord()},{TEXT("Binding10"),Chord()},{TEXT("Binding11"),Chord()},{TEXT("Binding12"),Chord()},{TEXT("Binding13"),Chord()},{TEXT("Binding14"),Chord()}});
    Declare(BP,TEXT("OSPlus_BindingRequested"),{{TEXT("ActionIndex"),Int()},{TEXT("SelectedChord"),Chord()}});
    Declare(BP,TEXT("OSPlus_BindingCapture"),{{TEXT("ActionIndex"),Int()},{TEXT("Selecting"),Bool()}});
    Declare(BP,TEXT("OSPlus_SetStatus"),{{TEXT("Message"),Str()},{TEXT("ActionIndex"),Int()}});
    Declare(BP,TEXT("OSPlus_SetLanguage"),{{TEXT("Portuguese"),Bool()}});
    Declare(BP,TEXT("OSPlus_SetFont"),{{TEXT("FontObject"),Obj(UObject::StaticClass())}});
    auto Boolean=Bool();
    Declare(BP,TEXT("OSPlus_ApplyNativeStyle"),{{TEXT("LabelTemplate"),Obj(UTextBlock::StaticClass())},{TEXT("KeyTemplate"),Obj(UTextBlock::StaticClass())},{TEXT("BindTemplate"),Obj(UButton::StaticClass())},{TEXT("ClearTemplate"),Obj(UButton::StaticClass())}},&Boolean);
    Declare(BP,TEXT("OSPlus_SetClearState"),{{TEXT("Target"),Obj(UWidget::StaticClass())},{TEXT("HasBinding"),Bool()}});
    Declare(BP,TEXT("OSPlus_RefreshKeyText"),{{TEXT("Selector"),Obj(UInputKeySelector::StaticClass())},{TEXT("Display"),Obj(UTextBlock::StaticClass())}});
    Declare(BP,TEXT("OSPlus_AcceptBinding"),{{TEXT("ActionIndex"),Int()},{TEXT("Selector"),Obj(UInputKeySelector::StaticClass())},{TEXT("Display"),Obj(UTextBlock::StaticClass())},{TEXT("SelectedChord"),Chord()}});
    Declare(BP,TEXT("OSPlus_UIFeedback"),{{TEXT("Cue"),Int()}});
    if(!Compile(BP,Errors)) return false;
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_RefreshKeyText")));auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("Selector"))));E=G.Guard(E,G.Valid(G.In(TEXT("Display"))));
        auto SetDisplay=[&G](UEdGraphPin* Exec,UEdGraphPin* Value){auto* Set=G.Call(UTextBlock::StaticClass(),TEXT("SetText"),G.In(TEXT("Display")));G.Link(Value,G.Pin(Set,TEXT("InText")));G.End(G.Chain(Exec,Set));};
        auto* Selecting=G.Call(UInputKeySelector::StaticClass(),TEXT("GetIsSelectingKey"),G.In(TEXT("Selector")));auto* Capture=G.Branch(E,Selecting->GetReturnValuePin());
        SetDisplay(Capture->GetThenPin(),G.Get(TEXT("KeySelectionText"),UInputKeySelector::StaticClass(),G.In(TEXT("Selector"))));
        auto* Selected=G.Get(TEXT("SelectedKey"),UInputKeySelector::StaticClass(),G.In(TEXT("Selector")));auto* SelectedKey=BreakField(G,FInputChord::StaticStruct(),Selected,TEXT("Key"));
        auto* ValidKey=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_IsValid"));G.Link(SelectedKey,G.Pin(ValidKey,TEXT("Key")));auto* Bound=G.Branch(Capture->GetElsePin(),ValidKey->GetReturnValuePin());
        SetDisplay(Bound->GetElsePin(),G.Get(TEXT("NoKeySpecifiedText"),UInputKeySelector::StaticClass(),G.In(TEXT("Selector"))));
        auto* IsModifier=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_IsModifierKey"));G.Link(SelectedKey,G.Pin(IsModifier,TEXT("Key")));auto* Modifier=G.Branch(Bound->GetThenPin(),IsModifier->GetReturnValuePin());
        auto* KeyName=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_GetDisplayName"));G.Link(SelectedKey,G.Pin(KeyName,TEXT("Key")));SetDisplay(Modifier->GetThenPin(),KeyName->GetReturnValuePin());
        SetDisplay(Modifier->GetElsePin(),ShortChordText(G,Selected,SelectedKey));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetClearState")));auto* B=G.Branch(G.Start(),G.In(TEXT("HasBinding")));
        G.End(G.Visible(B->GetThenPin(),G.In(TEXT("Target")),TEXT("Visible")));G.End(G.Visible(B->GetElsePin(),G.In(TEXT("Target")),TEXT("Hidden")));
        if(!Check(G,Errors))return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetBindings"))); auto* E=G.Set(G.Start(),TEXT("SettingBindings"),nullptr,TEXT("true"));E=G.Set(E,TEXT("PendingChordValid"),nullptr,TEXT("false"));
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I) {
            auto* ChordValue=G.In(*FString::Printf(TEXT("Binding%d"),I+1));auto* N=G.Call(UInputKeySelector::StaticClass(),TEXT("SetSelectedKey"),G.Get(KeyNames[I]));G.Link(ChordValue,G.Pin(N,TEXT("InSelectedKey")));E=G.Chain(E,N);
            auto* ValidKey=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_IsValid"));G.Link(BreakField(G,FInputChord::StaticStruct(),ChordValue,TEXT("Key")),G.Pin(ValidKey,TEXT("Key")));
            auto* Clear=G.Own(TEXT("OSPlus_SetClearState"));G.Link(G.Get(*FString::Printf(TEXT("Clear%d"),I+1)),G.Pin(Clear,TEXT("Target")));G.Link(ValidKey->GetReturnValuePin(),G.Pin(Clear,TEXT("HasBinding")));E=G.Chain(E,Clear);
            E=RefreshKeyText(G,E,I);
        }
        G.End(G.Set(E,TEXT("SettingBindings"),nullptr,TEXT("false"))); if(!Check(G,Errors)) return false;
    }
    for(auto* Fn:{TEXT("OSPlus_BindingRequested"),TEXT("OSPlus_BindingCapture"),TEXT("OSPlus_UIFeedback")}) { Graph G(BP,FindGraph(BP,Fn)); G.End(G.Start()); }
    {
        // UInputKeySelector resolves on key-up. Preserve the complete chord
        // seen at the first non-modifier key-down, including when a modifier
        // is released first. Display correction is guarded against feedback.
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_AcceptBinding")));auto* E=G.Guard(G.Start(),G.Unary(TEXT("Not_PreBool"),G.Get(TEXT("SettingBindings"))));
        E=G.Guard(E,G.Valid(G.In(TEXT("Selector"))));
        auto* Same=G.Binary(TEXT("EqualEqual_IntInt"),G.Get(TEXT("PendingActionIndex")),G.In(TEXT("ActionIndex")));
        auto* IncomingKey=BreakField(G,FInputChord::StaticStruct(),G.In(TEXT("SelectedChord")),TEXT("Key"));auto* PendingKey=BreakField(G,FInputChord::StaticStruct(),G.Get(TEXT("PendingChord")),TEXT("Key"));
        auto* SameKey=G.Call(UKismetInputLibrary::StaticClass(),TEXT("EqualEqual_KeyKey"));G.Link(IncomingKey,G.Pin(SameKey,TEXT("A")));G.Link(PendingKey,G.Pin(SameKey,TEXT("B")));
        auto* ModifierRelease=G.Call(UKismetInputLibrary::StaticClass(),TEXT("Key_IsModifierKey"));G.Link(IncomingKey,G.Pin(ModifierRelease,TEXT("Key")));
        // Focus loss has no selection callback. Its inert latch must never
        // replace a later clear/unbind or mouse selection with canceled input.
        auto* KeyboardCompletion=G.Binary(TEXT("BooleanOR"),SameKey->GetReturnValuePin(),ModifierRelease->GetReturnValuePin());auto* Pending=G.Branch(E,G.Binary(TEXT("BooleanAND"),G.Binary(TEXT("BooleanAND"),G.Get(TEXT("PendingChordValid")),Same),KeyboardCompletion));
        auto* FromPending=G.Set(Pending->GetThenPin(),TEXT("ResolvedChord"),G.Get(TEXT("PendingChord")));auto* FromSelection=G.Set(Pending->GetElsePin(),TEXT("ResolvedChord"),G.In(TEXT("SelectedChord")));
        auto* Reset=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(G.X,0),G.G,TEXT("PendingChordValid"),BP->SkeletonGeneratedClass);G.X+=180;G.Lit(Reset,TEXT("PendingChordValid"),TEXT("false"));G.Link(FromPending,Reset->GetExecPin());G.Link(FromSelection,Reset->GetExecPin());
        E=G.Set(Reset->GetThenPin(),TEXT("SettingBindings"),nullptr,TEXT("true"));auto* Set=G.Call(UInputKeySelector::StaticClass(),TEXT("SetSelectedKey"),G.In(TEXT("Selector")));G.Link(G.Get(TEXT("ResolvedChord")),G.Pin(Set,TEXT("InSelectedKey")));E=G.Set(G.Chain(E,Set),TEXT("SettingBindings"),nullptr,TEXT("false"));
        auto* Refresh=G.Own(TEXT("OSPlus_RefreshKeyText"));G.Link(G.In(TEXT("Selector")),G.Pin(Refresh,TEXT("Selector")));G.Link(G.In(TEXT("Display")),G.Pin(Refresh,TEXT("Display")));E=G.Chain(E,Refresh);
        auto* Notify=G.Own(TEXT("OSPlus_BindingRequested"));G.Link(G.In(TEXT("ActionIndex")),G.Pin(Notify,TEXT("ActionIndex")));G.Link(G.Get(TEXT("ResolvedChord")),G.Pin(Notify,TEXT("SelectedChord")));G.End(G.Chain(E,Notify));if(!Check(G,Errors))return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetStatus")));auto* E=G.Start();
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){
            auto* Same=G.Call(UKismetMathLibrary::StaticClass(),TEXT("EqualEqual_IntInt"));
            G.Link(G.In(TEXT("ActionIndex")),G.Pin(Same,TEXT("A")));G.Lit(Same,TEXT("B"),*FString::FromInt(I+1));
            auto* Value=G.Call(UKismetMathLibrary::StaticClass(),TEXT("SelectString"));
            G.Link(G.In(TEXT("Message")),G.Pin(Value,TEXT("A")));G.Link(Same->GetReturnValuePin(),G.Pin(Value,TEXT("bPickA")));
            E=G.SetText(E,*FString::Printf(TEXT("Feedback%d"),I+1),G.FromString(Value->GetReturnValuePin()));
        }
        G.End(E);if(!Check(G,Errors))return false;
    }
    {
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetLanguage"))); auto* B=G.Branch(G.Start(),G.In(TEXT("Portuguese")));
        for(int32 Lang=0;Lang<2;++Lang)
        {
            auto* E=Lang?B->GetThenPin():B->GetElsePin();
            E=G.SetText(E,TEXT("Title"),G.LiteralText(Lang?TEXT("ATALHOS DE TREINO"):TEXT("PRACTICE SHORTCUTS")));
            E=G.SetText(E,TEXT("MenusTitle"),G.LiteralText(Lang?TEXT("MENUS DE TREINO"):TEXT("PRACTICE MENUS")));
            for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I)
            {
                const auto& Row=Shortcuts[I];
                E=G.SetText(E,*FString::Printf(TEXT("Label%d"),I+1),G.LiteralText(Lang?Row.Pt:Row.En));
                auto* Clear=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),G.Get(*FString::Printf(TEXT("Clear%d"),I+1)));G.Link(G.LiteralText(Lang?TEXT("Limpar atalho"):TEXT("Clear shortcut")),G.Pin(Clear,TEXT("InToolTipText")));E=G.Chain(E,Clear);
                auto* Empty=G.Call(UInputKeySelector::StaticClass(),TEXT("SetNoKeySpecifiedText"),G.Get(KeyNames[I])); G.Lit(Empty,TEXT("InNoKeySpecifiedText"),Lang?TEXT("Sem atalho"):TEXT("Unbound")); E=G.Chain(E,Empty);
                auto* Prompt=G.Call(UInputKeySelector::StaticClass(),TEXT("SetKeySelectionText"),G.Get(KeyNames[I]));G.Lit(Prompt,TEXT("InKeySelectionText"),Lang?TEXT("Pressione uma tecla"):TEXT("Press a key"));E=G.Chain(E,Prompt);
                for(auto* Target:{G.Get(KeyNames[I]),G.Get(*FString::Printf(TEXT("Label%d"),I+1))}){auto* Tip=G.Call(UWidget::StaticClass(),TEXT("SetToolTipText"),Target);G.Link(G.LiteralText(Lang?Row.TipPt:Row.TipEn),G.Pin(Tip,TEXT("InToolTipText")));E=G.Chain(E,Tip);}
                E=RefreshKeyText(G,E,I);
            }
            G.End(E);
        }
        if(!Check(G,Errors)) return false;
    }
    {
        // Set before the section is attached/takes its Slate widget. Its native
        // selector style has no reflected live style setter in UE5.1.
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_SetFont"))); auto* E=G.Guard(G.Start(),G.Valid(G.In(TEXT("FontObject"))));
        ForEachSettingsText([&](const TCHAR* Name,bool) { E=FontForText(G,E,Name,G.In(TEXT("FontObject"))); });
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I)E=FontForText(G,E,*FString::Printf(TEXT("KeyText%d"),I+1),G.In(TEXT("FontObject")));
        for(auto* Name:KeyNames)
        {
            auto* W=G.Get(Name); auto* Style=G.Get(TEXT("TextStyle"),UInputKeySelector::StaticClass(),W);
            auto* Original=BreakField(G,FTextBlockStyle::StaticStruct(),Style,TEXT("Font")); UEdGraphPin* Font=nullptr;
            E=ChangeFont(G,E,Original,G.In(TEXT("FontObject")),Font); auto* Set=Fields(G,FTextBlockStyle::StaticStruct(),{TEXT("Font")});
            G.Link(E,G.Pin(Set,UEdGraphSchema_K2::PN_Execute)); G.Link(Style,G.Pin(Set,TEXT("StructRef"))); G.Link(Font,G.Pin(Set,TEXT("Font")));
            E=G.Set(G.Pin(Set,UEdGraphSchema_K2::PN_Then),TEXT("TextStyle"),G.Pin(Set,TEXT("StructOut")),nullptr,UInputKeySelector::StaticClass(),W);
        }
        G.End(E); if(!Check(G,Errors)) return false;
    }
    {
        // Copy presentation only from the current native Controls row. Never
        // bind its callbacks or touch its input actions/mapping context.
        // UInputKeySelector styles must be assigned before its Slate is built.
        Graph G(BP,FindGraph(BP,TEXT("OSPlus_ApplyNativeStyle")));auto* E=G.Set(G.Start(),TEXT("NativeStyleApplied"),nullptr,TEXT("false"));
        for(auto* Template:{TEXT("LabelTemplate"),TEXT("KeyTemplate"),TEXT("BindTemplate"),TEXT("ClearTemplate")})E=G.Guard(E,G.Valid(G.In(Template)));
        ForEachSettingsText([&](const TCHAR* Name,bool Feedback){
            auto* W=G.Get(Name);auto* Font=G.Call(UTextBlock::StaticClass(),TEXT("SetFont"),W);G.Link(G.Get(TEXT("Font"),UTextBlock::StaticClass(),G.In(TEXT("LabelTemplate"))),G.Pin(Font,TEXT("InFontInfo")));E=G.Chain(E,Font);
            auto* Color=G.Call(UTextBlock::StaticClass(),TEXT("SetColorAndOpacity"),W);G.Link(G.Get(TEXT("ColorAndOpacity"),UTextBlock::StaticClass(),G.In(TEXT("LabelTemplate"))),G.Pin(Color,TEXT("InColorAndOpacity")));E=G.Chain(E,Color);
            if(Feedback){
                auto* Smaller=Fields(G,FSlateFontInfo::StaticStruct(),{TEXT("Size")});G.Link(E,G.Pin(Smaller,UEdGraphSchema_K2::PN_Execute));G.Link(G.Get(TEXT("Font"),UTextBlock::StaticClass(),W),G.Pin(Smaller,TEXT("StructRef")));G.Lit(Smaller,TEXT("Size"),TEXT("16"));
                auto* SetFont=G.Call(UTextBlock::StaticClass(),TEXT("SetFont"),W);G.Link(G.Pin(Smaller,TEXT("StructOut")),G.Pin(SetFont,TEXT("InFontInfo")));E=G.Chain(G.Pin(Smaller,UEdGraphSchema_K2::PN_Then),SetFont);
            }
        });
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){
            auto* W=G.Get(KeyNames[I]);E=G.Set(E,TEXT("WidgetStyle"),G.Get(TEXT("WidgetStyle"),UButton::StaticClass(),G.In(TEXT("BindTemplate"))),nullptr,UInputKeySelector::StaticClass(),W);
            auto* Style=Fields(G,FTextBlockStyle::StaticStruct(),{TEXT("Font"),TEXT("ColorAndOpacity")});G.Link(E,G.Pin(Style,UEdGraphSchema_K2::PN_Execute));G.Link(G.Get(TEXT("TextStyle"),UInputKeySelector::StaticClass(),W),G.Pin(Style,TEXT("StructRef")));
            G.Link(G.Get(TEXT("Font"),UTextBlock::StaticClass(),G.In(TEXT("KeyTemplate"))),G.Pin(Style,TEXT("Font")));G.Link(G.Get(TEXT("ColorAndOpacity"),UTextBlock::StaticClass(),G.In(TEXT("KeyTemplate"))),G.Pin(Style,TEXT("ColorAndOpacity")));
            E=G.Set(G.Pin(Style,UEdGraphSchema_K2::PN_Then),TEXT("TextStyle"),G.Pin(Style,TEXT("StructOut")),nullptr,UInputKeySelector::StaticClass(),W);
            auto* Display=G.Get(*FString::Printf(TEXT("KeyText%d"),I+1));auto* DisplayFont=G.Call(UTextBlock::StaticClass(),TEXT("SetFont"),Display);G.Link(G.Get(TEXT("Font"),UTextBlock::StaticClass(),G.In(TEXT("KeyTemplate"))),G.Pin(DisplayFont,TEXT("InFontInfo")));E=G.Chain(E,DisplayFont);
            auto* DisplayColor=G.Call(UTextBlock::StaticClass(),TEXT("SetColorAndOpacity"),Display);G.Link(G.Get(TEXT("ColorAndOpacity"),UTextBlock::StaticClass(),G.In(TEXT("KeyTemplate"))),G.Pin(DisplayColor,TEXT("InColorAndOpacity")));E=G.Chain(E,DisplayColor);
            auto* Clear=G.Call(UButton::StaticClass(),TEXT("SetStyle"),G.Get(*FString::Printf(TEXT("Clear%d"),I+1)));G.Link(G.Get(TEXT("WidgetStyle"),UButton::StaticClass(),G.In(TEXT("ClearTemplate"))),G.Pin(Clear,TEXT("InStyle")));E=G.Chain(E,Clear);
        }
        G.End(G.Set(E,TEXT("NativeStyleApplied"),nullptr,TEXT("true")),G.Get(TEXT("NativeStyleApplied")));if(!Check(G,Errors))return false;
    }
    auto* Events=FBlueprintEditorUtils::CreateNewGraph(BP,TEXT("PracticeBindingEvents"),UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass()); FBlueprintEditorUtils::AddUbergraphPage(BP,Events);
    Graph G(BP,Events);
    FGraphNodeCreator<UK2Node_Event> ConstructCreator(*Events);auto* Construct=ConstructCreator.CreateNode();Construct->EventReference.SetExternalMember(TEXT("Construct"),UUserWidget::StaticClass());Construct->bOverrideFunction=true;ConstructCreator.Finalize();
    auto* ConstructExec=G.Set(G.Pin(Construct,UEdGraphSchema_K2::PN_Then),TEXT("CaptureActionIndex"),nullptr,TEXT("0"));ConstructExec=G.Set(ConstructExec,TEXT("PendingChordValid"),nullptr,TEXT("false"));
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){auto* Hide=G.Call(UInputKeySelector::StaticClass(),TEXT("SetTextBlockVisibility"),G.Get(KeyNames[I]));G.Lit(Hide,TEXT("InVisibility"),TEXT("Hidden"));ConstructExec=RefreshKeyText(G,G.Chain(ConstructExec,Hide),I);}
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I)
    {
        auto* Changed=Bound(G,KeyNames[I],TEXT("OnKeySelected"));auto* Accept=G.Own(TEXT("OSPlus_AcceptBinding"));G.Lit(Accept,TEXT("ActionIndex"),*FString::FromInt(I+1));G.Link(G.Get(KeyNames[I]),G.Pin(Accept,TEXT("Selector")));G.Link(G.Get(*FString::Printf(TEXT("KeyText%d"),I+1)),G.Pin(Accept,TEXT("Display")));G.Link(G.Pin(Changed,TEXT("SelectedKey")),G.Pin(Accept,TEXT("SelectedChord")));G.Chain(RefreshKeyText(G,G.Pin(Changed,UEdGraphSchema_K2::PN_Then),I),Accept);
        auto* Capture=Bound(G,KeyNames[I],TEXT("OnIsSelectingKeyChanged")); auto* Selecting=G.Call(UInputKeySelector::StaticClass(),TEXT("GetIsSelectingKey"),G.Get(KeyNames[I]));
        auto* CaptureState=G.Branch(RefreshKeyText(G,G.Pin(Capture,UEdGraphSchema_K2::PN_Then),I),Selecting->GetReturnValuePin());auto* Begin=G.Set(CaptureState->GetThenPin(),TEXT("CaptureActionIndex"),nullptr,*FString::FromInt(I+1));Begin=G.Set(Begin,TEXT("PendingChordValid"),nullptr,TEXT("false"));auto* End=G.Set(CaptureState->GetElsePin(),TEXT("CaptureActionIndex"),nullptr,TEXT("0"));
        // React only to entering capture, never to a refreshed key display,
        // a cancelled chord or the programmatic update after a successful bind.
        auto* SelectCue=G.Own(TEXT("OSPlus_UIFeedback"));G.Lit(SelectCue,TEXT("Cue"),TEXT("3"));
        Begin=G.Chain(Begin,SelectCue);
        auto* CaptureNotify=G.Own(TEXT("OSPlus_BindingCapture")); G.Lit(CaptureNotify,TEXT("ActionIndex"),*FString::FromInt(I+1)); G.Link(Selecting->GetReturnValuePin(),G.Pin(CaptureNotify,TEXT("Selecting")));G.Chain(Begin,CaptureNotify);G.Chain(End,CaptureNotify);
        const FString ClearName=FString::Printf(TEXT("Clear%d"),I+1);
        auto* Hover=Bound(G,*ClearName,TEXT("OnHovered"));
        auto* HoverCue=G.Own(TEXT("OSPlus_UIFeedback"));G.Lit(HoverCue,TEXT("Cue"),TEXT("1"));
        auto* Enabled=G.Call(UWidget::StaticClass(),TEXT("GetIsEnabled"),G.Get(*ClearName));
        G.Chain(G.Guard(G.Pin(Hover,UEdGraphSchema_K2::PN_Then),Enabled->GetReturnValuePin()),HoverCue);
        auto* Clear=Bound(G,*ClearName,TEXT("OnClicked"));
        auto* ClearCue=G.Own(TEXT("OSPlus_UIFeedback"));G.Lit(ClearCue,TEXT("Cue"),TEXT("2"));
        auto* ClearNotify=G.Own(TEXT("OSPlus_BindingRequested"));G.Lit(ClearNotify,TEXT("ActionIndex"),*FString::FromInt(I+1));
        G.Chain(G.Chain(G.Pin(Clear,UEdGraphSchema_K2::PN_Then),ClearCue),ClearNotify);
    }
    FGraphNodeCreator<UK2Node_Event> DestructCreator(*Events);auto* Destruct=DestructCreator.CreateNode();Destruct->EventReference.SetExternalMember(TEXT("Destruct"),UUserWidget::StaticClass());Destruct->bOverrideFunction=true;DestructCreator.Finalize();
    G.Set(G.Set(G.Pin(Destruct,UEdGraphSchema_K2::PN_Then),TEXT("CaptureActionIndex"),nullptr,TEXT("0")),TEXT("PendingChordValid"),nullptr,TEXT("false"));
    if(!Check(G,Errors)||!SettingsCapturePreview(BP,Errors)) return false;
    return Compile(BP,Errors);
}
bool Save(UBlueprint* BP)
{ return UEditorLoadingAndSavingUtils::SavePackages({BP->GetOutermost()},true); }
} // namespace PracticeHotkeys

FString UOSPlusPracticeHotkeysAuthoringLibrary::CreatePracticeHotkeys()
{
    using namespace PracticeHotkeys;
    if(FPackageName::DoesPackageExist(FString(Root)+TEXT("BP_PracticeHotkeyInput")) || FPackageName::DoesPackageExist(FString(Root)+TEXT("WBP_PracticeHotkeySettings"))) {
        return UpgradePracticeBotHotkeys();
    }
    auto* Actor=Make(TEXT("BP_PracticeHotkeyInput"),false); auto* UI=Cast<UWidgetBlueprint>(Make(TEXT("WBP_PracticeHotkeySettings"),true)); FString Errors;
    if(!Actor || !UI || !ActorGraph(Actor,Errors) || !SettingsGraph(UI,Errors)) return TEXT("ERROR: ")+Errors;
    if(!Save(Actor) || !Save(UI)) return TEXT("ERROR: hotkey asset save failed");
    return TestPracticeHotkeys();
}

FString UOSPlusPracticeHotkeysAuthoringLibrary::UpgradePracticeBotHotkeys()
{
    using namespace PracticeHotkeys;
    auto* Actor=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("BP_PracticeHotkeyInput.BP_PracticeHotkeyInput")));
    auto* UI=LoadObject<UWidgetBlueprint>(nullptr,*(FString(Root)+TEXT("WBP_PracticeHotkeySettings.WBP_PracticeHotkeySettings")));
    if(!Actor||!UI)return TEXT("ERROR: existing shortcut assets unavailable");
    auto* LastKey=KeyNames[UE_ARRAY_COUNT(KeyNames)-1];
    if(FindFProperty<FStructProperty>(Actor->GeneratedClass,LastKey)&&UI->WidgetTree->FindWidget(LastKey))return UpgradePracticeHotkeySettings();
    // These two assets are wholly owned by this authorer. Regenerate their
    // input graphs in place while preserving the mount paths and all
    // existing action indices. User chords remain in the independent INI.
    for(auto* BP:{Actor,static_cast<UBlueprint*>(UI)}) {
        const auto Functions=BP->FunctionGraphs;for(const auto& G:Functions)FBlueprintEditorUtils::RemoveGraph(BP,G.Get());
        const auto Events=BP->UbergraphPages;for(const auto& G:Events)FBlueprintEditorUtils::RemoveGraph(BP,G.Get());
        const auto Variables=BP->NewVariables;for(const auto& V:Variables)FBlueprintEditorUtils::RemoveMemberVariable(BP,V.VarName);
    }
    auto* Previous=UI->WidgetTree.Get();if(!Previous)return TEXT("ERROR: shortcut widget tree unavailable");
    Previous->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
    UI->WidgetTree=NewObject<UWidgetTree>(UI,TEXT("WidgetTree"),RF_Transactional);
    FString Errors;
    if(!ActorGraph(Actor,Errors)||!SettingsGraph(UI,Errors)||!Save(Actor)||!Save(UI))return TEXT("ERROR: bot shortcut upgrade failed; ")+Errors;
    return TestPracticeHotkeys();
}

FString UOSPlusPracticeHotkeysAuthoringLibrary::UpgradePracticeHotkeySettings()
{
    using namespace PracticeHotkeys;
    auto* Actor=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("BP_PracticeHotkeyInput.BP_PracticeHotkeyInput")));
    if(!Actor)return TEXT("ERROR: existing shortcut input unavailable");
    // Upgrade the retained input graph without recreating any binding or style.
    if(!FindFProperty<FStructProperty>(Actor->GeneratedClass,KeyNames[UE_ARRAY_COUNT(KeyNames)-1]))return UpgradePracticeBotHotkeys();
    UK2Node_InputKey* PausedInput=nullptr;int32 InputCount=0;
    for(const auto& Page:Actor->UbergraphPages)for(const auto& Node:Page->Nodes)if(auto* Input=Cast<UK2Node_InputKey>(Node.Get())) {
        PausedInput=Input;++InputCount;
    }
    if(InputCount!=1||!PausedInput||PausedInput->InputKey!=EKeys::AnyKey||PausedInput->bConsumeInput)
        return TEXT("ERROR: existing shortcut input contract differs");
    if(!PausedInput->bExecuteWhenPaused) {
        PausedInput->bExecuteWhenPaused=true;FBlueprintEditorUtils::MarkBlueprintAsModified(Actor);
        FString InputErrors;if(!Compile(Actor,InputErrors)||!Save(Actor))return TEXT("ERROR: paused shortcut input upgrade failed; ")+InputErrors;
    }
    auto* UI=LoadObject<UWidgetBlueprint>(nullptr,*(FString(Root)+TEXT("WBP_PracticeHotkeySettings.WBP_PracticeHotkeySettings")));
    if(!UI||!UI->WidgetTree)return TEXT("ERROR: existing shortcut settings unavailable");
    auto* Revision=UI->GeneratedClass?FindFProperty<FIntProperty>(UI->GeneratedClass,TEXT("SettingsStyleRevision")):nullptr;
    if(Revision&&Revision->GetPropertyValue_InContainer(UI->GeneratedClass->GetDefaultObject())==4&&UI->WidgetTree->FindWidget(KeyNames[UE_ARRAY_COUNT(KeyNames)-1])&&FindGraph(UI,TEXT("OSPlus_UIFeedback")))return TestPracticeHotkeys();
    // The settings rebuild only replaces our owned presentation and graphs.
    const auto Functions=UI->FunctionGraphs;for(const auto& G:Functions)FBlueprintEditorUtils::RemoveGraph(UI,G.Get());
    const auto Events=UI->UbergraphPages;for(const auto& G:Events)FBlueprintEditorUtils::RemoveGraph(UI,G.Get());
    const auto Variables=UI->NewVariables;for(const auto& V:Variables)FBlueprintEditorUtils::RemoveMemberVariable(UI,V.VarName);
    UI->WidgetTree->Rename(nullptr,GetTransientPackage(),REN_DontCreateRedirectors|REN_NonTransactional);
    UI->WidgetTree=NewObject<UWidgetTree>(UI,TEXT("WidgetTree"),RF_Transactional);
    FString Errors;if(!SettingsGraph(UI,Errors)||!Save(UI))return TEXT("ERROR: shortcut settings upgrade failed; ")+Errors;
    return TestPracticeHotkeys();
}

FString UOSPlusPracticeHotkeysAuthoringLibrary::TestPracticeHotkeys()
{
    using namespace PracticeHotkeys;
    auto* Actor=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("BP_PracticeHotkeyInput.BP_PracticeHotkeyInput")));
    auto* UI=LoadObject<UWidgetBlueprint>(nullptr,*(FString(Root)+TEXT("WBP_PracticeHotkeySettings.WBP_PracticeHotkeySettings")));
    if(!Actor || !UI || !Actor->GeneratedClass || !UI->GeneratedClass || Actor->Status==BS_Error || UI->Status==BS_Error) return TEXT("ERROR: saved hotkey classes unavailable");
    auto* FeedbackFn=UI->GeneratedClass->FindFunctionByName(TEXT("OSPlus_UIFeedback"));
    if(!FeedbackFn||!FindFProperty<FIntProperty>(FeedbackFn,TEXT("Cue")))return TEXT("ERROR: missing shortcut feedback function");
    auto* Defaults=Actor->GeneratedClass->GetDefaultObject<AActor>();
    if(Actor->ParentClass!=AActor::StaticClass() || UI->ParentClass!=UUserWidget::StaticClass() || Defaults->GetIsReplicated() || Defaults->PrimaryActorTick.bCanEverTick || Defaults->AutoReceiveInput!=EAutoReceiveInput::Disabled) return TEXT("ERROR: runtime parent, replication, tick or auto-input contract differs");
    int32 Bindings=0;
    for(const auto& Dynamic:CastChecked<UBlueprintGeneratedClass>(Actor->GeneratedClass)->DynamicBindingObjects) if(auto* Keys=Cast<UInputKeyDelegateBinding>(Dynamic.Get()))
        for(const auto& Binding:Keys->InputKeyDelegateBindings) { if(Binding.InputChord.Key!=EKeys::AnyKey || Binding.InputKeyEvent!=IE_Pressed || Binding.bConsumeInput || !Binding.bExecuteWhenPaused) return TEXT("ERROR: input binding consumes, repeats, or cannot resume a paused setup"); ++Bindings; }
    if(Bindings!=1) return TEXT("ERROR: expected one ordinary key-pressed binding");
    if(UI->WidgetTree->FindWidget(TEXT("Help")))return TEXT("ERROR: shortcut section retains the removed help row");
    for(auto* Name:KeyNames) { auto* K=Cast<UInputKeySelector>(UI->WidgetTree->FindWidget(Name)); if(!K || K->bAllowGamepadKeys || !K->bAllowModifierKeys) return TEXT("ERROR: selector contract differs"); }
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I) {
        auto* K=CastChecked<UInputKeySelector>(UI->WidgetTree->FindWidget(KeyNames[I]));auto* Row=Cast<UGridPanel>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("Row%d"),I+1)));
        auto* L=Cast<UTextBlock>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("Label%d"),I+1)));auto* W=Cast<USizeBox>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("Width%d"),I+1)));
        auto* Columns=Cast<UUniformGridPanel>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("Columns%d"),I+1)));auto* Clear=Cast<UButton>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("Clear%d"),I+1)));
        auto* KeySlot=Cast<UCanvasPanelSlot>(K->Slot);auto* ClearSlot=Clear?Cast<UCanvasPanelSlot>(Clear->Slot):nullptr;
        if(!Row||Row->ColumnFill!=TArray<float>({.25f,.75f})||!L||FindFProperty<FByteProperty>(L->GetClass(),TEXT("Justification"))->GetPropertyValue_InContainer(L)!=ETextJustify::Right||L->GetFont().Size!=22||!W||W->GetMinDesiredHeight()!=80||!Columns||Columns->GetChildrenCount()!=3||!KeySlot||KeySlot->GetOffsets()!=FMargin(45,0,-5,0)||!ClearSlot||ClearSlot->GetSize()!=FVector2D(50,50)||Clear->GetChildrenCount()!=0||Clear->GetVisibility()!=ESlateVisibility::Hidden)
            return TEXT("ERROR: native Controls row alignment, height or icon-clear layout differs");
        if(K->TextStyle.Font.Size!=20||K->TextStyle.Font.OutlineSettings.OutlineSize!=2||K->TextStyle.ColorAndOpacity.GetSpecifiedColor()!=FLinearColor(.846873f,.854993f,.887923f))return TEXT("ERROR: shortcut key typography differs");
        auto* KeyText=Cast<UTextBlock>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyText%d"),I+1)));auto* Scale=Cast<UScaleBox>(UI->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyTextScale%d"),I+1)));
        auto* TextSlot=KeyText?Cast<UScaleBoxSlot>(KeyText->Slot):nullptr;auto* ScaleSlot=Scale?Cast<UCanvasPanelSlot>(Scale->Slot):nullptr;
        if(!KeyText||!Scale||Scale->StretchDirection!=EStretchDirection::DownOnly||Scale->GetVisibility()!=ESlateVisibility::HitTestInvisible||KeyText->GetVisibility()!=ESlateVisibility::HitTestInvisible||!TextSlot||TextSlot->GetHorizontalAlignment()!=HAlign_Center||TextSlot->GetVerticalAlignment()!=VAlign_Center||!ScaleSlot||ScaleSlot->GetOffsets()!=FMargin(55,10,5,10))return TEXT("ERROR: native centered key overlay layout differs");
    }
    for(auto* Name:{TEXT("OSPlus_Configure"),TEXT("OSPlus_SetKeys"),TEXT("OSPlus_Stop"),TEXT("OSPlus_HotkeyPressed")}) if(!Actor->GeneratedClass->FindFunctionByName(Name)) return TEXT("ERROR: input API missing");
    for(auto* Name:{TEXT("OSPlus_SetBindings"),TEXT("OSPlus_BindingRequested"),TEXT("OSPlus_BindingCapture"),TEXT("OSPlus_SetLanguage"),TEXT("OSPlus_SetStatus"),TEXT("OSPlus_SetFont"),TEXT("OSPlus_ApplyNativeStyle"),TEXT("OSPlus_RefreshKeyText"),TEXT("OnPreviewKeyDown")}) if(!UI->GeneratedClass->FindFunctionByName(Name)) return TEXT("ERROR: settings API missing");
    auto* World=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!World) return TEXT("ERROR: editor world required for isolated input controls");
    FString Errors;
    auto Check=[&Errors](bool Condition,const TCHAR* Label) { if(!Condition) Errors+=FString(Label)+TEXT("; "); };
    auto Invoke=[](UObject* Target,const TCHAR* Name,TFunctionRef<void(UFunction*,void*)> Fill)
    {
        auto* Fn=Target->FindFunction(Name); FStructOnScope Params(Fn);
        Fill(Fn,Params.GetStructMemory()); Target->ProcessEvent(Fn,Params.GetStructMemory());
    };
    auto Flag=[](UObject* Target,const TCHAR* Name) { return FindFProperty<FBoolProperty>(Target->GetClass(),Name)->GetPropertyValue_InContainer(Target); };
    auto Number=[](UObject* Target,const TCHAR* Name) { return FindFProperty<FIntProperty>(Target->GetClass(),Name)->GetPropertyValue_InContainer(Target); };
    FActorSpawnParameters Spawn; Spawn.ObjectFlags|=RF_Transient;
    auto* PC=World->SpawnActor<APlayerController>(APlayerController::StaticClass(),Spawn);
    if(!PC) return TEXT("ERROR: isolated input controller unavailable");
    Spawn.Owner=PC; auto* Input=World->SpawnActor<AActor>(Actor->GeneratedClass,Spawn);
    if(!Input) { World->DestroyActor(PC); return TEXT("ERROR: isolated input actor unavailable"); }
    auto Configure=[&](APlayerController* Controller,int32 Epoch)
    {
        Invoke(Input,TEXT("OSPlus_Configure"),[&](UFunction* Fn,void* Params)
        {
            FindFProperty<FObjectPropertyBase>(Fn,TEXT("Controller"))->SetObjectPropertyValue_InContainer(Params,Controller);
            FindFProperty<FIntProperty>(Fn,TEXT("ScopeEpoch"))->SetPropertyValue_InContainer(Params,Epoch);
        });
    };
    Configure(nullptr,1); Configure(PC,0);
    Check(!Flag(Input,TEXT("Active")) && Number(Input,TEXT("Epoch"))==0 && !Input->InputComponent,TEXT("invalid scope does not enable input"));
    Configure(PC,7);
    Check(Flag(Input,TEXT("Active")) && Number(Input,TEXT("Epoch"))==7 && Input->InputComponent && PC->IsInputComponentInStack(Input->InputComponent),TEXT("local owner enables one input component"));
    Configure(PC,8); Check(Number(Input,TEXT("Epoch"))==7,TEXT("configured scope is immutable"));
    const FKey Keys[]={EKeys::F7,EKeys::F8,EKeys::F9,EKeys::F10,EKeys::F11,EKeys::F12,EKeys::K,EKeys::A,EKeys::B,EKeys::C,EKeys::D,EKeys::E,EKeys::F,EKeys::G};
    static_assert(UE_ARRAY_COUNT(Keys)==UE_ARRAY_COUNT(KeyNames),"Publish each key in the editor test");
    Invoke(Input,TEXT("OSPlus_SetKeys"),[&](UFunction* Fn,void* Params)
    {
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I) *FindFProperty<FStructProperty>(Fn,*FString::Printf(TEXT("InKey%d"),I+1))->ContainerPtrToValuePtr<FKey>(Params)=Keys[I];
    });
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I) Check(*FindFProperty<FStructProperty>(Input->GetClass(),KeyNames[I])->ContainerPtrToValuePtr<FKey>(Input)==Keys[I],TEXT("configured key publication"));
    UInputComponent* InputComponent=Input->InputComponent;
    Input->ProcessEvent(Input->FindFunction(TEXT("OSPlus_Stop")),nullptr);
    Check(Input->IsActorBeingDestroyed() && !Flag(Input,TEXT("Active")) && !PC->IsInputComponentInStack(InputComponent),TEXT("stop pops owned input and destroys helper"));
    World->DestroyActor(PC);
    auto* Widget=NewObject<UUserWidget>(GetTransientPackage(),UI->GeneratedClass);
    if(!Widget || !Widget->Initialize()) return TEXT("ERROR: isolated settings widget unavailable");
    Invoke(Widget,TEXT("OSPlus_SetBindings"),[&](UFunction* Fn,void* Params)
    {
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I) *FindFProperty<FStructProperty>(Fn,*FString::Printf(TEXT("Binding%d"),I+1))->ContainerPtrToValuePtr<FInputChord>(Params)=FInputChord(Keys[I],I==0,I==1,I==2,I==3);
    });
    Check(!Flag(Widget,TEXT("SettingBindings")),TEXT("binding display feedback guard resets"));
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I)
    {
        auto* Selector=CastChecked<UInputKeySelector>(Widget->WidgetTree->FindWidget(KeyNames[I]));
        Check(Selector->SelectedKey==FInputChord(Keys[I],I==0,I==1,I==2,I==3),TEXT("exact modifier chord displayed"));
        auto* Display=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyText%d"),I+1)));Check(Display->GetText().ToString()==Selector->SelectedKey.GetInputText(false).ToString(),TEXT("centered text uses native short chord display"));
        Check(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Clear%d"),I+1))->GetVisibility()==ESlateVisibility::Visible,TEXT("bound shortcut has clear icon"));
    }
    for(bool Portuguese:{true,false})
    {
        Invoke(Widget,TEXT("OSPlus_SetLanguage"),[&](UFunction* Fn,void* Params) { FindFProperty<FBoolProperty>(Fn,TEXT("Portuguese"))->SetPropertyValue_InContainer(Params,Portuguese); });
        auto* Title=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(TEXT("Title")));
        Check(Title->GetText().ToString()==(Portuguese?TEXT("ATALHOS DE TREINO"):TEXT("PRACTICE SHORTCUTS")),TEXT("language update"));
        auto* MenuHeading=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(TEXT("MenusTitle")));
        Check(MenuHeading->GetText().ToString()==(Portuguese?TEXT("MENUS DE TREINO"):TEXT("PRACTICE MENUS")),TEXT("localized menu heading"));
        for(int32 I=MenuStart;I<UE_ARRAY_COUNT(KeyNames);++I){
            auto* RowLabel=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Label%d"),I+1)));
            Check(RowLabel->GetText().ToString()==(Portuguese?Shortcuts[I].Pt:Shortcuts[I].En)
                && RowLabel->GetToolTipText().ToString()==(Portuguese?Shortcuts[I].TipPt:Shortcuts[I].TipEn),TEXT("localized menu shortcut and role"));
        }
        for(int32 N:{5,6}){
            auto* Control=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Label%d"),N)));
            Check(Control->GetText().ToString()==(Portuguese?Shortcuts[N-1].Pt:Shortcuts[N-1].En),TEXT("trial controls describe setup and all bots"));
        }
        auto* RetryLabel=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(TEXT("Label7")));
        Check(RetryLabel->GetText().ToString()==(Portuguese?TEXT("Repetir cenário"):TEXT("Retry setup"))&&RetryLabel->GetToolTipText().ToString().Contains(Portuguese?TEXT("Somente anfitrião"):TEXT("Host only")),TEXT("Retry has a localized label and explicit shared authority"));
    }
    for(int32 Index:{14,1,0}){
        Invoke(Widget,TEXT("OSPlus_SetStatus"),[&](UFunction* Fn,void* Params){
            FindFProperty<FIntProperty>(Fn,TEXT("ActionIndex"))->SetPropertyValue_InContainer(Params,Index);
            *FindFProperty<FStrProperty>(Fn,TEXT("Message"))->ContainerPtrToValuePtr<FString>(Params)=TEXT("Already in use");
        });
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){
            auto* Note=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Feedback%d"),I+1)));
            Check(Note->GetText().ToString()==(Index==I+1?TEXT("Already in use"):TEXT("")),TEXT("feedback follows the edited row"));
        }
    }
    auto* Font=NewObject<UFont>();
    Invoke(Widget,TEXT("OSPlus_SetFont"),[&](UFunction* Fn,void* Params) { FindFProperty<FObjectPropertyBase>(Fn,TEXT("FontObject"))->SetObjectPropertyValue_InContainer(Params,Font); });
    for(auto* Name:KeyNames) Check(CastChecked<UInputKeySelector>(Widget->WidgetTree->FindWidget(Name))->TextStyle.Font.FontObject==Font,TEXT("native selector font publication"));
    auto* NativeLabel=NewObject<UTextBlock>();auto* NativeKey=NewObject<UTextBlock>();auto* NativeBind=NewObject<UButton>();auto* NativeClear=NewObject<UButton>();
    auto LabelFont=FCoreStyle::GetDefaultFontStyle(TEXT("Bold"),22);LabelFont.FontObject=NewObject<UFont>();LabelFont.OutlineSettings.OutlineSize=2;LabelFont.OutlineSettings.OutlineColor=FLinearColor(.846873f,.854993f,.887923f);
    auto KeyFont=FCoreStyle::GetDefaultFontStyle(TEXT("Bold"),20);KeyFont.FontObject=NewObject<UFont>();KeyFont.OutlineSettings.OutlineSize=2;KeyFont.OutlineSettings.OutlineColor=FLinearColor(.03434f,.040915f,.07036f);
    NativeLabel->SetFont(LabelFont);NativeLabel->SetColorAndOpacity(KeyFont.OutlineSettings.OutlineColor);NativeKey->SetFont(KeyFont);NativeKey->SetColorAndOpacity(LabelFont.OutlineSettings.OutlineColor);
    auto BindStyle=NativeBind->WidgetStyle;BindStyle.Normal.DrawAs=ESlateBrushDrawType::Image;BindStyle.Normal.SetResourceObject(NewObject<UTexture2D>());BindStyle.Normal.ImageSize=FVector2D(220,68);BindStyle.Hovered.SetResourceObject(NewObject<UTexture2D>());BindStyle.Pressed.SetResourceObject(NewObject<UTexture2D>());NativeBind->SetStyle(BindStyle);
    auto ClearStyle=NativeClear->WidgetStyle;ClearStyle.Normal.DrawAs=ESlateBrushDrawType::Image;ClearStyle.Normal.SetResourceObject(NewObject<UTexture2D>());ClearStyle.Normal.ImageSize=FVector2D(50,50);ClearStyle.Disabled.SetResourceObject(NewObject<UTexture2D>());NativeClear->SetStyle(ClearStyle);
    auto ApplyStyle=[&](bool Complete){
        auto* Fn=Widget->FindFunction(TEXT("OSPlus_ApplyNativeStyle"));FStructOnScope Params(Fn);auto* P=Params.GetStructMemory();
        FindFProperty<FObjectPropertyBase>(Fn,TEXT("LabelTemplate"))->SetObjectPropertyValue_InContainer(P,NativeLabel);FindFProperty<FObjectPropertyBase>(Fn,TEXT("KeyTemplate"))->SetObjectPropertyValue_InContainer(P,NativeKey);
        FindFProperty<FObjectPropertyBase>(Fn,TEXT("BindTemplate"))->SetObjectPropertyValue_InContainer(P,NativeBind);FindFProperty<FObjectPropertyBase>(Fn,TEXT("ClearTemplate"))->SetObjectPropertyValue_InContainer(P,Complete?NativeClear:nullptr);
        Widget->ProcessEvent(Fn,P);return FindFProperty<FBoolProperty>(Fn,TEXT("ReturnValue"))->GetPropertyValue_InContainer(P);
    };
    Check(!ApplyStyle(false)&&!Flag(Widget,TEXT("NativeStyleApplied")),TEXT("incomplete native templates do not mark style ready"));
    Check(ApplyStyle(true)&&Flag(Widget,TEXT("NativeStyleApplied")),TEXT("validated native presentation templates apply"));
    for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){
        auto* L=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Label%d"),I+1)));auto* K=CastChecked<UInputKeySelector>(Widget->WidgetTree->FindWidget(KeyNames[I]));auto* C=CastChecked<UButton>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Clear%d"),I+1)));
        Check(L->GetFont()==LabelFont&&L->GetColorAndOpacity()==NativeLabel->GetColorAndOpacity(),TEXT("native label typography copied"));
        Check(K->TextStyle.Font==KeyFont&&K->TextStyle.ColorAndOpacity==NativeKey->GetColorAndOpacity(),TEXT("native key typography is distinct from label"));
        auto* Display=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyText%d"),I+1)));Check(Display->GetFont()==KeyFont&&Display->GetColorAndOpacity()==NativeKey->GetColorAndOpacity(),TEXT("centered key text receives native key font and color"));
        Check(K->WidgetStyle.Normal==BindStyle.Normal&&K->WidgetStyle.Hovered==BindStyle.Hovered&&K->WidgetStyle.Pressed==BindStyle.Pressed&&C->WidgetStyle.Normal==ClearStyle.Normal&&C->WidgetStyle.Disabled==ClearStyle.Disabled,TEXT("native key and clear brushes copied without substitution"));
    }
    Check(NativeLabel->GetFont()==LabelFont&&NativeKey->GetFont()==KeyFont&&NativeBind->WidgetStyle.Normal==BindStyle.Normal&&NativeClear->WidgetStyle.Normal==ClearStyle.Normal,TEXT("template widgets remain unchanged"));
    // Exercise the saved BP with the stock Slate selector, including its actual
    // key-up callbacks. This is editor evidence, not a claim of physical input
    // coverage in the shipping game.
    const auto RootSlate=Widget->TakeWidget();Check(RootSlate->GetVisibility().IsVisible(),TEXT("settings Slate constructed"));
    auto* Selector=CastChecked<UInputKeySelector>(Widget->WidgetTree->FindWidget(TEXT("Key1")));auto* Display=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(TEXT("KeyText1")));
    const auto SlateSelector=StaticCastSharedRef<SInputKeySelector>(Selector->TakeWidget());
    auto* SelectorChildren=SlateSelector->GetChildren();auto* ButtonChildren=SelectorChildren->Num()==1?SelectorChildren->GetChildAt(0)->GetChildren():nullptr;
    Check(ButtonChildren&&ButtonChildren->Num()==1&&ButtonChildren->GetChildAt(0)->GetVisibility()==EVisibility::Hidden,TEXT("Construct hides internal top-aligned selector text"));
    const auto SelectorButton=StaticCastSharedRef<SButton>(SelectorChildren->GetChildAt(0));
    auto BeginCapture=[&](){const FKeyEvent Enter(EKeys::Enter,FModifierKeysState(),0,false,0,0);SelectorButton->OnKeyDown(FGeometry(),Enter);SelectorButton->OnKeyUp(FGeometry(),Enter);Check(Selector->GetIsSelectingKey(),TEXT("native button Enter opens capture"));};
    auto PublishFirst=[&](const FInputChord& Value){Invoke(Widget,TEXT("OSPlus_SetBindings"),[&](UFunction* Fn,void* Params){*FindFProperty<FStructProperty>(Fn,TEXT("Binding1"))->ContainerPtrToValuePtr<FInputChord>(Params)=Value;});};
    auto Preview=[&](const FKeyEvent& KeyEvent){auto* Fn=Widget->FindFunction(TEXT("OnPreviewKeyDown"));FStructOnScope Params(Fn);*FindFProperty<FStructProperty>(Fn,TEXT("InKeyEvent"))->ContainerPtrToValuePtr<FKeyEvent>(Params.GetStructMemory())=KeyEvent;Widget->ProcessEvent(Fn,Params.GetStructMemory());Check(!CastFieldChecked<FStructProperty>(Fn->GetReturnProperty())->ContainerPtrToValuePtr<FEventReply>(Params.GetStructMemory())->NativeReply.IsEventHandled(),TEXT("preview preserves native selector input flow"));};
    Preview(FKeyEvent(EKeys::K,FModifierKeysState(),0,false,0,0));Check(!Flag(Widget,TEXT("PendingChordValid")),TEXT("inactive key preview cannot capture a chord"));
    const FModifierKeysState Control(false,false,true,false,false,false,false,false,false),ControlShift(true,false,true,false,false,false,false,false,false),AllModifiers(true,false,true,false,true,false,true,false,false);
    auto Capture=[&](const FKey& MainKey,const FModifierKeysState& Pressed,const FKey& Released,const FModifierKeysState& Remaining,const FInputChord& Expected){
        BeginCapture();Check(Display->GetText().EqualTo(Selector->KeySelectionText),TEXT("capture prompt shown only while selecting"));
        Preview(FKeyEvent(MainKey,Pressed,0,false,0,0));SlateSelector->OnKeyUp(FGeometry(),FKeyEvent(Released,Remaining,0,false,0,0));
        // A modifier release while another modifier remains down deliberately
        // leaves the stock selector active; finish with the main key release.
        if(Selector->GetIsSelectingKey())SlateSelector->OnKeyUp(FGeometry(),FKeyEvent(MainKey,Remaining,0,false,0,0));
        Check(!Selector->GetIsSelectingKey()&&!Flag(Widget,TEXT("PendingChordValid"))&&Selector->SelectedKey==Expected,TEXT("press-time chord survives native release order and modifier combination"));
        Check(*FindFProperty<FStructProperty>(Widget->GetClass(),TEXT("ResolvedChord"))->ContainerPtrToValuePtr<FInputChord>(Widget)==Expected,TEXT("full captured chord reaches binding request"));
        Check(Display->GetText().ToString()==Expected.GetInputText(false).ToString(),TEXT("capture completion restores centered short chord"));
    };
    Capture(EKeys::K,Control,EKeys::K,Control,FInputChord(EKeys::K,false,true,false,false));
    Capture(EKeys::K,Control,EKeys::LeftControl,FModifierKeysState(),FInputChord(EKeys::K,false,true,false,false));
    Capture(EKeys::K,ControlShift,EKeys::LeftControl,FModifierKeysState(true,false,false,false,false,false,false,false,false),FInputChord(EKeys::K,true,true,false,false));
    Capture(EKeys::K,AllModifiers,EKeys::K,AllModifiers,FInputChord(EKeys::K,true,true,true,true));
    for(int32 Index=7;Index<=UE_ARRAY_COUNT(KeyNames);++Index){
        auto* RowSelector=CastChecked<UInputKeySelector>(Widget->WidgetTree->FindWidget(KeyNames[Index-1]));
        auto* RowDisplay=CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyText%d"),Index)));
        const auto RowSlate=StaticCastSharedRef<SInputKeySelector>(RowSelector->TakeWidget());
        const auto RowButton=StaticCastSharedRef<SButton>(RowSlate->GetChildren()->GetChildAt(0));
        const FKeyEvent Enter(EKeys::Enter,FModifierKeysState(),0,false,0,0);
        RowButton->OnKeyDown(FGeometry(),Enter);RowButton->OnKeyUp(FGeometry(),Enter);
        Check(RowSelector->GetIsSelectingKey()&&Number(Widget,TEXT("CaptureActionIndex"))==Index,TEXT("shortcut enters its own capture scope"));
        Preview(FKeyEvent(EKeys::K,Control,0,false,0,0));
        Check(Number(Widget,TEXT("PendingActionIndex"))==Index,TEXT("shortcut owns captured key-down chord"));
        RowSlate->OnKeyUp(FGeometry(),FKeyEvent(EKeys::LeftControl,FModifierKeysState(),0,false,0,0));
        const FInputChord Expected(EKeys::K,false,true,false,false);
        Check(!RowSelector->GetIsSelectingKey()&&RowSelector->SelectedKey==Expected&&RowDisplay->GetText().ToString()==Expected.GetInputText(false).ToString(),TEXT("Row keeps Ctrl+K when Control is released first"));
    }
    for(int32 Mask=0;Mask<16;++Mask){const bool Shift=(Mask&1)!=0,Ctrl=(Mask&2)!=0,Alt=(Mask&4)!=0,Cmd=(Mask&8)!=0;const FModifierKeysState Pressed(Shift,false,Ctrl,false,Alt,false,Cmd,false,false);Capture(EKeys::K,Pressed,EKeys::K,Pressed,FInputChord(EKeys::K,Shift,Ctrl,Alt,Cmd));}
    for(const FKey& Punctuation:{EKeys::Apostrophe,EKeys::Quote,EKeys::Semicolon,EKeys::Equals,EKeys::Comma,EKeys::Hyphen,EKeys::Period,EKeys::Slash,EKeys::LeftBracket,EKeys::Backslash,EKeys::RightBracket,EKeys::C_Cedille}){
        const FInputChord Value(Punctuation,true,true,false,false);PublishFirst(Value);Check(Selector->SelectedKey==Value&&Display->GetText().ToString()==Value.GetInputText(false).ToString(),TEXT("punctuation uses native key glyph with modifiers intact"));
    }
    const auto BeforeCancel=Selector->SelectedKey;BeginCapture();Preview(FKeyEvent(EKeys::K,Control,0,false,0,0));Preview(FKeyEvent(EKeys::Escape,FModifierKeysState(),0,false,0,0));SlateSelector->OnKeyUp(FGeometry(),FKeyEvent(EKeys::Escape,FModifierKeysState(),0,false,0,0));
    Check(Selector->SelectedKey==BeforeCancel&&!Flag(Widget,TEXT("PendingChordValid"))&&Display->GetText().ToString()==BeforeCancel.GetInputText(false).ToString(),TEXT("Escape cancels pending chord without changing selection"));
    BeginCapture();Preview(FKeyEvent(EKeys::K,Control,0,false,0,0));SlateSelector->OnFocusLost(FFocusEvent());Check(Selector->SelectedKey==BeforeCancel&&!Selector->GetIsSelectingKey(),TEXT("focus loss does not commit pending chord"));
    const TSet<FKey> RightButtons={EKeys::RightMouseButton};const FPointerEvent RightClick(0,FVector2D::ZeroVector,FVector2D::ZeroVector,RightButtons,EKeys::RightMouseButton,0,FModifierKeysState());
    Check(SlateSelector->OnMouseButtonDown(FGeometry(),RightClick).IsEventHandled()&&!Selector->SelectedKey.Key.IsValid()&&!Flag(Widget,TEXT("PendingChordValid")),TEXT("native right-click clear after focus loss cannot commit canceled chord"));
    PublishFirst(BeforeCancel);BeginCapture();Preview(FKeyEvent(EKeys::K,Control,0,false,0,0));SlateSelector->OnFocusLost(FFocusEvent());
    PublishFirst(FInputChord(EKeys::F12));Check(!Flag(Widget,TEXT("PendingChordValid"))&&Selector->SelectedKey==FInputChord(EKeys::F12),TEXT("publication after focus loss cannot reuse stale chord"));
    BeginCapture();Check(!Flag(Widget,TEXT("PendingChordValid")),TEXT("new capture clears stale press"));Preview(FKeyEvent(EKeys::LeftControl,Control,0,false,0,0));Check(!Flag(Widget,TEXT("PendingChordValid")),TEXT("modifier key-down alone is not captured"));SlateSelector->OnFocusLost(FFocusEvent());
    Invoke(Widget,TEXT("OSPlus_SetBindings"),[&](UFunction*,void*){});
    for(bool Portuguese:{true,false}){
        Invoke(Widget,TEXT("OSPlus_SetLanguage"),[&](UFunction* Fn,void* Params){FindFProperty<FBoolProperty>(Fn,TEXT("Portuguese"))->SetPropertyValue_InContainer(Params,Portuguese);});
        for(int32 I=0;I<UE_ARRAY_COUNT(KeyNames);++I){Check(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("Clear%d"),I+1))->GetVisibility()==ESlateVisibility::Hidden,TEXT("unbound shortcut hides clear without moving key column"));Check(CastChecked<UTextBlock>(Widget->WidgetTree->FindWidget(*FString::Printf(TEXT("KeyText%d"),I+1)))->GetText().ToString()==(Portuguese?TEXT("Sem atalho"):TEXT("Unbound")),TEXT("centered unbound text follows language"));}
    }
    Check(!Flag(Widget,TEXT("SettingBindings")),TEXT("cleared display feedback guard resets"));
    if(!Errors.IsEmpty()) return TEXT("ERROR hotkey controls: ")+Errors;
    return TEXT("PASS: saved stock Actor/UserWidget; 14 shortcuts including six menus and practice controls with inline feedback; one nonconsuming key-pressed binding; no Tick/replication/auto-input; invalid/immutable scopes; EnableInput/Stop stack ownership; native 25/75 row and first-key alignment; centered down-only noninteractive key text; native typography and brush states; native punctuation glyphs; Ctrl+K both release orders and multiple modifiers through stock Slate callbacks; Escape/focus-loss cancellation; localized capture/unbound display; template immutability; icon clear hidden when unbound");
}
