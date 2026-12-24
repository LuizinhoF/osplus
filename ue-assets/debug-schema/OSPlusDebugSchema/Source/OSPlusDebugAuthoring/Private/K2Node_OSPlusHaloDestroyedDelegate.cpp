#include "K2Node_OSPlusHaloDestroyedDelegate.h"

#include "BlueprintCompiledStatement.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraphUtilities.h"
#include "EdGraphSchema_K2.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/CompilerResultsLog.h"
#include "KismetCompiler.h"
#include "LocalPracticeSchema.h"
#include "PracticeEffectsSchema.h"
#include "UObject/UnrealType.h"

namespace OSPlusHaloDestroyedDelegate
{
UFunction* Signature()
{
    const auto* Property = FindFProperty<FMulticastDelegateProperty>(AActor::StaticClass(), TEXT("OnDestroyed"));
    return Property ? Property->SignatureFunction : nullptr;
}

class Handler : public FNodeHandlingFunctor
{
public:
    explicit Handler(FKismetCompilerContext& Context) : FNodeHandlingFunctor(Context) {}

    virtual void RegisterNets(FKismetFunctionContext& Context, UEdGraphNode* Node) override
    {
        FNodeHandlingFunctor::RegisterNets(Context, Node);
        auto* Output = Node->FindPinChecked(TEXT("Delegate"));
        auto* Net = FEdGraphUtilities::GetNetFromPin(Output);
        if (!Context.NetMap.Contains(Net))
            Context.NetMap.Add(Net, Context.CreateLocalTerminalFromPinAutoChooseScope(Net, Context.NetNameMap->MakeValidName(Net)));
    }

    virtual void Compile(FKismetFunctionContext& Context, UEdGraphNode* Node) override
    {
        auto* EnergyNode = CastChecked<UK2Node_OSPlusHaloDestroyedDelegate>(Node);
        auto** Output = Context.NetMap.Find(FEdGraphUtilities::GetNetFromPin(Node->FindPinChecked(TEXT("Delegate"))));
        auto** Target = Context.NetMap.Find(FEdGraphUtilities::GetNetFromPin(Node->FindPinChecked(TEXT("Actor"))));
        if (!Output || !Target)
        {
            CompilerContext.MessageLog.Error(TEXT("@@ requires a connected Halo actor and native typed delegate"), Node);
            return;
        }
        auto* Name = Context.CreateLocalTerminal(ETerminalSpecification::TS_Literal);
        Name->Type.PinCategory = UEdGraphSchema_K2::PC_Name;
        Name->Name = EnergyNode->CallbackName().ToString(); Name->bIsLiteral = true;
        auto& Statement = Context.AppendStatementForNode(Node);
        Statement.Type = KCST_BindDelegate;
        Statement.LHS = *Output;
        Statement.RHS.Add(Name); Statement.RHS.Add(*Target);
    }
};
}

FName UK2Node_OSPlusHaloDestroyedDelegate::CallbackName() const
{
    return FName(TEXT("Destroyed"));
}

void UK2Node_OSPlusHaloDestroyedDelegate::AllocateDefaultPins()
{
    CreatePin(EGPD_Input, UEdGraphSchema_K2::PC_Object, APMPredictedActor::StaticClass(), TEXT("Actor"));
    auto* Output = CreatePin(EGPD_Output, UEdGraphSchema_K2::PC_Delegate, TEXT("Delegate"));
    if (auto* SignatureFunction = OSPlusHaloDestroyedDelegate::Signature())
        FMemberReference::FillSimpleMemberReference<UFunction>(SignatureFunction, Output->PinType.PinSubCategoryMemberReference);
    Super::AllocateDefaultPins();
}

FText UK2Node_OSPlusHaloDestroyedDelegate::GetNodeTitle(ENodeTitleType::Type TitleType) const
{
    return FText::FromString(FString(TEXT("Original Halo ")) + CallbackName().ToString());
}

FNodeHandlingFunctor* UK2Node_OSPlusHaloDestroyedDelegate::CreateNodeHandler(FKismetCompilerContext& CompilerContext) const
{
    return new OSPlusHaloDestroyedDelegate::Handler(CompilerContext);
}

void UK2Node_OSPlusHaloDestroyedDelegate::ValidateNodeDuringCompilation(FCompilerResultsLog& MessageLog) const
{
    Super::ValidateNodeDuringCompilation(MessageLog);
    auto* Input = FindPin(TEXT("Actor")); auto* Output = FindPin(TEXT("Delegate"));
    auto* SignatureFunction = OSPlusHaloDestroyedDelegate::Signature();
    auto* DestroyedActor = SignatureFunction ? FindFProperty<FObjectPropertyBase>(SignatureFunction, TEXT("DestroyedActor")) : nullptr;
    if (!Input || Input->LinkedTo.Num() != 1 || !Output || Output->LinkedTo.IsEmpty()
        || !DestroyedActor || DestroyedActor->PropertyClass != AActor::StaticClass() || SignatureFunction->NumParms != 1)
        MessageLog.Error(TEXT("@@ requires an explicit Halo actor and exact OnDestroyed actor signature"), this);
}
