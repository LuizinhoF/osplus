#pragma once

#include "CoreMinimal.h"
#include "K2Node.h"
#include "K2Node_OSPlusEnergyDelegate.generated.h"

// Editor-only node for the two audited BP-only callbacks. Emits the stock
// KCST_BindDelegate statement (EX_BindDelegate), never a runtime UFunction.
// A generic stock CreateDelegate cannot validate a game BP absent in editor.
UCLASS()
class OSPLUSDEBUGAUTHORING_API UK2Node_OSPlusEnergyDelegate : public UK2Node
{
    GENERATED_BODY()
public:
    // No arbitrary callback name is accepted by this deliberately narrow node.
    UPROPERTY()
    bool bMaxEnergy = false;

    virtual void AllocateDefaultPins() override;
    virtual bool IsNodePure() const override { return true; }
    virtual FText GetNodeTitle(ENodeTitleType::Type TitleType) const override;
    virtual FNodeHandlingFunctor* CreateNodeHandler(FKismetCompilerContext& CompilerContext) const override;
    virtual void ValidateNodeDuringCompilation(FCompilerResultsLog& MessageLog) const override;
    FName CallbackName() const;
};
