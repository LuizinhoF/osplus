#include "OSPlusPracticeVisualAuthoringLibrary.h"
#include "AssetRegistry/AssetRegistryModule.h"
#include "Components/SceneComponent.h"
#include "Components/MeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Particles/ParticleSystemComponent.h"
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNodeUtils.h"
#include "EdGraphSchema_K2.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/World.h"
#include "Engine/Level.h"
#include "GameFramework/GameStateBase.h"
#include "FileHelpers.h"
#include "K2Node_CallFunction.h"
#include "K2Node_Event.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_FunctionResult.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_Self.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/PackageName.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"
#include <limits>

namespace PracticeVisual
{
const TCHAR* Roots[] = {TEXT("/Game/Mods/OSPlusDebugPracticeEffects"), TEXT("/Game/Mods/OSPlusPartyPracticeEffects")};
FEdGraphPinType Type(FName Kind, UObject* Object=nullptr, FName Sub=NAME_None)
{
    FEdGraphPinType T; T.PinCategory=Kind; T.PinSubCategory=Sub; T.PinSubCategoryObject=Object; return T;
}
FEdGraphPinType DoubleType() { return Type(UEdGraphSchema_K2::PC_Real, nullptr, UEdGraphSchema_K2::PC_Double); }
FEdGraphPinType VectorType() { return Type(UEdGraphSchema_K2::PC_Struct, TBaseStructure<FVector>::Get()); }

struct Graph
{
    UBlueprint* BP; UEdGraph* G; bool OK=true; FString Error; int32 X=200; UEdGraphPin* Self=nullptr; bool ReturnsBool=false;
    template<class T> T* Node() { FGraphNodeCreator<T> C(*G); auto* N=C.CreateNode(); N->NodePosX=X; X+=200; C.Finalize(); return N; }
    UEdGraphPin* Pin(UEdGraphNode* N, FName Name)
    {
        auto* P=N?N->FindPin(Name):nullptr;
        if (!P) { OK=false; Error+=FString::Printf(TEXT("Missing %s.%s; "),*GetNameSafe(N),*Name.ToString()); }
        return P;
    }
    void Link(UEdGraphPin* A, UEdGraphPin* B)
    {
        if (!A || !B || !GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(A,B))
        { OK=false; Error+=FString::Printf(TEXT("Link %s.%s -> %s.%s; "), A?*GetNameSafe(A->GetOwningNode()):TEXT("null"),A?*A->PinName.ToString():TEXT("null"),B?*GetNameSafe(B->GetOwningNode()):TEXT("null"),B?*B->PinName.ToString():TEXT("null")); }
    }
    void Default(UEdGraphNode* N, FName Name, const TCHAR* Value)
    { if (auto* P=Pin(N,Name)) GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*P,Value); }
    UK2Node_CallFunction* Call(UClass* Class,const TCHAR* Name,UEdGraphPin* Target=nullptr)
    {
        FGraphNodeCreator<UK2Node_CallFunction> C(*G); auto* N=C.CreateNode();
        if (auto* F=Class->FindFunctionByName(Name)) N->SetFromFunction(F);
        else {OK=false; Error+=FString::Printf(TEXT("Function %s.%s; "),*Class->GetName(),Name);}
        N->NodePosX=X;X+=200;C.Finalize();
        if(Target) Link(Target,Pin(N,UEdGraphSchema_K2::PN_Self));
        if(auto* P=N->FindPin(TEXT("WorldContextObject")))Link(Self,P);
        return N;
    }
    UEdGraphPin* Chain(UEdGraphPin* E,UK2Node_CallFunction* N)
    { if(!N->GetExecPin())return E;Link(E,N->GetExecPin());return N->GetThenPin(); }
    UEdGraphPin* Get(const TCHAR* Name)
    { auto* N=GetDefault<UEdGraphSchema_K2>()->SpawnVariableGetNode(FVector2D(X,200),G,Name,BP->SkeletonGeneratedClass);X+=200;return N->GetValuePin(); }
    UEdGraphPin* Set(UEdGraphPin* E,const TCHAR* Name,UEdGraphPin* V=nullptr,const TCHAR* Literal=nullptr)
    {
        auto* N=GetDefault<UEdGraphSchema_K2>()->SpawnVariableSetNode(FVector2D(X,0),G,Name,BP->SkeletonGeneratedClass);X+=200;
        Link(E,N->GetExecPin());if(V)Link(V,Pin(N,Name));if(Literal)Default(N,Name,Literal);return N->GetThenPin();
    }
    UEdGraphPin* Math(const TCHAR* Name,UEdGraphPin* A,UEdGraphPin* B=nullptr,const TCHAR* Literal=nullptr)
    {auto* N=Call(UKismetMathLibrary::StaticClass(),Name);Link(A,Pin(N,TEXT("A")));if(B)Link(B,Pin(N,TEXT("B")));if(Literal)Default(N,TEXT("B"),Literal);return N->GetReturnValuePin();}
    UEdGraphPin* Not(UEdGraphPin* A){return Math(TEXT("Not_PreBool"),A);}
    void Return(UEdGraphPin* E,bool Success=false)
    {
        FGraphNodeCreator<UK2Node_FunctionResult> C(*G);auto* N=C.CreateNode();N->FunctionReference.SetSelfMember(G->GetFName());C.Finalize();
        // PostPlacedNewNode copies the primary return signature. Add it only once.
        if(ReturnsBool){if(!N->FindPin(UEdGraphSchema_K2::PN_ReturnValue))N->CreateUserDefinedPin(UEdGraphSchema_K2::PN_ReturnValue,Type(UEdGraphSchema_K2::PC_Boolean),EGPD_Input);Default(N,UEdGraphSchema_K2::PN_ReturnValue,Success?TEXT("true"):TEXT("false"));}
        Link(E,Pin(N,UEdGraphSchema_K2::PN_Execute));
    }
    UEdGraphPin* TickEnabled(UEdGraphPin* E,bool Enabled)
    {auto* N=Call(AActor::StaticClass(),TEXT("SetActorTickEnabled"),Self);Default(N,TEXT("bEnabled"),Enabled?TEXT("true"):TEXT("false"));return Chain(E,N);}
    void Finish(UEdGraphPin* E)
    {E=Set(E,TEXT("Active"),nullptr,TEXT("false"));E=TickEnabled(E,false);E=Chain(E,Call(AActor::StaticClass(),TEXT("K2_DestroyActor"),Self));Return(E);}
    UEdGraphPin* Guard(UEdGraphPin* E,UEdGraphPin* Condition)
    {auto* N=Node<UK2Node_IfThenElse>();Link(E,N->GetExecPin());Link(Condition,N->GetConditionPin());Finish(N->GetElsePin());return N->GetThenPin();}
    UEdGraphPin* Valid(UEdGraphPin* E,UEdGraphPin* O)
    {auto* N=Call(UKismetSystemLibrary::StaticClass(),TEXT("IsValid"));Link(O,Pin(N,TEXT("Object")));return Guard(E,N->GetReturnValuePin());}
    UEdGraphPin* Number(UEdGraphPin* E,UEdGraphPin* N,const TCHAR* Min,const TCHAR* Max)
    {E=Guard(E,Math(TEXT("Greater_DoubleDouble"),N,nullptr,Min));return Guard(E,Math(TEXT("LessEqual_DoubleDouble"),N,nullptr,Max));}
    UEdGraphPin* Vector(UEdGraphPin* E,UEdGraphPin* V)
    {
        auto* N=Call(UKismetMathLibrary::StaticClass(),TEXT("BreakVector"));Link(V,Pin(N,TEXT("InVec")));
        for(const TCHAR* Axis:{TEXT("X"),TEXT("Y"),TEXT("Z")}) E=Number(E,Pin(N,Axis),TEXT("-1000000"),TEXT("1000000"));
        return E;
    }
    UEdGraphPin* Owner(UEdGraphPin*& E,UEdGraphPin* Target,UEdGraphPin* Source=nullptr)
    {
        auto* O=Call(AActor::StaticClass(),TEXT("GetOwner"),Self);E=Chain(E,O);E=Valid(E,O->GetReturnValuePin());
        auto* D=Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),O->GetReturnValuePin());E=Chain(E,D);E=Guard(E,Not(D->GetReturnValuePin()));
        auto* OL=Call(AActor::StaticClass(),TEXT("GetLevel"),O->GetReturnValuePin());E=Chain(E,OL);
        auto* DL=Call(AActor::StaticClass(),TEXT("GetLevel"),Self);E=Chain(E,DL);
        E=Guard(E,Math(TEXT("EqualEqual_ObjectObject"),OL->GetReturnValuePin(),DL->GetReturnValuePin()));
        for(auto* C:{Target,Source}) if(C)
        {E=Valid(E,C);auto* CO=Call(UActorComponent::StaticClass(),TEXT("GetOwner"),C);E=Chain(E,CO);E=Guard(E,Math(TEXT("EqualEqual_ObjectObject"),CO->GetReturnValuePin(),O->GetReturnValuePin()));}
        if(Source) E=Guard(E,Not(Math(TEXT("EqualEqual_ObjectObject"),Target,Source)));
        return O->GetReturnValuePin();
    }
    UEdGraphPin* Scale(UEdGraphPin* E,UEdGraphPin* Target,UEdGraphPin* Value,bool Relative=false)
    {auto* N=Call(USceneComponent::StaticClass(),Relative?TEXT("SetRelativeScale3D"):TEXT("SetWorldScale3D"),Target);Link(Value,Pin(N,Relative?TEXT("NewScale3D"):TEXT("NewScale")));return Chain(E,N);}
    UEdGraphPin* VisualLeaf(UEdGraphPin* E,UEdGraphPin* Target,UEdGraphPin* Owner,UEdGraphPin* ExpectedEffect=nullptr)
    {
        // The audited Nao/Dubu meshes have NoCollision and no children. Refuse
        // an altered component rather than moving a collision or gameplay root.
        E=Valid(E,Target);
        auto* Collision=Call(UPrimitiveComponent::StaticClass(),TEXT("K2_IsCollisionEnabled"),Target);
        E=Guard(Chain(E,Collision),Not(Collision->GetReturnValuePin()));
        auto* Root=Call(AActor::StaticClass(),TEXT("K2_GetRootComponent"),Owner);
        E=Guard(Chain(E,Root),Not(Math(TEXT("EqualEqual_ObjectObject"),Target,Root->GetReturnValuePin())));
        auto* Children=Call(USceneComponent::StaticClass(),TEXT("GetNumChildrenComponents"),Target);
        if(ExpectedEffect)
        {
            // Nao's authored drone system is attached to this visual mesh.
            // Admit only the exact typed FX component returned by its spawn;
            // pooled Niagara ownership is the attachment, not its outer actor.
            E=Guard(Chain(E,Children),Math(TEXT("EqualEqual_IntInt"),Children->GetReturnValuePin(),nullptr,TEXT("1")));
            E=Valid(E,ExpectedEffect);
            auto* Child=Call(USceneComponent::StaticClass(),TEXT("GetChildComponent"),Target);Default(Child,TEXT("ChildIndex"),TEXT("0"));
            E=Guard(Chain(E,Child),Math(TEXT("EqualEqual_ObjectObject"),Child->GetReturnValuePin(),ExpectedEffect));
            auto* Parent=Call(USceneComponent::StaticClass(),TEXT("GetAttachParent"),ExpectedEffect);
            E=Guard(Chain(E,Parent),Math(TEXT("EqualEqual_ObjectObject"),Parent->GetReturnValuePin(),Target));
            auto* ChildCollision=Call(UPrimitiveComponent::StaticClass(),TEXT("K2_IsCollisionEnabled"),ExpectedEffect);
            E=Guard(Chain(E,ChildCollision),Not(ChildCollision->GetReturnValuePin()));
            auto* Grandchildren=Call(USceneComponent::StaticClass(),TEXT("GetNumChildrenComponents"),ExpectedEffect);
            return Guard(Chain(E,Grandchildren),Math(TEXT("EqualEqual_IntInt"),Grandchildren->GetReturnValuePin(),nullptr,TEXT("0")));
        }
        return Guard(Chain(E,Children),Math(TEXT("EqualEqual_IntInt"),Children->GetReturnValuePin(),nullptr,TEXT("0")));
    }
};

UK2Node_FunctionEntry* Function(UBlueprint* BP,const TCHAR* Name,UEdGraph*& Out)
{
    Out=FBlueprintEditorUtils::CreateNewGraph(BP,Name,UEdGraph::StaticClass(),UEdGraphSchema_K2::StaticClass());
    FBlueprintEditorUtils::AddFunctionGraph(BP,Out,true,static_cast<UFunction*>(nullptr));
    for(const auto& N:Out->Nodes)if(auto* E=Cast<UK2Node_FunctionEntry>(N.Get())){E->AddExtraFlags(FUNC_Public|FUNC_BlueprintCallable);return E;}
    return nullptr;
}
bool State(UBlueprint* BP)
{
    auto Add=[&](const TCHAR* N,FEdGraphPinType T,const TCHAR* D=TEXT(""))
    {if(!FBlueprintEditorUtils::AddMemberVariable(BP,N,T,D))return false;BP->NewVariables.Last().PropertyFlags|=CPF_Transient;return true;};
    return Add(TEXT("TargetComponent"),Type(UEdGraphSchema_K2::PC_Object,USceneComponent::StaticClass()))
        && Add(TEXT("SourceComponent"),Type(UEdGraphSchema_K2::PC_Object,USceneComponent::StaticClass()))
        && Add(TEXT("SphereComponent"),Type(UEdGraphSchema_K2::PC_Object,USphereComponent::StaticClass()))
        && Add(TEXT("ExpectedOwner"),Type(UEdGraphSchema_K2::PC_Object,AActor::StaticClass()))
        && Add(TEXT("Active"),Type(UEdGraphSchema_K2::PC_Boolean),TEXT("false"))
        && Add(TEXT("Mode"),Type(UEdGraphSchema_K2::PC_Int),TEXT("0"))
        && Add(TEXT("StartScale"),VectorType()) && Add(TEXT("EndScale"),VectorType())
        && Add(TEXT("Elapsed"),DoubleType(),TEXT("0")) && Add(TEXT("Duration"),DoubleType(),TEXT("0"))
        && Add(TEXT("Divisor"),DoubleType(),TEXT("100"));
}
// Expanse's authored Timeline has linear keys (0,1), (7.5,1), (8,0).
// Only this bounded material pulse uses mode 7; existing motion/scale modes
// retain their original level, ownership, lifetime and collision contracts.
bool PulseState(UBlueprint* BP)
{
    auto Add=[&](const TCHAR* N,FEdGraphPinType T,const TCHAR* D=TEXT(""))
    {if(!FBlueprintEditorUtils::AddMemberVariable(BP,N,T,D))return false;BP->NewVariables.Last().PropertyFlags|=CPF_Transient;return true;};
    return Add(TEXT("PulseMesh"),Type(UEdGraphSchema_K2::PC_Object,UMeshComponent::StaticClass()))
        && Add(TEXT("PulseMaterial"),Type(UEdGraphSchema_K2::PC_Object,UMaterialInstanceDynamic::StaticClass()))
        && Add(TEXT("PulseCompleted"),Type(UEdGraphSchema_K2::PC_Boolean),TEXT("false"))
        && Add(TEXT("PulseCompletionCount"),Type(UEdGraphSchema_K2::PC_Int),TEXT("0"));
}
UEdGraphPin* PulseOwner(Graph& B,UEdGraphPin*& E,UEdGraphPin* Target,UEdGraphPin* Material)
{
    E=B.Guard(E,B.Not(B.Get(TEXT("bReplicates"))));
    auto* Owner=B.Call(AActor::StaticClass(),TEXT("GetOwner"),B.Self);E=B.Valid(B.Chain(E,Owner),Owner->GetReturnValuePin());
    auto* Destroying=B.Call(AActor::StaticClass(),TEXT("IsActorBeingDestroyed"),Owner->GetReturnValuePin());
    E=B.Guard(B.Chain(E,Destroying),B.Not(Destroying->GetReturnValuePin()));
    E=B.Valid(E,Target);E=B.Valid(E,Material);
    auto* ComponentOwner=B.Call(UActorComponent::StaticClass(),TEXT("GetOwner"),Target);
    E=B.Guard(B.Chain(E,ComponentOwner),B.Math(TEXT("EqualEqual_ObjectObject"),ComponentOwner->GetReturnValuePin(),Owner->GetReturnValuePin()));
    // The native center is streamed, while the helper may be in PersistentLevel.
    // Native world-context lookup follows AActor's owning world. Do not replace
    // the established same-level Owner() guard used by any other driver mode.
    auto* DriverState=B.Call(UGameplayStatics::StaticClass(),TEXT("GetGameState"));
    auto* OwnerState=B.Call(UGameplayStatics::StaticClass(),TEXT("GetGameState"));
    auto* OwnerContext=B.Pin(OwnerState,TEXT("WorldContextObject"));OwnerContext->BreakAllPinLinks();B.Link(Owner->GetReturnValuePin(),OwnerContext);
    E=B.Valid(E,DriverState->GetReturnValuePin());E=B.Valid(E,OwnerState->GetReturnValuePin());
    E=B.Guard(E,B.Math(TEXT("EqualEqual_ObjectObject"),DriverState->GetReturnValuePin(),OwnerState->GetReturnValuePin()));
    auto* CurrentMaterial=B.Call(UMeshComponent::StaticClass(),TEXT("GetMaterial"),Target);B.Default(CurrentMaterial,TEXT("ElementIndex"),TEXT("0"));
    E=B.Guard(B.Chain(E,CurrentMaterial),B.Math(TEXT("EqualEqual_ObjectObject"),CurrentMaterial->GetReturnValuePin(),Material));
    return Owner->GetReturnValuePin();
}
UEdGraphPin* PulseValue(Graph& B,UEdGraphPin* E,UEdGraphPin* Material,UEdGraphPin* Value=nullptr,const TCHAR* Literal=nullptr)
{
    auto* Set=B.Call(UMaterialInstanceDynamic::StaticClass(),TEXT("SetScalarParameterValue"),Material);
    B.Default(Set,TEXT("ParameterName"),TEXT("Emissive_Opacity"));
    if(Value)B.Link(Value,B.Pin(Set,TEXT("Value")));else B.Default(Set,TEXT("Value"),Literal);
    return B.Chain(E,Set);
}
bool ConfigurePulse(UBlueprint* BP,FString& Error)
{
    UEdGraph* G=nullptr;auto* Entry=Function(BP,TEXT("ConfigureExpansePulse"),G);Graph B{BP,G};B.ReturnsBool=true;
    B.Self=B.Pin(B.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);
    Entry->CreateUserDefinedPin(TEXT("Target"),Type(UEdGraphSchema_K2::PC_Object,UMeshComponent::StaticClass()),EGPD_Output);
    Entry->CreateUserDefinedPin(TEXT("Material"),Type(UEdGraphSchema_K2::PC_Object,UMaterialInstanceDynamic::StaticClass()),EGPD_Output);
    auto* E=B.TickEnabled(Entry->GetThenPin(),false);E=B.Set(E,TEXT("Active"),nullptr,TEXT("false"));
    auto* Target=B.Pin(Entry,TEXT("Target"));auto* Material=B.Pin(Entry,TEXT("Material"));auto* Owner=PulseOwner(B,E,Target,Material);
    E=B.Set(E,TEXT("ExpectedOwner"),Owner);E=B.Set(E,TEXT("TargetComponent"),Target);E=B.Set(E,TEXT("PulseMesh"),Target);
    E=B.Set(E,TEXT("PulseMaterial"),Material);E=B.Set(E,TEXT("Mode"),nullptr,TEXT("7"));E=B.Set(E,TEXT("Elapsed"),nullptr,TEXT("0"));
    E=B.Set(E,TEXT("PulseCompleted"),nullptr,TEXT("false"));E=B.Set(E,TEXT("PulseCompletionCount"),nullptr,TEXT("0"));
    E=PulseValue(B,E,Material,nullptr,TEXT("1"));E=B.Set(E,TEXT("Active"),nullptr,TEXT("true"));
    B.Return(B.TickEnabled(E,true),true);Error+=B.Error;return B.OK;
}
bool PulseFinished(UBlueprint* BP,FString& Error)
{
    UEdGraph* G=nullptr;auto* Entry=Function(BP,TEXT("OSPlus_ExpansePulseFinished"),G);Graph B{BP,G};
    B.Self=B.Pin(B.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);
    B.Return(B.Set(Entry->GetThenPin(),TEXT("PulseCompletionCount"),B.Math(TEXT("Add_IntInt"),B.Get(TEXT("PulseCompletionCount")),nullptr,TEXT("1"))));
    Error+=B.Error;return B.OK;
}
void AdvancePulse(Graph& B,UEdGraphPin* E,UEdGraphPin* Delta)
{
    auto* Target=B.Get(TEXT("PulseMesh"));auto* Material=B.Get(TEXT("PulseMaterial"));auto* Owner=PulseOwner(B,E,Target,Material);
    E=B.Guard(E,B.Math(TEXT("EqualEqual_ObjectObject"),Owner,B.Get(TEXT("ExpectedOwner"))));
    E=B.Guard(E,B.Math(TEXT("EqualEqual_ObjectObject"),Target,B.Get(TEXT("TargetComponent"))));
    E=B.Guard(E,B.Math(TEXT("GreaterEqual_DoubleDouble"),Delta,nullptr,TEXT("0")));
    E=B.Guard(E,B.Math(TEXT("LessEqual_DoubleDouble"),Delta,nullptr,TEXT("30")));
    E=B.Set(E,TEXT("Elapsed"),B.Math(TEXT("Add_DoubleDouble"),B.Get(TEXT("Elapsed")),Delta));
    auto* Fade=B.Math(TEXT("Divide_DoubleDouble"),B.Math(TEXT("Subtract_DoubleDouble"),B.Get(TEXT("Elapsed")),nullptr,TEXT("7.5")),nullptr,TEXT("0.5"));
    auto* Clamp=B.Call(UKismetMathLibrary::StaticClass(),TEXT("FClamp"));B.Link(Fade,B.Pin(Clamp,TEXT("Value")));B.Default(Clamp,TEXT("Min"),TEXT("0"));B.Default(Clamp,TEXT("Max"),TEXT("1"));
    auto* Value=B.Call(UKismetMathLibrary::StaticClass(),TEXT("Subtract_DoubleDouble"));
    B.Default(Value,TEXT("A"),TEXT("1"));B.Link(Clamp->GetReturnValuePin(),B.Pin(Value,TEXT("B")));
    E=PulseValue(B,E,Material,Value->GetReturnValuePin());
    auto* Done=B.Node<UK2Node_IfThenElse>();B.Link(E,Done->GetExecPin());B.Link(B.Math(TEXT("GreaterEqual_DoubleDouble"),B.Get(TEXT("Elapsed")),nullptr,TEXT("8")),Done->GetConditionPin());
    auto* Finished=B.Set(Done->GetThenPin(),TEXT("PulseCompleted"),nullptr,TEXT("true"));
    Finished=B.Set(Finished,TEXT("Active"),nullptr,TEXT("false"));Finished=B.TickEnabled(Finished,false);
    Finished=B.Chain(Finished,B.Call(B.BP->SkeletonGeneratedClass,TEXT("OSPlus_ExpansePulseFinished"),B.Self));
    B.Return(B.Chain(Finished,B.Call(AActor::StaticClass(),TEXT("K2_DestroyActor"),B.Self)));B.Return(Done->GetElsePin());
}
bool Configure(UBlueprint* BP,int32 Mode,FString& Error)
{
    const TCHAR* Name=Mode==1?TEXT("ConfigureLinear"):Mode==2?TEXT("ConfigureMirrorScale"):TEXT("ConfigureMirrorRadius");
    UEdGraph* G=nullptr;auto* Entry=Function(BP,Name,G);Graph B{BP,G};B.ReturnsBool=true;B.Self=B.Pin(B.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);
    Entry->CreateUserDefinedPin(TEXT("Target"),Type(UEdGraphSchema_K2::PC_Object,USceneComponent::StaticClass()),EGPD_Output);
    if(Mode==1){Entry->CreateUserDefinedPin(TEXT("StartScale"),VectorType(),EGPD_Output);Entry->CreateUserDefinedPin(TEXT("EndScale"),VectorType(),EGPD_Output);Entry->CreateUserDefinedPin(TEXT("Duration"),DoubleType(),EGPD_Output);}
    if(Mode==2)Entry->CreateUserDefinedPin(TEXT("Source"),Type(UEdGraphSchema_K2::PC_Object,USceneComponent::StaticClass()),EGPD_Output);
    if(Mode==3){Entry->CreateUserDefinedPin(TEXT("Sphere"),Type(UEdGraphSchema_K2::PC_Object,USphereComponent::StaticClass()),EGPD_Output);Entry->CreateUserDefinedPin(TEXT("Divisor"),DoubleType(),EGPD_Output);}
    auto* E=B.TickEnabled(Entry->GetThenPin(),false);E=B.Set(E,TEXT("Active"),nullptr,TEXT("false"));auto* Target=B.Pin(Entry,TEXT("Target"));
    auto* Source=Mode==1?nullptr:B.Pin(Entry,Mode==2?TEXT("Source"):TEXT("Sphere"));auto* Owner=B.Owner(E,Target,Source);
    if(Mode==1){E=B.Number(E,B.Pin(Entry,TEXT("Duration")),TEXT("0"),TEXT("30"));E=B.Vector(E,B.Pin(Entry,TEXT("StartScale")));E=B.Vector(E,B.Pin(Entry,TEXT("EndScale")));}
    if(Mode==3)E=B.Number(E,B.Pin(Entry,TEXT("Divisor")),TEXT("0"),TEXT("1000000"));
    E=B.Set(E,TEXT("TargetComponent"),Target);E=B.Set(E,TEXT("ExpectedOwner"),Owner);E=B.Set(E,TEXT("Mode"),nullptr,*FString::FromInt(Mode));E=B.Set(E,TEXT("Elapsed"),nullptr,TEXT("0"));
    if(Mode==1){E=B.Set(E,TEXT("StartScale"),B.Pin(Entry,TEXT("StartScale")));E=B.Set(E,TEXT("EndScale"),B.Pin(Entry,TEXT("EndScale")));E=B.Set(E,TEXT("Duration"),B.Pin(Entry,TEXT("Duration")));E=B.Scale(E,Target,B.Pin(Entry,TEXT("StartScale")));}
    else {E=B.Set(E,TEXT("Duration"),nullptr,TEXT("30"));E=B.Set(E,Mode==2?TEXT("SourceComponent"):TEXT("SphereComponent"),Source);if(Mode==3)E=B.Set(E,TEXT("Divisor"),B.Pin(Entry,TEXT("Divisor")));}
    auto* Prerequisite=B.Call(AActor::StaticClass(),TEXT("AddTickPrerequisiteActor"),B.Self);B.Link(Owner,B.Pin(Prerequisite,TEXT("PrerequisiteActor")));E=B.Chain(E,Prerequisite);
    E=B.Set(E,TEXT("Active"),nullptr,TEXT("true"));E=B.TickEnabled(E,true);B.Return(E,true);Error+=B.Error;return B.OK;
}
bool MotionState(UBlueprint* BP)
{
    auto Add=[&](const TCHAR* N,FEdGraphPinType T,const TCHAR* D=TEXT(""))
    {if(!FBlueprintEditorUtils::AddMemberVariable(BP,N,T,D))return false;BP->NewVariables.Last().PropertyFlags|=CPF_Transient;return true;};
    return Add(TEXT("MotionComponent"),Type(UEdGraphSchema_K2::PC_Object,UPrimitiveComponent::StaticClass()))
        && Add(TEXT("MotionVisualChild"),Type(UEdGraphSchema_K2::PC_Object,UFXSystemComponent::StaticClass()))
        && Add(TEXT("MotionPhase"),DoubleType(),TEXT("0"))
        && Add(TEXT("RotationSpeed"),DoubleType(),TEXT("0"));
}

bool ConfigureMotion(UBlueprint* BP,int32 Mode,FString& Error)
{
    const bool Hover=Mode==4||Mode==6;
    const TCHAR* Name=Mode==6?TEXT("ConfigureDroneHoverWithEffect"):(Hover?TEXT("ConfigureDroneHover"):TEXT("ConfigureVelocityRoll"));
    const TCHAR* Parameter=Hover?TEXT("InitialPhase"):TEXT("RotationSpeed");
    UEdGraph* G=nullptr;auto* Entry=Function(BP,Name,G);Graph B{BP,G};B.ReturnsBool=true;
    B.Self=B.Pin(B.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);
    Entry->CreateUserDefinedPin(TEXT("Target"),Type(UEdGraphSchema_K2::PC_Object,UPrimitiveComponent::StaticClass()),EGPD_Output);
    Entry->CreateUserDefinedPin(Parameter,DoubleType(),EGPD_Output);
    if(Mode==6)Entry->CreateUserDefinedPin(TEXT("VisualChild"),Type(UEdGraphSchema_K2::PC_Object,UFXSystemComponent::StaticClass()),EGPD_Output);
    auto* E=B.TickEnabled(Entry->GetThenPin(),false);E=B.Set(E,TEXT("Active"),nullptr,TEXT("false"));
    auto* Target=B.Pin(Entry,TEXT("Target"));auto* Owner=B.Owner(E,Target);
    E=B.VisualLeaf(E,Target,Owner,Mode==6?B.Pin(Entry,TEXT("VisualChild")):nullptr);
    auto* Value=B.Pin(Entry,Parameter);
    if(Hover)
    {E=B.Guard(E,B.Math(TEXT("GreaterEqual_DoubleDouble"),Value,nullptr,TEXT("0")));E=B.Guard(E,B.Math(TEXT("LessEqual_DoubleDouble"),Value,nullptr,TEXT("1")));}
    else E=B.Number(E,Value,TEXT("-1000000"),TEXT("1000000"));
    E=B.Set(E,TEXT("TargetComponent"),Target);E=B.Set(E,TEXT("MotionComponent"),Target);E=B.Set(E,TEXT("ExpectedOwner"),Owner);
    E=B.Set(E,TEXT("Mode"),nullptr,*FString::FromInt(Mode));E=B.Set(E,TEXT("Elapsed"),nullptr,TEXT("0"));
    E=B.Set(E,Hover?TEXT("MotionPhase"):TEXT("RotationSpeed"),Value);
    if(Mode==6)E=B.Set(E,TEXT("MotionVisualChild"),B.Pin(Entry,TEXT("VisualChild")));
    auto* Prerequisite=B.Call(AActor::StaticClass(),TEXT("AddTickPrerequisiteActor"),B.Self);
    B.Link(Owner,B.Pin(Prerequisite,TEXT("PrerequisiteActor")));E=B.Chain(E,Prerequisite);
    E=B.Set(E,TEXT("Active"),nullptr,TEXT("true"));E=B.TickEnabled(E,true);B.Return(E,true);Error+=B.Error;return B.OK;
}

// These are the precise authority-skipped visual tails, not an invocation of
// either actor's mixed gameplay Tick graph. Stock actor/component calls only.
void AdvanceMotion(Graph& B,UEdGraphPin* E,UEdGraphPin* Owner,UEdGraphPin* Delta)
{
    auto* Target=B.Get(TEXT("MotionComponent"));B.Owner(E,Target);
    auto* WithEffect=B.Node<UK2Node_IfThenElse>();B.Link(E,WithEffect->GetExecPin());
    B.Link(B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("6")),WithEffect->GetConditionPin());
    auto* EffectValid=B.VisualLeaf(WithEffect->GetThenPin(),Target,Owner,B.Get(TEXT("MotionVisualChild")));
    auto* LeafValid=B.VisualLeaf(WithEffect->GetElsePin(),Target,Owner);
    E=B.Guard(EffectValid,B.Math(TEXT("EqualEqual_ObjectObject"),Target,B.Get(TEXT("TargetComponent"))));
    B.Link(LeafValid,E->GetOwningNode()->FindPin(UEdGraphSchema_K2::PN_Execute));
    auto* Hover=B.Node<UK2Node_IfThenElse>();B.Link(E,Hover->GetExecPin());
    B.Link(B.Math(TEXT("BooleanOR"),B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("4")),B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("6"))),Hover->GetConditionPin());
    auto* HE=B.Set(Hover->GetThenPin(),TEXT("MotionPhase"),B.Math(TEXT("Add_DoubleDouble"),B.Get(TEXT("MotionPhase")),B.Math(TEXT("Multiply_DoubleDouble"),Delta,nullptr,TEXT("0.5"))));
    auto* Wrap=B.Node<UK2Node_IfThenElse>();B.Link(HE,Wrap->GetExecPin());
    B.Link(B.Math(TEXT("Greater_DoubleDouble"),B.Get(TEXT("MotionPhase")),nullptr,TEXT("1")),Wrap->GetConditionPin());
    // A select would re-evaluate after the phase write. Join the two exec paths
    // at the location call so the original >1 reset (not modulo) is exact.
    auto* Reset=B.Set(Wrap->GetThenPin(),TEXT("MotionPhase"),nullptr,TEXT("0"));
    auto* PiCall=B.Call(UKismetMathLibrary::StaticClass(),TEXT("GetPI"));
    auto* Phase=B.Math(TEXT("Multiply_DoubleDouble"),B.Get(TEXT("MotionPhase")),B.Math(TEXT("Multiply_DoubleDouble"),PiCall->GetReturnValuePin(),nullptr,TEXT("2")));
    auto* Sin=B.Call(UKismetMathLibrary::StaticClass(),TEXT("Sin"));B.Link(Phase,B.Pin(Sin,TEXT("A")));
    auto* Offset=B.Call(UKismetMathLibrary::StaticClass(),TEXT("MakeVector"));
    B.Link(B.Math(TEXT("Multiply_DoubleDouble"),Sin->GetReturnValuePin(),nullptr,TEXT("2")),B.Pin(Offset,TEXT("Z")));
    auto* Location=B.Call(USceneComponent::StaticClass(),TEXT("K2_GetComponentLocation"),Target);
    auto* Move=B.Call(USceneComponent::StaticClass(),TEXT("K2_SetWorldLocation"),Target);
    B.Link(B.Math(TEXT("Add_VectorVector"),Location->GetReturnValuePin(),Offset->GetReturnValuePin()),B.Pin(Move,TEXT("NewLocation")));
    B.Default(Move,TEXT("bSweep"),TEXT("false"));B.Default(Move,TEXT("bTeleport"),TEXT("false"));
    B.Link(Reset,Move->GetExecPin());B.Link(Wrap->GetElsePin(),Move->GetExecPin());B.Return(Move->GetThenPin());

    auto* RE=B.Guard(Hover->GetElsePin(),B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("5")));
    auto* Velocity=B.Call(AActor::StaticClass(),TEXT("GetVelocity"),Owner);RE=B.Vector(B.Chain(RE,Velocity),Velocity->GetReturnValuePin());
    auto* Speed=B.Call(UKismetMathLibrary::StaticClass(),TEXT("VSize"));B.Link(Velocity->GetReturnValuePin(),B.Pin(Speed,TEXT("A")));
    auto* Angle=B.Math(TEXT("Multiply_DoubleDouble"),B.Math(TEXT("Multiply_DoubleDouble"),Delta,Speed->GetReturnValuePin()),B.Get(TEXT("RotationSpeed")));
    auto* Rotation=B.Call(UKismetMathLibrary::StaticClass(),TEXT("MakeRotator"));B.Link(Angle,B.Pin(Rotation,TEXT("Roll")));
    auto* Roll=B.Call(USceneComponent::StaticClass(),TEXT("K2_AddLocalRotation"),Target);B.Link(Rotation->GetReturnValuePin(),B.Pin(Roll,TEXT("DeltaRotation")));
    B.Default(Roll,TEXT("bSweep"),TEXT("false"));B.Default(Roll,TEXT("bTeleport"),TEXT("false"));B.Return(B.Chain(RE,Roll));
}

bool Advance(UBlueprint* BP,FString& Error)
{
    UEdGraph* G=nullptr;auto* Entry=Function(BP,TEXT("Advance"),G);Entry->CreateUserDefinedPin(TEXT("DeltaSeconds"),DoubleType(),EGPD_Output);
    Graph B{BP,G};B.Self=B.Pin(B.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);auto* E=B.Guard(Entry->GetThenPin(),B.Get(TEXT("Active")));
    if(BP->SkeletonGeneratedClass->FindPropertyByName(TEXT("PulseMaterial")))
    {
        auto* Pulse=B.Node<UK2Node_IfThenElse>();B.Link(E,Pulse->GetExecPin());
        B.Link(B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("7")),Pulse->GetConditionPin());
        AdvancePulse(B,Pulse->GetThenPin(),B.Pin(Entry,TEXT("DeltaSeconds")));E=Pulse->GetElsePin();
    }
    auto* Target=B.Get(TEXT("TargetComponent"));auto* Owner=B.Owner(E,Target);E=B.Guard(E,B.Math(TEXT("EqualEqual_ObjectObject"),Owner,B.Get(TEXT("ExpectedOwner"))));
    // Ordered bounds reject NaN/Inf. Zero delta is valid during paused editor controls.
    E=B.Guard(E,B.Math(TEXT("GreaterEqual_DoubleDouble"),B.Pin(Entry,TEXT("DeltaSeconds")),nullptr,TEXT("0")));E=B.Guard(E,B.Math(TEXT("LessEqual_DoubleDouble"),B.Pin(Entry,TEXT("DeltaSeconds")),nullptr,TEXT("30")));
    E=B.Set(E,TEXT("Elapsed"),B.Math(TEXT("Add_DoubleDouble"),B.Get(TEXT("Elapsed")),B.Pin(Entry,TEXT("DeltaSeconds"))));
    auto* Linear=B.Node<UK2Node_IfThenElse>();B.Link(E,Linear->GetExecPin());B.Link(B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("1")),Linear->GetConditionPin());
    auto* Ratio=B.Math(TEXT("Divide_DoubleDouble"),B.Get(TEXT("Elapsed")),B.Get(TEXT("Duration")));auto* Clamp=B.Call(UKismetMathLibrary::StaticClass(),TEXT("FClamp"));B.Link(Ratio,B.Pin(Clamp,TEXT("Value")));B.Default(Clamp,TEXT("Min"),TEXT("0"));B.Default(Clamp,TEXT("Max"),TEXT("1"));
    auto* Lerp=B.Call(UKismetMathLibrary::StaticClass(),TEXT("VLerp"));B.Link(B.Get(TEXT("StartScale")),B.Pin(Lerp,TEXT("A")));B.Link(B.Get(TEXT("EndScale")),B.Pin(Lerp,TEXT("B")));B.Link(Clamp->GetReturnValuePin(),B.Pin(Lerp,TEXT("Alpha")));
    auto* LE=B.Scale(Linear->GetThenPin(),Target,Lerp->GetReturnValuePin());
    auto* Done=B.Node<UK2Node_IfThenElse>();B.Link(LE,Done->GetExecPin());B.Link(B.Math(TEXT("GreaterEqual_DoubleDouble"),B.Get(TEXT("Elapsed")),B.Get(TEXT("Duration"))),Done->GetConditionPin());B.Finish(Done->GetThenPin());B.Return(Done->GetElsePin());
    // Motion lifetime belongs to the native owner. The existing scale mirrors
    // retain their original bound, but live motion never expires at 30 seconds.
    auto* Motion=B.Node<UK2Node_IfThenElse>();B.Link(Linear->GetElsePin(),Motion->GetExecPin());
    B.Link(B.Math(TEXT("Greater_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("3")),Motion->GetConditionPin());
    AdvanceMotion(B,Motion->GetThenPin(),Owner,B.Pin(Entry,TEXT("DeltaSeconds")));
    auto* ME=B.Guard(Motion->GetElsePin(),B.Math(TEXT("Less_DoubleDouble"),B.Get(TEXT("Elapsed")),nullptr,TEXT("30")));
    auto* Mirror=B.Node<UK2Node_IfThenElse>();B.Link(ME,Mirror->GetExecPin());B.Link(B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("2")),Mirror->GetConditionPin());
    auto* SE=Mirror->GetThenPin();auto* Source=B.Get(TEXT("SourceComponent"));B.Owner(SE,Target,Source);auto* Scale=B.Call(USceneComponent::StaticClass(),TEXT("K2_GetComponentScale"),Source);SE=B.Chain(SE,Scale);SE=B.Vector(SE,Scale->GetReturnValuePin());B.Return(B.Scale(SE,Target,Scale->GetReturnValuePin()));
    auto* RE=B.Guard(Mirror->GetElsePin(),B.Math(TEXT("EqualEqual_IntInt"),B.Get(TEXT("Mode")),nullptr,TEXT("3")));auto* Sphere=B.Get(TEXT("SphereComponent"));B.Owner(RE,Target,Sphere);
    auto* Radius=B.Call(USphereComponent::StaticClass(),TEXT("GetUnscaledSphereRadius"),Sphere);RE=B.Chain(RE,Radius);RE=B.Guard(RE,B.Math(TEXT("GreaterEqual_DoubleDouble"),Radius->GetReturnValuePin(),nullptr,TEXT("0")));RE=B.Guard(RE,B.Math(TEXT("LessEqual_DoubleDouble"),Radius->GetReturnValuePin(),nullptr,TEXT("1000000")));
    auto* XY=B.Math(TEXT("Divide_DoubleDouble"),Radius->GetReturnValuePin(),B.Get(TEXT("Divisor")));auto* Make=B.Call(UKismetMathLibrary::StaticClass(),TEXT("MakeVector"));B.Link(XY,B.Pin(Make,TEXT("X")));B.Link(XY,B.Pin(Make,TEXT("Y")));B.Default(Make,TEXT("Z"),TEXT("1"));B.Return(B.Scale(RE,Target,Make->GetReturnValuePin()));
    Error+=B.Error;return B.OK;
}
void Defaults(UBlueprint* BP)
{auto* C=CastChecked<AActor>(BP->GeneratedClass->GetDefaultObject());C->SetReplicates(false);C->PrimaryActorTick.bCanEverTick=true;C->PrimaryActorTick.bStartWithTickEnabled=false;C->PrimaryActorTick.bAllowTickOnDedicatedServer=false;C->PrimaryActorTick.SetTickFunctionEnable(false);C->SetActorEnableCollision(false);}
bool Build(UBlueprint* BP,FString& Error)
{
    if(!State(BP)||!MotionState(BP)||!PulseState(BP)){Error=TEXT("State failed");return false;}FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
    bool OK=Configure(BP,1,Error)&Configure(BP,2,Error)&Configure(BP,3,Error)&ConfigureMotion(BP,4,Error)&ConfigureMotion(BP,5,Error)&ConfigureMotion(BP,6,Error)&ConfigurePulse(BP,Error)&PulseFinished(BP,Error);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
    if(!OK||BP->Status==BS_Error){Error+=TEXT("Configuration compile failed");return false;}
    OK=Advance(BP,Error);
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);if(!OK||BP->Status==BS_Error){Error+=TEXT("Function compile failed");return false;}
    UEdGraph* G=BP->UbergraphPages.Num()?BP->UbergraphPages[0].Get():nullptr;if(!G){Error+=TEXT("EventGraph missing");return false;}
    Graph B{BP,G};B.Self=B.Pin(B.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);
    FGraphNodeCreator<UK2Node_Event> C(*G);auto* Tick=C.CreateNode();Tick->EventReference.SetExternalMember(TEXT("ReceiveTick"),AActor::StaticClass());Tick->bOverrideFunction=true;C.Finalize();
    auto* Step=B.Call(BP->SkeletonGeneratedClass,TEXT("Advance"),B.Self);B.Link(B.Pin(Tick,TEXT("DeltaSeconds")),B.Pin(Step,TEXT("DeltaSeconds")));B.Chain(Tick->FindPin(UEdGraphSchema_K2::PN_Then),Step);
        // Actor construction runs on the real spawned instance, including deferred
    // FinishSpawningActor. A saved start flag alone does not clear an already
    // enabled native tick state on an editor-spawned instance.
    UEdGraph* Construction=nullptr;
    for(const auto& Page:BP->FunctionGraphs)if(Page->GetFName()==UEdGraphSchema_K2::FN_UserConstructionScript)Construction=Page.Get();
    if(!Construction)Construction=FKismetEditorUtilities::CreateUserConstructionScript(BP);
    Graph Init{BP,Construction};Init.Self=Init.Pin(Init.Node<UK2Node_Self>(),UEdGraphSchema_K2::PN_Self);
    UK2Node_FunctionEntry* InitEntry=nullptr;
    for(const auto& N:Construction->Nodes)if(auto* Found=Cast<UK2Node_FunctionEntry>(N.Get()))InitEntry=Found;
    if(!InitEntry){Error+=TEXT("Construction entry missing; ");return false;}
    Init.Return(Init.TickEnabled(InitEntry->GetThenPin(),false));
    FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);Error+=B.Error+Init.Error;if(BP->Status==BS_Error||!B.OK||!Init.OK)return false;Defaults(BP);return true;
}

bool Invoke(AActor* A,const TCHAR* Name,TFunctionRef<void(UFunction*,uint8*)> Fill)
{
    auto* F=A->FindFunction(Name);if(!F)return false;FStructOnScope P(F);Fill(F,P.GetStructMemory());A->ProcessEvent(F,P.GetStructMemory());
    auto* R=FindFProperty<FBoolProperty>(F,TEXT("ReturnValue"));return !R||R->GetPropertyValue_InContainer(P.GetStructMemory());
}
void Object(UFunction* F,uint8* P,const TCHAR* N,UObject* V){CastFieldChecked<FObjectPropertyBase>(F->FindPropertyByName(N))->SetObjectPropertyValue_InContainer(P,V);}
void Number(UFunction* F,uint8* P,const TCHAR* N,double V){auto* Q=CastFieldChecked<FNumericProperty>(F->FindPropertyByName(N));Q->SetFloatingPointPropertyValue(Q->ContainerPtrToValuePtr<void>(P),V);}
void Vector(UFunction* F,uint8* P,const TCHAR* N,FVector V){auto* Q=CastFieldChecked<FStructProperty>(F->FindPropertyByName(N));Q->CopyCompleteValue(Q->ContainerPtrToValuePtr<void>(P),&V);}
bool Flag(AActor* A){return CastFieldChecked<FBoolProperty>(A->GetClass()->FindPropertyByName(TEXT("Active")))->GetPropertyValue_InContainer(A);}
bool Controls(UBlueprint* BP,FString& Detail)
{
    auto* W=GEditor?GEditor->GetEditorWorldContext().World():nullptr;if(!W||!BP||!BP->GeneratedClass){Detail+=TEXT("No editor world/class; ");return false;}
    TGuardValue<bool> Scripts(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters SP;SP.ObjectFlags|=RF_Transient;SP.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Owner=W->SpawnActor<AActor>(AActor::StaticClass(),SP);auto* Other=W->SpawnActor<AActor>(AActor::StaticClass(),SP);TArray<AActor*> Drivers;
    auto Scene=[&](AActor* O){auto* C=NewObject<USceneComponent>(O);O->AddInstanceComponent(C);C->RegisterComponent();return C;};
    auto* Target=Scene(Owner);auto* Source=Scene(Owner);auto* Wrong=Scene(Other);auto* Sphere=NewObject<USphereComponent>(Owner);Owner->AddInstanceComponent(Sphere);Sphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);Sphere->RegisterComponent();
    auto Driver=[&](){SP.Owner=Owner;auto* D=W->SpawnActor<AActor>(BP->GeneratedClass,SP);Drivers.Add(D);return D;};
    auto Step=[&](AActor* D,double Delta){Invoke(D,TEXT("ReceiveTick"),[&](UFunction* F,uint8* P){Number(F,P,TEXT("DeltaSeconds"),Delta);});};
    auto Linear=[&](AActor* D,USceneComponent* T,double Duration){return Invoke(D,TEXT("ConfigureLinear"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),T);Vector(F,P,TEXT("StartScale"),FVector(1,2,3));Vector(F,P,TEXT("EndScale"),FVector(3,4,5));Number(F,P,TEXT("Duration"),Duration);});};
    int32 Passed=0,Total=0;auto Check=[&](bool B,const TCHAR* N){++Total;if(B)++Passed;else Detail+=FString(N)+TEXT("; ");};
    const auto* CDO=Cast<AActor>(BP->GeneratedClass->GetDefaultObject());Check(CDO&&!CDO->GetIsReplicated()&&CDO->PrimaryActorTick.bCanEverTick&&!CDO->PrimaryActorTick.bStartWithTickEnabled,TEXT("defaults"));
    auto* L=Driver();Check(!L->IsActorTickEnabled()&&!Flag(L),TEXT("idle"));Check(Linear(L,Target,1)&&Flag(L)&&L->IsActorTickEnabled()&&Target->GetComponentScale().Equals(FVector(1,2,3)),TEXT("linear initial"));
    Step(L,0.5);Check(Target->GetComponentScale().Equals(FVector(2,3,4))&&Flag(L),TEXT("linear midpoint"));Step(L,0.8);Check(Target->GetComponentScale().Equals(FVector(3,4,5))&&!Flag(L)&&L->IsActorBeingDestroyed(),TEXT("linear end"));
    for(double Duration:{0.0,-1.0,31.0,std::numeric_limits<double>::infinity()})Check(!Linear(Driver(),Target,Duration),TEXT("duration rejected"));
    Check(!Linear(Driver(),nullptr,1),TEXT("null rejected"));Check(!Linear(Driver(),Wrong,1),TEXT("foreign rejected"));
    auto* M=Driver();Check(Invoke(M,TEXT("ConfigureMirrorScale"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),Target);Object(F,P,TEXT("Source"),Source);}),TEXT("mirror configure"));
    Source->SetWorldScale3D(FVector(4,5,6));Step(M,0.1);Check(Target->GetComponentScale().Equals(FVector(4,5,6))&&Source->GetComponentScale().Equals(FVector(4,5,6)),TEXT("mirror source unchanged"));
    Source->SetWorldScale3D(FVector(7,8,9));Step(M,0.1);Check(Target->GetComponentScale().Equals(FVector(7,8,9)),TEXT("mirror follows"));
    Check(!Invoke(Driver(),TEXT("ConfigureMirrorScale"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),Target);Object(F,P,TEXT("Source"),Target);}),TEXT("self source rejected"));
    auto* R=Driver();Check(Invoke(R,TEXT("ConfigureMirrorRadius"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),Target);Object(F,P,TEXT("Sphere"),Sphere);Number(F,P,TEXT("Divisor"),100);}),TEXT("radius configure"));
    Sphere->SetSphereRadius(250);Step(R,0.1);Check(Target->GetComponentScale().Equals(FVector(2.5,2.5,1))&&Sphere->GetUnscaledSphereRadius()==250,TEXT("radius source unchanged"));
    Sphere->SetSphereRadius(100);Step(R,0.1);Check(Target->GetComponentScale().Equals(FVector(1)),TEXT("radius follows"));
    Step(R,30);Check(!Flag(R)&&R->IsActorBeingDestroyed(),TEXT("mirror expires"));
    Source->DestroyComponent();Step(M,0.1);Check(!Flag(M)&&M->IsActorBeingDestroyed(),TEXT("component destroyed"));
    auto* O=Driver();Check(Linear(O,Target,1),TEXT("owner fixture"));O->SetOwner(Other);Step(O,0.1);Check(!Flag(O)&&O->IsActorBeingDestroyed(),TEXT("owner changed"));
    for(auto* D:Drivers)if(IsValid(D)&&!D->IsActorBeingDestroyed())W->DestroyActor(D);W->DestroyActor(Owner);W->DestroyActor(Other);
    Detail+=FString::Printf(TEXT("%s %d/%d actual graph controls; "),*BP->GetPathName(),Passed,Total);return Passed==Total;
}

bool MotionControls(UBlueprint* BP,FString& Detail)
{
    auto* W=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!W||!BP||!BP->GeneratedClass){Detail+=TEXT("No motion editor world/class; ");return false;}
    TGuardValue<bool> Scripts(GAllowActorScriptExecutionInEditor,true);FActorSpawnParameters SP;
    SP.ObjectFlags|=RF_Transient;SP.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* Owner=W->SpawnActor<AActor>(AActor::StaticClass(),SP);auto* Other=W->SpawnActor<AActor>(AActor::StaticClass(),SP);
    TArray<AActor*> Drivers;
    auto Mesh=[&](AActor* O){auto* C=NewObject<UStaticMeshComponent>(O);O->AddInstanceComponent(C);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);C->RegisterComponent();return C;};
    auto* Root=Mesh(Owner);Owner->SetRootComponent(Root);Root->SetWorldLocation(FVector(10,20,30));
    auto* Target=Mesh(Owner);Target->AttachToComponent(Root,FAttachmentTransformRules::KeepRelativeTransform);
    auto* Wrong=Mesh(Other);
    auto Driver=[&](){SP.Owner=Owner;auto* D=W->SpawnActor<AActor>(BP->GeneratedClass,SP);Drivers.Add(D);return D;};
    auto Configure=[&](AActor* D,UPrimitiveComponent* T,bool Hover,double Value){return Invoke(D,Hover?TEXT("ConfigureDroneHover"):TEXT("ConfigureVelocityRoll"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),T);Number(F,P,Hover?TEXT("InitialPhase"):TEXT("RotationSpeed"),Value);});};
    auto Step=[&](AActor* D,double Delta){Invoke(D,TEXT("ReceiveTick"),[&](UFunction* F,uint8* P){Number(F,P,TEXT("DeltaSeconds"),Delta);});};
    int32 Passed=0,Total=0;auto Check=[&](bool Good,const TCHAR* Name){++Total;if(Good)++Passed;else Detail+=FString(Name)+TEXT("; ");};
    const FVector Origin=Target->GetComponentLocation();const FTransform RootBefore=Root->GetComponentTransform();
    auto* H=Driver();Check(Configure(H,Target,true,0)&&Flag(H)&&H->IsActorTickEnabled(),TEXT("hover configure"));
    Check(Target->GetComponentLocation().Equals(Origin),TEXT("hover configure leaves native spawn pose"));
    Step(H,0.5);Check(Target->GetComponentLocation().Equals(Origin+FVector(0,0,2)),TEXT("hover quarter cycle"));
    Step(H,0.5);Check(Target->GetComponentLocation().Equals(Origin+FVector(0,0,2)),TEXT("hover cumulative midpoint"));
    Step(H,0.5);Check(Target->GetComponentLocation().Equals(Origin),TEXT("hover negative displacement"));
    Step(H,0.5);Step(H,0.02);Check(Target->GetComponentLocation().Equals(Origin),TEXT("hover strict wrap reset"));
    Check(Root->GetComponentTransform().Equals(RootBefore)&&Target->GetCollisionEnabled()==ECollisionEnabled::NoCollision,TEXT("hover root and collision unchanged"));
    Step(H,30);Check(Flag(H)&&!H->IsActorBeingDestroyed(),TEXT("live hover owner exceeds thirty seconds"));
    for(double Phase:{-0.1,1.1,std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN()})
        Check(!Configure(Driver(),Target,true,Phase),TEXT("invalid phase rejected"));
    Target->SetRelativeRotation(FRotator::ZeroRotator);Root->ComponentVelocity=FVector(300,400,0);
    auto* R=Driver();Check(Configure(R,Target,false,0.1),TEXT("roll configure"));
    Step(R,0.25);Check(Target->GetRelativeRotation().Equals(FRotator(0,0,12.5)),TEXT("roll uses velocity magnitude"));
    Root->ComponentVelocity=FVector(-600,0,0);Step(R,0.25);
    Check(Target->GetRelativeRotation().Equals(FRotator(0,0,27.5)),TEXT("roll follows native velocity changes"));
    Root->ComponentVelocity=FVector::ZeroVector;Step(R,0.25);
    Check(Target->GetRelativeRotation().Equals(FRotator(0,0,27.5)),TEXT("stationary roll stops"));
    Check(Root->GetComponentTransform().Equals(RootBefore)&&Root->ComponentVelocity.IsZero()&&Target->GetCollisionEnabled()==ECollisionEnabled::NoCollision,TEXT("roll gameplay state unchanged"));
    for(double Speed:{std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN()})
        Check(!Configure(Driver(),Target,false,Speed),TEXT("invalid speed rejected"));
    Check(!Configure(Driver(),Root,false,1),TEXT("root target rejected"));
    Check(!Configure(Driver(),Wrong,false,1),TEXT("foreign target rejected"));
    Check(!Configure(Driver(),nullptr,false,1),TEXT("null target rejected"));
    auto* Child=Mesh(Owner);Child->AttachToComponent(Target,FAttachmentTransformRules::KeepRelativeTransform);
    Check(!Configure(Driver(),Target,false,1),TEXT("nonleaf target rejected"));Child->DestroyComponent();
    auto FX=[&](AActor* O,USceneComponent* Parent){auto* C=NewObject<UParticleSystemComponent>(O);O->AddInstanceComponent(C);C->SetAutoActivate(false);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);C->RegisterComponent();C->AttachToComponent(Parent,FAttachmentTransformRules::KeepRelativeTransform);return C;};
    auto ConfigureFX=[&](AActor* D,UFXSystemComponent* C){return Invoke(D,TEXT("ConfigureDroneHoverWithEffect"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),Target);Number(F,P,TEXT("InitialPhase"),0);Object(F,P,TEXT("VisualChild"),C);});};
    // A pool may own the Niagara object. Only its exact visual attachment is
    // authoritative; unrelated actor/component children remain forbidden.
    auto* Effect=FX(Other,Target);auto* FXDriver=Driver();const FVector FXOrigin=Target->GetComponentLocation();
    Check(ConfigureFX(FXDriver,Effect),TEXT("exact pooled visual child admitted"));Step(FXDriver,0.5);
    Check(Flag(FXDriver)&&Target->GetComponentLocation().Equals(FXOrigin+FVector(0,0,2)),TEXT("visual child follows hover"));
    Check(!Configure(Driver(),Target,true,0),TEXT("old hover still rejects children"));
    Check(!ConfigureFX(Driver(),nullptr),TEXT("missing expected effect rejected"));
    auto* Extra=Mesh(Owner);Extra->AttachToComponent(Target,FAttachmentTransformRules::KeepRelativeTransform);
    Check(!ConfigureFX(Driver(),Effect),TEXT("extra mesh child rejected"));Extra->DestroyComponent();
    auto* Nested=Mesh(Owner);Nested->AttachToComponent(Effect,FAttachmentTransformRules::KeepRelativeTransform);
    Check(!ConfigureFX(Driver(),Effect),TEXT("effect gameplay descendant rejected"));Nested->DestroyComponent();
    Effect->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Check(!ConfigureFX(Driver(),Effect),TEXT("effect collision rejected"));Effect->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Effect->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);Step(FXDriver,0.1);
    Check(!Flag(FXDriver)&&FXDriver->IsActorBeingDestroyed(),TEXT("detached effect retires driver"));Effect->DestroyComponent();
    auto* Replacement=FX(Owner,Target);auto* ReplacementDriver=Driver();
    Check(ConfigureFX(ReplacementDriver,Replacement),TEXT("replacement fixture"));Replacement->DestroyComponent();
    auto* Unexpected=FX(Owner,Target);Step(ReplacementDriver,0.1);
    Check(!Flag(ReplacementDriver)&&ReplacementDriver->IsActorBeingDestroyed(),TEXT("different visual child rejected"));Unexpected->DestroyComponent();
    Target->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Check(!Configure(Driver(),Target,false,1),TEXT("collision target rejected"));Step(R,0.1);
    Check(!Flag(R)&&R->IsActorBeingDestroyed(),TEXT("changed collision stops driver"));Target->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    auto* Gone=Driver();Check(Configure(Gone,Target,false,1),TEXT("destroyed component fixture"));Target->DestroyComponent();Step(Gone,0.1);
    Check(!Flag(Gone)&&Gone->IsActorBeingDestroyed(),TEXT("destroyed visual stops driver"));
    Target=Mesh(Owner);auto* Changed=Driver();Check(Configure(Changed,Target,true,0),TEXT("changed owner fixture"));Changed->SetOwner(Other);Step(Changed,0.1);
    Check(!Flag(Changed)&&Changed->IsActorBeingDestroyed(),TEXT("changed owner stops driver"));
    auto* BadDelta=Driver();Check(Configure(BadDelta,Target,true,0),TEXT("invalid delta fixture"));Step(BadDelta,std::numeric_limits<double>::quiet_NaN());
    Check(!Flag(BadDelta)&&BadDelta->IsActorBeingDestroyed(),TEXT("invalid delta stops driver"));
    for(auto* D:Drivers)if(IsValid(D)&&!D->IsActorBeingDestroyed())W->DestroyActor(D);W->DestroyActor(Owner);W->DestroyActor(Other);
    Detail+=FString::Printf(TEXT("%s %d/%d actual motion graph controls; "),*BP->GetPathName(),Passed,Total);return Passed==Total;
}
bool PulseControls(UBlueprint* BP,FString& Detail)
{
    auto* W=GEditor?GEditor->GetEditorWorldContext().World():nullptr;
    if(!W||!BP||!BP->GeneratedClass||!BP->GeneratedClass->FindFunctionByName(TEXT("ConfigureExpansePulse")))
    {Detail+=TEXT("No editor world/pulse class; ");return false;}
    TGuardValue<bool> Scripts(GAllowActorScriptExecutionInEditor,true);
    FActorSpawnParameters SP;SP.ObjectFlags|=RF_Transient;SP.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* PreviousState=W->GetGameState();auto* FixtureState=W->SpawnActor<AGameStateBase>(AGameStateBase::StaticClass(),SP);W->SetGameState(FixtureState);
    auto* Streamed=NewObject<ULevel>(W,NAME_None,RF_Transient);Streamed->OwningWorld=W;
    SP.OverrideLevel=Streamed;auto* Owner=W->SpawnActor<AActor>(AActor::StaticClass(),SP);
    SP.OverrideLevel=W->PersistentLevel;auto* Other=W->SpawnActor<AActor>(AActor::StaticClass(),SP);
    TArray<AActor*> Drivers;
    auto Mesh=[&](AActor* O){auto* C=NewObject<UStaticMeshComponent>(O);O->AddInstanceComponent(C);C->SetCollisionEnabled(ECollisionEnabled::NoCollision);C->RegisterComponent();return C;};
    auto* Target=Mesh(Owner);Owner->SetRootComponent(Target);Target->SetWorldLocation(FVector(12,34,56));auto* Wrong=Mesh(Other);
    auto* Material=UMaterialInstanceDynamic::Create(UMaterial::GetDefaultMaterial(MD_Surface),Target);Target->SetMaterial(0,Material);
    auto* OtherMaterial=UMaterialInstanceDynamic::Create(UMaterial::GetDefaultMaterial(MD_Surface),Wrong);Wrong->SetMaterial(0,OtherMaterial);
    auto Driver=[&](){SP.Owner=Owner;SP.OverrideLevel=W->PersistentLevel;auto* D=W->SpawnActor<AActor>(BP->GeneratedClass,SP);Drivers.Add(D);return D;};
    auto Configure=[&](AActor* D,UMeshComponent* T,UMaterialInstanceDynamic* M){return Invoke(D,TEXT("ConfigureExpansePulse"),[&](UFunction* F,uint8* P){Object(F,P,TEXT("Target"),T);Object(F,P,TEXT("Material"),M);});};
    auto Step=[&](AActor* D,double Delta){Invoke(D,TEXT("ReceiveTick"),[&](UFunction* F,uint8* P){Number(F,P,TEXT("DeltaSeconds"),Delta);});};
    auto Completed=[&](AActor* D){return CastFieldChecked<FBoolProperty>(D->GetClass()->FindPropertyByName(TEXT("PulseCompleted")))->GetPropertyValue_InContainer(D);};
    auto Completions=[&](AActor* D){return CastFieldChecked<FIntProperty>(D->GetClass()->FindPropertyByName(TEXT("PulseCompletionCount")))->GetPropertyValue_InContainer(D);};
    auto Value=[&](){return Material->K2_GetScalarParameterValue(TEXT("Emissive_Opacity"));};
    int32 Passed=0,Total=0;auto Check=[&](bool Good,const TCHAR* Name){++Total;if(Good)++Passed;else Detail+=FString(Name)+TEXT("; ");};
    const auto Before=Target->GetComponentTransform();auto* Pulse=Driver();
    Check(Pulse->GetLevel()!=Owner->GetLevel()&&Pulse->GetWorld()==Owner->GetWorld(),TEXT("native streamed owner fixture"));
    Check(!Flag(Pulse)&&!Pulse->IsActorTickEnabled(),TEXT("pulse initially idle"));
    Check(Configure(Pulse,Target,Material)&&Flag(Pulse)&&Pulse->IsActorTickEnabled()&&Value()==1&&!Completed(Pulse),TEXT("pulse configure and first authored key"));
    Step(Pulse,0);Check(Value()==1&&Completions(Pulse)==0,TEXT("zero delta preserves initial key"));
    Step(Pulse,7.5);Check(Value()==1&&Flag(Pulse)&&!Completed(Pulse),TEXT("authored 7.5 second hold"));
    Step(Pulse,0.25);Check(FMath::IsNearlyEqual(Value(),0.5f)&&Flag(Pulse),TEXT("authored linear fade midpoint"));
    Step(Pulse,0.25);Check(Value()==0&&!Flag(Pulse)&&Completed(Pulse)&&Completions(Pulse)==1&&Pulse->IsActorBeingDestroyed(),TEXT("eight second finish emits once and destroys driver"));
    Check(Target->GetComponentTransform().Equals(Before)&&Target->GetCollisionEnabled()==ECollisionEnabled::NoCollision,TEXT("pulse never changes geometry or collision"));
    auto* Overshoot=Driver();Check(Configure(Overshoot,Target,Material),TEXT("overshoot setup"));Step(Overshoot,9);
    Check(Value()==0&&Completed(Overshoot)&&Completions(Overshoot)==1,TEXT("elapsed overshoot clamps and completes once"));
    for(double Delta:{-1.0,31.0,std::numeric_limits<double>::infinity(),std::numeric_limits<double>::quiet_NaN()})
    {auto* D=Driver();Configure(D,Target,Material);Step(D,Delta);Check(!Flag(D)&&D->IsActorBeingDestroyed()&&!Completed(D)&&Completions(D)==0&&Value()==1,TEXT("invalid delta stops without pulse completion or material mutation"));}
    Check(!Configure(Driver(),nullptr,Material),TEXT("null pulse mesh rejected"));
    Check(!Configure(Driver(),Target,nullptr),TEXT("null pulse material rejected"));
    Check(!Configure(Driver(),Wrong,OtherMaterial),TEXT("foreign component owner rejected"));
    Check(!Configure(Driver(),Target,OtherMaterial),TEXT("foreign material rejected"));
    auto* Replicated=Driver();Replicated->SetReplicates(true);Check(!Configure(Replicated,Target,Material),TEXT("replicated driver rejected"));
    auto* Changed=Driver();Configure(Changed,Target,Material);Target->SetMaterial(0,OtherMaterial);Step(Changed,0.1);
    Check(!Flag(Changed)&&Changed->IsActorBeingDestroyed()&&Value()==1&&!Completed(Changed),TEXT("material replacement stops before writes"));Target->SetMaterial(0,Material);
    auto* ChangedOwner=Driver();Configure(ChangedOwner,Target,Material);ChangedOwner->SetOwner(Other);Step(ChangedOwner,0.1);
    Check(!Flag(ChangedOwner)&&ChangedOwner->IsActorBeingDestroyed()&&!Completed(ChangedOwner),TEXT("owner replacement stops driver"));
    W->SetGameState(nullptr);Check(!Configure(Driver(),Target,Material),TEXT("missing native world state rejected"));W->SetGameState(FixtureState);
    const UWorld::InitializationValues Values=UWorld::InitializationValues().CreatePhysicsScene(false).ShouldSimulatePhysics(false).EnableTraceCollision(false).CreateNavigation(false).CreateAISystem(false);
    auto* ForeignWorld=UWorld::CreateWorld(EWorldType::Game,false,NAME_None,nullptr,false,ERHIFeatureLevel::SM5,&Values);
    FActorSpawnParameters ForeignSP;ForeignSP.ObjectFlags|=RF_Transient;ForeignSP.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
    auto* ForeignState=ForeignWorld->SpawnActor<AGameStateBase>(AGameStateBase::StaticClass(),ForeignSP);ForeignWorld->SetGameState(ForeignState);
    auto* ForeignOwner=ForeignWorld->SpawnActor<AActor>(AActor::StaticClass(),ForeignSP);auto* ForeignMesh=Mesh(ForeignOwner);
    auto* ForeignMaterial=UMaterialInstanceDynamic::Create(UMaterial::GetDefaultMaterial(MD_Surface),ForeignMesh);ForeignMesh->SetMaterial(0,ForeignMaterial);
    auto* Foreign=Driver();Foreign->SetOwner(ForeignOwner);Check(!Configure(Foreign,ForeignMesh,ForeignMaterial),TEXT("different native owning world rejected"));
    auto* Gone=Driver();Configure(Gone,Target,Material);Target->DestroyComponent();Step(Gone,0.1);
    Check(!Flag(Gone)&&Gone->IsActorBeingDestroyed()&&!Completed(Gone),TEXT("destroyed mesh stops driver"));
    for(auto* D:Drivers)if(IsValid(D)&&!D->IsActorBeingDestroyed())W->DestroyActor(D);
    W->DestroyActor(Owner);W->DestroyActor(Other);W->SetGameState(PreviousState);W->DestroyActor(FixtureState);
    ForeignWorld->DestroyWorld(false);
    Detail+=FString::Printf(TEXT("%s %d/%d actual pulse graph controls; "),*BP->GetPathName(),Passed,Total);return Passed==Total;
}
}

FString UOSPlusPracticeVisualAuthoringLibrary::BuildPracticeVisualScaleDrivers()
{
    TArray<UPackage*> Packages;FString Detail;
    for(const TCHAR* Root:PracticeVisual::Roots)
    {
        const FString Path=FString(Root)+TEXT("/VisualScaleDriver");const FString ObjectPath=Path+TEXT(".VisualScaleDriver");
        if(FPackageName::DoesPackageExist(Path))return TEXT("ERROR: driver already exists; use TestPracticeVisualScaleDrivers without overwriting");
        auto* P=CreatePackage(*Path);auto* BP=FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(),P,TEXT("VisualScaleDriver"),BPTYPE_Normal,UBlueprint::StaticClass(),UBlueprintGeneratedClass::StaticClass(),TEXT("OSPlusDebug"));
        if(!BP||!PracticeVisual::Build(BP,Detail)||!PracticeVisual::Controls(BP,Detail)||!PracticeVisual::MotionControls(BP,Detail)||!PracticeVisual::PulseControls(BP,Detail))return TEXT("ERROR: unsaved driver: ")+Detail;
        FAssetRegistryModule::AssetCreated(BP);P->MarkPackageDirty();Packages.Add(P);
    }
    if(!UEditorLoadingAndSavingUtils::SavePackages(Packages,true))return TEXT("ERROR: driver save failed");return TEXT("PASS: ")+Detail;
}
FString UOSPlusPracticeVisualAuthoringLibrary::TestPracticeVisualScaleDrivers()
{
    FString Detail;bool OK=true;for(const TCHAR* Root:PracticeVisual::Roots)
    {auto* BP=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("/VisualScaleDriver.VisualScaleDriver")));OK&=PracticeVisual::Controls(BP,Detail);}return (OK?TEXT("PASS: "):TEXT("FAIL: "))+Detail;
}

FString UOSPlusPracticeVisualAuthoringLibrary::UpgradePracticeVisualMotionDrivers()
{
    TArray<UPackage*> Packages;FString Detail;
    for(const TCHAR* Root:PracticeVisual::Roots)
    {
        auto* BP=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("/VisualScaleDriver.VisualScaleDriver")));
        if(!BP||!BP->GeneratedClass)return TEXT("ERROR: existing visual driver unavailable");
        const bool HasHover=BP->GeneratedClass->FindFunctionByName(TEXT("ConfigureDroneHover"))!=nullptr;
        const bool HasRoll=BP->GeneratedClass->FindFunctionByName(TEXT("ConfigureVelocityRoll"))!=nullptr;
        if(HasHover&&HasRoll)
        {
            if(BP->GeneratedClass->FindFunctionByName(TEXT("ConfigureDroneHoverWithEffect")))
            {if(!PracticeVisual::Controls(BP,Detail)||!PracticeVisual::MotionControls(BP,Detail))return TEXT("ERROR: existing motion controls: ")+Detail;continue;}
            if(BP->GeneratedClass->FindPropertyByName(TEXT("MotionVisualChild")))return TEXT("ERROR: partial drone effect upgrade");
            UEdGraph* Previous=nullptr;
            for(const auto& G:BP->FunctionGraphs)if(G->GetFName()==TEXT("Advance"))Previous=G.Get();
            if(!Previous||!FBlueprintEditorUtils::AddMemberVariable(BP,TEXT("MotionVisualChild"),PracticeVisual::Type(UEdGraphSchema_K2::PC_Object,UFXSystemComponent::StaticClass())))return TEXT("ERROR: drone effect state unavailable");
            BP->NewVariables.Last().PropertyFlags|=CPF_Transient;
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
            FBlueprintEditorUtils::RemoveGraph(BP,Previous);
            const bool OK=PracticeVisual::ConfigureMotion(BP,6,Detail)&PracticeVisual::Advance(BP,Detail);
            FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
            if(!OK||BP->Status==BS_Error)return TEXT("ERROR: unsaved drone effect graph: ")+Detail;
            PracticeVisual::Defaults(BP);
            if(!PracticeVisual::Controls(BP,Detail)||!PracticeVisual::MotionControls(BP,Detail))return TEXT("ERROR: unsaved drone effect controls: ")+Detail;
            BP->GetOutermost()->MarkPackageDirty();Packages.Add(BP->GetOutermost());continue;
        }
        if(HasHover||HasRoll||BP->GeneratedClass->FindPropertyByName(TEXT("MotionComponent")))return TEXT("ERROR: partial motion upgrade");
        UEdGraph* Previous=nullptr;
        for(const auto& G:BP->FunctionGraphs)if(G->GetFName()==TEXT("Advance"))Previous=G.Get();
        if(!Previous||!PracticeVisual::MotionState(BP))return TEXT("ERROR: motion state/Advance unavailable");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        FBlueprintEditorUtils::RemoveGraph(BP,Previous);
        const bool OK=PracticeVisual::ConfigureMotion(BP,4,Detail)&PracticeVisual::ConfigureMotion(BP,5,Detail)&PracticeVisual::ConfigureMotion(BP,6,Detail)&PracticeVisual::Advance(BP,Detail);
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if(!OK||BP->Status==BS_Error)return TEXT("ERROR: unsaved motion graph: ")+Detail;
        PracticeVisual::Defaults(BP);
        if(!PracticeVisual::Controls(BP,Detail)||!PracticeVisual::MotionControls(BP,Detail))return TEXT("ERROR: unsaved motion controls: ")+Detail;
        BP->GetOutermost()->MarkPackageDirty();Packages.Add(BP->GetOutermost());
    }
    if(Packages.Num()&&!UEditorLoadingAndSavingUtils::SavePackages(Packages,true))return TEXT("ERROR: motion driver save failed");
    return TEXT("PASS: ")+Detail;
}

FString UOSPlusPracticeVisualAuthoringLibrary::TestPracticeVisualMotionDrivers()
{
    FString Detail;bool OK=true;
    for(const TCHAR* Root:PracticeVisual::Roots)
    {auto* BP=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("/VisualScaleDriver.VisualScaleDriver")));OK&=PracticeVisual::MotionControls(BP,Detail);}
    return (OK?TEXT("PASS: "):TEXT("FAIL: "))+Detail;
}

FString UOSPlusPracticeVisualAuthoringLibrary::UpgradePracticeExpansePulseDrivers()
{
    TArray<UBlueprint*> Blueprints;TArray<UPackage*> Packages;FString Detail;
    // Preflight both saved variants before editing either package.
    for(const TCHAR* Root:PracticeVisual::Roots)
    {
        auto* BP=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("/VisualScaleDriver.VisualScaleDriver")));
        if(!BP||!BP->GeneratedClass)return TEXT("ERROR: existing visual driver unavailable");
        int32 Present=0;
        for(const TCHAR* N:{TEXT("PulseMesh"),TEXT("PulseMaterial"),TEXT("PulseCompleted"),TEXT("PulseCompletionCount")})Present+=BP->GeneratedClass->FindPropertyByName(N)?1:0;
        for(const TCHAR* N:{TEXT("ConfigureExpansePulse"),TEXT("OSPlus_ExpansePulseFinished")})Present+=BP->GeneratedClass->FindFunctionByName(N)?1:0;
        if(Present!=0&&Present!=6)return TEXT("ERROR: partial Expanse pulse upgrade");
        if(!PracticeVisual::Controls(BP,Detail)||!PracticeVisual::MotionControls(BP,Detail))return TEXT("ERROR: existing visual controls failed: ")+Detail;
        if(Present==6){if(!PracticeVisual::PulseControls(BP,Detail))return TEXT("ERROR: existing pulse controls failed: ")+Detail;continue;}
        Blueprints.Add(BP);
    }
    for(auto* BP:Blueprints)
    {
        UEdGraph* Previous=nullptr;for(const auto& G:BP->FunctionGraphs)if(G->GetFName()==TEXT("Advance"))Previous=G.Get();
        if(!Previous||!PracticeVisual::PulseState(BP))return TEXT("ERROR: pulse state/Advance unavailable");
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        bool OK=PracticeVisual::ConfigurePulse(BP,Detail)&PracticeVisual::PulseFinished(BP,Detail);
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if(!OK||BP->Status==BS_Error)return TEXT("ERROR: unsaved pulse configuration: ")+Detail;
        FBlueprintEditorUtils::RemoveGraph(BP,Previous);OK=PracticeVisual::Advance(BP,Detail);
        FBlueprintEditorUtils::MarkBlueprintAsStructurallyModified(BP);FKismetEditorUtilities::CompileBlueprint(BP);
        if(!OK||BP->Status==BS_Error)return TEXT("ERROR: unsaved pulse advance graph: ")+Detail;
        PracticeVisual::Defaults(BP);
        if(!PracticeVisual::Controls(BP,Detail)||!PracticeVisual::MotionControls(BP,Detail)||!PracticeVisual::PulseControls(BP,Detail))return TEXT("ERROR: unsaved pulse controls: ")+Detail;
        BP->GetOutermost()->MarkPackageDirty();Packages.Add(BP->GetOutermost());
    }
    if(Packages.Num()&&!UEditorLoadingAndSavingUtils::SavePackages(Packages,true))return TEXT("ERROR: pulse driver save failed");
    return TEXT("PASS: ")+Detail;
}

FString UOSPlusPracticeVisualAuthoringLibrary::TestPracticeExpansePulseDrivers()
{
    FString Detail;bool OK=true;
    for(const TCHAR* Root:PracticeVisual::Roots)
    {auto* BP=LoadObject<UBlueprint>(nullptr,*(FString(Root)+TEXT("/VisualScaleDriver.VisualScaleDriver")));OK&=PracticeVisual::PulseControls(BP,Detail);}
    return (OK?TEXT("PASS: "):TEXT("FAIL: "))+Detail;
}
