#include "K2Node_OSPlusEnergyDelegate.h"

#include "BlueprintCompiledStatement.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraphUtilities.h"
#include "EdGraphSchema_K2.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/CompilerResultsLog.h"
#include "KismetCompiler.h"
#include "LocalPracticeSchema.h"
#include "PracticePresentationSchema.h"
#include "UObject/UnrealType.h"

namespace OSPlusEnergyDelegate
{
UFunction* Signature()
{
    const auto* Property = FindFProperty<FMulticastDelegateProperty>(APMPlayerState::StaticClass(), TEXT("OnEnergyChanged"));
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
        auto* EnergyNode = CastChecked<UK2Node_OSPlusEnergyDelegate>(Node);
        auto** Output = Context.NetMap.Find(FEdGraphUtilities::GetNetFromPin(Node->FindPinChecked(TEXT("Delegate"))));
        auto** Target = Context.NetMap.Find(FEdGraphUtilities::GetNetFromPin(Node->FindPinChecked(TEXT("Widget"))));
        if (!Output || !Target)
        {
            CompilerContext.MessageLog.Error(TEXT("@@ requires a connected nameplate object and native typed delegate"), Node);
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

FName UK2Node_OSPlusEnergyDelegate::CallbackName() const
{
    return bMaxEnergy ? FName(TEXT("UpdateMaxEnergy")) : FName(TEXT("UpdateEnergy"));
}

void UK2Node_OSPlusEnergyDelegate::AllocateDefaultPins()
{
    CreatePin(EGPD_Input, UEdGraphSchema_K2::PC_Object, UPMCharacterNameplate::StaticClass(), TEXT("Widget"));
    auto* Output = CreatePin(EGPD_Output, UEdGraphSchema_K2::PC_Delegate, TEXT("Delegate"));
    if (auto* SignatureFunction = OSPlusEnergyDelegate::Signature())
        FMemberReference::FillSimpleMemberReference<UFunction>(SignatureFunction, Output->PinType.PinSubCategoryMemberReference);
    Super::AllocateDefaultPins();
}

FText UK2Node_OSPlusEnergyDelegate::GetNodeTitle(ENodeTitleType::Type TitleType) const
{
    return FText::FromString(FString(TEXT("Original nameplate ")) + CallbackName().ToString());
}

FNodeHandlingFunctor* UK2Node_OSPlusEnergyDelegate::CreateNodeHandler(FKismetCompilerContext& CompilerContext) const
{
    return new OSPlusEnergyDelegate::Handler(CompilerContext);
}

void UK2Node_OSPlusEnergyDelegate::ValidateNodeDuringCompilation(FCompilerResultsLog& MessageLog) const
{
    Super::ValidateNodeDuringCompilation(MessageLog);
    auto* Input = FindPin(TEXT("Widget")); auto* Output = FindPin(TEXT("Delegate"));
    auto* SignatureFunction = OSPlusEnergyDelegate::Signature();
    auto* OldValue = SignatureFunction ? FindFProperty<FFloatProperty>(SignatureFunction, TEXT("OldValue")) : nullptr;
    auto* NewValue = SignatureFunction ? FindFProperty<FFloatProperty>(SignatureFunction, TEXT("NewValue")) : nullptr;
    if (!Input || Input->LinkedTo.Num() != 1 || !Output || Output->LinkedTo.IsEmpty()
        || !OldValue || !NewValue || SignatureFunction->NumParms != 2)
        MessageLog.Error(TEXT("@@ requires an explicit nameplate and the exact native float OldValue/NewValue signature"), this);
}
